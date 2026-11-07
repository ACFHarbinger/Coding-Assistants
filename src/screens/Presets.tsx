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
          <article key={preset.name} className="card" style={{ marginTop: "0.6rem" }}>
            <div className="toolbar" style={{ marginTop: 0 }}>
              <h3 style={{ margin: 0 }}>{preset.name}</h3>
              <span className={preset.files_present ? "badge badge-ok" : "badge badge-error"}>
                {preset.files_present ? "files on disk" : "file missing"}
              </span>
            </div>
            <p>{preset.role}</p>
            <p className="muted">{preset.files_present ? "files on disk" : "file missing"} · ctx <code>{preset.ctx_size || "—"}</code> · split <code>{preset.tensor_split || "one card"}</code></p>
          </article>
        ))}
        {error && <p className="error">{error}</p>}
      </section>
      <section className="card">
        <div className="toolbar" style={{ marginTop: 0 }}>
          <h2 style={{ margin: 0 }}>{bible?.tier || "T0"} rules</h2>
          <span className="badge badge-accent">{bible?.deny_tags.length ?? 0} deny terms</span>
        </div>
        <ul>{(bible?.rules || []).map((rule) => <li key={rule}>{rule}</li>)}</ul>
        <p className="muted">Training deny list: {bible?.deny_tags.length ?? 0} terms from the model lock.</p>
        {(bible?.deny_tags || []).length > 0 && (
          <div className="row compact" style={{ marginTop: "0.5rem" }}>
            {(bible?.deny_tags || []).map((tag) => (
              <span key={tag} className="badge">{tag}</span>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
