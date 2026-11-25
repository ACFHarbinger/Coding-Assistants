import { useState } from "react";
import TimeInput, { formatTimeAs, type TimeFormat } from "./TimeInput";
import { sortTags, type Tag } from "./extractSession";

export interface CutsTagsProps {
  disabled: boolean;
  currentMs: number;
  durationMs: number;
  format: TimeFormat;
  cutStartMs: number | null;
  cutEndMs: number | null;
  cutsMs: [number, number][];
  tags: Tag[];
  onCutDraftChange: (start: number | null, end: number | null) => void;
  onCutsChange: (cuts: [number, number][]) => void;
  onTagsChange: (tags: Tag[]) => void;
  onSeek: (ms: number) => void;
}

export const CUT_ORDER_ERROR = "Start time must be before end time.";

/** Cuts (spans removed from an export) and named timeline tags, as in Image-Toolkit's extractor. */
export default function CutsTags({
  disabled, currentMs, durationMs, format, cutStartMs, cutEndMs, cutsMs, tags,
  onCutDraftChange, onCutsChange, onTagsChange, onSeek,
}: CutsTagsProps) {
  const [cutError, setCutError] = useState("");
  const [editCut, setEditCut] = useState<number | null>(null);
  const [editTag, setEditTag] = useState<number | null>(null);
  const [tagLabel, setTagLabel] = useState("");

  const addCut = (start: number | null, end: number | null) => {
    if (start === null || end === null) {
      setCutError("Set a cut start and a cut end first.");
      return;
    }
    if (start >= end) {
      setCutError(CUT_ORDER_ERROR);
      return;
    }
    setCutError("");
    onCutsChange([...cutsMs, [start, end] as [number, number]].sort((a, b) => a[0] - b[0]));
    onCutDraftChange(null, null);
  };

  const updateCut = (index: number, part: 0 | 1, ms: number | null) => {
    if (ms === null) return;
    const next = cutsMs.map((c) => [...c] as [number, number]);
    next[index][part] = ms;
    if (next[index][0] >= next[index][1]) {
      setCutError(CUT_ORDER_ERROR);
      return;
    }
    setCutError("");
    onCutsChange(next);
  };

  const addTag = () => {
    const label = tagLabel.trim() || `Tag ${tags.length + 1}`;
    onTagsChange(sortTags([...tags, { label, t_ms: Math.round(currentMs) }]));
    setTagLabel("");
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }} data-testid="cuts-tags">
      <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", alignItems: "center" }}>
        <strong style={{ fontSize: "0.86rem" }}>Cuts</strong>
        <button type="button" className="quiet sm" disabled={disabled} onClick={() => onCutDraftChange(Math.round(currentMs), cutEndMs)}>
          {cutStartMs !== null ? `Cut Start [${formatTimeAs(cutStartMs, format)}]` : "Set Cut Start"}
        </button>
        <button type="button" className="quiet sm" disabled={disabled} onClick={() => onCutDraftChange(cutStartMs, Math.round(currentMs))}>
          {cutEndMs !== null ? `Cut End [${formatTimeAs(cutEndMs, format)}]` : "Set Cut End"}
        </button>
        <button type="button" className="quiet sm" disabled={disabled} onClick={() => addCut(cutStartMs, cutEndMs)}>
          Add Cut
        </button>
        <button
          type="button"
          className="quiet sm"
          disabled={disabled}
          title="Add the current range as a cut"
          onClick={() => addCut(cutStartMs ?? 0, cutEndMs ?? durationMs)}
        >
          Add Cut from range
        </button>
        <button type="button" className="quiet sm" disabled={cutsMs.length === 0} onClick={() => onCutsChange([])}>
          Clear Cuts
        </button>
      </div>
      {cutError && (
        <p className="error" role="alert" style={{ fontSize: "0.82rem" }}>
          {cutError} Format: MM:SS:mmm, MM:SS, or SS.
        </p>
      )}
      {cutsMs.length === 0 ? (
        <p className="muted" style={{ fontSize: "0.82rem" }}>No cuts. Cut spans are removed from GIF/MP4 exports.</p>
      ) : (
        <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "flex", gap: "0.4rem", flexWrap: "wrap" }} aria-label="Cuts">
          {cutsMs.map(([a, b], i) => (
            <li key={`${a}-${b}-${i}`} className="badge" style={{ display: "inline-flex", gap: "0.3rem", alignItems: "center" }}>
              <span>[{formatTimeAs(a, format)} - {formatTimeAs(b, format)}]</span>
              <button type="button" className="quiet sm" aria-label={`Jump to cut ${i + 1}`} onClick={() => onSeek(a)}>Jump</button>
              <button type="button" className="quiet sm" aria-label={`Edit cut ${i + 1}`} onClick={() => setEditCut(editCut === i ? null : i)}>Edit</button>
              <button type="button" className="quiet sm" aria-label={`Delete cut ${i + 1}`} onClick={() => onCutsChange(cutsMs.filter((_, j) => j !== i))}>×</button>
              {editCut === i && (
                <>
                  <TimeInput label={`Cut ${i + 1} start`} valueMs={a} format={format} onCommit={(ms) => updateCut(i, 0, ms)} />
                  <TimeInput label={`Cut ${i + 1} end`} valueMs={b} format={format} onCommit={(ms) => updateCut(i, 1, ms)} />
                </>
              )}
            </li>
          ))}
        </ul>
      )}

      <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", alignItems: "center" }}>
        <strong style={{ fontSize: "0.86rem" }}>Tags</strong>
        <input
          aria-label="Tag label"
          placeholder={`Tag ${tags.length + 1}`}
          value={tagLabel}
          style={{ width: "9rem" }}
          onChange={(e) => setTagLabel(e.target.value)}
          onKeyDown={(e) => {
            e.stopPropagation();
            if (e.key === "Enter") addTag();
          }}
        />
        <button type="button" className="quiet sm" disabled={disabled} onClick={addTag}>Add Tag</button>
        <button type="button" className="quiet sm" disabled={tags.length === 0} onClick={() => onTagsChange([])}>Clear Tags</button>
      </div>
      {tags.length > 0 && (
        <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "flex", gap: "0.4rem", flexWrap: "wrap" }} aria-label="Tags">
          {tags.map((t, i) => (
            <li key={`${t.t_ms}-${i}`} className="badge" style={{ display: "inline-flex", gap: "0.3rem", alignItems: "center" }}>
              <button type="button" className="quiet sm" aria-label={`Jump to tag ${t.label}`} onClick={() => onSeek(t.t_ms)}>
                {t.label} ({formatTimeAs(t.t_ms, format)})
              </button>
              <button type="button" className="quiet sm" aria-label={`Edit tag ${t.label}`} onClick={() => setEditTag(editTag === i ? null : i)}>Edit</button>
              <button type="button" className="quiet sm" aria-label={`Delete tag ${t.label}`} onClick={() => onTagsChange(tags.filter((_, j) => j !== i))}>×</button>
              {editTag === i && (
                <>
                  <input
                    aria-label={`Tag ${i + 1} label`}
                    value={t.label}
                    style={{ width: "8rem" }}
                    onChange={(e) => onTagsChange(tags.map((x, j) => (j === i ? { ...x, label: e.target.value } : x)))}
                    onKeyDown={(e) => e.stopPropagation()}
                  />
                  <TimeInput
                    label={`Tag ${i + 1} time`}
                    valueMs={t.t_ms}
                    format={format}
                    maxMs={durationMs}
                    onCommit={(ms) => ms !== null && onTagsChange(sortTags(tags.map((x, j) => (j === i ? { ...x, t_ms: ms } : x))))}
                  />
                </>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
