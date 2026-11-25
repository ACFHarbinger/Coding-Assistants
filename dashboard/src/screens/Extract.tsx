import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  buildStitchHash,
  cancelExtractJob,
  dirnameOf,
  enqueueExportJob,
  snapToFrameMs,
  describeActiveMode,
  enqueueExtractJob,
  exportMediaRange,
  ExtractApiError,
  fetchRunFrames,
  formatTimeMs,
  isTerminalJobState,
  listExtractJobs,
  probeSource,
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
import ExtractSettingsPanel from "../extract/ExtractSettingsPanel";
import { useExtractSettings } from "../extract/galleryActions";
import { deleteRecent, loadRecents, recordRecent, type RecentEntry } from "../extract/recentsStore";
import type { GalleryFrame } from "../extractGalleryApi";
import SourcePicker from "../extract/SourcePicker";
import { PREVIEW_LEAD_MS, usePreviewWindow, useScrubStill } from "../extract/usePreviewWindow";
import VideoTabs from "../extract/VideoTabs";
import CutsTags from "../extract/CutsTags";
import { SKIP_UNIT_MS, type SkipUnit } from "../extract/ExtractPlayer";
import type { PendingExport } from "../extract/ExportPanel";
import { useExtractShortcuts } from "../extract/useExtractShortcuts";
import {
  closeTab, defaultVideoConfig, effectiveRangeMs, LONG_EXPORT_MS, sortTags, upsertTab,
  type Tag, type VideoConfig, type VideoTab,
} from "../extract/extractSession";
import { useFolderVideos } from "../extract/SourcePicker";
import type { TimeFormat } from "../extract/TimeInput";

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

  const [recentConfigs, setRecentConfigs] = useState<RecentExtractConfig[]>(() => loadRecents());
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


  // WP-C: video tabs, cuts/tags, player prefs, remembered folders.
  const [videos, setVideos] = useState<VideoTab[]>(() => {
    if (init.videos.length > 0) return init.videos;
    const id = init.sourceKind === "video" ? init.sourcePath.trim() : "";
    return id ? [{ id, config: defaultVideoConfig({ probe: init.probe, currentMs: init.currentMs, startMs: init.startMs, endMs: init.endMs, cutsMs: init.cutsMs, tags: init.tags, size: init.size, vertical: init.vertical, gifFps: init.gifFps, mode: init.mode, interval: init.interval, sceneThreshold: init.sceneThreshold }) }] : [];
  });
  const [activeVideoId, setActiveVideoId] = useState(
    init.activeVideoId || (init.sourceKind === "video" ? init.sourcePath.trim() : "")
  );
  const [tabMessage, setTabMessage] = useState("");
  const [cutStartMs, setCutStartMs] = useState<number | null>(init.cutStartMs);
  const [cutEndMs, setCutEndMs] = useState<number | null>(init.cutEndMs);
  const [cutsMs, setCutsMs] = useState<[number, number][]>(init.cutsMs);
  const [tags, setTags] = useState<Tag[]>(init.tags);
  const [lastSourceDir, setLastSourceDir] = useState(init.lastSourceDir);
  const [lastOutDir, setLastOutDir] = useState(init.lastOutDir);
  const [skipValue, setSkipValue] = useState(init.skipValue);
  const [skipUnit, setSkipUnit] = useState<SkipUnit>(init.skipUnit);
  const [wheelSeekMs, setWheelSeekMs] = useState(init.wheelSeekMs);
  const [speed, setSpeed] = useState(init.speed);
  const [volume, setVolume] = useState(init.volume);
  const [muted, setMuted] = useState(init.muted);
  const [timeFormat, setTimeFormat] = useState<TimeFormat>(init.timeFormat);
  const [exportSpeed, setExportSpeed] = useState(1);
  const [keepAudio, setKeepAudio] = useState(false);
  const [pendingConfirm, setPendingConfirm] = useState<PendingExport | null>(null);
  const [extractSettings] = useExtractSettings();
  const boxRef = useRef<HTMLDivElement | null>(null);

  const durationMs = probe?.duration_ms ?? 60_000;
  const {
    proxyUrl, previewId, previewState, previewMessage, previewOffsetMs, previewDurationMs, previewProgress,
    playError, setPlayError, playing, setPlaying, videoKey, playbackNote, setPlaybackNote,
    videoRef, pendingSeekRef, playAfterLoadRef,
    proxyActive, windowStart, inWindow, isBuildingFor, startPreview, seekToMs, safePlay, handleWindowEnded,
  } = usePreviewWindow({
    init,
    sourcePath,
    sourceIsVideo: sourceKind === "video",
    durationMs,
    currentMs,
    setCurrentMs,
    onAutoMute: () => setMuted(true),
  });

  const { stillUrl, scrubTo, clearStill } = useScrubStill(sourcePath.trim(), sourceKind === "video");

  const captureConfig = (): VideoConfig => ({
    probe, currentMs, startMs, endMs, cutStartMs, cutEndMs, cutsMs, tags, size, vertical, gifFps, mode,
    interval, sceneThreshold,
  });
  const applyConfig = (c: VideoConfig) => {
    setProbe(c.probe);
    setCurrentMs(c.currentMs);
    setStartMs(c.startMs);
    setEndMs(c.endMs);
    setCutStartMs(c.cutStartMs);
    setCutEndMs(c.cutEndMs);
    setCutsMs(c.cutsMs);
    setTags(c.tags);
    setSize(c.size);
    setVertical(c.vertical);
    setGifFps(c.gifFps);
    setMode(c.mode);
    setIntervalFrames(c.interval);
    setSceneThreshold(c.sceneThreshold);
  };
  // Live tab list: the active tab always reflects the current editor state.
  const liveTabs = activeVideoId ? upsertTab(videos, activeVideoId, captureConfig()) : videos;

  // Mirror all persisted state into the module store (and localStorage).
  // Throttle writes during active playback so 4x/sec timeupdate ticks do not stall the UI thread.
  const lastPersistRef = useRef(0);
  const latestStateRef = useRef<ReturnType<typeof captureState> | null>(null);
  const captureState = () => ({
    videos: liveTabs,
    activeVideoId,
    cutStartMs,
    cutEndMs,
    cutsMs,
    tags,
    lastSourceDir,
    lastOutDir,
    skipValue,
    skipUnit,
    wheelSeekMs,
    speed,
    volume,
    muted,
    timeFormat,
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
  latestStateRef.current = captureState();

  useEffect(() => {
    const snap = latestStateRef.current;
    if (!snap) return;
    if (playing) {
      const now = Date.now();
      if (now - lastPersistRef.current < 2000) return;
      lastPersistRef.current = now;
    } else {
      lastPersistRef.current = Date.now();
    }
    saveExtractState(snap);
  }, [
    playing, sourceKind, sourcePath, outDir, probe, currentMs, startMs, endMs, mode, interval, sceneThreshold, size,
    vertical, bitDepth, maxFramesText, contentTier, catalog, gifFps, queueJobs, galleryFrames,
    selectedFrameIds, activeRunId, activeRunMode, watchedJobId, statusLine, previewId, previewState,
    proxyUrl, previewMessage, previewOffsetMs, previewDurationMs, previewProgress,
    videos, activeVideoId, cutStartMs, cutEndMs, cutsMs, tags, lastSourceDir, lastOutDir, skipValue, skipUnit,
    wheelSeekMs, speed, volume, muted, timeFormat,
  ]);

  useEffect(() => () => {
    if (latestStateRef.current) saveExtractState(latestStateRef.current);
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
      setLastOutDir(picked);
      return;
    }
    if (sourceKind === "video") {
      setLastSourceDir(dirnameOf(picked));
      openVideo(picked);
    } else {
      setSourcePath(picked);
      setLastSourceDir(picked);
      setStatusLine(`Episode folder: ${stemFromPath(picked)}`);
    }
  };

  /** Open a video as a tab (saving the current one first), restore its config and probe + preview it. */
  const openVideo = (path: string, opts: { skipSave?: boolean } = {}) => {
    const id = path.trim();
    if (!id) return;
    setTabMessage("");
    const tabs = opts.skipSave ? videos : liveTabs;
    const existing = tabs.find((t) => t.id === id);
    const cfg = existing?.config ?? defaultVideoConfig({ size, vertical, gifFps, mode, interval, sceneThreshold });
    setVideos(existing ? tabs : [...tabs, { id, config: cfg }]);
    setActiveVideoId(id);
    setSourceKind("video");
    setSourcePath(id);
    applyConfig(cfg);
    clearStill();
    setPlayError(false);
    if (cfg.probe) {
      setProbe(cfg.probe);
      void startPreview(id, Math.max(0, cfg.currentMs - PREVIEW_LEAD_MS));
      scrubTo(cfg.currentMs);
    } else {
      void handleProbe(id, { video: true, atMs: cfg.currentMs });
    }
  };

  const handleCloseTab = (id: string) => {
    const res = closeTab(liveTabs, activeVideoId, id);
    setTabMessage(res.message);
    if (res.refused) return;
    setVideos(res.tabs);
    if (res.activeId !== activeVideoId) {
      const next = res.tabs.find((t) => t.id === res.activeId);
      if (next) {
        // The closed tab must not be re-saved: restore from the surviving list only.
        setActiveVideoId(next.id);
        setSourcePath(next.id);
        applyConfig(next.config);
        clearStill();
        if (next.config.probe) void startPreview(next.id, Math.max(0, next.config.currentMs - PREVIEW_LEAD_MS));
        else void handleProbe(next.id, { video: true, atMs: next.config.currentMs });
      }
    }
  };

  /** Browse opens where the owner last was: seed the browser's per-purpose memory from the persisted dirs. */
  const openBrowser = (target: "source" | "outdir") => {
    const purpose = target === "outdir" ? "extract-out" : sourceKind === "video" ? "extract-video" : "extract-folder";
    const dir = target === "outdir" ? lastOutDir : lastSourceDir;
    try {
      if (dir && !window.sessionStorage.getItem(`rp.filebrowser.${purpose}`)) {
        window.sessionStorage.setItem(`rp.filebrowser.${purpose}`, dir);
      }
    } catch {
      // storage unavailable: the browser falls back to its roots
    }
    setBrowsing(target);
  };

  const handleProbe = async (pathOverride?: string, opts?: { video?: boolean; atMs?: number }) => {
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
      const isVideo = opts?.video ?? sourceKind === "video";
      if (isVideo) {
        const at = opts?.atMs ?? currentMs;
        void startPreview(trimmed, Math.max(0, at - PREVIEW_LEAD_MS));
        scrubTo(at);
        if (!opts && activeVideoId !== trimmed) {
          // A typed path: it becomes (or reuses) its own tab. With another video open, it starts from a clean range.
          const base = liveTabs;
          const known = base.find((t) => t.id === trimmed);
          const fresh = activeVideoId
            ? known?.config ?? defaultVideoConfig({ probe: info, size, vertical, gifFps, mode, interval, sceneThreshold })
            : { ...captureConfig(), probe: info };
          setVideos(known ? base : [...base, { id: trimmed, config: fresh }]);
          setActiveVideoId(trimmed);
          if (activeVideoId) applyConfig({ ...fresh, probe: info });
        }
      }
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
        t_ms: snapToFrameMs(currentMs, probe?.fps),
        size,
        vertical,
        out_dir: outDir.trim() || null,
      });
      setServerError(null);
      setStatusLine(`Snapshot saved: ${snap.output_path}`);
      const snapName = snap.output_path.split(/[\\/]/).pop() || `snap_${Math.round(snap.t_ms)}`;
      const snapFrame: GalleryFrame = {
        id: snapName,
        path: snap.output_path,
        t_ms: snap.t_ms,
        width: snap.width,
        height: snap.height,
        url: snap.url ?? undefined,
        thumb_url: snap.thumb_url ?? null,
      };
      // Standalone snapshots are not backed by a jobs.sqlite3 extract run; clear activeRunId
      // if no extract run is open so Send to stitcher uses direct paths cleanly.
      if (!activeRunId) {
        setActiveRunMode("snapshot");
      }
      setGalleryFrames((prev) => [snapFrame, ...prev.filter((item) => item.path !== snap.output_path)]);
      const snapRecents = recordRecent({
        params: { ...buildParams(), range: null }, runKind: "snapshot", sourceKind, gifFps, tMs: snap.t_ms,
      });
      setRecentConfigs(snapRecents);
    } catch (reason: unknown) {
      reportError(reason, "Snapshot failed");
    } finally {
      setBusy(false);
    }
  };

  const handleExportRange = async (format: ExportFormat, confirmed = false) => {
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
    const coveredMs = effectiveRangeMs(startMs, endMs, durationMs, cutsMs);
    if (!confirmed && coveredMs > LONG_EXPORT_MS) {
      setPendingConfirm(format);
      return;
    }
    setPendingConfirm(null);
    setError("");
    setExportWarning("");
    const effectiveFps = Math.min(60, Math.min(extractSettings.fpsClamp, Math.max(1, Math.round(gifFps))));
    const useAsyncExport =
      cutsMs.length > 0 ||
      exportSpeed !== 1 ||
      (format === "mp4" && keepAudio) ||
      (format === "gif" && extractSettings.gifColors !== 256);
    setBusy(true);
    try {
      if (useAsyncExport) {
        const job = await enqueueExportJob({
          source: trimmed, start_ms: s, end_ms: e, format, fps: effectiveFps, size, vertical,
          out_dir: outDir.trim() || null,
          ...(cutsMs.length > 0 ? { cuts_ms: cutsMs } : {}),
          ...(exportSpeed !== 1 ? { speed: exportSpeed } : {}),
          ...(format === "mp4" && keepAudio ? { audio: true } : {}),
          ...(format === "gif" && extractSettings.gifColors !== 256 ? { colors: extractSettings.gifColors } : {}),
        });
        setServerError(null);
        setQueueJobs((prev) => [job, ...prev.filter((item) => item.id !== job.id)]);
        setRecentConfigs(
          recordRecent({ params: { ...buildParams(), range: { start_ms: s, end_ms: e } }, runKind: format, sourceKind, gifFps: effectiveFps })
        );
        const cutNote = cutsMs.length > 0 ? ` without ${cutsMs.length} ${cutsMs.length === 1 ? "cut" : "cuts"}` : "";
        setStatusLine(`Queued ${format.toUpperCase()} export ${job.id}${cutNote} (${job.status_text}).`);
        return;
      }
      const res = await exportMediaRange({
        source: trimmed,
        start_ms: s,
        end_ms: e,
        format,
        fps: effectiveFps,
        size,
        vertical,
        out_dir: outDir.trim() || null,
      });
      setServerError(null);
      const sizeNote = typeof res.size_bytes === "number" ? ` (${formatBytes(res.size_bytes)})` : "";
      const capNote = res.width_cap ? ` · width capped at ${res.width_cap}px (pick a larger Output Size to keep more)` : "";
      setStatusLine(`Muted ${format.toUpperCase()} exported: ${res.output_path}${sizeNote}${capNote}`);
      setExportWarning(res.warning ?? "");
      setRecentConfigs(
        recordRecent({ params: { ...buildParams(), range: { start_ms: s, end_ms: e } }, runKind: format, sourceKind, gifFps })
      );
      const exportFrame: GalleryFrame = {
        id: res.output_path, path: res.output_path, t_ms: s, size: res.size_bytes, kind: format === "gif" ? "gif" : "video",
      };
      setGalleryFrames((prev) => [exportFrame, ...prev.filter((item) => item.path !== res.output_path)]);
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

      const updatedRecent = recordRecent({ params, runKind: "extract", sourceKind: kindLabel, gifFps: fpsForRecent });
      setRecentConfigs(updatedRecent);
      setSelectedRecentId(updatedRecent[0]?.id ?? "");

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
    if (p.range) seekToMs(p.range.start_ms);
    setStatusLine(`Loaded recent config: ${found.label}`);
  };

  const handleQueueRecent = () => {
    const found = recentConfigs.find((item) => item.id === selectedRecentId) || recentConfigs[0];
    if (!found) return;
    void submitExtract(found.params, found.source_kind, found.gif_fps);
  };

  const handleDeleteRecent = (id: string) => {
    const next = deleteRecent(id);
    setRecentConfigs(next);
    setSelectedRecentId((cur) => (cur === id ? next[0]?.id ?? "" : cur));
  };

  const handleQueueMany = (entries: RecentEntry[]) => {
    for (const entry of entries) void submitExtract(entry.params, entry.source_kind, entry.gif_fps);
  };

  const handleLoadJobConfig = (p: Partial<ExtractJobParams>) => {
    if (p.source !== undefined) setSourcePath(p.source);
    if (p.out_dir !== undefined) setOutDir(p.out_dir || "");
    setStartMs(p.range ? p.range.start_ms : null);
    setEndMs(p.range ? p.range.end_ms : null);
    if (p.mode) setMode(p.mode);
    if (p.interval !== undefined) setIntervalFrames(p.interval);
    if (p.scene_threshold !== undefined) setSceneThreshold(p.scene_threshold);
    if (p.size) setSize(p.size);
    if (p.vertical !== undefined) setVertical(p.vertical);
    if (p.bit_depth) setBitDepth(p.bit_depth);
    setMaxFramesText(p.max_frames != null ? String(p.max_frames) : "");
    if (p.content_tier) setContentTier(p.content_tier);
    if (p.catalog !== undefined) setCatalog(p.catalog);
    if (p.range) seekToMs(p.range.start_ms);
    setStatusLine("Loaded the job's config into the controls.");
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

  const clampMs = (ms: number) => Math.max(0, Math.min(durationMs, Math.round(ms)));
  /** User-driven seek: instant inside the ready proxy window; server still covers out-of-window waits. */
  const seek = (ms: number, play = false) => {
    const target = clampMs(ms);
    const readyInWin = proxyActive && previewState === "ready" && inWindow(target);
    seekToMs(target, play);
    if (!play && sourceKind === "video" && !readyInWin) scrubTo(target);
  };
  const seekBy = (deltaMs: number) => seek(currentMs + deltaMs);
  const stepFrame = (dir: -1 | 1) => {
    const el = videoRef.current;
    if (el && !el.paused) {
      el.pause();
      setPlaying(false);
    }
    const fps = probe?.fps && probe.fps > 0 ? probe.fps : 25;
    const idx = Math.round((currentMs / 1000) * fps) + dir;
    seek(Math.round((Math.max(0, idx) / fps) * 1000));
  };
  const skipMs = Math.max(1, skipValue) * SKIP_UNIT_MS[skipUnit];
  const togglePlay = () => {
    const src = sourcePath.trim();
    if (!src || sourceKind !== "video") return;
    setPlaybackNote("");
    const el = videoRef.current;
    if (!el || !proxyActive || previewState !== "ready" || !inWindow(currentMs)) {
      pendingSeekRef.current = currentMs;
      if (isBuildingFor(src, currentMs)) {
        // Window is already building: toggle whether to auto-play once ready instead of spawning a duplicate encode.
        playAfterLoadRef.current = !playAfterLoadRef.current;
        return;
      }
      playAfterLoadRef.current = true;
      void startPreview(src, Math.max(0, currentMs - PREVIEW_LEAD_MS));
      return;
    }
    if (el.paused) {
      // If parked at the very end of the loaded window, restart cleanly from 0 or load the next window.
      if (el.ended) {
        if (previewOffsetMs + previewDurationMs < durationMs - 500) {
          handleWindowEnded();
          return;
        }
        el.currentTime = 0;
      }
      safePlay(el);
    } else {
      el.pause?.();
      setPlaying(false);
    }
  };
  const toggleFullscreen = () => {
    try {
      if (document.fullscreenElement) void document.exitFullscreen?.();
      else void boxRef.current?.requestFullscreen?.();
    } catch {
      // fullscreen unsupported in this webview
    }
  };
  const addTagHere = () =>
    setTags((prev) => sortTags([...prev, { label: `Tag ${prev.length + 1}`, t_ms: Math.round(currentMs) }]));
  const addCutFromDraft = () => {
    const a = cutStartMs ?? startMs;
    const b = cutEndMs ?? endMs;
    if (a === null || b === null || a >= b) return;
    setCutsMs((prev) => [...prev, [a, b] as [number, number]].sort((x, y) => x[0] - y[0]));
    setCutStartMs(null);
    setCutEndMs(null);
  };
  const exportSpanMs = effectiveRangeMs(startMs, endMs, durationMs, cutsMs);
  const extractSpanMs = effectiveRangeMs(startMs, endMs, durationMs, []);
  const hasRange = startMs !== null || endMs !== null;
  const requestExtract = (confirmed = false) => {
    if (v0TooLong) return;
    if (!confirmed && extractSpanMs > LONG_EXPORT_MS && parsedMaxFrames === null) {
      setPendingConfirm("extract");
      return;
    }
    setPendingConfirm(null);
    void submitExtract(buildParams());
  };
  const confirmPending = () => {
    const kind = pendingConfirm;
    setPendingConfirm(null);
    if (kind === "extract") requestExtract(true);
    else if (kind) void handleExportRange(kind, true);
  };

  useExtractShortcuts(
    {
      togglePlay,
      seekBack: () => seekBy(-skipMs),
      seekForward: () => seekBy(skipMs),
      frameBack: () => stepFrame(-1),
      frameForward: () => stepFrame(1),
      setStart: () => setStartMs(Math.round(currentMs)),
      setEnd: () => setEndMs(Math.round(currentMs)),
      snapshot: () => void handleSnapshot(),
      extract: () => requestExtract(),
      toggleMute: () => setMuted((m) => !m),
      fullscreen: toggleFullscreen,
      goStart: () => seek(startMs ?? 0),
      goEnd: () => seek(endMs ?? durationMs),
      addTag: addTagHere,
      addCut: addCutFromDraft,
      speedDown: () => setSpeed((v) => Math.max(0.25, v / 2)),
      speedUp: () => setSpeed((v) => Math.min(4, v * 2)),
    },
    !browsing && !busy
  );

  // After an app restart the saved video has a probe but no proxy window: rebuild it in the background.
  useEffect(() => {
    const src = sourcePath.trim();
    if (src && sourceKind === "video" && probe && previewState === "idle" && !proxyUrl) {
      void startPreview(src, Math.max(0, currentMs - PREVIEW_LEAD_MS));
      scrubTo(currentMs);
    }
    // Mount only: later state changes request their own windows.
  }, []);

  const folder = useFolderVideos(sourcePath, sourceKind === "folder");
  const extractedPaths = useMemo(() => {
    const done = new Set<string>();
    for (const job of queueJobs) {
      if (job.state !== "succeeded" || job.payload.action === "export") continue;
      const src = job.payload.source;
      if (typeof src === "string") done.add(src);
    }
    return done;
  }, [queueJobs]);
  const folderExtracted = useMemo(() => {
    const set = new Set<string>();
    for (const v of folder.videos) {
      if (extractedPaths.has(v.path) || extractedPaths.has(sourcePath.trim())) set.add(v.path);
    }
    return set;
  }, [folder.videos, extractedPaths, sourcePath]);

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
          onBrowse={() => openBrowser("source")}
          onProbe={() => void handleProbe()}
          folder={folder}
          extractedPaths={folderExtracted}
          activeVideo={activeVideoId}
          onPickVideo={(path) => openVideo(path)}
        />

        <VideoTabs
          tabs={liveTabs}
          activeId={activeVideoId}
          message={tabMessage}
          onSelect={(id) => id !== activeVideoId && openVideo(id)}
          onClose={handleCloseTab}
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
            playing={playing}
            videoKey={videoKey}
            playbackNote={playbackNote}
            videoRef={videoRef}
            pendingSeekRef={pendingSeekRef}
            playAfterLoadRef={playAfterLoadRef}
            inWindow={inWindow}
            onPlayError={() => setPlayError(true)}
            onPlayingChange={setPlaying}
            onWindowEnded={handleWindowEnded}
            onSafePlay={(el) => safePlay(el)}
            onClearStill={clearStill}
            onNativeMetadata={handleNativeMetadata}
            onCurrentMsChange={setCurrentMs}
            onSeek={seek}
            boxRef={boxRef}
            fps={probe?.fps ?? null}
            timeFormat={timeFormat}
            speed={speed}
            volume={volume}
            muted={muted}
            skipValue={skipValue}
            skipUnit={skipUnit}
            wheelSeekMs={wheelSeekMs}
            stillUrl={stillUrl}
            tags={tags}
            onTimeFormatChange={setTimeFormat}
            onWheelSeekChange={setWheelSeekMs}
            onSpeedChange={setSpeed}
            onVolumeChange={setVolume}
            onMutedChange={setMuted}
            onSkipChange={(v, u) => {
              setSkipValue(v);
              setSkipUnit(u);
            }}
            onTogglePlay={togglePlay}
            onFullscreen={toggleFullscreen}
            onSeekBy={seekBy}
            onStepFrame={stepFrame}
            onScrub={scrubTo}
            onAddTag={addTagHere}
            onSetStart={() => setStartMs(Math.round(currentMs))}
            onSetEnd={() => setEndMs(Math.round(currentMs))}
            onExtractRange={() => requestExtract()}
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
              onSeek={seek}
              timeFormat={timeFormat}
            />
            <CutsTags
              disabled={!sourcePath.trim() || sourceKind === "folder"}
              currentMs={currentMs}
              durationMs={durationMs}
              format={timeFormat}
              cutStartMs={cutStartMs}
              cutEndMs={cutEndMs}
              cutsMs={cutsMs}
              tags={tags}
              onCutDraftChange={(a, b) => {
                setCutStartMs(a);
                setCutEndMs(b);
              }}
              onCutsChange={setCutsMs}
              onTagsChange={setTags}
              onSeek={seek}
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
              onExtractRange={() => requestExtract()}
              onExport={(format) => void handleExportRange(format)}
              exportMs={exportSpanMs}
              extractMs={extractSpanMs}
              hasRange={hasRange}
              cutsCount={cutsMs.length}
              pending={pendingConfirm}
              onConfirmPending={confirmPending}
              onCancelPending={() => setPendingConfirm(null)}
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
          onDelete={handleDeleteRecent}
          onQueueMany={handleQueueMany}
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
          exportSpeed={exportSpeed}
          keepAudio={keepAudio}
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
          onExportSpeedChange={setExportSpeed}
          onKeepAudioChange={setKeepAudio}
          onOutDirChange={setOutDir}
          onBrowseOutDir={() => openBrowser("outdir")}
        />
      </section>

      <section className="card grid-wide">
        <ExtractSettingsPanel
          onBrowseOutDir={() => openBrowser("outdir")}
          onChange={(st) => {
            if (!outDir.trim() && st.defaultOutDir) setOutDir(st.defaultOutDir);
            if (st.seekStepMs >= 1000 && st.seekStepMs % 1000 === 0) {
              setSkipValue(st.seekStepMs / 1000);
              setSkipUnit("s");
            } else {
              setSkipValue(st.seekStepMs);
              setSkipUnit("ms");
            }
          }}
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
        onSubmitParams={(params, kind, fps) => void submitExtract(params, kind, fps)}
        onLoadConfig={handleLoadJobConfig}
        currentParams={() => (sourcePath.trim() ? buildParams() : null)}
        sourceKind={sourceKind}
        gifFps={gifFps}
        busy={busy}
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
        onSeek={seekToMs}
        onFramesRemoved={(paths) => {
          setGalleryFrames((prev) => prev.filter((f) => !paths.includes(f.path)));
          setSelectedFrameIds((prev) => prev.filter((id) => !galleryFrames.some((f) => f.id === id && paths.includes(f.path))));
        }}
        onLoadFrames={(frames, dir) => {
          setGalleryFrames(frames);
          setSelectedFrameIds([]);
          setActiveRunId(null);
          setActiveRunMode("outputs");
          setStatusLine(`Loaded ${frames.length} files from ${dir}.`);
        }}
        outputDirs={outDir.trim().startsWith("/") ? [{ label: "Load Current Output Folder", path: outDir.trim() }] : []}
      />
    </div>
  );
}
