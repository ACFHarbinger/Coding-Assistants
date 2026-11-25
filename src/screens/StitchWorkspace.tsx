import { useCallback, useEffect, useMemo, useState } from "react";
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
  type WsEdge,
  type WsFrame,
} from "../stitch/workspaceContract";
import { setWorkspaceState, useWorkspaceField } from "../stitch/workspaceStore";
import "../stitch/stitch.css";

const NODE_GAP = 120;
const NODE_Y = 190;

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

function MatchGraph({
  frames,
  edges,
  disabled,
  onToggle,
}: {
  frames: WsFrame[];
  edges: WsEdge[];
  disabled: Set<string>;
  onToggle: (key: string) => void;
}) {
  const width = Math.max(240, (frames.length - 1) * NODE_GAP + 120);
  const height = 260;
  const x = (i: number) => 60 + i * NODE_GAP;
  return (
    <svg
      role="img"
      aria-label="Match graph"
      data-testid="match-graph"
      viewBox={`0 0 ${width} ${height}`}
      width="100%"
      style={{ maxWidth: width * 1.4, overflow: "visible" }}
    >
      {edges.map((e) => {
        const key = edgeKey(e);
        const off = disabled.has(key);
        const weak = isWeakEdge(e);
        const x1 = x(e.src_index);
        const x2 = x(e.dst_index);
        const lift = 30 + Math.abs(e.dst_index - e.src_index) * 38;
        const mid = (x1 + x2) / 2;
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
              d={`M ${x1} ${NODE_Y} Q ${mid} ${NODE_Y - lift * 2} ${x2} ${NODE_Y}`}
              fill="none"
              stroke={colour}
              strokeWidth={weak ? 2.5 : 1.8}
              strokeDasharray={off || e.valid === false ? "5 4" : undefined}
              opacity={off ? 0.5 : 0.95}
            />
            <text x={mid} y={NODE_Y - lift - 4} textAnchor="middle" fontSize="10" fill={colour}>
              {edgeLabel(e)}
            </text>
          </g>
        );
      })}
      {frames.map((f, i) => (
        <g key={f.index} data-testid={`node-${f.index}`}>
          <circle
            cx={x(i)}
            cy={NODE_Y}
            r={16}
            fill="var(--panel-raised)"
            stroke={f.enabled ? "var(--line-strong)" : "var(--danger)"}
            strokeWidth={2}
          />
          <text x={x(i)} y={NODE_Y + 4} textAnchor="middle" fontSize="12" fill="var(--text)">
            {f.index}
          </text>
          <text x={x(i)} y={NODE_Y + 34} textAnchor="middle" fontSize="9" fill="var(--muted)">
            {basename(f.path).slice(0, 14)}
          </text>
        </g>
      ))}
    </svg>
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [load]);

  const frames = useMemo(() => data?.adjustments?.frames ?? [], [data]);
  const edges = useMemo(() => data?.match_graph?.edges ?? [], [data]);
  const disabled = useMemo(() => new Set(disabledEdges), [disabledEdges]);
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
    if (!data) return;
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
                <MatchGraph frames={frames} edges={edges} disabled={disabled} onToggle={toggleEdge} />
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
                        {(["dtx", "dty", "dscale"] as const).map((field) => (
                          <td key={field}>
                            <input
                              type="text"
                              inputMode="decimal"
                              size={7}
                              aria-label={`${field} frame ${f.index}`}
                              value={e?.[field] ?? String(f[field])}
                              onChange={(ev) => patchEdit(f.index, { [field]: ev.target.value })}
                            />
                          </td>
                        ))}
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
            <div className="stitch-result-links">
              <button type="button" disabled={busy !== "" || !dirty} onClick={() => void handleRerun()}>
                {busy === "rerun" ? "Re-running…" : "Re-run"}
              </button>
              <button
                type="button"
                className="quiet"
                disabled={!dirty}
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
    </div>
  );
}
