// 3D-сцена двійника: рендерер, камера, траєкторія друку (3D Tiles), цикл кадру
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { TilesRenderer } from '3d-tiles-renderer/three';
import { loadStation } from './station.js';
import { bindTwin } from './twin.js';

export const params = new URLSearchParams(location.search);
export const opt = new Set(params.get('opt')?.split(','));   // заняття 2
export const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(devicePixelRatio);
renderer.setSize(innerWidth, innerHeight);
document.body.append(renderer.domElement);

export const scene = new THREE.Scene();
scene.background = new THREE.Color(0xc9dbea);
const sun = new THREE.DirectionalLight(0xffffff, 2);
sun.position.set(20, 40, 15);
scene.add(new THREE.HemisphereLight(0xffffff, 0x556655, 2), sun);

const VIEWS = {                           // [положення камери, точка огляду], м
  near: [[-5.5, 1.3, -3.5], [-6, 1.05, -4]],     // біля printer-1
  hall: [[10, 12, 10], [0, 0.5, 0]],             // лабораторія згори
  path: [[1.0, 1.5, 1.0], [0, 1.2, 0]],          // поруч із траєкторією друку
  far: [[100, 60, 100], [0, 0, 0]],              // будівля здалеку
  row: [[3, 3.2, 1.5], [-5, 0.9, -4]],          // ряд принтерів 1–4 (заняття 3)
};
const [eye, look] = VIEWS[params.get('view')] ?? VIEWS.hall;
export const camera = new THREE.PerspectiveCamera(60, innerWidth / innerHeight, 0.05, 4000);
camera.position.set(...eye);
export const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(...look);
controls.update();

// Великий набір даних — траєкторія друку виробу (≈ 2,2 млн відрізків):
// потокове завантаження тайлів, подання збільшене в 10 разів у центрі лабораторії
export const tiles = new TilesRenderer('tiles/print/v1/tileset.json');
tiles.errorTarget = Number(params.get('err')) || 16;   // ρ_max, пікселі
tiles.lruCache.minBytesSize = 24 * 2 ** 20;           // бюджет кешу тайлів, байти
tiles.lruCache.maxBytesSize = 32 * 2 ** 20;
tiles.setCamera(camera);
tiles.setResolutionFromRenderer(camera, renderer);
tiles.group.rotation.x = -Math.PI / 2;                 // тайлсет: Z угору → Y угору
tiles.group.position.y = 0.05;                         // на підставці
scene.add(tiles.group);

export const station = await loadStation(scene, opt, renderer);
if (params.get('cull') === '0')                        // для порівняння: без відсікання
  scene.traverse((o) => { o.frustumCulled = false; });
bindTwin(station);

addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
  tiles.setResolutionFromRenderer(camera, renderer);
});

export const hooks = [];                               // викликаються в кожному кадрі
const stats = document.getElementById('stats');
let frames = 0;
export function frame(time) {
  camera.updateMatrixWorld();
  if (frames > 0 || !opt.has('defer')) tiles.update();
  for (const hook of hooks) hook(time);
  renderer.render(scene, camera);
  if (frames++ === 0) {                                // перший кадр зі станцією
    performance.mark('first-frame');
    station.afterFirstFrame?.();                       // відкладене завантаження
  }
  const { calls, triangles, lines } = renderer.info.render;
  const s = tiles.stats;
  stats.textContent = `викликів ${calls} · трикутників ${triangles} · відрізків ${lines}` +
    ` · тайлів видно ${tiles.visibleTiles.size}, у кеші ${s.inCache},` +
    ` завантажується ${s.downloading}` + (s.refused ? `, відмов (кеш повний) ${s.refused}` : '');
}
renderer.setAnimationLoop(frame);

// Модулі занять 2 і 3 вмикаються параметрами адреси ?bench=… і ?name=…
if (params.has('bench')) import('./bench.js');
if (params.has('name')) import('./net.js');
