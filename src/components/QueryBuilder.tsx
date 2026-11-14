import { useCallback, useEffect, useId, useMemo, useState, type ReactNode } from "react";
import { previewQuery } from "../pipelineQueryApi";
import {
  emptyQueryDraft,
  loadPresetsFromStorage,
  savePresetsToStorage,
} from "../pipelineQueryMock";
import type {
  CompiledQuery,
  DeskRole,
  LockedChip,
  QueryPreviewResponse,
  TagQueryDraft,
} from "../pipelineQueryTypes";

const SOURCES = ["danbooru", "gelbooru", "reddit_booru"] as const;

function badgeClass(badge: string): string {
  if (badge === "age") return "badge badge-error";
  if (badge === "character") return "badge badge-warn";
  if (badge === "style-artist") return "badge badge-accent";
  return "badge";
}

export interface QueryBuilderProps {
  mode: "crawl" | "search";
  role: DeskRole;
  source: string;
  onSourceChange: (source: string) => void;
  query: TagQueryDraft;
  onQueryChange: (next: TagQueryDraft) => void;
  styleFilter: boolean;
  onStyleFilterChange?: (on: boolean) => void;
  showDropStats?: boolean;
  onPreview?: (body: QueryPreviewResponse) => void;
}

export function QueryBuilder({
  mode,
  role,
  source,
  onSourceChange,
  query,
  onQueryChange,
  styleFilter,
  onStyleFilterChange,
  showDropStats = false,
  onPreview,
}: QueryBuilderProps) {
  const includeId = useId();
  const [includeText, setIncludeText] = useState("");
  const [excludeText, setExcludeText] = useState("");
  const [preview, setPreview] = useState<QueryPreviewResponse | null>(null);
  const [previewError, setPreviewError] = useState("");
  const [showEffective, setShowEffective] = useState(false);
  const [presetLabel, setPresetLabel] = useState("");
  const [presets, setPresets] = useState(loadPresetsFromStorage);
  const [busy, setBusy] = useState(false);
  const partnerLocked = role === "partner";

  const refreshPreview = useCallback(async () => {
    setBusy(true);
    try {
      const body = await previewQuery({ source, query, style_filter: styleFilter, role });
      setPreview(body);
      setPreviewError("");
      onPreview?.(body);
    } catch (reason: unknown) {
      // Unreachable desk, auth failure or server error: say so. Stale or
      // absent preview must never present as the current effective policy.
      setPreview(null);
      setPreviewError(reason instanceof Error ? reason.message : "preview unavailable");
    } finally {
      setBusy(false);
    }
  }, [onPreview, query, role, source, styleFilter]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void refreshPreview();
    }, 200);
    return () => window.clearTimeout(timer);
  }, [refreshPreview]);

  const lockedChips = useMemo(() => {
    const fromApi = preview?.effective.locked_excludes ?? [];
    const perm = fromApi.filter((c) => !c.removable);
    const apiJobs = new Set(fromApi.filter((c) => c.removable).map((c) => c.tag));
    const localJobs: LockedChip[] = query.exclude
      .filter((tag) => !apiJobs.has(tag) && !perm.some((p) => p.tag === tag))
      .map((tag) => ({
        tag,
        badge: "job" as const,
        locked: false,
        reason: "transient exclude",
        removable: true,
      }));
    return [...perm, ...fromApi.filter((c) => c.removable), ...localJobs];
  }, [preview, query.exclude]);
  const compiled: CompiledQuery | null = preview?.compiled ?? null;

  const removableJob = useMemo(
    () => lockedChips.filter((c) => c.removable && !partnerLocked),
    [lockedChips, partnerLocked],
  );

  const addTag = (field: "include" | "exclude", raw: string) => {
    const tag = raw.trim().replace(/_/g, " ");
    if (!tag) return;
    if (field === "include") {
      onQueryChange({ ...query, include: [...query.include, tag] });
    } else {
      onQueryChange({ ...query, exclude: [...query.exclude, tag] });
    }
  };

  const removeJobChip = (chip: LockedChip) => {
    if (!chip.removable || partnerLocked) return;
    onQueryChange({
      ...query,
      exclude: query.exclude.filter((t) => t !== chip.tag),
    });
  };

  const removeInclude = (tag: string) => {
    if (partnerLocked) return;
    onQueryChange({ ...query, include: query.include.filter((t) => t !== tag) });
  };

  const savePreset = () => {
    if (partnerLocked || !presetLabel.trim()) return;
    const id = `preset-${Date.now()}`;
    const next = [...presets, { id, label: presetLabel.trim(), query, source }];
    setPresets(next);
    savePresetsToStorage(next);
    setPresetLabel("");
  };

  const loadPreset = (id: string) => {
    if (partnerLocked) return;
    const hit = presets.find((p) => p.id === id);
    if (!hit) return;
    onQueryChange(hit.query);
    onSourceChange(hit.source);
  };

  return (
    <div className="query-builder">
      <section className="card">
        <h2>Tag query</h2>
        <p className="muted">
          {mode === "crawl"
            ? "Transient crawl tags union with permanent §10.2–§10.4 excludes."
            : "Catalog search uses the same effective union as crawl (#154)."}
        </p>
        <div className="form-row">
          <label htmlFor={`${includeId}-source`}>Source</label>
          <select
            id={`${includeId}-source`}
            value={source}
            disabled={partnerLocked}
            onChange={(e) => onSourceChange(e.target.value)}
          >
            {SOURCES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>

        <QuerySection
          label="Include tags"
          content={
            <>
              <ChipRow
                content={
                  <>
                    {query.include.map((tag) => (
                      <Chip
                        key={tag}
                        badge="job"
                        locked={false}
                        reason="transient include"
                        content={
                          <>
                            {tag}
                            {!partnerLocked && (
                              <button type="button" className="chip-remove" aria-label={`Remove ${tag}`} onClick={() => removeInclude(tag)}>
                                ×
                              </button>
                            )}
                          </>
                        }
                      />
                    ))}
                  </>
                }
              />
              {!partnerLocked && (
                <div className="chip-input-row">
                  <input
                    type="text"
                    placeholder="Add include tag"
                    value={includeText}
                    onChange={(e) => setIncludeText(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        addTag("include", includeText);
                        setIncludeText("");
                      }
                    }}
                  />
                  <button type="button" className="quiet sm" aria-label="Add include tag" onClick={() => { addTag("include", includeText); setIncludeText(""); }}>
                    Add
                  </button>
                </div>
              )}
            </>
          }
        />

        <QuerySection
          label="Effective excludes"
          content={
            <>
              <ChipRow
                content={
                  <>
                    {lockedChips.map((chip) => (
                      <Chip
                        key={`${chip.badge}-${chip.tag}`}
                        badge={chip.badge}
                        locked={chip.locked}
                        reason={chip.reason}
                        content={
                          <>
                            −{chip.tag}
                            {chip.removable && !partnerLocked && (
                              <button
                                type="button"
                                className="chip-remove"
                                aria-label={`Remove ${chip.tag}`}
                                onClick={() => removeJobChip(chip)}
                              >
                                ×
                              </button>
                            )}
                          </>
                        }
                      />
                    ))}
                  </>
                }
              />
              {!partnerLocked && (
                <div className="chip-input-row">
                  <input
                    type="text"
                    placeholder="Add job exclude"
                    value={excludeText}
                    onChange={(e) => setExcludeText(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        addTag("exclude", excludeText);
                        setExcludeText("");
                      }
                    }}
                  />
                  <button type="button" className="quiet sm" aria-label="Add job exclude" onClick={() => { addTag("exclude", excludeText); setExcludeText(""); }}>
                    Add
                  </button>
                </div>
              )}
              {partnerLocked && (
                <p className="muted">Partner view: locked policy chips are read-only.</p>
              )}
            </>
          }
        />
      </section>

      <section className="card">
        <h2>Locked rules</h2>
        <table className="data-table compact">
          <thead>
            <tr>
              <th>Rule</th>
              <th>State</th>
              <th>Notes</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Artist block (§10.3)</td>
              <td>
                <span className={styleFilter ? "badge badge-ok" : "badge badge-warn"}>
                  {styleFilter ? "ON" : "OFF"}
                </span>
              </td>
              <td className="muted">
                {onStyleFilterChange && !partnerLocked ? (
                  <label className="inline-check">
                    <input
                      type="checkbox"
                      checked={styleFilter}
                      onChange={(e) => onStyleFilterChange(e.target.checked)}
                    />
                    Owner may enable for crawl jobs
                  </label>
                ) : (
                  "Locked OFF for this desk session"
                )}
              </td>
            </tr>
            <tr>
              <td>Age hard deny (§10.2)</td>
              <td><span className="badge badge-error">ON</span></td>
              <td className="muted">Always unioned; not removable</td>
            </tr>
            <tr>
              <td>Character block (§10.4)</td>
              <td><span className="badge badge-warn">ON</span></td>
              <td className="muted">Site-scoped blocks unioned</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section className="card">
        <h2>Presets</h2>
        <ChipRow
          content={
            <>
              {presets.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  className="badge"
                  disabled={partnerLocked}
                  onClick={() => loadPreset(p.id)}
                  title={p.source}
                >
                  {p.label}
                </button>
              ))}
            </>
          }
        />
        {!partnerLocked && (
          <div className="chip-input-row" style={{ marginTop: "0.65rem" }}>
            <input
              type="text"
              aria-label="Preset name"
              placeholder="Preset name"
              value={presetLabel}
              onChange={(e) => setPresetLabel(e.target.value)}
            />
            <button type="button" className="quiet sm" disabled={!presetLabel.trim()} onClick={savePreset}>
              Save preset
            </button>
            <button type="button" className="quiet sm" onClick={() => onQueryChange(emptyQueryDraft())}>
              Reset query
            </button>
          </div>
        )}
      </section>

      <section className="card">
        {previewError && (
          <p className="badge badge-error" role="alert">
            Query preview unavailable: {previewError}. The counts, drop stats
            and locked rules below are not current.
          </p>
        )}
        <p className="effective-query-meta" style={{ display: "flex", alignItems: "center", gap: "0.75rem", flexWrap: "wrap" }}>
          <span>
            {preview?.preview_scope === "catalog" ? "Catalog matches: " : "Preview count: "}
            <strong>{preview?.preview_count ?? "—"}</strong>
            {preview?.preview_scope === "catalog" && (
              <span className="muted"> (local catalog; source listing not queried)</span>
            )}
            {preview?.preview_scope !== "catalog" && compiled?.count_upper_bound_only && (
              <span className="muted"> (upper bound — client-side filters may reduce further)</span>
            )}
          </span>
          <button type="button" className="quiet sm" onClick={() => setShowEffective((v) => !v)} aria-expanded={showEffective}>
            {showEffective ? "Hide" : "Show"} effective query
          </button>
          <button type="button" className="quiet sm" disabled={busy} onClick={() => void refreshPreview()}>
            Refresh
          </button>
        </p>
        {showEffective && compiled && (
          <EffectiveQueryPanel compiled={compiled} removableCount={removableJob.length} />
        )}
      </section>

      {showDropStats && preview && (
        <section className="card">
          <h2>Drop stats (dry-run)</h2>
          <table className="data-table compact">
            <thead>
              <tr>
                <th>Reason</th>
                <th>Count</th>
              </tr>
            </thead>
            <tbody>
              {preview.drop_stats.map((row) => (
                <tr key={row.reason}>
                  <td>{row.reason}</td>
                  <td>{row.count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </div>
  );
}

function QuerySection({ label, content }: { label: string; content?: ReactNode }) {
  return (
    <div className="query-section" style={{ marginTop: "0.85rem" }}>
      <h3 style={{ fontSize: "0.92rem", marginBottom: "0.35rem" }}>{label}</h3>
      {content}
    </div>
  );
}

function ChipRow({ content }: { content?: ReactNode }) {
  return (
    <div className="chip-row" role="list">
      {content}
    </div>
  );
}

function Chip(props: {
  badge: string;
  locked: boolean;
  reason: string;
  content?: ReactNode;
}) {
  const { content } = props;
  return (
    <span
      className={`query-chip ${props.locked ? "query-chip-locked" : ""}`}
      role="listitem"
      title={props.reason}
    >
      <span className={badgeClass(props.badge)}>{props.badge}</span>
      {content}
    </span>
  );
}

function EffectiveQueryPanel(props: { compiled: CompiledQuery; removableCount: number }) {
  const { compiled } = props;
  return (
    <div className="effective-panels" style={{ marginTop: "0.75rem" }}>
      <article className="card">
        <h3>Sent to source</h3>
        <code className="query-block">{compiled.sent || "(empty)"}</code>
        {compiled.sent_native_parts.length > 0 && (
          <p className="muted">Native parts: {compiled.sent_native_parts.join(" · ")}</p>
        )}
        <p className="muted">Tag slots: {compiled.tag_slots}</p>
      </article>
      <article className="card">
        <h3>Client-side only</h3>
        {compiled.client_side.length === 0 ? (
          <p className="muted">None</p>
        ) : (
          <ul>
            {compiled.client_side.map((c, i) => (
              <li key={`${c.text}-${i}`}>
                <span className={badgeClass(c.badge)}>{c.badge}</span> {c.text}{" "}
                <span className="muted">({c.kind})</span>
              </li>
            ))}
          </ul>
        )}
      </article>
      <article className="card">
        <h3>Post-download checks</h3>
        <ul>
          {compiled.post_download_checks.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </article>
    </div>
  );
}