import { useEffect, useRef, useState } from "react";
import type { InspectMode, View } from "../inspect/helpers";
import { panBy, screenToImage, wheelFactor, zoomAt } from "../inspect/helpers";

export type Pin = { x: number; y: number };
export type EdgeMode = "overlay" | "diff" | "a" | "b";
export type Layers = {
  a: CanvasImageSource | null;
  b: CanvasImageSource | null;
  heat: CanvasImageSource | null;
  edgesA: CanvasImageSource | null;
  edgesB: CanvasImageSource | null;
  edgesOverlay: CanvasImageSource | null;
  edgesDiff: CanvasImageSource | null;
};

type Props = {
  frame: { width: number; height: number } | null;
  layers: Layers;
  mode: InspectMode;
  blinkB: boolean;
  diffUnderlay: boolean;
  edgeSel: EdgeMode;
  swipe: number;
  view: View;
  pins: Pin[];
  onView: (view: View) => void;
  onSize: (w: number, h: number) => void;
  onSwipe: (fraction: number) => void;
  onHover: (point: Pin | null) => void;
  onPin: (point: Pin) => void;
};

const DIVIDER_HIT_PX = 18;

/** Number of side-by-side panels shown for a mode. */
export const panelCount = (mode: InspectMode) => (mode === "side" ? 2 : 1);

function drawBadge(ctx: CanvasRenderingContext2D, text: string, x: number, y: number) {
  ctx.save();
  ctx.font = "600 12px ui-monospace, monospace";
  const padX = 7;
  const w = Math.ceil(ctx.measureText(text).width) + padX * 2;
  const h = 22;
  ctx.fillStyle = "rgba(17, 17, 24, 0.82)";
  ctx.fillRect(x, y, w, h);
  ctx.strokeStyle = "rgba(255, 255, 255, 0.35)";
  ctx.lineWidth = 1;
  ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
  ctx.fillStyle = "#f4ece0";
  ctx.textBaseline = "middle";
  ctx.fillText(text, x + padX, y + h / 2);
  ctx.restore();
}

export function InspectCanvas(props: Props) {
  const { frame, layers, mode, blinkB, diffUnderlay, edgeSel, swipe, view, pins } = props;
  const ref = useRef<HTMLCanvasElement | null>(null);
  const wrap = useRef<HTMLDivElement | null>(null);
  const drag = useRef<{ x: number; y: number; moved: boolean; swipe: boolean } | null>(null);
  const [canvasSize, setCanvasSize] = useState({ w: 0, h: 0 });
  const [overDivider, setOverDivider] = useState(false);
  const live = useRef(props);
  live.current = props;

  useEffect(() => {
    const el = wrap.current;
    const canvas = ref.current;
    if (!el || !canvas) return;
    const measure = () => {
      const r = el.getBoundingClientRect();
      const w = Math.max(1, Math.floor(r.width));
      const h = Math.max(1, Math.floor(r.height));
      if (canvas.width !== w) canvas.width = w;
      if (canvas.height !== h) canvas.height = h;
      setCanvasSize((prev) => (prev.w === w && prev.h === h ? prev : { w, h }));
      live.current.onSize(w, h);
    };
    measure();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const onWheel = (event: WheelEvent) => {
      event.preventDefault();
      const rect = canvas.getBoundingClientRect();
      const scaleX = canvas.width / Math.max(1, rect.width);
      const scaleY = canvas.height / Math.max(1, rect.height);
      const pw = canvas.width / panelCount(live.current.mode);
      const cx = (event.clientX - rect.left) * scaleX;
      const cy = (event.clientY - rect.top) * scaleY;
      const sx = ((cx % pw) + pw) % pw;
      live.current.onView(zoomAt(live.current.view, wheelFactor(event.deltaY), sx, cy));
    };
    canvas.addEventListener("wheel", onWheel, { passive: false });
    return () => canvas.removeEventListener("wheel", onWheel);
  }, []);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const W = canvas.width;
    const H = canvas.height;
    ctx.clearRect(0, 0, W, H);
    if (!frame) return;
    const pw = W / panelCount(mode);
    const draw = (src: CanvasImageSource | null, x0: number, w: number, alpha = 1) => {
      if (!src || w <= 0) return;
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      ctx.rect(x0, 0, w, H);
      ctx.clip();
      ctx.translate(x0 + view.x, view.y);
      ctx.scale(view.zoom, view.zoom);
      ctx.imageSmoothingEnabled = view.zoom < 2;
      ctx.drawImage(src, 0, 0, frame.width, frame.height);
      ctx.restore();
    };
    if (mode === "side") {
      draw(layers.a, 0, pw);
      draw(layers.b, pw, pw);
      ctx.save();
      ctx.fillStyle = "rgba(255, 255, 255, 0.2)";
      ctx.fillRect(Math.round(pw) - 1, 0, 1, H);
      ctx.restore();
      drawBadge(ctx, "A", 10, 10);
      drawBadge(ctx, "B", Math.round(pw) + 10, 10);
    } else if (mode === "swipe") {
      const splitX = Math.round(W * swipe);
      draw(layers.b, 0, W);
      draw(layers.a, 0, splitX);
      ctx.save();
      ctx.fillStyle = "#fff";
      ctx.fillRect(splitX - 1, 0, 2, H);
      // Visible circular grab handle at the midpoint of the divider.
      const hy = Math.round(H / 2);
      ctx.beginPath();
      ctx.arc(splitX, hy, 13, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(17, 17, 24, 0.88)";
      ctx.fill();
      ctx.strokeStyle = "#fff";
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.fillStyle = "#fff";
      ctx.font = "700 11px ui-monospace, monospace";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText("<>", splitX, hy);
      ctx.restore();
      if (splitX > 36) drawBadge(ctx, "A", 10, 10);
      if (W - splitX > 36) drawBadge(ctx, "B", Math.max(splitX + 10, W - 36), 10);
    } else if (mode === "blink") {
      const showingB = blinkB && Boolean(layers.b);
      draw(showingB ? layers.b : (layers.a ?? layers.b), 0, W);
      drawBadge(ctx, showingB ? "B" : "A", 10, 10);
    } else if (mode === "diff") {
      if (diffUnderlay && layers.a) {
        draw(layers.a, 0, W, 0.28);
      }
      draw(layers.heat, 0, W);
      drawBadge(ctx, "DIFF", 10, 10);
    } else if (mode === "edges") {
      if (edgeSel === "a") {
        draw(layers.edgesA, 0, W);
        drawBadge(ctx, "EDGES A", 10, 10);
      } else if (edgeSel === "b") {
        draw(layers.edgesB, 0, W);
        drawBadge(ctx, "EDGES B", 10, 10);
      } else if (edgeSel === "diff") {
        draw(layers.edgesDiff ?? layers.edgesA ?? layers.edgesB, 0, W);
        drawBadge(ctx, "EDGES DIFF", 10, 10);
      } else {
        draw(layers.edgesOverlay ?? layers.edgesA ?? layers.edgesB, 0, W);
        drawBadge(ctx, "A cyan / B coral", 10, 10);
      }
    } else {
      draw(mode === "a" ? layers.a : layers.b, 0, W);
      drawBadge(ctx, mode === "a" ? "A" : "B", 10, 10);
    }
    const panels = panelCount(mode);
    ctx.strokeStyle = "#ffd400";
    ctx.lineWidth = 1.5;
    for (const pin of pins) {
      for (let i = 0; i < panels; i++) {
        const cx = i * pw + view.x + (pin.x + 0.5) * view.zoom;
        const cy = view.y + (pin.y + 0.5) * view.zoom;
        ctx.strokeRect(cx - 5, cy - 5, 10, 10);
      }
    }
  }, [frame, layers, mode, blinkB, diffUnderlay, edgeSel, swipe, view, pins, canvasSize]);

  const local = (event: { clientX: number; clientY: number }) => {
    const canvas = ref.current;
    if (!canvas) return { sx: 0, sy: 0, w: 1, x: 0 };
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / Math.max(1, rect.width);
    const scaleY = canvas.height / Math.max(1, rect.height);
    const pw = canvas.width / panelCount(mode);
    const x = (event.clientX - rect.left) * scaleX;
    const sy = (event.clientY - rect.top) * scaleY;
    return { sx: ((x % pw) + pw) % pw, sy, w: canvas.width, x };
  };

  const imagePoint = (event: { clientX: number; clientY: number }): Pin | null => {
    if (!frame) return null;
    const { sx, sy } = local(event);
    const p = screenToImage(view, sx, sy);
    return p.x >= 0 && p.y >= 0 && p.x < frame.width && p.y < frame.height ? p : null;
  };

  return (
    <div className="inspect-viewport" ref={wrap}>
      <canvas
        ref={ref}
        className="inspect-canvas"
        tabIndex={0}
        role="img"
        aria-label="Image viewer. Drag to pan, scroll to zoom, arrow keys pan, plus and minus zoom, 0 fits, F shows 1 to 1."
        style={{
          imageRendering: view.zoom >= 2 ? "pixelated" : "auto",
          cursor: overDivider ? "col-resize" : "crosshair",
        }}
        onPointerDown={(event) => {
          const { x, w } = local(event);
          const onDivider = mode === "swipe" && Math.abs(x - w * swipe) <= DIVIDER_HIT_PX;
          drag.current = { x: event.clientX, y: event.clientY, moved: false, swipe: onDivider };
          try {
            event.currentTarget.setPointerCapture?.(event.pointerId);
          } catch {
            // capture is optional
          }
        }}
        onPointerMove={(event) => {
          const d = drag.current;
          const pos = local(event);
          setOverDivider(mode === "swipe" && Math.abs(pos.x - pos.w * swipe) <= DIVIDER_HIT_PX);
          if (d) {
            const dx = event.clientX - d.x;
            const dy = event.clientY - d.y;
            if (Math.abs(dx) + Math.abs(dy) > 2) d.moved = true;
            if (d.swipe) {
              props.onSwipe(Math.min(1, Math.max(0, pos.x / Math.max(1, pos.w))));
            } else {
              props.onView(panBy(view, dx, dy));
              d.x = event.clientX;
              d.y = event.clientY;
            }
          }
          props.onHover(imagePoint(event));
        }}
        onPointerUp={(event) => {
          const d = drag.current;
          drag.current = null;
          if (d && !d.moved && !d.swipe) {
            const p = imagePoint(event);
            if (p) props.onPin(p);
          }
        }}
        onPointerLeave={() => {
          setOverDivider(false);
          props.onHover(null);
        }}
        onKeyDown={(event) => {
          const step = 40;
          const c = ref.current;
          const cx = c ? c.width / panelCount(mode) / 2 : 0;
          const cy = c ? c.height / 2 : 0;
          const moves: Record<string, [number, number]> = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
          if (moves[event.key]) {
            event.preventDefault();
            props.onView(panBy(view, moves[event.key][0], moves[event.key][1]));
          } else if (event.key === "+" || event.key === "=") {
            props.onView(zoomAt(view, 1.25, cx, cy));
          } else if (event.key === "-") {
            props.onView(zoomAt(view, 0.8, cx, cy));
          }
        }}
      />
    </div>
  );
}
