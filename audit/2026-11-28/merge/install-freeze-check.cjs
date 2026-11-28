const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const root = path.resolve(__dirname,'../../..');
const backend = path.join(root,'RSI/rsi-data-spring-boot');
const baseline = JSON.parse(fs.readFileSync(path.join(__dirname,'freeze-manifest.json')));
const hash = data => crypto.createHash('sha256').update(data).digest('hex');
const prefix = 'RSI/rsi-data-spring-boot/';
const entries = baseline.files.filter(e => e.path.includes('/Skill/Where/') || e.path.includes('/flow/Where/') ||
  e.path.endsWith('/WherePriorController.java') || e.path.endsWith('/wikisql_where_knowledge.tsx')).map(e => ({
    path:path.relative(backend,path.join(root,e.path)).replaceAll('\\','/'),
    frozenSha256:e.sha256,
    integratedSha256: e.path.endsWith('/WhereLlmSkillClient.java') ? hash(fs.readFileSync(path.join(root,e.path))) : e.sha256,
    permittedChange:e.path.endsWith('/WhereLlmSkillClient.java') ? 'Only post(ObjectNode) transport method; frozen prefix verified separately' : null
  }));
const provider = entries.find(e=>e.path.endsWith('WherePriorController.java'));
entries.push({...provider,path:provider.path.replace('where-prior/','core-integration/')});
const fixtureDir = path.join(backend,'core-test/src/test/resources/where'); fs.mkdirSync(fixtureDir,{recursive:true});
const fixture = fs.readFileSync(path.join(__dirname,'knowledge-view.json'));
fs.writeFileSync(path.join(fixtureDir,'knowledge-view.json'),fixture);
entries.push({path:'core-test/src/test/resources/where/knowledge-view.json',frozenSha256:hash(fixture),integratedSha256:hash(fixture),permittedChange:null});
const dir=path.join(backend,'algorithm-freeze'); fs.mkdirSync(dir,{recursive:true});
const manifest = {version:'where-formal-experiment-2026-11-28',baselineManifestSha256:hash(fs.readFileSync(path.join(__dirname,'freeze-manifest.json'))),
  policy:'No knowledge, prompts, atomic skills, stage order, inference or experiment changes; transport integration only',files:entries};
fs.writeFileSync(path.join(dir,'where-v1.json'),JSON.stringify(manifest,null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify({freezeEntries:entries.length}));
