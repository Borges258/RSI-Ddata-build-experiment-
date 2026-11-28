const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const root = path.resolve(__dirname, '..');
const sha = file => crypto.createHash('sha256').update(fs.readFileSync(path.join(root, file))).digest('hex');
const read = file => JSON.parse(fs.readFileSync(path.join(root, file), 'utf8'));
const before = read('audit/2026-11-28/page-ten-where/before-sha256.json');
const authorized = ['RSI/rsi-data-platform/src/xpages/Login/index.tsx', 'RSI/rsi-data-platform/next.config.ts'];
let unchanged = 0;
for (const [file, digest] of Object.entries(before)) {
  if (authorized.includes(file)) continue;
  assert.equal(sha(file), digest, file); unchanged++;
}
const backend = 'RSI/rsi-data-spring-boot/';
const freeze = read(backend + 'algorithm-freeze/where-v1.json');
assert.equal(sha('audit/2026-11-28/merge/freeze-manifest.json'), freeze.baselineManifestSha256);
for (const entry of freeze.files) assert.equal(sha(path.posix.normalize(backend + entry.path)), entry.integratedSha256, entry.path);
const baseline = read('audit/2026-11-28/merge/freeze-manifest.json');
for (const entry of baseline.experiments) assert.equal(sha(entry.path.replace('dataset/WikiSQL_Where/', 'dataset/WikiSQL_Where_bak/')), entry.sha256);
const inventory = read('audit/2026-11-28/source-inventory-before.json');
let prototypes = 0, visual = 0;
for (const [project, files] of Object.entries(inventory)) {
  if (!(project.startsWith('Absolute_Prototype/') || project === 'RSI/rsi-data-visual')) continue;
  for (const [file, digest] of Object.entries(files)) {
    assert.equal(sha(project + '/' + file), digest, file);
    if (project.startsWith('Absolute_Prototype/')) prototypes++; else visual++;
  }
}
const env = read('reproduce/environment.json');
const jar = backend + 'core-starter/target/core-starter-1.0.0-executable.jar';
assert.equal(sha(jar), env.sourceSha256[jar]);
for (const [file, digest] of Object.entries(env.sourceSha256)) if (file.startsWith('dataset/WikiSQL_Where/data/')) assert.equal(sha(file), digest);
for (const directory of ['dataset/WikiSQL_Where/result', 'dataset/WikiSQL_Where/reports']) assert.equal(fs.readdirSync(path.join(root, directory)).length, 0);
const result = {result: 'PASS', frozenAlgorithmEntries: freeze.files.length, priorAndSkillsUnchanged: true,
  prototypeFilesUnchanged: prototypes, visualFilesUnchanged: visual, historicalFilesUnchanged: baseline.experiments.length,
  existingFrontendFilesUnchanged: unchanged, existingFilesChanged: authorized,
  backendJarUnchanged: true, originalDatasetUnchanged: true, formalResultAndReportDirectoriesEmpty: true};
fs.writeFileSync(path.join(root, 'audit/2026-11-28/page-ten-where/integrity.json'), JSON.stringify(result, null, 2) + '\n');
console.log(JSON.stringify(result, null, 2));
