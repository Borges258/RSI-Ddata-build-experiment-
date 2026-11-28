const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const root = path.resolve(__dirname, '../../..'), platform = path.join(root, 'RSI/rsi-data-platform');
const ts = require(path.join(platform, 'node_modules/typescript'));
const configFile = ts.readConfigFile(path.join(platform, 'tsconfig.json'), ts.sys.readFile);
const parsed = ts.parseJsonConfigFileContent(configFile.config, ts.sys, platform);
function check(baseline) {
  const host = ts.createCompilerHost({...parsed.options, incremental: false});
  const original = host.readFile;
  if (baseline) host.readFile = file => {
    const normal = file.replaceAll('\\', '/');
    if (normal.endsWith('/src/xpages/Login/index.tsx')) return fs.readFileSync(path.join(__dirname, 'page-before.tsx'), 'utf8');
    if (normal.endsWith('/next.config.ts')) return fs.readFileSync(path.join(__dirname, 'next-config-before.ts'), 'utf8');
    return original(file);
  };
  const files = baseline ? parsed.fileNames.filter(file => !file.replaceAll('\\', '/').includes('/Login/experiment/')) : parsed.fileNames;
  const program = ts.createProgram(files, {...parsed.options, incremental: false}, host);
  return ts.getPreEmitDiagnostics(program).map(d => ({file: d.file && path.relative(platform, d.file.fileName).replaceAll('\\', '/'),
    code: d.code, message: ts.flattenDiagnosticMessageText(d.messageText, '\n')}));
}
const before = check(true), after = check(false);
const added = after.filter(item => !before.some(old => JSON.stringify(old) === JSON.stringify(item)));
const result = {baselineDiagnostics: before.length, currentDiagnostics: after.length, newDiagnostics: added};
fs.writeFileSync(path.join(__dirname, 'types.json'), JSON.stringify(result, null, 2) + '\n');
assert.equal(added.length, 0, JSON.stringify(added));
console.log(JSON.stringify(result, null, 2));
