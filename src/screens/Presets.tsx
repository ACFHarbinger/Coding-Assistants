import { useEffect, useState } from "react";
import { getJson } from "../api";

interface Preset {
  name: string;
  role: string;
  files_present: boolean;
  ctx_size: string;
  tensor_split: string;
}

interface Bible {
  tier: string;
  rules: string[];
  deny_tags: string[];
}

export function Presets() {
  const [presets, setPresets] = useState<Preset[]>([]);
  const [bible, setBible] = useState<Bible | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getJson<{ presets: Preset[] }>("/presets").then((body) => setPresets(body.presets)).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "presets failed"));
    getJson<Bible>("/bible").then(setBible).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "bible failed"));
  }, []);

  return (
    <div className="grid">
      <section className="card">
        <h2>Local models</h2>
        <p className="muted">The 27B preset needs both GPUs and stays down while ComfyUI is up. The 9B preset is the caption assistant on the other card. None of these approve an image.</p>
        {presets.map((preset) => (
          <article key={preset.name} className="card">
            <h3>{preset.name}</h3>
            <p>{preset.role}</p>
            <p className="muted">{preset.files_present ? "files on disk" : "file missing"} · ctx {preset.ctx_size || "—"} · split {preset.tensor_split || "one card"}</p>
          </article>
        ))}
        {error && <p className="error">{error}</p>}
      </section>
      <section className="card">
        <h2>{bible?.tier || "T0"} rules</h2>
        <ul>{(bible?.rules || []).map((rule) => <li key={rule}>{rule}</li>)}</ul>
        <p className="muted">Training deny list: {bible?.deny_tags.length ?? 0} terms from the model lock.</p>
      </section>
    </div>
  );
}
