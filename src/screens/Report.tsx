import { useEffect, useState } from "react";
import { getJson } from "../api";

interface Metrics {
  telemetry: { runs: number; wins: number; losses: number; win_rate: number | null; events: number; source: string };
  ledger: { gross_cents: number; cost_cents: number; net_cents: number; entries: number };
  markdown: string;
  disclaimer: string;
}

interface WorkflowCheck {
  ok: boolean;
  workflows: { name: string; format: string; issues: string[] }[];
}

function money(cents: number): string {
  return `$${(cents / 100).toFixed(2)}`;
}

export function Report() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [check, setCheck] = useState<WorkflowCheck | null>(null);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getJson<Metrics>("/metrics").then(setMetrics).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "metrics failed"));
    getJson<WorkflowCheck>("/workflows/check").then(setCheck).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "workflow check failed"));
  }, []);

  const rate = metrics && metrics.telemetry.win_rate !== null ? `${(metrics.telemetry.win_rate * 100).toFixed(1)}%` : "no finished runs";
  return (
    <div className="grid">
      <section className="card">
        <div className="toolbar" style={{ marginTop: 0 }}>
          <h2 style={{ margin: 0 }}>Weekly report</h2>
          {metrics && (
            <button
              type="button"
              className="quiet sm"
              onClick={() => {
                void navigator.clipboard?.writeText(metrics.markdown);
                setCopied(true);
              }}
            >
              {copied ? "Copied markdown" : "Copy markdown"}
            </button>
          )}
        </div>
        {error && <p className="error">{error}</p>}
        <p className="muted">{metrics?.disclaimer}</p>
        {metrics && (
          <>
            <p>{metrics.telemetry.runs} runs · {metrics.telemetry.wins} wins · {metrics.telemetry.losses} losses · {rate} · {metrics.telemetry.events} events · source {metrics.telemetry.source}</p>
            <p>Gross {money(metrics.ledger.gross_cents)} · cost {money(metrics.ledger.cost_cents)} · net {money(metrics.ledger.net_cents)} · {metrics.ledger.entries} ledger entries</p>
            <pre>{metrics.markdown}</pre>
          </>
        )}
      </section>
      <section className="card">
        <div className="toolbar" style={{ marginTop: 0 }}>
          <h2 style={{ margin: 0 }}>Workflow check</h2>
          {check && (
            <span className={check.ok ? "badge badge-ok" : "badge badge-error"}>
              {check.ok ? "All clean" : "Issues found"}
            </span>
          )}
        </div>
        <p className={check?.ok ? "ok" : "error"}>{check ? (check.ok ? "Pinned workflows match the segment format." : "Workflow check found issues.") : "Loading the workflow check."}</p>
        <ul className="plain">
          {(check?.workflows || []).map((item) => (
            <li key={item.name} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.4rem" }}>
              <span>
                <strong>{item.name}</strong> · <code>{item.format}</code>
                {item.issues.length > 0 ? ` · ${item.issues.join("; ")}` : ""}
              </span>
              <span className={item.issues.length === 0 ? "badge badge-ok" : "badge badge-warn"}>
                {item.issues.length === 0 ? "ok" : `${item.issues.length} issue(s)`}
              </span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
