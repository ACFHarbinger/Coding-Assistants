import { useCallback, useEffect, useState } from "react";
import { formatTimeMs } from "../extractApi";
import { fullSrc, type GalleryFrame } from "../extractGalleryApi";
import { copyText, formatBytes, frameName } from "./galleryActions";

export interface LightboxProps {
  frames: GalleryFrame[];
  index: number;
  onIndexChange: (index: number) => void;
  onClose: () => void;
  /** Jump the player to this source time. */
  onSeek?: (tMs: number) => void;
}

const ZOOM_STEPS = [0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4];

export default function Lightbox({ frames, index, onIndexChange, onClose, onSeek }: LightboxProps) {
  const [zoom, setZoom] = useState<number | "fit">("fit");
  const [note, setNote] = useState("");
  const frame = frames[index];

  useEffect(() => {
    setZoom("fit");
    setNote("");
  }, [index]);

  const go = useCallback(
    (delta: number) => {
      if (frames.length === 0) return;
      onIndexChange((index + delta + frames.length) % frames.length);
    },
    [frames.length, index, onIndexChange]
  );

  const zoomBy = useCallback((dir: 1 | -1) => {
    setZoom((z) => {
      const cur = z === "fit" ? 1 : z;
      const i = ZOOM_STEPS.findIndex((s) => s >= cur);
      const at = i < 0 ? ZOOM_STEPS.length - 1 : i;
      return ZOOM_STEPS[Math.min(ZOOM_STEPS.length - 1, Math.max(0, at + dir))];
    });
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      else if (e.key === "ArrowRight") go(1);
      else if (e.key === "ArrowLeft") go(-1);
      else if (e.key === "+" || e.key === "=") zoomBy(1);
      else if (e.key === "-") zoomBy(-1);
      else if (e.key === "0") setZoom("fit");
      else if (e.key === "1") setZoom(1);
      else return;
      e.preventDefault();
      e.stopPropagation();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [go, onClose, zoomBy]);

  if (!frame) return null;
  const src = fullSrc(frame);
  const isVideo = frame.kind === "video";
  const imgStyle =
    zoom === "fit"
      ? { maxWidth: "100%", maxHeight: "100%", objectFit: "contain" as const }
      : { width: frame.width ? `${frame.width * zoom}px` : `${zoom * 100}%`, maxWidth: "none" };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Frame viewer"
      data-testid="lightbox"
      style={{ position: "fixed", inset: 0, zIndex: 60, background: "rgba(0,0,0,0.86)", display: "flex", flexDirection: "column" }}
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap", padding: "0.5rem 0.75rem", background: "var(--panel)" }}>
        <strong data-testid="lightbox-title">{frameName(frame)}</strong>
        <span className="badge" data-testid="lightbox-pos">{index + 1} / {frames.length}</span>
        <span className="badge" data-testid="lightbox-time">{formatTimeMs(frame.t_ms)} ({Math.round(frame.t_ms)} ms)</span>
        {frame.width && frame.height ? <span className="badge">{frame.width}×{frame.height}</span> : null}
        {typeof frame.size === "number" ? <span className="badge">{formatBytes(frame.size)}</span> : null}
        {frame.mode ? <span className="badge">{frame.mode}</span> : null}
        <span style={{ flex: 1 }} />
        <button type="button" className="quiet sm" aria-label="Previous frame" onClick={() => go(-1)}>Prev</button>
        <button type="button" className="quiet sm" aria-label="Next frame" onClick={() => go(1)}>Next</button>
        <button type="button" className="quiet sm" aria-label="Zoom out" onClick={() => zoomBy(-1)}>-</button>
        <span className="muted" style={{ minWidth: "3.2rem", textAlign: "center" }} data-testid="lightbox-zoom">
          {zoom === "fit" ? "Fit" : `${Math.round(zoom * 100)}%`}
        </span>
        <button type="button" className="quiet sm" aria-label="Zoom in" onClick={() => zoomBy(1)}>+</button>
        <button type="button" className="quiet sm" onClick={() => setZoom("fit")}>Fit</button>
        <button type="button" className="quiet sm" onClick={() => setZoom(1)}>100%</button>
        {onSeek && (
          <button type="button" className="quiet sm" onClick={() => { onSeek(frame.t_ms); setNote(`Player moved to ${formatTimeMs(frame.t_ms)}.`); }}>
            Jump to source time
          </button>
        )}
        <button
          type="button"
          className="quiet sm"
          onClick={async () => setNote((await copyText(frame.path)) ? "Path copied." : "Copy failed (clipboard blocked).")}
        >
          Copy path
        </button>
        <button type="button" className="sm" aria-label="Close viewer" onClick={onClose}>Close</button>
      </div>
      <div style={{ flex: 1, overflow: "auto", display: "flex", alignItems: zoom === "fit" ? "center" : "flex-start", justifyContent: zoom === "fit" ? "center" : "flex-start", padding: "0.5rem" }}>
        {!src ? (
          <p className="muted">No image url for this frame yet (control server did not return one).</p>
        ) : isVideo ? (
          <video src={src} controls style={{ maxWidth: "100%", maxHeight: "100%" }} />
        ) : (
          <img src={src} alt={`Full size ${frameName(frame)}`} style={imgStyle} />
        )}
      </div>
      <div className="muted" style={{ padding: "0.35rem 0.75rem", fontSize: "0.8rem", background: "var(--panel)", wordBreak: "break-all" }}>
        {frame.path} {note && <strong> · {note}</strong>} · keys: arrows, + / -, 0 fit, 1 = 100%, Esc
      </div>
    </div>
  );
}
