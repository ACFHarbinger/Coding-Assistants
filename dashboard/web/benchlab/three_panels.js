// Bench Lab 3D panels (three.js, vendored). Rules from Coding-Assistants' D6:
// pixelRatio 1, no render loop while hidden or idle, WebGL missing or lost -> 2D fallback.

import * as THREE from "./vendor/three.module.min.js";
import { colourFor, el, extent, hideTip, seq, showTip, store } from "./benchlab.js";

export function webglAvailable() {
  try {
    const c = document.createElement("canvas");
    return Boolean(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    return false;
  }
}

// Minimal orbit: drag rotates, wheel zooms. Renders on demand only.
function orbit(camera, dom, target, render) {
  let theta = 0.8, phi = 1.0, radius = 3.2, drag = null;
  const place = () => {
    camera.position.set(target.x + radius * Math.sin(phi) * Math.cos(theta), target.y + radius * Math.cos(phi),
                        target.z + radius * Math.sin(phi) * Math.sin(theta));
    camera.lookAt(target);
    render();
  };
  dom.addEventListener("pointerdown", (e) => { drag = [e.clientX, e.clientY]; dom.setPointerCapture(e.pointerId); });
  dom.addEventListener("pointerup", () => { drag = null; });
  dom.addEventListener("pointermove", (e) => {
    if (!drag) return;
    theta += (e.clientX - drag[0]) * 0.01;
    phi = Math.max(0.15, Math.min(Math.PI - 0.15, phi - (e.clientY - drag[1]) * 0.01));
    drag = [e.clientX, e.clientY];
    place();
  });
  dom.addEventListener("wheel", (e) => { e.preventDefault(); radius = Math.max(1.2, Math.min(12, radius * (1 + Math.sign(e.deltaY) * 0.1))); place(); },
                       { passive: false });
  place();
  return { place };
}

function stage(container, onLost) {
  const w = Math.max(200, container.clientWidth || 480), h = Math.max(200, container.clientHeight || 300);
  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(w, h, false);  // drawing buffer only: CSS keeps the canvas at 100% (no resize loop)
  renderer.domElement.style.cssText = "width:100%;height:100%;display:block";
  renderer.setClearColor(0x0b0e13);
  container.replaceChildren(renderer.domElement);
  renderer.domElement.addEventListener("webglcontextlost", (e) => { e.preventDefault(); onLost(); });
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(45, w / h, 0.01, 100);
  const render = () => { if (document.visibilityState !== "hidden") renderer.render(scene, camera); };
  new ResizeObserver(() => requestAnimationFrame(() => {
    const cw = container.clientWidth, ch = container.clientHeight;
    if (cw > 10 && ch > 10) { renderer.setSize(cw, ch, false); camera.aspect = cw / ch; camera.updateProjectionMatrix(); render(); }
  })).observe(container);
  document.addEventListener("visibilitychange", render);
  return { renderer, scene, camera, render };
}

// 2D fallback for both panels: an SVG projection of x/y.
function fallback2d(container, pts, note) {
  const [x0, x1] = extent(pts.map((p) => p.x)), [y0, y1] = extent(pts.map((p) => p.y));
  const svg = el("svg:svg", { viewBox: "0 0 400 260", class: "chart" });
  for (const p of pts) {
    const c = el("svg:circle", { cx: 10 + (380 * (p.x - x0)) / (x1 - x0), cy: 250 - (240 * (p.y - y0)) / (y1 - y0),
                                 r: p.r || 3, fill: p.colour, class: "dot", "data-run": p.run || "" });
    if (p.tip) {
      c.addEventListener("mouseenter", (e) => showTip(e, p.tip));
      c.addEventListener("mouseleave", hideTip);
    }
    svg.append(c);
  }
  container.replaceChildren(el("div", { class: "fallback", text: note }), svg);
  return { mode: "2d" };
}

// Points in 3D: [{xyz:[x,y,z], run, kind, label, tip}] (OG frames drawn larger and white-ringed).
export function points3d(container, points, { colourBy = (p) => colourFor(p.run) } = {}) {
  const norm = [0, 1, 2].map((k) => extent(points.map((p) => p.xyz[k] || 0)));
  const n = (p, k) => ((p.xyz[k] || 0) - norm[k][0]) / (norm[k][1] - norm[k][0]) * 2 - 1;
  const flat = points.map((p) => ({ x: n(p, 0), y: n(p, 1), r: p.kind === "og" ? 5 : 3, colour: p.kind === "og" ? "#ffffff" : colourBy(p),
                                    run: p.run, tip: p.tip }));
  if (!webglAvailable()) return fallback2d(container, flat, "WebGL unavailable: PCA axes 1–2 in 2D");
  const { scene, camera, render, renderer } = stage(container, () => fallback2d(container, flat, "WebGL context lost: 2D view"));
  const geo = new THREE.SphereGeometry(0.03, 10, 8);
  const meshes = points.map((p) => {
    const mat = new THREE.MeshBasicMaterial({ color: p.kind === "og" ? 0xffffff : colourBy(p), transparent: true, opacity: 0.95 });
    const m = new THREE.Mesh(geo, mat);
    m.position.set(n(p, 0), n(p, 1), n(p, 2));
    if (p.kind === "og") m.scale.setScalar(1.8);
    m.userData = p;
    scene.add(m);
    return m;
  });
  scene.add(new THREE.AxesHelper(1.2));
  orbit(camera, renderer.domElement, new THREE.Vector3(0, 0, 0), render);
  const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
  renderer.domElement.addEventListener("mousemove", (e) => {
    const b = renderer.domElement.getBoundingClientRect();
    mouse.set(((e.clientX - b.left) / b.width) * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1);
    ray.setFromCamera(mouse, camera);
    const hit = ray.intersectObjects(meshes)[0];
    if (hit) { showTip(e, hit.object.userData.tip || [hit.object.userData.run]); store.set({ hoverRun: hit.object.userData.run }); }
    else hideTip();
  });
  const sync = (s) => {
    const focus = s.hoverRun || s.selectedRun;
    for (const m of meshes) m.material.opacity = !focus || m.userData.run === focus || m.userData.kind === "og" ? 0.95 : 0.15;
    render();
  };
  store.subscribe(sync);
  render();
  return { mode: "3d" };
}

// Loss surface in 3D with an optional trajectory and minimum marker.
export function surface3d(container, grid, { trajectory = null, minimum = null } = {}) {
  const { x, y, loss } = grid;
  const [lo, hi] = extent(loss.flat());
  const nx = (v) => ((v - x[0]) / (x[x.length - 1] - x[0])) * 2 - 1;
  const ny = (v) => ((v - y[0]) / (y[y.length - 1] - y[0])) * 2 - 1;
  const nz = (v) => ((v - lo) / (hi - lo || 1)) * 1.2;
  if (!webglAvailable()) {
    const pts = [];
    loss.forEach((row, i) => row.forEach((v, j) => pts.push({ x: x[j], y: y[i], r: 2, colour: seq((v - lo) / (hi - lo)) })));
    return fallback2d(container, pts, "WebGL unavailable: loss surface as a 2D colour map");
  }
  const { scene, camera, render, renderer } = stage(container, () => container.replaceChildren(el("div", { class: "fallback", text: "WebGL context lost" })));
  const geo = new THREE.PlaneGeometry(2, 2, x.length - 1, y.length - 1);
  const pos = geo.attributes.position, colours = [];
  for (let k = 0; k < pos.count; k++) {
    const j = k % x.length, i = y.length - 1 - Math.floor(k / x.length);
    const v = loss[i][j];
    pos.setZ(k, nz(v));
    const c = new THREE.Color(seq((v - lo) / (hi - lo || 1)));
    colours.push(c.r, c.g, c.b);
  }
  geo.setAttribute("color", new THREE.Float32BufferAttribute(colours, 3));
  geo.computeVertexNormals();
  const mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide }));
  mesh.rotation.x = -Math.PI / 2;
  scene.add(mesh);
  const wire = new THREE.LineSegments(new THREE.WireframeGeometry(geo), new THREE.LineBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.12 }));
  wire.rotation.x = -Math.PI / 2;
  scene.add(wire);
  const toWorld = (px, py, pz) => new THREE.Vector3(nx(px), nz(pz) + 0.01, -ny(py));
  if (trajectory && trajectory.length > 1) {
    const g = new THREE.BufferGeometry().setFromPoints(trajectory.map((p) => toWorld(p.x, p.y, p.loss)));
    scene.add(new THREE.Line(g, new THREE.LineBasicMaterial({ color: 0xffffff })));
  }
  if (minimum) {
    const m = new THREE.Mesh(new THREE.SphereGeometry(0.035, 12, 10), new THREE.MeshBasicMaterial({ color: 0xff3355 }));
    m.position.copy(toWorld(minimum.x, minimum.y, minimum.loss));
    scene.add(m);
  }
  orbit(camera, renderer.domElement, new THREE.Vector3(0, 0.3, 0), render);
  render();
  return { mode: "3d" };
}
