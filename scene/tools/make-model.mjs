// Модель лабораторного 3D-принтера та лабораторії з примітивів three.js.
// Запуск з каталогу scene: node tools/make-model.mjs
// Вихід: models/printer.glb — принтер (13 елементів, ім’я вузла й extras.element —
// ідентифікатор); models/lab.glb — приміщення з двома текстурами PNG 2048 × 2048.
// Одиниці — метри, вісь Y угору; передня сторона принтера — +Z.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { Document, NodeIO } from '@gltf-transform/core';
import { deflateSync, crc32 } from 'node:zlib';
import { mkdirSync, writeFileSync } from 'node:fs';

const R = 192;  // сегментів по колу: надлишкова деталь для спрощення на занятті 2

async function glb(name, build) {        // будує файл models/<name>.glb
  const doc = new Document();
  const buffer = doc.createBuffer();
  const root = doc.createNode(name);
  doc.createScene(name).addChild(root);
  const acc = (array, type) =>
    doc.createAccessor().setArray(array).setType(type).setBuffer(buffer);
  const mat = (n, rgb, metal = 0.5, rough = 0.5) => doc.createMaterial(n)
    .setBaseColorFactor([...rgb, 1]).setMetallicFactor(metal).setRoughnessFactor(rough);
  const tex = (n, bytes) => doc.createTexture(n).setImage(bytes).setMimeType('image/png');
  let tris = 0;
  function part(n, geo, material) {      // ім’я вузла — ідентифікатор елемента
    geo = geo.index ? geo : mergeGeometries([geo]);
    const a = geo.attributes;
    const prim = doc.createPrimitive().setMaterial(material)
      .setAttribute('POSITION', acc(a.position.array, 'VEC3'))
      .setAttribute('NORMAL', acc(a.normal.array, 'VEC3'))
      .setAttribute('TEXCOORD_0', acc(a.uv.array, 'VEC2'))
      .setIndices(acc(new Uint32Array(geo.index.array), 'SCALAR'));
    tris += geo.index.count / 3;
    const mesh = doc.createMesh(n).addPrimitive(prim);
    root.addChild(doc.createNode(n).setMesh(mesh).setExtras({ element: n }));
  }
  build({ mat, tex, part });
  writeFileSync(`models/${name}.glb`, await new NodeIO().writeBinary(doc));
  console.log(`models/${name}.glb: ${tris} трикутників`);
}

const at = (g, x, y, z) => g.translate(x, y, z);
const alongX = (g) => g.rotateZ(Math.PI / 2);   // вісь циліндра — X
const alongZ = (g) => g.rotateX(Math.PI / 2);   // вісь циліндра — Z
const cyl = (r, h, hs = 1, r2 = r) => new THREE.CylinderGeometry(r, r2, h, R, hs);
const box = (w, h, d) => new THREE.BoxGeometry(w, h, d);

// ---- принтер: рама 0,5 × 0,55 × 0,48 м, стіл рухається по Z, голівка — по X, Y
function frame() {
  const g = [at(box(0.5, 0.04, 0.48), 0, 0.02, 0)];
  for (const sx of [-1, 1]) for (const sz of [-1, 1])
    g.push(at(box(0.03, 0.52, 0.03), sx * 0.235, 0.30, sz * 0.225));
  for (const s of [-1, 1]) {
    g.push(at(box(0.5, 0.03, 0.03), 0, 0.545, s * 0.225));
    g.push(at(box(0.03, 0.03, 0.48), s * 0.235, 0.545, 0));
  }
  return mergeGeometries(g);
}
function zAxis() {                       // два ходові гвинти й дві напрямні
  const g = [];
  for (const s of [-1, 1]) {
    g.push(at(cyl(0.006, 0.48, 24), s * 0.18, 0.28, -0.2));
    g.push(at(cyl(0.004, 0.48, 24), s * 0.18, 0.28, -0.17));
    g.push(at(cyl(0.022, 0.04), s * 0.18, 0.06, -0.2));   // двигуни Z
  }
  return mergeGeometries(g);
}
function bed() {                         // стіл з кронштейнами до гвинтів Z
  return mergeGeometries([
    at(box(0.26, 0.008, 0.22), 0, 0.426, 0),
    at(box(0.38, 0.012, 0.03), 0, 0.414, -0.185),
    at(cyl(0.012, 0.02), -0.18, 0.414, -0.2), at(cyl(0.012, 0.02), 0.18, 0.414, -0.2)]);
}
const gantry = () => mergeGeometries([-1, 1].map((s) =>
  at(alongZ(cyl(0.005, 0.44, 8)), s * 0.2, 0.52, 0)));
const xBeam = () => mergeGeometries([at(alongX(cyl(0.005, 0.4, 8)), 0, 0.5, -0.012),
  at(alongX(cyl(0.005, 0.4, 8)), 0, 0.5, 0.012)]);
const carriage = () => at(box(0.06, 0.05, 0.05), 0, 0.49, 0);
const hotend = () => mergeGeometries([
  at(cyl(0.011, 0.03, 12), 0, 0.462, 0),               // радіатор
  at(box(0.022, 0.012, 0.02), 0, 0.441, 0),            // нагрівальний блок
  at(cyl(0.001, 0.008, 1, 0.004), 0, 0.432, 0)]);      // сопло
const extruder = () => mergeGeometries([at(box(0.042, 0.042, 0.042), 0, 0.536, 0),
  at(alongZ(cyl(0.011, 0.02)), 0, 0.536, 0.03)]);
const fan = () => at(alongZ(cyl(0.02, 0.01, 2)), 0, 0.462, 0.035);
const spool = () => mergeGeometries([at(alongX(cyl(0.045, 0.065, 4)), 0.31, 0.33, 0),
  at(alongX(cyl(0.1, 0.006, 1)), 0.277, 0.33, 0), at(alongX(cyl(0.1, 0.006, 1)), 0.343, 0.33, 0),
  at(alongX(cyl(0.01, 0.12, 1)), 0.31, 0.33, 0)]);
const psu = () => at(box(0.2, 0.05, 0.1), -0.1, 0.065, 0.1);
const display = () => at(box(0.1, 0.06, 0.012).rotateX(-0.5), 0.15, 0.08, 0.245);
const sensorF = () => at(box(0.025, 0.025, 0.025), 0.235, 0.47, 0.03);

mkdirSync('models', { recursive: true });
await glb('printer', ({ mat, part }) => {
  const alu = mat('aluminium', [0.55, 0.57, 0.6], 0.8, 0.35);
  const steel = mat('steel', [0.4, 0.42, 0.45], 0.9, 0.3);
  const dark = mat('dark', [0.08, 0.08, 0.09], 0.2, 0.6);
  const brass = mat('brass', [0.75, 0.6, 0.25], 0.9, 0.35);
  const bedM = mat('bed', [0.12, 0.12, 0.13], 0.4, 0.3);
  const orange = mat('orange', [0.95, 0.45, 0.08], 0.1, 0.6);
  const psuM = mat('psu', [0.5, 0.52, 0.55], 0.6, 0.5);
  part('frame', frame(), alu);
  part('z-axis', zAxis(), steel);
  part('bed', bed(), bedM);
  part('gantry', gantry(), steel);
  part('x-beam', xBeam(), steel);
  part('carriage', carriage(), dark);
  part('hotend', hotend(), brass);
  part('extruder', extruder(), dark);
  part('fan', fan(), dark);
  part('spool', spool(), orange);
  part('psu', psu(), psuM);
  part('display', display(), dark);
  part('sensor-f', sensorF(), dark);
});

// ---- лабораторія 16 × 10 × 3 м: підлога, стіни, столи під 8 принтерів
function png(size, pixel) {              // мінімальний кодер PNG: RGB, 8 біт
  const row = 3 * size + 1;
  const raw = Buffer.alloc(row * size);
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) raw.set(pixel(x, y), y * row + 1 + 3 * x);
  const chunk = (type, data) => {
    const body = Buffer.concat([Buffer.from(type), data]);
    const out = Buffer.alloc(body.length + 8);
    out.writeUInt32BE(data.length, 0);
    body.copy(out, 4);
    out.writeUInt32BE(crc32(body), body.length + 4);
    return out;
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0);
  ihdr.writeUInt32BE(size, 4);
  ihdr.set([8, 2], 8);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk('IHDR', ihdr), chunk('IDAT', deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]);
}
const hash = (x, y) => {                 // псевдовипадкове 0…1, відтворюване
  const s = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453;
  return s - Math.floor(s);
};
const shade = (v, rgb) => rgb.map((c) => Math.max(0, Math.min(255, c + v)));
const floor = (x, y) => shade(18 * hash(x >> 8, y >> 8) + 6 * hash(x, y)    // лінолеум-плитка
  - (x % 256 < 3 || y % 256 < 3 ? 35 : 0), [150, 160, 168]);
const wall = (x, y) => shade(8 * hash(x >> 2, y >> 2) + 3 * hash(x, y)       // фарбована стіна
  - (y > 1900 ? 60 : 0), [222, 220, 210]);

export const SLOTS = Array.from({ length: 8 },   // два ряди по 4 столи
  (_, i) => [-6 + 4 * (i % 4), 0.75, i < 4 ? -4 : 4]);
await glb('lab', ({ mat, tex, part }) => {
  const f = mat('floor', [1, 1, 1], 0, 0.9).setBaseColorTexture(tex('floor', png(2048, floor)));
  const w = mat('wall', [1, 1, 1], 0, 0.9).setBaseColorTexture(tex('wall', png(2048, wall)));
  const wood = mat('bench', [0.55, 0.42, 0.3], 0, 0.7);
  part('floor', at(box(16, 0.2, 10), 0, -0.1, 0), f);
  part('wall-n', at(box(16, 3, 0.3), 0, 1.5, -5.15), w);
  part('wall-s', at(box(16, 3, 0.3), 0, 1.5, 5.15), w);
  part('wall-w', at(box(0.3, 3, 10.6), -8.15, 1.5, 0), w);
  part('wall-e', at(box(0.3, 3, 10.6), 8.15, 1.5, 0), w);
  const legs = [];
  for (const [x, , z] of SLOTS) {
    legs.push(at(box(1.4, 0.04, 0.8), x, 0.73, z));
    for (const sx of [-1, 1]) for (const sz of [-1, 1])
      legs.push(at(box(0.05, 0.71, 0.05), x + sx * 0.65, 0.355, z + sz * 0.35));
  }
  legs.push(at(cyl(0.9, 0.05), 0, 0.025, 0));     // підставка подання траєкторії
  part('benches', mergeGeometries(legs), wood);
});
console.log('Готово: models/printer.glb, models/lab.glb');
