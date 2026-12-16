// Великий набір даних: траєкторія друку виробу у 3D Tiles 1.1.
// Запуск з каталогу scene: node tools/make-tiles.mjs
// Виріб — закручена ваза-зірка 157 × 157 × 200 мм, 1000 шарів по 0,2 мм; у кожному шарі
// три периметри по 720 відрізків і заповнення ліній під ±45° з кроком 5 мм:
// ≈ 2,2 млн відрізків. Подання збільшене в 10 разів (1 мм виробу = 1 см сцени).
// Октодерево: рівні 0…4; тайл рівня k містить кожен 2^(4−k)-й шар і кожну
// 2^(4−k)-ту точку периметрів, тож похибка рівня — проміжок між показаними
// шарами G_k = 2^(4−k) · 0,2 мм · 10, у листків — 0 (лекція 9, неявне тайлування).
import { Document, NodeIO, Primitive } from '@gltf-transform/core';
import { mkdirSync, writeFileSync } from 'node:fs';

const LAYERS = 1000, LH = 0.2, HEIGHT = LAYERS * LH;   // шари, висота шару і виробу, мм
const PTS = 720, PERIMS = 3, WIDTH = 0.45, INFILL = 5;  // точок периметра, периметрів, мм
const DEPTH = 4, SCALE = 0.01;                          // рівні; м сцени на 1 мм виробу
const OUT = 'tiles/print/v1';                           // версія — у шляху: файли незмінні
const io = new NodeIO();
const COLORS = { outer: [255, 120, 20], inner: [250, 200, 60], infill: [70, 170, 235] };

function radius(a, z) {                  // контур виробу в шарі на висоті z, мм
  const twist = (2 * Math.PI * 1.5 * z) / HEIGHT;
  return 70 * (1 + 0.12 * Math.sin(5 * a + twist)) * (0.82 + 0.18 * Math.cos(Math.PI * z / HEIGHT));
}

function layer(L, step) {                // відрізки шару L: [x1, y1, x2, y2, тип]
  const z = (L + 1) * LH, segs = [];
  for (let p = 0; p < PERIMS; p++) {      // периметри, ззовні всередину
    const off = (p + 0.5) * WIDTH, kind = p === 0 ? 'outer' : 'inner';
    let prev = null;
    for (let i = 0; i <= PTS; i += step) {
      const a = (2 * Math.PI * (i % PTS)) / PTS, r = radius(a, z) - off;
      const pt = [r * Math.cos(a), r * Math.sin(a)];
      if (prev) segs.push([...prev, ...pt, kind]);
      prev = pt;
    }
  }
  const dir = L % 2 ? [Math.SQRT1_2, Math.SQRT1_2] : [Math.SQRT1_2, -Math.SQRT1_2];
  const nrm = [-dir[1], dir[0]], inset = PERIMS * WIDTH + 0.2;
  const inside = (x, y) => Math.hypot(x, y) < radius(Math.atan2(y, x), z) - inset;
  for (let c = -90; c <= 90; c += INFILL) {   // лінії заповнення, обрізані контуром
    let t0 = null, t1 = null;
    for (let t = -100; t <= 100; t += 0.5) {
      if (inside(c * nrm[0] + t * dir[0], c * nrm[1] + t * dir[1])) { t0 ??= t; t1 = t; }
    }
    if (t0 !== null && t1 > t0) segs.push([c * nrm[0] + t0 * dir[0], c * nrm[1] + t0 * dir[1],
      c * nrm[0] + t1 * dir[0], c * nrm[1] + t1 * dir[1], 'infill']);
  }
  return segs.map((s) => [...s.slice(0, 4), z, s[4]]);
}

const HALF = 80;                          // напівширина області виробу, мм
async function writeTile(uri, segs) {     // відрізки → glTF з примітивом LINES
  const pos = new Float32Array(segs.length * 6), col = new Uint8Array(segs.length * 8);
  let lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  segs.forEach(([x1, y1, x2, y2, z, kind], i) => {
    for (const [k, [x, y]] of [[x1, y1], [x2, y2]].entries()) {
      const X = x * SCALE, Y = y * SCALE, Z = z * SCALE;
      pos.set([X, Z, -Y], 6 * i + 3 * k);  // glTF: вісь Y угору
      col.set([...COLORS[kind], 255], 8 * i + 4 * k);
      lo = [Math.min(lo[0], X), Math.min(lo[1], Y), Math.min(lo[2], Z)];
      hi = [Math.max(hi[0], X), Math.max(hi[1], Y), Math.max(hi[2], Z)];
    }
  });
  const doc = new Document();
  const buf = doc.createBuffer();
  const acc = (a, type) => doc.createAccessor().setArray(a).setType(type).setBuffer(buf);
  const prim = doc.createPrimitive().setMode(Primitive.Mode.LINES)
    .setAttribute('POSITION', acc(pos, 'VEC3'))
    .setAttribute('COLOR_0', acc(col, 'VEC4').setNormalized(true))
    .setMaterial(doc.createMaterial('path').setMetallicFactor(0));
  doc.createScene().addChild(doc.createNode().setMesh(doc.createMesh().addPrimitive(prim)));
  const bytes = await io.writeBinary(doc);
  writeFileSync(`${OUT}/${uri}`, bytes);
  return { lo, hi, bytes: bytes.length };
}

// Відрізки кожного рівня, розкладені по комірках октодерева 2^k × 2^k × 2^k
const stats = [];
const cells = [];
for (let k = 0; k <= DEPTH; k++) {
  const step = 2 ** (DEPTH - k), n = 2 ** k, map = new Map();
  for (let L = step - 1; L < LAYERS; L += step) {
    for (const s of layer(L, step)) {
      const mx = (s[0] + s[2]) / 2, my = (s[1] + s[3]) / 2;
      const key = [Math.min(n - 1, Math.floor(((mx + HALF) / (2 * HALF)) * n)),
        Math.min(n - 1, Math.floor(((my + HALF) / (2 * HALF)) * n)),
        Math.min(n - 1, Math.floor((L / LAYERS) * n))].join('_');
      (map.get(key) ?? map.set(key, []).get(key)).push(s);
    }
  }
  cells.push(map);
  stats.push({ k, step, tiles: map.size, segments: [...map.values()].reduce((a, s) => a + s.length, 0) });
}

let bytesTotal = 0;
async function tile(k, ix, iy, iz) {      // пише тайл і його нащадків, повертає опис
  const segs = cells[k].get(`${ix}_${iy}_${iz}`);
  if (!segs) return null;
  const uri = `${k}/${ix}_${iy}_${iz}.glb`;
  const { lo, hi, bytes } = await writeTile(uri, segs);
  bytesTotal += bytes;
  stats[k].bytes = (stats[k].bytes ?? 0) + bytes;
  const c = lo.map((v, i) => (v + hi[i]) / 2), h = lo.map((v, i) => Math.max((hi[i] - v) / 2, 0.005));
  const t = {                              // вісь Z тайлсету — угору
    boundingVolume: { box: [...c, h[0], 0, 0, 0, h[1], 0, 0, 0, h[2]] },
    geometricError: k < DEPTH ? 2 ** (DEPTH - k) * LH * SCALE : 0,
    content: { uri },
  };
  if (k < DEPTH) {
    const kids = [];
    for (const dx of [0, 1]) for (const dy of [0, 1]) for (const dz of [0, 1]) {
      const child = await tile(k + 1, 2 * ix + dx, 2 * iy + dy, 2 * iz + dz);
      if (child) kids.push(child);
    }
    if (kids.length) t.children = kids;
  }
  return t;
}

for (let k = 0; k <= DEPTH; k++) mkdirSync(`${OUT}/${k}`, { recursive: true });
const root = await tile(0, 0, 0, 0);
root.refine = 'REPLACE';
writeFileSync(`${OUT}/tileset.json`, JSON.stringify({
  asset: { version: '1.1', tilesetVersion: 'v1' },
  geometricError: 2 * root.geometricError, root }));
for (const s of stats)
  console.log(`рівень ${s.k}: кожен ${s.step}-й шар, тайлів ${s.tiles}, ` +
    `відрізків ${s.segments}, ${(s.bytes / 2 ** 20).toFixed(1)} МіБ, G = ${s.k < DEPTH ? s.step * LH * SCALE * 1000 : 0} мм`);
console.log(`Разом: ${stats.reduce((a, s) => a + s.tiles, 0)} тайлів, ` +
  `${(bytesTotal / 2 ** 20).toFixed(1)} МіБ. Готово: ${OUT}/tileset.json`);
