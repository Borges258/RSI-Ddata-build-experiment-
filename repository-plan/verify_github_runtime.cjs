const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const assert = require('node:assert/strict');
const { chromium } = require(process.env.REPRO_PLAYWRIGHT || path.join(os.homedir(), '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'));
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.REPRO_BROWSER || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true });
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    const response = await page.goto('http://127.0.0.1:3000', { waitUntil: 'networkidle', timeout: 60000 });
    assert.equal(response.status(), 200);
    await page.waitForFunction(() => document.body.innerText.replace(/\s/g, '').includes('运行'));
    const check = await page.evaluate(async () => {
      const base = '/dataTesting-core/api';
      const health = await (await fetch(base + '/where-prior/health')).json();
      const body = { flowId: '@com.horsecoder.common.whuTalent.dataTesting.core/FLOW_RUN', params: { structure: JSON.stringify({ id: 'github-release-smoke', elements: [], links: [], execution: { flowId: '@cn.edu.whu/FLOW_ADD_ABS', params: { num1: -8, num2: 3 } } }) } };
      const flow = await (await fetch(base + '/engine/flow', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })).json();
      return { health, result: flow.data.value.result };
    });
    assert.equal(check.health.status, 'READY');
    assert.equal(check.health.llmEnabled, false);
    assert.equal(check.result, '5.0');
    assert.deepEqual(errors, []);
    const report = { result: 'PASS', startup: 'complete publication project.ps1 up', frontend: 'real Next dev source / HTTP 200', browser: browser.version(), pageErrors: errors, route: 'browser -> /dataTesting-core/api/engine/flow -> /api/engine/flow -> FLOW_RUN', genericFlowResult: check.result, llmEnabled: false, realModelCalls: 0, runButtonClicked: false, formalExperimentsStarted: 0 };
    fs.writeFileSync(path.join(__dirname, '../publication/github-runtime-verification.json'), JSON.stringify(report, null, 2) + '\n');
    console.log(JSON.stringify(report, null, 2));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
