import { useEffect, useMemo, useState } from "react";
import { getJson } from "../api";

export function Provenance() {
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [missing, setMissing] = useState(false);
  const [limit, setLimit] = useState(40);
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");

  async function load(nextLimit: number) {
    setError("");
    try {
      const body = await getJson<{ rows: Record<string, unknown>[]; missing: boolean }>(`/provenance?limit=${nextLimit}`);
      setRows(body.rows || []);
      setMissing(body.missing);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "provenance failed");
    }
  }

  useEffect(() => {
    void load(limit);
  }, [limit]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter((row) => JSON.stringify(row).toLowerCase().includes(q));
  }, [rows, query]);

  if (error) return <p className="error">{error}</p>;
  return (
    <section className="card">
      <div className="toolbar" style={{ marginTop: 0 }}>
        <div className="toolbar-group">
          <h2 style={{ margin: 0 }}>Provenance</h2>
          <span className="badge badge-info">{filtered.length} / {rows.length} rows</span>
        </div>
        <div className="toolbar-group">
          <input
            type="search"
            aria-label="Filter provenance rows"
            placeholder="Filter by asset_id, workflow, seed, sha…"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            style={{ width: "16rem", marginTop: 0 }}
          />
          <select
            aria-label="Row limit"
            value={limit}
            onChange={(event) => setLimit(Number(event.target.value))}
            style={{ width: "6.5rem", marginTop: 0 }}
          >
            <option value={40}>40 rows</option>
            <option value={100}>100 rows</option>
            <option value={200}>200 rows</option>
          </select>
          <button type="button" className="quiet sm" onClick={() => void load(limit)}>Refresh</button>
        </div>
      </div>
      {missing && <p className="muted">No provenance log yet. A batch the owner runs appends one row per asset.</p>}
      {!missing && rows.length === 0 && <p className="muted">The log is empty.</p>}
      {filtered.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Asset & Seed</th>
              <th>Workflow</th>
              <th>Prompt SHA</th>
              <th>Recorded</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((row, index) => {
              const assetText =
                typeof row.asset_id === "string"
                  ? `${row.asset_id} · seed ${String(row.seed ?? "")}`
                  : JSON.stringify(row);
              const workflow = typeof row.workflow === "string" ? row.workflow : "—";
              const sha = typeof row.prompt_sha256 === "string" ? row.prompt_sha256.slice(0, 10) : "—";
              const date = typeof row.created_at === "string" || typeof row.timestamp === "string"
                ? String(row.created_at || row.timestamp)
                : "—";
              return (
                <tr key={index}>
                  <td><strong>{assetText}</strong></td>
                  <td><code>{workflow}</code></td>
                  <td><code>{sha}</code></td>
                  <td className="muted">{date}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </section>
  );
}
