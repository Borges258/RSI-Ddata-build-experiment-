const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const net=require('node:net');
(async()=>{
  const root='F:/Agent_LAB/RSI/rsi-data-spring-boot';
  const base='http://127.0.0.1:3000/dataTesting-core';
  const prefix='@com.horsecoder.common.whuTalent.dataTesting.core/';
  const post=(url,body)=>fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:AbortSignal.timeout(20000)});
  const health=await (await fetch(base+'/api/where-prior/health')).json();
  assert.equal(health.status,'READY');
  assert.equal(health.llmEnabled,false,'Final runtime verification must not make another model call');
  const task=(flowId,params)=>({flowId:prefix+'FLOW_RUN',params:{structure:JSON.stringify({id:'final-runtime-check',elements:[],links:[],execution:{flowId,params}})}});
  const generic=await (await post(base+'/api/engine/flow',task('@cn.edu.whu/FLOW_ADD_ABS',{num1:-8,num2:3}))).json();
  assert.equal(generic.data.value.result,'5.0');
  const e1=await (await post(base+'/api/engine/flow',task(prefix+'WHERE_PRIOR_PARSE',{request:JSON.stringify({question:'Which city is Alpha?',table:{id:'final-table',headers:['City'],types:['text'],rows:[['Alpha']]},knowledge:{version:'wikisql-where-prior-v1',activeTableId:'final-table',atoms:[],patterns:[],relations:[]}})}))).json();
  assert.equal(JSON.parse(e1.data.value.result).errorCode,'LLM_DISABLED');
  const graphOnly=await (await post(base+'/api/engine/flow',{flowId:prefix+'FLOW_RUN',params:{structure:JSON.stringify({elements:[],links:[]})}})).json();
  assert.equal(JSON.parse(graphOnly.data.value.result).status,'INPUT_REQUIRED');
  const retiredRoutes={};
  for(const route of ['parse','prepare','skill']){
    const response=await post(base+'/api/where-prior/'+route,{});
    retiredRoutes[route]=response.status;
    assert.equal(response.status,404,route+' is still publicly exposed');
  }
  const obsolete=JSON.parse(fs.readFileSync(path.join(__dirname,'obsolete-paths-manifest.json'),'utf8').replace(/^\uFEFF/,''));
  for(const file of obsolete) assert.equal(fs.existsSync(file.path),false,file.path);
  const retiredPortOpen=await new Promise(resolve=>{
    const socket=net.connect({host:'127.0.0.1',port:18086});
    socket.setTimeout(2000);
    socket.once('connect',()=>{socket.destroy();resolve(true)});
    socket.once('error',()=>resolve(false));
    socket.once('timeout',()=>{socket.destroy();resolve(false)});
  });
  assert.equal(retiredPortOpen,false);
  const jar=path.join(root,'core-starter/target/core-starter-1.0.0-executable.jar');
  const evidence={officialExecutableSha256:crypto.createHash('sha256').update(fs.readFileSync(jar)).digest('hex'),genericFlowThroughPlatform:'5.0',E1FlowRegistered:true,E1ModelDisabled:true,graphOnlyStatus:'INPUT_REQUIRED',retiredBusinessRoutes:retiredRoutes,obsoleteFilesAbsent:obsolete.length,standalone18086Listening:false,additionalProviderCalls:0};
  fs.writeFileSync(path.join(__dirname,'final-runtime-evidence.json'),JSON.stringify(evidence,null,2)+'\n');
  console.log(JSON.stringify(evidence,null,2));
})().catch(error=>{console.error(error);process.exitCode=1});
