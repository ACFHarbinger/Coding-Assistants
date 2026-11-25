import { useEffect, useState, type MutableRefObject, type RefObject } from "react";
import { formatProbeStreamSummary, formatTimeMs, stemFromPath, type ProbeResult } from "../extractApi";
import type { PreviewState } from "../extractStore";
import TimeInput, { TIME_FORMATS, type TimeFormat } from "./TimeInput";
import type { Tag } from "./extractSession";

export type SkipUnit = "ms" | "s" | "m";
export const SKIP_UNIT_MS: Record<SkipUnit, number> = { ms: 1, s: 1000, m: 60000 };
export const SPEEDS = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 3, 4];
/** Wheel/slider seek step for the timeline when no setting says otherwise. */
export const DEFAULT_WHEEL_SEEK_MS = 100;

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
  playing: boolean;
  videoKey: number;
  playbackNote: string;
  videoRef: RefObject<HTMLVideoElement | null>;
  pendingSeekRef: MutableRefObject<number | null>;
  playAfterLoadRef: MutableRefObject<boolean>;
  inWindow: (ms: number) => boolean;
  onPlayError: () => void;
  onPlayingChange: (playing: boolean) => void;
  onWindowEnded: () => void;
  onSafePlay: (el: HTMLVideoElement | null) => void;
  onClearStill: () => void;
  /** Non-proxy playback only: the element reported its own metadata. */
  onNativeMetadata: (el: HTMLVideoElement) => void;
  onCurrentMsChange: (ms: number) => void;
  onSeek: (ms: number, play?: boolean) => void;
  // WP-C player controls
  boxRef: RefObject<HTMLDivElement | null>;
  fps: number | null;
  timeFormat: TimeFormat;
  speed: number;
  volume: number;
  muted: boolean;
  skipValue: number;
  skipUnit: SkipUnit;
  wheelSeekMs: number;
  stillUrl: string | null;
  tags: Tag[];
  onTimeFormatChange: (f: TimeFormat) => void;
  onWheelSeekChange: (ms: number) => void;
  onSpeedChange: (s: number) => void;
  onVolumeChange: (v: number) => void;
  onMutedChange: (m: boolean) => void;
  onSkipChange: (value: number, unit: SkipUnit) => void;
  onTogglePlay: () => void;
  onFullscreen: () => void;
  /** Relative seek in ms (negative = back); the container clamps. */
  onSeekBy: (deltaMs: number) => void;
  onStepFrame: (dir: -1 | 1) => void;
  onScrub: (ms: number) => void;
  onAddTag: () => void;
  onSetStart: () => void;
  onSetEnd: () => void;
  onExtractRange: () => void;
}

export default function ExtractPlayer({
  sourcePath, probe, currentMs, durationMs, proxyUrl, proxyActive, previewState, previewMessage,
  previewProgress, previewOffsetMs, previewDurationMs, windowStart, playError, playing, videoKey, playbackNote,
  videoRef, pendingSeekRef, playAfterLoadRef, inWindow, onPlayError, onPlayingChange, onWindowEnded,
  onSafePlay, onClearStill, onNativeMetadata, onCurrentMsChange, onSeek,
  boxRef, fps, timeFormat, speed, volume, muted, skipValue, skipUnit, wheelSeekMs, stillUrl, tags,
  onTimeFormatChange, onWheelSeekChange, onSpeedChange, onVolumeChange, onMutedChange, onSkipChange, onTogglePlay, onFullscreen,
  onSeekBy, onStepFrame, onScrub, onAddTag, onSetStart, onSetEnd, onExtractRange,
}: ExtractPlayerProps) {
  const [menu, setMenu] = useState<{ x: number; y: number } | null>(null);
  const applyMedia = (el: HTMLVideoElement | null) => {
    if (!el) return;
    if (el.muted !== muted) el.muted = muted;
    const clampedVol = Math.max(0, Math.min(1, volume));
    if (Math.abs(el.volume - clampedVol) > 0.001) el.volume = clampedVol;
    // Avoid redundant playbackRate writes: WebKitGTK/GStreamer triggers an internal seek on rate assignment
    // and can spuriously flip el.muted to false + pause the element during audio-sink renegotiation.
    if (el.playbackRate !== speed || el.defaultPlaybackRate !== speed) {
      const wasPlaying = !el.paused;
      el.defaultPlaybackRate = speed;
      el.playbackRate = speed;
      if (el.muted !== muted) el.muted = muted;
      if (wasPlaying) {
        window.setTimeout(() => {
          const cur = videoRef.current;
          if (!cur) return;
          if (cur.muted !== muted) cur.muted = muted;
          if (cur.paused) onSafePlay(cur);
        }, 60);
      }
    }
  };
  useEffect(() => {
    applyMedia(videoRef.current);
  }, [muted, volume, speed, proxyUrl, proxyActive, videoKey]);

  // Mouse wheel over the player seeks by the wheel step (non-passive so the page does not scroll).
  useEffect(() => {
    const el = boxRef.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      if (!sourcePath.trim() || e.deltaY === 0) return;
      e.preventDefault();
      onSeekBy((e.deltaY < 0 ? 1 : -1) * Math.max(10, wheelSeekMs) * (e.shiftKey ? 10 : 1));
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [boxRef, onSeekBy, sourcePath, wheelSeekMs]);

  useEffect(() => {
    if (!menu) return;
    const close = () => setMenu(null);
    window.addEventListener("click", close);
    window.addEventListener("keydown", close);
    return () => {
      window.removeEventListener("click", close);
      window.removeEventListener("keydown", close);
    };
  }, [menu]);

  const skipMs = Math.max(1, skipValue) * SKIP_UNIT_MS[skipUnit];
  const proxyReady = proxyActive && previewState === "ready" && inWindow(currentMs);
  const showStill = Boolean(stillUrl) && !proxyReady;
  const previewUrl: string | null = null; // blob previews were removed: they crash the desk webview for mkv/AV1
  const probeStreamSummary = probe ? formatProbeStreamSummary(probe) : "";
  return (
    <div
      ref={boxRef}
      data-testid="extract-player"
      style={{ background: "var(--ink)", border: "1px solid var(--line)", borderRadius: "var(--radius)", padding: "0.65rem" }}
      onContextMenu={(e) => {
        if (!sourcePath.trim()) return;
        e.preventDefault();
        setMenu({ x: e.clientX, y: e.clientY });
      }}
    >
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
      {playbackNote && (
        <p role="status" className="muted" data-testid="playback-note" style={{ fontSize: "0.82rem" }}>
          {playbackNote}
        </p>
      )}
      {showStill && (
        <img
          src={stillUrl ?? undefined}
          alt="Scrub preview frame"
          data-testid="scrub-still"
          onClick={onTogglePlay}
          style={{ width: "100%", maxHeight: "280px", objectFit: "contain", background: "#000", borderRadius: "var(--radius)", display: "block", cursor: "pointer" }}
        />
      )}
      {proxyActive || previewUrl ? (
        <video
          key={videoKey}
          ref={videoRef}
          src={(proxyActive ? proxyUrl : previewUrl) ?? undefined}
          preload="auto"
          playsInline
          onError={() => {
            onPlayingChange(false);
            if (proxyActive) onPlayError();
          }}
          muted={muted}
          onClick={onTogglePlay}
          onPlay={() => {
            onPlayingChange(true);
            if (proxyReady) onClearStill();
          }}
          onPlaying={() => {
            onPlayingChange(true);
            if (proxyReady) onClearStill();
          }}
          onPause={() => onPlayingChange(false)}
          onVolumeChange={(e) => {
            // WebKitGTK 2.52/GStreamer can spuriously flip el.muted=false during rate-change seek; enforce state.
            const el = e.currentTarget;
            if (muted && !el.muted) el.muted = true;
          }}
          onEnded={() => onWindowEnded()}
          style={{
            width: "100%", maxHeight: "280px", background: "#000", borderRadius: "var(--radius)", cursor: "pointer",
            display: showStill ? "none" : "block",
          }}
          onLoadedMetadata={(e) => {
            const el = e.currentTarget;
            applyMedia(el);
            if (proxyActive) {
              // Window proxy: video.duration is the window, not the episode; keep the probed duration.
              const target = pendingSeekRef.current;
              if (target !== null) {
                const rel = Math.max(0, target - previewOffsetMs) / 1000;
                el.currentTime = Number.isFinite(el.duration) && el.duration > 0 ? Math.min(el.duration, rel) : rel;
                pendingSeekRef.current = null;
              }
              if (playAfterLoadRef.current) {
                playAfterLoadRef.current = false;
                onSafePlay(el);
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
      ) : showStill ? null : (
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
          <span style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
            Position:{" "}
            <TimeInput
              label="Position"
              valueMs={currentMs}
              format={timeFormat}
              maxMs={durationMs}
              disabled={!sourcePath.trim()}
              onCommit={(ms) => ms !== null && onSeek(ms)}
            />
          </span>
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
          {` · playing=${playing}`}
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
          onChange={(e) => {
            const nextMs = Number(e.target.value);
            onSeek(nextMs);
            if (!proxyReady) onScrub(nextMs);
          }}
          style={{ width: "100%", padding: 0 }}
        />
        {tags.length > 0 && durationMs > 0 && (
          <div aria-hidden style={{ position: "relative", height: "6px" }}>
            {tags.map((t, i) => (
              <span
                key={`${t.t_ms}-${i}`}
                title={`${t.label} (${formatTimeMs(t.t_ms)})`}
                style={{ position: "absolute", left: `${Math.min(100, (t.t_ms / Math.max(1000, durationMs)) * 100)}%`, width: "2px", height: "6px", background: "var(--accent, #e0a030)" }}
              />
            ))}
          </div>
        )}

        <div role="toolbar" aria-label="Player controls" style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem", alignItems: "center" }}>
          <button
            type="button"
            className="quiet sm"
            aria-label="Play or pause"
            aria-pressed={playing}
            title="Play / pause (Space)"
            disabled={!sourcePath.trim()}
            onMouseDown={(e) => e.preventDefault()}
            onClick={onTogglePlay}
          >
            {playing ? "Pause" : "Play"}
          </button>
          <button type="button" className="quiet sm" aria-label="Previous frame" title="One frame back (Shift+Left or ,)" disabled={!sourcePath.trim()} onMouseDown={(e) => e.preventDefault()} onClick={() => onStepFrame(-1)}>
            ◀|
          </button>
          <button type="button" className="quiet sm" aria-label="Next frame" title="One frame forward (Shift+Right or .)" disabled={!sourcePath.trim()} onMouseDown={(e) => e.preventDefault()} onClick={() => onStepFrame(1)}>
            |▶
          </button>
          <button type="button" className="quiet sm" aria-label="Jump back" title="Jump back by the skip step (Left)" disabled={!sourcePath.trim()} onMouseDown={(e) => e.preventDefault()} onClick={() => onSeekBy(-skipMs)}>
            « Back
          </button>
          <button type="button" className="quiet sm" aria-label="Skip ahead" title="Skip ahead by the skip step (Right)" disabled={!sourcePath.trim()} onMouseDown={(e) => e.preventDefault()} onClick={() => onSeekBy(skipMs)}>
            Skip »
          </button>
          <input
            type="number"
            aria-label="Skip amount"
            min={1}
            value={skipValue}
            style={{ width: "4.5rem" }}
            onChange={(e) => onSkipChange(Math.max(1, Number(e.target.value) || 1), skipUnit)}
            onKeyDown={(e) => e.stopPropagation()}
          />
          <select aria-label="Skip unit" value={skipUnit} onChange={(e) => onSkipChange(skipValue, e.target.value as SkipUnit)}>
            <option value="ms">ms</option>
            <option value="s">s</option>
            <option value="m">m</option>
          </select>
          <label style={{ display: "inline-flex", gap: "0.25rem", alignItems: "center" }}>
            <span className="muted">Speed</span>
            <select aria-label="Player speed" value={speed} onChange={(e) => onSpeedChange(Number(e.target.value))}>
              {SPEEDS.map((v) => (
                <option key={v} value={v}>{v}x</option>
              ))}
            </select>
          </label>
          <button type="button" className="quiet sm" aria-label={muted ? "Unmute" : "Mute"} aria-pressed={muted} title="Mute (M)" onMouseDown={(e) => e.preventDefault()} onClick={() => onMutedChange(!muted)}>
            {muted ? "Muted" : "Sound"}
          </button>
          <input
            type="range"
            aria-label="Volume"
            min={0}
            max={1}
            step={0.05}
            value={volume}
            style={{ width: "5rem", padding: 0 }}
            onChange={(e) => {
              const v = Number(e.target.value);
              onVolumeChange(v);
              if (v > 0 && muted) onMutedChange(false);
            }}
          />
          <button type="button" className="quiet sm" aria-label="Fullscreen" title="Fullscreen (F)" onMouseDown={(e) => e.preventDefault()} onClick={onFullscreen}>
            Fullscreen
          </button>
          <label style={{ display: "inline-flex", gap: "0.25rem", alignItems: "center" }}>
            <span className="muted">Wheel step (ms)</span>
            <input
              type="number"
              aria-label="Wheel seek step"
              min={10}
              max={5000}
              value={wheelSeekMs}
              style={{ width: "4.5rem" }}
              onChange={(e) => onWheelSeekChange(Math.min(5000, Math.max(10, Number(e.target.value) || DEFAULT_WHEEL_SEEK_MS)))}
              onKeyDown={(e) => e.stopPropagation()}
            />
          </label>
          <label style={{ display: "inline-flex", gap: "0.25rem", alignItems: "center" }}>
            <span className="muted">Time</span>
            <select aria-label="Time display format" value={timeFormat} onChange={(e) => onTimeFormatChange(e.target.value as TimeFormat)}>
              {TIME_FORMATS.map((f) => (
                <option key={f.value} value={f.value}>{f.label}</option>
              ))}
            </select>
          </label>
        </div>
        <p className="muted" style={{ fontSize: "0.75rem" }}>
          Keys: Space play/pause, Left/Right skip, Shift+Left/Right one frame{fps ? ` (${(1000 / fps).toFixed(1)} ms)` : ""}, [ ] set start/end, S snapshot, Enter extract, T tag, C cut, M mute, F fullscreen. Wheel over the player seeks.
        </p>
      </div>

      {menu && (
        <div
          role="menu"
          aria-label="Player menu"
          style={{ position: "fixed", left: menu.x, top: menu.y, zIndex: 50, background: "var(--panel, #1c1f24)", border: "1px solid var(--line)", borderRadius: "var(--radius)", padding: "0.3rem", display: "flex", flexDirection: "column", gap: "0.15rem", minWidth: "11rem" }}
        >
          <button type="button" role="menuitem" className="quiet sm" onClick={onAddTag}>Add Tag Here</button>
          <button type="button" role="menuitem" className="quiet sm" onClick={onSetStart}>Set Range Start</button>
          <button type="button" role="menuitem" className="quiet sm" onClick={onSetEnd}>Set Range End</button>
          <button type="button" role="menuitem" className="quiet sm" onClick={onExtractRange}>Extract Video Range</button>
          {tags.map((t, i) => (
            <button key={`${t.t_ms}-${i}`} type="button" role="menuitem" className="quiet sm" onClick={() => onSeek(t.t_ms)}>
              Jump to {t.label} ({formatTimeMs(t.t_ms)})
            </button>
          ))}
        </div>
      )}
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
  timeFormat?: TimeFormat;
}

/** Set Start / Set End / Go / Clear Range, the active-range line and the v0 unbounded warning. */
export function RangeControls({
  sourcePath, currentMs, durationMs, startMs, endMs, v0Unbounded, v0TooLong, onStartChange, onEndChange, onSeek,
  timeFormat = "hms",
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

      <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap", alignItems: "center", fontSize: "0.84rem" }}>
        <span className="muted">Start</span>
        <TimeInput label="Range start" valueMs={startMs} format={timeFormat} nullable maxMs={durationMs} disabled={!sourcePath.trim()} onCommit={onStartChange} />
        <span className="muted">End</span>
        <TimeInput label="Range end" valueMs={endMs} format={timeFormat} nullable maxMs={durationMs} disabled={!sourcePath.trim()} onCommit={onEndChange} />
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
