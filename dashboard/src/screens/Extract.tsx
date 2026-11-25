import { useCallback, useEffect, useMemo, useState } from "react";
import {
  buildStitchHash,
  cancelExtractJob,
  describeActiveMode,
  enqueueExtractJob,
  exportMediaRange,
  ExtractApiError,
  fetchRunFrames,
  formatTimeMs,
  isTerminalJobState,
  listExtractJobs,
  loadRecentConfigs,
  probeSource,
  saveRecentConfig,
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
import { loadExtractState, saveExtractState } from "../extractStore";
import ExtractOptions from "../extract/ExtractOptions";
import ExtractPlayer, { RangeControls } from "../extract/ExtractPlayer";
import ExportPanel from "../extract/ExportPanel";
import Gallery from "../extract/Gallery";
import Queue from "../extract/Queue";
import Recents from "../extract/Recents";
import SourcePicker from "../extract/SourcePicker";
import { PREVIEW_LEAD_MS, usePreviewWindow } from "../extract/usePreviewWindow";

const POLL_INTERVAL_MS = 1500;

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


  const durationMs = probe?.duration_ms ?? 60_000;
  const {
    proxyUrl, previewId, previewState, previewMessage, previewOffsetMs, previewDurationMs, previewProgress,
    playError, setPlayError, videoRef, pendingSeekRef, playAfterLoadRef,
    proxyActive, windowStart, inWindow, startPreview, seekToMs,
  } = usePreviewWindow({
    init,
    sourcePath,
    sourceIsVideo: sourceKind === "video",
    durationMs,
    setCurrentMs,
  });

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

  const handleNativeMetadata = (el: HTMLVideoElement) => {
    setProbe((prev) => ({
      duration_ms: Math.round(el.duration * 1000),
      fps: prev?.fps ?? 24,
      width: el.videoWidth || prev?.width || 1920,
      height: el.videoHeight || prev?.height || 1080,
      stream_info: prev?.stream_info,
    }));
  };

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

        <SourcePicker
          sourceKind={sourceKind}
          sourcePath={sourcePath}
          busy={busy}
          onKindChange={setSourceKind}
          onPathChange={setSourcePath}
          onBrowse={() => setBrowsing("source")}
          onProbe={() => void handleProbe()}
        />

        <div style={{ marginTop: "0.85rem", display: "grid", gap: "0.75rem", gridTemplateColumns: "minmax(260px, 1.2fr) minmax(240px, 1fr)", alignItems: "start" }}>
          <ExtractPlayer
            sourcePath={sourcePath}
            probe={probe}
            currentMs={currentMs}
            durationMs={durationMs}
            proxyUrl={proxyUrl}
            proxyActive={proxyActive}
            previewState={previewState}
            previewMessage={previewMessage}
            previewProgress={previewProgress}
            previewOffsetMs={previewOffsetMs}
            previewDurationMs={previewDurationMs}
            windowStart={windowStart}
            playError={playError}
            videoRef={videoRef}
            pendingSeekRef={pendingSeekRef}
            playAfterLoadRef={playAfterLoadRef}
            inWindow={inWindow}
            onPlayError={() => setPlayError(true)}
            onNativeMetadata={handleNativeMetadata}
            onCurrentMsChange={setCurrentMs}
            onSeek={seekToMs}
          />

          <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem" }}>
            <RangeControls
              sourcePath={sourcePath}
              currentMs={currentMs}
              durationMs={durationMs}
              startMs={startMs}
              endMs={endMs}
              v0Unbounded={v0Unbounded}
              v0TooLong={v0TooLong}
              onStartChange={setStartMs}
              onEndChange={setEndMs}
              onSeek={seekToMs}
            />
            <ExportPanel
              busy={busy}
              sourcePath={sourcePath}
              sourceKind={sourceKind}
              outDirError={outDirError}
              v0TooLong={v0TooLong}
              mode={mode}
              size={size}
              vertical={vertical}
              statusLine={statusLine}
              exportWarning={exportWarning}
              onSnapshot={() => void handleSnapshot()}
              onExtractRange={() => void submitExtract(buildParams())}
              onExport={(format) => void handleExportRange(format)}
            />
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

        <Recents
          recentConfigs={recentConfigs}
          selectedRecentId={selectedRecentId}
          busy={busy}
          onSelect={setSelectedRecentId}
          onLoad={handleLoadRecent}
          onQueue={handleQueueRecent}
        />

        <ExtractOptions
          mode={mode}
          interval={interval}
          sceneThreshold={sceneThreshold}
          size={size}
          vertical={vertical}
          bitDepth={bitDepth}
          maxFramesText={maxFramesText}
          contentTier={contentTier}
          catalog={catalog}
          gifFps={gifFps}
          outDir={outDir}
          outDirError={outDirError}
          onModeChange={setMode}
          onIntervalChange={setIntervalFrames}
          onSceneThresholdChange={setSceneThreshold}
          onSizeChange={setSize}
          onVerticalChange={setVertical}
          onBitDepthChange={setBitDepth}
          onMaxFramesTextChange={setMaxFramesText}
          onContentTierChange={setContentTier}
          onCatalogChange={setCatalog}
          onGifFpsChange={setGifFps}
          onOutDirChange={setOutDir}
          onBrowseOutDir={() => setBrowsing("outdir")}
        />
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

      <Queue
        queueJobs={queueJobs}
        hasActiveJobs={hasActiveJobs}
        onRefresh={() => void refreshQueue()}
        onViewFrames={(jobId, fallbackMode, known) => void openRunFrames(jobId, fallbackMode, known)}
        onCancel={(jobId) => void handleCancelJob(jobId)}
      />

      <Gallery
        galleryFrames={galleryFrames}
        selectedFrameIds={selectedFrameIds}
        selectedFrames={selectedFrames}
        activeRunId={activeRunId}
        activeRunMode={activeRunMode}
        stitchHref={stitchHref}
        onSelectionChange={setSelectedFrameIds}
        onToggle={toggleFrameSelection}
        onSendToStitcher={handleSendToStitcher}
      />
    </div>
  );
}
