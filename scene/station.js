// Лабораторія й принтери: моделі glTF, рівні деталізації, відсікання, рух вузлів
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';

const loader = new GLTFLoader();

export const SLOTS = Array.from({ length: 8 },        // два ряди по 4 столи
  (_, i) => [-6 + 4 * (i % 4), 0.75, i < 4 ? -4 : 4]);
// Пороги LOD за виразом (2) з ρ_max = 2 пікселі, H = 1080, θ = 60° (docs/scene.md)
export const LOD_DIST = [0, 1, 60, 125];               // детальна, спрощена, паралелепіпед, нічого
// Інстансований варіант має один LOD на всю групу, і відстань рахується до центру
// лабораторії. Поріг збільшено на найбільшу відстань від центру до принтера (7,2 м),
// щоб жоден принтер не став грубішим, ніж за власного LOD.
const INST_SHIFT = Math.hypot(6, 4);

const elementOf = (o) => {               // найближчий предок з extras.element
  while (o && o.userData.element === undefined) o = o.parent;
  return o?.userData.element;
};

function boxOf(model) {                  // LOD2: обмежувальний паралелепіпед моделі
  const b = new THREE.Box3().setFromObject(model);
  const geo = new THREE.BoxGeometry(...b.getSize(new THREE.Vector3()));
  geo.translate(...b.getCenter(new THREE.Vector3()));
  return new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0x8a8f96 }));
}

const m = new THREE.Matrix4();
function instanced(model) {              // одна InstancedMesh на кожну деталь
  const group = new THREE.Group();
  model.updateMatrixWorld(true);
  model.traverse((o) => {
    if (!o.isMesh) return;
    const mesh = new THREE.InstancedMesh(o.geometry, o.material.clone(), SLOTS.length);
    mesh.name = elementOf(o) ?? '';
    mesh.userData.base = o.matrixWorld.clone();     // для руху вузлів
    const base = o.material.color.clone();
    mesh.material.color.set(0xffffff);              // колір задає екземпляр
    SLOTS.forEach((p, i) => {
      mesh.setMatrixAt(i, m.makeTranslation(...p).multiply(o.matrixWorld));
      mesh.setColorAt(i, base);
    });
    mesh.computeBoundingSphere();
    group.add(mesh);
  });
  return group;
}

function setLevel0(lod, object) {       // заміна детального рівня LOD
  lod.remove(lod.levels[0].object);
  lod.levels[0].object = object;
  lod.add(object);
}

// Оптимізації заняття 2 вмикає параметр адреси ?opt=…: inst — інстансування,
// ktx2 — стиснені текстури, simp — спрощена детальна модель,
// defer — відкладене завантаження детальної моделі й тайлів
export async function loadStation(scene, opt, renderer) {
  if (opt.has('ktx2')) {                 // декодер KTX2 → формат, що є на ГП
    const ktx2 = new KTX2Loader().setTranscoderPath(
      'node_modules/three/examples/jsm/libs/basis/').detectSupport(renderer);
    loader.setKTX2Loader(ktx2);
  }
  const detail = opt.has('simp') ? 'models/printer-s.glb' : 'models/printer.glb';
  const files = [opt.has('ktx2') ? 'models/lab-ktx2.glb' : 'models/lab.glb',
    'models/printer-lod1.glb'];
  if (!opt.has('defer')) files.push(detail);
  const [lab, lod1, lod0 = lod1] = await Promise.all(files.map((url) => loader.loadAsync(url)));
  scene.add(lab.scene);
  const box = boxOf(lod1.scene);
  const group = new THREE.Group();
  const levels = (make) => [[make(lod0.scene), LOD_DIST[0]], [make(lod1.scene), LOD_DIST[1]],
    [make(box), LOD_DIST[2]], [new THREE.Object3D(), LOD_DIST[3]]];
  if (opt.has('inst')) {                 // один LOD на всю групу принтерів
    const lod = new THREE.LOD();
    levels(instanced).forEach(([o, d], k) => lod.addLevel(o, d && d + INST_SHIFT, k && 0.1));
    group.add(lod);
  } else {                               // LOD для кожного принтера
    SLOTS.forEach((p, i) => {
      const lod = new THREE.LOD();
      lod.name = `printer-${i + 1}`;
      levels((o) => o.clone()).forEach(([o, d], k) => lod.addLevel(o, d, k && 0.1));
      lod.position.set(...p);
      group.add(lod);
    });
  }
  scene.add(group);

  const unitIndex = (unit) => Number(unit.split('-')[1]) - 1;   // printer-1 → екземпляр 0

  function paint(unit, element, color) { // колір елемента одного принтера
    let found = false;
    if (opt.has('inst')) {
      const i = unitIndex(unit);
      group.traverse((o) => {
        if (!o.isInstancedMesh || o.name !== element) return;
        o.setColorAt(i, color);
        o.instanceColor.needsUpdate = found = true;
      });
      return found;
    }
    group.getObjectByName(unit)?.traverse((o) => {
      if (!o.isMesh || elementOf(o) !== element) return;
      if (!o.userData.own) {             // власна копія матеріалу:
        o.material = o.material.clone(); // спільний змінив би всі принтери
        o.userData.own = true;
      }
      o.material.color.copy(color);
      found = true;
    });
    return found;
  }

  const moves = new Map();               // останній зсув кожного елемента: для defer
  function move(unit, element, offset) { // зсув вузла елемента одного принтера, м
    moves.set(`${unit}/${element}`, [unit, element, offset.clone()]);
    if (opt.has('inst')) {
      const i = unitIndex(unit);
      group.traverse((o) => {
        if (!o.isInstancedMesh || o.name !== element) return;
        const [x, y, z] = SLOTS[i];
        o.setMatrixAt(i, m.makeTranslation(x + offset.x, y + offset.y, z + offset.z)
          .multiply(o.userData.base));
        o.instanceMatrix.needsUpdate = true;
      });
      return;
    }
    group.getObjectByName(unit)?.traverse((o) => {
      if (o.userData.element !== element) return;
      o.userData.base ??= o.position.clone();
      o.position.copy(o.userData.base).add(offset);
    });
  }

  async function afterFirstFrame() {     // defer: детальна модель — пізніше
    if (!opt.has('defer')) return;
    const model = (await loader.loadAsync(detail)).scene;
    for (const lod of group.children)
      setLevel0(lod, opt.has('inst') ? instanced(model) : model.clone());
    for (const args of moves.values()) move(...args);   // повторити рух на новому рівні
  }

  return { group, paint, move, afterFirstFrame };
}
