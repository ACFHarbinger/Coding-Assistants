import { useEffect, useMemo, useState } from "react";
import { getJson, postJson } from "../api";

/** Owner metadata for one Review item: automatic values prefilled, owner values win. */

export type MetaField = "characters" | "series" | "concepts" | "tags" | "labels" | "tier" | "note";
type ListField = "characters" | "concepts" | "tags" | "labels";
export type MetaValues = {
  characters: string[];
  series: string;
  concepts: string[];
  tags: string[];
  labels: string[];
  tier: string;
  note: string;
};
type MetaInfo = {
  curated_id?: string | null;
  batch?: string | null;
  status?: string | null;
  caption?: string;
  garments?: string[];
  warnings?: string[];
  school_flag?: boolean;
  school_tags?: string[];
  vlm_tier?: string;
  agent_tier?: string;
  allowed_target_tiers?: string[];
  source?: string;
};
export type MetaView = {
  auto?: Partial<MetaValues>;
  manual?: Partial<MetaValues>;
  manual_fields?: MetaField[];
  effective?: Partial<MetaValues>;
  info?: MetaInfo;
  sync?: { status?: string; overrides?: number };
};
type Suggest = Partial<Record<"characters" | "series" | "concepts" | "tags" | "labels", string[]>>;
type Form = { values: MetaValues; manual: MetaField[]; pending: Partial<Record<ListField, string>> };

export const META_FIELDS: MetaField[] = ["characters", "series", "concepts", "tags", "labels", "tier", "note"];
const LIST_FIELDS: ListField[] = ["characters", "concepts", "tags", "labels"];
const LABEL: Record<MetaField, string> = {
  characters: "Characters",
  series: "Series / franchise",
  concepts: "Outfit concepts",
  tags: "Tags",
  labels: "Labels",
  tier: "Tier",
  note: "Note",
};
const DRAFT_PREFIX = "rp.desk.mediaMeta.";

export const metaDraftKey = (root: string, path: string, worktree?: string) =>
  `${DRAFT_PREFIX}${root}::${worktree || ""}::${path}`;

function readDraft(key: string): Form | null {
  try {
    const raw = window.localStorage?.getItem(key);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Form;
    if (!parsed || typeof parsed !== "object" || !parsed.values || !Array.isArray(parsed.manual)) return null;
    return { values: normalizeValues(parsed.values), manual: parsed.manual.filter((f) => META_FIELDS.includes(f)), pending: parsed.pending || {} };
  } catch {
    return null;
  }
}

function writeDraft(key: string, form: Form | null) {
  try {
    if (form) window.localStorage?.setItem(key, JSON.stringify(form));
    else window.localStorage?.removeItem(key);
  } catch {
    /* drafts are a convenience only */
  }
}

const isList = (field: MetaField): field is ListField => (LIST_FIELDS as MetaField[]).includes(field);

function normalizeValues(raw: Partial<MetaValues> | undefined): MetaValues {
  const list = (v: unknown) => (Array.isArray(v) ? v.map(String).filter(Boolean) : []);
  const text = (v: unknown) => (typeof v === "string" ? v : "");
  return {
    characters: list(raw?.characters),
    series: text(raw?.series),
    concepts: list(raw?.concepts),
    tags: list(raw?.tags),
    labels: list(raw?.labels),
    tier: text(raw?.tier),
    note: text(raw?.note),
  };
}

function formFromView(view: MetaView): Form {
  const manual = (view.manual_fields || []).filter((f) => META_FIELDS.includes(f));
  return { values: normalizeValues(view.effective || view.auto), manual, pending: {} };
}

function addChip(list: string[], raw: string): string[] {
  const parts = raw
    .split(",")
    .map((p) => p.trim().replace(/\s+/g, " "))
    .filter(Boolean);
  const next = [...list];
  for (const part of parts) {
    if (!next.some((v) => v.toLowerCase() === part.toLowerCase())) next.push(part);
  }
  return next;
}

let suggestCache: Promise<Suggest> | null = null;

/** Reset the cached autocomplete values (tests, or after a save adds new ones). */
export function resetMetaSuggestions() {
  suggestCache = null;
}

function loadSuggestions(): Promise<Suggest> {
  if (!suggestCache) {
    suggestCache = getJson<Suggest>("/media/meta/suggest").catch(() => ({}));
  }
  return suggestCache;
}

const SYNC_TEXT: Record<string, string> = {
  synced: "synced to the curated index",
  "exported-no-script": "exported; curated sync script not found",
  "sync-failed": "saved, but the curated index sync failed",
  skipped: "not part of the curated index",
};

export function MetaPanel({
  root,
  path,
  worktree,
  onSaved,
}: {
  root: string;
  path: string;
  worktree?: string;
  onSaved?: (view: MetaView) => void;
}) {
  const key = metaDraftKey(root, path, worktree);
  const [view, setView] = useState<MetaView | null>(null);
  const [form, setForm] = useState<Form | null>(null);
  const [restored, setRestored] = useState(false);
  const [suggest, setSuggest] = useState<Suggest>({});
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let live = true;
    setView(null);
    setForm(null);
    setStatus("");
    setError("");
    const tree = worktree ? `&worktree=${encodeURIComponent(worktree)}` : "";
    getJson<MetaView>(`/media/meta?root=${encodeURIComponent(root)}&path=${encodeURIComponent(path)}${tree}`)
      .catch((reason: unknown) => {
        if (live) setError(reason instanceof Error ? reason.message : "could not load metadata");
        return {} as MetaView;
      })
      .then((loaded) => {
        if (!live) return;
        setView(loaded);
        const draft = readDraft(key);
        setRestored(Boolean(draft));
        setForm(draft || formFromView(loaded));
      });
    void loadSuggestions().then((s) => {
      if (live) setSuggest(s || {});
    });
    return () => {
      live = false;
    };
  }, [root, path, worktree, key]);

  const auto = useMemo(() => normalizeValues(view?.auto), [view]);

  const update = (next: Form) => {
    setForm(next);
    setStatus("");
    writeDraft(key, next);
  };

  const setField = <F extends MetaField>(field: F, value: MetaValues[F]) => {
    if (!form) return;
    const manual = form.manual.includes(field) ? form.manual : [...form.manual, field];
    update({ ...form, values: { ...form.values, [field]: value }, manual });
  };

  const setPending = (field: ListField, text: string) => {
    if (!form) return;
    update({ ...form, pending: { ...form.pending, [field]: text } });
  };

  const commitPending = (field: ListField) => {
    if (!form) return;
    const text = form.pending[field] || "";
    if (!text.trim()) return;
    const values = { ...form.values, [field]: addChip(form.values[field], text) };
    const manual = form.manual.includes(field) ? form.manual : [...form.manual, field];
    update({ ...form, values, manual, pending: { ...form.pending, [field]: "" } });
  };

  const removeChip = (field: ListField, value: string) => {
    if (!form) return;
    setField(field, form.values[field].filter((v) => v !== value));
  };

  const reset = (field: MetaField) => {
    if (!form) return;
    const pending = { ...form.pending };
    if (isList(field)) delete pending[field];
    update({ ...form, values: { ...form.values, [field]: auto[field] }, manual: form.manual.filter((f) => f !== field), pending });
  };

  const discard = () => {
    writeDraft(key, null);
    setRestored(false);
    if (view) setForm(formFromView(view));
  };

  const save = async () => {
    if (!form) return;
    let values = form.values;
    let manual = form.manual;
    for (const field of LIST_FIELDS) {
      const text = form.pending[field] || "";
      if (text.trim()) {
        values = { ...values, [field]: addChip(values[field], text) };
        if (!manual.includes(field)) manual = [...manual, field];
      }
    }
    const overrides: Partial<MetaValues> = {};
    for (const field of manual) {
      (overrides as Record<string, unknown>)[field] = values[field];
    }
    setBusy(true);
    setError("");
    try {
      const saved = await postJson<MetaView>("/media/meta", { root, path, worktree: worktree || undefined, overrides });
      writeDraft(key, null);
      setRestored(false);
      setView(saved);
      setForm(formFromView(saved));
      resetMetaSuggestions();
      void loadSuggestions().then((s) => setSuggest(s || {}));
      const sync = saved.sync?.status ? SYNC_TEXT[saved.sync.status] || saved.sync.status : "";
      setStatus(`Saved${sync ? ` · ${sync}` : ""}`);
      onSaved?.(saved);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "could not save metadata");
    } finally {
      setBusy(false);
    }
  };

  if (!form) {
    return (
      <section className="meta-panel" aria-label="Image metadata">
        <h3>Metadata</h3>
        <p className="muted">{error || "loading"}</p>
      </section>
    );
  }

  const info = view?.info || {};
  const listId = (field: MetaField) => `meta-suggest-${field}`;

  const head = (field: MetaField) => {
    const mine = form.manual.includes(field);
    return (
      <div className="meta-field-head">
        <span>{LABEL[field]}</span>
        {mine ? (
          <span className="badge badge-accent" title="Your value; it wins over the automatic one">
            yours
          </span>
        ) : (
          <span className="badge" title="Filled from the tagger, captions or batch manifest">
            auto
          </span>
        )}
        {mine && (
          <button type="button" className="quiet sm" aria-label={`Reset ${LABEL[field]}`} onClick={() => reset(field)}>
            Reset
          </button>
        )}
      </div>
    );
  };

  const chips = (field: ListField) => (
    <div className="meta-field" key={field}>
      {head(field)}
      <div className="chip-input-row">
        {form.values[field].map((value) => (
          <span key={value} className="query-chip">
            {value}
            <button
              type="button"
              className="chip-remove"
              aria-label={`Remove ${value} from ${LABEL[field]}`}
              onClick={() => removeChip(field, value)}
            >
              ×
            </button>
          </span>
        ))}
        <input
          aria-label={`Add ${LABEL[field]}`}
          list={listId(field)}
          placeholder="type, Enter to add"
          value={form.pending[field] || ""}
          onChange={(e) => setPending(field, e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              commitPending(field);
            }
          }}
          style={{ minWidth: 140, flex: "1 1 140px" }}
        />
      </div>
      <datalist id={listId(field)}>
        {(suggest[field] || [])
          .filter((v) => !form.values[field].includes(v))
          .slice(0, 200)
          .map((v) => (
            <option key={v} value={v} />
          ))}
      </datalist>
    </div>
  );

  return (
    <section className="meta-panel" aria-label="Image metadata">
      <h3>
        Metadata{" "}
        {info.source && <span className="muted" style={{ fontSize: "0.78rem", fontWeight: 400 }}>· auto from {info.source}</span>}
      </h3>
      <p className="muted" style={{ fontSize: "0.8rem" }}>
        Every field is optional. Your values are saved as overrides and always win over the automatic ones; Reset puts a
        field back to automatic.
      </p>
      {(info.warnings?.length || info.school_flag || info.caption) && (
        <div className="meta-info">
          {(info.warnings || []).map((w) => (
            <span key={w} className={`badge ${/T2/.test(w) ? "badge-error" : "badge-warn"}`}>
              {w}
            </span>
          ))}
          {info.school_flag && !(info.warnings || []).some((w) => /school/i.test(w)) && (
            <span className="badge badge-warn">⚠ school-uniform flag</span>
          )}
          {info.caption && <p className="muted" style={{ margin: "0.35rem 0 0" }}>{info.caption}</p>}
          {info.allowed_target_tiers && info.allowed_target_tiers.length > 0 && (
            <p className="muted" style={{ margin: "0.2rem 0 0", fontSize: "0.78rem" }}>
              Usable as an input for {info.allowed_target_tiers.join(", ")} targets
              {info.curated_id ? ` · curated ${info.curated_id}` : ""}
            </p>
          )}
        </div>
      )}
      {restored && (
        <p className="ok" role="status">
          Unsaved edits restored.{" "}
          <button type="button" className="quiet sm" onClick={discard}>
            Discard edits
          </button>
        </p>
      )}
      {chips("characters")}
      <div className="meta-field">
        {head("series")}
        <input
          aria-label={LABEL.series}
          list={listId("series")}
          value={form.values.series}
          onChange={(e) => setField("series", e.target.value)}
          style={{ width: "100%" }}
        />
        <datalist id={listId("series")}>
          {(suggest.series || []).slice(0, 200).map((v) => (
            <option key={v} value={v} />
          ))}
        </datalist>
      </div>
      {chips("concepts")}
      {chips("tags")}
      {chips("labels")}
      <div className="meta-field">
        {head("tier")}
        <select aria-label={LABEL.tier} value={form.values.tier} onChange={(e) => setField("tier", e.target.value)}>
          <option value="" disabled>
            —
          </option>
          <option value="T0">T0 innocuous</option>
          <option value="T1">T1 suggestive</option>
          <option value="T2">T2 explicit</option>
        </select>
        {form.values.tier === "T2" && <span className="badge badge-error" style={{ marginLeft: "0.4rem" }}>⚠ T2</span>}
      </div>
      <div className="meta-field">
        {head("note")}
        <textarea
          aria-label="Metadata note"
          rows={2}
          value={form.values.note}
          onChange={(e) => setField("note", e.target.value)}
          style={{ width: "100%" }}
        />
      </div>
      <div className="row compact">
        <button type="button" disabled={busy} onClick={() => void save()}>
          {busy ? "Saving…" : "Save metadata"}
        </button>
        {status && (
          <span className="badge badge-ok" role="status">
            {status}
          </span>
        )}
        {error && (
          <span className="error" role="alert">
            {error}
          </span>
        )}
      </div>
    </section>
  );
}
