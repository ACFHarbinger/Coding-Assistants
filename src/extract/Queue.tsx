import { isTerminalJobState, stemFromPath, type ExtractQueueJob } from "../extractApi";

function jobStateBadge(state: string): string {
  const s = state.toLowerCase();
  if (s === "succeeded") return "badge badge-ok";
  if (s === "failed" || s === "cancelled" || s === "interrupted") return "badge badge-error";
  if (s === "running" || s === "cancelling") return "badge badge-accent";
  return "badge badge-warn";
}

export interface QueueProps {
  queueJobs: ExtractQueueJob[];
  hasActiveJobs: boolean;
  onRefresh: () => void;
  onViewFrames: (jobId: string, fallbackMode?: string, known?: ExtractQueueJob) => void;
  onCancel: (jobId: string) => void;
}

export default function Queue({ queueJobs, hasActiveJobs, onRefresh, onViewFrames, onCancel }: QueueProps) {
  return (
    <section className="card">
        <h2>
          <span>3. Extract Queue</span>
          <span style={{ display: "inline-flex", gap: "0.4rem", alignItems: "center" }}>
            <span className="badge">{queueJobs.length} runs</span>
            {hasActiveJobs && <span className="badge badge-accent">Polling</span>}
            <button type="button" className="quiet sm" onClick={() => onRefresh()}>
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
                      onClick={() => void onViewFrames(job.id, job.mode_used || job.payload.mode, job)}
                    >
                      View Frames
                    </button>
                    {isActive && (
                      <button type="button" className="quiet sm" onClick={() => void onCancel(job.id)}>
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
  );
}
