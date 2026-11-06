import { useEffect, useState } from "react";
import { getJson, postJson } from "../api";
import type { LedgerRow } from "../types";

interface Catalog {
  workflows: { name: string; format: string; pipeline: string[]; issues: string[] }[];
  prompts: { asset_id: string; workflow: string; seed: number; target: string; issues: string[] }[];
  style: { positive_prefix: string; negative_block: string; lora_name: string };
  nodes: { id: string; commit: string; license: string }[];
}

export function Library() {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [rows, setRows] = useState<LedgerRow[]>([]);
  const [root, setRoot] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [hashNote, setHashNote] = useState("");

  useEffect(() => {
    getJson<Catalog>("/catalog").then(setCatalog).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "catalog failed"));
    getJson<{ models_root: string; rows: LedgerRow[] }>("/ledger").then((body) => {
      setRoot(body.models_root);
      setRows(body.rows);
    }).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "ledger failed"));
  }, []);

  return (
    <div>
      {error && <p className="error">{error}</p>}
      <section className="card">
        <h2>Style</h2>
        <p>{catalog?.style.positive_prefix}</p>
        <p className="muted">{catalog?.style.negative_block}</p>
        <p className="muted">LoRA name: {catalog?.style.lora_name || "none pinned"}</p>
      </section>
      <section className="card">
        <h2>Workflows and prompts</h2>
        <ul className="plain">
          {(catalog?.workflows || []).map((item) => (
            <li key={item.name}><strong>{item.name}</strong> · {item.format} · {item.pipeline.join(" → ")}{item.issues.length ? ` · ${item.issues.join("; ")}` : ""}</li>
          ))}
        </ul>
        <ul className="plain">
          {(catalog?.prompts || []).map((item) => (
            <li key={item.asset_id}>{item.asset_id} · {item.workflow} · seed {item.seed} · {item.target}{item.issues.length ? ` · ${item.issues.join("; ")}` : ""}</li>
          ))}
        </ul>
      </section>
      <section className="card">
        <h2>Custom nodes</h2>
        <ul className="plain">
          {(catalog?.nodes || []).map((node) => <li key={node.id}>{node.id} · {node.license} · <code>{node.commit.slice(0, 12)}</code></li>)}
        </ul>
      </section>
      <section className="card">
        <h2>Model ledger</h2>
        <p className="muted">{root}. Hashing reads the whole file.</p>
        <p className="ok">{hashNote}</p>
        <table>
          <thead><tr><th>File</th><th>Licence</th><th>On disk</th><th></th></tr></thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.key}>
                <td><code>{row.key}</code></td>
                <td>{row.license}</td>
                <td>{row.present ? (row.size_matches ? "size matches" : "size differs") : "missing"}</td>
                <td>
                  <button type="button" className="quiet" disabled={busy === row.key || !row.present} onClick={() => {
                    setBusy(row.key);
                    setHashNote(`Reading ${row.key}.`);
                    postJson<{ matches: boolean; sha256: string }>("/ledger/hash", { key: row.key })
                      .then((result) => setHashNote(result.matches ? `${row.key} matches the lock.` : `${row.key} hash differs.`))
                      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "hash failed"))
                      .finally(() => setBusy(""));
                  }}>Hash this file</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
