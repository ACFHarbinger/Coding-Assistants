import { useEffect, useState } from "react";
import { getJson } from "../api";

export function Provenance() {
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [missing, setMissing] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getJson<{ rows: Record<string, unknown>[]; missing: boolean }>("/provenance?limit=40")
      .then((body) => {
        setRows(body.rows);
        setMissing(body.missing);
      })
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "provenance failed"));
  }, []);

  if (error) return <p className="error">{error}</p>;
  return (
    <section className="card">
      <h2>Provenance</h2>
      {missing && <p className="muted">No provenance log yet. A batch the owner runs appends one row per asset.</p>}
      {!missing && rows.length === 0 && <p className="muted">The log is empty.</p>}
      <ul className="plain">
        {rows.map((row, index) => (
          <li key={index}>
            {typeof row.asset_id === "string" ? `${row.asset_id} · seed ${String(row.seed ?? "")}` : JSON.stringify(row)}
          </li>
        ))}
      </ul>
    </section>
  );
}
