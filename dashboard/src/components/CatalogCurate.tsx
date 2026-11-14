import { useCallback, useEffect, useMemo, useState } from "react";
import { getJson, postJson } from "../api";
import type {
  AdultReview,
  CatalogImage,
  CatalogImagesResponse,
  DatasetExportResponse,
} from "../catalogTypes";
import { DATASETS_PATH } from "../catalogTypes";

type DeskRole = "owner" | "partner";

function tierNeedsAdult(image: CatalogImage): boolean {
  const tier = image.content_tier ?? "";
  return tier === "T1" || tier === "T2";
}

function reviewStateBadge(state: string): string {
  if (state === "kept") return "badge badge-ok";
  if (state === "quarantine" || state === "needs_adult_review") return "badge badge-warn";
  if (state === "rejected") return "badge badge-error";
  return "badge";
}

export function CatalogCurate() {
  const [role, setRole] = useState<DeskRole>("owner");
  const [images, setImages] = useState<CatalogImage[]>([]);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [focus, setFocus] = useState<CatalogImage | null>(null);
  const [filter, setFilter] = useState("");
  const [purpose, setPurpose] = useState("character-charlotte");
  const [snapshotName, setSnapshotName] = useState("");
  const [triggerName, setTriggerName] = useState("charlotte");
  const [adultConfirmed, setAdultConfirmed] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [adultRouteStub, setAdultRouteStub] = useState(false);

  const triggerPreview = useMemo(() => `rp_${triggerName.trim() || "name"}`, [triggerName]);

  const load = useCallback(async () => {
    const q = filter.trim() ? `?review_state=${encodeURIComponent(filter.trim())}&limit=80` : "?limit=80";
    const body = await getJson<CatalogImagesResponse>(`/catalog/images${q}`);
    setImages(body.images);
  }, [filter]);

  useEffect(() => {
    getJson<{ role?: DeskRole }>("/session")
      .then((s) => {
        if (s.role === "partner") setRole("partner");
      })
      .catch(() => undefined);
    load().catch((reason: unknown) => {
      setError(reason instanceof Error ? reason.message : "catalog list failed");
    });
  }, [load]);

  const toggle = (id: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const selectDetail = async (image: CatalogImage) => {
    setFocus(null);
    try {
      const detail = await getJson<CatalogImage>(`/catalog/images/${image.id}`);
      setFocus(detail);
    } catch {
      setFocus(image);
    }
  };

  const recordAdultReview = async (state: "passed" | "failed") => {
    if (!focus || role !== "owner") return;
    setError("");
    setMessage("");
    try {
      await postJson<AdultReview>(`/catalog/images/${focus.id}/adult-review`, {
        state,
        notes: "",
      });
      setMessage(`Recorded adult review: ${state}.`);
      setAdultRouteStub(false);
      await selectDetail(focus);
    } catch (reason: unknown) {
      setAdultRouteStub(true);
      setError(
        reason instanceof Error
          ? `${reason.message} (POST /catalog/images/{id}/adult-review is not wired in RP-15A)`
          : "adult review route missing",
      );
    }
  };

  const exportDataset = async () => {
    if (selected.size === 0) return;
    setError("");
    setMessage("");
    try {
      const body = await postJson<DatasetExportResponse>(DATASETS_PATH, {
        image_ids: [...selected],
        purpose,
        name: snapshotName.trim() || undefined,
        trigger: triggerPreview,
        adult_confirmed: adultConfirmed,
      });
      setMessage(`Dataset version ${body.id} recorded.`);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "dataset export failed");
    }
  };

  const autoTags = focus?.tags.filter((t) => t.origin === "wd14" || t.origin === "site") ?? [];
  const ownerTags = focus?.tags.filter((t) => t.origin === "owner") ?? [];

  return (
    <CatalogCuratePanel
      error={error}
      message={message}
      adultRouteStub={adultRouteStub}
      role={role}
      filter={filter}
      onFilterChange={setFilter}
      onReload={() => void load().catch(() => undefined)}
      images={images}
      selected={selected}
      onToggle={toggle}
      onFocus={(img) => void selectDetail(img)}
      focus={focus}
      autoTags={autoTags}
      ownerTags={ownerTags}
      onAdultReview={recordAdultReview}
      purpose={purpose}
      onPurposeChange={setPurpose}
      snapshotName={snapshotName}
      onSnapshotNameChange={setSnapshotName}
      triggerName={triggerName}
      onTriggerNameChange={setTriggerName}
      triggerPreview={triggerPreview}
      adultConfirmed={adultConfirmed}
      onAdultConfirmedChange={setAdultConfirmed}
      onExport={() => void exportDataset()}
    />
  );
}

interface CatalogCurateViewProps {
  error: string;
  message: string;
  adultRouteStub: boolean;
  role: DeskRole;
  filter: string;
  onFilterChange: (v: string) => void;
  onReload: () => void;
  images: CatalogImage[];
  selected: Set<string>;
  onToggle: (id: string) => void;
  onFocus: (image: CatalogImage) => void;
  focus: CatalogImage | null;
  autoTags: CatalogImage["tags"];
  ownerTags: CatalogImage["tags"];
  onAdultReview: (state: "passed" | "failed") => void;
  purpose: string;
  onPurposeChange: (v: string) => void;
  snapshotName: string;
  onSnapshotNameChange: (v: string) => void;
  triggerName: string;
  onTriggerNameChange: (v: string) => void;
  triggerPreview: string;
  adultConfirmed: boolean;
  onAdultConfirmedChange: (v: boolean) => void;
  onExport: () => void;
}

function CatalogCuratePanel(props: CatalogCurateViewProps) {
  return (
    <section className="card grid-wide catalog-curate">
      <h2>Catalog curation</h2>
      <p className="muted">
        Lists <code>GET /catalog/images</code>; exports via <code>{DATASETS_PATH}</code>. Numbers come from the broker only.
      </p>
      {props.adultRouteStub && (
        <p className="badge badge-warn">
          Stub route: POST /catalog/images/&#123;id&#125;/adult-review not implemented in control yet.
        </p>
      )}
      {props.error && <p className="error">{props.error}</p>}
      {props.message && <p className="success">{props.message}</p>}

      <div className="chip-input-row">
        <label htmlFor="catalog-filter">review_state filter</label>
        <input
          id="catalog-filter"
          value={props.filter}
          onChange={(e) => props.onFilterChange(e.target.value)}
          placeholder="kept, quarantine, needs_adult_review…"
        />
        <button type="button" className="quiet sm" onClick={props.onReload}>
          Reload
        </button>
      </div>

      <div className="grid" style={{ marginTop: "0.75rem" }}>
        <div>
          <table className="data-table compact">
            <thead>
              <tr>
                <th />
                <th>ID</th>
                <th>Tier</th>
                <th>State</th>
              </tr>
            </thead>
            <tbody>
              {props.images.map((image) => (
                <tr key={image.id}>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={`Select ${image.id}`}
                      checked={props.selected.has(image.id)}
                      onChange={() => props.onToggle(image.id)}
                    />
                  </td>
                  <td>
                    <button type="button" className="quiet sm" onClick={() => props.onFocus(image)}>
                      {image.id}
                    </button>
                  </td>
                  <td>{image.content_tier ?? "—"}</td>
                  <td>
                    <span className={reviewStateBadge(image.review_state)}>{image.review_state}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {props.focus && (
          <article className="card">
            <h3>{props.focus.id}</h3>
            <p className="muted">sha256 {props.focus.sha256.slice(0, 12)}…</p>
            <p>
              <span className={reviewStateBadge(props.focus.review_state)}>{props.focus.review_state}</span>
              {props.focus.content_tier && <span className="badge badge-accent"> {props.focus.content_tier}</span>}
            </p>
            {props.focus.review_state === "quarantine" && (
              <p className="badge badge-warn">Quarantine — inspect enrich outputs before export</p>
            )}
            {props.focus.age_signal && (
              <p className="muted">Age signal (soft): {props.focus.age_signal}</p>
            )}
            <div className="row" style={{ marginTop: "0.45rem" }}>
              {props.focus.aesthetic_waifu_v3 != null && (
                <span className="badge">Waifu {props.focus.aesthetic_waifu_v3.toFixed(2)}</span>
              )}
              {props.focus.aesthetic_v25 != null && (
                <span className="badge">AES {props.focus.aesthetic_v25.toFixed(2)}</span>
              )}
            </div>
            <h4>Auto tags</h4>
            <div className="chip-row">
              {props.autoTags.map((t) => (
                <span key={`${t.tag}-${t.origin}`} className="badge" title={`${t.category ?? ""} ${t.confidence ?? ""}`}>
                  {t.tag}
                </span>
              ))}
            </div>
            <h4>Owner tags</h4>
            <div className="chip-row">
              {props.ownerTags.length === 0 ? <span className="muted">None</span> : null}
              {props.ownerTags.map((t) => (
                <span key={t.tag} className="badge badge-ok">
                  {t.tag}
                </span>
              ))}
            </div>
            {tierNeedsAdult(props.focus) && (
              <section style={{ marginTop: "0.75rem" }}>
                <h4>Adult appearance (§13)</h4>
                <p className="muted">
                  Required for T1/T2 before <code>{DATASETS_PATH}</code>. Owner-only; never auto-passed.
                </p>
                <p>
                  Recorded:{" "}
                  <strong>{props.focus.adult_review?.state ?? "unreviewed"}</strong>
                </p>
                <AdultReviewActions role={props.role} onAdultReview={props.onAdultReview} />
              </section>
            )}
          </article>
        )}
      </div>

      <section style={{ marginTop: "1rem" }}>
        <h3>Dataset version</h3>
        <p className="muted">Trigger preview (kohya captions): <code>{props.triggerPreview}</code></p>
        <div className="form-row">
          <label htmlFor="export-purpose">Purpose</label>
          <input id="export-purpose" value={props.purpose} onChange={(e) => props.onPurposeChange(e.target.value)} />
        </div>
        <div className="form-row">
          <label htmlFor="export-name">Version name</label>
          <input id="export-name" value={props.snapshotName} onChange={(e) => props.onSnapshotNameChange(e.target.value)} />
        </div>
        <div className="form-row">
          <label htmlFor="export-trigger">Trigger name</label>
          <input
            id="export-trigger"
            value={props.triggerName}
            onChange={(e) => props.onTriggerNameChange(e.target.value)}
            disabled={props.role === "partner"}
          />
        </div>
        <label className="inline-check">
          <input
            type="checkbox"
            checked={props.adultConfirmed}
            onChange={(e) => props.onAdultConfirmedChange(e.target.checked)}
            disabled={props.role === "partner"}
          />
          adult_confirmed for export
        </label>
        <button
          type="button"
          style={{ marginTop: "0.65rem" }}
          disabled={props.selected.size === 0 || props.role === "partner"}
          onClick={props.onExport}
        >
          POST dataset ({props.selected.size} selected)
        </button>
        {props.role === "partner" && (
          <p className="muted">Partners need the dataset_export grant for POST.</p>
        )}
      </section>
    </section>
  );
}

function AdultReviewActions(props: { role: DeskRole; onAdultReview: (s: "passed" | "failed") => void }) {
  if (props.role !== "owner") {
    return <p className="muted">Partner view: adult review is read-only.</p>;
  }
  return (
    <article className="row">
      <button type="button" onClick={() => props.onAdultReview("passed")}>
        Mark adult passed
      </button>
      <button type="button" className="quiet" onClick={() => props.onAdultReview("failed")}>
        Mark failed
      </button>
    </article>
  );
}