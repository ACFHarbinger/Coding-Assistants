import { type ChangeEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  buildResultLinks,
  buildStitchJobPayload,
  cancelStitchJob,
  computeLowestUnusedN,
  DEFAULT_GIF_MS,
  DEFAULT_SPACING,
  DEFAULT_STITCH_OUT_DIR,
  deriveStemFromInputs,
  enqueueStitchJob,
  fetchExtractRunFrames,
  fetchStitchJob,
  formatPlannedOutputName,
  isTerminalJobState,
  joinOutputPath,
  outputExtensionForMode,
  PAN_ENGINES,
  PAN_MODES,
  parseStitchHash,
  STITCH_ALIGNMENTS,
  STITCH_MODES,
  validateOutputDir,
  type PanEngine,
  type PanMode,
  type StitchAlignment,
  type StitchJobRecord,
  type StitchMode,
} from "../stitch/stitchContract";
import "../stitch/stitch.css";

const POLL_MS = 1000;

function basename(path: string): string {
  return path.split(/[\\/]/).pop() || path;
}

export function Stitch() {
  const initialHash = useMemo(() => parseStitchHash(window.location.hash), []);
  const [inputs, setInputs] = useState<string[]>(initialHash.directPaths);
  const [pathDraft, setPathDraft] = useState("");
  const [mode, setMode] = useState<StitchMode>(initialHash.mode ?? "panorama");
  const [spacing, setSpacing] = useState<number>(DEFAULT_SPACING);
  const [alignment, setAlignment] = useState<StitchAlignment>("default");
  const [gifMs, setGifMs] = useState<number>(DEFAULT_GIF_MS);
  const [panEngine, setPanEngine] = useState<PanEngine>("asp");
  const [panMode, setPanMode] = useState<PanMode>("skip");
  const [outDir, setOutDir] = useState<string>(DEFAULT_STITCH_OUT_DIR);
  const [stem, setStem] = useState<string>(() =>
    deriveStemFromInputs(initialHash.directPaths, initialHash.extractRun?.runId)
  );
  const [stemTouched, setStemTouched] = useState(false);
  const [catalog, setCatalog] = useState<boolean>(true);
  const [importNotice, setImportNotice] = useState<string>("");
  const [error, setError] = useState<string>("");
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [activeJob, setActiveJob] = useState<StitchJobRecord | null>(null);
  const [history, setHistory] = useState<StitchJobRecord[]>([]);
  const [dragIndex, setDragIndex] = useState<number | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadFromHash = useCallback(async (hash: string) => {
    const parsed = parseStitchHash(hash);
    if (parsed.mode) setMode(parsed.mode);
    if (parsed.extractRun) {
      const { runId, frameIds } = parsed.extractRun;
      setError("");
      try {
        const loaded = await fetchExtractRunFrames(runId, frameIds);
        setInputs(loaded.paths);
        setImportNotice(loaded.notice);
        if (!stemTouched) {
          setStem(deriveStemFromInputs(loaded.paths, runId));
        }
      } catch (reason: unknown) {
        setError(reason instanceof Error ? reason.message : "Failed to load Extract frames.");
      }
      return;
    }
    if (parsed.directPaths.length > 0) {
      setInputs(parsed.directPaths);
      setImportNotice(`Loaded ${parsed.directPaths.length} input path${parsed.directPaths.length === 1 ? "" : "s"} from link.`);
      if (!stemTouched) {
        setStem(deriveStemFromInputs(parsed.directPaths));
      }
    }
  }, [stemTouched]);

  useEffect(() => {
    if (initialHash.extractRun) {
      void loadFromHash(window.location.hash);
    }
    const onHash = () => {
      if (window.location.hash.startsWith("#/stitch")) {
        void loadFromHash(window.location.hash);
      }
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, [initialHash.extractRun, loadFromHash]);

  // Poll live backend jobs until terminal state.
  useEffect(() => {
    if (!activeJob || activeJob.stub || isTerminalJobState(activeJob.state)) return;
    let cancelled = false;
    const timer = window.setInterval(async () => {
      try {
        const updated = await fetchStitchJob(activeJob.id);
        if (cancelled) return;
        setActiveJob(updated);
        if (updated.state === "succeeded" && updated.result) {
          setHistory((prev) => [updated, ...prev.filter((item) => item.id !== updated.id)].slice(0, 6));
        }
      } catch (reason: unknown) {
        if (!cancelled) {
          setError(reason instanceof Error ? reason.message : "Failed to poll stitch job.");
        }
      }
    }, POLL_MS);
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

  const existingOutputNames = useMemo(
    () =>
      history
        .map((job) => job.result?.output_path)
        .filter((p): p is string => Boolean(p)),
    [history]
  );

  const plannedNextN = useMemo(
    () => computeLowestUnusedN(existingOutputNames, stem, outputExtensionForMode(mode)),
    [existingOutputNames, stem, mode]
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
        const next = [...prev, ...cleaned];
        if (!stemTouched && prev.length === 0) {
          setStem(deriveStemFromInputs(next));
        }
        return next;
      });
    },
    [stemTouched]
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

  const handleFilePick = (event: ChangeEvent<HTMLInputElement>) => {
    const files = event.target.files;
    if (!files || files.length === 0) return;
    const names = Array.from(files).map((file) => {
      const withRel = file as File & { webkitRelativePath?: string };
      return withRel.webkitRelativePath || file.name;
    });
    appendPaths(names);
    event.target.value = "";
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
  };

  const canSubmit = inputs.length >= 2 && !outDirError && !submitting;

  const handleSubmit = async () => {
    if (!canSubmit) return;
    setError("");
    setSubmitting(true);
    try {
      const payload = buildStitchJobPayload({
        inputs,
        mode,
        spacing,
        alignment,
        gifMs,
        panEngine,
        panMode,
        outDir,
        stem,
        catalog,
      });
      const job = await enqueueStitchJob(payload, plannedNextN);
      setActiveJob(job);
      if (job.state === "succeeded" && job.result) {
        setHistory((prev) => [job, ...prev.filter((item) => item.id !== job.id)].slice(0, 6));
      }
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Failed to start stitch job.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancel = async () => {
    if (!activeJob || activeJob.stub || isTerminalJobState(activeJob.state)) return;
    try {
      const updated = await cancelStitchJob(activeJob.id);
      setActiveJob(updated);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Failed to cancel stitch job.");
    }
  };

  const result = activeJob?.result ?? null;
  const resultLinks = result ? buildResultLinks(result) : null;
  const gifFps = gifMs > 0 ? (1000 / gifMs).toFixed(1) : "0.0";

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
            Accepts ordered frames from Extract (<code>#/stitch?inputs=&lt;run-id&gt;:&lt;frame-ids&gt;</code>),
            pasted paths, or picked image files. Reorder before stitching.
          </p>

          <div className="stitch-input-add">
            <input
              type="text"
              aria-label="Add image path"
              placeholder="$ROGUE_PLAY_DATA/extract/run_01/frame_001.png (comma or newline separated)"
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
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              multiple
              aria-label="Pick image files"
              onChange={handleFilePick}
              style={{ display: "none" }}
            />
            <button
              type="button"
              className="quiet sm"
              onClick={() => fileInputRef.current?.click()}
            >
              Pick files…
            </button>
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

          {inputs.length === 0 ? (
            <p className="muted" style={{ marginTop: "0.75rem" }}>
              Add at least 2 images to run a stitch.
            </p>
          ) : (
            <ol className="stitch-input-list" aria-label="Ordered input frames">
              {inputs.map((path, idx) => (
                <li
                  key={`${path}-${idx}`}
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
                    <div className="stitch-input-name">{basename(path)}</div>
                    <div className="stitch-input-path">{path}</div>
                  </div>
                  <div className="stitch-item-actions">
                    <button
                      type="button"
                      className="quiet sm"
                      aria-label={`Move ${basename(path)} up`}
                      disabled={idx === 0}
                      onClick={() => moveInput(idx, -1)}
                    >
                      Up
                    </button>
                    <button
                      type="button"
                      className="quiet sm"
                      aria-label={`Move ${basename(path)} down`}
                      disabled={idx === inputs.length - 1}
                      onClick={() => moveInput(idx, 1)}
                    >
                      Down
                    </button>
                    <button
                      type="button"
                      className="quiet sm"
                      aria-label={`Remove ${basename(path)}`}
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
                  onChange={(e) => setSpacing(Math.max(0, Number.parseInt(e.target.value || "0", 10) || 0))}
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
                    setGifMs(Math.max(10, Number.parseInt(e.target.value || String(DEFAULT_GIF_MS), 10) || DEFAULT_GIF_MS))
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
              <label htmlFor="stitch-out-dir">Output folder</label>
              <input
                id="stitch-out-dir"
                type="text"
                value={outDir}
                placeholder={DEFAULT_STITCH_OUT_DIR}
                onChange={(e) => setOutDir(e.target.value)}
              />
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
              Planned output (lowest unused N, never overwrites):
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
              {submitting ? "Starting stitch…" : `Run ${modeSpec.label} stitch`}
            </button>
            {activeJob && !activeJob.stub && !isTerminalJobState(activeJob.state) && (
              <button type="button" className="quiet" onClick={() => void handleCancel()}>
                Cancel job
              </button>
            )}
            {inputs.length < 2 && (
              <span className="muted" style={{ fontSize: "0.84rem" }}>
                Select at least 2 input frames.
              </span>
            )}
          </div>
        </section>
      </div>

      {/* Job progress & result section */}
      {activeJob && (
        <section className="card" aria-labelledby="stitch-result-heading">
          <h2 id="stitch-result-heading">
            <span>Stitch result</span>
            <span className="badge">
              {activeJob.stub ? "stub preview (#202 pending)" : activeJob.state}
            </span>
          </h2>

          {activeJob.stub && (
            <p className="stitch-notice">
              Control route for <code>kind: &quot;stitch&quot;</code> is not wired yet (#202 pending). Showing
              validated contract payload &amp; planned output preview; no file was written to disk.
            </p>
          )}

          {activeJob.error && (
            <p className="error" role="alert">
              {activeJob.error}
            </p>
          )}

          {!result && !activeJob.error && (
            <p className="muted">
              Job <code>{activeJob.id.slice(0, 8)}</code> is <strong>{activeJob.state}</strong>
              {typeof activeJob.progress === "number" ? ` (${Math.round(activeJob.progress * 100)}%)` : "…"}
            </p>
          )}

          {result && resultLinks && (
            <>
              <dl className="stitch-result-kv">
                <dt>Output path</dt>
                <dd data-testid="result-output-path">
                  <code>{result.output_path}</code>
                </dd>
                <dt>Counter N</dt>
                <dd>{result.n}</dd>
                {result.engine_used && (
                  <>
                    <dt>Panorama engine</dt>
                    <dd data-testid="result-engine-used">{result.engine_used}</dd>
                  </>
                )}
                {result.poses_path && (
                  <>
                    <dt>ASP poses sidecar</dt>
                    <dd data-testid="result-poses-path">
                      <code>{result.poses_path}</code>{" "}
                      <span className="muted">
                        (ready for Match Graph, Adjustments, Hybrid HITL &amp; Animation Clusters)
                      </span>
                    </dd>
                  </>
                )}
                <dt>Catalog</dt>
                <dd>{result.catalog_row ? "Registered" : "Skipped"}</dd>
              </dl>

              <div className="stitch-result-links">
                <a className="stitch-link-btn" href={resultLinks.review}>
                  Open in Review
                </a>
                <a className="stitch-link-btn" href={resultLinks.inspect}>
                  Compare in Inspect (A/B)
                </a>
                <a className="stitch-link-btn" href={resultLinks.catalog}>
                  Open Catalog / Search
                </a>
                <a className="stitch-link-btn" href={resultLinks.jobs}>
                  View Job Queue
                </a>
              </div>
            </>
          )}
        </section>
      )}

      {history.length > 0 && (
        <section className="card" aria-labelledby="stitch-history-heading">
          <h2 id="stitch-history-heading">Recent stitches (this session)</h2>
          <ul className="stitch-history">
            {history.map((job) => (
              <li key={job.id}>
                <span>
                  <code>{job.result?.output_path}</code>{" "}
                  {job.result?.engine_used && (
                    <span className="badge">{job.result.engine_used}</span>
                  )}
                  {job.stub && <span className="muted"> (stub)</span>}
                </span>
                <a className="stitch-link-btn" href="#/inspect">
                  Inspect
                </a>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
