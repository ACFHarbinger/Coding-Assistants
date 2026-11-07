import { useCallback, useEffect, useState } from "react";
import { getJson } from "../api";
import { Bars } from "../components/Bars";

interface PipelineStep {
  id: string;
  label: string;
  state: string;
  detail: string;
}

interface OverviewBody {
  jobs: { pending: number; ready_for_batch: number; kept: number; rejected: number };
  sets: number;
  drafts: number;
  prompts: number;
  pipeline: PipelineStep[];
}

function stepBadgeClass(state: string): string {
  const s = state.toLowerCase();
  if (s.includes("ok") || s.includes("ready") || s.includes("pass") || s.includes("present") || s.includes("kept")) {
    return "badge badge-ok";
  }
  if (s.includes("warn") || s.includes("pending") || s.includes("wait")) {
    return "badge badge-warn";
  }
  if (s.includes("err") || s.includes("fail") || s.includes("missing")) {
    return "badge badge-error";
  }
  return "badge badge-accent";
}

export function Overview() {
  const [body, setBody] = useState<OverviewBody | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    setError("");
    getJson<OverviewBody>("/overview")
      .then(setBody)
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "overview failed"))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <p className="error">{error}</p>;
  if (!body) return <p className="muted">Loading the pipeline.</p>;

  const totalJobs = body.jobs.pending + body.jobs.ready_for_batch + body.jobs.kept + body.jobs.rejected;
  const pct = (value: number) => (totalJobs > 0 ? `${Math.round((value / totalJobs) * 100)}%` : "0%");

  return (
    <div>
      <div className="stat-grid" aria-label="Desk summary metrics">
        <a href="#/review" className="stat-card">
          <span className="stat-label">Pending jobs</span>
          <span className="stat-value">{body.jobs.pending}</span>
          <span className="stat-sub">Awaiting human review</span>
        </a>
        <a href="#/review" className="stat-card">
          <span className="stat-label">Ready for batch</span>
          <span className="stat-value">{body.jobs.ready_for_batch}</span>
          <span className="stat-sub">Probed &amp; command ready</span>
        </a>
        <a href="#/review" className="stat-card">
          <span className="stat-label">Kept assets</span>
          <span className="stat-value">{body.jobs.kept}</span>
          <span className="stat-sub">Approved by owner</span>
        </a>
        <a href="#/review" className="stat-card">
          <span className="stat-label">Rejected</span>
          <span className="stat-value">{body.jobs.rejected}</span>
          <span className="stat-sub">Filtered out</span>
        </a>
        <a href="#/curate" className="stat-card">
          <span className="stat-label">Curation sets</span>
          <span className="stat-value">{body.sets}</span>
          <span className="stat-sub">Inbox / kept / rejected</span>
        </a>
        <a href="#/drafts" className="stat-card">
          <span className="stat-label">Scratch drafts</span>
          <span className="stat-value">{body.drafts}</span>
          <span className="stat-sub">Unqueued prompt ideas</span>
        </a>
        <a href="#/library" className="stat-card">
          <span className="stat-label">Prompt files</span>
          <span className="stat-value">{body.prompts}</span>
          <span className="stat-sub">Checked-in recipes</span>
        </a>
      </div>

      <div className="grid">
        <section className="card">
          <h2>
            <span>Pipeline</span>
            <button type="button" className="quiet sm" disabled={loading} onClick={load}>
              {loading ? "Refreshing…" : "Refresh"}
            </button>
          </h2>
          <ul className="plain">
            {body.pipeline.map((step, index) => (
              <li key={step.id}>
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.5rem" }}>
                  <div>
                    <span className="muted" style={{ fontSize: "0.76rem", marginRight: "0.4rem" }}>
                      {String(index + 1).padStart(2, "0")}
                    </span>
                    <strong>{step.label}</strong>
                  </div>
                  <span className={stepBadgeClass(step.state)}>{step.state}</span>
                </div>
                <div className="muted" style={{ fontSize: "0.86rem", marginTop: "0.2rem" }}>
                  {step.detail}
                </div>
              </li>
            ))}
          </ul>
        </section>

        <section className="card">
          <h2>
            <span>Review queue</span>
            <span className="badge">{totalJobs} total jobs</span>
          </h2>
          <p>
            {body.jobs.pending} pending, {body.jobs.ready_for_batch} ready for a batch, {body.jobs.kept} kept,{" "}
            {body.jobs.rejected} rejected.
          </p>
          <p>
            {body.sets} curation sets, {body.drafts} drafts, {body.prompts} prompt files.
          </p>
          {totalJobs > 0 && (
            <>
              <div className="progress-track" title="Job status distribution">
                <div className="progress-fill ok" style={{ width: pct(body.jobs.kept) }} title={`Kept: ${body.jobs.kept}`} />
                <div className="progress-fill warn" style={{ width: pct(body.jobs.ready_for_batch) }} title={`Ready: ${body.jobs.ready_for_batch}`} />
                <div className="progress-fill" style={{ width: pct(body.jobs.pending) }} title={`Pending: ${body.jobs.pending}`} />
                <div className="progress-fill danger" style={{ width: pct(body.jobs.rejected) }} title={`Rejected: ${body.jobs.rejected}`} />
              </div>
              <Bars
                rows={[
                  { label: "pending", value: body.jobs.pending },
                  { label: "ready", value: body.jobs.ready_for_batch },
                  { label: "kept", value: body.jobs.kept },
                  { label: "rejected", value: body.jobs.rejected },
                ]}
              />
            </>
          )}
          <p className="muted">
            Generation stays your run. Probe records a command. It does not start ComfyUI, and a model does not approve an image.
          </p>
          <div className="row compact" style={{ marginTop: "0.85rem" }}>
            <a href="#/gallery" className="badge badge-accent">Gallery</a>
            <a href="#/blind" className="badge badge-accent">Blind pairs</a>
            <a href="#/review" className="badge badge-accent">Review</a>
            <a href="#/studio" className="badge badge-accent">Studio</a>
            <a href="#/curate" className="badge badge-accent">Curate</a>
            <a href="#/library" className="badge badge-accent">Library</a>
            <a href="#/stats" className="badge badge-accent">Stats</a>
            <a href="#/economy" className="badge badge-accent">Ledger</a>
            <a href="#/training" className="badge badge-accent">Training</a>
          </div>
        </section>
      </div>
    </div>
  );
}
