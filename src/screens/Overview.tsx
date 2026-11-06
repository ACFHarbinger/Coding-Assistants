import { useEffect, useState } from "react";
import { getJson } from "../api";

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

export function Overview() {
  const [body, setBody] = useState<OverviewBody | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getJson<OverviewBody>("/overview").then(setBody).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "overview failed"));
  }, []);

  if (error) return <p className="error">{error}</p>;
  if (!body) return <p className="muted">Loading the pipeline.</p>;
  return (
    <div className="grid">
      <section className="card">
        <h2>Pipeline</h2>
        <ul className="plain">
          {body.pipeline.map((step) => (
            <li key={step.id}>
              <strong>{step.label}</strong> <span className="muted">{step.state}</span>
              <div>{step.detail}</div>
            </li>
          ))}
        </ul>
      </section>
      <section className="card">
        <h2>Review queue</h2>
        <p>{body.jobs.pending} pending, {body.jobs.ready_for_batch} ready for a batch, {body.jobs.kept} kept, {body.jobs.rejected} rejected.</p>
        <p>{body.sets} curation sets, {body.drafts} drafts, {body.prompts} prompt files.</p>
        <p className="muted">Generation stays your run. Probe records a command. It does not start ComfyUI, and a model does not approve an image.</p>
        <p><a href="#/review">Review</a> · <a href="#/studio">Studio</a> · <a href="#/stats">Stats</a> · <a href="#/economy">Ledger</a> · <a href="#/training">Training</a></p>
      </section>
    </div>
  );
}
