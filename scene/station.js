// Лабораторія й принтери: моделі glTF, рівні деталізації, відсікання, рух вузлів
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const loader = new GLTFLoader();

export const SLOTS = Array.from({ length: 8 },        // два ряди по 4 столи
  (_, i) => [-6 + 4 * (i % 4), 0.75, i < 4 ? -4 : 4]);
// Пороги LOD за виразом (2) з ρ_max = 2 пікселі, H = 1080, θ = 60° (docs/scene.md)
export const LOD_DIST = [0, 1, 60, 125];               // детальна, спрощена, паралелепіпед, нічого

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

export async function loadStation(scene) {
  const [lab, lod0, lod1] = await Promise.all([
    'models/lab.glb', 'models/printer.glb', 'models/printer-lod1.glb',
  ].map((url) => loader.loadAsync(url)));
  scene.add(lab.scene);
  const group = new THREE.Group();
  const box = boxOf(lod0.scene);
  SLOTS.forEach((p, i) => {
    const lod = new THREE.LOD();
    lod.name = `printer-${i + 1}`;
    lod.addLevel(lod0.scene.clone(), LOD_DIST[0]);       // детальна модель
    lod.addLevel(lod1.scene.clone(), LOD_DIST[1], 0.1);  // спрощена; гістерезис 10 %
    lod.addLevel(box.clone(), LOD_DIST[2], 0.1);         // паралелепіпед
    lod.addLevel(new THREE.Object3D(), LOD_DIST[3]);     // далі — не рисувати
    lod.position.set(...p);
    group.add(lod);
  });
  scene.add(group);

  function paint(unit, element, color) { // колір елемента одного принтера
    let found = false;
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

  function move(unit, element, offset) { // зсув вузла елемента одного принтера, м
    group.getObjectByName(unit)?.traverse((o) => {
      if (o.userData.element !== element) return;
      o.userData.base ??= o.position.clone();
      o.position.copy(o.userData.base).add(offset);
    });
  }

  return { group, paint, move };
}
