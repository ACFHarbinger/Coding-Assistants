import { useEffect, useState } from "react";
import { getJson, postJson } from "../api";
import { Bars } from "../components/Bars";

interface Report {
  events: number;
  runs: number;
  wins: number;
  losses: number;
  fights: number;
  win_rate: number | null;
  cards: { id: string; count: number }[];
  bands: { band: number; count: number }[];
  encounters: { id: string; wins: number; losses: number }[];
  rejected_lines: number;
  source: string;
  benchmarks: { name: string; games_per_min: number; lines: number; verdict: string; source: string }[];
  disclaimer: string;
}

export function Stats() {
  const [report, setReport] = useState<Report | null>(null);
  const [text, setText] = useState("");
  const [path, setPath] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  function load() {
    return getJson<Report>("/stats").then(setReport);
  }

  useEffect(() => {
    load().catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "stats failed"));
  }, []);

  async function ingest(payload: { text?: string; path?: string }) {
    setError("");
    try {
      setReport(await postJson<Report>("/stats/ingest", payload));
      setMessage("Telemetry ingested.");
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "ingest failed");
    }
  }

  const rate = report && report.win_rate !== null ? `${(report.win_rate * 100).toFixed(1)}%` : "no finished runs";
  return (
    <div>
      {report && (
        <div className="stat-grid">
          <div className="stat-card">
            <span className="stat-label">Runs</span>
            <strong className="stat-value">{report.runs}</strong>
            <span className="stat-meta">{report.wins}W / {report.losses}L</span>
          </div>
          <div className="stat-card">
            <span className="stat-label">Win Rate</span>
            <strong className="stat-value">{rate}</strong>
            <span className="stat-meta">{report.fights} total fights</span>
          </div>
          <div className="stat-card">
            <span className="stat-label">Events Logged</span>
            <strong className="stat-value">{report.events}</strong>
            <span className="stat-meta">{report.rejected_lines} rejected lines</span>
          </div>
          <div className="stat-card">
            <span className="stat-label">Source</span>
            <strong className="stat-value" style={{ fontSize: "1rem" }}>{report.source}</strong>
            <span className="stat-meta">telemetry feed</span>
          </div>
        </div>
      )}
      <div className="grid">
        <section className="card">
          <h2>Game stats</h2>
          <p className="muted">{report?.disclaimer}</p>
          {!report && <p className="muted">Loading the local report.</p>}
          {report && (
            <>
              <p>{report.runs} runs · {report.wins} wins · {report.losses} losses · {report.fights} fights · win rate {rate}</p>
              <p className="muted">{report.events} events · {report.rejected_lines} rejected lines · source {report.source}</p>
              <h3>Cards</h3>
              <Bars rows={report.cards.map((card) => ({ label: card.id, value: card.count }))} />
              <h3>Allure bands</h3>
              <Bars rows={report.bands.map((band) => ({ label: `band ${band.band}`, value: band.count }))} />
              {report.encounters.length > 0 && (
                <>
                  <h3>Encounters</h3>
                  <table>
                    <thead>
                      <tr>
                        <th>Encounter</th>
                        <th>Wins</th>
                        <th>Losses</th>
                        <th>Win Rate</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.encounters.map((encounter) => {
                        const total = encounter.wins + encounter.losses;
                        const encRate = total > 0 ? `${((encounter.wins / total) * 100).toFixed(0)}%` : "—";
                        return (
                          <tr key={encounter.id}>
                            <td><strong>{encounter.id}</strong></td>
                            <td>{encounter.wins} wins</td>
                            <td>{encounter.losses} losses</td>
                            <td><span className="badge">{encRate}</span></td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </>
              )}
            </>
          )}
        </section>
        <section className="card">
          <h2>Ingest</h2>
          <label htmlFor="jsonl">Pasted JSONL</label>
          <textarea id="jsonl" value={text} onChange={(event) => setText(event.target.value)} />
          <div className="row">
            <button type="button" onClick={() => ingest({ text })}>Ingest pasted JSONL</button>
          </div>
          <label htmlFor="telemetry-path">File path</label>
          <input id="telemetry-path" value={path} onChange={(event) => setPath(event.target.value)} />
          <div className="row">
            <button type="button" className="quiet" onClick={() => ingest({ path })}>Ingest file</button>
          </div>
          <p className={error ? "error" : "ok"}>{error || message}</p>
          <h3>Recorded benchmarks</h3>
          <ul className="plain">
            {(report?.benchmarks || []).map((row) => (
              <li key={row.name} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.4rem" }}>
                <span><strong>{row.name}</strong>: {Math.round(row.games_per_min).toLocaleString()} games/min · {row.source}</span>
                <span className="badge badge-ok">{row.verdict}</span>
              </li>
            ))}
          </ul>
          <p className="muted">These are recorded measurements from the G2 notes, not a live counter.</p>
        </section>
      </div>
    </div>
  );
}
