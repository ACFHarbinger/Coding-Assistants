import { useEffect, useState } from "react";
import { getJson, pngUrl, postJson } from "../api";
import type { ArtSet, Job, SetImage } from "../types";

export function Editor() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [sets, setSets] = useState<ArtSet[]>([]);
  const [jobId, setJobId] = useState("");
  const [setId, setSetId] = useState("");
  const [images, setImages] = useState<SetImage[]>([]);
  const [imageName, setImageName] = useState("");
  const [bucket, setBucket] = useState("inbox");
  const [crop, setCrop] = useState({ x: "", y: "", w: "", h: "", rotate: "" });
  const [dims, setDims] = useState<{ w: number; h: number } | null>(null);
  const [stamp, setStamp] = useState(0);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    getJson<{ jobs: Job[] }>("/jobs").then((body) => setJobs(body.jobs.filter((job) => job.has_image))).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "jobs failed"));
    getJson<{ sets: ArtSet[] }>("/sets").then((body) => setSets(body.sets)).catch(() => setSets([]));
  }, []);

  useEffect(() => {
    if (!setId) return;
    getJson<ArtSet>(`/sets/${setId}`).then((body) => setImages(body.images || [])).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "set failed"));
  }, [setId]);

  const chosen = images.find((item) => item.name === imageName);
  const preview = jobId
    ? pngUrl(`/jobs/${jobId}/image`)
    : chosen
      ? pngUrl(`/sets/${setId}/image?name=${encodeURIComponent(chosen.name)}&bucket=${chosen.bucket}`)
      : "";

  async function act(work: () => Promise<void>) {
    setError("");
    try {
      await work();
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "request failed");
    }
  }

  function applyAspectPreset(ratioW: number, ratioH: number) {
    const baseW = dims?.w || chosen?.width || 1024;
    const baseH = dims?.h || chosen?.height || 1024;
    const targetRatio = ratioW / ratioH;
    const currentRatio = baseW / baseH;
    let w = baseW;
    let h = baseH;
    if (currentRatio > targetRatio) {
      w = Math.round(baseH * targetRatio);
    } else {
      h = Math.round(baseW / targetRatio);
    }
    const x = Math.max(0, Math.round((baseW - w) / 2));
    const y = Math.max(0, Math.round((baseH - h) / 2));
    setCrop((prev) => ({ ...prev, x: String(x), y: String(y), w: String(w), h: String(h) }));
  }

  function payload(): Record<string, number | string> {
    const body: Record<string, number | string> = {};
    if (crop.w && crop.h) {
      body.x = Number(crop.x || 0);
      body.y = Number(crop.y || 0);
      body.w = Number(crop.w);
      body.h = Number(crop.h);
    }
    if (crop.rotate !== "") body.rotate = Number(crop.rotate);
    return body;
  }

  return (
    <section className="card">
      <h2>Editor</h2>
      <p className="muted">Crop or turn a review PNG or a curation-set PNG. Empty crop fields leave the frame alone.</p>
      <div className="grid">
        <div>
          <label htmlFor="edit-job">Review job</label>
          <select id="edit-job" value={jobId} onChange={(event) => { setJobId(event.target.value); setDims(null); setStamp(Date.now()); }}>
            <option value="">None</option>
            {jobs.map((job) => <option key={job.id} value={job.id}>{job.asset_id || job.workflow} · {job.id.slice(0, 8)}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="edit-set">Curation set</label>
          <select id="edit-set" value={setId} onChange={(event) => setSetId(event.target.value)}>
            <option value="">None</option>
            {sets.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </div>
      </div>
      {images.length > 0 && (
        <>
          <label htmlFor="edit-image">Set image</label>
          <select id="edit-image" value={imageName} onChange={(event) => {
            const next = images.find((item) => item.name === event.target.value);
            setImageName(event.target.value);
            setBucket(next?.bucket || "inbox");
            setDims(next && next.width && next.height ? { w: next.width, h: next.height } : null);
            setJobId("");
          }}>
            <option value="">None</option>
            {images.map((item) => <option key={`${item.bucket}-${item.name}`} value={item.name}>{item.bucket}/{item.name}</option>)}
          </select>
        </>
      )}
      {preview && (
        <div style={{ marginTop: "0.75rem" }}>
          <img
            className="preview"
            alt="Current PNG"
            src={`${preview}&s=${stamp}`}
            onLoad={(event) => {
              const target = event.currentTarget;
              if (target.naturalWidth && target.naturalHeight) {
                setDims({ w: target.naturalWidth, h: target.naturalHeight });
              }
            }}
          />
          {dims && (
            <div className="row" style={{ marginTop: "0.4rem" }}>
              <span className="badge badge-info">Dimensions: {dims.w}×{dims.h} px</span>
            </div>
          )}
        </div>
      )}
      <div className="row" style={{ marginTop: "0.6rem" }}>
        <span className="muted" style={{ fontSize: "0.8rem" }}>Crop presets:</span>
        <button
          type="button"
          className="quiet"
          onClick={() => {
            const baseW = dims?.w || chosen?.width || 1024;
            const baseH = dims?.h || chosen?.height || 1024;
            setCrop((prev) => ({ ...prev, x: "0", y: "0", w: String(baseW), h: String(baseH) }));
          }}
        >
          Full frame
        </button>
        <button type="button" className="quiet" onClick={() => applyAspectPreset(1, 1)}>Square 1:1</button>
        <button type="button" className="quiet" onClick={() => applyAspectPreset(3, 4)}>Card 3:4</button>
        <button
          type="button"
          className="quiet"
          onClick={() => setCrop((prev) => ({ ...prev, x: "", y: "", w: "", h: "" }))}
        >
          Clear crop
        </button>
      </div>
      <div className="row">
        {(["x", "y", "w", "h"] as const).map((key) => (
          <div key={key}>
            <label htmlFor={`ed-${key}`}>{key}</label>
            <input id={`ed-${key}`} value={crop[key]} onChange={(event) => setCrop({ ...crop, [key]: event.target.value })} />
          </div>
        ))}
      </div>
      <label htmlFor="ed-rotate">Rotate</label>
      <select id="ed-rotate" value={crop.rotate} onChange={(event) => setCrop({ ...crop, rotate: event.target.value })}>
        <option value="">No rotation</option>
        <option value="90">90</option>
        <option value="180">180</option>
        <option value="270">270</option>
      </select>
      <div className="row">
        <button type="button" onClick={() => act(async () => {
          if (jobId) await postJson(`/jobs/${jobId}/edit`, payload());
          else if (setId && imageName) await postJson(`/sets/${setId}/edit`, { ...payload(), image: imageName, bucket });
          else throw new Error("Select a job or a set image.");
          setStamp(Date.now());
          setMessage("Edit applied.");
        })}>Apply</button>
        <button type="button" className="quiet" onClick={() => act(async () => {
          if (jobId) await postJson(`/jobs/${jobId}/undo`, {});
          else if (setId && imageName) await postJson(`/sets/${setId}/undo`, { image: imageName, bucket });
          else throw new Error("Select a job or a set image.");
          setStamp(Date.now());
          setMessage("Restored the original.");
        })}>Undo</button>
      </div>
      <p className={error ? "error" : "ok"}>{error || message}</p>
    </section>
  );
}
