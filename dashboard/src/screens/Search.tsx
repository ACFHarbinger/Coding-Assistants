import { useEffect, useState } from "react";
import { getJson, postJson } from "../api";
import { QueryBuilder } from "../components/QueryBuilder";
import { CATALOG_SEARCH_PATH } from "../pipelineQueryApi";
import { emptyQueryDraft } from "../pipelineQueryMock";
import type { DeskRole, TagQueryDraft } from "../pipelineQueryTypes";

interface SessionInfo {
  role?: DeskRole;
}

interface SearchHit {
  image_id: string;
  sha256_prefix: string;
  tags: string[];
}

interface SearchResponse {
  hits: SearchHit[];
  cursor: string | null;
  total_estimate: number;
}

export function Search() {
  const [role, setRole] = useState<DeskRole>("owner");
  const [source, setSource] = useState("danbooru");
  const [query, setQuery] = useState<TagQueryDraft>(emptyQueryDraft);
  const [styleFilter] = useState(false);
  const [nlQuery, setNlQuery] = useState("");
  const [hits, setHits] = useState<SearchHit[]>([]);
  const [estimate, setEstimate] = useState<number | null>(null);
  const [graphNote] = useState("Graph neighbourhood: stub (embeddings index not ready).");

  useEffect(() => {
    getJson<SessionInfo>("/session")
      .then((body) => {
        if (body.role === "partner") setRole("partner");
      })
      .catch(() => {
        /* default owner */
      });
  }, []);

  const runSearch = async () => {
    try {
      const body = await postJson<SearchResponse>(CATALOG_SEARCH_PATH, {
        source,
        query,
        style_filter: styleFilter,
        limit: 24,
      });
      setHits(body.hits);
      setEstimate(body.total_estimate);
    } catch {
      setHits([]);
      setEstimate(null);
    }
  };

  return (
    <div>
      <QueryBuilder
        mode="search"
        role={role}
        source={source}
        onSourceChange={setSource}
        query={query}
        onQueryChange={setQuery}
        styleFilter={styleFilter}
      />
      <section className="card">
        <h2>Natural language (stub)</h2>
        <p className="muted">LanceDB embeddings are not wired yet; text is not sent to a model.</p>
        <input
          type="search"
          aria-label="Natural language query"
          placeholder="Describe a scene…"
          value={nlQuery}
          onChange={(e) => setNlQuery(e.target.value)}
          disabled={role === "partner"}
          style={{ width: "100%", maxWidth: "32rem" }}
        />
      </section>
      <section className="card">
        <h2>Graph neighbourhood</h2>
        <p className="muted">{graphNote}</p>
      </section>
      <section className="card">
        <h2>Catalog results</h2>
        <button type="button" onClick={() => void runSearch()}>
          Search catalog
        </button>
        {estimate !== null && (
          <p className="muted" style={{ marginTop: "0.5rem" }}>
            Estimate: {estimate} rows (permanent-list hits hidden server-side)
          </p>
        )}
        {hits.length > 0 && (
          <table className="data-table compact" style={{ marginTop: "0.75rem" }}>
            <thead>
              <tr>
                <th>Image</th>
                <th>SHA</th>
                <th>Tags</th>
              </tr>
            </thead>
            <tbody>
              {hits.map((row) => (
                <tr key={row.image_id}>
                  <td><code>{row.image_id}</code></td>
                  <td>{row.sha256_prefix}</td>
                  <td>{row.tags.slice(0, 6).join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}