// Runs inside the headless browser page. Bundled by esbuild from thumbnail.mjs.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

const BACKGROUND = 0xf4f1ec;

function decode(base64) {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
  return bytes.buffer;
}

window.renderThumbnail = async (base64, tint, size) => {
  const canvas = document.getElementById('c');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  renderer.setSize(size, size, false);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.82;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(BACKGROUND);
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.38;

  const loader = new GLTFLoader();
  loader.setMeshoptDecoder(MeshoptDecoder);
  const gltf = await loader.parseAsync(decode(base64), '');
  const model = gltf.scene;
  model.traverse((node) => {
    if (node.isMesh) {
      node.castShadow = true;
      node.receiveShadow = true;
      node.material.color = new THREE.Color(tint);
    }
  });
  scene.add(model);

  const box = new THREE.Box3().setFromObject(model);
  const sphere = box.getBoundingSphere(new THREE.Sphere());
  const radius = sphere.radius;

  const key = new THREE.DirectionalLight(0xfff4e6, 2.9);
  key.position.set(sphere.center.x - radius * 1.4, sphere.center.y + radius * 4.4, sphere.center.z + radius * 2.4);
  key.target.position.copy(sphere.center);
  key.castShadow = true;
  key.shadow.mapSize.set(4096, 4096);
  key.shadow.radius = 6;
  key.shadow.bias = -0.0005;
  const cam = key.shadow.camera;
  cam.left = cam.bottom = -radius * 4;
  cam.right = cam.top = radius * 4;
  cam.near = radius * 0.1;
  cam.far = radius * 12;
  scene.add(key, key.target);

  // A shadow-catching floor that otherwise disappears into the background.
  const floor = new THREE.Mesh(
    new THREE.PlaneGeometry(radius * 40, radius * 40),
    new THREE.ShadowMaterial({ opacity: 0.2 }),
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = box.min.y;
  floor.receiveShadow = true;
  scene.add(floor);

  const fov = 24;
  const camera = new THREE.PerspectiveCamera(fov, 1, radius * 0.05, radius * 60);
  const distance = (radius / Math.sin(THREE.MathUtils.degToRad(fov / 2))) * 1.12;
  const direction = new THREE.Vector3(0.72, 0.5, 1).normalize();
  camera.position.copy(sphere.center).addScaledVector(direction, distance);
  camera.lookAt(sphere.center);

  renderer.render(scene, camera);
  return canvas.toDataURL('image/webp', 0.9);
};
