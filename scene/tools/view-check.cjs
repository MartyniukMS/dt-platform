// ViewAcceptanceTest (FR-04, системний рівень): чи показує 3D-сцена давність даних.
// Запуск з каталогу scene: node tools/view-check.cjs <секунд> > ../results/view-check.json
// (puppeteer: npm i -g puppeteer або змінна PUP зі шляхом до пакета).
// Двічі на секунду читає з HUD сцени давність, ознаку stale і температуру хотенда.
// Сценарій: емулятор працює → зупиняється; давність має стати червоною (> 2 с),
// а значення — лишитися останніми відомими.
const puppeteer = require(process.env.PUP || 'puppeteer');
(async () => {
  const seconds = Number(process.argv[2] || 25);
  const b = await puppeteer.launch({ headless: 'new', args: ['--enable-gpu', '--use-angle=d3d11',
    '--ignore-gpu-blocklist'] });
  const p = await b.newPage();
  await p.setViewport({ width: 1280, height: 720 });
  await p.goto('http://localhost:8090/scene/?view=near', { waitUntil: 'domcontentloaded' });
  const start = Date.now(), samples = [];
  while (Date.now() - start < seconds * 1000) {
    samples.push(await p.evaluate(() => {
      const age = document.getElementById('age');
      const row = [...document.querySelectorAll('#vals tr')].find((r) => /хотенд/i.test(r.textContent));
      return { t: Date.now(), age: parseFloat(age.textContent), stale: age.className === 'stale',
        hotend: row ? parseFloat(row.cells[1].textContent) : null };
    }));
    await new Promise((r) => setTimeout(r, 500));
  }
  console.log(JSON.stringify(samples));
  await b.close();
})();
