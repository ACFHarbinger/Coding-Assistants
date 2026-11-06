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
      <label htmlFor="edit-job">Review job</label>
      <select id="edit-job" value={jobId} onChange={(event) => { setJobId(event.target.value); setStamp(Date.now()); }}>
        <option value="">None</option>
        {jobs.map((job) => <option key={job.id} value={job.id}>{job.asset_id || job.workflow} · {job.id.slice(0, 8)}</option>)}
      </select>
      <label htmlFor="edit-set">Curation set</label>
      <select id="edit-set" value={setId} onChange={(event) => setSetId(event.target.value)}>
        <option value="">None</option>
        {sets.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select>
      {images.length > 0 && (
        <>
          <label htmlFor="edit-image">Set image</label>
          <select id="edit-image" value={imageName} onChange={(event) => {
            const next = images.find((item) => item.name === event.target.value);
            setImageName(event.target.value);
            setBucket(next?.bucket || "inbox");
            setJobId("");
          }}>
            <option value="">None</option>
            {images.map((item) => <option key={`${item.bucket}-${item.name}`} value={item.name}>{item.bucket}/{item.name}</option>)}
          </select>
        </>
      )}
      {preview && <img className="preview" alt="Current PNG" src={`${preview}&s=${stamp}`} />}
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
