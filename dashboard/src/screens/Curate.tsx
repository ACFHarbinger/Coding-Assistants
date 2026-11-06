import { useEffect, useState } from "react";
import { getJson, pngUrl, postJson, postPng } from "../api";
import type { ArtSet, SetImage } from "../types";

interface Warning {
  image: string;
  bucket: string;
  code: string;
  message: string;
}

export function Curate() {
  const [sets, setSets] = useState<ArtSet[]>([]);
  const [current, setCurrent] = useState<ArtSet | null>(null);
  const [name, setName] = useState("card-art");
  const [image, setImage] = useState<SetImage | null>(null);
  const [caption, setCaption] = useState("");
  const [tags, setTags] = useState("");
  const [rating, setRating] = useState(3);
  const [warnings, setWarnings] = useState<Warning[]>([]);
  const [diversity, setDiversity] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function refresh(id?: string) {
    const listed = await getJson<{ sets: ArtSet[] }>("/sets");
    setSets(listed.sets);
    const nextId = id || current?.id;
    if (!nextId) return;
    const detail = await getJson<ArtSet>(`/sets/${nextId}`);
    setCurrent(detail);
    const report = await getJson<{ warnings: Warning[] }>(`/sets/${nextId}/warnings`);
    setWarnings(report.warnings);
    const spread = await getJson<{ buckets: Record<string, number>; tags: Record<string, number>; unique_sha: number; images: number }>(`/sets/${nextId}/diversity`);
    setDiversity(`${spread.images} images, ${spread.unique_sha} unique, buckets ${JSON.stringify(spread.buckets)}, tags ${JSON.stringify(spread.tags)}`);
  }

  useEffect(() => {
    refresh().catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "sets failed"));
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
        <h2>Sets</h2>
        <label htmlFor="set-name">Name</label>
        <input id="set-name" value={name} onChange={(event) => setName(event.target.value)} />
        <div className="row">
          <button type="button" onClick={() => act(async () => {
            const created = await postJson<ArtSet>("/sets", { name });
            setMessage(`Created ${created.id}.`);
            await refresh(created.id);
          })}>Create set</button>
        </div>
        <ul className="plain">
          {sets.map((item) => (
            <li key={item.id}>
              <button type="button" className="quiet" onClick={() => act(async () => { await refresh(item.id); setImage(null); })}>
                {item.name} · inbox {item.counts?.inbox ?? 0} · kept {item.counts?.kept ?? 0}
              </button>
            </li>
          ))}
        </ul>
        <p className={error ? "error" : "ok"}>{error || message}</p>
      </section>
      <section className="card">
        <h2>{current ? current.name : "Images"}</h2>
        {!current && <p className="muted">Create or select a set.</p>}
        {current && (
          <>
            <label htmlFor="set-upload">Add a PNG to the inbox</label>
            <input id="set-upload" type="file" accept="image/png" onChange={(event) => {
              const file = event.target.files?.[0];
              if (!file || !current) return;
              act(async () => {
                await postPng(`/sets/${current.id}/image`, await file.arrayBuffer(), file.name.replace(/[^A-Za-z0-9_.-]/g, "") || undefined);
                setMessage("PNG added to the inbox.");
                await refresh(current.id);
              });
            }} />
            <ul className="plain">
              {(current.images || []).map((item) => (
                <li key={`${item.bucket}-${item.name}`}>
                  <button type="button" className="quiet" onClick={() => { setImage(item); setCaption(item.caption); setTags(item.tags.join(", ")); }}>
                    {item.bucket} · {item.name}
                  </button>
                </li>
              ))}
            </ul>
            {image && (
              <>
                <img className="preview" alt={image.name} src={pngUrl(`/sets/${current.id}/image?name=${encodeURIComponent(image.name)}&bucket=${image.bucket}`)} />
                <label htmlFor="caption">Caption</label>
                <textarea id="caption" value={caption} onChange={(event) => setCaption(event.target.value)} />
                <label htmlFor="tags">Tags</label>
                <input id="tags" value={tags} onChange={(event) => setTags(event.target.value)} placeholder="wood, dummy" />
                <label htmlFor="set-rating">Owner rating</label>
                <input id="set-rating" type="number" min={1} max={5} value={rating} onChange={(event) => setRating(Number(event.target.value))} />
                <div className="row">
                  <button type="button" onClick={() => act(async () => {
                    await postJson(`/sets/${current.id}/caption`, { image: image.name, text: caption });
                    await postJson(`/sets/${current.id}/tags`, { image: image.name, tags: tags.split(",").map((tag) => tag.trim()).filter(Boolean) });
                    await postJson(`/sets/${current.id}/rating`, { image: image.name, owner_rating: rating });
                    setMessage("Caption, tags, and rating saved.");
                    await refresh(current.id);
                  })}>Save</button>
                  {(["inbox", "kept", "rejected"] as const).map((bucket) => (
                    <button key={bucket} type="button" className="quiet" onClick={() => act(async () => {
                      await postJson(`/sets/${current.id}/move`, { image: image.name, to: bucket });
                      setMessage(`Moved to ${bucket}.`);
                      await refresh(current.id);
                    })}>{bucket}</button>
                  ))}
                </div>
              </>
            )}
          </>
        )}
      </section>
      <section className="card">
        <h2>Signals</h2>
        <p className="muted">{diversity || "Select a set to count buckets and tags."}</p>
        <ul className="plain">
          {warnings.map((item) => <li key={`${item.image}-${item.code}`}>{item.bucket}/{item.image}: {item.message}</li>)}
        </ul>
        {warnings.length === 0 && current && <p className="muted">No warnings.</p>}
        <label htmlFor="adult-confirm">
          <input id="adult-confirm" type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} />
          {" "}I confirm every character in the kept images is an adult
        </label>
        <div className="row">
          <button type="button" disabled={!current} onClick={() => act(async () => {
            if (!current) return;
            const result = await postJson<{ ready_dir: string; training_manifest: boolean }>(`/sets/${current.id}/promote`, { adult_confirmed: confirmed });
            setMessage(result.training_manifest ? `Promoted with a training manifest at ${result.ready_dir}` : `Promoted without a training manifest at ${result.ready_dir}`);
          })}>Promote kept</button>
        </div>
        <p className="muted">Promote copies into the data directory. It does not write into the game folder. The training manifest is written only when the confirmation is checked.</p>
      </section>
    </div>
  );
}
