import { useEffect, useMemo, useState } from "react";
import { getJson, postJson } from "../api";
import type { LedgerRow } from "../types";

interface Catalog {
  workflows: { name: string; format: string; pipeline: string[]; issues: string[] }[];
  prompts: { asset_id: string; workflow: string; seed: number; target: string; issues: string[] }[];
  style: { positive_prefix: string; negative_block: string; lora_name: string };
  nodes: { id: string; commit: string; license: string }[];
}

function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let value = bytes;
  let idx = 0;
  while (value >= 1024 && idx < units.length - 1) {
    value /= 1024;
    idx += 1;
  }
  return `${value.toFixed(idx >= 2 ? 2 : 0)} ${units[idx]}`;
}

export function Library() {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [rows, setRows] = useState<LedgerRow[]>([]);
  const [root, setRoot] = useState("");
  const [query, setQuery] = useState("");
  const [issuesOnly, setIssuesOnly] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [hashNote, setHashNote] = useState("");

  useEffect(() => {
    getJson<Catalog>("/catalog").then(setCatalog).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "catalog failed"));
    getJson<{ models_root: string; rows: LedgerRow[] }>("/ledger").then((body) => {
      setRoot(body.models_root);
      setRows(body.rows || []);
    }).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "ledger failed"));
  }, []);

  const workflows = catalog?.workflows || [];
  const prompts = catalog?.prompts || [];
  const nodes = catalog?.nodes || [];
  const modelsPresent = rows.filter((r) => r.present && r.size_matches).length;

  const filteredWorkflows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return workflows.filter((item) => {
      if (issuesOnly && item.issues.length === 0) return false;
      if (!q) return true;
      return item.name.toLowerCase().includes(q) || item.pipeline.join(" ").toLowerCase().includes(q);
    });
  }, [workflows, query, issuesOnly]);

  const filteredPrompts = useMemo(() => {
    const q = query.trim().toLowerCase();
    return prompts.filter((item) => {
      if (issuesOnly && item.issues.length === 0) return false;
      if (!q) return true;
      return (
        item.asset_id.toLowerCase().includes(q) ||
        item.workflow.toLowerCase().includes(q) ||
        item.target.toLowerCase().includes(q)
      );
    });
  }, [prompts, query, issuesOnly]);

  return (
    <div>
      {error && <p className="error">{error}</p>}
      <div className="stat-grid">
        <div className="stat-card">
          <span className="stat-label">Workflows</span>
          <strong className="stat-value">{workflows.length}</strong>
          <span className="stat-meta">{workflows.filter((w) => w.issues.length === 0).length} clean</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Prompt Recipes</span>
          <strong className="stat-value">{prompts.length}</strong>
          <span className="stat-meta">{filteredPrompts.length} shown</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Custom Nodes</span>
          <strong className="stat-value">{nodes.length}</strong>
          <span className="stat-meta">pinned commits</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Models on Disk</span>
          <strong className="stat-value">{modelsPresent} / {rows.length}</strong>
          <span className="stat-meta">size verified</span>
        </div>
      </div>

      <section className="card">
        <h2>Style</h2>
        <p>{catalog?.style.positive_prefix}</p>
        <p className="muted">{catalog?.style.negative_block}</p>
        <p className="muted">LoRA name: <code>{catalog?.style.lora_name || "none pinned"}</code></p>
      </section>

      <section className="card">
        <div className="toolbar" style={{ marginTop: 0 }}>
          <h2 style={{ margin: 0 }}>Workflows and prompts</h2>
          <div className="toolbar-group">
            <input
              type="search"
              aria-label="Filter workflows and prompts"
              placeholder="Search asset_id, workflow, target…"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              style={{ width: "16rem", marginTop: 0 }}
            />
            <button
              type="button"
              className={issuesOnly ? "" : "quiet"}
              onClick={() => setIssuesOnly((prev) => !prev)}
            >
              {issuesOnly ? "Issues only" : "All items"}
            </button>
          </div>
        </div>
        <h3>Workflows ({filteredWorkflows.length})</h3>
        <ul className="plain">
          {filteredWorkflows.map((item) => (
            <li key={item.name} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
              <span>
                <strong>{item.name}</strong> · <span className="badge">{item.format}</span> · {item.pipeline.join(" → ")}
                {item.issues.length ? ` · ${item.issues.join("; ")}` : ""}
              </span>
              <span className={item.issues.length === 0 ? "badge badge-ok" : "badge badge-warn"}>
                {item.issues.length === 0 ? "ok" : `${item.issues.length} issue(s)`}
              </span>
            </li>
          ))}
        </ul>
        <h3 style={{ marginTop: "0.9rem" }}>Prompts ({filteredPrompts.length})</h3>
        <ul className="plain" style={{ maxHeight: "22rem", overflowY: "auto" }}>
          {filteredPrompts.map((item) => (
            <li key={item.asset_id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
              <span>
                <strong>{item.asset_id}</strong> · <code>{item.workflow}</code> · seed <code>{item.seed}</code> · {item.target}
                {item.issues.length ? ` · ${item.issues.join("; ")}` : ""}
              </span>
              <span className={item.issues.length === 0 ? "badge badge-ok" : "badge badge-warn"}>
                {item.issues.length === 0 ? "ready" : "issues"}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section className="card">
        <h2>Custom nodes</h2>
        <ul className="plain">
          {nodes.map((node) => (
            <li key={node.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span><strong>{node.id}</strong> · <span className="badge">{node.license}</span></span>
              <code>{node.commit.slice(0, 12)}</code>
            </li>
          ))}
        </ul>
      </section>

      <section className="card">
        <h2>Model ledger</h2>
        <p className="muted">{root}. Hashing reads the whole file.</p>
        {hashNote && <p className="ok">{hashNote}</p>}
        <table>
          <thead><tr><th>File</th><th>Licence</th><th>Size</th><th>On disk</th><th></th></tr></thead>
          <tbody>
            {rows.map((row) => {
              const statusText = row.present ? (row.size_matches ? "size matches" : "size differs") : "missing";
              const statusClass = row.present ? (row.size_matches ? "badge badge-ok" : "badge badge-warn") : "badge badge-error";
              return (
                <tr key={row.key}>
                  <td><code>{row.key}</code></td>
                  <td><span className="badge">{row.license}</span></td>
                  <td>{formatBytes(row.size || 0)}</td>
                  <td><span className={statusClass}>{statusText}</span></td>
                  <td>
                    <button type="button" className="quiet sm" disabled={busy === row.key || !row.present} onClick={() => {
                      setBusy(row.key);
                      setHashNote(`Reading ${row.key}.`);
                      postJson<{ matches: boolean; sha256: string }>("/ledger/hash", { key: row.key })
                        .then((result) => setHashNote(result.matches ? `${row.key} matches the lock.` : `${row.key} hash differs.`))
                        .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "hash failed"))
                        .finally(() => setBusy(""));
                    }}>Hash this file</button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>
    </div>
  );
}
