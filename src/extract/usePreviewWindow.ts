import { useEffect, useRef, useState } from "react";
import { ExtractApiError, previewMediaUrl, previewStatus, requestPreview, type PreviewResult } from "../extractApi";
import type { PreviewState } from "../extractStore";

const PREVIEW_POLL_MS = 1000;
export const PREVIEW_LEAD_MS = 5000;
const PREVIEW_POLL_CAP = 300;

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
  setCurrentMs: (ms: number) => void;
}

/** Proxy-window state machine: build, poll, window switching and seeking. */
export function usePreviewWindow({ init, sourcePath, sourceIsVideo, durationMs, setCurrentMs }: UsePreviewWindowArgs) {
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

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const previewUrlRef = useRef<string | null>(null);
  const pendingSeekRef = useRef<number | null>(null); // absolute ms to seek to once the next window loads
  const playAfterLoadRef = useRef(false);
  const windowTimerRef = useRef<number | undefined>(undefined);
  const previewSeqRef = useRef(0);

  useEffect(() => {
    return () => {
      if (previewUrlRef.current && previewUrlRef.current.startsWith("blob:")) {
        URL.revokeObjectURL(previewUrlRef.current);
      }
    };
  }, []);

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
          setPreviewState("failed");
          setPreviewMessage(res.error || "Preview build failed.");
          return;
        }
      } catch (reason: unknown) {
        if (cancelled) return;
        setPreviewState("failed");
        setPreviewMessage(reason instanceof Error ? reason.message : "Preview status check failed.");
        return;
      }
      if (polls >= PREVIEW_POLL_CAP) {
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

  const applyReadyWindow = (res: PreviewResult) => {
    setPreviewOffsetMs(res.start_ms);
    setPreviewDurationMs(res.duration_ms);
    setPreviewProgress(1);
    setPlayError(false);
    setProxyUrl(previewMediaUrl(res.signed_url || res.url || ""));
    setPreviewState("ready");
    setPreviewMessage("");
  };

  /** Build a proxy window starting at absolute `windowStartMs` (a few seconds before the target). */
  const startPreview = async (source: string, windowStartMs = 0) => {
    const seq = ++previewSeqRef.current;
    setPreviewId(null);
    setPreviewState("building");
    setPreviewProgress(0);
    setPreviewMessage("");
    setPlayError(false);
    try {
      const res = await requestPreview(source, Math.max(0, Math.round(windowStartMs)));
      if (seq !== previewSeqRef.current) return; // a newer window request superseded this one
      if (res.state === "ready" && res.url) {
        setPreviewId(res.id);
        applyReadyWindow(res);
      } else if (res.state === "failed") {
        setPreviewState("failed");
        setPreviewMessage(res.error || "Preview build failed.");
      } else {
        setPreviewId(res.id);
      }
    } catch (reason: unknown) {
      if (seq !== previewSeqRef.current) return;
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
  const inWindow = (ms: number) =>
    !proxyActive || (ms >= previewOffsetMs && ms < previewOffsetMs + Math.max(0, previewDurationMs - 500));

  useEffect(() => () => window.clearTimeout(windowTimerRef.current), []);

  const seekToMs = (ms: number, play = false) => {
    const clamped = Math.max(0, Math.min(durationMs, Math.round(ms)));
    setCurrentMs(clamped);
    window.clearTimeout(windowTimerRef.current);
    const src = sourcePath.trim();
    if (!inWindow(clamped) && src && sourceIsVideo) {
      // Outside the loaded window: load a new one starting a few seconds before the target, then seek in it.
      pendingSeekRef.current = clamped;
      playAfterLoadRef.current = play;
      windowTimerRef.current = window.setTimeout(
        () => void startPreview(src, Math.max(0, clamped - PREVIEW_LEAD_MS)), 400);
      return;
    }
    pendingSeekRef.current = null;
    const el = videoRef.current;
    if (el && Number.isFinite(clamped)) {
      el.currentTime = (clamped - windowStart) / 1000;
      if (play) void el.play?.()?.catch?.(() => undefined);
    }
  };

  return {
    proxyUrl, previewId, previewState, previewMessage, previewOffsetMs, previewDurationMs, previewProgress,
    playError, setPlayError, videoRef, pendingSeekRef, playAfterLoadRef,
    proxyActive, windowStart, inWindow, startPreview, seekToMs,
  };
}
