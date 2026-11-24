import { describe, expect, it } from 'vitest';
import {
  diffHeatmap,
  diffMetrics,
  edgeDiff,
  edgeOverlay,
  fitToSize,
  pixelAt,
  sobelEdges,
  toGray,
  type Img,
} from '../src/inspect/metrics';

function solid(w: number, h: number, r: number, g = r, b = r, a = 255): Img {
  const data = new Uint8ClampedArray(w * h * 4);
  for (let i = 0; i < w * h; i++) data.set([r, g, b, a], i * 4);
  return { width: w, height: h, data };
}

function noisy(w: number, h: number): Img {
  const img = solid(w, h, 0);
  let s = 12345;
  for (let i = 0; i < w * h; i++) {
    s = (s * 1103515245 + 12345) & 0x7fffffff;
    const v = (s >> 8) & 255;
    img.data.set([v, (v * 3) & 255, 255 - v, 255], i * 4);
  }
  return img;
}

describe('inspect metrics', () => {
  it('identical images', () => {
    const a = noisy(32, 32);
    const m = diffMetrics(a, { ...a, data: a.data.slice() });
    expect(m.mae).toBe(0);
    expect(m.psnr).toBe(99);
    expect(m.ssim).toBeCloseTo(1, 10);
    expect(m.gmsd).toBeCloseTo(0, 10);
    expect(m.deltaE).toBe(0);
    expect(m.changedPct).toBe(0);
  });

  it('single pixel change', () => {
    const a = solid(10, 10, 100);
    const b = solid(10, 10, 100);
    b.data.set([200, 100, 100, 255], 0);
    const m = diffMetrics(a, b);
    expect(m.mae).toBeCloseTo(100 / 300, 6);
    expect(m.changedPct).toBeCloseTo(1, 6);
    expect(m.psnr).toBeCloseTo(10 * Math.log10(65025 / (10000 / 300)), 4);
    expect(m.ssim).toBeLessThan(1);
    expect(m.deltaE).toBeGreaterThan(0);
  });

  it('black vs near-black: tiny error but SSIM is only ~0.62', () => {
    const m = diffMetrics(solid(32, 32, 0), solid(32, 32, 2));
    expect(m.mae).toBe(2);
    expect(m.changedPct).toBe(0);
    expect(m.ssim).toBeGreaterThan(0.55);
    expect(m.ssim).toBeLessThan(0.7);
    expect(m.gmsd).toBeCloseTo(0, 10);
  });

  it('uniform shift', () => {
    const m = diffMetrics(solid(16, 16, 100), solid(16, 16, 120));
    expect(m.mae).toBe(20);
    expect(m.psnr).toBeCloseTo(10 * Math.log10(65025 / 400), 4);
    expect(m.changedPct).toBe(100);
    expect(m.deltaE).toBeGreaterThan(5);
  });

  it('composites alpha on white', () => {
    const m = diffMetrics(solid(8, 8, 0, 0, 0, 0), solid(8, 8, 255));
    expect(m.mae).toBe(0);
  });

  it('heatmap is transparent where equal', () => {
    const a = solid(4, 4, 50);
    const b = solid(4, 4, 50);
    b.data.set([250, 50, 50, 255], 5 * 4);
    const h = diffHeatmap(a, b);
    expect(h.data[3]).toBe(0);
    expect(h.data[5 * 4 + 3]).toBe(255);
    expect(h.data[5 * 4]).toBe(255);
    expect(h.data[5 * 4 + 2]).toBe(0);
    const faint = solid(4, 4, 50);
    faint.data.set([54, 50, 50, 255], 0);
    expect(diffHeatmap(a, faint, { gain: 1 }).data[2]).toBeGreaterThan(200); // blue-ish
  });

  it('fitToSize round trip and nearest neighbour', () => {
    const a = noisy(5, 7);
    const up = fitToSize(a, 10, 14);
    expect(up.width).toBe(10);
    const back = fitToSize(up, 5, 7);
    expect(Array.from(back.data)).toEqual(Array.from(a.data));
    expect(Array.from(fitToSize(a, 5, 7).data)).toEqual(Array.from(a.data));
  });

  it('pixelAt bounds and hex', () => {
    const a = solid(3, 2, 0);
    a.data.set([255, 0, 171, 128], (1 * 3 + 2) * 4);
    expect(pixelAt(a, 2, 1)).toEqual({ r: 255, g: 0, b: 171, a: 128, hex: '#ff00ab' });
    expect(pixelAt(a, 3, 0)).toBeNull();
    expect(pixelAt(a, -1, 0)).toBeNull();
    expect(pixelAt(a, 0, 2)).toBeNull();
  });

  it('size mismatch throws', () => {
    expect(() => diffMetrics(solid(2, 2, 0), solid(3, 2, 0))).toThrow('size mismatch');
    expect(() => diffHeatmap(solid(2, 2, 0), solid(2, 3, 0))).toThrow('size mismatch');
  });

  it('toGray and sobelEdges', () => {
    expect(toGray(solid(1, 1, 255))[0]).toBeCloseTo(255, 3);
    const img = solid(8, 8, 0);
    for (let y = 0; y < 8; y++) for (let x = 4; x < 8; x++) img.data.set([255, 255, 255, 255], (y * 8 + x) * 4);
    const e = sobelEdges(img);
    expect(e.data[(3 * 8 + 4) * 4]).toBe(255);
    expect(e.data[(3 * 8 + 1) * 4]).toBe(0);
  });

  it('edgeOverlay keeps shared edges visible and colours A vs B shifts', () => {
    const ea = solid(4, 4, 0);
    const eb = solid(4, 4, 0);
    ea.data.set([200, 200, 200, 255], 0); // shared edge
    eb.data.set([200, 200, 200, 255], 0);
    ea.data.set([200, 200, 200, 255], 4); // A-only edge -> cyan (B > R)
    eb.data.set([200, 200, 200, 255], 8); // B-only edge -> coral (R > B)
    const ov = edgeOverlay(ea, eb);
    expect(ov.data[0]).toBeGreaterThan(80); // shared stays visible, not black
    expect(ov.data[0]).toBe(ov.data[2]);
    expect(ov.data[6]).toBeGreaterThan(ov.data[4]); // A-only cyan
    expect(ov.data[8]).toBeGreaterThan(ov.data[10]); // B-only coral
    const ed = edgeDiff(ea, eb);
    expect(ed.data[0]).toBe(0); // shared cancels in diff-only
    expect(ed.data[4]).toBe(200);
    expect(ed.data[8]).toBe(200);
  });

  it('864x1152 pair is fast enough', () => {
    const a = noisy(864, 1152);
    const b = { ...a, data: a.data.slice() };
    for (let i = 0; i < 20000; i++) b.data[i * 40] = (b.data[i * 40] + 30) & 255;
    const t0 = performance.now();
    const m = diffMetrics(a, b);
    const ms = performance.now() - t0;
    console.log(`diffMetrics 864x1152: ${ms.toFixed(0)} ms`);
    expect(ms).toBeLessThan(5000);
    expect(m.mae).toBeGreaterThan(0);
  });
});
