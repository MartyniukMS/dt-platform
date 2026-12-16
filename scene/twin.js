// Прив’язка стану двійника до елементів сцени за таблицею binding.json
import * as THREE from 'three';

const $ = (id) => document.getElementById(id);

export async function bindTwin(station) {
  const cfg = await (await fetch('binding.json')).json();
  const color = new THREE.Color(), offset = new THREE.Vector3();
  let sourceTs = 0;                      // час відліку на джерелі, мс
  $('thing').textContent = cfg.thing;
  for (const b of cfg.bindings)
    $('vals').insertAdjacentHTML('beforeend', `<tr><td>${b.title}</td>` +
      `<td id="${b.node}">—</td><td>${b.unit}</td></tr>`);
  $('vals').insertAdjacentHTML('beforeend',
    '<tr><td>Голівка X, Y / стіл Z</td><td id="xyz">—</td><td>мм</td></tr>');

  function apply(thing) {                // новий стан двійника → сцена
    const f = thing.features ?? {};
    let bound = 0;
    for (const b of cfg.bindings) {
      const v = f[b.feature]?.properties?.[b.property];
      if (v === undefined) continue;
      $(b.node).textContent = v.toFixed(2);
      const x = THREE.MathUtils.clamp((v - b.min) / (b.max - b.min), 0, 1);
      color.setHSL(0.33 * (1 - x), 0.8, 0.45);   // зелений → червоний
      if (station.paint(cfg.unit, b.node, color)) bound++;
    }
    $('bound').textContent = `${bound} з ${cfg.bindings.length}`;
    const m = f[cfg.motion.feature]?.properties;  // положення голівки й столу
    if (m?.x !== undefined) {
      const [cx, cy] = cfg.motion.center, mv = (ids, v) =>
        ids.forEach((id) => station.move(cfg.unit, id, v));
      mv(cfg.motion.head, offset.set((m.x - cx) / 1000, 0, (cy - m.y) / 1000));
      mv(cfg.motion.beam, offset.set(0, 0, (cy - m.y) / 1000));
      mv(cfg.motion.bed, offset.set(0, -m.z / 1000, 0));
      $('xyz').textContent = `${m.x.toFixed(0)}, ${m.y.toFixed(0)} / ${m.z.toFixed(1)}`;
    }
    const job = f.job?.properties;
    if (job) $('job').textContent = `${job.state}, шар ${job.layer}, ${job.progress.toFixed(1)} %`;
    if (thing._revision !== undefined) $('rev').textContent = thing._revision;
    sourceTs = f.sync?.properties?.ts ?? sourceTs;
  }

  const api = '/api/2/things';           // проксі web: лише читання
  fetch(`${api}/${cfg.thing}?fields=features,_revision`).then((r) => r.json()).then(apply);
  const events = new EventSource(`${api}?ids=${cfg.thing}&fields=features,_revision`);
  events.onmessage = (e) => { if (e.data) apply(JSON.parse(e.data)); };
  setInterval(() => {                    // давність даних, 4 рази на секунду
    if (!sourceTs) return;
    const age = (Date.now() - sourceTs) / 1000;
    $('age').textContent = `${age.toFixed(1)} с`;
    $('age').className = age < 2 ? '' : 'stale';
  }, 250);
}
