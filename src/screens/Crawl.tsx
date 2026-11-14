import { useEffect, useState } from "react";
import { getJson, postJson } from "../api";
import { QueryBuilder } from "../components/QueryBuilder";
import { emptyQueryDraft } from "../pipelineQueryMock";
import type { DeskRole, TagQueryDraft } from "../pipelineQueryTypes";

interface SessionInfo {
  role?: DeskRole;
}

export function Crawl() {
  const [role, setRole] = useState<DeskRole>("owner");
  const [source, setSource] = useState("danbooru");
  const [query, setQuery] = useState<TagQueryDraft>(emptyQueryDraft);
  const [styleFilter, setStyleFilter] = useState(false);
  const [dryRun, setDryRun] = useState(true);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    getJson<SessionInfo>("/session")
      .then((body) => {
        if (body.role === "partner") setRole("partner");
      })
      .catch(() => {
        /* default owner */
      });
  }, []);

  const enqueue = async () => {
    setError("");
    setMessage("");
    try {
      const body = await postJson<{ id: string; state: string }>("/jobs/pipeline", {
        kind: "crawl",
        payload: { source, query, style_filter: styleFilter, dry_run: dryRun },
        confirm: !dryRun,
      });
      setMessage(`Crawl job queued (${body.state}): ${body.id.slice(0, 8)}…`);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "enqueue failed");
    }
  };

  return (
    <div>
      {error && <p className="error">{error}</p>}
      {message && <p className="success">{message}</p>}
      <QueryBuilder
        mode="crawl"
        role={role}
        source={source}
        onSourceChange={setSource}
        query={query}
        onQueryChange={setQuery}
        styleFilter={styleFilter}
        onStyleFilterChange={setStyleFilter}
        showDropStats
      />
      <section className="card">
        <h2>Enqueue crawl</h2>
        <p className="muted">Dry-run defaults on (RP-14 14A). Live crawl requires owner confirm when dry_run is false.</p>
        <label className="inline-check">
          <input
            type="checkbox"
            checked={dryRun}
            disabled={role === "partner"}
            onChange={(e) => setDryRun(e.target.checked)}
          />
          Dry run (no download)
        </label>
        <hr style={{ border: "none", borderTop: "1px solid var(--line)", margin: "0.85rem 0" }} />
        <button type="button" disabled={role === "partner"} onClick={() => void enqueue()}>
          {dryRun ? "Queue dry-run crawl" : "Queue crawl (owner)"}
        </button>
      </section>
    </div>
  );
}