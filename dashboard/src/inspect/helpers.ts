/** Pure helpers for the Inspect screen: hash parsing, view transform math, pixel text, modes. */

export type InspectRef = { root: string; path: string };
export type InspectHash = { a: InspectRef | null; b: InspectRef | null; worktree: string };

export type InspectMode = "side" | "swipe" | "blink" | "diff" | "edges" | "a" | "b";
export const MODES: { id: InspectMode; label: string }[] = [
  { id: "side", label: "Side by side" },
  { id: "swipe", label: "Swipe" },
  { id: "blink", label: "Blink" },
  { id: "diff", label: "Difference" },
  { id: "edges", label: "Edges" },
  { id: "a", label: "A only" },
  { id: "b", label: "B only" },
];

export const IMAGE_RE = /\.(png|jpe?g|webp)$/i;
export const isImageName = (name: string) => IMAGE_RE.test(name);

export function parseRef(raw: string | null | undefined): InspectRef | null {
  if (!raw) return null;
  const at = raw.indexOf(":");
  if (at <= 0 || at === raw.length - 1) return null;
  return { root: raw.slice(0, at), path: raw.slice(at + 1) };
}

export const refText = (ref: InspectRef | null) => (ref ? `${ref.root}:${ref.path}` : "");

export function parseInspectHash(hash: string): InspectHash {
  const raw = hash.replace(/^#\/?/, "");
  const q = raw.indexOf("?");
  const params = new URLSearchParams(q < 0 ? "" : raw.slice(q + 1));
  return { a: parseRef(params.get("a")), b: parseRef(params.get("b")), worktree: (params.get("worktree") || "").trim() };
}

export function buildInspectHash(a: InspectRef | null, b: InspectRef | null, worktree: string): string {
  const params = new URLSearchParams();
  if (a) params.set("a", refText(a));
  if (b) params.set("b", refText(b));
  if (worktree) params.set("worktree", worktree);
  const query = params.toString();
  return `#/inspect${query ? `?${query}` : ""}`;
}

export type View = { zoom: number; x: number; y: number };
export const ZOOM_MIN = 0.05;
export const ZOOM_MAX = 64;
export const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

/** Scale and offset that fit and centre an image in a viewport. */
export function fitView(vw: number, vh: number, iw: number, ih: number): View {
  if (iw <= 0 || ih <= 0 || vw <= 0 || vh <= 0) return { zoom: 1, x: 0, y: 0 };
  const zoom = clamp(Math.min(vw / iw, vh / ih), ZOOM_MIN, ZOOM_MAX);
  return { zoom, x: (vw - iw * zoom) / 2, y: (vh - ih * zoom) / 2 };
}

/** 1:1 view centred in the viewport. */
export function actualView(vw: number, vh: number, iw: number, ih: number): View {
  return { zoom: 1, x: (vw - iw) / 2, y: (vh - ih) / 2 };
}

/** Zoom by `factor` keeping the screen point (cx, cy) fixed on the same image point. */
export function zoomAt(view: View, factor: number, cx: number, cy: number): View {
  const zoom = clamp(view.zoom * factor, ZOOM_MIN, ZOOM_MAX);
  const k = zoom / view.zoom;
  return { zoom, x: cx - (cx - view.x) * k, y: cy - (cy - view.y) * k };
}

export const panBy = (view: View, dx: number, dy: number): View => ({ ...view, x: view.x + dx, y: view.y + dy });

export function screenToImage(view: View, sx: number, sy: number): { x: number; y: number } {
  return { x: Math.floor((sx - view.x) / view.zoom), y: Math.floor((sy - view.y) / view.zoom) };
}

export function wheelFactor(deltaY: number): number {
  return Math.exp(-clamp(deltaY, -200, 200) * 0.0015);
}

export type Px = { r: number; g: number; b: number; a: number; hex: string };
export const pixelText = (p: Px | null) => (p ? `${p.r},${p.g},${p.b},${p.a} ${p.hex}` : "outside");

/** Per-channel absolute difference, or null when either pixel is missing. */
export function channelDiff(a: Px | null, b: Px | null): { r: number; g: number; b: number; a: number } | null {
  if (!a || !b) return null;
  return { r: Math.abs(a.r - b.r), g: Math.abs(a.g - b.g), b: Math.abs(a.b - b.b), a: Math.abs(a.a - b.a) };
}

export function nextMode(current: InspectMode, step: 1 | -1): InspectMode {
  const i = MODES.findIndex((m) => m.id === current);
  return MODES[(i + step + MODES.length) % MODES.length].id;
}

export const SCORE_LABELS = ["0 unusable", "1 poor", "2 acceptable", "3 good", "4 excellent"];

/** Note stored with the rating of image B so the pair can be recovered later. */
export function ratingNote(a: InspectRef | null, mode: string, note: string): string {
  const head = `Inspect pair, A=${refText(a) || "none"} (rated image is B; ${mode})`;
  const tail = note.trim();
  return (tail ? `${head}. ${tail}` : head).slice(0, 2000);
}
