const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const cp = require('child_process');
const root = 'F:/Agent_LAB';
const out = __dirname;
const projects = ['rsi-data-platform', 'rsi-data-visual', 'rsi-data-spring-boot'];
const excluded = new Set(['.git', '.idea', 'node_modules', 'target', '.next', 'out', 'deploy', '.cache', '.parcel-cache', 'dist']);
function files(dir) {
  let result = [];
  for (const item of fs.readdirSync(dir, { withFileTypes: true })) {
    if (excluded.has(item.name)) continue;
    const absolute = path.join(dir, item.name);
    if (item.isDirectory()) result.push(...files(absolute));
    else if (!/\.(png|jpg|ico|pdf|zip|jar|map|tsbuildinfo)$/.test(item.name)) result.push(absolute);
  }
  return result.sort();
}
const hash = b => crypto.createHash('sha256').update(b).digest('hex');
function inventory(dir) {
  return Object.fromEntries(files(dir).map(file => [path.relative(dir, file).replaceAll('\\', '/'), hash(fs.readFileSync(file))]));
}
function git(dir, args) {
  return cp.execFileSync('git', ['-C', dir, ...args], { encoding: 'utf8', windowsHide: true }).trim();
}
function stripJavaComments(text) {
  return text.replace(/"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\/\*[\s\S]*?\*\/|\/\/[^\r\n]*/g,
    token => token.startsWith('/') ? token.replace(/[^\r\n]/g, ' ') : token);
}
function flows(dir) {
  const source = files(dir);
  const json = source.filter(p => p.replaceAll('\\', '/').includes('/src/main/resources/flow/') && p.endsWith('.json'))
    .map(file => ({ file: path.relative(dir, file).replaceAll('\\', '/'), ...JSON.parse(fs.readFileSync(file, 'utf8')) }));
  const events = source.filter(p => p.endsWith('.java')).flatMap(file => {
    const s = stripJavaComments(fs.readFileSync(file, 'utf8'));
    return [...s.matchAll(/@Flow\("([^"\r\n]+)"\)/g)].map(match => ({
      id: match[1], file: path.relative(dir, file).replaceAll('\\', '/'),
      line: s.slice(0, match.index).split('\n').length
    }));
  });
  const ids = new Set(json.map(f => f.id));
  const eventIds = new Set(events.map(e => e.id));
  const unresolved = [], resultBindings = [], routesInvalid = [];
  for (const f of json) {
    const nodeIds = new Set(['start', 'end', ...(f.nodes ?? []).map(n => n.id)]);
    for (const n of f.nodes ?? []) {
      if ((n.type === 'flow' && !ids.has(n.reference)) || (n.type === 'event' && !eventIds.has(n.reference)))
        unresolved.push({ flow: f.id, node: n.id, type: n.type, reference: n.reference, file: f.file });
      if (n.type === 'flow' && ids.has(n.reference)) {
        const child = json.find(c => c.id === n.reference);
        resultBindings.push({ parent: f.id, node: n.id, child: child.id,
          childResults: child.results.map(r => r.name), nodeResults: n.results.map(r => r.name) });
      }
    }
    for (const route of f.routes ?? []) if (!nodeIds.has(route.source) || !nodeIds.has(route.target))
      routesInvalid.push({ flow: f.id, route });
  }
  return { count: json.length, events, unresolved, routesInvalid, resultBindings, definitions: json };
}
const inventories = {}, differences = {}, repositories = {}, flowContracts = {};
for (const name of projects) {
  const a = path.join(root, 'Absolute_Prototype', name), b = path.join(root, 'RSI', name);
  inventories[`Absolute_Prototype/${name}`] = inventory(a);
  inventories[`RSI/${name}`] = inventory(b);
  const x = inventories[`Absolute_Prototype/${name}`], y = inventories[`RSI/${name}`];
  differences[name] = { prototypeCount: Object.keys(x).length, rsiCount: Object.keys(y).length,
    added: Object.keys(y).filter(f => !x[f]), absentFromRsi: Object.keys(x).filter(f => !y[f]),
    changed: Object.keys(x).filter(f => y[f] && x[f] !== y[f]) };
  repositories[name] = {
    prototypeHead: git(a, ['rev-parse', 'HEAD']), rsiHead: git(b, ['rev-parse', 'HEAD']),
    prototypeStatus: git(a, ['status', '--short']), rsiStatus: git(b, ['status', '--short']),
    prototypeAheadOfRsi: git(a, ['log', '--oneline', `${git(b, ['rev-parse', 'HEAD'])}..HEAD`])
  };
  if (name === 'rsi-data-spring-boot') {
    flowContracts.prototype = flows(a); flowContracts.rsi = flows(b);
  }
}
const tsc = cp.spawnSync(process.execPath, ['node_modules/typescript/bin/tsc', '--noEmit', '--incremental', 'false', '--pretty', 'false'],
  { cwd: path.join(root, 'RSI/rsi-data-platform'), encoding: 'utf8', windowsHide: true });
fs.writeFileSync(path.join(out, 'typescript-check.txt'), tsc.stdout + tsc.stderr);
const errors = tsc.stdout.split(/\r?\n/).filter(s => /error TS\d+/.test(s));
const diagnosticPaths = [...new Set(errors.map(s => s.split('(')[0]))];
const diagnosticFileComparison = diagnosticPaths.map(f => ({file: f,
  identicalToPrototype: inventories['Absolute_Prototype/rsi-data-platform'][f] === inventories['RSI/rsi-data-platform'][f]}));
const evidence = { date: '2026-11-28 Asia/Shanghai', scope: 'source comparison and offline diagnostics; no application source edits',
  exclusions: [...excluded], repositories, differences, flowContracts,
  typescript: { exitCode: tsc.status, errorCount: errors.length, diagnosticFileComparison } };
fs.writeFileSync(path.join(out, 'source-inventory-before.json'), JSON.stringify(inventories, null, 2));
fs.writeFileSync(path.join(out, 'audit-evidence.json'), JSON.stringify(evidence, null, 2));
console.log(JSON.stringify({repositories, differences, flowChecks: Object.fromEntries(Object.entries(flowContracts)
  .map(([k,v]) => [k,{count:v.count, events:v.events.length, unresolved:v.unresolved, routesInvalid:v.routesInvalid}])),
  typescript:evidence.typescript}, null, 2));
