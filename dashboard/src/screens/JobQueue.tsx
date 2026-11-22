import { useEffect, useMemo, useState } from "react";
import { getJson, pngUrl, postJson, postPng } from "../api";
import type { Job } from "../types";

function statusBadge(status: string): string {
  const s = status.toLowerCase();
  if (s === "kept") return "badge badge-ok";
  if (s === "rejected") return "badge badge-error";
  return "badge badge-warn";
}

export function JobQueue() {
  const [workflows, setWorkflows] = useState<string[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selected, setSelected] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | "pending" | "kept" | "rejected">("all");
  const [query, setQuery] = useState("");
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
    const nextJobs = listed.jobs || [];
    setJobs(nextJobs);
    return nextJobs;
  }

  useEffect(() => {
    getJson<{ workflows: string[] }>("/workflows")
      .then((body) => {
        const nextWorkflows = body.workflows || [];
        setWorkflows(nextWorkflows);
        setWorkflow(nextWorkflows[0] || "");
      })
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "workflows failed"));
    reload().catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "jobs failed"));
  }, []);

  const job = jobs.find((item) => item.id === selected) || null;

  const filteredJobs = useMemo(() => {
    const q = query.trim().toLowerCase();
    return jobs.filter((item) => {
      if (statusFilter !== "all" && item.status.toLowerCase() !== statusFilter) {
        return false;
      }
      if (!q) return true;
      return (
        item.id.toLowerCase().includes(q) ||
        item.asset_id.toLowerCase().includes(q) ||
        item.workflow.toLowerCase().includes(q) ||
        item.prompt.toLowerCase().includes(q)
      );
    });
  }, [jobs, statusFilter, query]);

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
        <h2>
          <span>Job Queue</span>
          <span className="badge">{workflows.length} workflows</span>
        </h2>
        <label htmlFor="workflow">Workflow</label>
        <select id="workflow" value={workflow} onChange={(event) => setWorkflow(event.target.value)}>
          {workflows.map((name) => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </select>

        <label htmlFor="asset">Asset id</label>
        <input
          id="asset"
          value={assetId}
          onChange={(event) => setAssetId(event.target.value)}
          placeholder="card.advance.art"
        />

        <label htmlFor="seed">Seed</label>
        <div className="row" style={{ marginTop: 0 }}>
          <input
            id="seed"
            type="number"
            min={0}
            value={seed}
            onChange={(event) => setSeed(Number(event.target.value))}
          />
          <button
            type="button"
            className="quiet sm"
            style={{ flex: "0 0 auto" }}
            onClick={() => setSeed(Math.floor(Math.random() * 900000000) + 100000000)}
          >
            Randomize
          </button>
        </div>

        <label htmlFor="prompt">Prompt</label>
        <textarea
          id="prompt"
          value={prompt}
          placeholder="masterpiece, anime style, cel shaded…"
          onChange={(event) => setPrompt(event.target.value)}
        />

        <div className="row">
          <button
            type="button"
            onClick={() =>
              act(async () => {
                const created = await postJson<Job>("/jobs", { workflow, prompt, seed, asset_id: assetId });
                setSelected(created.id);
                setMessage(`Queued ${created.id.slice(0, 8)}.`);
                await reload();
              })
            }
          >
            Queue job
          </button>
        </div>
        <p className={error ? "error" : "ok"}>{error || message}</p>
      </section>

      <section className="card">
        <h2>
          <span>Jobs</span>
          <span className="badge">
            {filteredJobs.length} / {jobs.length}
          </span>
        </h2>

        <div className="row compact" style={{ marginTop: 0, marginBottom: "0.5rem" }}>
          {(["all", "pending", "kept", "rejected"] as const).map((st) => (
            <button
              key={st}
              type="button"
              className="quiet sm"
              aria-current={statusFilter === st ? "true" : undefined}
              onClick={() => setStatusFilter(st)}
            >
              {st === "all" ? "All" : st.charAt(0).toUpperCase() + st.slice(1)}
            </button>
          ))}
        </div>

        <input
          type="search"
          aria-label="Filter jobs"
          placeholder="Filter jobs by asset id, workflow, or hash…"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />

        {filteredJobs.length === 0 && <p className="muted">No jobs match the current filter.</p>}
        <ul className="plain">
          {filteredJobs.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                className="quiet"
                aria-current={item.id === selected ? "true" : undefined}
                onClick={() => {
                  setSelected(item.id);
                  setNote(item.note);
                  if (item.owner_rating) setRating(item.owner_rating);
                  setStamp(Date.now());
                }}
              >
                <span>
                  {item.status} · <strong>{item.asset_id || item.workflow}</strong> · <code>{item.id.slice(0, 8)}</code>
                </span>
                <span style={{ display: "inline-flex", gap: "0.3rem", alignItems: "center" }}>
                  {item.has_image && <span className="badge badge-accent">PNG</span>}
                  {item.owner_rating ? <span className="badge">★ {item.owner_rating}</span> : null}
                  <span className={statusBadge(item.status)}>{item.status}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section className="card">
        <h2>
          <span>Selected</span>
          {job && <span className={statusBadge(job.status)}>{job.status}</span>}
        </h2>
        {!job && <p className="muted">Select a job from the list to attach a PNG, crop, rate, or record a decision.</p>}
        {job && (
          <>
            <p>
              <strong>{job.workflow}</strong> · seed <code>{job.seed}</code> · {job.status}
              {job.owner_rating ? ` · rated ${job.owner_rating}/5` : ""}
            </p>
            <div className="row compact" style={{ marginTop: "0.35rem" }}>
              {job.width && job.height && (
                <span className="badge">
                  {job.width} × {job.height} px
                </span>
              )}
              {job.image_sha256 && <span className="badge">sha256 {job.image_sha256.slice(0, 10)}…</span>}
              {(job.edits?.length ?? 0) > 0 && <span className="badge badge-accent">{job.edits.length} edits</span>}
            </div>

            {job.has_image && <img className="preview" alt={`PNG for ${job.id}`} src={pngUrl(`/jobs/${job.id}/image`) + stamp} />}

            <label htmlFor="upload">PNG</label>
            <input
              id="upload"
              type="file"
              accept="image/png"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (!file) return;
                act(async () => {
                  await postPng(`/jobs/${job.id}/image`, await file.arrayBuffer());
                  setStamp(Date.now());
                  setMessage("PNG attached.");
                  await reload();
                });
              }}
            />

            <div className="row">
              {(["x", "y", "w", "h"] as const).map((key) => (
                <div key={key}>
                  <label htmlFor={`crop-${key}`}>{key}</label>
                  <input
                    id={`crop-${key}`}
                    value={crop[key]}
                    onChange={(event) => setCrop({ ...crop, [key]: event.target.value })}
                  />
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
              <button
                type="button"
                onClick={() =>
                  act(async () => {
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
                    await reload();
                  })
                }
              >
                Apply edit
              </button>
              <button
                type="button"
                className="quiet"
                onClick={() =>
                  act(async () => {
                    await postJson(`/jobs/${job.id}/undo`, {});
                    setStamp(Date.now());
                    setMessage("Restored the original PNG.");
                    await reload();
                  })
                }
              >
                Undo
              </button>
            </div>

            <label htmlFor="rating">Owner rating</label>
            <div className="rating-row">
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  type="button"
                  className="quiet rating-pip"
                  aria-current={rating === star ? "true" : undefined}
                  onClick={() => setRating(star)}
                  title={`Rate ${star} of 5`}
                >
                  {star}
                </button>
              ))}
              <input
                id="rating"
                type="number"
                min={1}
                max={5}
                value={rating}
                style={{ width: "4.5rem", marginLeft: "auto" }}
                onChange={(event) => setRating(Number(event.target.value))}
              />
            </div>

            <label htmlFor="note">Note</label>
            <textarea id="note" value={note} onChange={(event) => setNote(event.target.value)} />

            <div className="row">
              <button
                type="button"
                onClick={() =>
                  act(async () => {
                    await postJson(`/jobs/${job.id}/rating`, { owner_rating: rating, note });
                    await postJson(`/jobs/${job.id}/decision`, { decision: "keep", note });
                    setMessage("Kept under the data directory.");
                    await reload();
                  })
                }
              >
                Keep
              </button>
              <button
                type="button"
                className="quiet"
                onClick={() =>
                  act(async () => {
                    await postJson(`/jobs/${job.id}/decision`, { decision: "reject", note });
                    setMessage("Rejected.");
                    await reload();
                  })
                }
              >
                Reject
              </button>
              <button
                type="button"
                className="quiet"
                onClick={() =>
                  act(async () => {
                    const updated = await postJson<Job>(`/jobs/${job.id}/comfy`, {});
                    setMessage(
                      updated.comfy?.reachable
                        ? "ComfyUI answered."
                        : "ComfyUI did not answer. The command is recorded."
                    );
                    await reload();
                  })
                }
              >
                Probe ComfyUI
              </button>
            </div>

            <pre>
              {job.comfy
                ? `${job.comfy.reachable ? "ComfyUI answered. " : "ComfyUI did not answer. "}${job.comfy.batch_command}`
                : "Probe records the batch command. It does not start generation."}
            </pre>
          </>
        )}
      </section>
    </div>
  );
}
