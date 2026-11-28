const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname,'../../..');
const backend = 'rsi-data-spring-boot';
function copyTree(src,dest) {
  fs.mkdirSync(dest,{recursive:true});
  for (const item of fs.readdirSync(src,{withFileTypes:true})) {
    const from = path.join(src,item.name), to = path.join(dest,item.name);
    if(item.isDirectory()) copyTree(from,to); else fs.copyFileSync(from,to);
  }
}
for (const rel of ['core-flow/src/main/java/com/horsecoder/common/whuTalent/core/flow/Skills',
  'core-flow/src/main/resources/flow/Skills']) {
  copyTree(path.join(root,'Absolute_Prototype',backend,rel),path.join(root,'RSI',backend,rel));
}
const orchestration = 'core-flow/src/main/resources/flow/Orchestration/flow-add-abs.json';
fs.copyFileSync(path.join(root,'Absolute_Prototype',backend,orchestration),path.join(root,'RSI',backend,orchestration));
// Keep the preexisting alternative definition as a historical file but remove its duplicate registration.
const alternative = path.join(root,'RSI',backend,'core-flow/src/main/resources/flow/skill/flow-add.json');
fs.copyFileSync(alternative,path.join(__dirname,'original-flow-add.json'));
fs.unlinkSync(alternative);
// Exact prototype page, except for the knowledge fixture import and its setView argument.
const page = 'rsi-data-platform/src/xpages/Login/index.tsx';
const original = fs.readFileSync(path.join(root,'Absolute_Prototype',page),'utf8');
fs.writeFileSync(path.join(root,'RSI',page),original
  .replace("import { user_favorites_display } from './test/user_favorites_display';",
    "import { wikisql_where_knowledge } from './test/wikisql_where_knowledge';")
  .replace('setView(diagramRef, user_favorites_display);','setView(diagramRef, wikisql_where_knowledge);'));
const run = 'rsi-data-platform/src/flows/com.horsecoder.common.whuTalent.dataTesting.core/Run/index.ts';
fs.copyFileSync(path.join(root,'Absolute_Prototype',run),path.join(root,'RSI',run));
// Relocate provider implementation without changing a byte (including all prompts/validation).
const provider = 'src/main/java/com/horsecoder/agentlab/whereprior/WherePriorController.java';
const to = path.join(root,'RSI',backend,'core-integration',provider);
fs.mkdirSync(path.dirname(to),{recursive:true});
fs.copyFileSync(path.join(root,'RSI',backend,'where-prior',provider),to);
console.log('Restored prototype abilities/page/request; copied frozen provider into core-integration.');
