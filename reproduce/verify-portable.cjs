// Verify the delivered source frontend and its model-disabled Run-button gate.
const fs=require('node:fs');
const path=require('node:path');
const os=require('node:os');
const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const root=path.resolve(process.env.PORTABLE_TEST_ROOT || path.join(__dirname,'../delivery/ten check/RSI'));
const sha=file=>crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const playwright=require(process.env.REPRO_PLAYWRIGHT || path.join(os.homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'));
async function main(){
  const manifest=JSON.parse(fs.readFileSync(path.join(root,'package-manifest.json'),'utf8'));
  let sources=0;
  for(const [relative,expected] of Object.entries(manifest.source_sha256)){
    assert.equal(sha(path.join(root,relative)),expected,relative);
    assert.equal(sha(path.resolve(__dirname,'..',relative)),expected,'Workspace source: '+relative);
    sources++;
  }
  assert.equal(sha(path.join(root,'backend/core-starter.jar')),manifest.jar_sha256);
  for(const [relative,expected] of Object.entries(manifest.runtime_sha256)) assert.equal(sha(path.join(root,relative)),expected,relative);
  assert.equal(fs.existsSync(path.join(root,'RSI/rsi-data-platform/out')),false);
  assert.equal(fs.existsSync(path.join(root,'.env')),false);
  const links=JSON.parse(fs.readFileSync(path.join(root,'dependency-links.json'),'utf8'));
  for(const entry of links){
    const actual=fs.realpathSync(path.join(root,entry.link));
    const expected=fs.realpathSync(path.join(root,entry.target));
    assert.equal(actual,expected);
    assert.ok(actual.toLowerCase().startsWith((root+path.sep).toLowerCase()));
  }
  const ready=JSON.parse(fs.readFileSync(path.join(root,'run/readiness.json'),'utf8').replace(/^\uFEFF/,''));
  assert.equal(ready.llmEnabled,false); assert.equal(ready.officialFlowResult,'5.0');
  const browser=await playwright.chromium.launch({channel:'msedge',headless:true});
  try{
    const page=await browser.newPage();
    const response=await page.goto(ready.url,{waitUntil:'domcontentloaded',timeout:120000});
    assert.equal(response.status(),200);
    await page.getByText('等值比较 =',{exact:true}).waitFor({state:'visible',timeout:120000});
    let tasks=0; page.on('request',request=>{if(request.url().endsWith('/api/engine/flow')&&request.method()==='POST')tasks++;});
    await page.getByRole('button',{name:/^运\s*行$/}).click();
    await page.getByRole('dialog').waitFor({state:'visible'});
    await page.getByText(/大模型尚未启用或配置不完整/).waitFor({state:'visible'});
    assert.equal(tasks,0);
    const evidence={result:'PASS',packageRoot:root,sourceFilesMatchWorkspace:sources,
      localDependencyLinks:links.length,runtimesAndJarHashVerified:true,noAuthorEnv:true,
      frontendMode:'real Next dev source runtime',actualPageButtonClicked:true,
      disabledModelBlocksExperiment:true,officialStartupFlowResult:ready.officialFlowResult,
      browserVersion:browser.version(),pageUrl:page.url(),httpStatus:response.status(),modelCalls:0};
    const output=path.resolve(__dirname,'../delivery/validation');fs.mkdirSync(output,{recursive:true});
    fs.writeFileSync(path.join(output,'where-ten-package-browser.json'),JSON.stringify(evidence,null,2)+'\n');
    console.log(JSON.stringify(evidence,null,2));
  }finally{await browser.close();}
}
main().catch(error=>{console.error(error.stack);process.exitCode=1;});
