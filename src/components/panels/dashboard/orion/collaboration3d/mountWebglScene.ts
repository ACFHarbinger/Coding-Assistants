/**
 * The replaceable scene for the 3D collaboration template (#387).
 * The canvas host owns context loss, pixel ratio, and the orbit loop.
 * A later view supplies a different mounter and keeps that host.
 */
import * as THREE from "three";
import { cappedPixelRatio } from "./orbitPolicy";
import type { CollaborationScene } from "./sceneModel";

export interface WebglPick {
  kind: "node" | "link";
  id: string;
}

export interface WebglMount {
  update: (scene: CollaborationScene) => void;
  setOrbitAngle: (radians: number) => void;
  resize: (width: number, height: number, pixelRatio: number) => void;
  render: () => void;
  pick: (clientX: number, clientY: number) => WebglPick | null;
  dispose: () => void;
}

interface Pickable {
  userData: { pickKind?: WebglPick["kind"]; pickId?: string };
}

function clearGroup(group: THREE.Group) {
  for (const child of [...group.children]) {
    group.remove(child);
    const mesh = child as THREE.Mesh;
    mesh.geometry?.dispose();
    const material = mesh.material;
    if (Array.isArray(material)) material.forEach((item) => item.dispose());
    else material?.dispose();
  }
}

/** Build one WebGL scene on `canvas`. Throws when the context cannot be created. */
export function mountWebglScene(canvas: HTMLCanvasElement, model: CollaborationScene): WebglMount {
  const gl = canvas.getContext("webgl2", { alpha: true, antialias: false })
    ?? canvas.getContext("webgl", { alpha: true, antialias: false });
  if (!gl) throw new Error("webgl-unavailable");

  const renderer = new THREE.WebGLRenderer({
    canvas,
    context: gl,
    antialias: false,
    alpha: true,
  });
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
  camera.position.set(0, 3.4, 6.8);
  camera.lookAt(0, 0, 0);
  scene.add(new THREE.AmbientLight(0xffffff, 0.85));
  const key = new THREE.DirectionalLight(0xffffff, 0.7);
  key.position.set(3, 5, 2);
  scene.add(key);

  const root = new THREE.Group();
  scene.add(root);
  const raycaster = new THREE.Raycaster();
  raycaster.params.Line.threshold = 0.18;
  const pointer = new THREE.Vector2();

  const fill = (next: CollaborationScene) => {
    const angle = root.rotation.y;
    clearGroup(root);
    for (const node of next.nodes) {
      const mesh = new THREE.Mesh(
        new THREE.SphereGeometry(node.radius, 20, 14),
        new THREE.MeshStandardMaterial({ color: node.color }),
      );
      mesh.position.set(node.position[0], node.position[1], node.position[2]);
      mesh.userData = { pickKind: "node", pickId: node.id };
      root.add(mesh);
    }
    for (const link of next.links) {
      const geometry = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(link.from[0], link.from[1], link.from[2]),
        new THREE.Vector3(link.to[0], link.to[1], link.to[2]),
      ]);
      const line = new THREE.Line(geometry, new THREE.LineBasicMaterial({ color: link.color }));
      line.userData = { pickKind: "link", pickId: link.id };
      root.add(line);
    }
    root.rotation.y = angle;
  };
  fill(model);

  return {
    update: fill,
    setOrbitAngle: (radians) => {
      root.rotation.y = radians;
    },
    resize: (width, height, pixelRatio) => {
      const w = Math.max(1, width);
      const h = Math.max(1, height);
      renderer.setPixelRatio(cappedPixelRatio(pixelRatio));
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    },
    render: () => {
      renderer.render(scene, camera);
    },
    pick: (clientX, clientY) => {
      const rect = canvas.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return null;
      pointer.x = ((clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const hit = raycaster.intersectObjects(root.children, false)[0]?.object as Pickable | undefined;
      const kind = hit?.userData.pickKind;
      const id = hit?.userData.pickId;
      if (!kind || !id) return null;
      return { kind, id };
    },
    dispose: () => {
      clearGroup(root);
      renderer.dispose();
    },
  };
}
