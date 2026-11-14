import { useCallback, useEffect, useState } from "react";
import { getJson } from "../api";
import type { CatalogStats } from "../catalogTypes";
import { STATS_PATH } from "../catalogTypes";

const PASS_ALARM = 0.9;

function CountTable(props: { title: string; rows: Record<string, number> }) {
  const entries = Object.entries(props.rows).sort((a, b) => b[1] - a[1]);
  if (entries.length === 0) {
    return (
      <article className="card">
        <h3>{props.title}</h3>
        <p className="muted">No rows</p>
      </article>
    );
  }
  return (
    <article className="card">
      <h3>{props.title}</h3>
      <table className="data-table compact">
        <thead>
          <tr>
            <th>Key</th>
            <th>Count</th>
          </tr>
        </thead>
        <tbody>
          {entries.map(([key, count]) => (
            <tr key={key}>
              <td>{key || "(empty)"}</td>
              <td>{count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </article>
  );
}

function TagTable(props: { title: string; rows: { tag: string; count: number }[] }) {
  if (props.rows.length === 0) {
    return (
      <article className="card">
        <h3>{props.title}</h3>
        <p className="muted">No tags</p>
      </article>
    );
  }
  return (
    <article className="card">
      <h3>{props.title}</h3>
      <table className="data-table compact">
        <thead>
          <tr>
            <th>Tag</th>
            <th>Count</th>
          </tr>
        </thead>
        <tbody>
          {props.rows.map((row) => (
            <tr key={row.tag}>
              <td>{row.tag}</td>
              <td>{row.count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </article>
  );
}

export function Dataset() {
  const [stats, setStats] = useState<CatalogStats | null>(null);
  const [dataset, setDataset] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setError("");
    const path = dataset.trim() ? `${STATS_PATH}?dataset=${encodeURIComponent(dataset.trim())}` : STATS_PATH;
    try {
      const body = await getJson<CatalogStats>(path);
      setStats(body);
    } catch (reason: unknown) {
      setStats(null);
      setError(reason instanceof Error ? reason.message : "stats failed");
    }
  }, [dataset]);

  useEffect(() => {
    void load();
  }, [load]);

  const passRate = stats?.filter_pass_rate ?? null;
  const passAlarm = passRate !== null && passRate < PASS_ALARM;
  const allowlistDefect = (stats?.allowlist_as_blocker?.length ?? 0) > 0;

  return (
    <div>
      <section className="card grid-wide">
        <h2>Catalog dataset stats</h2>
        <p className="muted">
          Live data from <code>{STATS_PATH}</code> (broker-backed). No numbers are fabricated in the desk.
        </p>
        <div className="chip-input-row" style={{ marginTop: "0.65rem" }}>
          <label htmlFor="dataset-version">Dataset version id (optional)</label>
          <input
            id="dataset-version"
            type="text"
            value={dataset}
            onChange={(e) => setDataset(e.target.value)}
            placeholder="uuid from POST /catalog/datasets"
          />
          <button type="button" className="quiet sm" onClick={() => void load()}>
            Reload stats
          </button>
        </div>
        {error && <p className="error">{error}</p>}
      </section>

      {stats && (
        <>
          <div className="stat-grid">
            <div className="stat-card">
              <span className="stat-label">Images</span>
              <strong className="stat-value">{stats.images}</strong>
              <span className="stat-meta">list v{stats.list_version}</span>
            </div>
            <div className="stat-card">
              <span className="stat-label">Scope</span>
              <strong className="stat-value">{stats.dataset ? "Version" : "Catalog"}</strong>
              <span className="stat-meta">{stats.dataset ?? "all rows"}</span>
            </div>
            {(passAlarm || allowlistDefect) && (
              <div className="stat-card">
                <span className="stat-label">Alerts</span>
                <span className="badge badge-error">Review gate health</span>
              </div>
            )}
          </div>
          <div className="effective-panels">
            <TagTable title="Top tags" rows={stats.tag_histogram} />
            <CountTable title="Site ratings" rows={stats.by_site_rating} />
            <CountTable title="Sources" rows={stats.by_source_site} />
            <CountTable title="Content tiers" rows={stats.by_content_tier} />
            <CountTable title="Review states" rows={stats.by_review_state} />
            <CountTable title="Media types" rows={stats.by_media_type} />
          </div>
          <section className="card grid-wide">
            <h2>§10.2 filter pass rate</h2>
            <p>
              Pass rate: <strong>{(stats.filter_pass_rate * 100).toFixed(1)}%</strong>
              {passAlarm && (
                <span className="badge badge-error" style={{ marginLeft: "0.5rem" }}>
                  below 90% alarm
                </span>
              )}
            </p>
            <TagTable title="Top blocking tags" rows={stats.blocking_tags} />
            {allowlistDefect && (
              <p className="error">
                Defect: allowlisted tag(s) appear as blockers: {stats.allowlist_as_blocker.join(", ")}
              </p>
            )}
          </section>
          <section className="card grid-wide">
            <h2>§10.3 / §10.4 hit panels</h2>
            <table className="data-table compact">
              <thead>
                <tr>
                  <th>Panel</th>
                  <th>Hits</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>§10.4 character blocks (in-scope)</td>
                  <td>{stats.character_block_hits}</td>
                </tr>
                <tr>
                  <td>§10.3 style-artist (style probe on)</td>
                  <td>{stats.style_artist_hits}</td>
                </tr>
              </tbody>
            </table>
          </section>
          <section className="card grid-wide">
            <h2>Quality signals</h2>
            <div className="stat-grid">
              <div className="stat-card">
                <span className="stat-label">Missing captions</span>
                <strong className="stat-value">{stats.missing_captions}</strong>
              </div>
              <div className="stat-card">
                <span className="stat-label">Near-dup clusters (pHash)</span>
                <strong className="stat-value">{stats.near_dup_clusters}</strong>
              </div>
              {stats.widths ? (
                <div className="stat-card">
                  <span className="stat-label">Widths (px)</span>
                  <strong className="stat-value">
                    {stats.widths.min}–{stats.widths.max}
                  </strong>
                </div>
              ) : (
                <div className="stat-card">
                  <span className="stat-label">Widths</span>
                  <span className="muted">—</span>
                </div>
              )}
              {["Waifu v3", "Aesthetic v2.5"].map((label) => {
                const summary = label === "Waifu v3" ? stats.aesthetic_waifu_v3 : stats.aesthetic_v25;
                return (
                  <div key={label} className="stat-card">
                    <span className="stat-label">{label}</span>
                    {summary ? (
                      <>
                        <strong className="stat-value">{summary.mean.toFixed(2)}</strong>
                        <span className="stat-meta">
                          {summary.min.toFixed(2)} – {summary.max.toFixed(2)}
                        </span>
                      </>
                    ) : (
                      <span className="muted">—</span>
                    )}
                  </div>
                );
              })}
            </div>
            <CountTable title="Skip log by rule" rows={stats.skip_log_by_rule} />
          </section>
        </>
      )}
    </div>
  );
}