const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname,'../../..');
const hash = data => crypto.createHash('sha256').update(data).digest('hex');
const read = rel => fs.readFileSync(path.join(root,rel));
const frozen = JSON.parse(fs.readFileSync(path.join(__dirname,'freeze-manifest.json')));
const backend = 'RSI/rsi-data-spring-boot/';
const manifest = JSON.parse(read(backend+'algorithm-freeze/where-v1.json'));
assert.equal(hash(fs.readFileSync(path.join(__dirname,'freeze-manifest.json'))),manifest.baselineManifestSha256,'Original freeze manifest is immutable');
const checked=[];
for(const entry of manifest.files) {
 const rel=path.posix.normalize(backend+entry.path);
 assert.equal(hash(read(rel)),entry.integratedSha256,rel); checked.push(rel);
}
const client=backend+'core-flow/src/main/java/com/horsecoder/common/whuTalent/core/flow/Skill/Where/WhereLlmSkillClient.java';
const original=fs.readFileSync(path.join(__dirname,'frozen',client),'utf8');
const current=read(client).toString('utf8');
const marker='    private static ObjectNode post(ObjectNode input) {';
assert.equal(current.slice(0,current.indexOf(marker)),original.slice(0,original.indexOf(marker)),'Every algorithm byte before the transport method must be frozen');
assert.equal(current.slice(current.indexOf(marker)),marker+'\n        return com.horsecoder.common.whuTalent.core.flow.adapter.WhereSkillTransport.post(input);\n    }\n}\n');
// User-authorized dataset restart: the original experiment tree is now a read-only backup.
const archivedExperimentPath = rel => rel.startsWith('dataset/WikiSQL_Where/')
  ? rel.replace('dataset/WikiSQL_Where/','dataset/WikiSQL_Where_bak/') : rel;
for(const entry of frozen.experiments) assert.equal(hash(read(archivedExperimentPath(entry.path))),entry.sha256,entry.path);
const inventory=JSON.parse(read('audit/2026-11-28/source-inventory-before.json'));
let prototypes=0, visual=0, frontend=0;
for (const [project,files] of Object.entries(inventory)) {
 if (project.startsWith('Absolute_Prototype/') || project==='RSI/rsi-data-visual') for(const [rel,digest] of Object.entries(files)) {
   assert.equal(hash(read(project+'/'+rel)),digest,project+'/'+rel);
   project.startsWith('Absolute_Prototype/') ? prototypes++ : visual++;
 }
}
const page='rsi-data-platform/src/xpages/Login/index.tsx';
const prototype=read('Absolute_Prototype/'+page).toString('utf8');
assert.equal(read('RSI/'+page).toString('utf8'),prototype
  .replace("import { user_favorites_display } from './test/user_favorites_display';", "import { wikisql_where_knowledge } from './test/wikisql_where_knowledge';")
  .replace('setView(diagramRef, user_favorites_display);','setView(diagramRef, wikisql_where_knowledge);'));
for(const [rel,digest] of Object.entries(inventory['Absolute_Prototype/rsi-data-platform'])) {
 if (!(rel.startsWith('src/') || rel.startsWith('app/'))) continue;
 if(rel==='src/xpages/Login/index.tsx') continue;
 assert.equal(hash(read('RSI/rsi-data-platform/'+rel)),digest,rel); frontend++;
}
function walk(dir) { return fs.readdirSync(dir,{withFileTypes:true}).flatMap(e=>e.isDirectory()?walk(path.join(dir,e.name)):[path.join(dir,e.name)]); }
const source=path.join(root,backend,'core-flow/src/main');
const files=walk(source);
const flows=files.filter(p=>p.endsWith('.json')).map(p=>JSON.parse(fs.readFileSync(p,'utf8')));
const events=files.filter(p=>p.endsWith('.java')).flatMap(p=>{
 const text=fs.readFileSync(p,'utf8').replace(/\/\*[\s\S]*?\*\/|\/\/[^\r\n]*/g,'');
 return [...text.matchAll(/@Flow\("([^"\r\n]+)"\)/g)].map(m=>m[1]);
});
assert.equal(new Set(flows.map(f=>f.id)).size,flows.length,'No duplicate flow IDs');
assert.equal(new Set(events).size,events.length,'No duplicate event IDs');
for(const flow of flows) for(const node of flow.nodes||[]) {
 if(node.type==='flow') assert.ok(flows.some(f=>f.id===node.reference),node.reference);
 if(node.type==='event') assert.ok(events.includes(node.reference),node.reference);
}
const result={frozenEntries:checked.length,clientAlgorithmPrefixUnchanged:true,onlyTransportReplaced:true,
 experimentFilesUnchanged:frozen.experiments.length,archivedExperimentRoot:'dataset/WikiSQL_Where_bak',prototypeFilesUnchanged:prototypes,
 visualFilesUnchanged:visual,frontendSourceFilesMatchPrototype:frontend,pageOnlyKnowledgeReplacement:true,
 flows:flows.length,events:events.length,duplicateRegistrations:0,danglingReferences:0};
fs.writeFileSync(path.join(__dirname,'integrity-result.json'),JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify(result));
