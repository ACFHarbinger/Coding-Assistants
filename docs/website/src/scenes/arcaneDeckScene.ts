import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

interface SceneOptions {
  reducedMotion: boolean;
  theme: "light" | "dark";
  onReady: () => void;
}

const LOOP_SECONDS = 16;
const PETAL_COUNT = 26;
const TAU = Math.PI * 2;

function randomGenerator(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let value = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    value = (value + Math.imul(value ^ (value >>> 7), 61 | value)) ^ value;
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
  };
}

function roundedRectPoints(width: number, height: number, radius: number, z: number) {
  const points: THREE.Vector3[] = [];
  const corners = [
    [width / 2 - radius, height / 2 - radius, 0],
    [-width / 2 + radius, height / 2 - radius, Math.PI / 2],
    [-width / 2 + radius, -height / 2 + radius, Math.PI],
    [width / 2 - radius, -height / 2 + radius, Math.PI * 1.5],
  ];
  for (const [x, y, start] of corners) {
    for (let step = 0; step <= 8; step += 1) {
      const angle = start + (step / 8) * (Math.PI / 2);
      points.push(new THREE.Vector3(x + Math.cos(angle) * radius, y + Math.sin(angle) * radius, z));
    }
  }
  return points;
}

function makeSpadeGeometry() {
  const shape = new THREE.Shape();
  shape.moveTo(0, 0.9);
  shape.bezierCurveTo(-0.16, 0.64, -0.75, 0.25, -0.75, -0.18);
  shape.bezierCurveTo(-0.75, -0.6, -0.2, -0.67, 0, -0.35);
  shape.bezierCurveTo(0.2, -0.67, 0.75, -0.6, 0.75, -0.18);
  shape.bezierCurveTo(0.75, 0.25, 0.16, 0.64, 0, 0.9);
  shape.moveTo(-0.09, -0.34);
  shape.lineTo(-0.28, -0.94);
  shape.quadraticCurveTo(0, -0.8, 0.28, -0.94);
  shape.lineTo(0.09, -0.34);
  shape.closePath();
  const geometry = new THREE.ExtrudeGeometry(shape, {
    depth: 0.055,
    bevelEnabled: true,
    bevelSize: 0.025,
    bevelThickness: 0.018,
    bevelSegments: 2,
    curveSegments: 20,
  });
  geometry.center();
  return geometry;
}

function makePetalGeometry() {
  const shape = new THREE.Shape();
  shape.moveTo(0, -0.14);
  shape.bezierCurveTo(-0.23, 0.03, -0.17, 0.31, 0, 0.4);
  shape.bezierCurveTo(0.17, 0.31, 0.23, 0.03, 0, -0.14);
  return new THREE.ShapeGeometry(shape, 8);
}

export function mountArcaneDeckScene(container: HTMLDivElement, options: SceneOptions) {
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 60);
  camera.position.set(0, 0.25, 9.2);
  const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = options.theme === "dark" ? 0.92 : 0.88;
  renderer.domElement.setAttribute("aria-hidden", "true");
  container.appendChild(renderer.domElement);

  const pmrem = new THREE.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  const environment = pmrem.fromScene(room, 0.04);
  scene.environment = environment.texture;
  room.dispose();
  pmrem.dispose();

  const root = new THREE.Group();
  root.rotation.set(-0.1, -0.34, 0.055);
  scene.add(root);

  const gold = new THREE.MeshStandardMaterial({ color: 0xe7bd58, metalness: 0.92, roughness: 0.23, emissive: 0x5a3008, emissiveIntensity: 0.15 });
  const paleGold = new THREE.MeshStandardMaterial({ color: 0xffe4a1, metalness: 0.82, roughness: 0.26 });
  const enamel = new THREE.MeshPhysicalMaterial({ color: 0x8f071f, metalness: 0.4, roughness: 0.25, clearcoat: 1, clearcoatRoughness: 0.17 });
  const rearEnamel = new THREE.MeshStandardMaterial({ color: 0x250811, metalness: 0.55, roughness: 0.34 });
  const obsidian = new THREE.MeshStandardMaterial({ color: 0x08090d, metalness: 0.75, roughness: 0.3 });
  const cardGeometry = new RoundedBoxGeometry(2.22, 3.18, 0.12, 5, 0.12);

  for (let index = 3; index >= 1; index -= 1) {
    const card = new THREE.Mesh(cardGeometry, index % 2 ? rearEnamel : enamel);
    card.position.set(-index * 0.11, index * 0.055, -index * 0.16);
    card.rotation.z = -index * 0.035;
    root.add(card);
    const edges = new THREE.LineLoop(
      new THREE.BufferGeometry().setFromPoints(roundedRectPoints(2.02, 2.96, 0.11, 0.066)),
      new THREE.LineBasicMaterial({ color: 0x9d7835, transparent: true, opacity: 0.72 }),
    );
    card.add(edges);
  }

  const front = new THREE.Mesh(cardGeometry, enamel);
  front.position.z = 0.08;
  root.add(front);
  front.add(new THREE.LineLoop(
    new THREE.BufferGeometry().setFromPoints(roundedRectPoints(2.01, 2.96, 0.1, 0.071)),
    new THREE.LineBasicMaterial({ color: 0xf5cf70, transparent: true, opacity: 0.95 }),
  ));
  front.add(new THREE.LineLoop(
    new THREE.BufferGeometry().setFromPoints(roundedRectPoints(1.84, 2.78, 0.08, 0.074)),
    new THREE.LineBasicMaterial({ color: 0xb98835, transparent: true, opacity: 0.58 }),
  ));

  const spadeGeometry = makeSpadeGeometry();
  const spade = new THREE.Mesh(spadeGeometry, gold);
  spade.scale.setScalar(0.72);
  spade.position.set(0, 0.08, 0.17);
  front.add(spade);
  const spadeInset = new THREE.Mesh(spadeGeometry, obsidian);
  spadeInset.scale.setScalar(0.48);
  spadeInset.position.set(0, 0.09, 0.23);
  front.add(spadeInset);
  const heart = new THREE.Mesh(new THREE.OctahedronGeometry(0.105, 0), paleGold);
  heart.scale.y = 1.35;
  heart.position.set(0, 0.1, 0.3);
  heart.rotation.z = Math.PI / 4;
  front.add(heart);

  for (const [x, y, rotation] of [[-0.76, 1.18, 0], [0.76, -1.18, Math.PI]] as const) {
    const corner = new THREE.Mesh(spadeGeometry, paleGold);
    corner.scale.setScalar(0.13);
    corner.position.set(x, y, 0.15);
    corner.rotation.z = rotation;
    front.add(corner);
  }

  const studGeometry = new THREE.SphereGeometry(0.028, 8, 6);
  for (let index = 0; index < 12; index += 1) {
    const angle = (index / 12) * TAU;
    const stud = new THREE.Mesh(studGeometry, paleGold);
    stud.position.set(Math.cos(angle) * 0.91, Math.sin(angle) * 1.35, 0.14);
    front.add(stud);
  }

  const orbit = new THREE.Group();
  orbit.rotation.set(1.12, 0.1, -0.24);
  root.add(orbit);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(2.05, 0.012, 6, 128), gold);
  ring.scale.y = 0.72;
  orbit.add(ring);
  const orbitGem = new THREE.Mesh(new THREE.OctahedronGeometry(0.11, 0), paleGold);
  orbitGem.position.x = 2.05;
  orbit.add(orbitGem);
  const orbitGemSmall = new THREE.Mesh(new THREE.OctahedronGeometry(0.06, 0), paleGold);
  orbitGemSmall.position.x = -2.05;
  orbit.add(orbitGemSmall);

  const rearOrbit = new THREE.Mesh(
    new THREE.TorusGeometry(1.75, 0.008, 5, 96),
    new THREE.MeshBasicMaterial({ color: 0xdf9d45, transparent: true, opacity: 0.35 }),
  );
  rearOrbit.rotation.set(0.35, 1.08, 0.2);
  rearOrbit.scale.y = 0.82;
  root.add(rearOrbit);

  const pedestal = new THREE.Group();
  pedestal.position.y = -2.03;
  root.add(pedestal);
  pedestal.add(new THREE.Mesh(
    new THREE.CylinderGeometry(1.48, 1.62, 0.09, 64, 1, true),
    new THREE.MeshStandardMaterial({ color: 0x35101a, metalness: 0.72, roughness: 0.38, transparent: true, opacity: 0.72, side: THREE.DoubleSide }),
  ));
  for (const [radius, tube, opacity] of [[1.5, 0.016, 0.8], [1.22, 0.008, 0.35]] as const) {
    const baseRing = new THREE.Mesh(
      new THREE.TorusGeometry(radius, tube, 6, 96),
      new THREE.MeshBasicMaterial({ color: 0xe7bd58, transparent: true, opacity }),
    );
    baseRing.rotation.x = Math.PI / 2;
    baseRing.position.y = 0.055;
    pedestal.add(baseRing);
  }
  const shadow = new THREE.Mesh(
    new THREE.CircleGeometry(1.6, 64),
    new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: options.theme === "dark" ? 0.28 : 0.12, depthWrite: false }),
  );
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.y = -0.07;
  pedestal.add(shadow);

  const random = randomGenerator(0x52f1a9);
  const petalGeometry = makePetalGeometry();
  const petalMaterial = new THREE.MeshStandardMaterial({ color: 0xff9eb2, roughness: 0.55, metalness: 0.05, side: THREE.DoubleSide, transparent: true, opacity: 0.88 });
  const petals = new THREE.InstancedMesh(petalGeometry, petalMaterial, PETAL_COUNT);
  petals.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  scene.add(petals);
  const petalData = Array.from({ length: PETAL_COUNT }, () => ({
    angle: random() * TAU,
    radius: 2 + random() * 1.7,
    height: -2.2 + random() * 4.8,
    speed: 0.35 + random() * 0.55,
    scale: 0.35 + random() * 0.55,
    tilt: random() * TAU,
  }));
  const dummy = new THREE.Object3D();

  const motePositions = new Float32Array(54 * 3);
  for (let index = 0; index < 54; index += 1) {
    const angle = random() * TAU;
    const radius = 1.5 + random() * 2.2;
    motePositions[index * 3] = Math.cos(angle) * radius;
    motePositions[index * 3 + 1] = (random() - 0.5) * 4.6;
    motePositions[index * 3 + 2] = Math.sin(angle) * radius * 0.5;
  }
  const moteGeometry = new THREE.BufferGeometry();
  moteGeometry.setAttribute("position", new THREE.BufferAttribute(motePositions, 3));
  const motes = new THREE.Points(moteGeometry, new THREE.PointsMaterial({ color: 0xf7cf75, size: 0.025, transparent: true, opacity: 0.72, sizeAttenuation: true }));
  scene.add(motes);

  scene.add(new THREE.HemisphereLight(0xffe9dd, 0x17040c, options.theme === "dark" ? 1.1 : 1.5));
  const key = new THREE.DirectionalLight(0xffe4bf, 2.35);
  key.position.set(-3.5, 5, 6);
  scene.add(key);
  const rim = new THREE.PointLight(0xd90429, 11, 12, 2);
  rim.position.set(3, 0.5, 2.5);
  scene.add(rim);
  const goldLight = new THREE.PointLight(0xf4d35e, 8, 10, 2);
  goldLight.position.set(-3, -1, 3);
  scene.add(goldLight);

  let width = 1;
  let height = 1;
  let raf = 0;
  let start = performance.now();
  let visible = !document.hidden;
  let pointerX = 0;
  let pointerY = 0;
  const captureValue = new URLSearchParams(window.location.search).get("t");
  const captureTime = captureValue === null ? null : Number(captureValue);
  const captureMode = captureTime !== null && Number.isFinite(captureTime);

  const resize = () => {
    width = Math.max(container.clientWidth, 1);
    height = Math.max(container.clientHeight, 1);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.position.z = width < 420 ? 10.6 : 9.2;
    camera.updateProjectionMatrix();
  };
  const resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(container);
  resize();

  const renderAt = (time: number) => {
    const wrapped = ((time % LOOP_SECONDS) + LOOP_SECONDS) % LOOP_SECONDS;
    const phase = (wrapped / LOOP_SECONDS) * TAU;
    root.position.y = Math.sin(phase) * 0.09;
    root.rotation.y = -0.34 + Math.sin(phase) * 0.1 + pointerX * 0.07;
    root.rotation.x = -0.1 + Math.cos(phase) * 0.025 - pointerY * 0.045;
    orbit.rotation.z = -0.24 + phase;
    rearOrbit.rotation.z = 0.2 - phase;
    heart.rotation.y = phase * 2;
    motes.rotation.y = phase;
    for (let index = 0; index < PETAL_COUNT; index += 1) {
      const data = petalData[index];
      const angle = data.angle + phase * (1 + Math.floor(data.speed * 2));
      dummy.position.set(Math.cos(angle) * data.radius, data.height + Math.sin(phase + data.angle) * 0.35, Math.sin(angle) * data.radius * 0.45);
      dummy.rotation.set(data.tilt + phase, angle, Math.sin(phase * 2 + data.angle) * 0.8);
      dummy.scale.setScalar(data.scale);
      dummy.updateMatrix();
      petals.setMatrixAt(index, dummy.matrix);
    }
    petals.instanceMatrix.needsUpdate = true;
    renderer.render(scene, camera);
  };

  const animate = (now: number) => {
    if (!visible) return;
    renderAt(options.reducedMotion ? 0 : Math.max(0, (now - start) / 1000));
    if (!options.reducedMotion && !captureMode) raf = requestAnimationFrame(animate);
  };
  const onVisibility = () => {
    visible = !document.hidden;
    cancelAnimationFrame(raf);
    if (visible && !options.reducedMotion && !captureMode) {
      start = performance.now();
      raf = requestAnimationFrame(animate);
    }
  };
  const onPointer = (event: PointerEvent) => {
    if (options.reducedMotion || captureMode) return;
    pointerX = THREE.MathUtils.clamp((event.clientX / window.innerWidth - 0.5) * 2, -1, 1);
    pointerY = THREE.MathUtils.clamp((event.clientY / window.innerHeight - 0.5) * 2, -1, 1);
  };
  document.addEventListener("visibilitychange", onVisibility);
  window.addEventListener("pointermove", onPointer, { passive: true });
  window.__seek = (time: number) => renderAt(time);
  renderAt(captureMode ? captureTime : 0);
  options.onReady();
  if (!options.reducedMotion && !captureMode) raf = requestAnimationFrame(animate);

  return () => {
    cancelAnimationFrame(raf);
    resizeObserver.disconnect();
    document.removeEventListener("visibilitychange", onVisibility);
    window.removeEventListener("pointermove", onPointer);
    const geometries = new Set<THREE.BufferGeometry>();
    const materials = new Set<THREE.Material>();
    scene.traverse((object) => {
      if (object instanceof THREE.Mesh || object instanceof THREE.Line || object instanceof THREE.Points) {
        geometries.add(object.geometry);
        const objectMaterials = Array.isArray(object.material) ? object.material : [object.material];
        objectMaterials.forEach((material) => materials.add(material));
      }
    });
    geometries.forEach((geometry) => geometry.dispose());
    materials.forEach((material) => material.dispose());
    environment.dispose();
    renderer.dispose();
    renderer.domElement.remove();
  };
}
