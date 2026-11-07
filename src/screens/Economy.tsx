import { useEffect, useState } from "react";
import { getJson, postJson } from "../api";
import { Bars } from "../components/Bars";

interface Entry {
  id: string;
  sku: string;
  kind: string;
  date: string;
  units: number;
  price_cents: number;
  note: string;
}

interface Ledger {
  disclaimer: string;
  gross_cents: number;
  cost_cents: number;
  net_cents: number;
  by_sku: { sku: string; gross_cents: number; cost_cents: number; units: number }[];
  entries: Entry[];
}

function money(cents: number): string {
  return `$${(cents / 100).toFixed(2)}`;
}

export function Economy() {
  const [ledger, setLedger] = useState<Ledger | null>(null);
  const [sku, setSku] = useState("base");
  const [kind, setKind] = useState("sale");
  const [date, setDate] = useState("2026-11-06");
  const [units, setUnits] = useState(1);
  const [dollars, setDollars] = useState("0.00");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  function load() {
    return getJson<Ledger>("/economy").then(setLedger);
  }

  useEffect(() => {
    load().catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "ledger failed"));
  }, []);

  return (
    <div>
      {ledger && (
        <div className="stat-grid">
          <div className="stat-card">
            <span className="stat-label">Gross Revenue</span>
            <strong className="stat-value">{money(ledger.gross_cents)}</strong>
            <span className="stat-meta">{ledger.by_sku.length} active SKUs</span>
          </div>
          <div className="stat-card">
            <span className="stat-label">Recorded Cost</span>
            <strong className="stat-value">{money(ledger.cost_cents)}</strong>
            <span className="stat-meta">fees & expenses</span>
          </div>
          <div className="stat-card">
            <span className="stat-label">Net Balance</span>
            <strong className="stat-value">{money(ledger.net_cents)}</strong>
            <span className="stat-meta">{ledger.net_cents >= 0 ? "positive" : "deficit"}</span>
          </div>
          <div className="stat-card">
            <span className="stat-label">Ledger Entries</span>
            <strong className="stat-value">{ledger.entries.length}</strong>
            <span className="stat-meta">manual entries</span>
          </div>
        </div>
      )}
      <div className="grid">
        <section className="card">
          <h2>Monetization ledger</h2>
          <p className="muted">{ledger?.disclaimer}</p>
          <p className="muted">The AO DLC is the roadmap presentation pack. This ledger is not a Steamworks report, and it starts empty.</p>
          {ledger && (
            <>
              <p>Gross {money(ledger.gross_cents)} · cost {money(ledger.cost_cents)} · net {money(ledger.net_cents)}</p>
              <Bars rows={ledger.by_sku.map((row) => ({ label: row.sku, value: row.gross_cents }))} />
              <table>
                <thead><tr><th>Date</th><th>SKU</th><th>Kind</th><th>Units</th><th>Price</th><th>Note</th></tr></thead>
                <tbody>
                  {ledger.entries.map((entry) => (
                    <tr key={entry.id}>
                      <td><code>{entry.date}</code></td>
                      <td><strong>{entry.sku}</strong></td>
                      <td>
                        <span className={entry.kind === "sale" ? "badge badge-ok" : "badge badge-warn"}>
                          {entry.kind}
                        </span>
                      </td>
                      <td>{entry.units}</td>
                      <td>{money(entry.price_cents)}</td>
                      <td>{entry.note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </section>
        <section className="card">
          <h2>Record an entry</h2>
          <label htmlFor="sku">SKU</label>
          <select id="sku" value={sku} onChange={(event) => setSku(event.target.value)}>
            <option value="base">base</option>
            <option value="ao_dlc">ao_dlc</option>
            <option value="steam_direct">steam_direct</option>
            <option value="other">other</option>
          </select>
          <label htmlFor="kind">Kind</label>
          <select id="kind" value={kind} onChange={(event) => setKind(event.target.value)}>
            <option value="sale">sale</option>
            <option value="cost">cost</option>
          </select>
          <label htmlFor="entry-date">Date</label>
          <input id="entry-date" value={date} onChange={(event) => setDate(event.target.value)} />
          <label htmlFor="units">Units</label>
          <input id="units" type="number" min={1} value={units} onChange={(event) => setUnits(Number(event.target.value))} />
          <label htmlFor="dollars">Price in dollars</label>
          <input id="dollars" value={dollars} onChange={(event) => setDollars(event.target.value)} />
          <label htmlFor="entry-note">Note</label>
          <input id="entry-note" value={note} onChange={(event) => setNote(event.target.value)} />
          <div className="row">
            <button type="button" onClick={() => {
              setError("");
              postJson("/economy/entries", {
                sku,
                kind,
                date,
                units,
                price_cents: Math.round(Number(dollars) * 100),
                note,
              }).then(() => load())
                .then(() => setMessage("Entry recorded."))
                .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "entry failed"));
            }}>Record</button>
          </div>
          <p className={error ? "error" : "ok"}>{error || message}</p>
        </section>
      </div>
    </div>
  );
}
