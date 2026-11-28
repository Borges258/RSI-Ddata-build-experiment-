// This is the only permitted source edit in the frozen Where algorithm package.
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname,'../../..');
const rel = 'RSI/rsi-data-spring-boot/core-flow/src/main/java/com/horsecoder/common/whuTalent/core/flow/Skill/Where/WhereLlmSkillClient.java';
const baseline = fs.readFileSync(path.join(__dirname,'frozen',rel),'utf8');
const start = baseline.indexOf('    private static ObjectNode post(ObjectNode input) {');
if(start < 0 || !baseline.substring(start).trimEnd().endsWith('}\n}')) throw new Error('Unexpected transport method layout');
const replacement = '    private static ObjectNode post(ObjectNode input) {\n'
  + '        return com.horsecoder.common.whuTalent.core.flow.adapter.WhereSkillTransport.post(input);\n'
  + '    }\n}\n';
fs.writeFileSync(path.join(root,rel),baseline.substring(0,start)+replacement);
console.log('Replaced only post transport method. Every preceding byte remains unchanged.');
