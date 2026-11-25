import { useEffect, useRef, useState } from "react";
import {
  ExtractApiError, previewMediaUrl, previewStatus, requestPreview, requestStill, type PreviewResult,
} from "../extractApi";
import type { PreviewState } from "../extractStore";

const PREVIEW_POLL_MS = 500;
export const PREVIEW_LEAD_MS = 5000;
const PREVIEW_WINDOW_MS = 180_000;
const PREVIEW_DEBOUNCE_MS = 250;
const PREVIEW_POLL_CAP = 600;

export interface PreviewInit {
  previewUrl: string | null;
  previewId: string | null;
  previewState: PreviewState;
  previewMessage: string;
  previewOffsetMs: number;
  previewDurationMs: number;
}

export interface UsePreviewWindowArgs {
  init: PreviewInit;
  sourcePath: string;
  sourceIsVideo: boolean;
  durationMs: number;
  currentMs: number;
  setCurrentMs: (ms: number) => void;
  onAutoMute?: () => void;
}

function isErrorName(reason: unknown, name: string): boolean {
  if (!reason || typeof reason !== "object") return false;
  const errName = (reason as { name?: unknown }).name;
  const msg = (reason as { message?: unknown }).message;
  return errName === name || (typeof msg === "string" && msg.includes(name));
}

/** Proxy-window state machine: build, poll, window switching, reliable WebKitGTK play/pause/seek recovery. */
export function usePreviewWindow({
  init, sourcePath, sourceIsVideo, durationMs, currentMs, setCurrentMs, onAutoMute,
}: UsePreviewWindowArgs) {
  const [proxyUrl, setProxyUrl] = useState<string | null>(init.previewUrl);
  const [previewId, setPreviewId] = useState<string | null>(init.previewId);
  const [previewState, setPreviewState] = useState<PreviewState>(
    init.previewState === "building" && !init.previewId ? "idle" : init.previewState
  );
  const [previewMessage, setPreviewMessage] = useState(init.previewMessage);
  // Absolute episode start/length (ms) of the proxied window; video.currentTime is relative to it.
  const [previewOffsetMs, setPreviewOffsetMs] = useState(init.previewOffsetMs);
  const [previewDurationMs, setPreviewDurationMs] = useState(init.previewDurationMs);
  const [previewProgress, setPreviewProgress] = useState(0);
  const [playError, setPlayError] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [videoKey, setVideoKey] = useState(0);
  const [playbackNote, setPlaybackNote] = useState("");

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const previewUrlRef = useRef<string | null>(null);
  const proxyUrlRef = useRef<string | null>(init.previewUrl);
  proxyUrlRef.current = proxyUrl;
  const previewIdRef = useRef<string | null>(init.previewId);
  previewIdRef.current = previewId;
  const currentMsRef = useRef<number>(currentMs);
  currentMsRef.current = currentMs;
  const pendingSeekRef = useRef<number | null>(null); // absolute ms to seek to once the next window loads
  const playAfterLoadRef = useRef(false);
  const windowTimerRef = useRef<number | undefined>(undefined);
  const previewSeqRef = useRef(0);
  const buildingTargetRef = useRef<{ source: string; startMs: number; durationMs: number } | null>(null);
  const remountAttemptsRef = useRef(0);
  const onAutoMuteRef = useRef(onAutoMute);
  onAutoMuteRef.current = onAutoMute;

  useEffect(() => {
    return () => {
      if (previewUrlRef.current && previewUrlRef.current.startsWith("blob:")) {
        URL.revokeObjectURL(previewUrlRef.current);
      }
    };
  }, []);

  /**
   * Reliable play() wrapper for WebKitGTK/Tauri:
   * - Surfaces unexpected rejections instead of swallowing them.
   * - On NotAllowedError (unmuted async play or WebKitGTK post-rate-change pause lockout):
   *   1) retries muted if unmuted, notifying the user,
   *   2) if still locked out, remounts a fresh <video> element at the current timestamp.
   * - Ignores AbortError (WebKitGTK rejects an older pending play() promise when pause() or seek interrupts it).
   */
  const safePlay = (el: HTMLVideoElement | null, { allowRemount = true }: { allowRemount?: boolean } = {}) => {
    if (!el || typeof el.play !== "function") return;
    let promise: Promise<void> | undefined;
    try {
      promise = el.play();
    } catch (err: unknown) {
      if (isErrorName(err, "NotAllowedError")) {
        handleNotAllowed(el, allowRemount);
      }
      return;
    }
    if (!promise || typeof promise.then !== "function") return;
    promise
      .then(() => {
        remountAttemptsRef.current = 0;
        setPlayError(false);
      })
      .catch((reason: unknown) => {
        if (isErrorName(reason, "AbortError")) return;
        if (isErrorName(reason, "NotAllowedError")) {
          handleNotAllowed(el, allowRemount);
          return;
        }
        setPlaybackNote(reason instanceof Error ? `Playback error: ${reason.message}` : "Playback failed.");
      });
  };

  const handleNotAllowed = (el: HTMLVideoElement, allowRemount: boolean) => {
    // 1. If audio was unmuted, retry muted (WebKitGTK blocks unmuted async play after window switch).
    if (!el.muted) {
      el.muted = true;
      onAutoMuteRef.current?.();
      setPlaybackNote("Audio muted by webview autoplay policy — click Sound to unmute.");
      safePlay(el, { allowRemount });
      return;
    }
    // 2. WebKitGTK 2.52 can lock a <video> element into permanent NotAllowedError after playbackRate != 1 + pause().
    // Remounting a fresh <video> element at the exact timestamp clears the locked restriction state cleanly.
    if (allowRemount && remountAttemptsRef.current < 2) {
      remountAttemptsRef.current += 1;
      pendingSeekRef.current = currentMsRef.current;
      playAfterLoadRef.current = true;
      setPlaybackNote("Recovered playback after webview pause lock.");
      setVideoKey((k) => k + 1);
      return;
    }
    setPlaying(false);
    setPlaybackNote("Playback blocked by webview — click Play or press Space again.");
  };

  const pauseElement = () => {
    const el = videoRef.current;
    if (el && !el.paused) {
      try {
        el.pause();
      } catch {
        // ignore
      }
    }
    setPlaying(false);
  };

  const applyReadyWindow = (res: PreviewResult) => {
    const nextUrl = previewMediaUrl(res.signed_url || res.url || "");
    const sameId = Boolean(res.id && previewIdRef.current && res.id === previewIdRef.current);
    const sameUrl = Boolean(nextUrl && proxyUrlRef.current && nextUrl === proxyUrlRef.current);
    buildingTargetRef.current = null;
    setPreviewOffsetMs(res.start_ms);
    setPreviewDurationMs(res.duration_ms);
    setPreviewProgress(1);
    setPlayError(false);
    setProxyUrl(nextUrl);
    setPreviewState("ready");
    setPreviewMessage("");

    // If the <video> already holds this exact URL (or same cached window id within the same signing second),
    // React will not reload <video src>, so onLoadedMetadata will not fire — apply pending seek/play immediately.
    const el = videoRef.current;
    if ((sameUrl || sameId) && el && el.readyState >= 1) {
      const target = pendingSeekRef.current;
      if (target !== null) {
        el.currentTime = Math.max(0, target - res.start_ms) / 1000;
        pendingSeekRef.current = null;
      }
      if (playAfterLoadRef.current) {
        playAfterLoadRef.current = false;
        safePlay(el);
      }
    }
  };

  // Poll the proxy build until ready/failed; cleaned up on unmount or id change.
  useEffect(() => {
    if (previewState !== "building" || !previewId) return;
    let cancelled = false;
    let timer: number | undefined;
    let polls = 0;
    const tick = async () => {
      polls += 1;
      try {
        const res = await previewStatus(previewId);
        if (cancelled) return;
        setPreviewProgress(res.progress);
        if (res.state === "ready" && res.url) {
          applyReadyWindow(res);
          return;
        }
        if (res.state === "failed") {
          buildingTargetRef.current = null;
          setPreviewState("failed");
          setPreviewMessage(res.error || "Preview build failed.");
          return;
        }
      } catch (reason: unknown) {
        if (cancelled) return;
        buildingTargetRef.current = null;
        setPreviewState("failed");
        setPreviewMessage(reason instanceof Error ? reason.message : "Preview status check failed.");
        return;
      }
      if (polls >= PREVIEW_POLL_CAP) {
        buildingTargetRef.current = null;
        setPreviewState("failed");
        setPreviewMessage("Preview build timed out.");
        return;
      }
      timer = window.setTimeout(() => void tick(), PREVIEW_POLL_MS);
    };
    timer = window.setTimeout(() => void tick(), PREVIEW_POLL_MS);
    return () => {
      cancelled = true;
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [previewId, previewState]);

  /** Build a proxy window starting at absolute `windowStartMs` (a few seconds before the target). */
  const startPreview = async (source: string, windowStartMs = 0) => {
    const start = Math.max(0, Math.round(windowStartMs));
    const seq = ++previewSeqRef.current;
    // Always pause any currently playing window before switching so audio/video never keep running hidden.
    pauseElement();
    buildingTargetRef.current = { source, startMs: start, durationMs: PREVIEW_WINDOW_MS };
    setPreviewId(null);
    setPreviewState("building");
    setPreviewProgress(0);
    setPreviewMessage("");
    setPlayError(false);
    setPlaybackNote("");
    try {
      const res = await requestPreview(source, start);
      if (seq !== previewSeqRef.current) return; // a newer window request superseded this one
      if (res.state === "ready" && res.url) {
        setPreviewId(res.id);
        applyReadyWindow(res);
      } else if (res.state === "failed") {
        buildingTargetRef.current = null;
        setPreviewState("failed");
        setPreviewMessage(res.error || "Preview build failed.");
      } else {
        setPreviewId(res.id);
      }
    } catch (reason: unknown) {
      if (seq !== previewSeqRef.current) return;
      buildingTargetRef.current = null;
      setProxyUrl(null);
      setPreviewState("failed");
      const msg = reason instanceof Error ? reason.message : "Preview request failed.";
      setPreviewMessage(
        reason instanceof ExtractApiError && reason.kind === "old_server"
          ? "Control server has no preview proxy (older build); using fallback."
          : msg
      );
    }
  };

  const proxyActive = proxyUrl !== null && previewState !== "failed";
  const windowStart = proxyActive ? previewOffsetMs : 0;
  const inWindow = (ms: number) => {
    if (!proxyActive) return true;
    if (previewDurationMs <= 0) return false;
    const windowEnd = previewOffsetMs + previewDurationMs;
    // If this window already covers the end of the video, stay in-window all the way to durationMs.
    if (durationMs > 0 && windowEnd >= durationMs - 250) {
      return ms >= previewOffsetMs && ms <= Math.max(durationMs, windowEnd);
    }
    return ms >= previewOffsetMs && ms < previewOffsetMs + Math.max(0, previewDurationMs - 500);
  };

  const isBuildingFor = (source: string, ms: number) => {
    const target = buildingTargetRef.current;
    if (previewState !== "building" || !target || target.source !== source) return false;
    return ms >= target.startMs && ms < target.startMs + target.durationMs - 500;
  };

  useEffect(() => () => window.clearTimeout(windowTimerRef.current), []);

  const seekToMs = (ms: number, play = false) => {
    const clamped = Math.max(0, Math.min(durationMs, Math.round(ms)));
    setCurrentMs(clamped);
    window.clearTimeout(windowTimerRef.current);
    const src = sourcePath.trim();
    const el = videoRef.current;
    const wasPlaying = Boolean(el && !el.paused);
    if ((!inWindow(clamped) || previewState !== "ready") && src && sourceIsVideo) {
      // Outside the loaded window (or no ready window yet): pause old window, load a new one, then seek/resume.
      // Preserve an existing playAfterLoadRef across rapid slider drag events (first event paused the old element).
      pauseElement();
      pendingSeekRef.current = clamped;
      playAfterLoadRef.current = play || wasPlaying || playAfterLoadRef.current;
      if (isBuildingFor(src, clamped)) return;
      windowTimerRef.current = window.setTimeout(
        () => void startPreview(src, Math.max(0, clamped - PREVIEW_LEAD_MS)),
        play ? 0 : PREVIEW_DEBOUNCE_MS
      );
      return;
    }
    pendingSeekRef.current = null;
    if (el && Number.isFinite(clamped)) {
      const rel = Math.max(0, (clamped - windowStart) / 1000);
      if (Number.isFinite(el.duration) && el.duration > 0) {
        el.currentTime = Math.min(el.duration, rel);
      } else {
        el.currentTime = rel;
      }
      if (play) {
        safePlay(el);
      }
    }
  };

  /** Seamlessly advance to the next 3-minute window when playing reaches the end of the current window. */
  const handleWindowEnded = () => {
    setPlaying(false);
    const src = sourcePath.trim();
    if (!proxyActive || !src || !sourceIsVideo || previewDurationMs <= 0) return;
    const windowEnd = previewOffsetMs + previewDurationMs;
    if (durationMs > 0 && windowEnd < durationMs - 500) {
      pendingSeekRef.current = windowEnd;
      playAfterLoadRef.current = true;
      void startPreview(src, Math.max(0, windowEnd - 2000));
    }
  };

  return {
    proxyUrl, previewId, previewState, previewMessage, previewOffsetMs, previewDurationMs, previewProgress,
    playError, setPlayError, playing, setPlaying, videoKey, playbackNote, setPlaybackNote,
    videoRef, pendingSeekRef, playAfterLoadRef,
    proxyActive, windowStart, inWindow, isBuildingFor, startPreview, seekToMs, safePlay, handleWindowEnded,
  };
}

export const STILL_DEBOUNCE_MS = 120;
const STILL_CACHE_MAX = 200;

export interface ScrubStill {
  /** Absolute still URL for the current scrub position, or null. */
  stillUrl: string | null;
  /** Second (ms, rounded) the visible still belongs to. */
  stillMs: number | null;
  scrubbing: boolean;
  /** Request a single-frame preview for `ms` (debounced, cached per second). */
  scrubTo: (ms: number) => void;
  clearStill: () => void;
}

/**
 * Instant scrub preview: `POST /extract/still` for the frame at the scrub position, debounced
 * (~120 ms) and cached per source+second, so seeking outside a loaded window never waits on ffmpeg.
 */
export function useScrubStill(source: string, enabled: boolean): ScrubStill {
  const [stillUrl, setStillUrl] = useState<string | null>(null);
  const [stillMs, setStillMs] = useState<number | null>(null);
  const [scrubbing, setScrubbing] = useState(false);
  const cacheRef = useRef(new Map<string, string>());
  const timerRef = useRef<number | undefined>(undefined);
  const idleRef = useRef<number | undefined>(undefined);
  const seqRef = useRef(0);

  useEffect(() => {
    // New source: previous stills belong to another video.
    cacheRef.current = new Map();
    seqRef.current += 1;
    setStillUrl(null);
    setStillMs(null);
  }, [source]);

  useEffect(() => () => {
    window.clearTimeout(timerRef.current);
    window.clearTimeout(idleRef.current);
    seqRef.current += 1;
  }, []);

  const scrubTo = (ms: number) => {
    if (!enabled || !source.trim()) return;
    const second = Math.max(0, Math.round(ms / 1000)) * 1000;
    setScrubbing(true);
    window.clearTimeout(idleRef.current);
    idleRef.current = window.setTimeout(() => setScrubbing(false), 700);
    window.clearTimeout(timerRef.current);
    const key = `${source}\0${second}`;
    const cached = cacheRef.current.get(key);
    if (cached) {
      seqRef.current += 1;
      setStillUrl(cached);
      setStillMs(second);
      return;
    }
    const seq = ++seqRef.current;
    timerRef.current = window.setTimeout(() => {
      requestStill(source, second)
        .then((res) => {
          if (!res || seq !== seqRef.current) return;
          const url = previewMediaUrl(res.url);
          if (cacheRef.current.size >= STILL_CACHE_MAX) cacheRef.current.clear();
          cacheRef.current.set(key, url);
          setStillUrl(url);
          setStillMs(second);
        })
        .catch(() => undefined); // a failed still just leaves the previous frame / the proxy window
    }, STILL_DEBOUNCE_MS);
  };

  const clearStill = () => {
    window.clearTimeout(timerRef.current);
    seqRef.current += 1;
    setStillUrl(null);
    setStillMs(null);
  };

  return { stillUrl, stillMs, scrubbing, scrubTo, clearStill };
}
