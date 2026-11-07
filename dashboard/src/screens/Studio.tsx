import { useEffect, useMemo, useState } from "react";
import { getJson, postJson } from "../api";

interface Variant {
  id: string;
  source: "human" | "llm";
  prompt: string;
  accepted: boolean;
}

interface Board {
  id: string;
  asset_id: string;
  workflow: string;
  brief: string;
  prompt: string;
  seed: number;
  status: string;
  variants: Variant[];
}

interface Suggestion {
  available: boolean;
  text: string;
  error: string;
}

export function Studio() {
  const [workflows, setWorkflows] = useState<string[]>([]);
  const [boards, setBoards] = useState<Board[]>([]);
  const [assetId, setAssetId] = useState("");
  const [workflow, setWorkflow] = useState("");
  const [brief, setBrief] = useState("");
  const [prompt, setPrompt] = useState("");
  const [seed, setSeed] = useState(1);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState("");
  const [variantId, setVariantId] = useState("");
  const [jobId, setJobId] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const selectedBoard = boards.find((board) => board.id === selected) || null;
  const workflowNames = workflow && !workflows.includes(workflow) ? [workflow, ...workflows] : workflows;

  const filteredBoards = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return boards;
    return boards.filter(
      (b) =>
        b.asset_id.toLowerCase().includes(q) ||
        b.workflow.toLowerCase().includes(q) ||
        b.status.toLowerCase().includes(q) ||
        b.brief.toLowerCase().includes(q),
    );
  }, [boards, query]);

  async function reload() {
    const body = await getJson<{ boards: Board[] }>("/studio/boards");
    setBoards(body.boards || []);
  }

  useEffect(() => {
    getJson<{ workflows: string[] }>("/workflows")
      .then((body) => {
        const list = body.workflows || [];
        setWorkflows(list);
        setWorkflow((current) => current || list[0] || "");
      })
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "workflows failed"));
    reload().catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "boards failed"));
  }, []);

  function choose(board: Board) {
    setSelected(board.id);
    setVariantId("");
    setJobId("");
    setAssetId(board.asset_id);
    setWorkflow(board.workflow);
    setBrief(board.brief);
    setPrompt(board.prompt);
    setSeed(board.seed);
  }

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
        <h2>Asset studio</h2>
        <p className="muted">A human accepts every prompt. The local model only proposes a variant. This desk is for T0 card-game art.</p>
        <label htmlFor="studio-asset">Asset id</label>
        <input id="studio-asset" value={assetId} onChange={(event) => setAssetId(event.target.value)} />
        <label htmlFor="studio-workflow">Workflow</label>
        {workflowNames.length > 0 ? (
          <select id="studio-workflow" value={workflow} onChange={(event) => setWorkflow(event.target.value)}>
            {workflowNames.map((name) => <option key={name}>{name}</option>)}
          </select>
        ) : (
          <input id="studio-workflow" value={workflow} onChange={(event) => setWorkflow(event.target.value)} />
        )}
        <label htmlFor="studio-brief">Brief</label>
        <textarea id="studio-brief" value={brief} onChange={(event) => setBrief(event.target.value)} />
        <label htmlFor="studio-seed">Seed</label>
        <div className="row compact" style={{ marginTop: "0.2rem" }}>
          <input id="studio-seed" type="number" min={0} value={seed} onChange={(event) => setSeed(Number(event.target.value))} />
          <button
            type="button"
            className="quiet sm"
            style={{ flex: "0 0 auto" }}
            onClick={() => setSeed(Math.floor(Math.random() * 900_000_000) + 100_000_000)}
          >
            Randomize
          </button>
        </div>
        <label htmlFor="studio-prompt">Prompt</label>
        <textarea id="studio-prompt" value={prompt} onChange={(event) => setPrompt(event.target.value)} />
        <div className="row">
          <button type="button" onClick={() => act(async () => {
            const created = await postJson<Board>("/studio/boards", {
              asset_id: assetId,
              brief,
              prompt,
              workflow,
              seed,
            });
            setSelected(created.id);
            setVariantId("");
            setJobId("");
            setMessage("Board saved.");
            await reload();
          })}>Save board</button>
          <button type="button" className="quiet" disabled={!selected} onClick={() => act(async () => {
            const updated = await postJson<Board>(`/studio/boards/${selected}/variant`, { prompt });
            setSelected(updated.id);
            setMessage("Human variant saved.");
            await reload();
          })}>Save human variant</button>
          <button type="button" className="quiet" disabled={!selected} onClick={() => act(async () => {
            const reply = await postJson<{ board: Board; suggestion: Suggestion }>(`/studio/boards/${selected}/assist`, {});
            if (reply.suggestion.text) setPrompt(reply.suggestion.text);
            setMessage(reply.suggestion.available ? "Suggestion placed in the prompt. Save it if you want to keep it." : "");
            if (!reply.suggestion.available) setError(reply.suggestion.error || "Local model is not answering.");
            await reload();
          })}>Assist</button>
          <button type="button" className="quiet" disabled={!selected || !variantId} onClick={() => act(async () => {
            const accepted = await postJson<{ board: Board; job: { id: string } | null }>(`/studio/boards/${selected}/accept`, {
              variant_id: variantId,
              queue: false,
            });
            setJobId("");
            setMessage(accepted.board.status ? `Accepted variant on ${accepted.board.status}.` : "Variant accepted.");
            await reload();
          })}>Accept variant</button>
          <button type="button" className="quiet" disabled={!selected || !variantId} onClick={() => act(async () => {
            const accepted = await postJson<{ board: Board; job: { id: string } | null }>(`/studio/boards/${selected}/accept`, {
              variant_id: variantId,
              queue: true,
            });
            setJobId(accepted.job?.id || "");
            setMessage(accepted.job?.id ? "Accepted and queued." : "Accepted. No job was returned.");
            await reload();
          })}>Accept and queue</button>
        </div>
        {jobId && <p>Job {jobId}</p>}
        <p className={error ? "error" : "ok"}>{error || message}</p>
      </section>
      <section className="card">
        <h2>
          <span>Boards</span>
          <span className="badge">{filteredBoards.length} / {boards.length}</span>
        </h2>
        <input
          type="search"
          aria-label="Filter boards"
          placeholder="Filter boards by asset_id, workflow, status…"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        {boards.length === 0 && <p className="muted">No asset boards yet.</p>}
        <ul className="plain" style={{ marginTop: "0.5rem" }}>
          {filteredBoards.map((board) => (
            <li key={board.id}>
              <button
                type="button"
                className="quiet"
                aria-current={board.id === selected ? "true" : undefined}
                onClick={() => choose(board)}
              >
                <span>{board.status} · <strong>{board.asset_id || board.id}</strong></span>
                <span className={board.status === "accepted" ? "badge badge-ok" : "badge badge-warn"}>{board.status}</span>
              </button>
            </li>
          ))}
        </ul>
        {selectedBoard && (
          <>
            <h3>Variants ({selectedBoard.variants.length})</h3>
            <p className="muted"><code>{selectedBoard.workflow}</code> · seed <code>{selectedBoard.seed}</code></p>
            {selectedBoard.variants.length === 0 && <p className="muted">No variants yet.</p>}
            <ul className="plain">
              {selectedBoard.variants.map((variant) => (
                <li key={variant.id}>
                  <button
                    type="button"
                    className="quiet"
                    aria-current={variant.id === variantId ? "true" : undefined}
                    onClick={() => {
                      setVariantId(variant.id);
                      setPrompt(variant.prompt);
                    }}
                  >
                    <span>{variant.source} · {variant.accepted ? "accepted" : "open"} · <code>{variant.id}</code></span>
                    <span className={variant.accepted ? "badge badge-ok" : "badge"}>{variant.accepted ? "accepted" : variant.source}</span>
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
    </div>
  );
}
