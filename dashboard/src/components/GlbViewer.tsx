import { useEffect, useRef, useState } from "react";

/** Minimal GLB viewer, no dependencies: geometry and base colour only (no textures, no skinning).
 *  Drag to orbit, wheel to zoom. Enough to judge silhouette, proportion and topology. */

type Mat = Float32Array;
type Prim = { pos: Float32Array; nrm: Float32Array; idx: Uint32Array | null; color: [number, number, number, number]; model: Mat };

const identity = (): Mat => new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);

function mul(a: Mat, b: Mat): Mat {
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++)
    for (let r = 0; r < 4; r++) {
      let s = 0;
      for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k];
      o[c * 4 + r] = s;
    }
  return o;
}

function trs(t: number[], q: number[], s: number[]): Mat {
  const [x, y, z, w] = q;
  const m = identity();
  m[0] = (1 - 2 * (y * y + z * z)) * s[0];
  m[1] = 2 * (x * y + z * w) * s[0];
  m[2] = 2 * (x * z - y * w) * s[0];
  m[4] = 2 * (x * y - z * w) * s[1];
  m[5] = (1 - 2 * (x * x + z * z)) * s[1];
  m[6] = 2 * (y * z + x * w) * s[1];
  m[8] = 2 * (x * z + y * w) * s[2];
  m[9] = 2 * (y * z - x * w) * s[2];
  m[10] = (1 - 2 * (x * x + y * y)) * s[2];
  m[12] = t[0];
  m[13] = t[1];
  m[14] = t[2];
  return m;
}

const COMP: Record<number, number> = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 };
const NCOMP: Record<string, number> = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 };

type Gltf = {
  scene?: number;
  scenes?: { nodes?: number[] }[];
  nodes?: { children?: number[]; mesh?: number; matrix?: number[]; translation?: number[]; rotation?: number[]; scale?: number[] }[];
  meshes?: { primitives: { attributes: Record<string, number>; indices?: number; material?: number; mode?: number }[] }[];
  materials?: { pbrMetallicRoughness?: { baseColorFactor?: number[] } }[];
  accessors?: { bufferView?: number; byteOffset?: number; componentType: number; count: number; type: string }[];
  bufferViews?: { byteOffset?: number; byteStride?: number }[];
};

export function parseGlb(buf: ArrayBuffer): Prim[] {
  const dv = new DataView(buf);
  if (dv.getUint32(0, true) !== 0x46546c67) throw new Error("not a GLB file");
  let off = 12;
  let json: Gltf | null = null;
  let bin = 0;
  let binLen = 0;
  while (off + 8 <= buf.byteLength) {
    const len = dv.getUint32(off, true);
    const type = dv.getUint32(off + 4, true);
    if (type === 0x4e4f534a) json = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, off + 8, len))) as Gltf;
    else if (type === 0x004e4942) {
      bin = off + 8;
      binLen = len;
    }
    off += 8 + len;
  }
  if (!json) throw new Error("GLB has no JSON chunk");
  const g = json;
  const read = (acc: number): { data: number[]; n: number } => {
    const a = g.accessors?.[acc];
    if (!a || a.bufferView === undefined) throw new Error("unsupported accessor");
    const bv = g.bufferViews?.[a.bufferView];
    const n = NCOMP[a.type];
    const size = COMP[a.componentType];
    const stride = bv?.byteStride || n * size;
    const base = bin + (bv?.byteOffset || 0) + (a.byteOffset || 0);
    if (base + (a.count - 1) * stride + n * size > bin + binLen) throw new Error("accessor out of range");
    const data: number[] = [];
    for (let i = 0; i < a.count; i++)
      for (let c = 0; c < n; c++) {
        const p = base + i * stride + c * size;
        data.push(
          a.componentType === 5126 ? dv.getFloat32(p, true)
            : a.componentType === 5125 ? dv.getUint32(p, true)
            : a.componentType === 5123 ? dv.getUint16(p, true)
            : a.componentType === 5121 ? dv.getUint8(p)
            : a.componentType === 5122 ? dv.getInt16(p, true)
            : dv.getInt8(p),
        );
      }
    return { data, n };
  };
  const prims: Prim[] = [];
  const walk = (ni: number, parent: Mat, depth: number) => {
    const node = g.nodes?.[ni];
    if (!node || depth > 64) return;
    const local = node.matrix ? new Float32Array(node.matrix) : trs(node.translation || [0, 0, 0], node.rotation || [0, 0, 0, 1], node.scale || [1, 1, 1]);
    const world = mul(parent, local);
    if (node.mesh !== undefined) {
      for (const p of g.meshes?.[node.mesh]?.primitives || []) {
        if ((p.mode ?? 4) !== 4 || p.attributes.POSITION === undefined) continue;
        const pos = read(p.attributes.POSITION).data;
        let idx = p.indices !== undefined ? read(p.indices).data : null;
        let nrm = p.attributes.NORMAL !== undefined ? read(p.attributes.NORMAL).data : null;
        let positions = pos;
        if (!nrm) {
          // No normals: expand to flat-shaded triangles.
          const tri = idx || pos.map((_, i) => i).filter((_, i) => i % 3 === 0);
          const ip = idx || Array.from({ length: pos.length / 3 }, (_, i) => i);
          const p2: number[] = [];
          const n2: number[] = [];
          for (let t = 0; t + 2 < ip.length; t += 3) {
            const [a, b, c] = [ip[t], ip[t + 1], ip[t + 2]];
            const v = [a, b, c].map((i) => [pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]]);
            const e1 = [v[1][0] - v[0][0], v[1][1] - v[0][1], v[1][2] - v[0][2]];
            const e2 = [v[2][0] - v[0][0], v[2][1] - v[0][1], v[2][2] - v[0][2]];
            const n = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]];
            const l = Math.hypot(n[0], n[1], n[2]) || 1;
            for (const vv of v) {
              p2.push(...vv);
              n2.push(n[0] / l, n[1] / l, n[2] / l);
            }
          }
          void tri;
          positions = p2;
          nrm = n2;
          idx = null;
        }
        const color = (g.materials?.[p.material ?? -1]?.pbrMetallicRoughness?.baseColorFactor || [0.8, 0.8, 0.82, 1]) as [number, number, number, number];
        prims.push({ pos: new Float32Array(positions), nrm: new Float32Array(nrm), idx: idx ? new Uint32Array(idx) : null, color, model: world });
      }
    }
    for (const c of node.children || []) walk(c, world, depth + 1);
  };
  const scene = g.scenes?.[g.scene ?? 0];
  for (const n of scene?.nodes || []) walk(n, identity(), 0);
  if (!prims.length) throw new Error("no triangle meshes found");
  return prims;
}

function perspective(fov: number, aspect: number, near: number, far: number): Mat {
  const f = 1 / Math.tan(fov / 2);
  const m = new Float32Array(16);
  m[0] = f / aspect;
  m[5] = f;
  m[10] = (far + near) / (near - far);
  m[11] = -1;
  m[14] = (2 * far * near) / (near - far);
  return m;
}

const VS = `attribute vec3 p;attribute vec3 n;uniform mat4 mvp;uniform mat4 mdl;varying vec3 vn;
void main(){vn=mat3(mdl)*n;gl_Position=mvp*vec4(p,1.0);}`;
const FS = `precision mediump float;varying vec3 vn;uniform vec4 col;
void main(){vec3 n=normalize(vn);float l=0.35+0.65*max(dot(n,normalize(vec3(0.4,0.8,0.5))),0.0)+0.15*max(dot(n,vec3(-0.6,-0.2,-0.4)),0.0);gl_FragColor=vec4(col.rgb*l,1.0);}`;

export function GlbViewer({ url }: { url: string }) {
  const canvas = useRef<HTMLCanvasElement | null>(null);
  const [error, setError] = useState("");
  const [stats, setStats] = useState("");

  useEffect(() => {
    let dead = false;
    let raf = 0;
    setError("");
    const run = async () => {
      const response = await fetch(url, { cache: "no-store", credentials: "omit", redirect: "error" });
      if (!response.ok) throw new Error(`Request failed (${response.status})`);
      const prims = parseGlb(await response.arrayBuffer());
      if (dead) return;
      const el = canvas.current;
      const gl = el?.getContext("webgl");
      if (!el || !gl) throw new Error("WebGL is not available here");
      const sh = (type: number, src: string) => {
        const s = gl.createShader(type)!;
        gl.shaderSource(s, src);
        gl.compileShader(s);
        return s;
      };
      const prog = gl.createProgram()!;
      gl.attachShader(prog, sh(gl.VERTEX_SHADER, VS));
      gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FS));
      gl.linkProgram(prog);
      gl.useProgram(prog);
      gl.getExtension("OES_element_index_uint");
      const lp = gl.getAttribLocation(prog, "p");
      const ln = gl.getAttribLocation(prog, "n");
      // World-space bounds for framing.
      let lo = [Infinity, Infinity, Infinity];
      let hi = [-Infinity, -Infinity, -Infinity];
      let tris = 0;
      const bufs = prims.map((pr) => {
        for (let i = 0; i < pr.pos.length; i += 3) {
          const x = pr.pos[i], y = pr.pos[i + 1], z = pr.pos[i + 2];
          const w = [0, 1, 2].map((r) => pr.model[r] * x + pr.model[4 + r] * y + pr.model[8 + r] * z + pr.model[12 + r]);
          lo = lo.map((v, k) => Math.min(v, w[k]));
          hi = hi.map((v, k) => Math.max(v, w[k]));
        }
        tris += (pr.idx ? pr.idx.length : pr.pos.length / 3) / 3;
        const mk = (data: Float32Array | Uint32Array, target: number) => {
          const b = gl.createBuffer();
          gl.bindBuffer(target, b);
          gl.bufferData(target, data, gl.STATIC_DRAW);
          return b;
        };
        return { p: mk(pr.pos, gl.ARRAY_BUFFER), n: mk(pr.nrm, gl.ARRAY_BUFFER), i: pr.idx ? mk(pr.idx, gl.ELEMENT_ARRAY_BUFFER) : null };
      });
      const centre = lo.map((v, k) => (v + hi[k]) / 2);
      const radius = Math.max(Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 2, 1e-6);
      setStats(`${prims.length} mesh part${prims.length === 1 ? "" : "s"} · ${Math.round(tris).toLocaleString()} triangles · ${(hi[0] - lo[0]).toFixed(2)} × ${(hi[1] - lo[1]).toFixed(2)} × ${(hi[2] - lo[2]).toFixed(2)}`);
      let yaw = 0.6, pitch = 0.25, dist = radius * 2.6, drag: [number, number] | null = null;
      const onDown = (e: PointerEvent) => { drag = [e.clientX, e.clientY]; el.setPointerCapture(e.pointerId); };
      const onUp = () => { drag = null; };
      const onMove = (e: PointerEvent) => {
        if (!drag) return;
        yaw -= (e.clientX - drag[0]) * 0.01;
        pitch = Math.max(-1.5, Math.min(1.5, pitch + (e.clientY - drag[1]) * 0.01));
        drag = [e.clientX, e.clientY];
      };
      const onWheel = (e: WheelEvent) => { e.preventDefault(); dist = Math.max(radius * 0.4, Math.min(radius * 12, dist * (e.deltaY < 0 ? 0.9 : 1.1))); };
      el.addEventListener("pointerdown", onDown);
      el.addEventListener("pointerup", onUp);
      el.addEventListener("pointermove", onMove);
      el.addEventListener("wheel", onWheel, { passive: false });
      const draw = () => {
        if (dead) return;
        const w = el.clientWidth || 640, h = el.clientHeight || 480;
        if (el.width !== w || el.height !== h) { el.width = w; el.height = h; }
        gl.viewport(0, 0, w, h);
        gl.clearColor(0.1, 0.1, 0.13, 1);
        gl.enable(gl.DEPTH_TEST);
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        const cx = centre[0] + dist * Math.cos(pitch) * Math.sin(yaw);
        const cy = centre[1] + dist * Math.sin(pitch);
        const cz = centre[2] + dist * Math.cos(pitch) * Math.cos(yaw);
        // look-at
        const f = [centre[0] - cx, centre[1] - cy, centre[2] - cz];
        const fl = Math.hypot(...f); f[0] /= fl; f[1] /= fl; f[2] /= fl;
        const s = [f[1] * 0 - f[2] * 1, f[2] * 0 - f[0] * 0, f[0] * 1 - f[1] * 0]; // f x up(0,1,0)
        const sl = Math.hypot(...s) || 1; s[0] /= sl; s[1] /= sl; s[2] /= sl;
        const u = [s[1] * f[2] - s[2] * f[1], s[2] * f[0] - s[0] * f[2], s[0] * f[1] - s[1] * f[0]];
        const view = new Float32Array([s[0], u[0], -f[0], 0, s[1], u[1], -f[1], 0, s[2], u[2], -f[2], 0,
          -(s[0] * cx + s[1] * cy + s[2] * cz), -(u[0] * cx + u[1] * cy + u[2] * cz), f[0] * cx + f[1] * cy + f[2] * cz, 1]);
        const proj = perspective(0.8, w / h, radius * 0.05, radius * 40);
        prims.forEach((pr, k) => {
          gl.uniformMatrix4fv(gl.getUniformLocation(prog, "mvp"), false, mul(proj, mul(view, pr.model)));
          gl.uniformMatrix4fv(gl.getUniformLocation(prog, "mdl"), false, pr.model);
          gl.uniform4fv(gl.getUniformLocation(prog, "col"), pr.color);
          gl.bindBuffer(gl.ARRAY_BUFFER, bufs[k].p);
          gl.enableVertexAttribArray(lp);
          gl.vertexAttribPointer(lp, 3, gl.FLOAT, false, 0, 0);
          gl.bindBuffer(gl.ARRAY_BUFFER, bufs[k].n);
          gl.enableVertexAttribArray(ln);
          gl.vertexAttribPointer(ln, 3, gl.FLOAT, false, 0, 0);
          if (bufs[k].i) {
            gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, bufs[k].i);
            gl.drawElements(gl.TRIANGLES, pr.idx!.length, gl.UNSIGNED_INT, 0);
          } else {
            gl.drawArrays(gl.TRIANGLES, 0, pr.pos.length / 3);
          }
        });
        raf = requestAnimationFrame(draw);
      };
      draw();
    };
    run().catch((reason: unknown) => { if (!dead) setError(reason instanceof Error ? reason.message : "model failed"); });
    return () => { dead = true; cancelAnimationFrame(raf); };
  }, [url]);

  return (
    <div>
      {error ? <p className="error" role="alert">{error}</p> : <canvas ref={canvas} aria-label="3D model viewer" style={{ width: "100%", height: 460, borderRadius: 8, touchAction: "none", background: "#1a1a21" }} />}
      <p className="muted">{stats || "Drag to orbit, wheel to zoom. Geometry and base colour only; textures are not shown."}</p>
    </div>
  );
}
