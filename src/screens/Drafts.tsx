import { useEffect, useState } from "react";
import { getJson, postJson } from "../api";
import type { Draft } from "../types";

export function Drafts() {
  const [workflows, setWorkflows] = useState<string[]>([]);
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [title, setTitle] = useState("");
  const [workflow, setWorkflow] = useState("");
  const [assetId, setAssetId] = useState("");
  const [prompt, setPrompt] = useState("");
  const [seed, setSeed] = useState(1);
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function reload() {
    const body = await getJson<{ drafts: Draft[] }>("/drafts");
    setDrafts(body.drafts);
  }

  useEffect(() => {
    getJson<{ workflows: string[] }>("/workflows").then((body) => {
      setWorkflows(body.workflows);
      setWorkflow(body.workflows[0] || "");
    }).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "workflows failed"));
    reload().catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "drafts failed"));
  }, []);

  async function act(work: () => Promise<void>) {
    setError("");
    try {
      await work();
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "request failed");
    }
  }

  return (
    <div className="grid">
      <section className="card">
        <h2>Draft</h2>
        <p className="muted">Assist asks the local 9B server for wording and leaves it in the box. Nothing is queued until you accept.</p>
        <label htmlFor="draft-title">Title</label>
        <input id="draft-title" value={title} onChange={(event) => setTitle(event.target.value)} />
        <label htmlFor="draft-workflow">Workflow</label>
        <select id="draft-workflow" value={workflow} onChange={(event) => setWorkflow(event.target.value)}>
          {workflows.map((name) => <option key={name}>{name}</option>)}
        </select>
        <label htmlFor="draft-asset">Asset id</label>
        <input id="draft-asset" value={assetId} onChange={(event) => setAssetId(event.target.value)} />
        <label htmlFor="draft-seed">Seed</label>
        <input id="draft-seed" type="number" min={0} value={seed} onChange={(event) => setSeed(Number(event.target.value))} />
        <label htmlFor="draft-prompt">Prompt</label>
        <textarea id="draft-prompt" value={prompt} onChange={(event) => setPrompt(event.target.value)} />
        <div className="row">
          <button type="button" onClick={() => act(async () => {
            const created = await postJson<Draft>("/drafts", { title, workflow, asset_id: assetId, prompt, seed });
            setSelected(created.id);
            setMessage("Draft saved.");
            await reload();
          })}>Save draft</button>
          <button type="button" className="quiet" disabled={!selected} onClick={() => act(async () => {
            const reply = await postJson<{ available: boolean; text: string; error: string }>(`/drafts/${selected}/assist`, { port: 9933, prompt });
            if (reply.text) setPrompt(reply.text);
            setMessage(reply.available ? "Suggestion placed in the prompt. Save it if you want to keep it." : reply.error || "Local model is not answering.");
          })}>Assist</button>
          <button type="button" className="quiet" disabled={!selected} onClick={() => act(async () => {
            const accepted = await postJson<{ job: { id: string } }>(`/drafts/${selected}/accept`, {});
            setMessage(`Queued job ${accepted.job.id.slice(0, 8)}.`);
            await reload();
          })}>Accept into a job</button>
        </div>
        <p className={error ? "error" : "ok"}>{error || message}</p>
      </section>
      <section className="card">
        <h2>Saved</h2>
        {drafts.length === 0 && <p className="muted">No drafts yet.</p>}
        <ul className="plain">
          {drafts.map((draft) => (
            <li key={draft.id}>
              <button type="button" className="quiet" onClick={() => {
                setSelected(draft.id);
                setTitle(draft.title);
                setWorkflow(draft.workflow);
                setAssetId(draft.asset_id);
                setPrompt(draft.prompt);
                setSeed(draft.seed);
              }}>{draft.status} · {draft.title}</button>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
