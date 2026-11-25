import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  buildStitchHash,
  cancelExtractJob,
  describeActiveMode,
  enqueueExtractJob,
  exportMediaRange,
  EXTRACT_SIZES,
  fetchRunFrames,
  formatTimeMs,
  frameImageUrl,
  listExtractJobs,
  loadRecentConfigs,
  probeSource,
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
  type SceneThreshold,
} from "../extractApi";

function jobStateBadge(state: string): string {
  const s = state.toLowerCase();
  if (s === "succeeded") return "badge badge-ok";
  if (s === "failed" || s === "cancelled" || s === "interrupted") return "badge badge-error";
  if (s === "running") return "badge badge-accent";
  return "badge badge-warn";
}

function smartMethodIdFor(mode: ExtractMode, threshold: SceneThreshold): string {
  if (mode === "scene") return `scene:${threshold}`;
  return "mpdecimate";
}

export function Extract() {
  const [sourceKind, setSourceKind] = useState<"video" | "folder">("video");
  const [sourcePath, setSourcePath] = useState("");
  const [outDir, setOutDir] = useState("");
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [probe, setProbe] = useState<ProbeResult | null>(null);
  const [currentMs, setCurrentMs] = useState(0);
  const [startMs, setStartMs] = useState<number | null>(null);
  const [endMs, setEndMs] = useState<number | null>(null);

  const [mode, setMode] = useState<ExtractMode>("v0");
  const [interval, setIntervalFrames] = useState(1);
  const [sceneThreshold, setSceneThreshold] = useState<SceneThreshold>(0.2);
  const [size, setSize] = useState<ExtractSize>("native");
  const [vertical, setVertical] = useState(false);
  const [bitDepth, setBitDepth] = useState<BitDepth>(8);
  const [maxFramesText, setMaxFramesText] = useState("");
  const [contentTier, setContentTier] = useState<ContentTier>("T0");
  const [catalog, setCatalog] = useState(true);
  const [gifFps, setGifFps] = useState(24);

  const [recentConfigs, setRecentConfigs] = useState<RecentExtractConfig[]>(() => loadRecentConfigs());
  const [selectedRecentId, setSelectedRecentId] = useState("");
  const [queueJobs, setQueueJobs] = useState<ExtractQueueJob[]>([]);
  const [stubNotice, setStubNotice] = useState(false);
  const [busy, setBusy] = useState(false);
  const [statusLine, setStatusLine] = useState("Pick a local video file or episode folder to begin.");
  const [error, setError] = useState("");

  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [galleryFrames, setGalleryFrames] = useState<ExtractedFrame[]>([]);
  const [selectedFrameIds, setSelectedFrameIds] = useState<string[]>([]);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const previewUrlRef = useRef<string | null>(null);

  useEffect(() => {
    return () => {
      if (previewUrlRef.current && previewUrlRef.current.startsWith("blob:")) {
        URL.revokeObjectURL(previewUrlRef.current);
      }
    };
  }, []);

  const refreshQueue = useCallback(async () => {
    const res = await listExtractJobs();
    if (res.stubbed) {
      setStubNotice(true);
      return;
    }
    setQueueJobs((prev) => {
      const localStubs = prev.filter((item) => item.stubbed);
      return [...res.jobs, ...localStubs];
    });
  }, []);

  useEffect(() => {
    void refreshQueue();
  }, [refreshQueue]);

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

  const buildParams = useCallback((): ExtractJobParams => {
    const hasRange = startMs !== null || endMs !== null;
    const effectiveStart = startMs ?? 0;
    const effectiveEnd = endMs ?? durationMs;
    const range = hasRange
      ? { start_ms: Math.min(effectiveStart, effectiveEnd), end_ms: Math.max(effectiveStart, effectiveEnd) }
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
  }, [sourcePath, outDir, startMs, endMs, durationMs, mode, interval, sceneThreshold, size, vertical, bitDepth, parsedMaxFrames, contentTier, catalog]);

  const handleLocalFilePick = (file: File | null) => {
    if (!file) return;
    if (previewUrlRef.current && previewUrlRef.current.startsWith("blob:")) {
      URL.revokeObjectURL(previewUrlRef.current);
    }
    const url = typeof URL.createObjectURL === "function" ? URL.createObjectURL(file) : null;
    previewUrlRef.current = url;
    setPreviewUrl(url);
    if (!sourcePath.trim()) {
      const candidate = (file as File & { path?: string }).path || file.name;
      setSourcePath(candidate);
    }
    setSourceKind("video");
    setStatusLine(`Loaded local preview for ${file.name}.`);
  };

  const seekToMs = (ms: number) => {
    const clamped = Math.max(0, Math.min(durationMs, Math.round(ms)));
    setCurrentMs(clamped);
    if (videoRef.current && Number.isFinite(clamped)) {
      videoRef.current.currentTime = clamped / 1000;
    }
  };

  const handleProbe = async () => {
    const trimmed = sourcePath.trim();
    if (!trimmed) {
      setError("Enter a video file or episode folder path first.");
      return;
    }
    setError("");
    setBusy(true);
    try {
      const info = await probeSource(trimmed);
      setProbe(info);
      if (info.stubbed) setStubNotice(true);
      setStatusLine(
        `Probed ${stemFromPath(trimmed)}: ${formatTimeMs(info.duration_ms)} · ${info.width}×${info.height} @ ${info.fps} fps`
      );
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Probe failed");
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
      if (snap.stubbed) setStubNotice(true);
      setStatusLine(`Snapshot saved: ${snap.path}`);
      const snapId = `snap_${Math.round(snap.t_ms)}`;
      const snapFrame: ExtractedFrame = { id: snapId, path: snap.path, t_ms: snap.t_ms };
      if (!activeRunId) setActiveRunId(`snap-${stemFromPath(trimmed)}`);
      setGalleryFrames((prev) => [snapFrame, ...prev.filter((item) => item.path !== snap.path)]);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Snapshot failed");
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
      if (res.stubbed) setStubNotice(true);
      setStatusLine(`Muted ${format.toUpperCase()} exported: ${res.path}`);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : `Export ${format.toUpperCase()} failed`);
    } finally {
      setBusy(false);
    }
  };

  const openRunFrames = useCallback(async (job: ExtractQueueJob) => {
    setActiveRunId(job.id);
    setSelectedFrameIds([]);
    const res = await fetchRunFrames(job.id, job.frames);
    if (res.stubbed) setStubNotice(true);
    setGalleryFrames(res.frames);
    setStatusLine(
      `Showing ${res.frames.length} kept ${res.frames.length === 1 ? "frame" : "frames"} for run ${job.id} (${job.mode_used || job.payload.mode || "v0"}).`
    );
  }, []);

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
      if (job.stubbed) setStubNotice(true);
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

      setStatusLine(
        `Queued ${job.id} · mode: ${job.mode_used || params.mode} · ${job.status_text}`
      );
      if (job.state === "succeeded") {
        await openRunFrames(job);
      }
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Extract enqueue failed");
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
      const res = await cancelExtractJob(jobId);
      if (res.stubbed) setStubNotice(true);
      setQueueJobs((prev) =>
        prev.map((item) =>
          item.id === jobId ? { ...item, state: "cancelled", status_text: "Cancelled" } : item
        )
      );
      setStatusLine(`Cancelled extract job ${jobId}.`);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Cancel failed");
    }
  };

  const toggleFrameSelection = (frameId: string) => {
    setSelectedFrameIds((prev) =>
      prev.includes(frameId) ? prev.filter((id) => id !== frameId) : [...prev, frameId]
    );
  };

  const stitchHref = useMemo(
    () => (activeRunId ? buildStitchHash(activeRunId, selectedFrameIds) : "#/stitch"),
    [activeRunId, selectedFrameIds]
  );

  const handleSendToStitcher = () => {
    if (!activeRunId || selectedFrameIds.length === 0) return;
    const target = buildStitchHash(activeRunId, selectedFrameIds);
    window.location.hash = target;
    setStatusLine(`Sent ${selectedFrameIds.length} frames from ${activeRunId} to Stitch.`);
  };

  return (
    <div className="grid">
      {stubNotice && (
        <section className="card grid-wide" role="status" aria-live="polite">
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.75rem", flexWrap: "wrap" }}>
            <span className="badge badge-warn">Contract stub active</span>
            <span className="muted">
              Control routes for <code>/extract/*</code> and <code>extract</code> jobs are not wired yet (#202); requests fall back to deterministic local stub responses.
            </span>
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
            <span className="muted">{sourceKind === "video" ? "Video path (read-only)" : "Episode folder path (read-only)"}</span>
            <input
              aria-label="Source path"
              value={sourcePath}
              onChange={(e) => setSourcePath(e.target.value)}
              placeholder={sourceKind === "video" ? "/path/to/episode.mkv" : "/path/to/episode-folder"}
            />
          </label>

          {sourceKind === "video" && (
            <label style={{ display: "flex", flexDirection: "column", gap: "0.2rem" }}>
              <span className="muted">Local preview file</span>
              <input
                type="file"
                aria-label="Pick local video file"
                accept="video/*"
                onChange={(e) => handleLocalFilePick(e.target.files?.[0] ?? null)}
              />
            </label>
          )}

          <button type="button" className="quiet" disabled={busy || !sourcePath.trim()} onClick={() => void handleProbe()}>
            Probe source
          </button>
        </div>

        <div style={{ marginTop: "0.85rem", display: "grid", gap: "0.75rem", gridTemplateColumns: "minmax(260px, 1.2fr) minmax(240px, 1fr)", alignItems: "start" }}>
          <div style={{ background: "var(--ink)", border: "1px solid var(--line)", borderRadius: "var(--radius)", padding: "0.65rem" }}>
            {previewUrl ? (
              <video
                ref={videoRef}
                src={previewUrl}
                controls
                muted
                style={{ width: "100%", maxHeight: "280px", background: "#000", borderRadius: "var(--radius)" }}
                onLoadedMetadata={(e) => {
                  const el = e.currentTarget;
                  if (Number.isFinite(el.duration) && el.duration > 0) {
                    setProbe((prev) => ({
                      duration_ms: Math.round(el.duration * 1000),
                      fps: prev?.fps ?? 24,
                      width: el.videoWidth || prev?.width || 1920,
                      height: el.videoHeight || prev?.height || 1080,
                      stream_info: prev?.stream_info,
                    }));
                  }
                }}
                onTimeUpdate={(e) => setCurrentMs(Math.round(e.currentTarget.currentTime * 1000))}
              />
            ) : (
              <div style={{ minHeight: "140px", display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center", gap: "0.35rem", padding: "1rem", textAlign: "center" }}>
                <strong>{sourcePath.trim() ? stemFromPath(sourcePath) : "No video loaded"}</strong>
                <span className="muted">
                  {probe
                    ? `${probe.width}×${probe.height} · ${probe.fps} fps · ${formatTimeMs(probe.duration_ms)}`
                    : "Enter a local path and click Probe source, or pick a local video for in-browser playback."}
                </span>
                {probe?.stream_info && <span className="muted" style={{ fontSize: "0.8rem" }}>{probe.stream_info}</span>}
              </div>
            )}

            <div style={{ marginTop: "0.6rem", display: "flex", flexDirection: "column", gap: "0.35rem" }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.84rem" }}>
                <span>Position: <strong>{formatTimeMs(currentMs)}</strong></span>
                <span className="muted">Duration: {formatTimeMs(durationMs)}</span>
              </div>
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

            <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
              <button
                type="button"
                className="quiet"
                disabled={busy || !sourcePath.trim() || Boolean(outDirError)}
                onClick={() => void handleSnapshot()}
              >
                Snapshot Frame
              </button>
              <button
                type="button"
                disabled={busy || !sourcePath.trim() || Boolean(outDirError)}
                onClick={() => void submitExtract(buildParams())}
              >
                Extract Range
              </button>
              <button
                type="button"
                className="quiet"
                disabled={busy || !sourcePath.trim() || Boolean(outDirError)}
                onClick={() => void handleExportRange("gif")}
              >
                Export Muted GIF
              </button>
              <button
                type="button"
                className="quiet"
                disabled={busy || !sourcePath.trim() || Boolean(outDirError)}
                onClick={() => void handleExportRange("mp4")}
              >
                Export Muted MP4
              </button>
            </div>

            <p className="ok" role="status" aria-live="polite" data-testid="extract-status-line" style={{ fontSize: "0.88rem" }}>
              {statusLine}
            </p>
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
            <span className="muted">Output Folder (defaults to $ROGUE_PLAY_DATA/extract/&lt;stem&gt;/&lt;run-id&gt;)</span>
            <input
              aria-label="Output folder"
              value={outDir}
              onChange={(e) => setOutDir(e.target.value)}
              placeholder="$ROGUE_PLAY_DATA/extract/<stem>/<run-id>"
            />
            {outDirError && <span className="error" style={{ fontSize: "0.84rem" }}>{outDirError}</span>}
          </label>
        </div>
      </section>

      {/* 3. Extract Queue */}
      <section className="card">
        <h2>
          <span>3. Extract Queue</span>
          <span style={{ display: "inline-flex", gap: "0.4rem", alignItems: "center" }}>
            <span className="badge">{queueJobs.length} runs</span>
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
              const pct = Math.round(Math.max(0, Math.min(1, job.progress)) * 100);
              const isActive = job.state === "queued" || job.state === "running";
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
                      aria-valuenow={pct}
                      aria-valuemin={0}
                      aria-valuemax={100}
                      style={{ width: `${pct}%`, height: "100%", background: "var(--accent)" }}
                    />
                  </div>
                  <p className="muted" style={{ fontSize: "0.84rem", margin: "0.2rem 0 0.45rem" }}>
                    {pct}% · {job.status_text}
                    {job.error ? ` · ${job.error}` : ""}
                  </p>
                  <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap" }}>
                    <button type="button" className="quiet sm" onClick={() => void openRunFrames(job)}>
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
            {activeRunId ? `Run ${activeRunId} · ` : ""}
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
              disabled={!activeRunId || selectedFrameIds.length === 0}
              onClick={handleSendToStitcher}
              data-stitch-href={stitchHref}
            >
              Send to stitcher
            </button>
          </div>
        </div>

        {galleryFrames.length === 0 ? (
          <p className="muted">
            No kept frames loaded yet. Run an extraction, take a snapshot, or select a completed run from the Extract Queue.
          </p>
        ) : (
          <div style={{ display: "grid", gap: "0.6rem", gridTemplateColumns: "repeat(auto-fill, minmax(150px, 1fr))" }}>
            {galleryFrames.map((frame) => {
              const checked = selectedFrameIds.includes(frame.id);
              const imgSrc = frameImageUrl(frame);
              return (
                <label
                  key={frame.id}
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
                        alignItems: "center",
                        justifyContent: "center",
                        background: "var(--ink)",
                        borderRadius: "4px",
                        fontSize: "0.8rem",
                      }}
                      className="muted"
                    >
                      {frame.id}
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
