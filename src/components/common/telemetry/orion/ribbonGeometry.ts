/**
 * Layout for the ribbon flow chart (#383): a hand-rolled Sankey. Ribbon
 * thickness is proportional to its count on one shared scale for both sides,
 * so inbound and outbound widths compare. Pure; no DOM.
 */

export interface RibbonGeometryInput {
  id: string;
  count: number;
  /** Stacked sub-bands; their values sum to `count` (null or 0 parts are not drawn). */
  parts: Array<{ key: string; value: number | null; color: string }>;
}

export interface RibbonBand {
  key: string;
  d: string;
  color: string;
}

export interface PlacedRibbon {
  id: string;
  side: "left" | "right";
  bands: RibbonBand[];
  node: { x: number; y: number; w: number; h: number };
  label: { x: number; y: number; anchor: "start" | "end" };
}

export interface RibbonLayout {
  width: number;
  height: number;
  hub: { x: number; y: number; w: number; h: number };
  ribbons: PlacedRibbon[];
}

export const RIBBON_WIDTH = 640;
const NODE_W = 10;
const PAD_Y = 22;
const GAP = 10;
const ROW = 32;
/** Largest px per event, so one event never fills the chart. */
const MAX_SCALE = 24;
/** Thinnest drawn ribbon, so a small count stays visible and hoverable. */
const MIN_THICKNESS = 3;

/** One cubic band from (x0, y0) to (x1, y1), `h` thick at both ends. */
export function bandPath(x0: number, y0: number, x1: number, y1: number, h: number): string {
  const xm = (x0 + x1) / 2;
  const r = (v: number) => Math.round(v * 10) / 10;
  return `M${r(x0)},${r(y0)} C${r(xm)},${r(y0)} ${r(xm)},${r(y1)} ${r(x1)},${r(y1)} `
    + `L${r(x1)},${r(y1 + h)} C${r(xm)},${r(y1 + h)} ${r(xm)},${r(y0 + h)} ${r(x0)},${r(y0 + h)} Z`;
}

const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);

/**
 * `fan`: the hub sits left and every ribbon leaves it to the right.
 * `bowtie`: the hub sits centre; `left` ribbons enter it, `right` ribbons leave it.
 */
export function layoutRibbons(layout: "fan" | "bowtie", left: RibbonGeometryInput[], right: RibbonGeometryInput[]): RibbonLayout {
  const width = RIBBON_WIDTH;
  const rows = Math.max(left.length, right.length, 1);
  const flowH = Math.max(150, rows * ROW);
  const height = flowH + PAD_Y * 2;
  const maxSide = Math.max(sum(left.map((r) => r.count)), sum(right.map((r) => r.count)), 1);
  const scale = Math.min(MAX_SCALE, (flowH - GAP * (rows - 1)) / maxSide);
  const thick = (count: number) => Math.max(MIN_THICKNESS, count * scale);
  const midY = PAD_Y + flowH / 2;

  const hubX = layout === "fan" ? 168 : width / 2 - NODE_W / 2;
  const leftX = 150;
  const rightX = width - 170;
  const leftThick = left.map((r) => thick(r.count));
  const rightThick = right.map((r) => thick(r.count));
  const hubH = Math.max(sum(leftThick), sum(rightThick), MIN_THICKNESS);
  const hub = { x: hubX, y: midY - hubH / 2, w: NODE_W, h: hubH };

  const place = (ribbons: RibbonGeometryInput[], thickness: number[], side: "left" | "right"): PlacedRibbon[] => {
    let nodeY = midY - (sum(thickness) + GAP * (ribbons.length - 1)) / 2;
    let hubY = midY - sum(thickness) / 2;
    const nodeX = side === "left" ? leftX : rightX;
    return ribbons.map((ribbon, i) => {
      const h = thickness[i];
      const [x0, y0, x1, y1] = side === "right" ? [hubX + NODE_W, hubY, nodeX, nodeY] : [nodeX + NODE_W, nodeY, hubX, hubY];
      let offset = 0;
      const bands: RibbonBand[] = [];
      ribbon.parts.forEach((part) => {
        if (!part.value || part.value <= 0) return;
        const ph = (h * part.value) / Math.max(1, ribbon.count);
        bands.push({ key: part.key, d: bandPath(x0, y0 + offset, x1, y1 + offset, ph), color: part.color });
        offset += ph;
      });
      const placed: PlacedRibbon = {
        id: ribbon.id,
        side,
        bands,
        node: { x: nodeX, y: nodeY, w: NODE_W, h },
        label: side === "right" ? { x: nodeX + NODE_W + 8, y: nodeY + h / 2, anchor: "start" } : { x: nodeX - 8, y: nodeY + h / 2, anchor: "end" },
      };
      nodeY += h + GAP;
      hubY += h;
      return placed;
    });
  };

  return { width, height, hub, ribbons: [...place(left, leftThick, "left"), ...place(right, rightThick, "right")] };
}
