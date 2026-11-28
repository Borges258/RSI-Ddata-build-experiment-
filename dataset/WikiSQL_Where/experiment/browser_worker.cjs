// Browser-only experiment transport. No business HTTP request is sent from Node.
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const crypto = require('node:crypto');
const readline = require('node:readline');
const assert = require('node:assert/strict');
const LAB = path.resolve(__dirname, '../../..');
const PLATFORM = path.join(LAB, 'RSI/rsi-data-platform');
const FLOW_RUN = '@com.horsecoder.common.whuTalent.dataTesting.core/FLOW_RUN';
const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex');

async function compileClient() {
  const {webpack} = require(path.join(PLATFORM, 'node_modules/next/dist/compiled/webpack/webpack'));
  const temporaryRoot = fs.realpathSync(os.tmpdir());
  const output = fs.mkdtempSync(path.join(temporaryRoot, 'where-frontend-'));
  let compiler;
  try {
    compiler = webpack({mode: 'production', target: 'web', context: PLATFORM, cache: false, devtool: false,
      entry: path.join(__dirname, 'frontend_entry.ts'), output: {path: output, filename: 'client.js'},
      optimization: {minimize: false},
      resolve: {extensions: ['.ts', '.tsx', '.js', '.json'], modules: [path.join(PLATFORM, 'node_modules'), 'node_modules'],
        alias: {'@/utils/axios$': path.join(PLATFORM, 'src/utils/axios/index.ts')}},
      module: {rules: [{test: /\.tsx?$/, exclude: /node_modules/, use: [{
        loader: path.join(__dirname, 'browser_ts_loader.cjs'),
        options: {typescript: path.join(PLATFORM, 'node_modules/typescript')},
      }]}]},
      plugins: [new webpack.DefinePlugin({'process.env.NEXT_PUBLIC_API_BASE_URL': JSON.stringify('')})],
    });
    const stats = await new Promise((resolve, reject) => compiler.run((error, result) => error ? reject(error) : resolve(result)));
    if (stats.hasErrors()) throw new Error(stats.toString({all: false, errors: true}));
    const code = fs.readFileSync(path.join(output, 'client.js'), 'utf8');
    const sources = {};
    for (const file of [...stats.compilation.fileDependencies].sort()) {
      if (fs.existsSync(file) && fs.statSync(file).isFile()) sources[path.relative(LAB, file).split(path.sep).join('/')] = sha(fs.readFileSync(file));
    }
    return {code, bundleSha256: sha(code), sources};
  } finally {
    if (compiler) await new Promise(resolve => compiler.close(resolve));
    const relative = path.relative(temporaryRoot, path.resolve(output));
    assert.ok(relative.startsWith('where-frontend-') && !relative.includes(path.sep), 'Unexpected build cleanup target');
    fs.rmSync(output, {recursive: true, force: true});
  }
}

class BrowserSession {
  static async open(config) {
    const session = new BrowserSession();
    session.config = config;
    session.url = new URL(config.platformUrl);
    assert.ok(['http:', 'https:'].includes(session.url.protocol) && session.url.pathname === '/' &&
      !session.url.username && !session.url.password && !session.url.search && !session.url.hash, 'platform-url must be a frontend origin');
    session.endpoint = session.url.origin + '/dataTesting-core/api/engine/flow';
    session.available = [];
    session.waiters = [];
    session.closed = false;
    const build = await compileClient();
    const playwright = require(config.playwrightModule);
    try {
      session.browser = await playwright.chromium.launch({headless: true,
        ...(config.browserExecutable ? {executablePath: config.browserExecutable} : {channel: config.browserChannel || 'msedge'})});
      session.context = await session.browser.newContext({serviceWorkers: 'block'});
      // Browser traffic must stay on the platform origin. There is no backend-direct fallback.
      await session.context.route('**/*', route => {
        const url = new URL(route.request().url());
        if (url.origin !== session.url.origin) return route.abort('blockedbyclient');
        if (url.pathname.startsWith('/dataTesting-core/') && ![
          '/dataTesting-core/api/engine/flow', '/dataTesting-core/api/where-prior/health',
        ].includes(url.pathname)) return route.abort('blockedbyclient');
        return route.continue();
      });
      for (let index = 0; index < config.concurrency; index++) {
        const page = await session.context.newPage();
        const response = await page.goto(session.url.href, {waitUntil: 'domcontentloaded', timeout: 120000});
        assert.equal(response.status(), 200, 'The real platform page must load');
        assert.equal(new URL(page.url()).origin, session.url.origin, 'The platform must not redirect to another origin');
        await page.getByRole('button', {name: /^运\s*行$/}).waitFor({state: 'visible', timeout: 120000});
        await page.addScriptTag({content: build.code});
        await page.evaluate(timeout => window.__whereExperiment.initialize(timeout), config.timeout * 1000);
        session.available.push(page);
      }
      session.metadata = {transport: 'platform-browser-flowRun-v1', platformUrl: session.url.href,
        endpoint: session.endpoint, browserVersion: session.browser.version(),
        playwrightVersion: require(path.join(config.playwrightModule, 'package.json')).version,
        bundleSha256: build.bundleSha256, bundleSourcesSha256: build.sources,
        pageLoaded: true, originalRunButtonPresent: true, apiBaseUrl: '',
        invokesPageButton: false, modifiesPageLogic: false};
      return session;
    } catch (error) { await session.close(); throw error; }
  }

  async usePage(job) {
    if (this.closed) throw new Error('Browser transport is closed');
    const page = this.available.pop() || await new Promise((resolve, reject) => this.waiters.push({resolve, reject}));
    try { return await job(page); }
    finally {
      if (!this.closed) {
        const waiter = this.waiters.shift();
        if (waiter) waiter.resolve(page); else this.available.push(page);
      }
    }
  }

  async health() {
    return this.usePage(page => page.evaluate(async () => {
      const response = await fetch('/dataTesting-core/api/where-prior/health', {redirect: 'error'});
      if (!response.ok) throw new Error('Platform readiness HTTP ' + response.status);
      return response.json();
    }));
  }

  async invoke(page, params) {
    const emitted = [];
    const observe = request => {
      if (request.url() === this.endpoint) emitted.push(request);
    };
    page.on('request', observe);
    let response, failure;
    try { response = await page.evaluate(value => window.__whereExperiment.invoke(value), params); }
    catch (error) { failure = error; }
    finally { page.off('request', observe); }
    if (emitted.length !== 1) throw new Error('FRONTEND_CONTRACT: expected exactly one browser Flow request');
    const wire = emitted[0];
    assert.equal(wire.method(), 'POST');
    assert.equal(wire.resourceType(), 'xhr', 'The standard frontend Axios browser adapter must send the request');
    assert.equal(wire.redirectedFrom(), null, 'Flow redirects are forbidden');
    assert.equal(wire.redirectedTo(), null, 'Flow redirects are forbidden');
    const body = wire.postDataJSON();
    assert.deepEqual(body, {flowId: FLOW_RUN, params});
    const networkResponse = await wire.response();
    const evidence = {transport: this.metadata.transport, pageUrl: page.url(), endpoint: wire.url(),
      method: wire.method(), resourceType: wire.resourceType(), httpStatus: networkResponse?.status() ?? null,
      requestBodySha256: sha(wire.postDataBuffer()), bundleSha256: this.metadata.bundleSha256,
      browserVersion: this.metadata.browserVersion, frontendClient: 'production flowRun + production Axios',
      requestCount: emitted.length};
    if (failure) {
      const error = new Error('Frontend request failed');
      error.code = 'FRONTEND_REQUEST_FAILED'; error.httpStatus = evidence.httpStatus; error.evidence = evidence;
      throw error;
    }
    return {response, request: body, evidence};
  }

  async run(input) {
    assert.deepEqual(Object.keys(input).sort(), ['arm', 'question', 'table']);
    return this.usePage(async page => {
      const params = await page.evaluate(value => window.__whereExperiment.prepareWhere(value), input);
      return this.invoke(page, params);
    });
  }

  // Used only by synthetic engineering verification, through the same frontend flowRun.
  async probe(view) { return this.usePage(page => this.invoke(page, {structure: JSON.stringify(view)})); }

  async close() {
    this.closed = true;
    for (const waiter of this.waiters || []) waiter.reject(new Error('Browser transport closed'));
    this.waiters = [];
    if (this.browser) await this.browser.close();
  }
}

async function serve() {
  const config = JSON.parse(process.argv[2]);
  const send = value => process.stdout.write(JSON.stringify(value) + '\n');
  let session;
  try {
    session = await BrowserSession.open(config);
    send({id: 0, result: session.metadata});
  } catch (error) { send({id: 0, error: {code: 'FRONTEND_STARTUP_FAILED', message: error.message}}); process.exitCode = 1; return; }
  const input = readline.createInterface({input: process.stdin, crlfDelay: Infinity});
  const pending = new Set();
  input.on('line', line => {
    let command;
    try { command = JSON.parse(line); } catch { send({id: null, error: {code: 'INVALID_COMMAND'}}); return; }
    const promise = (async () => {
      try {
        const result = command.op === 'health' ? await session.health() : command.op === 'run' ? await session.run(command.input) :
          (() => { throw new Error('Unknown operation'); })();
        send({id: command.id, result});
      } catch (error) { send({id: command.id, error: {code: error.code || 'FRONTEND_CONTRACT_FAILED',
        message: error.message, httpStatus: error.httpStatus, evidence: error.evidence}}); }
    })();
    pending.add(promise); promise.finally(() => pending.delete(promise));
  });
  input.on('close', async () => { await Promise.allSettled(pending); await session.close(); });
  process.on('SIGTERM', () => session.close().finally(() => process.exit()));
}

module.exports = {BrowserSession, compileClient};
if (require.main === module) serve().catch(error => { process.stderr.write(error.message + '\n'); process.exitCode = 1; });
