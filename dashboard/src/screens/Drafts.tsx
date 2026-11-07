import { useEffect, useMemo, useState } from "react";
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
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function reload() {
    const body = await getJson<{ drafts: Draft[] }>("/drafts");
    setDrafts(body.drafts || []);
  }

  useEffect(() => {
    getJson<{ workflows: string[] }>("/workflows").then((body) => {
      const list = body.workflows || [];
      setWorkflows(list);
      setWorkflow(list[0] || "");
    }).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "workflows failed"));
    reload().catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "drafts failed"));
  }, []);

  const filteredDrafts = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return drafts;
    return drafts.filter(
      (d) =>
        d.title.toLowerCase().includes(q) ||
        d.asset_id.toLowerCase().includes(q) ||
        d.workflow.toLowerCase().includes(q) ||
        d.status.toLowerCase().includes(q),
    );
  }, [drafts, query]);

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
        <div className="row compact" style={{ marginTop: "0.2rem" }}>
          <input id="draft-seed" type="number" min={0} value={seed} onChange={(event) => setSeed(Number(event.target.value))} />
          <button
            type="button"
            className="quiet sm"
            style={{ flex: "0 0 auto" }}
            onClick={() => setSeed(Math.floor(Math.random() * 900_000_000) + 100_000_000)}
          >
            Randomize
          </button>
        </div>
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
        <h2>
          <span>Saved</span>
          <span className="badge">{filteredDrafts.length} / {drafts.length}</span>
        </h2>
        <input
          type="search"
          aria-label="Filter drafts"
          placeholder="Filter drafts by title, asset_id, workflow…"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        {drafts.length === 0 && <p className="muted">No drafts yet.</p>}
        <ul className="plain" style={{ marginTop: "0.5rem" }}>
          {filteredDrafts.map((draft) => (
            <li key={draft.id}>
              <button
                type="button"
                className="quiet"
                aria-current={draft.id === selected ? "true" : undefined}
                onClick={() => {
                  setSelected(draft.id);
                  setTitle(draft.title);
                  setWorkflow(draft.workflow);
                  setAssetId(draft.asset_id);
                  setPrompt(draft.prompt);
                  setSeed(draft.seed);
                }}
              >
                <span>{draft.status} · <strong>{draft.title}</strong></span>
                <span className={draft.status === "accepted" ? "badge badge-ok" : "badge badge-warn"}>{draft.status}</span>
              </button>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
