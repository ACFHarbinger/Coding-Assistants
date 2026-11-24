import { useState } from "react";
import { MEDIA_CHANGED, postJson } from "../api";
import { ratingNote, refText, SCORE_LABELS, type InspectRef } from "../inspect/helpers";

type Props = { a: InspectRef | null; b: InspectRef | null; worktree: string; mode: string };
type V = "keep" | "maybe" | "reject";

/** Rates image B (with a note naming A) through the existing /media/verdict endpoint. */
export function InspectRating({ a, b, worktree, mode }: Props) {
  const [score, setScore] = useState<number | null>(null);
  const [note, setNote] = useState("");
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");

  const save = async (verdict: V) => {
    if (!b) return;
    setError("");
    setStatus("");
    try {
      await postJson("/media/verdict", {
        root: b.root,
        path: b.path,
        verdict,
        note: ratingNote(a, mode, note),
        watched_all: true,
        ...(worktree ? { worktree } : {}),
        ...(score !== null ? { score } : {}),
      });
      setStatus(`Saved ${verdict}${score !== null ? `, score ${score}` : ""} for ${refText(b)}`);
      window.dispatchEvent(new Event(MEDIA_CHANGED));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "could not save the rating");
    }
  };

  return (
    <section className="inspect-rating" aria-label="Rating">
      <h3>Your rating of B</h3>
      <div className="inspect-scores" role="radiogroup" aria-label="Score from 0 to 4">
        {SCORE_LABELS.map((label, n) => (
          <button
            key={n}
            type="button"
            role="radio"
            aria-checked={score === n}
            aria-label={`Score ${label}`}
            className={score === n ? "" : "quiet"}
            onClick={() => setScore(score === n ? null : n)}
          >
            {n}
          </button>
        ))}
      </div>
      <textarea aria-label="Note for this pair" rows={2} value={note} placeholder="Note for this pair (A is named automatically)" onChange={(e) => setNote(e.target.value)} />
      <div className="inspect-verdicts">
        {(["keep", "maybe", "reject"] as const).map((v) => (
          <button key={v} type="button" disabled={!b} aria-label={`Save ${v} for image B`} onClick={() => void save(v)}>
            {v}
          </button>
        ))}
      </div>
      {!b && <p className="muted">Choose image B to rate it.</p>}
      {status && <p role="status">{status}</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}
