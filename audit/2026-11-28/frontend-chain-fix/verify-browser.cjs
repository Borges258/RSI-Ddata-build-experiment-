const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {BrowserSession} = require('../../../dataset/WikiSQL_Where/experiment/browser_worker.cjs');
const prefix = '@com.horsecoder.common.whuTalent.dataTesting.core/';
async function main() {
  const session = await BrowserSession.open({platformUrl: 'http://127.0.0.1:3000', concurrency: 2, timeout: 30,
    playwrightModule: 'C:/Users/Borges/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright',
    browserExecutable: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
  try {
    const health = await session.health();
    assert.equal(health.llmEnabled, false, 'No provider calls permitted in engineering verification');
    const generic = await session.probe({id: 'generic', elements: [], links: [],
      execution: {flowId: '@cn.edu.whu/FLOW_ADD_ABS', params: {num1: -8, num2: 3}}});
    assert.equal(generic.response.data.value.result, '5.0');
    const knowledgeOnly = await session.probe({id: 'knowledge-only', elements: [], links: []});
    assert.equal(JSON.parse(knowledgeOnly.response.data.value.result).status, 'INPUT_REQUIRED');
    const table = {id: 'browser-engineering-fixture', header: ['City', 'Population'], types: ['text', 'real'], rows: [['Alpha', 50], ['Beta', 150]]};
    const arms = await Promise.all(['E1', 'E2', 'E3'].map(async arm => {
      const returned = await session.run({arm, question: 'Which cities have population greater than 100?', table});
      assert.equal(returned.request.flowId, prefix + 'FLOW_RUN');
      const outer = JSON.parse(returned.request.params.structure);
      const task = JSON.parse(outer.execution.params.request);
      assert.equal(task.question, 'Which cities have population greater than 100?');
      if (arm === 'E2') {
        assert.deepEqual(task.knowledgeContext.atoms, []);
        assert.deepEqual(outer.elements, []);
      } else {
        assert.ok(outer.elements.length > 0);
        assert.ok(task.knowledge.atoms.length > 0);
        if (arm === 'E3') assert.equal(JSON.parse(task.structure).elements.length, outer.elements.length);
      }
      const response = JSON.parse(returned.response.data.value.result);
      if (arm === 'E1') assert.equal(response.errorCode, 'LLM_DISABLED');
      else {
        assert.equal(response.status, 'FLOW_ERROR');
        assert.ok(JSON.stringify(response).includes('LLM_DISABLED'));
      }
      assert.equal(returned.evidence.resourceType, 'xhr');
      assert.equal(returned.evidence.httpStatus, 200);
      return {arm, ...returned};
    }));
    const evidence = {scope: 'real Edge platform page + original frontend flowRun/Axios + Next proxy + official transactional AppStarter',
      frontend: session.metadata, health, generic, knowledgeOnly, arms,
      modelCalls: 0, experimentSamples: 0, syntheticOnly: true};
    fs.writeFileSync(path.join(__dirname, 'browser-evidence.json'), JSON.stringify(evidence, null, 2) + '\n');
    console.log(JSON.stringify({result: 'PASS', browser: session.metadata.browserVersion, genericResult: '5.0',
      arms: arms.map(item => ({arm: item.arm, httpStatus: item.evidence.httpStatus,
        result: JSON.parse(item.response.data.value.result).status || 'LLM_DISABLED'})), modelCalls: 0, experimentSamples: 0}));
  } finally { await session.close(); }
}
main().catch(error => { console.error(error.stack); process.exitCode = 1; });
