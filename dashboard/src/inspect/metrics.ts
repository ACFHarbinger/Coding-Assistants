/**
 * Pure, DOM-free image metrics for the dashboard Inspect view.
 *
 * All images are RGBA, row-major, 8 bit. Semi-transparent pixels are first
 * composited on white, then compared. Every metric needs equal-size inputs
 * (use fitToSize first if they differ); otherwise diffMetrics throws
 * Error('size mismatch').
 *
 * Definitions (what is actually implemented):
 * - mae: mean absolute error over the R, G and B channels, 0..255.
 * - psnr: 10*log10(255^2 / MSE) in dB over RGB; 99 when the images are
 *   identical (MSE == 0), and never above 99.
 * - ssim: mean SSIM on Rec.709 luma using an 8x8 UNIFORM window, stride 4,
 *   K1 = 0.01, K2 = 0.03, L = 255. This is NOT the Gaussian-window (11x11,
 *   sigma 1.5, stride 1) reference implementation, so values will differ a
 *   little from skimage / pyiqa. Trap (Nilsson & Akenine-Moller, "Understanding
 *   SSIM"): SSIM is unstable where both windows are almost flat and dark. A
 *   black image against a 2/255 near-black image scores about 0.62 here even
 *   though the eye sees no difference, because C1 = (K1*L)^2 ~ 6.5 is small
 *   next to the squared mean difference. Flat black ink fills hit this regime,
 *   so read ssim together with mae / changedPct, never alone.
 * - gmsd: Gradient Magnitude Similarity Deviation, Xue et al. 2014
 *   (arXiv:1308.3052). Implemented as in the paper: luma, 2x2 average filter
 *   with stride-2 downsampling, Prewitt 3x3 gradients (kernels scaled by 1/3,
 *   edge pixels replicated), GMS = (2*m1*m2 + c) / (m1^2 + m2^2 + c) with
 *   c = 170 on a 0..255 scale, and gmsd = standard deviation (population) of
 *   the GMS map. 0 means identical; higher means more different.
 * - deltaE: mean CIE76 delta E, i.e. Euclidean distance in CIE Lab (sRGB to
 *   linear, D65 white). It is CIE76, NOT CIEDE2000, so it over-weights
 *   saturated colours relative to CIEDE2000.
 * - changedPct: percentage (0..100) of pixels whose max RGB channel
 *   difference is greater than 8.
 */

export type Img = { width: number; height: number; data: Uint8ClampedArray };

export type DiffMetrics = {
  mae: number;
  psnr: number;
  ssim: number;
  gmsd: number;
  deltaE: number;
  changedPct: number;
};

const CHANGED_THRESHOLD = 8;

/** Alpha-composite a channel value on white. */
function onWhite(c: number, a: number): number {
  return a === 255 ? c : (c * a + 255 * (255 - a)) / 255;
}

/** Flattened RGB (on white) as a Float32Array of length 3*w*h. */
function flatRgb(img: Img): Float32Array {
  const n = img.width * img.height;
  const out = new Float32Array(n * 3);
  const d = img.data;
  for (let i = 0; i < n; i++) {
    const a = d[i * 4 + 3];
    out[i * 3] = onWhite(d[i * 4], a);
    out[i * 3 + 1] = onWhite(d[i * 4 + 1], a);
    out[i * 3 + 2] = onWhite(d[i * 4 + 2], a);
  }
  return out;
}

function lumaOf(rgb: Float32Array): Float32Array {
  const n = rgb.length / 3;
  const out = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    out[i] = 0.2126 * rgb[i * 3] + 0.7152 * rgb[i * 3 + 1] + 0.0722 * rgb[i * 3 + 2];
  }
  return out;
}

/** Rec.709 luma, 0..255 (alpha composited on white). */
export function toGray(img: Img): Float32Array {
  return lumaOf(flatRgb(img));
}

/** Prewitt gradient magnitude (kernels scaled by 1/3), edges replicated. */
function prewittMagnitude(g: Float32Array, w: number, h: number): Float32Array {
  const out = new Float32Array(w * h);
  for (let y = 0; y < h; y++) {
    const y0 = Math.max(0, y - 1) * w;
    const y1 = y * w;
    const y2 = Math.min(h - 1, y + 1) * w;
    for (let x = 0; x < w; x++) {
      const xm = Math.max(0, x - 1);
      const xp = Math.min(w - 1, x + 1);
      const gx =
        (g[y0 + xp] + g[y1 + xp] + g[y2 + xp] - g[y0 + xm] - g[y1 + xm] - g[y2 + xm]) / 3;
      const gy =
        (g[y2 + xm] + g[y2 + x] + g[y2 + xp] - g[y0 + xm] - g[y0 + x] - g[y0 + xp]) / 3;
      out[y1 + x] = Math.sqrt(gx * gx + gy * gy);
    }
  }
  return out;
}

/** Sobel gradient magnitude as grey RGBA, normalised so the maximum is 255. */
export function sobelEdges(img: Img): Img {
  const { width: w, height: h } = img;
  const g = toGray(img);
  const mag = new Float32Array(w * h);
  let max = 0;
  for (let y = 0; y < h; y++) {
    const y0 = Math.max(0, y - 1) * w;
    const y1 = y * w;
    const y2 = Math.min(h - 1, y + 1) * w;
    for (let x = 0; x < w; x++) {
      const xm = Math.max(0, x - 1);
      const xp = Math.min(w - 1, x + 1);
      const gx =
        g[y0 + xp] + 2 * g[y1 + xp] + g[y2 + xp] - g[y0 + xm] - 2 * g[y1 + xm] - g[y2 + xm];
      const gy =
        g[y2 + xm] + 2 * g[y2 + x] + g[y2 + xp] - g[y0 + xm] - 2 * g[y0 + x] - g[y0 + xp];
      const m = Math.sqrt(gx * gx + gy * gy);
      mag[y1 + x] = m;
      if (m > max) max = m;
    }
  }
  const data = new Uint8ClampedArray(w * h * 4);
  const k = max > 0 ? 255 / max : 0;
  for (let i = 0; i < w * h; i++) {
    const v = Math.round(mag[i] * k);
    data[i * 4] = v;
    data[i * 4 + 1] = v;
    data[i * 4 + 2] = v;
    data[i * 4 + 3] = 255;
  }
  return { width: w, height: h, data };
}

/**
 * Colour-coded overlay of two Sobel edge maps (same size).
 * Shared edges render neutral grey/white so scene geometry stays readable;
 * edges stronger in A render cyan (#00e5ff) and edges stronger in B render
 * coral/magenta (#ff4d6d).
 */
export function edgeOverlay(edgesA: Img, edgesB: Img): Img {
  assertSameSize(edgesA, edgesB);
  const { width: w, height: h } = edgesA;
  const n = w * h;
  const out = new Uint8ClampedArray(n * 4);
  for (let i = 0; i < n; i++) {
    const p = i * 4;
    const ea = edgesA.data[p];
    const eb = edgesB.data[p];
    const shared = Math.min(ea, eb);
    const onlyA = Math.max(0, ea - eb);
    const onlyB = Math.max(0, eb - ea);
    const base = Math.round(shared * 0.55);
    out[p] = Math.min(255, base + onlyB);
    out[p + 1] = Math.min(255, base + Math.round(onlyA * 0.9) + Math.round(onlyB * 0.3));
    out[p + 2] = Math.min(255, base + onlyA + Math.round(onlyB * 0.43));
    out[p + 3] = 255;
  }
  return { width: w, height: h, data: out };
}

/** Pixel-exact absolute difference of two Sobel edge maps (same size). */
export function edgeDiff(edgesA: Img, edgesB: Img): Img {
  assertSameSize(edgesA, edgesB);
  const { width: w, height: h } = edgesA;
  const n = w * h;
  const out = new Uint8ClampedArray(n * 4);
  for (let i = 0; i < n; i++) {
    const p = i * 4;
    const d = Math.abs(edgesA.data[p] - edgesB.data[p]);
    out[p] = d;
    out[p + 1] = d;
    out[p + 2] = d;
    out[p + 3] = 255;
  }
  return { width: w, height: h, data: out };
}

function ssimLuma(a: Float32Array, b: Float32Array, w: number, h: number): number {
  const WIN = 8;
  const STRIDE = 4;
  const C1 = (0.01 * 255) ** 2;
  const C2 = (0.03 * 255) ** 2;
  // Images smaller than the window: use one window over the whole image.
  const ww = Math.min(WIN, w);
  const wh = Math.min(WIN, h);
  const cnt = ww * wh;
  let total = 0;
  let windows = 0;
  for (let y = 0; y + wh <= h; y += STRIDE) {
    for (let x = 0; x + ww <= w; x += STRIDE) {
      let sa = 0, sb = 0, saa = 0, sbb = 0, sab = 0;
      for (let j = 0; j < wh; j++) {
        let p = (y + j) * w + x;
        for (let i = 0; i < ww; i++, p++) {
          const va = a[p];
          const vb = b[p];
          sa += va;
          sb += vb;
          saa += va * va;
          sbb += vb * vb;
          sab += va * vb;
        }
      }
      const ma = sa / cnt;
      const mb = sb / cnt;
      const va = Math.max(0, saa / cnt - ma * ma);
      const vb = Math.max(0, sbb / cnt - mb * mb);
      const cov = sab / cnt - ma * mb;
      total +=
        ((2 * ma * mb + C1) * (2 * cov + C2)) / ((ma * ma + mb * mb + C1) * (va + vb + C2));
      windows++;
    }
  }
  return windows > 0 ? total / windows : 1;
}

function gmsdLuma(a: Float32Array, b: Float32Array, w: number, h: number): number {
  const C = 170;
  // 2x2 average filter then stride-2 downsample (paper's preprocessing).
  const dw = Math.max(1, Math.floor(w / 2));
  const dh = Math.max(1, Math.floor(h / 2));
  const down = (g: Float32Array): Float32Array => {
    const o = new Float32Array(dw * dh);
    for (let y = 0; y < dh; y++) {
      const y0 = Math.min(h - 1, 2 * y) * w;
      const y1 = Math.min(h - 1, 2 * y + 1) * w;
      for (let x = 0; x < dw; x++) {
        const x0 = Math.min(w - 1, 2 * x);
        const x1 = Math.min(w - 1, 2 * x + 1);
        o[y * dw + x] = (g[y0 + x0] + g[y0 + x1] + g[y1 + x0] + g[y1 + x1]) / 4;
      }
    }
    return o;
  };
  const m1 = prewittMagnitude(down(a), dw, dh);
  const m2 = prewittMagnitude(down(b), dw, dh);
  const n = dw * dh;
  let sum = 0;
  const gms = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const v = (2 * m1[i] * m2[i] + C) / (m1[i] * m1[i] + m2[i] * m2[i] + C);
    gms[i] = v;
    sum += v;
  }
  const mean = sum / n;
  let acc = 0;
  for (let i = 0; i < n; i++) {
    const d = gms[i] - mean;
    acc += d * d;
  }
  return Math.sqrt(acc / n);
}

// sRGB (0..255) -> linear light lookup.
const LINEAR = (() => {
  const t = new Float32Array(256);
  for (let i = 0; i < 256; i++) {
    const c = i / 255;
    t[i] = c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  }
  return t;
})();

const XN = 0.95047;
const ZN = 1.08883;

function labF(t: number): number {
  return t > 216 / 24389 ? Math.cbrt(t) : (24389 / 27 * t + 16) / 116;
}

function toLab(r: number, g: number, b: number, out: Float32Array): void {
  // r,g,b may be fractional (alpha composite); round to the LUT.
  const lr = LINEAR[Math.round(r)];
  const lg = LINEAR[Math.round(g)];
  const lb = LINEAR[Math.round(b)];
  const x = 0.4124564 * lr + 0.3575761 * lg + 0.1804375 * lb;
  const y = 0.2126729 * lr + 0.7151522 * lg + 0.072175 * lb;
  const z = 0.0193339 * lr + 0.119192 * lg + 0.9503041 * lb;
  const fx = labF(x / XN);
  const fy = labF(y);
  const fz = labF(z / ZN);
  out[0] = 116 * fy - 16;
  out[1] = 500 * (fx - fy);
  out[2] = 200 * (fy - fz);
}

function assertSameSize(a: Img, b: Img): void {
  if (a.width !== b.width || a.height !== b.height) throw new Error('size mismatch');
}

export function diffMetrics(a: Img, b: Img): DiffMetrics {
  assertSameSize(a, b);
  const w = a.width;
  const h = a.height;
  const n = w * h;
  if (n === 0) {
    return { mae: 0, psnr: 99, ssim: 1, gmsd: 0, deltaE: 0, changedPct: 0 };
  }
  const ra = flatRgb(a);
  const rb = flatRgb(b);
  let abs = 0;
  let sq = 0;
  let changed = 0;
  let de = 0;
  const la = new Float32Array(3);
  const lb = new Float32Array(3);
  for (let i = 0; i < n; i++) {
    const dr = Math.abs(ra[i * 3] - rb[i * 3]);
    const dg = Math.abs(ra[i * 3 + 1] - rb[i * 3 + 1]);
    const db = Math.abs(ra[i * 3 + 2] - rb[i * 3 + 2]);
    abs += dr + dg + db;
    sq += dr * dr + dg * dg + db * db;
    if (Math.max(dr, dg, db) > CHANGED_THRESHOLD) changed++;
    if (dr + dg + db === 0) continue; // identical pixel: delta E is 0
    toLab(ra[i * 3], ra[i * 3 + 1], ra[i * 3 + 2], la);
    toLab(rb[i * 3], rb[i * 3 + 1], rb[i * 3 + 2], lb);
    const dl = la[0] - lb[0];
    const da = la[1] - lb[1];
    const dbb = la[2] - lb[2];
    de += Math.sqrt(dl * dl + da * da + dbb * dbb);
  }
  const mse = sq / (n * 3);
  const psnr = mse === 0 ? 99 : Math.min(99, 10 * Math.log10((255 * 255) / mse));
  const ga = lumaOf(ra);
  const gb = lumaOf(rb);
  return {
    mae: abs / (n * 3),
    psnr,
    ssim: ssimLuma(ga, gb, w, h),
    gmsd: gmsdLuma(ga, gb, w, h),
    deltaE: de / n,
    changedPct: (changed / n) * 100,
  };
}

/**
 * Heatmap of the per-pixel max-channel absolute difference. Colour ramp is
 * blue -> yellow -> red; fully transparent where the difference is 0.
 * `gain` (default 4) multiplies the normalised difference before the ramp, so
 * small differences are visible; the ramp saturates at red.
 */
export function diffHeatmap(a: Img, b: Img, opts?: { gain?: number }): Img {
  assertSameSize(a, b);
  const gain = opts?.gain ?? 4;
  const n = a.width * a.height;
  const out = new Uint8ClampedArray(n * 4);
  const ra = flatRgb(a);
  const rb = flatRgb(b);
  for (let i = 0; i < n; i++) {
    const d = Math.max(
      Math.abs(ra[i * 3] - rb[i * 3]),
      Math.abs(ra[i * 3 + 1] - rb[i * 3 + 1]),
      Math.abs(ra[i * 3 + 2] - rb[i * 3 + 2]),
    );
    if (d === 0) continue; // stays 0,0,0,0
    const t = Math.min(1, (d / 255) * gain);
    let r: number, g: number, bl: number;
    if (t < 0.5) {
      const u = t * 2; // blue (0,0,255) -> yellow (255,255,0)
      r = 255 * u;
      g = 255 * u;
      bl = 255 * (1 - u);
    } else {
      const u = (t - 0.5) * 2; // yellow -> red (255,0,0)
      r = 255;
      g = 255 * (1 - u);
      bl = 0;
    }
    out[i * 4] = r;
    out[i * 4 + 1] = g;
    out[i * 4 + 2] = bl;
    out[i * 4 + 3] = 255;
  }
  return { width: a.width, height: a.height, data: out };
}

const hex2 = (v: number): string => v.toString(16).padStart(2, '0');

/** RGBA at integer pixel (x, y), or null when out of bounds. hex is #rrggbb. */
export function pixelAt(
  img: Img,
  x: number,
  y: number,
): { r: number; g: number; b: number; a: number; hex: string } | null {
  const xi = Math.floor(x);
  const yi = Math.floor(y);
  if (!(xi >= 0 && yi >= 0 && xi < img.width && yi < img.height)) return null;
  const i = (yi * img.width + xi) * 4;
  const r = img.data[i];
  const g = img.data[i + 1];
  const b = img.data[i + 2];
  return { r, g, b, a: img.data[i + 3], hex: `#${hex2(r)}${hex2(g)}${hex2(b)}` };
}

/** Nearest-neighbour resize (no filtering, so flat cels stay crisp). */
export function fitToSize(img: Img, width: number, height: number): Img {
  const data = new Uint8ClampedArray(width * height * 4);
  if (img.width > 0 && img.height > 0) {
    for (let y = 0; y < height; y++) {
      const sy = Math.min(img.height - 1, Math.floor(((y + 0.5) * img.height) / height));
      for (let x = 0; x < width; x++) {
        const sx = Math.min(img.width - 1, Math.floor(((x + 0.5) * img.width) / width));
        const s = (sy * img.width + sx) * 4;
        const d = (y * width + x) * 4;
        data[d] = img.data[s];
        data[d + 1] = img.data[s + 1];
        data[d + 2] = img.data[s + 2];
        data[d + 3] = img.data[s + 3];
      }
    }
  }
  return { width, height, data };
}
