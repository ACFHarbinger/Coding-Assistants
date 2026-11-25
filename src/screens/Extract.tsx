import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  buildStitchHash,
  cancelExtractJob,
  DEFAULT_EXPORT_OUT_DIR,
  DEFAULT_SNAPSHOT_OUT_DIR,
  describeActiveMode,
  enqueueExtractJob,
  exportMediaRange,
  EXTRACT_SIZES,
  ExtractApiError,
  fetchRunFrames,
  formatProbeStreamSummary,
  formatTimeMs,
  frameImageUrl,
  isTerminalJobState,
  listExtractJobs,
  loadRecentConfigs,
  previewMediaUrl,
  previewStatus,
  type PreviewResult,
  probeSource,
  requestPreview,
  saveRecentConfig,
  SMART_METHODS,
  stemFromPath,
  takeSnapshot,
  validateOutputDir,
  type BitDepth,
  type ContentTier,
  type ExportFormat,
  type ExtractedFrame,
  type ExtractJobParams,
  type ExtractMode,
  type ExtractQueueJob,
  type ExtractSize,
  type ProbeResult,
  type RecentExtractConfig,
  type RunFramesResponse,
  type SceneThreshold,
} from "../extractApi";
import FileBrowser from "../components/FileBrowser";
import { loadExtractState, saveExtractState, type PreviewState } from "../extractStore";

const POLL_INTERVAL_MS = 1500;
const PREVIEW_POLL_MS = 1000;
const PREVIEW_LEAD_MS = 5000;
const PREVIEW_POLL_CAP = 300;

function jobStateBadge(state: string): string {
  const s = state.toLowerCase();
  if (s === "succeeded") return "badge badge-ok";
  if (s === "failed" || s === "cancelled" || s === "interrupted") return "badge badge-error";
  if (s === "running" || s === "cancelling") return "badge badge-accent";
  return "badge badge-warn";
}

function smartMethodIdFor(mode: ExtractMode, threshold: SceneThreshold): string {
  if (mode === "scene") return `scene:${threshold}`;
  return "mpdecimate";
}

/** Longest source (ms) the server lets v0 analyse with no range and no Max Frames. */
const V0_UNBOUNDED_MAX_MS = 120_000;

function formatBytes(n: number): string {
  if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
  if (n >= 1024) return `${(n / 1024).toFixed(0)} KB`;
  return `${n} B`;
}

export function Extract() {
  const init = useMemo(() => loadExtractState(), []);
  const [sourceKind, setSourceKind] = useState(init.sourceKind);
  const [sourcePath, setSourcePath] = useState(init.sourcePath);
  const [outDir, setOutDir] = useState(init.outDir);
  const [browsing, setBrowsing] = useState<"source" | "outdir" | null>(null);
  const previewUrl: string | null = null; // blob previews were removed: they crash the desk webview for mkv/AV1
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
  const [probe, setProbe] = useState<ProbeResult | null>(init.probe);
  const [currentMs, setCurrentMs] = useState(init.currentMs);
  const [startMs, setStartMs] = useState<number | null>(init.startMs);
  const [endMs, setEndMs] = useState<number | null>(init.endMs);

  const [mode, setMode] = useState<ExtractMode>(init.mode);
  const [interval, setIntervalFrames] = useState(init.interval);
  const [sceneThreshold, setSceneThreshold] = useState<SceneThreshold>(init.sceneThreshold);
  const [size, setSize] = useState<ExtractSize>(init.size);
  const [vertical, setVertical] = useState(init.vertical);
  const [bitDepth, setBitDepth] = useState<BitDepth>(init.bitDepth);
  const [maxFramesText, setMaxFramesText] = useState(init.maxFramesText);
  const [contentTier, setContentTier] = useState<ContentTier>(init.contentTier);
  const [catalog, setCatalog] = useState(init.catalog);
  const [gifFps, setGifFps] = useState(init.gifFps);

  const [recentConfigs, setRecentConfigs] = useState<RecentExtractConfig[]>(() => loadRecentConfigs());
  const [selectedRecentId, setSelectedRecentId] = useState("");
  const [queueJobs, setQueueJobs] = useState<ExtractQueueJob[]>(init.queueJobs);
  const [serverError, setServerError] = useState<{ kind: "old_server" | "unreachable"; message: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [statusLine, setStatusLine] = useState(init.statusLine);
  const [error, setError] = useState("");
  // Last range-export warning (output over 50 MB). Not persisted: it describes one export.
  const [exportWarning, setExportWarning] = useState("");

  const [activeRunId, setActiveRunId] = useState<string | null>(init.activeRunId);
  const [activeRunMode, setActiveRunMode] = useState<string | null>(init.activeRunMode);
  const [watchedJobId, setWatchedJobId] = useState<string | null>(init.watchedJobId);
  const [galleryFrames, setGalleryFrames] = useState<ExtractedFrame[]>(init.galleryFrames);
  const [selectedFrameIds, setSelectedFrameIds] = useState<string[]>(init.selectedFrameIds);

  // Mirror all persisted state into the module store (and sessionStorage).
  useEffect(() => {
    saveExtractState({
      sourceKind,
      sourcePath,
      outDir,
      probe,
      currentMs,
      startMs,
      endMs,
      mode,
      interval,
      sceneThreshold,
      size,
      vertical,
      bitDepth,
      maxFramesText,
      contentTier,
      catalog,
      gifFps,
      queueJobs,
      galleryFrames,
      selectedFrameIds,
      activeRunId,
      activeRunMode,
      watchedJobId,
      statusLine,
      previewId,
      previewState,
      previewUrl: proxyUrl,
      previewMessage,
      previewOffsetMs,
      previewDurationMs,
      previewProgress,
    });
  }, [
    sourceKind, sourcePath, outDir, probe, currentMs, startMs, endMs, mode, interval, sceneThreshold, size,
    vertical, bitDepth, maxFramesText, contentTier, catalog, gifFps, queueJobs, galleryFrames,
    selectedFrameIds, activeRunId, activeRunMode, watchedJobId, statusLine, previewId, previewState,
    proxyUrl, previewMessage, previewOffsetMs, previewDurationMs, previewProgress,
  ]);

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

  const reportError = useCallback((reason: unknown, fallback: string) => {
    if (reason instanceof ExtractApiError) {
      if (reason.kind === "old_server" || reason.kind === "unreachable") {
        setServerError({ kind: reason.kind, message: reason.message });
        setError("");
        return;
      }
      setServerError(null);
      setError(reason.message);
      return;
    }
    setError(reason instanceof Error ? reason.message : fallback);
  }, []);

  const openRunFrames = useCallback(
    async (jobId: string, fallbackMode?: string, known?: ExtractQueueJob) => {
      setError("");
      try {
        // Prefer the worker's own job.result.frames; fall back to GET /extract/runs/<id>/frames (older server).
        const res: RunFramesResponse =
          known?.result_frames && known.result_frames.length > 0
            ? {
                job_id: jobId,
                kind: known.kind,
                state: known.state,
                source: known.payload.source ?? null,
                out_dir: known.payload.out_dir ?? "",
                frames: known.result_frames,
                mode_used: known.mode_used,
              }
            : await fetchRunFrames(jobId);
        setServerError(null);
        setActiveRunId(res.job_id);
        setActiveRunMode(res.mode_used || fallbackMode || null);
        setSelectedFrameIds([]);
        setGalleryFrames(res.frames);
        if (res.mode_used) {
          setQueueJobs((prev) =>
            prev.map((item) => (item.id === jobId ? { ...item, mode_used: res.mode_used } : item))
          );
        }
        const modeNote = res.mode_used || fallbackMode || "extract";
        if (res.frames.length === 0) {
          setStatusLine(
            `Run ${res.job_id} (${modeNote}) returned 0 kept frames from GET /extract/runs/${res.job_id}/frames.`
          );
        } else {
          setStatusLine(
            `Loaded ${res.frames.length} kept ${res.frames.length === 1 ? "frame" : "frames"} for run ${res.job_id} (${modeNote}).`
          );
        }
      } catch (reason: unknown) {
        reportError(reason, "Failed to load extracted frames");
      }
    },
    [reportError]
  );

  const refreshQueue = useCallback(async () => {
    try {
      const jobs = await listExtractJobs();
      setServerError(null);
      setQueueJobs(jobs);
      return jobs;
    } catch (reason: unknown) {
      reportError(reason, "Failed to list extract jobs");
      return null;
    }
  }, [reportError]);

  useEffect(() => {
    void refreshQueue();
  }, [refreshQueue]);

  const hasActiveJobs = useMemo(
    () => queueJobs.some((job) => !isTerminalJobState(job.state)),
    [queueJobs]
  );

  useEffect(() => {
    if (!hasActiveJobs) return;
    const timer = window.setInterval(() => {
      void refreshQueue();
    }, POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [hasActiveJobs, refreshQueue]);

  // Automatically load kept frames when the newly submitted job succeeds.
  useEffect(() => {
    if (!watchedJobId) return;
    const job = queueJobs.find((item) => item.id === watchedJobId);
    if (!job) return;
    if (job.state === "succeeded") {
      setWatchedJobId(null);
      void openRunFrames(job.id, job.mode_used || job.payload.mode, job);
    } else if (job.state === "failed" || job.state === "cancelled" || job.state === "interrupted") {
      setWatchedJobId(null);
      if (job.error) {
        setError(`Extract job ${job.id} ${job.state}: ${job.error}`);
      } else {
        setStatusLine(`Extract job ${job.id} ${job.state}.`);
      }
    }
  }, [queueJobs, watchedJobId, openRunFrames]);

  const durationMs = probe?.duration_ms ?? 60_000;
  const smartExtractOn = mode === "mpdecimate" || mode === "scene";
  const smartMethodId = smartMethodIdFor(mode, sceneThreshold);

  const activeModeLabel = useMemo(
    () => describeActiveMode({ mode, interval, scene_threshold: sceneThreshold }),
    [mode, interval, sceneThreshold]
  );

  const outDirError = useMemo(() => validateOutputDir(outDir), [outDir]);

  const parsedMaxFrames = useMemo(() => {
    const raw = maxFramesText.trim();
    if (!raw) return null;
    const n = Number(raw);
    return Number.isInteger(n) && n > 0 ? n : null;
  }, [maxFramesText]);

  // v0 analyses every frame of its input: without a range or Max Frames it walks the
  // whole source. The server refuses that for sources over 2 minutes; mirror it here.
  const v0Unbounded = mode === "v0" && startMs === null && endMs === null && parsedMaxFrames === null;
  const v0TooLong = v0Unbounded && sourcePath.trim() !== "" && (probe?.duration_ms ?? 0) > V0_UNBOUNDED_MAX_MS;

  const buildParams = useCallback((): ExtractJobParams => {
    const hasRange = startMs !== null || endMs !== null;
    const effectiveStart = startMs ?? 0;
    const effectiveEnd = endMs ?? durationMs;
    const range =
      hasRange && effectiveEnd > effectiveStart
        ? { start_ms: effectiveStart, end_ms: effectiveEnd }
        : null;
    return {
      source: sourcePath.trim(),
      out_dir: outDir.trim() || null,
      range,
      mode,
      interval: Math.min(1000, Math.max(1, Math.round(interval))),
      scene_threshold: sceneThreshold,
      size,
      vertical,
      bit_depth: bitDepth,
      max_frames: parsedMaxFrames,
      content_tier: contentTier,
      catalog,
    };
  }, [
    sourcePath,
    outDir,
    startMs,
    endMs,
    durationMs,
    mode,
    interval,
    sceneThreshold,
    size,
    vertical,
    bitDepth,
    parsedMaxFrames,
    contentTier,
    catalog,
  ]);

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

  // A picked file is NEVER played from a blob URL: the desk webview hands mkv/AV1 to GStreamer, whose
  // matroska demuxer aborts the whole app (seen 2026-11-25). Playback always goes through the server proxy.
  const handleBrowsePick = (paths: string[]) => {
    const target = browsing;
    setBrowsing(null);
    const picked = paths[0];
    if (!picked) return;
    if (target === "outdir") {
      setOutDir(picked);
      return;
    }
    setSourcePath(picked);
    if (sourceKind === "video") void handleProbe(picked);
    else setStatusLine(`Episode folder: ${stemFromPath(picked)}`);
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
    if (!inWindow(clamped) && src && sourceKind === "video") {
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

  const handleProbe = async (pathOverride?: string) => {
    const trimmed = (pathOverride ?? sourcePath).trim();
    if (!trimmed) {
      setError("Enter a video file or episode folder path first.");
      return;
    }
    setError("");
    setBusy(true);
    try {
      const info = await probeSource(trimmed);
      setServerError(null);
      setProbe(info);
      const durText = info.duration_ms !== null ? formatTimeMs(info.duration_ms) : "unknown duration";
      const fpsText = info.fps !== null ? `${info.fps} fps` : "unknown fps";
      setStatusLine(`Probed ${stemFromPath(trimmed)}: ${durText} · ${info.width}×${info.height} @ ${fpsText}`);
      if (sourceKind === "video") void startPreview(trimmed, Math.max(0, currentMs - PREVIEW_LEAD_MS));
    } catch (reason: unknown) {
      reportError(reason, "Probe failed");
    } finally {
      setBusy(false);
    }
  };

  const handleSnapshot = async () => {
    const trimmed = sourcePath.trim();
    if (!trimmed) {
      setError("Pick a video source before taking a snapshot.");
      return;
    }
    if (outDirError) {
      setError(outDirError);
      return;
    }
    setError("");
    setBusy(true);
    try {
      const snap = await takeSnapshot({
        source: trimmed,
        t_ms: currentMs,
        size,
        vertical,
        out_dir: outDir.trim() || null,
      });
      setServerError(null);
      setStatusLine(`Snapshot saved: ${snap.output_path}`);
      const snapName = snap.output_path.split(/[\\/]/).pop() || `snap_${Math.round(snap.t_ms)}`;
      const snapFrame: ExtractedFrame = {
        id: snapName,
        path: snap.output_path,
        t_ms: snap.t_ms,
        width: snap.width,
        height: snap.height,
      };
      // Standalone snapshots are not backed by a jobs.sqlite3 extract run; clear activeRunId
      // if no extract run is open so Send to stitcher uses direct paths cleanly.
      if (!activeRunId) {
        setActiveRunMode("snapshot");
      }
      setGalleryFrames((prev) => [snapFrame, ...prev.filter((item) => item.path !== snap.output_path)]);
    } catch (reason: unknown) {
      reportError(reason, "Snapshot failed");
    } finally {
      setBusy(false);
    }
  };

  const handleExportRange = async (format: ExportFormat) => {
    const trimmed = sourcePath.trim();
    if (!trimmed) {
      setError("Pick a video source before exporting a range.");
      return;
    }
    if (outDirError) {
      setError(outDirError);
      return;
    }
    const s = startMs ?? 0;
    const e = endMs ?? durationMs;
    if (e <= s) {
      setError("Range end must be after range start.");
      return;
    }
    setError("");
    setExportWarning("");
    setBusy(true);
    try {
      const res = await exportMediaRange({
        source: trimmed,
        start_ms: s,
        end_ms: e,
        format,
        fps: Math.min(60, Math.max(1, Math.round(gifFps))),
        size,
        vertical,
        out_dir: outDir.trim() || null,
      });
      setServerError(null);
      const sizeNote = typeof res.size_bytes === "number" ? ` (${formatBytes(res.size_bytes)})` : "";
      const capNote = res.width_cap ? ` · width capped at ${res.width_cap}px (pick a larger Output Size to keep more)` : "";
      setStatusLine(`Muted ${format.toUpperCase()} exported: ${res.output_path}${sizeNote}${capNote}`);
      setExportWarning(res.warning ?? "");
    } catch (reason: unknown) {
      reportError(reason, `Export ${format.toUpperCase()} failed`);
    } finally {
      setBusy(false);
    }
  };

  const submitExtract = async (params: ExtractJobParams, kindLabel = sourceKind, fpsForRecent = gifFps) => {
    if (!params.source) {
      setError("Enter a video file or episode folder path first.");
      return;
    }
    const dirErr = validateOutputDir(params.out_dir || "");
    if (dirErr) {
      setError(dirErr);
      return;
    }
    setError("");
    setBusy(true);
    try {
      const job = await enqueueExtractJob(params);
      setServerError(null);
      setQueueJobs((prev) => [job, ...prev.filter((item) => item.id !== job.id)]);

      const recent: RecentExtractConfig = {
        id: `cfg-${Date.now().toString(36)}`,
        saved_at: new Date().toISOString(),
        label: `${stemFromPath(params.source)} · ${describeActiveMode(params)} · ${params.size}${params.vertical ? " vertical" : ""}`,
        source_kind: kindLabel,
        gif_fps: fpsForRecent,
        params,
      };
      const updatedRecent = saveRecentConfig(recent);
      setRecentConfigs(updatedRecent);
      setSelectedRecentId(recent.id);

      setStatusLine(`Queued ${job.id} · mode: ${job.mode_used || params.mode} · ${job.status_text}`);
      if (job.state === "succeeded") {
        await openRunFrames(job.id, job.mode_used || params.mode, job);
      } else {
        setWatchedJobId(job.id);
      }
    } catch (reason: unknown) {
      reportError(reason, "Extract enqueue failed");
    } finally {
      setBusy(false);
    }
  };

  const handleLoadRecent = () => {
    const found = recentConfigs.find((item) => item.id === selectedRecentId) || recentConfigs[0];
    if (!found) return;
    const p = found.params;
    setSourceKind(found.source_kind);
    setSourcePath(p.source);
    setOutDir(p.out_dir || "");
    setStartMs(p.range ? p.range.start_ms : null);
    setEndMs(p.range ? p.range.end_ms : null);
    setMode(p.mode);
    setIntervalFrames(p.interval);
    setSceneThreshold(p.scene_threshold);
    setSize(p.size);
    setVertical(p.vertical);
    setBitDepth(p.bit_depth);
    setMaxFramesText(p.max_frames !== null ? String(p.max_frames) : "");
    setContentTier(p.content_tier);
    setCatalog(p.catalog);
    setGifFps(found.gif_fps);
    setStatusLine(`Loaded recent config: ${found.label}`);
  };

  const handleQueueRecent = () => {
    const found = recentConfigs.find((item) => item.id === selectedRecentId) || recentConfigs[0];
    if (!found) return;
    void submitExtract(found.params, found.source_kind, found.gif_fps);
  };

  const handleCancelJob = async (jobId: string) => {
    setError("");
    try {
      const updated = await cancelExtractJob(jobId);
      setServerError(null);
      setQueueJobs((prev) =>
        prev.map((item) =>
          item.id === jobId ? { ...item, state: updated.state, status_text: updated.status_text } : item
        )
      );
      setStatusLine(`Cancel requested for extract job ${jobId} (${updated.state}).`);
    } catch (reason: unknown) {
      reportError(reason, "Cancel failed");
    }
  };

  const toggleFrameSelection = (frameId: string) => {
    setSelectedFrameIds((prev) =>
      prev.includes(frameId) ? prev.filter((id) => id !== frameId) : [...prev, frameId]
    );
  };

  const selectedFrames = useMemo(
    () => galleryFrames.filter((f) => selectedFrameIds.includes(f.id)),
    [galleryFrames, selectedFrameIds]
  );

  const stitchHref = useMemo(
    () => buildStitchHash(activeRunId, selectedFrames),
    [activeRunId, selectedFrames]
  );

  const handleSendToStitcher = () => {
    if (selectedFrames.length === 0) return;
    const target = buildStitchHash(activeRunId, selectedFrames);
    window.location.hash = target;
    setStatusLine(
      `Sent ${selectedFrames.length} ${selectedFrames.length === 1 ? "frame" : "frames"} to Stitch (${target}).`
    );
  };

  const probeStreamSummary = probe ? formatProbeStreamSummary(probe) : "";

  return (
    <div className="grid">
      {serverError && (
        <section className="card grid-wide" role="alert" data-testid="control-server-error">
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.75rem", flexWrap: "wrap" }}>
            <span className="badge badge-error">
              {serverError.kind === "old_server" ? "Control server outdated" : "Control server offline"}
            </span>
            <span className="error" style={{ flex: "1 1 320px" }}>{serverError.message}</span>
            <button type="button" className="quiet sm" onClick={() => void refreshQueue()}>
              Retry
            </button>
          </div>
        </section>
      )}

      {error && (
        <section className="card grid-wide" role="alert">
          <p className="error">{error}</p>
        </section>
      )}

      {/* 1. Source & Player Range */}
      <section className="card grid-wide">
        <h2>
          <span>1. Source &amp; Player Range</span>
          <span className="badge" data-testid="active-mode-badge">{activeModeLabel}</span>
        </h2>

        <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", alignItems: "end" }}>
          <div style={{ display: "flex", gap: "0.4rem" }} role="group" aria-label="Source kind">
            <button
              type="button"
              className={`quiet sm${sourceKind === "video" ? " active" : ""}`}
              aria-pressed={sourceKind === "video"}
              onClick={() => setSourceKind("video")}
            >
              Video file
            </button>
            <button
              type="button"
              className={`quiet sm${sourceKind === "folder" ? " active" : ""}`}
              aria-pressed={sourceKind === "folder"}
              onClick={() => setSourceKind("folder")}
            >
              Episode folder
            </button>
          </div>

          <label style={{ flex: "1 1 320px", display: "flex", flexDirection: "column", gap: "0.2rem" }}>
            <span className="muted">
              {sourceKind === "video" ? "Video path (read-only)" : "Episode folder path (read-only)"}
            </span>
            <input
              aria-label="Source path"
              value={sourcePath}
              onChange={(e) => setSourcePath(e.target.value)}
              placeholder={sourceKind === "video" ? "/path/to/episode.mkv" : "/path/to/episode-folder"}
            />
          </label>

          <button type="button" aria-label="Browse for source" onClick={() => setBrowsing("source")}>
            {sourceKind === "video" ? "Browse for video…" : "Browse for folder…"}
          </button>

          <button
            type="button"
            className="quiet"
            disabled={busy || !sourcePath.trim() || sourceKind === "folder"}
            title={sourceKind === "folder" ? "Probe expects a single video file" : "Probe video stream with ffprobe"}
            onClick={() => void handleProbe()}
          >
            Probe source
          </button>
        </div>

        <div style={{ marginTop: "0.85rem", display: "grid", gap: "0.75rem", gridTemplateColumns: "minmax(260px, 1.2fr) minmax(240px, 1fr)", alignItems: "start" }}>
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
                  if (proxyActive) setPlayError(true);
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
                    setProbe((prev) => ({
                      duration_ms: Math.round(el.duration * 1000),
                      fps: prev?.fps ?? 24,
                      width: el.videoWidth || prev?.width || 1920,
                      height: el.videoHeight || prev?.height || 1080,
                      stream_info: prev?.stream_info,
                    }));
                  }
                }}
                onTimeUpdate={(e) => {
                  if (previewState === "building" || pendingSeekRef.current !== null) return; // window switching
                  setCurrentMs(Math.round(windowStart + e.currentTarget.currentTime * 1000));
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
                    onClick={() => seekToMs(currentMs, true)}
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
                onChange={(e) => seekToMs(Number(e.target.value))}
                style={{ width: "100%", padding: 0 }}
              />
            </div>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem" }}>
            <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap" }}>
              <button
                type="button"
                className="quiet sm"
                disabled={!sourcePath.trim()}
                onClick={() => setStartMs(currentMs)}
              >
                {startMs !== null ? `Start [${formatTimeMs(startMs)}]` : "Set Start [00:00]"}
              </button>
              <button
                type="button"
                className="quiet sm"
                disabled={startMs === null}
                onClick={() => startMs !== null && seekToMs(startMs)}
                aria-label="Go to range start"
              >
                Go
              </button>
              <button
                type="button"
                className="quiet sm"
                disabled={!sourcePath.trim()}
                onClick={() => setEndMs(currentMs)}
              >
                {endMs !== null ? `End [${formatTimeMs(endMs)}]` : "Set End [00:00]"}
              </button>
              <button
                type="button"
                className="quiet sm"
                disabled={endMs === null}
                onClick={() => endMs !== null && seekToMs(endMs)}
                aria-label="Go to range end"
              >
                Go
              </button>
              <button
                type="button"
                className="quiet sm"
                disabled={startMs === null && endMs === null}
                onClick={() => {
                  setStartMs(null);
                  setEndMs(null);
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

            <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
              <button
                type="button"
                className="quiet"
                disabled={busy || !sourcePath.trim() || sourceKind === "folder" || Boolean(outDirError)}
                onClick={() => void handleSnapshot()}
              >
                Snapshot Frame
              </button>
              <button
                type="button"
                disabled={busy || !sourcePath.trim() || Boolean(outDirError) || v0TooLong}
                title={v0TooLong ? "Set a range or Max Frames first (v0 on a source over 2 minutes)" : undefined}
                onClick={() => void submitExtract(buildParams())}
              >
                Extract Range
              </button>
              <button
                type="button"
                className="quiet"
                disabled={busy || !sourcePath.trim() || sourceKind === "folder" || Boolean(outDirError)}
                onClick={() => void handleExportRange("gif")}
              >
                Export Muted GIF
              </button>
              <button
                type="button"
                className="quiet"
                disabled={busy || !sourcePath.trim() || sourceKind === "folder" || Boolean(outDirError)}
                onClick={() => void handleExportRange("mp4")}
              >
                Export Muted MP4
              </button>
            </div>

            {mode === "v0" && (size !== "native" || vertical) && (
              <p className="muted" style={{ fontSize: "0.82rem" }}>
                Note: Extractor v0 always writes native-size frames; switch to Frame Interval or Smart Extract to apply output size or Vertical Output.
              </p>
            )}

            <p className="ok" role="status" aria-live="polite" data-testid="extract-status-line" style={{ fontSize: "0.88rem" }}>
              {statusLine}
            </p>
            {exportWarning && (
              <p className="error" role="alert" data-testid="export-warning" style={{ fontSize: "0.86rem" }}>
                {exportWarning}
              </p>
            )}
          </div>
        </div>
      </section>

      {/* 2. Extraction Settings & Recent Configs */}
      <section className="card grid-wide">
        <h2>
          <span>2. Extraction Settings</span>
          <span className="muted" style={{ fontSize: "0.85rem" }} data-testid="active-mode-line">
            Running mode: <strong>{activeModeLabel}</strong>
          </span>
        </h2>

        {/* Recent Configs */}
        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center", marginBottom: "0.85rem", paddingBottom: "0.75rem", borderBottom: "1px solid var(--line)" }}>
          <label htmlFor="extract-recent" className="muted">Recent configs:</label>
          <select
            id="extract-recent"
            aria-label="Recent extraction configs"
            value={selectedRecentId}
            onChange={(e) => setSelectedRecentId(e.target.value)}
            style={{ flex: "1 1 260px" }}
            disabled={recentConfigs.length === 0}
          >
            {recentConfigs.length === 0 ? (
              <option value="">No recent extraction runs yet</option>
            ) : (
              recentConfigs.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))
            )}
          </select>
          <button type="button" className="quiet sm" disabled={recentConfigs.length === 0} onClick={handleLoadRecent}>
            Load Config
          </button>
          <button type="button" className="quiet sm" disabled={recentConfigs.length === 0 || busy} onClick={handleQueueRecent}>
            Add Recent to Queue
          </button>
        </div>

        {/* Mode Controls: v0 / Frame Interval / Smart Extract */}
        <div style={{ display: "grid", gap: "0.85rem", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))" }}>
          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
            <span className="muted">Extraction Mode</span>
            <select
              aria-label="Extraction Mode"
              value={mode}
              onChange={(e) => setMode(e.target.value as ExtractMode)}
            >
              <option value="v0">Extractor v0 (SBD + hold dedup)</option>
              <option value="interval">Frame Interval (every N frames)</option>
              <option value="mpdecimate">Smart Extract — mpdecimate (De-duplicate)</option>
              <option value="scene">Smart Extract — scene threshold</option>
            </select>
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
            <span className="muted">Frame Interval (1–1000 frames)</span>
            <input
              aria-label="Frame Interval"
              type="number"
              min={1}
              max={1000}
              value={interval}
              onChange={(e) => {
                const v = Math.min(1000, Math.max(1, Number(e.target.value) || 1));
                setIntervalFrames(v);
                setMode("interval");
              }}
            />
          </label>

          <div style={{ display: "flex", flexDirection: "column", gap: "0.3rem" }}>
            <label className="inline-check" style={{ display: "inline-flex", alignItems: "center", gap: "0.45rem" }}>
              <input
                type="checkbox"
                aria-label="Smart Extract (FFmpeg)"
                checked={smartExtractOn}
                onChange={(e) => setMode(e.target.checked ? "mpdecimate" : "v0")}
              />
              <span>Smart Extract (FFmpeg)</span>
            </label>
            <select
              aria-label="Smart Extract method"
              value={smartMethodId}
              onChange={(e) => {
                const picked = SMART_METHODS.find((m) => m.id === e.target.value);
                if (!picked) return;
                setMode(picked.mode);
                if (picked.threshold !== undefined) {
                  setSceneThreshold(picked.threshold);
                }
              }}
            >
              {SMART_METHODS.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </select>
          </div>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
            <span className="muted">Output Size</span>
            <select
              aria-label="Output Size"
              value={size}
              onChange={(e) => setSize(e.target.value as ExtractSize)}
            >
              {EXTRACT_SIZES.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>

          <div style={{ display: "flex", flexDirection: "column", gap: "0.35rem", justifyContent: "center" }}>
            <label style={{ display: "inline-flex", alignItems: "center", gap: "0.45rem" }}>
              <input
                type="checkbox"
                aria-label="Vertical Output"
                checked={vertical}
                onChange={(e) => setVertical(e.target.checked)}
              />
              <span>Vertical Output (swap W×H)</span>
            </label>
            <label style={{ display: "inline-flex", alignItems: "center", gap: "0.45rem" }}>
              <input
                type="checkbox"
                aria-label="Ingest to catalog"
                checked={catalog}
                onChange={(e) => setCatalog(e.target.checked)}
              />
              <span>Ingest kept frames to catalog</span>
            </label>
          </div>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
            <span className="muted">GIF FPS (muted range export)</span>
            <input
              aria-label="GIF FPS"
              type="number"
              min={1}
              max={60}
              value={gifFps}
              onChange={(e) => setGifFps(Math.min(60, Math.max(1, Number(e.target.value) || 24)))}
            />
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
            <span className="muted">Bit Depth</span>
            <select
              aria-label="Bit Depth"
              value={bitDepth}
              onChange={(e) => setBitDepth(Number(e.target.value) === 16 ? 16 : 8)}
            >
              <option value={8}>8-bit PNG</option>
              <option value={16}>16-bit PNG</option>
            </select>
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
            <span className="muted">Content Tier</span>
            <select
              aria-label="Content Tier"
              value={contentTier}
              onChange={(e) => setContentTier(e.target.value as ContentTier)}
            >
              <option value="T0">T0</option>
              <option value="T1">T1</option>
              <option value="T2">T2</option>
            </select>
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
            <span className="muted">Max Frames (optional)</span>
            <input
              aria-label="Max Frames"
              type="number"
              min={1}
              placeholder="Unlimited"
              value={maxFramesText}
              onChange={(e) => setMaxFramesText(e.target.value)}
            />
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem", gridColumn: "1 / -1" }}>
            <span className="muted">
              Output Folder (jobs default to $ROGUE_PLAY_DATA/extract/&lt;stem&gt;/&lt;run-id&gt;; snapshots → {DEFAULT_SNAPSHOT_OUT_DIR}, exports → {DEFAULT_EXPORT_OUT_DIR})
            </span>
            <input
              aria-label="Output folder"
              value={outDir}
              onChange={(e) => setOutDir(e.target.value)}
              placeholder="$ROGUE_PLAY_DATA/extract/<stem>/<run-id>"
            />
            <button type="button" className="quiet sm" style={{ alignSelf: "start" }} aria-label="Browse for output folder"
              onClick={() => setBrowsing("outdir")}>Browse…</button>
            {outDirError && <span className="error" style={{ fontSize: "0.84rem" }}>{outDirError}</span>}
          </label>
        </div>
      </section>
      {browsing && (
        <FileBrowser
          purpose={browsing === "outdir" ? "extract-out" : sourceKind === "video" ? "extract-video" : "extract-folder"}
          mode={browsing === "source" && sourceKind === "video" ? "file" : "folder"}
          kinds={browsing === "source" && sourceKind === "video" ? "video" : "any"}
          title={browsing === "outdir" ? "Choose the output folder" : sourceKind === "video" ? "Choose a video" : "Choose the episode folder"}
          onPick={handleBrowsePick}
          onClose={() => setBrowsing(null)}
        />
      )}

      {/* 3. Extract Queue */}
      <section className="card">
        <h2>
          <span>3. Extract Queue</span>
          <span style={{ display: "inline-flex", gap: "0.4rem", alignItems: "center" }}>
            <span className="badge">{queueJobs.length} runs</span>
            {hasActiveJobs && <span className="badge badge-accent">Polling</span>}
            <button type="button" className="quiet sm" onClick={() => void refreshQueue()}>
              Refresh
            </button>
            <a href="#/jobs" style={{ fontSize: "0.82rem" }}>Job Queue</a>
          </span>
        </h2>

        {queueJobs.length === 0 ? (
          <p className="muted">No extract runs queued yet. Pick a source and click Extract Range.</p>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
            {queueJobs.map((job) => {
              const hasNumericProgress = job.progress !== null;
              const pct = hasNumericProgress ? Math.round((job.progress as number) * 100) : null;
              const barPct = pct !== null ? pct : job.state === "running" || job.state === "cancelling" ? 50 : 0;
              const isActive = !isTerminalJobState(job.state);
              return (
                <article key={job.id} className="card" style={{ marginTop: 0, padding: "0.75rem" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
                    <strong>{stemFromPath(job.payload.source || job.id)}</strong>
                    <span style={{ display: "inline-flex", gap: "0.35rem", alignItems: "center" }}>
                      {job.mode_used && <span className="badge">{job.mode_used}</span>}
                      <span className={jobStateBadge(job.state)}>{job.state}</span>
                    </span>
                  </div>
                  <div style={{ margin: "0.45rem 0 0.25rem", height: "6px", background: "var(--ink)", borderRadius: "999px", overflow: "hidden" }}>
                    <div
                      role="progressbar"
                      aria-label={`Progress for ${job.id}`}
                      aria-valuenow={pct ?? undefined}
                      aria-valuemin={0}
                      aria-valuemax={100}
                      style={{ width: `${barPct}%`, height: "100%", background: "var(--accent)" }}
                    />
                  </div>
                  <p className="muted" style={{ fontSize: "0.84rem", margin: "0.2rem 0 0.45rem" }}>
                    {pct !== null ? `${pct}% · ` : ""}
                    {job.status_text}
                    {job.error && !job.status_text.includes(job.error) ? ` · ${job.error}` : ""}
                  </p>
                  <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap" }}>
                    <button
                      type="button"
                      className="quiet sm"
                      onClick={() => void openRunFrames(job.id, job.mode_used || job.payload.mode, job)}
                    >
                      View Frames
                    </button>
                    {isActive && (
                      <button type="button" className="quiet sm" onClick={() => void handleCancelJob(job.id)}>
                        Cancel
                      </button>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      {/* 4. Kept Frames Gallery & Send to Stitcher */}
      <section className="card">
        <h2>
          <span>4. Kept Frames Gallery</span>
          <span className="badge">{galleryFrames.length} frames</span>
        </h2>

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", flexWrap: "wrap", marginBottom: "0.75rem" }}>
          <span className="muted" style={{ fontSize: "0.86rem" }}>
            {activeRunId ? `Run ${activeRunId}` : activeRunMode === "snapshot" ? "Snapshots" : "No run open"}
            {activeRunMode && activeRunId ? ` (${activeRunMode})` : ""} ·{" "}
            <strong>{selectedFrameIds.length}</strong> of {galleryFrames.length} selected
          </span>
          <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
            <button
              type="button"
              className="quiet sm"
              disabled={galleryFrames.length === 0}
              onClick={() => setSelectedFrameIds(galleryFrames.map((f) => f.id))}
            >
              Select All
            </button>
            <button
              type="button"
              className="quiet sm"
              disabled={selectedFrameIds.length === 0}
              onClick={() => setSelectedFrameIds([])}
            >
              Clear Selection
            </button>
            <button
              type="button"
              className="sm"
              disabled={selectedFrames.length === 0}
              onClick={handleSendToStitcher}
              data-stitch-href={stitchHref}
            >
              Send to stitcher
            </button>
          </div>
        </div>

        {galleryFrames.length === 0 ? (
          <p className="muted">
            No kept frames loaded yet. Run an extraction, take a snapshot, or click View Frames on a completed run.
          </p>
        ) : (
          <div style={{ display: "grid", gap: "0.6rem", gridTemplateColumns: "repeat(auto-fill, minmax(150px, 1fr))" }}>
            {galleryFrames.map((frame) => {
              const checked = selectedFrameIds.includes(frame.id);
              const imgSrc = frameImageUrl(frame);
              return (
                <label
                  key={frame.path || frame.id}
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: "0.3rem",
                    padding: "0.5rem",
                    borderRadius: "var(--radius)",
                    border: `1px solid ${checked ? "var(--accent)" : "var(--line)"}`,
                    background: checked ? "var(--accent-soft)" : "var(--panel-raised)",
                    cursor: "pointer",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.25rem" }}>
                    <input
                      type="checkbox"
                      aria-label={`Select frame ${frame.id}`}
                      checked={checked}
                      onChange={() => toggleFrameSelection(frame.id)}
                    />
                    <span className="badge">{formatTimeMs(frame.t_ms)}</span>
                  </div>
                  {imgSrc ? (
                    <img
                      src={imgSrc}
                      alt={`Frame ${frame.id} at ${formatTimeMs(frame.t_ms)}`}
                      style={{ width: "100%", height: "90px", objectFit: "cover", borderRadius: "4px" }}
                    />
                  ) : (
                    <div
                      style={{
                        height: "72px",
                        display: "flex",
                        flexDirection: "column",
                        alignItems: "center",
                        justifyContent: "center",
                        background: "var(--ink)",
                        borderRadius: "4px",
                        fontSize: "0.8rem",
                        gap: "0.15rem",
                      }}
                      className="muted"
                    >
                      <strong>#{frame.id}</strong>
                      {frame.mode && <span style={{ fontSize: "0.7rem" }}>{frame.mode}</span>}
                    </div>
                  )}
                  <span style={{ fontSize: "0.75rem", wordBreak: "break-all" }} className="muted" title={frame.path}>
                    {frame.path.split(/[\\/]/).pop() || frame.path}
                  </span>
                </label>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
