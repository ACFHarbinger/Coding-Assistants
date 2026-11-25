import { useEffect, useRef, useState, type DragEvent } from "react";
import { isTerminalJobState, stemFromPath, type ExtractJobParams, type ExtractQueueJob } from "../extractApi";
import { dirOf, fetchJobResult, listOutputs, absoluteUrl } from "../extractGalleryApi";
import { copyText, formatBytes } from "./galleryActions";
import { buildRecentLabel, loadHold, saveHold, type HoldEntry } from "./recentsStore";

function jobStateBadge(state: string): string {
  const s = state.toLowerCase();
  if (s === "succeeded") return "badge badge-ok";
  if (s === "failed" || s === "cancelled" || s === "interrupted") return "badge badge-error";
  if (s === "running" || s === "cancelling") return "badge badge-accent";
  return "badge badge-warn";
}

const DISMISS_KEY = "rp.desk.extract.queue.dismissed";

function loadDismissed(): string[] {
  try {
    const raw = window.localStorage.getItem(DISMISS_KEY);
    const parsed = raw ? (JSON.parse(raw) as unknown) : [];
    return Array.isArray(parsed) ? parsed.filter((x): x is string => typeof x === "string") : [];
  } catch {
    return [];
  }
}

function saveDismissed(ids: string[]): void {
  try { window.localStorage.setItem(DISMISS_KEY, JSON.stringify(ids.slice(-200))); } catch { /* ignore */ }
}

export const isExportJob = (job: ExtractQueueJob): boolean =>
  (job.payload as { action?: string }).action === "export";

export interface QueueProps {
  queueJobs: ExtractQueueJob[];
  hasActiveJobs: boolean;
  onRefresh: () => void;
  onViewFrames: (jobId: string, fallbackMode?: string, known?: ExtractQueueJob) => void;
  onCancel: (jobId: string) => void;
  /** Submit a config as a new job (retry, On Hold start). */
  onSubmitParams?: (params: ExtractJobParams, sourceKind?: "video" | "folder", gifFps?: number) => void;
  /** Load a job's config back into the controls. */
  onLoadConfig?: (params: Partial<ExtractJobParams>) => void;
  /** Current controls as job params; enables "Hold current settings". */
  currentParams?: () => ExtractJobParams | null;
  sourceKind?: "video" | "folder";
  gifFps?: number;
  busy?: boolean;
}

interface Rate { perSec: number; at: number; progress: number }
interface ExportResult { path: string; href: string | null; size?: number }

export default function Queue({
  queueJobs, hasActiveJobs, onRefresh, onViewFrames, onCancel,
  onSubmitParams, onLoadConfig, currentParams, sourceKind = "video", gifFps = 12, busy = false,
}: QueueProps) {
  const [dismissed, setDismissed] = useState<string[]>(() => loadDismissed());
  const [hold, setHold] = useState<HoldEntry[]>(() => loadHold());
  const [rates, setRates] = useState<Record<string, Rate>>({});
  const [exports, setExports] = useState<Record<string, ExportResult>>({});
  const [note, setNote] = useState("");
  const dragFrom = useRef<number | null>(null);
  const fetchedExports = useRef<Set<string>>(new Set());

  // Speed: percent per second between polls (running jobs only).
  useEffect(() => {
    setRates((prev) => {
      const next: Record<string, Rate> = {};
      const now = Date.now();
      for (const job of queueJobs) {
        if (job.state !== "running" || job.progress === null) continue;
        const before = prev[job.id];
        if (!before) {
          const started = job.started ? Date.parse(job.started) : NaN;
          const secs = Number.isFinite(started) ? (now - started) / 1000 : 0;
          next[job.id] = { perSec: secs > 1 ? job.progress / secs : 0, at: now, progress: job.progress };
        } else if (job.progress > before.progress && now > before.at) {
          next[job.id] = { perSec: (job.progress - before.progress) / ((now - before.at) / 1000), at: now, progress: job.progress };
        } else {
          next[job.id] = before;
        }
      }
      return next;
    });
  }, [queueJobs]);

  // Finished export jobs: resolve the result file and a link to it.
  useEffect(() => {
    for (const job of queueJobs) {
      if (!isExportJob(job) || job.state !== "succeeded" || fetchedExports.current.has(job.id)) continue;
      fetchedExports.current.add(job.id);
      void (async () => {
        try {
          const inline = (job as unknown as { result?: Record<string, unknown> | null }).result;
          const result = inline ?? (await fetchJobResult(job.id));
          const path = typeof result?.output_path === "string" ? result.output_path : "";
          if (!path) return;
          let href: string | null = null;
          try {
            const listing = await listOutputs(dirOf(path));
            href = absoluteUrl(listing.items.find((i) => i.path === path || i.name === path.split(/[\\/]/).pop())?.url);
          } catch { /* path only */ }
          setExports((prev) => ({ ...prev, [job.id]: { path, href, size: typeof result?.size_bytes === "number" ? result.size_bytes : undefined } }));
        } catch {
          fetchedExports.current.delete(job.id);
        }
      })();
    }
  }, [queueJobs]);

  const shown = queueJobs.filter((j) => !dismissed.includes(j.id));
  const running = shown.filter((j) => j.state === "running" || j.state === "cancelling");
  const pending = shown.filter((j) => !isTerminalJobState(j.state) && j.state !== "running" && j.state !== "cancelling");
  const finished = shown.filter((j) => isTerminalJobState(j.state));

  const dismiss = (ids: string[]) => {
    const next = Array.from(new Set([...dismissed, ...ids]));
    setDismissed(next);
    saveDismissed(next);
  };

  const holdCurrent = () => {
    const params = currentParams?.();
    if (!params) { setNote("Pick a source first."); return; }
    const entry: HoldEntry = {
      id: `hold-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 5)}`,
      label: buildRecentLabel(params),
      params, source_kind: sourceKind, gif_fps: gifFps,
    };
    setHold(saveHold([...hold, entry]));
    setNote(`Added to On Hold (${hold.length + 1}).`);
  };

  const startHold = (entry: HoldEntry) => {
    onSubmitParams?.(entry.params, entry.source_kind, entry.gif_fps);
    setHold(saveHold(hold.filter((h) => h.id !== entry.id)));
  };

  const startAll = () => {
    for (const entry of hold) onSubmitParams?.(entry.params, entry.source_kind, entry.gif_fps);
    setHold(saveHold([]));
  };

  const move = (from: number, to: number) => {
    if (to < 0 || to >= hold.length || from === to) return;
    const next = hold.slice();
    const [item] = next.splice(from, 1);
    next.splice(to, 0, item);
    setHold(saveHold(next));
  };

  const onDrop = (e: DragEvent, to: number) => {
    e.preventDefault();
    if (dragFrom.current !== null) move(dragFrom.current, to);
    dragFrom.current = null;
  };

  const renderJob = (job: ExtractQueueJob) => {
    const hasNumericProgress = job.progress !== null;
    const pct = hasNumericProgress ? Math.round((job.progress as number) * 100) : null;
    const barPct = pct !== null ? pct : job.state === "running" || job.state === "cancelling" ? 50 : 0;
    const isActive = !isTerminalJobState(job.state);
    const exporting = isExportJob(job);
    const rate = rates[job.id];
    const speed =
      job.state === "running" && rate && rate.perSec > 0 && job.progress !== null
        ? ` · ${(rate.perSec * 100).toFixed(1)}%/s · ETA ${Math.max(0, Math.round((1 - job.progress) / rate.perSec))}s`
        : "";
    const failed = job.state === "failed" || job.state === "interrupted";
    const out = exports[job.id];
    const fmt = (job.payload as { format?: string }).format;
    return (
      <article key={job.id} className="card" style={{ marginTop: 0, padding: "0.75rem" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
          <strong>{stemFromPath(job.payload.source || job.id)}</strong>
          <span style={{ display: "inline-flex", gap: "0.35rem", alignItems: "center" }}>
            {exporting && <span className="badge">export{fmt ? ` ${fmt.toUpperCase()}` : ""}</span>}
            {job.mode_used && !exporting && <span className="badge">{job.mode_used}</span>}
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
          {speed}
        </p>
        {exporting && out && (
          <p style={{ fontSize: "0.84rem", margin: "0 0 0.45rem", wordBreak: "break-all" }}>
            Result:{" "}
            {out.href ? <a href={out.href} target="_blank" rel="noreferrer">{out.path.split(/[\\/]/).pop()}</a> : <code>{out.path}</code>}
            {out.size ? ` (${formatBytes(out.size)})` : ""}{" "}
            <button type="button" className="quiet sm" aria-label={`Copy result path of ${job.id}`} onClick={() => void copyText(out.path)}>Copy path</button>
          </p>
        )}
        <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap" }}>
          {!exporting && (
            <button type="button" className="quiet sm" onClick={() => void onViewFrames(job.id, job.mode_used || job.payload.mode, job)}>
              View Frames
            </button>
          )}
          {isActive && (
            <button type="button" className="quiet sm" onClick={() => void onCancel(job.id)}>Cancel</button>
          )}
          {onLoadConfig && !exporting && (
            <button type="button" className="quiet sm" aria-label={`Load config of ${job.id}`} onClick={() => onLoadConfig(job.payload)}>Load Config</button>
          )}
          {failed && onSubmitParams && !exporting && job.payload.source && (
            <button
              type="button"
              className="quiet sm"
              aria-label={`Retry ${job.id}`}
              disabled={busy}
              onClick={() => onSubmitParams(job.payload as ExtractJobParams, sourceKind, gifFps)}
            >
              Retry
            </button>
          )}
          {!isActive && (
            <button type="button" className="quiet sm" aria-label={`Remove ${job.id}`} onClick={() => dismiss([job.id])}>Remove</button>
          )}
        </div>
      </article>
    );
  };

  const section = (title: string, list: ExtractQueueJob[]) =>
    list.length === 0 ? null : (
      <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
        <h3 style={{ margin: "0.4rem 0 0", fontSize: "0.9rem" }}>{title} ({list.length})</h3>
        {list.map(renderJob)}
      </div>
    );

  return (
    <section className="card">
      <h2>
        <span>3. Extract Queue</span>
        <span style={{ display: "inline-flex", gap: "0.4rem", alignItems: "center" }}>
          <span className="badge">{queueJobs.length} runs</span>
          {hasActiveJobs && <span className="badge badge-accent">Polling</span>}
          <button type="button" className="quiet sm" onClick={() => onRefresh()}>Refresh</button>
          <button type="button" className="quiet sm" disabled={finished.length === 0} onClick={() => dismiss(finished.map((j) => j.id))}>
            Clear Finished
          </button>
          <a href="#/jobs" style={{ fontSize: "0.82rem" }}>Job Queue</a>
        </span>
      </h2>

      {(currentParams || hold.length > 0) && (
        <div style={{ marginBottom: "0.75rem" }}>
          <div style={{ display: "flex", gap: "0.4rem", alignItems: "center", flexWrap: "wrap" }}>
            <strong style={{ fontSize: "0.9rem" }}>On Hold ({hold.length})</strong>
            {currentParams && (
              <button type="button" className="quiet sm" onClick={holdCurrent}>Hold Current Settings</button>
            )}
            <button type="button" className="quiet sm" disabled={hold.length === 0 || !onSubmitParams || busy} onClick={startAll}>Start All</button>
            <button type="button" className="quiet sm" disabled={hold.length === 0} onClick={() => setHold(saveHold([]))}>Clear On Hold</button>
            {note && <span className="muted" style={{ fontSize: "0.8rem" }}>{note}</span>}
          </div>
          {hold.length === 0 ? (
            <p className="muted" style={{ fontSize: "0.84rem" }}>Nothing on hold. Hold the current settings to line runs up, reorder them, then start.</p>
          ) : (
            <ol style={{ listStyle: "none", padding: 0, margin: "0.4rem 0 0", display: "flex", flexDirection: "column", gap: "0.3rem" }}>
              {hold.map((entry, i) => (
                <li
                  key={entry.id}
                  draggable
                  onDragStart={() => { dragFrom.current = i; }}
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={(e) => onDrop(e, i)}
                  style={{ display: "flex", gap: "0.35rem", alignItems: "center", flexWrap: "wrap", padding: "0.3rem 0.5rem", border: "1px solid var(--line)", borderRadius: "var(--radius)" }}
                >
                  <span style={{ flex: "1 1 220px", fontSize: "0.84rem" }}>{i + 1}. {entry.label}</span>
                  <button type="button" className="quiet sm" aria-label={`Move ${entry.label} up`} disabled={i === 0} onClick={() => move(i, i - 1)}>Up</button>
                  <button type="button" className="quiet sm" aria-label={`Move ${entry.label} down`} disabled={i === hold.length - 1} onClick={() => move(i, i + 1)}>Down</button>
                  <button type="button" className="quiet sm" aria-label={`Start held ${entry.label}`} disabled={!onSubmitParams || busy} onClick={() => startHold(entry)}>Start</button>
                  {onLoadConfig && (
                    <button type="button" className="quiet sm" aria-label={`Load held config ${entry.label}`} onClick={() => onLoadConfig(entry.params)}>Load</button>
                  )}
                  <button type="button" className="quiet sm" aria-label={`Remove held ${entry.label}`} onClick={() => setHold(saveHold(hold.filter((h) => h.id !== entry.id)))}>Remove</button>
                </li>
              ))}
            </ol>
          )}
        </div>
      )}

      {shown.length === 0 ? (
        <p className="muted">No extract runs queued yet. Pick a source and click Extract Range.</p>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
          {section("Running", running)}
          {section("Pending", pending)}
          {section("Finished", finished)}
        </div>
      )}
    </section>
  );
}
