import { useEffect, useRef } from "react";
import type { InspectMode, View } from "../inspect/helpers";
import { panBy, screenToImage, wheelFactor, zoomAt } from "../inspect/helpers";

export type Pin = { x: number; y: number };
export type Layers = { a: CanvasImageSource | null; b: CanvasImageSource | null; heat: CanvasImageSource | null; edgesA: CanvasImageSource | null; edgesB: CanvasImageSource | null };

type Props = {
  frame: { width: number; height: number } | null;
  layers: Layers;
  mode: InspectMode;
  blinkB: boolean;
  edgeSel: "a" | "b" | "both";
  swipe: number;
  view: View;
  pins: Pin[];
  onView: (view: View) => void;
  onSize: (w: number, h: number) => void;
  onSwipe: (fraction: number) => void;
  onHover: (point: Pin | null) => void;
  onPin: (point: Pin) => void;
};

/** Number of side-by-side panels shown for a mode. */
export const panelCount = (mode: InspectMode) => (mode === "side" ? 2 : 1);

export function InspectCanvas(props: Props) {
  const { frame, layers, mode, blinkB, edgeSel, swipe, view, pins } = props;
  const ref = useRef<HTMLCanvasElement | null>(null);
  const wrap = useRef<HTMLDivElement | null>(null);
  const drag = useRef<{ x: number; y: number; moved: boolean; swipe: boolean } | null>(null);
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
      const pw = canvas.width / panelCount(live.current.mode);
      const sx = ((event.clientX - rect.left) % pw + pw) % pw;
      live.current.onView(zoomAt(live.current.view, wheelFactor(event.deltaY), sx, event.clientY - rect.top));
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
    const draw = (src: CanvasImageSource | null, x0: number, w: number) => {
      if (!src) return;
      ctx.save();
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
    } else if (mode === "swipe") {
      draw(layers.b, 0, W);
      draw(layers.a, 0, W * swipe);
      ctx.fillStyle = "#fff";
      ctx.fillRect(Math.round(W * swipe) - 1, 0, 2, H);
    } else if (mode === "blink") {
      draw(blinkB ? layers.b : layers.a, 0, W);
    } else if (mode === "diff") {
      draw(layers.heat, 0, W);
    } else if (mode === "edges") {
      if (edgeSel === "a") draw(layers.edgesA, 0, W);
      else if (edgeSel === "b") draw(layers.edgesB, 0, W);
      else {
        draw(layers.edgesA, 0, W);
        ctx.globalCompositeOperation = "difference";
        draw(layers.edgesB, 0, W);
        ctx.globalCompositeOperation = "source-over";
      }
    } else {
      draw(mode === "a" ? layers.a : layers.b, 0, W);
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
  }, [frame, layers, mode, blinkB, edgeSel, swipe, view, pins]);

  const local = (event: { clientX: number; clientY: number }) => {
    const canvas = ref.current;
    if (!canvas) return { sx: 0, sy: 0, w: 1 };
    const rect = canvas.getBoundingClientRect();
    const pw = canvas.width / panelCount(mode);
    const x = event.clientX - rect.left;
    return { sx: ((x % pw) + pw) % pw, sy: event.clientY - rect.top, w: canvas.width, x };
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
        style={{ imageRendering: view.zoom >= 2 ? "pixelated" : "auto" }}
        onPointerDown={(event) => {
          const { x, w } = local(event);
          const onDivider = mode === "swipe" && Math.abs((x ?? 0) - w * swipe) < 10;
          drag.current = { x: event.clientX, y: event.clientY, moved: false, swipe: onDivider };
          try {
            event.currentTarget.setPointerCapture?.(event.pointerId);
          } catch {
            // capture is optional
          }
        }}
        onPointerMove={(event) => {
          const d = drag.current;
          if (d) {
            const dx = event.clientX - d.x;
            const dy = event.clientY - d.y;
            if (Math.abs(dx) + Math.abs(dy) > 2) d.moved = true;
            if (d.swipe) {
              const { x, w } = local(event);
              props.onSwipe(Math.min(1, Math.max(0, (x ?? 0) / w)));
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
        onPointerLeave={() => props.onHover(null)}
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
