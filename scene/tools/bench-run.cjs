// Запуск з каталогу scene: node tools/bench-run.cjs 'bench=30&label=before' ../results/perf-before.json [trace.json]
// (puppeteer: npm i -g puppeteer або змінна PUP зі шляхом до пакета)
// node bench.cjs <query> <out.json> [trace.json] — прогін bench.js у Chromium з ГП:
// вимкнений кеш (Network) і уповільнення ЦП 6× (CPU throttling), як у DevTools
const puppeteer = require(process.env.PUP || 'puppeteer');
const fs = require('fs');
(async () => {
  const [q, out, trace] = process.argv.slice(2);
  const b = await puppeteer.launch({ headless: 'new', args: ['--enable-gpu', '--use-angle=d3d11',
    '--ignore-gpu-blocklist', '--window-size=1920,1080'] });
  const p = await b.newPage();
  await p.setViewport({ width: 1920, height: 1080 });
  const cdp = await p.createCDPSession();
  await cdp.send('Network.enable');
  await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: Number(process.env.THROTTLE || 6) });
  let result = null;
  p.on('console', (m) => { const t = m.text(); if (t.startsWith('{') && t.includes('"label"')) result = t; });
  p.on('pageerror', (e) => console.log('[pageerror]', e.message));
  await p.goto('http://localhost:8090/scene/?' + q, { waitUntil: 'domcontentloaded' });
  if (trace) {                               // 5 с запису панелі Performance
    await new Promise((r) => setTimeout(r, 10000));
    await p.tracing.start({ path: trace, categories: ['devtools.timeline', 'disabled-by-default-devtools.timeline', 'gpu', 'disabled-by-default-devtools.timeline.frame'] });
    await new Promise((r) => setTimeout(r, 5000));
    await p.tracing.stop();
  }
  for (let i = 0; i < 240 && !result; i++) await new Promise((r) => setTimeout(r, 500));
  if (result) { fs.writeFileSync(out, result + '\n'); console.log(result); } else console.log('немає результату');
  await b.close();
})();
