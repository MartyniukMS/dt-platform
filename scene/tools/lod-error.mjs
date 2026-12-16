// Похибка спрощення рівнів деталізації: трикутники й одностороння відстань
// Гаусдорфа від вершин детальної моделі до поверхні спрощеної (м).
// Запуск з каталогу scene: node tools/lod-error.mjs models/printer.glb models/printer-lod1.glb
import { NodeIO } from '@gltf-transform/core';
import { KHRONOS_EXTENSIONS } from '@gltf-transform/extensions';
import * as THREE from 'three';

const io = new NodeIO().registerExtensions(KHRONOS_EXTENSIONS);

async function load(file) {              // елемент → { vertices, triangles } у світових координатах
  const doc = await io.read(file);
  const out = new Map();
  let tris = 0;
  for (const node of doc.getRoot().listNodes()) {
    const mesh = node.getMesh();
    if (!mesh) continue;
    let o = node, id;                    // ідентифікатор — у найближчого предка
    while (o && !(id = o.getExtras().element)) o = o.getParentNode?.() ?? null;
    if (!id) {                           // gltfpack: сітка в неіменованому дочірньому вузлі
      const parent = doc.getRoot().listNodes().find((n) => n.listChildren().includes(node));
      id = parent?.getExtras().element;
    }
    const m = new THREE.Matrix4().fromArray(node.getWorldMatrix());
    const e = out.get(id) ?? { v: [], t: [] };
    for (const prim of mesh.listPrimitives()) {
      const pos = prim.getAttribute('POSITION'), idx = prim.getIndices();
      const base = e.v.length;
      for (let i = 0; i < pos.getCount(); i++)
        e.v.push(new THREE.Vector3(...pos.getElement(i, [])).applyMatrix4(m));
      const n = idx ? idx.getCount() : pos.getCount();
      for (let i = 0; i < n; i += 3) {
        const [a, b, c] = [0, 1, 2].map((k) => base + (idx ? idx.getScalar(i + k) : i + k));
        e.t.push(new THREE.Triangle(e.v[a], e.v[b], e.v[c]));
      }
      tris += n / 3;
    }
    out.set(id, e);
  }
  return { elements: out, tris };
}

const [detailFile, simpleFile] = process.argv.slice(2);
const detail = await load(detailFile), simple = await load(simpleFile);
const p = new THREE.Vector3();
let worst = 0, worstBox = 0;
const all = new THREE.Box3();
for (const e of detail.elements.values()) for (const v of e.v) all.expandByPoint(v);
for (const [id, e] of detail.elements) {
  const s = simple.elements.get(id);
  let max = 0;
  for (const v of e.v) {
    let best = Infinity;
    for (const t of s.t) best = Math.min(best, t.closestPointToPoint(v, p).distanceTo(v));
    max = Math.max(max, best);
  }
  worst = Math.max(worst, max);
  for (const v of e.v) {                 // до поверхні обмежувального паралелепіпеда
    const d = Math.min(v.x - all.min.x, all.max.x - v.x, v.y - all.min.y,
      all.max.y - v.y, v.z - all.min.z, all.max.z - v.z);
    worstBox = Math.max(worstBox, d);
  }
  console.log(`${id.padEnd(9)} ${String(e.t.length).padStart(6)} → ` +
    `${String(s.t.length).padStart(5)} трикутників, похибка ${(max * 1000).toFixed(2)} мм`);
}
console.log(`Разом: ${detail.tris} → ${simple.tris} трикутників ` +
  `(${(100 * simple.tris / detail.tris).toFixed(1)} %)`);
console.log(`G спрощеної моделі = ${(worst * 1000).toFixed(2)} мм; ` +
  `G паралелепіпеда = ${(worstBox * 1000).toFixed(0)} мм`);
