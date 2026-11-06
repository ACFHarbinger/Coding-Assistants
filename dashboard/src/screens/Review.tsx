import { useEffect, useState } from "react";
import { getJson, pngUrl, postJson, postPng } from "../api";
import type { Job } from "../types";

export function Review() {
  const [workflows, setWorkflows] = useState<string[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selected, setSelected] = useState("");
  const [workflow, setWorkflow] = useState("");
  const [prompt, setPrompt] = useState("");
  const [seed, setSeed] = useState(1);
  const [assetId, setAssetId] = useState("");
  const [note, setNote] = useState("");
  const [rating, setRating] = useState(3);
  const [crop, setCrop] = useState({ x: "", y: "", w: "", h: "", rotate: "" });
  const [stamp, setStamp] = useState(0);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function reload() {
    const listed = await getJson<{ jobs: Job[] }>("/jobs");
    setJobs(listed.jobs);
    return listed.jobs;
  }

  useEffect(() => {
    getJson<{ workflows: string[] }>("/workflows")
      .then((body) => {
        setWorkflows(body.workflows);
        setWorkflow(body.workflows[0] || "");
      })
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "workflows failed"));
    reload().catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "jobs failed"));
  }, []);

  const job = jobs.find((item) => item.id === selected) || null;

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
        <h2>Queue</h2>
        <label htmlFor="workflow">Workflow</label>
        <select id="workflow" value={workflow} onChange={(event) => setWorkflow(event.target.value)}>
          {workflows.map((name) => <option key={name} value={name}>{name}</option>)}
        </select>
        <label htmlFor="asset">Asset id</label>
        <input id="asset" value={assetId} onChange={(event) => setAssetId(event.target.value)} placeholder="card.advance.art" />
        <label htmlFor="seed">Seed</label>
        <input id="seed" type="number" min={0} value={seed} onChange={(event) => setSeed(Number(event.target.value))} />
        <label htmlFor="prompt">Prompt</label>
        <textarea id="prompt" value={prompt} onChange={(event) => setPrompt(event.target.value)} />
        <div className="row">
          <button type="button" onClick={() => act(async () => {
            const created = await postJson<Job>("/jobs", { workflow, prompt, seed, asset_id: assetId });
            setSelected(created.id);
            setMessage(`Queued ${created.id.slice(0, 8)}.`);
            await reload();
          })}>Queue job</button>
        </div>
        <p className={error ? "error" : "ok"}>{error || message}</p>
      </section>
      <section className="card">
        <h2>Jobs</h2>
        {jobs.length === 0 && <p className="muted">No jobs yet.</p>}
        <ul className="plain">
          {jobs.map((item) => (
            <li key={item.id}>
              <button type="button" className="quiet" aria-current={item.id === selected ? "true" : undefined} onClick={() => { setSelected(item.id); setNote(item.note); setStamp(Date.now()); }}>
                {item.status} · {item.asset_id || item.workflow} · {item.id.slice(0, 8)}
              </button>
            </li>
          ))}
        </ul>
      </section>
      <section className="card">
        <h2>Selected</h2>
        {!job && <p className="muted">Select a job.</p>}
        {job && (
          <>
            <p>{job.workflow} · seed {job.seed} · {job.status}{job.owner_rating ? ` · rated ${job.owner_rating}` : ""}</p>
            {job.has_image && <img className="preview" alt={`PNG for ${job.id}`} src={pngUrl(`/jobs/${job.id}/image`) + stamp} />}
            <label htmlFor="upload">PNG</label>
            <input id="upload" type="file" accept="image/png" onChange={(event) => {
              const file = event.target.files?.[0];
              if (!file) return;
              act(async () => {
                await postPng(`/jobs/${job.id}/image`, await file.arrayBuffer());
                setStamp(Date.now());
                setMessage("PNG attached.");
                await reload();
              });
            }} />
            <div className="row">
              {(["x", "y", "w", "h"] as const).map((key) => (
                <div key={key}>
                  <label htmlFor={`crop-${key}`}>{key}</label>
                  <input id={`crop-${key}`} value={crop[key]} onChange={(event) => setCrop({ ...crop, [key]: event.target.value })} />
                </div>
              ))}
            </div>
            <label htmlFor="rotate">Rotate</label>
            <select id="rotate" value={crop.rotate} onChange={(event) => setCrop({ ...crop, rotate: event.target.value })}>
              <option value="">No rotation</option>
              <option value="0">0</option>
              <option value="90">90</option>
              <option value="180">180</option>
              <option value="270">270</option>
            </select>
            <div className="row">
              <button type="button" onClick={() => act(async () => {
                const payload: Record<string, number> = {};
                if (crop.w && crop.h) {
                  payload.x = Number(crop.x || 0);
                  payload.y = Number(crop.y || 0);
                  payload.w = Number(crop.w);
                  payload.h = Number(crop.h);
                }
                if (crop.rotate !== "") payload.rotate = Number(crop.rotate);
                await postJson(`/jobs/${job.id}/edit`, payload);
                setStamp(Date.now());
                setMessage("Edit applied.");
              })}>Apply edit</button>
              <button type="button" className="quiet" onClick={() => act(async () => {
                await postJson(`/jobs/${job.id}/undo`, {});
                setStamp(Date.now());
                setMessage("Restored the original PNG.");
              })}>Undo</button>
            </div>
            <label htmlFor="rating">Owner rating</label>
            <input id="rating" type="number" min={1} max={5} value={rating} onChange={(event) => setRating(Number(event.target.value))} />
            <label htmlFor="note">Note</label>
            <textarea id="note" value={note} onChange={(event) => setNote(event.target.value)} />
            <div className="row">
              <button type="button" onClick={() => act(async () => {
                await postJson(`/jobs/${job.id}/rating`, { owner_rating: rating, note });
                await postJson(`/jobs/${job.id}/decision`, { decision: "keep", note });
                setMessage("Kept under the data directory.");
                await reload();
              })}>Keep</button>
              <button type="button" className="quiet" onClick={() => act(async () => {
                await postJson(`/jobs/${job.id}/decision`, { decision: "reject", note });
                setMessage("Rejected.");
                await reload();
              })}>Reject</button>
              <button type="button" className="quiet" onClick={() => act(async () => {
                const updated = await postJson<Job>(`/jobs/${job.id}/comfy`, {});
                setMessage(updated.comfy?.reachable ? "ComfyUI answered." : "ComfyUI did not answer. The command is recorded.");
                await reload();
              })}>Probe ComfyUI</button>
            </div>
            <pre>{job.comfy ? `${job.comfy.reachable ? "ComfyUI answered. " : "ComfyUI did not answer. "}${job.comfy.batch_command}` : "Probe records the batch command. It does not start generation."}</pre>
          </>
        )}
      </section>
    </div>
  );
}
