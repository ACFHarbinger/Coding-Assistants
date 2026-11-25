import type { MutableRefObject, RefObject } from "react";
import { formatProbeStreamSummary, formatTimeMs, stemFromPath, type ProbeResult } from "../extractApi";
import type { PreviewState } from "../extractStore";

export interface ExtractPlayerProps {
  sourcePath: string;
  probe: ProbeResult | null;
  currentMs: number;
  durationMs: number;
  proxyUrl: string | null;
  proxyActive: boolean;
  previewState: PreviewState;
  previewMessage: string;
  previewProgress: number;
  previewOffsetMs: number;
  previewDurationMs: number;
  windowStart: number;
  playError: boolean;
  videoRef: RefObject<HTMLVideoElement | null>;
  pendingSeekRef: MutableRefObject<number | null>;
  playAfterLoadRef: MutableRefObject<boolean>;
  inWindow: (ms: number) => boolean;
  onPlayError: () => void;
  /** Non-proxy playback only: the element reported its own metadata. */
  onNativeMetadata: (el: HTMLVideoElement) => void;
  onCurrentMsChange: (ms: number) => void;
  onSeek: (ms: number, play?: boolean) => void;
}

export default function ExtractPlayer({
  sourcePath, probe, currentMs, durationMs, proxyUrl, proxyActive, previewState, previewMessage,
  previewProgress, previewOffsetMs, previewDurationMs, windowStart, playError, videoRef, pendingSeekRef,
  playAfterLoadRef, inWindow, onPlayError, onNativeMetadata, onCurrentMsChange, onSeek,
}: ExtractPlayerProps) {
  const previewUrl: string | null = null; // blob previews were removed: they crash the desk webview for mkv/AV1
  const probeStreamSummary = probe ? formatProbeStreamSummary(probe) : "";
  return (
    <div style={{ background: "var(--ink)", border: "1px solid var(--line)", borderRadius: "var(--radius)", padding: "0.65rem" }}>
      {previewState === "building" && (
        <p role="status" className="muted">
          Loading preview window… {Math.round(previewProgress * 100)}%
        </p>
      )}
      {previewState === "failed" && (
        <p role="alert" className="error">
          Preview unavailable: {previewMessage}{" "}
          {previewUrl
            ? "Showing the local file preview instead."
            : "Use the timeline and Snapshot Frame to scrub server-rendered frames."}
        </p>
      )}
      {playError && proxyUrl && (
        <p role="alert" className="error">
          This window cannot be played in this app's webview (format). Use the timeline and Snapshot Frame to
          scrub server-rendered frames, or{" "}
          <a href={proxyUrl} target="_blank" rel="noreferrer">open the proxy file</a> in another browser.
        </p>
      )}
      {proxyActive || previewUrl ? (
        <video
          ref={videoRef}
          src={(proxyActive ? proxyUrl : previewUrl) ?? undefined}
          onError={() => {
            if (proxyActive) onPlayError();
          }}
          controls
          muted
          style={{ width: "100%", maxHeight: "280px", background: "#000", borderRadius: "var(--radius)" }}
          onLoadedMetadata={(e) => {
            const el = e.currentTarget;
            if (proxyActive) {
              // Window proxy: video.duration is the window, not the episode; keep the probed duration.
              const target = pendingSeekRef.current;
              if (target !== null) {
                el.currentTime = Math.max(0, target - previewOffsetMs) / 1000;
                pendingSeekRef.current = null;
              }
              if (playAfterLoadRef.current) {
                playAfterLoadRef.current = false;
                void el.play?.()?.catch?.(() => undefined);
              }
            } else if (Number.isFinite(el.duration) && el.duration > 0) {
              onNativeMetadata(el);
            }
          }}
          onTimeUpdate={(e) => {
            if (previewState === "building" || pendingSeekRef.current !== null) return; // window switching
            onCurrentMsChange(Math.round(windowStart + e.currentTarget.currentTime * 1000));
          }}
        />
      ) : (
        <div style={{ minHeight: "140px", display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center", gap: "0.35rem", padding: "1rem", textAlign: "center" }}>
          <strong>{sourcePath.trim() ? stemFromPath(sourcePath) : "No video loaded"}</strong>
          <span className="muted">
            {probe
              ? `${probe.width}×${probe.height} · ${probe.fps ?? "?"} fps · ${probe.duration_ms !== null ? formatTimeMs(probe.duration_ms) : "unknown duration"}`
              : "Click Browse for video… to pick an episode and load its preview."}
          </span>
          {probeStreamSummary && <span className="muted" style={{ fontSize: "0.8rem" }}>{probeStreamSummary}</span>}
        </div>
      )}

      <div style={{ marginTop: "0.6rem", display: "flex", flexDirection: "column", gap: "0.35rem" }}>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.84rem" }}>
          <span>Position: <strong>{formatTimeMs(currentMs)}</strong></span>
          <span className="muted">Duration: {formatTimeMs(durationMs)}</span>
        </div>
        {proxyActive && previewDurationMs > 0 && (
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "0.82rem", gap: "0.5rem" }}>
            <span className="muted">
              Preview window {formatTimeMs(previewOffsetMs)}–{formatTimeMs(previewOffsetMs + previewDurationMs)}
              {!inWindow(currentMs) && " (position is outside it)"}
            </span>
            <button
              type="button"
              className="quiet sm"
              title="Load a preview window at the current position and play it"
              onClick={() => onSeek(currentMs, true)}
            >
              Play from here
            </button>
          </div>
        )}
        <p className="muted" style={{ fontSize: "0.75rem" }} data-testid="preview-diagnostics">
          Preview diagnostics: state={previewState}
          {previewDurationMs > 0 ? ` · window=${previewOffsetMs}–${previewOffsetMs + previewDurationMs}ms` : ""}
          {` · url=${proxyUrl ?? "none"}`}
          {playError ? " · video element error" : ""}
        </p>
        <input
          type="range"
          aria-label="Timeline position"
          min={0}
          max={Math.max(1000, durationMs)}
          step={100}
          value={Math.min(currentMs, Math.max(1000, durationMs))}
          onChange={(e) => onSeek(Number(e.target.value))}
          style={{ width: "100%", padding: 0 }}
        />
      </div>
    </div>
  );
}

export interface RangeControlsProps {
  sourcePath: string;
  currentMs: number;
  durationMs: number;
  startMs: number | null;
  endMs: number | null;
  v0Unbounded: boolean;
  v0TooLong: boolean;
  onStartChange: (ms: number | null) => void;
  onEndChange: (ms: number | null) => void;
  onSeek: (ms: number, play?: boolean) => void;
}

/** Set Start / Set End / Go / Clear Range, the active-range line and the v0 unbounded warning. */
export function RangeControls({
  sourcePath, currentMs, durationMs, startMs, endMs, v0Unbounded, v0TooLong, onStartChange, onEndChange, onSeek,
}: RangeControlsProps) {
  return (
    <>
      <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap" }}>
        <button
          type="button"
          className="quiet sm"
          disabled={!sourcePath.trim()}
          onClick={() => onStartChange(currentMs)}
        >
          {startMs !== null ? `Start [${formatTimeMs(startMs)}]` : "Set Start [00:00]"}
        </button>
        <button
          type="button"
          className="quiet sm"
          disabled={startMs === null}
          onClick={() => startMs !== null && onSeek(startMs)}
          aria-label="Go to range start"
        >
          Go
        </button>
        <button
          type="button"
          className="quiet sm"
          disabled={!sourcePath.trim()}
          onClick={() => onEndChange(currentMs)}
        >
          {endMs !== null ? `End [${formatTimeMs(endMs)}]` : "Set End [00:00]"}
        </button>
        <button
          type="button"
          className="quiet sm"
          disabled={endMs === null}
          onClick={() => endMs !== null && onSeek(endMs)}
          aria-label="Go to range end"
        >
          Go
        </button>
        <button
          type="button"
          className="quiet sm"
          disabled={startMs === null && endMs === null}
          onClick={() => {
            onStartChange(null);
            onEndChange(null);
          }}
        >
          Clear Range
        </button>
      </div>

      <p className="muted" style={{ fontSize: "0.86rem" }}>
        Active range:{" "}
        <strong>
          {startMs !== null || endMs !== null
            ? `${formatTimeMs(startMs ?? 0)} → ${formatTimeMs(endMs ?? durationMs)}`
            : "Full source"}
        </strong>
      </p>

      {v0Unbounded && sourcePath.trim() !== "" && (
        <p
          className={v0TooLong ? "error" : "muted"}
          role="alert"
          data-testid="v0-unbounded-warning"
          style={{ fontSize: "0.86rem" }}
        >
          {v0TooLong
            ? "Extractor v0 analyses every frame, and this source is longer than 2 minutes. Set a range (Set Start / Set End) or a Max Frames limit to enable Extract."
            : "Extractor v0 analyses every frame of the whole source. Set a range or a Max Frames limit to bound the run."}
        </p>
      )}
    </>
  );
}
