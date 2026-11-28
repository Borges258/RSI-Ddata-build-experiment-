// Real page clicks. The backend is required to have LLM OFF throughout this test.
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const out = path.join(root, 'audit/2026-11-28/page-ten-where');
const preset = JSON.parse(fs.readFileSync(path.join(root, 'RSI/rsi-data-platform/src/xpages/Login/experiment/preset-ten.json')));
const playwright = require(path.join(os.homedir(), '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'));
const origin = process.env.TEN_TEST_ORIGIN || 'http://127.0.0.1:3000';
const endpoint = origin + '/dataTesting-core/api/engine/flow';
const healthUrl = origin + '/dataTesting-core/api/where-prior/health';
const stages = ['WHERE_CONDITION_EXTRACT', 'WHERE_MULTI_CONDITION_EXTRACT', 'WHERE_COMPLETENESS_CHECK', 'WHERE_COLUMN_MATCH',
  'WHERE_OPERATOR_RECOGNIZE', 'WHERE_VALUE_EXTRACT', 'WHERE_SCHEMA_VALUE_MATCH', 'WHERE_VALUE_NORMALIZE', 'WHERE_CONDITION_VALIDATE', 'WHERE_CONDITION_ASSEMBLE'];
const hash = value => crypto.createHash('sha256').update(JSON.stringify(value)).digest('hex');

async function load(page) {
  await page.goto(origin, {waitUntil: 'domcontentloaded', timeout: 120000});
  await page.getByText('等值比较 =', {exact: true}).waitFor({state: 'visible', timeout: 120000});
}
async function download(page, name) {
  const emitted = page.waitForEvent('download');
  await page.getByRole('button', {name: '下载结果 JSON'}).click();
  const item = await emitted;
  const file = path.join(out, name); await item.saveAs(file);
  return JSON.parse(fs.readFileSync(file, 'utf8'));
}
function taskOf(body, sample) {
  assert.equal(body.flowId, '@com.horsecoder.common.whuTalent.dataTesting.core/FLOW_RUN');
  const view = JSON.parse(body.params.structure);
  assert.equal(view.execution.flowId, '@com.horsecoder.common.whuTalent.dataTesting.core/WIKISQL_WHERE_GENERATION');
  const task = JSON.parse(view.execution.params.request);
  assert.equal(task.question, sample.question); assert.equal(task.table.id, sample.tableId);
  assert.deepEqual(Object.keys(task).sort(), ['knowledge', 'question', 'structure', 'table']);
  assert.ok(view.elements.length > 0); assert.equal(task.knowledge.activeTableId, sample.tableId);
  return task;
}

async function main() {
  const browser = await playwright.chromium.launch({channel: 'msedge', headless: true});
  try {
    const context = await browser.newContext({serviceWorkers: 'block', acceptDownloads: true});
    await context.route('**/*', route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort());
    const page = await context.newPage();
    const pageErrors = []; page.on('pageerror', error => pageErrors.push(error.message));
    await load(page);
    const actualHealth = await page.evaluate(async url => (await fetch(url)).json(), healthUrl);
    assert.equal(actualHealth.llmEnabled, false, 'Never run this verifier with real LLM enabled');
    let blockedPosts = 0;
    const observe = request => { if (request.url() === endpoint && request.method() === 'POST') blockedPosts++; };
    page.on('request', observe);
    await page.getByRole('button', {name: /^运\s*行$/}).click();
    await page.getByText(/大模型尚未启用或配置不完整/).waitFor({state: 'visible'});
    assert.equal(blockedPosts, 0); page.off('request', observe);
    await page.getByRole('button', {name: /^关\s*闭$/}).click();
    await page.getByRole('dialog').waitFor({state: 'hidden'});

    // Only the readiness GET is overridden. All ten POSTs reach the actual official backend.
    // Its provider is OFF, so these are rejection-path engineering tests, never inference.
    await page.route(healthUrl, route => route.fulfill({json: {...actualHealth, llmEnabled: true, llmConfigured: true}}));
    const actual = [];
    page.on('response', async response => {
      if (response.url() !== endpoint || response.request().method() !== 'POST') return;
      const request = response.request().postDataJSON();
      const body = await response.json();
      actual.push({request, response: body, httpStatus: response.status(), resourceType: response.request().resourceType()});
    });
    await page.getByRole('button', {name: /^运\s*行$/}).click();
    await page.getByText(/已处理 10 \/ 10 题/).waitFor({state: 'visible', timeout: 120000});
    const rejectedReport = await download(page, 'real-backend-model-disabled-report.json');
    assert.equal(actual.length, 10); assert.equal(rejectedReport.results.length, 10);
    assert.equal(rejectedReport.metrics.safeCompleted, 0);
    const backendEvidence = actual.map((item, index) => {
      const sample = preset.samples[index]; const task = taskOf(item.request, sample);
      assert.equal(item.httpStatus, 200); assert.equal(item.resourceType, 'xhr');
      const result = JSON.parse(item.response.data.value.result);
      assert.equal(result.status, 'FLOW_ERROR'); assert.equal(result.completed, false);
      assert.match(JSON.stringify(result.errors), /LLM_DISABLED/);
      // Backend intentionally retains only the algorithm's canonical knowledge fields.
      for (const key of ['version', 'activeTableId', 'atoms', 'patterns', 'relations']) {
        assert.deepEqual(result.request.knowledgeContext[key], task.knowledge[key]);
      }
      assert.equal(result.request.question, sample.question);
      assert.equal(rejectedReport.results[index].safeCompleted, false);
      return {exampleId: sample.exampleId, requestSha256: hash(item.request), httpStatus: item.httpStatus,
        resourceType: item.resourceType, status: result.status, stage: result.stage,
        frontendKnowledgeReceivedByBackend: true, modelCalls: 0};
    });
    // New page isolates the successful UI test from the real-backend event observer above.
    await page.close();
    const successPage = await context.newPage();
    successPage.on('pageerror', error => pageErrors.push(error.message));
    await successPage.route(healthUrl, route => route.fulfill({json: {status: 'READY', llmEnabled: true, llmConfigured: true}}));
    let syntheticCalls = 0, inFlight = 0;
    let enteredFirst, releaseFirst;
    const firstEntered = new Promise(resolve => { enteredFirst = resolve; });
    const firstReleased = new Promise(resolve => { releaseFirst = resolve; });
    await successPage.route(endpoint, async route => {
      assert.equal(++inFlight, 1, 'Sequential task submission');
      const sample = preset.samples[syntheticCalls++];
      const task = taskOf(route.request().postDataJSON(), sample);
      if (syntheticCalls === 1) { enteredFirst(); await firstReleased; }
      const stageResults = Object.fromEntries(stages.map(stage => [stage, {status: 'SUCCEEDED'}]));
      stageResults.WHERE_CONDITION_VALIDATE.valid = true;
      stageResults.WHERE_CONDITION_EXTRACT.modelCall = {model: preset.expectedModel, usage: {total_tokens: 1}, testFixture: true};
      const result = {status: 'SUCCEEDED', completed: true, halt: false, conds: sample.goldSql.conds,
        request: {...task, stageResults}, testFixture: 'synthetic UI verification, not a model prediction'};
      await new Promise(resolve => setTimeout(resolve, 30)); inFlight--;
      await route.fulfill({json: {status: 200, result: true, data: {value: {result: JSON.stringify(result)}}}});
    });
    await load(successPage);
    await successPage.getByRole('button', {name: /^运\s*行$/}).click();
    await firstEntered;
    // A second DOM click while running must not start a second batch.
    await successPage.getByRole('button', {name: /^运\s*行$/}).evaluate(button => button.click());
    releaseFirst();
    await successPage.getByText(/已处理 10 \/ 10 题/).waitFor({state: 'visible', timeout: 30000});
    const report = await download(successPage, 'synthetic-ui-test-report.json');
    assert.equal(syntheticCalls, 10); assert.equal(report.metrics.safeCompleted, 10); assert.equal(report.metrics.exact, 10);
    assert.equal(report.results.length, 10); assert.ok(report.results.every(row => row.response.testFixture));
    assert.equal(pageErrors.length, 0, pageErrors.join('\n'));
    const result = {result: 'PASS', browserVersion: browser.version(), pageUrl: origin,
      actualPageButtonClicked: true, modelDisabledGateBlocksAllTasks: true,
      realBackendTest: {readinessGetOverriddenForTestOnly: true, providerActuallyDisabled: true,
        endpoint, officialFlowRequests: 10, outcomes: '10 FLOW_ERROR / LLM_DISABLED; 0 successful inference', samples: backendEvidence},
      successUiTest: {responseSource: 'synthetic route fixtures', requests: 10, duplicateClickIgnored: true,
        resultsShown: true, jsonDownloadVerified: true}, pageErrors, realModelCalls: 0, formalExperimentsStarted: 0};
    fs.writeFileSync(path.join(out, 'browser-verification.json'), JSON.stringify(result, null, 2) + '\n');
    console.log(JSON.stringify({...result, realBackendTest: {...result.realBackendTest, samples: undefined}}, null, 2));
    await context.close();
  } finally { await browser.close(); }
}
main().catch(error => {console.error(error.stack); process.exitCode = 1;});
