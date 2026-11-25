import { useCallback, useEffect, useMemo, useState } from "react";
import FileBrowser from "../components/FileBrowser";
import {
  edgeKey,
  edgeLabel,
  effective,
  effectiveEnabled,
  fetchWorkspace,
  inspectAbHref,
  isEdited,
  isWeakEdge,
  pathFromHash,
  rerunStitch,
  saveAdjustments,
  validateFrameEdits,
  type WsEdge,
  type WsFrame,
} from "../stitch/workspaceContract";
import { setWorkspaceState, useWorkspaceField } from "../stitch/workspaceStore";
import "../stitch/stitch.css";

const NODE_GAP = 120;
const NODE_PAD_X = 64;

function basename(path: string): string {
  return path.split(/[\\/]/).pop() || path;
}

function CopyPath({ value }: { value: string }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
        await navigator.clipboard.writeText(value);
        setCopied(true);
      }
    } catch {
      // clipboard optional
    }
  };
  return (
    <>
      <code>{value}</code>{" "}
      <button type="button" className="quiet sm" onClick={() => void copy()}>
        {copied ? "Copied" : "Copy path"}
      </button>
    </>
  );
}

interface GraphNode {
  index: number;
  label: string;
  enabled: boolean;
}

function MatchGraph({
  nodes,
  edges,
  disabled,
  onToggle,
}: {
  nodes: GraphNode[];
  edges: WsEdge[];
  disabled: Set<string>;
  onToggle: (key: string) => void;
}) {
  const slotByIndex = useMemo(() => {
    const map = new Map<number, number>();
    nodes.forEach((n, slot) => map.set(n.index, slot));
    return map;
  }, [nodes]);

  const maxSpan = useMemo(() => {
    let best = 1;
    for (const e of edges) {
      const s1 = slotByIndex.get(e.src_index) ?? e.src_index;
      const s2 = slotByIndex.get(e.dst_index) ?? e.dst_index;
      best = Math.max(best, Math.abs(s2 - s1));
    }
    return best;
  }, [edges, slotByIndex]);

  // Size viewBox dynamically so even long skip edges (span >= 4) and their labels stay inside y >= 16.
  const liftFor = (span: number) => 28 + span * 34;
  const maxLift = liftFor(maxSpan);
  const nodeY = Math.max(150, maxLift + 42);
  const width = Math.max(240, Math.max(0, nodes.length - 1) * NODE_GAP + NODE_PAD_X * 2);
  const height = nodeY + 62;
  const xForSlot = (slot: number) => NODE_PAD_X + slot * NODE_GAP;

  return (
    <div className="stitch-graph-scroll">
      <svg
        role="img"
        aria-label="Match graph"
        data-testid="match-graph"
        viewBox={`0 0 ${width} ${height}`}
        width="100%"
        style={{ minWidth: Math.min(width, 640), maxWidth: width * 1.4, display: "block" }}
      >
        {edges.map((e) => {
          const key = edgeKey(e);
          const off = disabled.has(key);
          const weak = isWeakEdge(e);
          const s1 = slotByIndex.get(e.src_index) ?? e.src_index;
          const s2 = slotByIndex.get(e.dst_index) ?? e.dst_index;
          const x1 = xForSlot(s1);
          const x2 = xForSlot(s2);
          const span = Math.abs(s2 - s1);
          const lift = liftFor(span);
          const mid = (x1 + x2) / 2;
          const apexY = nodeY - lift;
          const colour = off ? "var(--muted)" : weak ? "var(--warn)" : "var(--success)";
          return (
            <g
              key={key}
              data-testid={`edge-${key}`}
              data-weak={weak ? "true" : "false"}
              data-disabled={off ? "true" : "false"}
              role="button"
              tabIndex={0}
              aria-label={`Edge ${key} ${edgeLabel(e)}${off ? " (disabled)" : ""}`}
              style={{ cursor: "pointer" }}
              onClick={() => onToggle(key)}
              onKeyDown={(ev) => {
                if (ev.key === "Enter" || ev.key === " ") {
                  ev.preventDefault();
                  onToggle(key);
                }
              }}
            >
              <path
                d={`M ${x1} ${nodeY} Q ${mid} ${nodeY - lift * 2} ${x2} ${nodeY}`}
                fill="none"
                stroke={colour}
                strokeWidth={weak ? 2.5 : 1.8}
                strokeDasharray={off || e.valid === false ? "5 4" : undefined}
                opacity={off ? 0.5 : 0.95}
              />
              <text
                x={mid}
                y={apexY - 6}
                textAnchor="middle"
                fontSize="10"
                fill={colour}
                stroke="var(--panel)"
                strokeWidth="3"
                paintOrder="stroke"
              >
                {edgeLabel(e)}
              </text>
            </g>
          );
        })}
        {nodes.map((n, slot) => (
          <g key={n.index} data-testid={`node-${n.index}`}>
            <circle
              cx={xForSlot(slot)}
              cy={nodeY}
              r={16}
              fill="var(--panel-raised)"
              stroke={n.enabled ? "var(--line-strong)" : "var(--danger)"}
              strokeWidth={2}
            />
            <text x={xForSlot(slot)} y={nodeY + 4} textAnchor="middle" fontSize="12" fill="var(--text)">
              {n.index}
            </text>
            <text x={xForSlot(slot)} y={nodeY + 34} textAnchor="middle" fontSize="9" fill="var(--muted)">
              {n.label}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}

export function StitchWorkspace() {
  const [pathDraft, setPathDraft] = useWorkspaceField("pathDraft");
  const [data] = useWorkspaceField("data");
  const [edits, setEdits] = useWorkspaceField("edits");
  const [disabledEdges, setDisabledEdges] = useWorkspaceField("disabledEdges");
  const [saved, setSaved] = useWorkspaceField("saved");
  const [rerun, setRerun] = useWorkspaceField("rerun");
  const [busy, setBusy] = useState<"" | "load" | "rerun">("");
  const [error, setError] = useState("");
  const [browsing, setBrowsing] = useState(false);

  const load = useCallback(async (path: string) => {
    const target = path.trim();
    if (!target) return;
    setBusy("load");
    setError("");
    try {
      const next = await fetchWorkspace(target);
      setWorkspaceState({
        pathDraft: next.output_path,
        data: next,
        edits: {},
        disabledEdges: [],
        saved: null,
        rerun: null,
      });
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Failed to load workspace.");
    } finally {
      setBusy("");
    }
  }, []);

  useEffect(() => {
    const onHash = () => {
      if (!window.location.hash.startsWith("#/stitch-workspace")) return;
      const fromHash = pathFromHash(window.location.hash);
      if (fromHash) void load(fromHash);
    };
    const fromHash = pathFromHash(window.location.hash);
    if (fromHash && fromHash !== data?.output_path) void load(fromHash);
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, [load]);

  const frames: WsFrame[] = useMemo(() => data?.adjustments?.frames ?? [], [data]);
  const edges = useMemo(() => data?.match_graph?.edges ?? [], [data]);
  const graphNodes: GraphNode[] = useMemo(() => {
    if (frames.length > 0) {
      return frames.map((f) => ({
        index: f.index,
        label: basename(f.path).slice(0, 14),
        enabled: effectiveEnabled(f, edits[f.index]),
      }));
    }
    const mgNodes = data?.match_graph?.nodes ?? [];
    if (mgNodes.length > 0) {
      return mgNodes.map((n) => ({
        index: n.index,
        label: `frame ${n.index}`,
        enabled: true,
      }));
    }
    const indices = new Set<number>();
    for (const e of edges) {
      indices.add(e.src_index);
      indices.add(e.dst_index);
    }
    return Array.from(indices)
      .sort((a, b) => a - b)
      .map((index) => ({ index, label: `frame ${index}`, enabled: true }));
  }, [frames, edits, data, edges]);

  const disabled = useMemo(() => new Set(disabledEdges), [disabledEdges]);
  const validation = useMemo(() => validateFrameEdits(frames, edits), [frames, edits]);
  const hasValidationErrors = validation.errors.length > 0;
  const dirty = frames.some((f) => isEdited(f, edits[f.index])) || disabledEdges.length > 0;

  const patchEdit = (index: number, patch: Partial<NonNullable<(typeof edits)[number]>>) =>
    setEdits((prev) => ({ ...prev, [index]: { ...prev[index], ...patch } }));
  const resetFrame = (index: number) =>
    setEdits((prev) => {
      const next = { ...prev };
      delete next[index];
      return next;
    });
  const toggleEdge = (key: string) =>
    setDisabledEdges((prev) => (prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key]));

  const handleRerun = async () => {
    if (!data || hasValidationErrors) return;
    setBusy("rerun");
    setError("");
    try {
      const table: Record<number, { dtx: number; dty: number; dscale: number; enabled: boolean }> = {};
      for (const f of frames) {
        const e = edits[f.index];
        table[f.index] = {
          dtx: effective(f, e, "dtx"),
          dty: effective(f, e, "dty"),
          dscale: effective(f, e, "dscale"),
          enabled: effectiveEnabled(f, e),
        };
      }
      const pairs = disabledEdges.map((k) => k.split("-").map(Number));
      const written = await saveAdjustments(data.output_path, table, pairs);
      setSaved(written);
      const result = await rerunStitch(written.adjustments_path);
      setRerun(result);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Re-run failed.");
    } finally {
      setBusy("");
    }
  };

  const abHref = data && rerun ? inspectAbHref(data.output_path, rerun.output_path) : null;
  const summary = data?.match_graph?.summary;

  return (
    <div className="stitch-screen">
      <section className="card" aria-labelledby="ws-load-heading">
        <h2 id="ws-load-heading">Stitch workspace</h2>
        <p className="muted">
          Inspect and correct an ASP panorama from its sidecars (<code>poses</code>, <code>match_graph</code>,{" "}
          <code>adjustments</code>). A re-run writes a new <code>_stitchN</code> output and never overwrites.
        </p>
        <form
          className="stitch-input-add"
          onSubmit={(ev) => {
            ev.preventDefault();
            void load(pathDraft);
          }}
        >
          <input
            type="text"
            aria-label="Stitched output path"
            placeholder="/path/to/name_stitch1.png"
            value={pathDraft}
            onChange={(ev) => setPathDraft(ev.target.value)}
          />
          <button
            type="button"
            className="quiet"
            aria-label="Browse for stitched output"
            disabled={busy !== ""}
            onClick={() => setBrowsing(true)}
          >
            Browse…
          </button>
          <button type="submit" disabled={busy !== "" || !pathDraft.trim()}>
            {busy === "load" ? "Loading…" : "Load"}
          </button>
        </form>
        {error && (
          <p className="stitch-notice" role="alert">
            {error}
          </p>
        )}
      </section>

      {data && (
        <>
          <section className="card" aria-labelledby="ws-graph-heading">
            <h2 id="ws-graph-heading">Match graph</h2>
            <p className="muted" data-testid="ws-output">
              Output: <CopyPath value={data.output_path} />
            </p>
            {summary && (
              <p className="muted" data-testid="ws-summary">
                {summary.valid_edges}/{summary.total_edges} valid edges · {summary.inlier_edges} inliers ·{" "}
                {summary.outlier_edges} outliers · mean residual {Number(summary.mean_residual_px ?? 0).toFixed(3)} px
              </p>
            )}
            {edges.length === 0 ? (
              <p className="stitch-info">No match graph sidecar for this output.</p>
            ) : (
              <>
                <MatchGraph nodes={graphNodes} edges={edges} disabled={disabled} onToggle={toggleEdge} />
                <p className="muted">
                  Click an edge to toggle it off (dashed grey). Warning colour marks rejected or outlier edges.
                </p>
                {disabledEdges.length > 0 && (
                  <p className="stitch-info" data-testid="ws-edge-note">
                    {disabledEdges.length} edge(s) disabled ({disabledEdges.join(", ")}). v1 records these in the new
                    adjustments file; the re-run composites from poses and does not re-solve the graph.
                  </p>
                )}
              </>
            )}
          </section>

          <section className="card" aria-labelledby="ws-table-heading">
            <h2 id="ws-table-heading">Per-frame offsets</h2>
            {data.adjustment_versions && data.adjustment_versions.length > 0 && (
              <p className="muted" style={{ fontSize: "0.84rem" }} data-testid="ws-versions">
                Saved versions: {data.adjustment_versions.join(", ")}
              </p>
            )}
            {frames.length === 0 ? (
              <p className="stitch-info">No adjustments sidecar for this output.</p>
            ) : (
              <table data-testid="ws-table" style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Frame</th>
                    <th>Base tx, ty, scale</th>
                    <th>dtx</th>
                    <th>dty</th>
                    <th>dscale</th>
                    <th>On</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {frames.map((f) => {
                    const e = edits[f.index];
                    return (
                      <tr key={f.index} data-testid={`row-${f.index}`} data-edited={isEdited(f, e) ? "true" : "false"}>
                        <td>{f.index}</td>
                        <td title={f.path}>{basename(f.path)}</td>
                        <td>
                          {f.base_tx.toFixed(1)}, {f.base_ty.toFixed(1)}, {f.base_scale.toFixed(3)}
                        </td>
                        {(["dtx", "dty", "dscale"] as const).map((field) => {
                          const invalid = validation.invalidCells.has(`${f.index}:${field}`);
                          return (
                            <td key={field}>
                              <input
                                type="text"
                                inputMode="decimal"
                                size={7}
                                aria-label={`${field} frame ${f.index}`}
                                aria-invalid={invalid || undefined}
                                className={invalid ? "stitch-ws-input-invalid" : undefined}
                                value={e?.[field] ?? String(f[field])}
                                onChange={(ev) => patchEdit(f.index, { [field]: ev.target.value })}
                              />
                            </td>
                          );
                        })}
                        <td>
                          <input
                            type="checkbox"
                            aria-label={`enabled frame ${f.index}`}
                            checked={effectiveEnabled(f, e)}
                            onChange={(ev) => patchEdit(f.index, { enabled: ev.target.checked })}
                          />
                        </td>
                        <td>
                          <button
                            type="button"
                            className="quiet sm"
                            aria-label={`Reset frame ${f.index}`}
                            disabled={!e}
                            onClick={() => resetFrame(f.index)}
                          >
                            Reset
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
            {hasValidationErrors && (
              <p className="error" role="alert" data-testid="ws-validation-error" style={{ marginTop: "0.6rem" }}>
                {validation.errors[0]}
              </p>
            )}
            <div className="stitch-result-links">
              <button
                type="button"
                disabled={busy !== "" || !dirty || hasValidationErrors || frames.length === 0}
                onClick={() => void handleRerun()}
              >
                {busy === "rerun" ? "Re-running…" : "Re-run"}
              </button>
              <button
                type="button"
                className="quiet"
                disabled={!dirty && !hasValidationErrors}
                onClick={() => {
                  setEdits({});
                  setDisabledEdges([]);
                }}
              >
                Reset all
              </button>
            </div>
          </section>

          {(saved || rerun) && (
            <section className="card" aria-labelledby="ws-result-heading">
              <h2 id="ws-result-heading">Before and after</h2>
              <dl className="stitch-result-kv">
                <dt>Before</dt>
                <dd data-testid="ws-before">
                  <CopyPath value={data.output_path} />
                </dd>
                {saved && (
                  <>
                    <dt>Adjustments (v{saved.version})</dt>
                    <dd data-testid="ws-saved">
                      <CopyPath value={saved.adjustments_path} />
                    </dd>
                  </>
                )}
                {rerun && (
                  <>
                    <dt>After</dt>
                    <dd data-testid="ws-after">
                      <CopyPath value={rerun.output_path} />
                      {typeof rerun.width === "number" && (
                        <span className="muted">
                          {" "}
                          ({rerun.width} × {rerun.height}, {rerun.enabled_frames}/{rerun.total_frames} frames)
                        </span>
                      )}
                    </dd>
                  </>
                )}
              </dl>
              {rerun && (
                <div className="stitch-result-links">
                  {abHref ? (
                    <a className="stitch-link-btn" href={abHref}>
                      Compare in Inspect (A/B)
                    </a>
                  ) : (
                    <p className="stitch-info" data-testid="ws-no-inspect">
                      These outputs are not under a Review media root, so Inspect cannot open them. Use the paths above
                      (Copy path).
                    </p>
                  )}
                  <button type="button" className="quiet" onClick={() => void load(rerun.output_path)}>
                    Load the new output
                  </button>
                </div>
              )}
            </section>
          )}
        </>
      )}

      {browsing && (
        <FileBrowser
          purpose="stitch-workspace"
          mode="file"
          kinds="image"
          title="Choose a stitched panorama (.png)"
          onPick={(paths) => {
            setBrowsing(false);
            if (paths[0]) {
              setPathDraft(paths[0]);
              void load(paths[0]);
            }
          }}
          onClose={() => setBrowsing(false)}
        />
      )}
    </div>
  );
}
