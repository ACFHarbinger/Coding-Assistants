import { useCallback, useEffect, useMemo, useState } from "react";
import { InspectCanvas, panelCount, type EdgeMode, type Layers, type Pin } from "../components/InspectCanvas";
import { InspectMetrics } from "../components/InspectMetrics";
import { InspectPicker } from "../components/InspectPicker";
import { InspectRating } from "../components/InspectRating";
import {
  actualView, buildInspectHash, channelDiff, fitView, MODES, parseInspectHash, pixelText, refText, nextMode,
  type InspectMode, type InspectRef, type View,
} from "../inspect/helpers";
import { imgToCanvas, loadInspectImage, type Loaded } from "../inspect/load";
import { diffHeatmap, diffMetrics, edgeDiff, edgeOverlay, fitToSize, pixelAt, sobelEdges, type DiffMetrics, type Img } from "../inspect/metrics";

const BLINK_INTERVAL_MS = 700;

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
  const [worktree, setWorktree] = useState(initial.worktree);
  const [mode, setMode] = useState<InspectMode>(() => {
    const saved = readPref("rp.inspect.mode", "side");
    return MODES.some((m) => m.id === saved) ? (saved as InspectMode) : "side";
  });
  const [gain, setGain] = useState(4);
  const [diffUnderlay, setDiffUnderlay] = useState(true);
  const [edgeSel, setEdgeSel] = useState<EdgeMode>("overlay");
  const [blinkB, setBlinkB] = useState(false);
  const [autoBlink, setAutoBlink] = useState(true);
  const [swipe, setSwipe] = useState(0.5);
  const [view, setView] = useState<View>({ zoom: 1, x: 0, y: 0 });
  const [size, setSize] = useState({ w: 0, h: 0 });
  const [hover, setHover] = useState<Pin | null>(null);
  const [pins, setPins] = useState<Pin[]>([]);

  useEffect(() => {
    const onHash = () => {
      if (!window.location.hash.startsWith("#/inspect")) return;
      const next = parseInspectHash(window.location.hash);
      setA((prev) => (refText(prev) === refText(next.a) ? prev : next.a));
      setB((prev) => (refText(prev) === refText(next.b) ? prev : next.b));
      setWorktree((prev) => (prev === next.worktree ? prev : next.worktree));
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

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

  useEffect(() => {
    if (mode !== "blink" || !autoBlink || !la.loaded || !lb.loaded) return;
    const id = window.setInterval(() => setBlinkB((v) => !v), BLINK_INTERVAL_MS);
    return () => window.clearInterval(id);
  }, [mode, autoBlink, la.loaded, lb.loaded]);

  const changeMode = useCallback((m: InspectMode) => {
    if (m === "blink") {
      setMode((prev) => {
        if (prev === "blink") setBlinkB((v) => !v);
        return "blink";
      });
      return;
    }
    setMode(m);
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const t = event.target as HTMLElement | null;
      if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable)) return;
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      const k = event.key.toLowerCase();
      if (k === "b") {
        setMode("blink");
        setAutoBlink(false);
        setBlinkB((v) => !v);
      } else if (k === " " && mode === "blink") {
        setAutoBlink((v) => !v);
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
  }, [fit, frame, mode, panelW, size.h]);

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
  const edgesImgA = useMemo(() => (mode === "edges" && imgA ? sobelEdges(imgA) : null), [mode, imgA]);
  const edgesImgB = useMemo(() => (mode === "edges" && imgB ? sobelEdges(imgB) : null), [mode, imgB]);
  const edgesA = useMemo(() => (edgesImgA ? imgToCanvas(edgesImgA) : null), [edgesImgA]);
  const edgesB = useMemo(() => (edgesImgB ? imgToCanvas(edgesImgB) : null), [edgesImgB]);
  const edgesOverlay = useMemo(
    () => (edgesImgA && edgesImgB ? imgToCanvas(edgeOverlay(edgesImgA, edgesImgB)) : null),
    [edgesImgA, edgesImgB],
  );
  const edgesDiffCanvas = useMemo(
    () => (edgesImgA && edgesImgB ? imgToCanvas(edgeDiff(edgesImgA, edgesImgB)) : null),
    [edgesImgA, edgesImgB],
  );
  const bSource = useMemo<CanvasImageSource | null>(() => (sizesDiffer && imgB ? imgToCanvas(imgB) : lb.loaded?.bitmap ?? null), [sizesDiffer, imgB, lb.loaded]);
  const layers: Layers = useMemo(
    () => ({
      a: la.loaded?.bitmap ?? null,
      b: bSource,
      heat,
      edgesA,
      edgesB,
      edgesOverlay,
      edgesDiff: edgesDiffCanvas,
    }),
    [la.loaded, bSource, heat, edgesA, edgesB, edgesOverlay, edgesDiffCanvas],
  );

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
  const missingPairHint = frame && (!imgA || !imgB) && (mode === "swipe" || mode === "blink" || mode === "diff")
    ? `Choose both image A and image B to compare in ${MODES.find((m) => m.id === mode)?.label ?? mode} mode.`
    : "";
  const identicalHint = mode === "diff" && imgA && imgB && metrics && metrics.mae === 0
    ? "Images A and B are pixel-identical (0 difference)."
    : "";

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
          <label className="inspect-ctl">Divider <input type="range" min={0} max={100} value={Math.round(swipe * 100)} aria-label="Swipe divider position" onChange={(e) => setSwipe(Number(e.target.value) / 100)} /></label>
        )}
        {mode === "blink" && (
          <>
            <button type="button" className="quiet sm" aria-pressed={blinkB} onClick={() => { setAutoBlink(false); setBlinkB(!blinkB); }} title="Key B">Showing {blinkB ? "B" : "A"} (B key)</button>
            <button type="button" className="quiet sm" aria-pressed={autoBlink} onClick={() => setAutoBlink((v) => !v)} title="Space toggles auto-blink">Auto blink: {autoBlink ? "On" : "Off"}</button>
          </>
        )}
        {mode === "diff" && (
          <>
            <label className="inspect-ctl">Gain <input type="range" min={1} max={32} step={1} value={gain} aria-label="Difference gain" onChange={(e) => setGain(Number(e.target.value))} /> x{gain}</label>
            <label className="inspect-ctl"><input type="checkbox" checked={diffUnderlay} aria-label="Difference image underlay" onChange={(e) => setDiffUnderlay(e.target.checked)} /> Underlay</label>
          </>
        )}
        {mode === "edges" && (
          <label className="inspect-ctl">Edges of{" "}
            <select aria-label="Edges source" value={edgeSel} onChange={(e) => setEdgeSel(e.target.value as EdgeMode)}>
              <option value="overlay">A vs B (cyan / coral)</option>
              <option value="diff">A vs B (diff only)</option>
              <option value="a">A</option>
              <option value="b">B</option>
            </select>
          </label>
        )}
      </div>
      {(missingPairHint || identicalHint) && (
        <p className="inspect-notice" role="status">{missingPairHint || identicalHint}</p>
      )}
      <div className="inspect-main">
        <div className="inspect-stage">
          {!frame && <p className="muted inspect-empty">Choose image A and image B (png, jpg or webp) to compare.</p>}
          <InspectCanvas
            frame={frame}
            layers={layers}
            mode={mode}
            blinkB={blinkB}
            diffUnderlay={diffUnderlay}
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
          <p className="muted inspect-keys">Keys: B blink, Space auto-blink, 0 fit, F 1:1, 1-7 modes, [ and ] cycle modes.</p>
        </aside>
      </div>
    </div>
  );
}
