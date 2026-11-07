import { useEffect, useState } from "react";
import { getJson, postJson } from "../api";

interface Plan {
  output_name: string;
  resolution: number;
  epochs: number;
  repeats: number;
  checkpoint_key: string;
  checkpoint_present: boolean;
  sd_scripts_commit: string;
  trainer_present: boolean;
  dataset_dir: string;
  dataset_present: boolean;
  command: string;
  notes: string[];
}

interface NetworkVariant {
  id: string;
  module: string;
  available: boolean;
  dim: number;
  alpha: number;
  command: string;
  reason: string;
  note: string;
}

export function Training() {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [dataset, setDataset] = useState("");
  const [browsePath, setBrowsePath] = useState("");
  const [directories, setDirectories] = useState<string[]>([]);
  const [errors, setErrors] = useState<string[]>([]);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [networks, setNetworks] = useState<NetworkVariant[]>([]);
  const [networksError, setNetworksError] = useState("");

  useEffect(() => {
    getJson<Plan>("/training").then((body) => {
      setPlan(body);
      setDataset(body.dataset_dir);
      setBrowsePath(body.dataset_dir);
    }).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "plan failed"));
    getJson<{ variants: NetworkVariant[] }>("/training/networks")
      .then((body) => setNetworks(body.variants))
      .catch((reason: unknown) => setNetworksError(reason instanceof Error ? reason.message : "network plans failed"));
  }, []);

  async function load(path: string) {
    const body = await getJson<{ path: string; directories: string[] }>(`/browse?path=${encodeURIComponent(path)}`);
    setBrowsePath(body.path);
    setDirectories(body.directories);
  }

  return (
    <div className="grid">
      <section className="card">
        <h2>Network plans</h2>
        <p className="muted">The desk does not launch training. These are pinned module plans only.</p>
        {networks.length === 0 && !networksError && <p className="muted">Loading network plans.</p>}
        {networks.map((variant) => (
          <article key={variant.id} style={{ borderBottom: "1px solid var(--border)", paddingBottom: "0.75rem", marginBottom: "0.75rem" }}>
            <div className="toolbar" style={{ marginTop: 0 }}>
              <h3 style={{ margin: 0 }}>{variant.id}</h3>
              <span className={variant.available ? "badge badge-ok" : "badge badge-warn"}>
                {variant.available ? "available" : "unavailable"}
              </span>
            </div>
            <p><code>{variant.module}</code> · dim {variant.dim} / alpha {variant.alpha}</p>
            {variant.available ? null : <p className="error">{variant.reason}</p>}
            <pre>{variant.command}</pre>
            <div className="row compact">
              <button
                type="button"
                className="quiet sm"
                onClick={() => {
                  void navigator.clipboard?.writeText(variant.command);
                  setMessage(`Copied ${variant.id} command.`);
                }}
              >
                Copy command
              </button>
            </div>
            <p className="muted">{variant.note}</p>
          </article>
        ))}
        {networksError && <p className="error">{networksError}</p>}
      </section>
      <section className="card">
        <h2>Plan</h2>
        {!plan && <p className="muted">Loading the pinned plan.</p>}
        {plan && (
          <>
            <p><strong>{plan.output_name}</strong> · {plan.resolution}px · {plan.epochs} epochs · {plan.repeats} repeats</p>
            <div className="row compact" style={{ marginBottom: "0.5rem" }}>
              <span className={plan.checkpoint_present ? "badge badge-ok" : "badge badge-error"}>
                checkpoint: {plan.checkpoint_present ? "on disk" : "missing"}
              </span>
              <span className={plan.trainer_present ? "badge badge-ok" : "badge badge-error"}>
                trainer: {plan.trainer_present ? "present" : "missing"}
              </span>
              <span className={plan.dataset_present ? "badge badge-ok" : "badge badge-warn"}>
                dataset: {plan.dataset_present ? "present" : "missing"}
              </span>
            </div>
            <p>Checkpoint <code>{plan.checkpoint_key}</code> · {plan.checkpoint_present ? "on disk" : "missing"}</p>
            <p>sd-scripts <code>{plan.sd_scripts_commit.slice(0, 12)}</code> · trainer {plan.trainer_present ? "present" : "missing"} · dataset {plan.dataset_present ? "present" : "missing"}</p>
            <pre>{plan.command}</pre>
            <div className="row compact">
              <button
                type="button"
                className="quiet sm"
                onClick={() => {
                  void navigator.clipboard?.writeText(plan.command);
                  setMessage("Copied pinned plan command.");
                }}
              >
                Copy plan command
              </button>
            </div>
            <ul>{plan.notes.map((note) => <li key={note}>{note}</li>)}</ul>
          </>
        )}
        <p className="muted">This screen does not start training.</p>
      </section>
      <section className="card">
        <h2>Dataset gate</h2>
        <label htmlFor="dataset">Dataset directory</label>
        <input id="dataset" value={dataset} onChange={(event) => setDataset(event.target.value)} />
        <div className="row">
          <button type="button" onClick={() => load(dataset || browsePath).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "browse failed"))}>Browse</button>
          <button type="button" onClick={() => {
            setError("");
            postJson<{ ok: boolean; errors: string[] }>("/training/gate", { dataset_dir: dataset })
              .then((body) => {
                setErrors(body.errors);
                setMessage(body.ok ? "Dataset gate passed." : "Dataset gate found problems.");
              })
              .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "gate failed"));
          }}>Run gate</button>
        </div>
        <p className="muted">{browsePath}</p>
        <ul className="plain">
          {directories.map((name) => (
            <li key={name}>
              <button type="button" className="quiet" onClick={() => {
                const next = `${browsePath.replace(/\/$/, "")}/${name}`;
                setDataset(next);
                load(next).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "browse failed"));
              }}>{name}</button>
            </li>
          ))}
        </ul>
        <p className={error ? "error" : "ok"}>{error || message}</p>
        <ul>{errors.map((item) => <li key={item}>{item}</li>)}</ul>
      </section>
    </div>
  );
}
