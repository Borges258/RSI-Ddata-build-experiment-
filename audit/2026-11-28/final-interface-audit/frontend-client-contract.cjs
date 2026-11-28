// Audit only: execute the existing frontend client with an in-memory Axios adapter.
// This is deliberately NOT browser/backend end-to-end evidence.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const crypto = require('node:crypto');
const {pathToFileURL} = require('node:url');
const root = path.resolve(__dirname, '../../..');
const platform = path.join(root, 'RSI/rsi-data-platform');
const ts = require(path.join(platform, 'node_modules/typescript'));
const sha = p => crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
let networkAttempts = 0;
const denyNetwork = () => { networkAttempts++; throw new Error('Audit forbids network access'); };
for (const name of ['node:http', 'node:https']) {
  require(name).request = denyNetwork;
  require(name).get = denyNetwork;
}
global.fetch = denyNetwork;
const loaded = new Map();
function load(relative) {
  const filename = path.join(platform, relative);
  if (loaded.has(filename)) return loaded.get(filename).exports;
  const unit = new Module(filename, module);
  loaded.set(filename, unit);
  unit.filename = filename;
  unit.paths = Module._nodeModulePaths(path.dirname(filename));
  const originalRequire = unit.require.bind(unit);
  unit.require = name => name === '@/utils/axios' ? load('src/utils/axios/index.ts') : originalRequire(name);
  const output = ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
    compilerOptions: {module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, esModuleInterop: true},
  }).outputText;
  unit._compile(output, filename);
  return unit.exports;
}
async function main() {
  const clientPath = 'src/flows/com.horsecoder.common.whuTalent.dataTesting.core/Run/index.ts';
  const axiosPath = 'src/utils/axios/index.ts';
  for (const rel of [clientPath, axiosPath]) {
    assert.equal(sha(path.join(platform, rel)), sha(path.join(root, 'Absolute_Prototype/rsi-data-platform', rel)), rel);
  }
  const request = load(axiosPath).default;
  const {flowRun, flowRunFacade} = load(clientPath);
  const visualPackage = fs.realpathSync(path.join(platform, 'node_modules/@horsecoder/visual-core'));
  const visualManifest = JSON.parse(fs.readFileSync(path.join(visualPackage, 'package.json'), 'utf8'));
  const installedVisualEntry = path.join(visualPackage, visualManifest.main);
  const localVisualEntry = path.join(root, 'RSI/rsi-data-visual', visualManifest.main);
  assert.equal(sha(installedVisualEntry), sha(localVisualEntry));
  const visualRequire = Module.createRequire(path.join(visualPackage, 'package.json'));
  const lodash = await import(pathToFileURL(visualRequire.resolve('lodash-es')).href);
  const serializerPath = path.join(root, 'RSI/rsi-data-visual/src/VisualDiagram/logic/view/ViewState.ts');
  const serializer = new Module(serializerPath, module);
  serializer.filename = serializerPath;
  serializer.require = name => { assert.equal(name, 'lodash-es'); return lodash; };
  serializer._compile(ts.transpileModule(fs.readFileSync(serializerPath, 'utf8'), {
    compilerOptions: {module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020},
  }).outputText, serializerPath);
  const serializedView = serializer.exports.buildViewStateFromView({
    id: 'audit-only', elements: {}, links: {}, execution: {flowId: 'audit-only', params: {}},
  });
  assert.deepEqual(Object.keys(serializedView).sort(), ['elements', 'id', 'links']);
  assert.ok(!('execution' in load('src/xpages/Login/test/wikisql_where_knowledge.tsx').wikisql_where_knowledge));
  const calls = [];
  let succeeds = true;
  const envelope = {result: true, status: 200, data: {value: {result: '{"status":"AUDIT_STUB"}'}}};
  request.defaults.adapter = async config => {
    calls.push({url: config.url, method: config.method, body: JSON.parse(config.data)});
    return {status: 200, statusText: 'OK', headers: {}, config, data: succeeds ? envelope : {result: false, status: 500}};
  };
  const structure = JSON.stringify({id: 'audit-only', elements: [], links: [], execution: {
    flowId: '@cn.edu.whu/FLOW_ADD_ABS', params: {num1: -8, num2: 3},
  }});
  assert.deepEqual(await flowRun({structure}), envelope);
  assert.deepEqual(await flowRunFacade({structure}), envelope.data.value);
  succeeds = false;
  await assert.rejects(flowRun({structure}));
  for (const call of calls) {
    assert.equal(call.url, '/dataTesting-core/api/engine/flow');
    assert.equal(call.method, 'post');
    assert.deepEqual(call.body, {
      flowId: '@com.horsecoder.common.whuTalent.dataTesting.core/FLOW_RUN', params: {structure},
    });
  }
  assert.equal(networkAttempts, 0);
  console.log(JSON.stringify({
    scope: 'real frontend TypeScript flowRun + actual Axios interceptors, in Node with an in-memory transport',
    assertionsPassed: ['client identical to prototype', 'Axios identical to prototype', 'standard request envelope',
      'standard response interceptor', 'Facade unwrap', 'failure envelope rejection'],
    interceptedRequests: calls.length, networkRequests: networkAttempts, modelCalls: 0,
    visualPackageRealPath: visualPackage,
    visualInstalledEntryMatchesLocalDist: true, visualEntrySha256: sha(installedVisualEntry),
    visualSerializerOutputKeys: Object.keys(serializedView), visualSerializerPreservesTopLevelExecution: false,
    currentKnowledgeFixtureContainsExecution: false,
    browserPageExecuted: false, proxyExecuted: false, backendExecuted: false,
    provesCurrentExperimentUsesFrontend: false,
  }, null, 2));
}
main().catch(error => { console.error(error.stack); process.exitCode = 1; });
