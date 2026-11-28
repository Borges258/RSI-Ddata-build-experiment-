// Run once before engineering changes. Never replaces an existing freeze.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const root = path.resolve(__dirname, '../../..');
const dest = path.join(__dirname, 'frozen');
if (fs.existsSync(dest)) throw new Error('Freeze already exists; refusing to overwrite');
const backend = 'RSI/rsi-data-spring-boot/';
const selected = [
  backend + 'core-flow/src/main/java/com/horsecoder/common/whuTalent/core/flow/Skill/Where',
  backend + 'core-flow/src/main/resources/flow/Where',
  backend + 'where-prior/src',
  backend + 'where-prior/pom.xml',
  backend + 'where-prior/run-where-prior.ps1',
  'RSI/rsi-data-platform/src/xpages/Login',
  'RSI/rsi-data-platform/src/flows/com.horsecoder.common.whuTalent.dataTesting.core/Run/index.ts',
];
const hash = data => crypto.createHash('sha256').update(data).digest('hex');
function walk(p) {
  if (fs.statSync(p).isFile()) return [p];
  return fs.readdirSync(p, {withFileTypes:true}).filter(e => !['__pycache__','node_modules','target'].includes(e.name))
    .flatMap(e => walk(path.join(p,e.name)));
}
const files = [...new Set(selected.flatMap(p => walk(path.join(root,p))))].sort();
const manifest = files.map(p => {
  const rel = path.relative(root,p).replaceAll('\\','/');
  const data = fs.readFileSync(p);
  const backup = path.join(dest,rel);
  fs.mkdirSync(path.dirname(backup), {recursive:true}); fs.writeFileSync(backup,data, {flag:'wx'});
  return {path:rel, bytes:data.length, sha256:hash(data)};
});
// Hash all formal datasets, manifests, results, reports and runners; do not rewrite or copy results.
const experiments = ['dataset/WikiSQL_Where','dataset/WikiSQL_Where_return'].flatMap(p => walk(path.join(root,p)))
  .sort().map(p => ({path:path.relative(root,p).replaceAll('\\','/'), bytes:fs.statSync(p).size,
    sha256:hash(fs.readFileSync(p))}));
const output = {createdAt:new Date().toISOString(), reason:'Freeze before scaffold integration; no algorithm/prompt/knowledge/experiment changes authorized',
  files:manifest, experiments};
fs.writeFileSync(path.join(__dirname,'freeze-manifest.json'), JSON.stringify(output,null,2)+'\n', {flag:'wx'});
console.log(JSON.stringify({frozenFiles:manifest.length, experimentFiles:experiments.length,
  manifestSha256:hash(fs.readFileSync(path.join(__dirname,'freeze-manifest.json')))}));
