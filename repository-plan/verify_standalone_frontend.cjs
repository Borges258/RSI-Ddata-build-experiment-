const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const net = require('node:net');
const root = path.resolve(__dirname, '..');
const { chromium } = require(process.env.REPRO_PLAYWRIGHT || path.join(os.homedir(), '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'));
const browserPath = process.env.REPRO_BROWSER || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const listening = port => new Promise(resolve => {
  const socket = net.connect({ host: '127.0.0.1', port });
  socket.setTimeout(500);
  socket.once('connect', () => { socket.destroy(); resolve(true); });
  socket.once('error', () => { socket.destroy(); resolve(false); });
  socket.once('timeout', () => { socket.destroy(); resolve(false); });
});
(async () => {
  if (await listening(30845)) throw new Error('Backend must be stopped for the frontend-alone acceptance.');
  const browser = await chromium.launch({ executablePath: browserPath, headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    const response = await page.goto('http://127.0.0.1:3000', { waitUntil: 'networkidle', timeout: 60000 });
    await page.waitForFunction(() => document.body.innerText.replace(/\s/g, '').includes('运行'), { timeout: 30000 });
    const svgCount = await page.locator('svg').count();
    if (response.status() !== 200 || svgCount < 1 || errors.length) throw new Error(JSON.stringify({ status: response.status(), svgCount, errors }));
    await page.screenshot({ path: path.join(root, 'publication/frontend-alone.png'), fullPage: true });
    const report = { result: 'PASS', backendAbsent: true, pageStatus: response.status(), runButtonPresent: true,
      svgCount, pageErrors: errors, runButtonClicked: false, realModelCalls: 0, browser: browser.version() };
    fs.writeFileSync(path.join(root, 'publication/frontend-browser-verification.json'), JSON.stringify(report, null, 2) + '\n');
    const verification = JSON.parse(fs.readFileSync(path.join(root, 'publication/verification.json'), 'utf8').replace(/^\uFEFF/, ''));
    verification.frontendAlone = report;
    fs.writeFileSync(path.join(root, 'publication/verification.json'), JSON.stringify(verification, null, 2) + '\n');
    console.log(JSON.stringify(report, null, 2));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
