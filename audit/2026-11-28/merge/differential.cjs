const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {spawnSync} = require('node:child_process');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const root = path.resolve(__dirname,'../../..');
const backend = path.join(root,'RSI/rsi-data-spring-boot');
const reports=path.join(backend,'core-test/target/surefire-reports');
const report = fs.readFileSync(path.join(reports,fs.existsSync(path.join(reports,'TEST-TestSuite.xml')) ? 'TEST-TestSuite.xml' : 'TEST-com.horsecoder.agentlab.whereprior.WhereScaffoldIntegrationTest.xml'),'utf8');
const raw = report.match(/<property name="(?:surefire.test.class.path|java.class.path)" value="([^"]+)"/)[1];
const cp = raw.replaceAll('&amp;','&').replaceAll('&quot;','"').split(';').filter(p=>p && fs.existsSync(p));
const jdk=path.join(root,'tools/jdk8/bin');
const urls=cp.map(p=>pathToFileURL(fs.statSync(p).isDirectory()?p+path.sep:p).href).join(' ');
// Java 8's command length limit is avoided with a standard JAR Class-Path manifest.
let text='Class-Path: '+urls, lines=[];
while(text.length>70) {lines.push(text.slice(0,70)); text=' '+text.slice(70);}
lines.push(text);
const manifest=path.join(__dirname,'test-classpath.mf');
fs.writeFileSync(manifest,'Manifest-Version: 1.0\r\n'+lines.join('\r\n')+'\r\n\r\n');
const shim=path.join(__dirname,'test-classpath.jar');
function run(exe,args,log) {
 const result=spawnSync(path.join(jdk,exe),args,{cwd:backend,windowsHide:true,encoding:'utf8',maxBuffer:32*1024*1024,
   env:{...process.env,WHERE_PRIOR_SKILL_URL:'http://127.0.0.1:31845/api/where-prior/skill'},timeout:90000});
 fs.writeFileSync(path.join(__dirname,log),(result.stdout||'')+(result.stderr||''));
 if(result.error || result.status!==0) throw new Error(`${exe} failed (${result.status}): ${result.error||''}. See ${log}`);
}
run('jar.exe',['cfm',shim,manifest],'classpath-jar.log');
const source=path.join(__dirname,'frozen/RSI/rsi-data-spring-boot/core-flow/src/main/java/com/horsecoder/common/whuTalent/core/flow/Skill/Where');
const classes=path.join(__dirname,'baseline-classes'); fs.mkdirSync(classes,{recursive:true});
const quote=p=>'"'+p.replaceAll('\\','/')+'"';
const compileArgs=path.join(__dirname,'baseline-javac.args');
fs.writeFileSync(compileArgs,['-encoding UTF-8','-parameters','-cp '+quote(cp.join(';')),'-d '+quote(classes),
 ...fs.readdirSync(source).filter(f=>f.endsWith('.java')).map(f=>quote(path.join(source,f)))].join('\n'));
run('javac.exe',['@'+compileArgs],'baseline-compile.log');
run('java.exe',['-Dfile.encoding=UTF-8','-Dwhere.snapshot.output='+path.join(__dirname,'baseline-snapshot.json'),
 '-Dwhere.knowledge.fixture='+path.join(__dirname,'knowledge-view.json'),'-cp',classes+';'+shim,
 'org.testng.TestNG','-testclass','com.horsecoder.agentlab.whereprior.WhereScaffoldIntegrationTest',
 '-d',path.join(__dirname,'baseline-test-reports')],'baseline-execution.log');
const baseline=JSON.parse(fs.readFileSync(path.join(__dirname,'baseline-snapshot.json')));
const integrated=JSON.parse(fs.readFileSync(path.join(__dirname,'integrated-snapshot.json')));
assert.deepEqual(integrated,baseline,'Frozen and integrated results/prompts differ');
const result={equal:true,scenarios:Object.keys(baseline).filter(k=>k!=='providerPayloads'),
 providerCalls:baseline.providerPayloads.length,
 payloadSha256:crypto.createHash('sha256').update(JSON.stringify(baseline.providerPayloads)).digest('hex'),
 scope:'Real AppStarter and Flow events. Baseline uses all original frozen Where classes and HTTP transport; integrated uses in-process gateway. Provider and DB are deterministic test doubles.'};
fs.writeFileSync(path.join(__dirname,'differential-result.json'),JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify(result));
