import { useCallback, useEffect, useMemo, useState } from "react";
import { InspectCanvas, panelCount, type Layers, type Pin } from "../components/InspectCanvas";
import { InspectMetrics } from "../components/InspectMetrics";
import { InspectPicker } from "../components/InspectPicker";
import { InspectRating } from "../components/InspectRating";
import {
  actualView, buildInspectHash, channelDiff, fitView, MODES, parseInspectHash, pixelText, refText, nextMode,
  type InspectMode, type InspectRef, type View,
} from "../inspect/helpers";
import { imgToCanvas, loadInspectImage, type Loaded } from "../inspect/load";
import { diffHeatmap, diffMetrics, fitToSize, pixelAt, sobelEdges, type DiffMetrics, type Img } from "../inspect/metrics";

function readPref(key: string, fallback: string): string {
  try {
    return window.localStorage.getItem(key) || fallback;
  } catch {
    return fallback;
  }
}
function writePref(key: string, value: string) {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // storage is optional
  }
}

function useLoaded(ref: InspectRef | null, worktree: string): { loaded: Loaded | null; error: string } {
  const [state, setState] = useState<{ key: string; loaded: Loaded | null; error: string }>({ key: "", loaded: null, error: "" });
  const key = ref ? `${refText(ref)}|${worktree}` : "";
  useEffect(() => {
    if (!ref) return;
    const ctl = new AbortController();
    loadInspectImage(ref, worktree, ctl.signal)
      .then((loaded) => setState({ key, loaded, error: "" }))
      .catch((reason: unknown) => {
        if (!ctl.signal.aborted) setState({ key, loaded: null, error: reason instanceof Error ? reason.message : "image failed to load" });
      });
    return () => ctl.abort();
  }, [key]);
  if (!ref || state.key !== key) return { loaded: null, error: "" };
  return state;
}

export function Inspect() {
  const initial = useMemo(() => parseInspectHash(window.location.hash), []);
  const [a, setA] = useState<InspectRef | null>(initial.a);
  const [b, setB] = useState<InspectRef | null>(initial.b);
  const worktree = initial.worktree;
  const [mode, setMode] = useState<InspectMode>(() => {
    const saved = readPref("rp.inspect.mode", "side");
    return MODES.some((m) => m.id === saved) ? (saved as InspectMode) : "side";
  });
  const [gain, setGain] = useState(4);
  const [edgeSel, setEdgeSel] = useState<"a" | "b" | "both">("both");
  const [blinkB, setBlinkB] = useState(false);
  const [swipe, setSwipe] = useState(0.5);
  const [view, setView] = useState<View>({ zoom: 1, x: 0, y: 0 });
  const [size, setSize] = useState({ w: 0, h: 0 });
  const [hover, setHover] = useState<Pin | null>(null);
  const [pins, setPins] = useState<Pin[]>([]);

  const la = useLoaded(a, worktree);
  const lb = useLoaded(b, worktree);
  const frame = la.loaded?.img ?? lb.loaded?.img ?? null;

  const panelW = size.w / panelCount(mode);
  const fit = useCallback(() => {
    if (frame) setView(fitView(panelW, size.h, frame.width, frame.height));
  }, [frame, panelW, size.h]);
  const frameKey = frame ? `${frame.width}x${frame.height}` : "";
  useEffect(() => {
    fit();
    // refit when the image or the viewport changes, not on every pan
  }, [frameKey, size.w, size.h, mode === "side"]);

  useEffect(() => {
    const next = buildInspectHash(a, b, worktree);
    if (window.location.hash.startsWith("#/inspect") && window.location.hash !== next) {
      window.history.replaceState(null, "", next);
    }
  }, [a, b, worktree]);
  useEffect(() => writePref("rp.inspect.mode", mode), [mode]);
  useEffect(() => setPins([]), [a, b]);

  const changeMode = useCallback((m: InspectMode) => setMode(m), []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const t = event.target as HTMLElement | null;
      if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable)) return;
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      const k = event.key.toLowerCase();
      if (k === "b") {
        setMode("blink");
        setBlinkB((v) => !v);
      } else if (k === "0") fit();
      else if (k === "f" && frame) setView(actualView(panelW, size.h, frame.width, frame.height));
      else if (k === "[") setMode((m) => nextMode(m, -1));
      else if (k === "]") setMode((m) => nextMode(m, 1));
      else if (/^[1-7]$/.test(k)) setMode(MODES[Number(k) - 1].id);
      else return;
      event.preventDefault();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [fit, frame, panelW, size.h]);

  // Image B compared at A's size when they differ
  const sizesDiffer = Boolean(la.loaded && lb.loaded && (la.loaded.img.width !== lb.loaded.img.width || la.loaded.img.height !== lb.loaded.img.height));
  const imgA: Img | null = la.loaded?.img ?? null;
  const imgB: Img | null = useMemo(() => {
    const raw = lb.loaded?.img ?? null;
    if (!raw || !imgA || !sizesDiffer) return raw;
    return fitToSize(raw, imgA.width, imgA.height);
  }, [lb.loaded, imgA, sizesDiffer]);

  const [metrics, metricsError] = useMemo<[DiffMetrics | null, string]>(() => {
    if (!imgA || !imgB) return [null, ""];
    try {
      return [diffMetrics(imgA, imgB), ""];
    } catch (reason) {
      return [null, reason instanceof Error ? reason.message : "metrics failed"];
    }
  }, [imgA, imgB]);

  const heat = useMemo(() => (mode === "diff" && imgA && imgB ? imgToCanvas(diffHeatmap(imgA, imgB, { gain })) : null), [mode, imgA, imgB, gain]);
  const edgesA = useMemo(() => (mode === "edges" && imgA ? imgToCanvas(sobelEdges(imgA)) : null), [mode, imgA]);
  const edgesB = useMemo(() => (mode === "edges" && imgB ? imgToCanvas(sobelEdges(imgB)) : null), [mode, imgB]);
  const bSource = useMemo<CanvasImageSource | null>(() => (sizesDiffer && imgB ? imgToCanvas(imgB) : lb.loaded?.bitmap ?? null), [sizesDiffer, imgB, lb.loaded]);
  const layers: Layers = { a: la.loaded?.bitmap ?? null, b: bSource, heat, edgesA, edgesB };

  const probe = (p: Pin | null) => {
    if (!p) return null;
    const pa = imgA ? pixelAt(imgA, p.x, p.y) : null;
    const pb = imgB ? pixelAt(imgB, p.x, p.y) : null;
    return { p, pa, pb, d: channelDiff(pa, pb) };
  };
  const hovered = probe(hover);
  const pinned = pins.map(probe);

  const onPin = (p: Pin) => setPins((prev) => (prev.length >= 2 ? [p] : [...prev, p]));
  const sizeNotice = sizesDiffer && la.loaded && lb.loaded
    ? `Sizes differ (A ${la.loaded.img.width}x${la.loaded.img.height}, B ${lb.loaded.img.width}x${lb.loaded.img.height}). B was resized to A for metrics, difference, edges and the pixel inspector.`
    : "";
  const loadError = [la.error, lb.error].filter(Boolean).join("; ");

  const pick = (slot: "a" | "b") => (ref: InspectRef | null) => (slot === "a" ? setA(ref) : setB(ref));
  const row = (label: string, v: ReturnType<typeof probe>) =>
    v && (
      <li key={label}>
        <strong>{label}</strong> ({v.p.x}, {v.p.y}) A {pixelText(v.pa)} | B {pixelText(v.pb)}
        {v.d ? ` | diff ${v.d.r},${v.d.g},${v.d.b},${v.d.a}` : ""}
      </li>
    );

  return (
    <div className="inspect">
      <div className="inspect-pickers">
        <InspectPicker label="A" value={a} worktree={worktree} onPick={pick("a")} />
        <InspectPicker label="B" value={b} worktree={worktree} onPick={pick("b")} />
        <button type="button" className="quiet sm" aria-label="Swap A and B" onClick={() => { setA(b); setB(a); }}>Swap</button>
      </div>
      {loadError && <p className="error" role="alert">{loadError}</p>}
      <div className="inspect-toolbar" role="toolbar" aria-label="Inspect modes">
        {MODES.map((m, i) => (
          <button key={m.id} type="button" className={mode === m.id ? "" : "quiet"} aria-pressed={mode === m.id} title={`Key ${i + 1}`} onClick={() => changeMode(m.id)}>
            {m.label}
          </button>
        ))}
        <button type="button" className="quiet sm" onClick={fit} title="Fit (0)">Fit</button>
        <button type="button" className="quiet sm" title="1:1 (F)" onClick={() => frame && setView(actualView(panelW, size.h, frame.width, frame.height))}>1:1</button>
        <span className="muted">{Math.round(view.zoom * 100)}%</span>
        {mode === "swipe" && (
          <label>Divider <input type="range" min={0} max={100} value={Math.round(swipe * 100)} aria-label="Swipe divider position" onChange={(e) => setSwipe(Number(e.target.value) / 100)} /></label>
        )}
        {mode === "blink" && (
          <button type="button" className="quiet sm" aria-pressed={blinkB} onClick={() => setBlinkB(!blinkB)} title="Key B">Showing {blinkB ? "B" : "A"} (B key)</button>
        )}
        {mode === "diff" && (
          <label>Gain <input type="range" min={1} max={32} step={1} value={gain} aria-label="Difference gain" onChange={(e) => setGain(Number(e.target.value))} /> x{gain}</label>
        )}
        {mode === "edges" && (
          <label>Edges of{" "}
            <select aria-label="Edges source" value={edgeSel} onChange={(e) => setEdgeSel(e.target.value as "a" | "b" | "both")}>
              <option value="a">A</option>
              <option value="b">B</option>
              <option value="both">A and B (difference)</option>
            </select>
          </label>
        )}
      </div>
      <div className="inspect-main">
        <div className="inspect-stage">
          {!frame && <p className="muted inspect-empty">Choose image A and image B (png, jpg or webp) to compare.</p>}
          <InspectCanvas
            frame={frame}
            layers={layers}
            mode={mode}
            blinkB={blinkB}
            edgeSel={edgeSel}
            swipe={swipe}
            view={view}
            pins={pins}
            onView={setView}
            onSize={(w, h) => setSize((s) => (s.w === w && s.h === h ? s : { w, h }))}
            onSwipe={setSwipe}
            onHover={setHover}
            onPin={onPin}
          />
          <div className="inspect-readout" aria-live="polite" aria-label="Pixel inspector">
            <ul>
              {hovered ? row("Hover", hovered) : <li className="muted">Hover a pixel to read it. Click to pin up to two points.</li>}
              {pinned.map((v, i) => row(`Pin ${i + 1}`, v))}
            </ul>
            {pins.length > 0 && <button type="button" className="quiet sm" onClick={() => setPins([])}>Clear pins</button>}
          </div>
        </div>
        <aside className="inspect-side">
          <InspectMetrics metrics={metrics} resized={sizesDiffer} sizeNotice={sizeNotice} error={metricsError} />
          <InspectRating a={a} b={b} worktree={worktree} mode={mode} />
          <p className="muted inspect-keys">Keys: B blink, 0 fit, F 1:1, 1-7 modes, [ and ] cycle modes.</p>
        </aside>
      </div>
    </div>
  );
}
