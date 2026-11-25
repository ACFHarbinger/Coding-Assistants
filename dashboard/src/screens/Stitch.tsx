import { useCallback, useEffect, useMemo, useState } from "react";
import {
  buildResultLinks,
  buildStitchJobPayload,
  cancelStitchJob,
  canOpenInWorkspace,
  computeLowestUnusedN,
  CONTENT_TIERS,
  DEFAULT_GIF_MS,
  DEFAULT_STITCH_OUT_DIR_LABEL,
  deriveStemFromInputs,
  describeStitchApiError,
  enqueueStitchJob,
  fetchExtractRunFrames,
  fetchStitchJob,
  formatPlannedOutputName,
  formatTimeMs,
  isInReviewMediaRoot,
  isStitchMode as isStitchModeValue,
  isTerminalJobState,
  joinOutputPath,
  listCatalogStitches,
  listStitchJobs,
  looksLikeRelativeBareFilename,
  outputExtensionForMode,
  PAN_ENGINES,
  PAN_MODES,
  parseStitchHash,
  resolveStitchOutcome,
  STITCH_ALIGNMENTS,
  STITCH_MODES,
  validateOutputDir,
  type ContentTier,
  type PanEngine,
  type PanMode,
  type StitchAlignment,
  type StitchCatalogRow,
  type StitchJobRecord,
  type StitchMode,
} from "../stitch/stitchContract";
import { workspaceHref } from "../stitch/workspaceContract";
import FileBrowser from "../components/FileBrowser";
import { getStitchState, mergeInputs, useStitchField } from "../stitch/stitchStore";
import "../stitch/stitch.css";

const POLL_MS = 1000;

function basename(path: string): string {
  return path.split(/[\\/]/).pop() || path;
}

function parseOptionalPositiveInt(raw: string): number | null {
  const trimmed = raw.trim();
  if (!trimmed) return null;
  const parsed = Number.parseInt(trimmed, 10);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

export function Stitch() {
  const initialHash = useMemo(() => parseStitchHash(window.location.hash), []);
  const [inputs, setInputs] = useStitchField("inputs");
  const [pathDraft, setPathDraft] = useStitchField("pathDraft");
  const [mode, setMode] = useStitchField("mode");
  const [spacing, setSpacing] = useStitchField("spacing");
  const [alignment, setAlignment] = useStitchField("alignment");
  const [gifMs, setGifMs] = useStitchField("gifMs");
  const [gridRowsRaw, setGridRowsRaw] = useStitchField("gridRowsRaw");
  const [gridColsRaw, setGridColsRaw] = useStitchField("gridColsRaw");
  const [panEngine, setPanEngine] = useStitchField("panEngine");
  const [panMode, setPanMode] = useStitchField("panMode");
  const [outDir, setOutDir] = useStitchField("outDir");
  const [stem, setStem] = useStitchField("stem");
  const [, setStemTouched] = useStitchField("stemTouched");
  const [catalog, setCatalog] = useStitchField("catalog");
  const [contentTier, setContentTier] = useStitchField("contentTier");
  const [importNotice, setImportNotice] = useStitchField("importNotice");
  const [activeJob, setActiveJob] = useStitchField("activeJob");
  const [lastOutcome, setLastOutcome] = useStitchField("lastOutcome");
  const [error, setError] = useState<string>("");
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [loadingExtract, setLoadingExtract] = useState<boolean>(false);
  const [recentJobs, setRecentJobs] = useState<StitchJobRecord[]>([]);
  const [catalogRows, setCatalogRows] = useState<StitchCatalogRow[]>([]);
  const [copiedPath, setCopiedPath] = useState<boolean>(false);
  const [dragIndex, setDragIndex] = useState<number | null>(null);
  const [browsing, setBrowsing] = useState<"images" | "outdir" | null>(null);

  const refreshServerState = useCallback(async () => {
    const [jobsResult, catalogResult] = await Promise.allSettled([
      listStitchJobs(),
      listCatalogStitches(50),
    ]);
    if (jobsResult.status === "fulfilled") {
      setRecentJobs(jobsResult.value.slice(0, 12));
    }
    if (catalogResult.status === "fulfilled") {
      setCatalogRows(catalogResult.value);
    }
  }, []);

  useEffect(() => {
    void refreshServerState();
  }, [refreshServerState]);

  const loadFromHash = useCallback(
    async (hash: string) => {
      const parsed = parseStitchHash(hash);
      if (parsed.mode) setMode(parsed.mode);
      if (parsed.extractRun) {
        const { runId, frameIds } = parsed.extractRun;
        setError("");
        setLoadingExtract(true);
        try {
          const loaded = await fetchExtractRunFrames(runId, frameIds);
          const hadInputs = getStitchState().inputs.length > 0;
          setInputs((prev) => mergeInputs(prev, loaded.items));
          setImportNotice(loaded.notice);
          if (!getStitchState().stemTouched && !hadInputs) {
            setStem(
              deriveStemFromInputs(
                loaded.items.map((item) => item.path),
                loaded.source || runId
              )
            );
          }
        } catch (reason: unknown) {
          setImportNotice("");
          setError(
            describeStitchApiError(
              reason,
              `Failed to load frames for Extract run ${runId}.`
            )
          );
        } finally {
          setLoadingExtract(false);
        }
        return;
      }
      if (parsed.directPaths.length > 0) {
        const hadInputs = getStitchState().inputs.length > 0;
        setInputs((prev) => mergeInputs(prev, parsed.directPaths.map((path) => ({ path }))));
        setImportNotice(
          `Merged ${parsed.directPaths.length} input path${parsed.directPaths.length === 1 ? "" : "s"} from link.`
        );
        if (!getStitchState().stemTouched && !hadInputs) {
          setStem(deriveStemFromInputs(parsed.directPaths));
        }
      }
    },
    [setInputs, setMode, setImportNotice, setStem]
  );

  useEffect(() => {
    // Merge anything the hash carries into the persisted inputs (deduped), once per mount.
    if (
      window.location.hash.startsWith("#/stitch") &&
      (initialHash.extractRun || initialHash.directPaths.length > 0 || initialHash.mode)
    ) {
      void loadFromHash(window.location.hash);
    }
    const onHash = () => {
      if (window.location.hash.startsWith("#/stitch")) {
        void loadFromHash(window.location.hash);
      }
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, [initialHash, loadFromHash]);

  // Poll the active stitch job on the real control server until it hits a terminal state.
  useEffect(() => {
    if (!activeJob || isTerminalJobState(activeJob.state)) return;
    let cancelled = false;
    const poll = async () => {
      try {
        const updated = await fetchStitchJob(activeJob.id);
        if (cancelled) return;
        setActiveJob(updated);
        if (isTerminalJobState(updated.state)) {
          setRecentJobs((prev) =>
            [updated, ...prev.filter((item) => item.id !== updated.id)].slice(0, 12)
          );
          if (updated.state === "succeeded") {
            const rows = await listCatalogStitches(50);
            if (!cancelled) setCatalogRows(rows);
          }
        }
      } catch (reason: unknown) {
        if (!cancelled) {
          setError(describeStitchApiError(reason, "Failed to poll stitch job."));
        }
      }
    };
    const timer = window.setInterval(() => void poll(), POLL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [activeJob]);

  const modeSpec = useMemo(
    () => STITCH_MODES.find((entry) => entry.id === mode) ?? STITCH_MODES[0],
    [mode]
  );

  const outDirError = useMemo(() => validateOutputDir(outDir), [outDir]);

  const hasBareRelativeInputs = useMemo(
    () => inputs.some((item) => looksLikeRelativeBareFilename(item.path)),
    [inputs]
  );

  const knownOutputPaths = useMemo(() => {
    const names: string[] = [];
    for (const row of catalogRows) {
      if (typeof row.blob_path === "string" && row.blob_path) names.push(row.blob_path);
    }
    for (const job of recentJobs) {
      if (job.result?.output_path) names.push(job.result.output_path);
    }
    if (activeJob?.result?.output_path) {
      names.push(activeJob.result.output_path);
    }
    return names;
  }, [catalogRows, recentJobs, activeJob]);

  const plannedNextN = useMemo(
    () => computeLowestUnusedN(knownOutputPaths, stem, outputExtensionForMode(mode)),
    [knownOutputPaths, stem, mode]
  );

  const plannedFilename = useMemo(
    () => formatPlannedOutputName(stem, mode, plannedNextN),
    [stem, mode, plannedNextN]
  );

  const plannedOutputPath = useMemo(
    () => joinOutputPath(outDir, plannedFilename),
    [outDir, plannedFilename]
  );

  const appendPaths = useCallback(
    (incoming: string[]) => {
      const cleaned = incoming.map((p) => p.trim()).filter(Boolean);
      if (cleaned.length === 0) return;
      setInputs((prev) => {
        const next = mergeInputs(prev, cleaned.map((path) => ({ path })));
        if (!getStitchState().stemTouched && prev.length === 0) {
          setStem(deriveStemFromInputs(next.map((item) => item.path)));
        }
        return next;
      });
    },
    [setInputs, setStem]
  );

  const handleAddDraft = () => {
    const pieces = pathDraft
      .split(/[\n,]+/)
      .map((item) => item.trim())
      .filter(Boolean);
    if (pieces.length === 0) return;
    appendPaths(pieces);
    setPathDraft("");
  };

  const moveInput = (index: number, delta: -1 | 1) => {
    const target = index + delta;
    setInputs((prev) => {
      if (target < 0 || target >= prev.length) return prev;
      const copy = [...prev];
      const [item] = copy.splice(index, 1);
      copy.splice(target, 0, item);
      return copy;
    });
  };

  const removeInput = (index: number) => {
    setInputs((prev) => prev.filter((_, idx) => idx !== index));
  };

  const reverseInputs = () => {
    setInputs((prev) => [...prev].reverse());
  };

  const clearInputs = () => {
    setInputs([]);
    setImportNotice("");
    setStem("stitch");
    setStemTouched(false);
  };

  const minInputs = mode === "canvas" ? 1 : 2;
  const canSubmit = inputs.length >= minInputs && !outDirError && !submitting;

  const handleSubmit = async () => {
    if (!canSubmit) return;
    setError("");
    setCopiedPath(false);
    setSubmitting(true);
    try {
      const payload = buildStitchJobPayload({
        inputs: inputs.map((item) => item.path),
        mode,
        spacing,
        alignment,
        gifMs,
        panEngine,
        panMode,
        outDir,
        stem,
        catalog,
        contentTier,
        gridRows: parseOptionalPositiveInt(gridRowsRaw),
        gridCols: parseOptionalPositiveInt(gridColsRaw),
      });
      const job = await enqueueStitchJob(payload);
      setActiveJob(job);
      setRecentJobs((prev) => [job, ...prev.filter((item) => item.id !== job.id)].slice(0, 12));
      if (job.state === "succeeded") {
        const rows = await listCatalogStitches(50);
        setCatalogRows(rows);
      }
    } catch (reason: unknown) {
      setError(describeStitchApiError(reason, "Failed to start stitch job."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancel = async () => {
    if (!activeJob || isTerminalJobState(activeJob.state)) return;
    setError("");
    try {
      const updated = await cancelStitchJob(activeJob.id);
      setActiveJob(updated);
      setRecentJobs((prev) =>
        [updated, ...prev.filter((item) => item.id !== updated.id)].slice(0, 12)
      );
    } catch (reason: unknown) {
      setError(describeStitchApiError(reason, "Failed to cancel stitch job."));
    }
  };

  const handleCopyPath = async (value: string) => {
    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
        await navigator.clipboard.writeText(value);
        setCopiedPath(true);
      }
    } catch {
      // clipboard optional in headless/browser contexts
    }
  };

  const resolvedOutcome = useMemo(
    () => (activeJob ? resolveStitchOutcome(activeJob, catalogRows) : null),
    [activeJob, catalogRows]
  );
  // Prefer a fresh resolution; fall back to the persisted last result for this same job.
  const outcome =
    resolvedOutcome ??
    (activeJob && lastOutcome && lastOutcome.jobId === activeJob.id ? lastOutcome : null);

  useEffect(() => {
    if (activeJob && resolvedOutcome) {
      const prev = getStitchState().lastOutcome;
      if (!prev || prev.jobId !== activeJob.id || prev.result.output_path !== resolvedOutcome.result.output_path) {
        setLastOutcome({ ...resolvedOutcome, jobId: activeJob.id });
      }
    }
  }, [activeJob, resolvedOutcome, setLastOutcome]);

  const result = outcome?.result ?? null;
  const resultLinks = buildResultLinks(result?.output_path ?? null);
  const outputOutsideReviewRoots = Boolean(
    result?.output_path && !isInReviewMediaRoot(result.output_path)
  );
  const gifFps = gifMs > 0 ? (1000 / gifMs).toFixed(1) : "0.0";
  const progressPct =
    activeJob && typeof activeJob.progress === "number" && Number.isFinite(activeJob.progress)
      ? Math.max(0, Math.min(100, Math.round(activeJob.progress * 100)))
      : null;

  return (
    <div className="stitch-screen">
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {importNotice && (
        <p className="stitch-notice" role="status">
          {importNotice}
        </p>
      )}

      <div className="stitch-grid">
        {/* Left column: ordered inputs */}
        <section className="card" aria-labelledby="stitch-inputs-heading">
          <h2 id="stitch-inputs-heading">
            <span>Input frames</span>
            <span className="badge">{inputs.length} selected</span>
          </h2>
          <p className="muted">
            Receives selected kept frames from Extract (<code>#/stitch?inputs=&lt;run-id&gt;:&lt;frame-ids&gt;</code>)
            or local image file paths on disk. Reorder before running the stitch job.
          </p>

          <div className="stitch-input-add">
            <input
              type="text"
              aria-label="Add image path"
              placeholder="/path/to/frame_0001.png (comma or newline separated)"
              value={pathDraft}
              onChange={(e) => setPathDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  handleAddDraft();
                }
              }}
            />
            <button type="button" className="quiet" onClick={handleAddDraft}>
              Add path
            </button>
          </div>

          <div className="row" style={{ gap: "0.45rem", flexWrap: "wrap" }}>
            <button type="button" aria-label="Add images" onClick={() => setBrowsing("images")}>
              Add images…
            </button>
            <a className="stitch-link-btn" href="#/extract">
              Pick from Extract
            </a>
            <button
              type="button"
              className="quiet sm"
              disabled={inputs.length < 2}
              onClick={reverseInputs}
            >
              Reverse order
            </button>
            <button
              type="button"
              className="quiet sm"
              disabled={inputs.length === 0}
              onClick={clearInputs}
            >
              Clear all
            </button>
          </div>

          {hasBareRelativeInputs && (
            <p className="stitch-notice" style={{ marginTop: "0.6rem" }}>
              One or more inputs are relative paths without a leading <code>/</code> or <code>~</code>.
              The stitch worker runs from <code>pipeline/</code> and requires full local file paths.
            </p>
          )}

          {loadingExtract ? (
            <p className="muted" style={{ marginTop: "0.75rem" }}>
              Loading kept frames from Extract run…
            </p>
          ) : inputs.length === 0 ? (
            <p className="muted" style={{ marginTop: "0.75rem" }}>
              Add at least {minInputs} image path{minInputs === 1 ? "" : "s"} (or send selected frames from{" "}
              <a href="#/extract">Extract</a>).
            </p>
          ) : (
            <ol className="stitch-input-list" aria-label="Ordered input frames">
              {inputs.map((item, idx) => (
                <li
                  key={`${item.path}-${idx}`}
                  className="stitch-input-item"
                  draggable
                  onDragStart={() => setDragIndex(idx)}
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={() => {
                    if (dragIndex === null || dragIndex === idx) return;
                    setInputs((prev) => {
                      const copy = [...prev];
                      const [moved] = copy.splice(dragIndex, 1);
                      copy.splice(idx, 0, moved);
                      return copy;
                    });
                    setDragIndex(null);
                  }}
                >
                  <span className="stitch-input-index">{idx + 1}</span>
                  <div className="stitch-input-meta">
                    <div className="stitch-input-name">
                      <span>{basename(item.path)}</span>
                      {typeof item.t_ms === "number" && (
                        <span className="stitch-input-sub">@{formatTimeMs(item.t_ms)}</span>
                      )}
                      {item.mode && <span className="badge">{item.mode}</span>}
                    </div>
                    <div className="stitch-input-path">{item.path}</div>
                  </div>
                  <div className="stitch-item-actions">
                    <button
                      type="button"
                      className="quiet sm"
                      aria-label={`Move ${basename(item.path)} up`}
                      disabled={idx === 0}
                      onClick={() => moveInput(idx, -1)}
                    >
                      Up
                    </button>
                    <button
                      type="button"
                      className="quiet sm"
                      aria-label={`Move ${basename(item.path)} down`}
                      disabled={idx === inputs.length - 1}
                      onClick={() => moveInput(idx, 1)}
                    >
                      Down
                    </button>
                    <button
                      type="button"
                      className="quiet sm"
                      aria-label={`Remove ${basename(item.path)}`}
                      onClick={() => removeInput(idx)}
                    >
                      Remove
                    </button>
                  </div>
                </li>
              ))}
            </ol>
          )}
        </section>

        {/* Right column: Merge mode, controls, output naming, launch */}
        <section className="card" aria-labelledby="stitch-settings-heading">
          <h2 id="stitch-settings-heading">Merge &amp; Stitch settings</h2>

          <div className="stitch-field">
            <label htmlFor="stitch-mode-select">Mode</label>
            <select
              id="stitch-mode-select"
              value={mode}
              onChange={(e) => setMode(e.target.value as StitchMode)}
            >
              {STITCH_MODES.map((entry) => (
                <option key={entry.id} value={entry.id}>
                  {entry.label}
                </option>
              ))}
            </select>
          </div>

          <div className="stitch-mode-pills" role="group" aria-label="Merge mode quick switch">
            {STITCH_MODES.map((entry) => (
              <button
                key={entry.id}
                type="button"
                className="quiet sm"
                aria-current={mode === entry.id ? "true" : undefined}
                onClick={() => setMode(entry.id)}
              >
                {entry.label}
              </button>
            ))}
          </div>
          <p className="muted">{modeSpec.summary}</p>

          <div className="stitch-form-grid">
            {modeSpec.usesSpacing && (
              <div className="stitch-field">
                <label htmlFor="stitch-spacing">Spacing (px)</label>
                <input
                  id="stitch-spacing"
                  type="number"
                  min={0}
                  max={1000}
                  step={1}
                  value={spacing}
                  onChange={(e) =>
                    setSpacing(Math.max(0, Number.parseInt(e.target.value || "0", 10) || 0))
                  }
                />
              </div>
            )}

            {modeSpec.usesAlignment && (
              <div className="stitch-field">
                <label htmlFor="stitch-alignment">Alignment / Resize</label>
                <select
                  id="stitch-alignment"
                  value={alignment}
                  onChange={(e) => setAlignment(e.target.value as StitchAlignment)}
                >
                  {STITCH_ALIGNMENTS.map((opt) => (
                    <option key={opt.id} value={opt.id}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {mode === "grid" && (
              <>
                <div className="stitch-field">
                  <label htmlFor="stitch-grid-rows">Grid rows (optional)</label>
                  <input
                    id="stitch-grid-rows"
                    type="number"
                    min={1}
                    max={100}
                    placeholder="auto"
                    value={gridRowsRaw}
                    onChange={(e) => setGridRowsRaw(e.target.value)}
                  />
                </div>
                <div className="stitch-field">
                  <label htmlFor="stitch-grid-cols">Grid cols (optional)</label>
                  <input
                    id="stitch-grid-cols"
                    type="number"
                    min={1}
                    max={100}
                    placeholder="auto"
                    value={gridColsRaw}
                    onChange={(e) => setGridColsRaw(e.target.value)}
                  />
                </div>
              </>
            )}

            {mode === "gif" && (
              <div className="stitch-field">
                <label htmlFor="stitch-gif-ms">GIF duration (ms/frame)</label>
                <input
                  id="stitch-gif-ms"
                  type="number"
                  min={10}
                  max={10000}
                  step={10}
                  value={gifMs}
                  onChange={(e) =>
                    setGifMs(
                      Math.max(
                        10,
                        Number.parseInt(e.target.value || String(DEFAULT_GIF_MS), 10) ||
                          DEFAULT_GIF_MS
                      )
                    )
                  }
                />
                <span className="muted" style={{ fontSize: "0.78rem" }}>
                  ~{gifFps} fps
                </span>
              </div>
            )}
          </div>

          {mode === "panorama" && (
            <div className="stitch-pan-panel" aria-label="Panorama engine settings">
              <div className="stitch-form-grid" style={{ marginTop: 0 }}>
                <div className="stitch-field">
                  <label htmlFor="stitch-pan-engine">Panorama engine</label>
                  <select
                    id="stitch-pan-engine"
                    value={panEngine}
                    onChange={(e) => setPanEngine(e.target.value as PanEngine)}
                  >
                    {PAN_ENGINES.map((engine) => (
                      <option key={engine.id} value={engine.id}>
                        {engine.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="stitch-field">
                  <label htmlFor="stitch-pan-mode">ASP match mode</label>
                  <select
                    id="stitch-pan-mode"
                    value={panMode}
                    disabled={panEngine !== "asp"}
                    onChange={(e) => setPanMode(e.target.value as PanMode)}
                  >
                    {PAN_MODES.map((opt) => (
                      <option key={opt.id} value={opt.id}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                  {panEngine !== "asp" && (
                    <span className="muted" style={{ fontSize: "0.78rem" }}>
                      Ignored when OpenCV Stitcher is selected.
                    </span>
                  )}
                </div>
              </div>
              <p className="muted" style={{ fontSize: "0.82rem", marginBottom: 0 }}>
                {PAN_ENGINES.find((e) => e.id === panEngine)?.note}
              </p>
            </div>
          )}

          <h3>Output &amp; naming</h3>
          <div className="stitch-form-grid">
            <div className="stitch-field">
              <label htmlFor="stitch-out-dir">Output folder (blank = default)</label>
              <div className="stitch-input-add" style={{ marginBottom: 0 }}>
                <input
                  id="stitch-out-dir"
                  type="text"
                  value={outDir}
                  placeholder={`Default: ${DEFAULT_STITCH_OUT_DIR_LABEL}`}
                  onChange={(e) => setOutDir(e.target.value)}
                />
                <button
                  type="button"
                  className="quiet sm"
                  aria-label="Browse for output folder"
                  onClick={() => setBrowsing("outdir")}
                >
                  Browse…
                </button>
              </div>
              {outDirError && (
                <span className="error" role="alert" style={{ fontSize: "0.82rem" }}>
                  {outDirError}
                </span>
              )}
            </div>

            <div className="stitch-field">
              <label htmlFor="stitch-stem">Output stem</label>
              <input
                id="stitch-stem"
                type="text"
                value={stem}
                placeholder="scene_pan"
                onChange={(e) => {
                  setStemTouched(true);
                  setStem(e.target.value);
                }}
              />
            </div>

            <div className="stitch-field">
              <label htmlFor="stitch-tier">Content tier</label>
              <select
                id="stitch-tier"
                value={contentTier}
                onChange={(e) => setContentTier(e.target.value as ContentTier)}
              >
                {CONTENT_TIERS.map((tier) => (
                  <option key={tier} value={tier}>
                    {tier}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <label className="inline-check" style={{ marginBottom: "0.5rem" }}>
            <input
              type="checkbox"
              checked={catalog}
              onChange={(e) => setCatalog(e.target.checked)}
            />
            Catalog output row on completion
          </label>

          <div className="stitch-preview-box" aria-live="polite">
            <div className="muted" style={{ fontSize: "0.8rem" }}>
              Planned output (lowest unused N on disk, never overwrites):
            </div>
            <div className="stitch-preview-path" data-testid="planned-output">
              {plannedOutputPath}
            </div>
          </div>

          <div className="row" style={{ gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
            <button
              type="button"
              disabled={!canSubmit}
              onClick={() => void handleSubmit()}
            >
              {submitting ? "Queueing stitch…" : `Run ${modeSpec.label} stitch`}
            </button>
            {activeJob && !isTerminalJobState(activeJob.state) && (
              <button type="button" className="quiet" onClick={() => void handleCancel()}>
                Cancel job
              </button>
            )}
            {inputs.length < minInputs && (
              <span className="muted" style={{ fontSize: "0.84rem" }}>
                Select at least {minInputs} input frame{minInputs === 1 ? "" : "s"}.
              </span>
            )}
          </div>
        </section>
      </div>

      {/* Real job status & result section */}
      {activeJob && (
        <section className="card" aria-labelledby="stitch-result-heading">
          <h2 id="stitch-result-heading">
            <span>Stitch job {activeJob.id.slice(0, 8)}</span>
            <span className="badge" data-testid="job-state">
              {activeJob.state}
            </span>
          </h2>

          {progressPct !== null && (
            <div>
              <div
                className="stitch-progress-track"
                role="progressbar"
                aria-valuenow={progressPct}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <div className="stitch-progress-fill" style={{ width: `${progressPct}%` }} />
              </div>
              <p className="muted" style={{ fontSize: "0.84rem" }}>
                {progressPct}%{activeJob.status_text ? ` — ${activeJob.status_text}` : ""}
              </p>
            </div>
          )}

          {activeJob.error && (
            <p className="error" role="alert" data-testid="job-error">
              {activeJob.error}
            </p>
          )}

          {!isTerminalJobState(activeJob.state) && (
            <p className="muted">
              Job <code>{activeJob.id}</code> is <strong>{activeJob.state}</strong>
              {activeJob.started ? ` (started ${activeJob.started})` : " — waiting for worker…"}
            </p>
          )}

          {result ? (
            <>
              {outcome?.source === "catalog" && (
                <p className="stitch-info">
                  Best-effort match from the pipeline catalog (<code>GET /catalog/images?media_type=stitch</code>): the
                  control server returned no <code>result</code> for this job (older server), so this path is inferred,
                  not reported by the worker.
                </p>
              )}

              <dl className="stitch-result-kv">
                <dt>Output path</dt>
                <dd data-testid="result-output-path">
                  <code>{result.output_path}</code>{" "}
                  <button
                    type="button"
                    className="quiet sm"
                    onClick={() => void handleCopyPath(result.output_path)}
                  >
                    {copiedPath ? "Copied" : "Copy path"}
                  </button>
                </dd>
                <dt>Counter N</dt>
                <dd>{result.n}</dd>
                {typeof result.width === "number" && typeof result.height === "number" && (
                  <>
                    <dt>Dimensions</dt>
                    <dd>
                      {result.width} × {result.height}
                    </dd>
                  </>
                )}
                {typeof result.input_count === "number" && (
                  <>
                    <dt>Inputs merged</dt>
                    <dd>{result.input_count}</dd>
                  </>
                )}
                {result.engine_used && (
                  <>
                    <dt>Panorama engine</dt>
                    <dd data-testid="result-engine-used">{result.engine_used}</dd>
                  </>
                )}
                {result.poses_path ? (
                  <>
                    <dt>ASP poses sidecar</dt>
                    <dd data-testid="result-poses-path">
                      <code>{result.poses_path}</code>{" "}
                      <span className="muted">
                        (ready for Match Graph, Adjustments, Hybrid HITL &amp; Animation Clusters)
                      </span>
                    </dd>
                  </>
                ) : (
                  outcome?.expectedPosesPath && (
                    <>
                      <dt>Expected ASP sidecar</dt>
                      <dd data-testid="result-expected-poses">
                        <code>{outcome.expectedPosesPath}</code>{" "}
                        <span className="muted">
                          (written next to output by ASP; not yet returned on the job row)
                        </span>
                      </dd>
                    </>
                  )
                )}
                {result.match_graph_path && (
                  <>
                    <dt>Match graph</dt>
                    <dd data-testid="result-match-graph-path">
                      <code>{result.match_graph_path}</code>
                    </dd>
                  </>
                )}
                {result.adjustments_path && (
                  <>
                    <dt>Adjustments</dt>
                    <dd data-testid="result-adjustments-path">
                      <code>{result.adjustments_path}</code>
                    </dd>
                  </>
                )}
                <dt>Catalog</dt>
                <dd data-testid="result-catalog">
                  {result.catalog_row
                    ? `Registered${result.catalog_row.id ? ` (${String(result.catalog_row.id).slice(0, 8)})` : ""}${
                        result.catalog_row.content_tier ? ` · ${result.catalog_row.content_tier}` : ""
                      }`
                    : "Skipped"}
                </dd>
              </dl>

              {outputOutsideReviewRoots && (
                <p className="stitch-info">
                  This output folder is not a Review media root, so Review and Inspect cannot open it. Use the path above
                  (Copy path) to find the file on disk.
                </p>
              )}

              <div className="stitch-result-links">
                {canOpenInWorkspace(result) ? (
                  <a className="stitch-link-btn" href={workspaceHref(result.output_path)}>
                    Open in workspace
                  </a>
                ) : null}
                {!outputOutsideReviewRoots && (
                  <>
                    <a className="stitch-link-btn" href={resultLinks.review}>
                      Open in Review
                    </a>
                    <a className="stitch-link-btn" href={resultLinks.inspect}>
                      Compare in Inspect (A/B)
                    </a>
                  </>
                )}
                <a className="stitch-link-btn" href={resultLinks.catalog}>
                  Open Catalog / Search
                </a>
                <a className="stitch-link-btn" href={resultLinks.dataset}>
                  Dataset Stats
                </a>
                <a className="stitch-link-btn" href={resultLinks.jobs}>
                  View Job Queue
                </a>
              </div>
            </>
          ) : (
            activeJob.state === "succeeded" && (
              <>
                <p className="stitch-notice" data-testid="result-missing-notice">
                  Stitch job succeeded on the worker, but <code>GET /jobs/pipeline/{activeJob.id.slice(0, 8)}</code>{" "}
                  did not return a <code>result</code> object (older server)
                  {activeJob.payload?.catalog === false
                    ? " and catalog ingest was disabled for this run."
                    : " and no matching stitch row was returned by GET /catalog/images."}
                </p>
                <dl className="stitch-result-kv">
                  <dt>Mode</dt>
                  <dd>{activeJob.payload?.mode || "—"}</dd>
                  {activeJob.payload?.mode === "panorama" && (
                    <>
                      <dt>Requested engine</dt>
                      <dd>{activeJob.payload.pan_engine || "asp"}</dd>
                    </>
                  )}
                  <dt>Output folder</dt>
                  <dd>
                    <code>{activeJob.payload?.out_dir || DEFAULT_STITCH_OUT_DIR_LABEL}</code>
                  </dd>
                  <dt>Stem</dt>
                  <dd>{activeJob.payload?.stem || "—"}</dd>
                  <dt>Expected file</dt>
                  <dd data-testid="result-expected-file">
                    <code>
                      {joinOutputPath(
                        activeJob.payload?.out_dir || "",
                        `${activeJob.payload?.stem || "stitch"}_stitch{N}.${outputExtensionForMode(
                          isStitchModeValue(activeJob.payload?.mode) ? activeJob.payload.mode : "panorama"
                        )}`
                      )}
                    </code>{" "}
                    <span className="muted">
                      (N = lowest unused counter at run time; the job API does not return the exact path)
                    </span>
                  </dd>
                  {activeJob.finished && (
                    <>
                      <dt>Finished</dt>
                      <dd>{activeJob.finished}</dd>
                    </>
                  )}
                </dl>
                <div className="stitch-result-links">
                  {isInReviewMediaRoot(activeJob.payload?.out_dir) && (
                    <>
                      <a className="stitch-link-btn" href={resultLinks.review}>
                        Open in Review
                      </a>
                      <a className="stitch-link-btn" href={resultLinks.inspect}>
                        Compare in Inspect (A/B)
                      </a>
                    </>
                  )}
                  <a className="stitch-link-btn" href={resultLinks.catalog}>
                    Open Catalog / Search
                  </a>
                  <a className="stitch-link-btn" href={resultLinks.dataset}>
                    Dataset Stats
                  </a>
                  <a className="stitch-link-btn" href={resultLinks.jobs}>
                    View Job Queue
                  </a>
                </div>
              </>
            )
          )}
        </section>
      )}

      {recentJobs.length > 0 && (
        <section className="card" aria-labelledby="stitch-history-heading">
          <h2 id="stitch-history-heading">
            <span>Recent stitch jobs</span>
            <button type="button" className="quiet sm" onClick={() => void refreshServerState()}>
              Refresh
            </button>
          </h2>
          <ul className="stitch-history">
            {recentJobs.map((job) => {
              const matched = resolveStitchOutcome(job, catalogRows);
              return (
                <li key={job.id}>
                  <div className="stitch-history-main">
                    <code>{job.id.slice(0, 8)}</code>
                    <span className="badge">{job.state}</span>
                    <span>{job.payload?.mode || "stitch"}</span>
                    {job.payload?.mode === "panorama" && (
                      <span className="badge">{job.payload.pan_engine || "asp"}</span>
                    )}
                    {matched?.result.output_path ? (
                      <code>{basename(matched.result.output_path)}</code>
                    ) : (
                      <span className="muted">{job.payload?.stem || ""}</span>
                    )}
                  </div>
                  <button
                    type="button"
                    className="quiet sm"
                    onClick={() => {
                      setActiveJob(job);
                      setError("");
                    }}
                  >
                    Inspect job
                  </button>
                </li>
              );
            })}
          </ul>
        </section>
      )}
      {browsing && (
        <FileBrowser
          purpose={browsing === "images" ? "stitch-images" : "stitch-out"}
          mode={browsing === "images" ? "files" : "folder"}
          kinds={browsing === "images" ? "image" : "any"}
          title={browsing === "images" ? "Choose images to stitch" : "Choose the output folder"}
          onPick={(paths) => {
            const target = browsing;
            setBrowsing(null);
            if (target === "images") appendPaths(paths);
            else if (paths[0]) setOutDir(paths[0]);
          }}
          onClose={() => setBrowsing(null)}
        />
      )}
    </div>
  );
}
