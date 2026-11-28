// Synthetic engineering check only; no dataset is read and no model is invoked.
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const assert = require('node:assert/strict');
const {BrowserSession} = require('../dataset/WikiSQL_Where/experiment/browser_worker.cjs');

async function main() {
  const cache = path.join(os.homedir(), '.cache/codex-runtimes/codex-primary-runtime/dependencies');
  const session = await BrowserSession.open({
    platformUrl: process.env.REPRO_PLATFORM_URL || 'http://127.0.0.1:3000', concurrency: 1, timeout: 30,
    playwrightModule: process.env.REPRO_PLAYWRIGHT || path.join(cache, 'node/node_modules/playwright'),
    browserChannel: 'msedge', ...(process.env.REPRO_BROWSER ? {browserExecutable: process.env.REPRO_BROWSER} : {}),
  });
  try {
    const health = await session.health();
    assert.equal(health.status, 'READY');
    const math = await session.probe({id: 'reproduction-synthetic-math', elements: [], links: [],
      execution: {flowId: '@cn.edu.whu/FLOW_ADD_ABS', params: {num1: -8, num2: 3}}});
    assert.equal(math.response.data.value.result, '5.0');
    assert.equal(math.evidence.resourceType, 'xhr');
    const arms = [];
    // Where probes are strictly forbidden when the backend could call a model.
    if (health.llmEnabled === false) {
      const table = {id: 'reproduction-synthetic-table', header: ['City', 'Population'], types: ['text', 'real'],
        rows: [['Alpha', 50], ['Beta', 150]]};
      for (const arm of ['E1', 'E2', 'E3']) {
        const returned = await session.run({arm, question: 'Which cities have population greater than 100?', table});
        const response = JSON.parse(returned.response.data.value.result);
        assert.ok(JSON.stringify(response).includes('LLM_DISABLED'));
        assert.equal(returned.evidence.httpStatus, 200);
        assert.equal(returned.evidence.resourceType, 'xhr');
        if (arm === 'E3') {
          const canvas = JSON.parse(returned.request.params.structure);
          const task = JSON.parse(canvas.execution.params.request);
          assert.deepEqual(response.request.knowledge, task.knowledge);
          assert.ok(response.request.knowledgeContext.atoms.length > 0);
        }
        arms.push({arm, response, request: returned.request, evidence: returned.evidence});
      }
    }
    const result = {result: 'PASS', syntheticOnly: true, modelCalls: 0, experimentSamples: 0,
      health, frontend: session.metadata, math, arms,
      whereProbes: health.llmEnabled === false ? 'passed at disabled-model boundary' : 'skipped because LLM is enabled'};
    const output = path.join(__dirname, '.runtime');
    fs.mkdirSync(output, {recursive: true});
    fs.writeFileSync(path.join(output, 'browser-check.json'), JSON.stringify(result, null, 2) + '\n');
    console.log(JSON.stringify({result: result.result, math: '5.0', whereProbes: result.whereProbes,
      browser: session.metadata.browserVersion, modelCalls: 0, experimentSamples: 0}, null, 2));
  } finally { await session.close(); }
}
main().catch(error => { console.error(error.stack); process.exitCode = 1; });
