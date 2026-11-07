import { useEffect, useMemo, useState } from "react";
import { getJson, pngUrl, postJson } from "../api";

type Choice = "left" | "right" | "neither" | "cannot_tell";
type Pick = { choice: Choice; note: string; criteria: Record<string, Choice | ""> };
type Info = { pack: string; pairs: string[]; reviewers: { name: string; submitted: boolean }[]; revealed: boolean; choices: Choice[] };
type Review = { exists: boolean; submitted: boolean; criteria?: string[]; picks?: Record<string, Pick> };
type Reveal = {
  pairs: { pair: string; left_is: string; variant: string; seed: string }[];
  counts: Record<string, Record<string, number>>;
  per_reviewer: Record<string, Record<string, Record<string, number>>>;
  reviewers: string[];
  csv: string;
  note: string;
};

const LABEL: Record<Choice, string> = { left: "Left", right: "Right", neither: "Neither", cannot_tell: "Cannot tell" };
const CHOICES: Choice[] = ["left", "right", "neither", "cannot_tell"];

function errorText(reason: unknown, fallback: string): string {
  return reason instanceof Error ? reason.message : fallback;
}

function readReviewer(): string {
  try {
    if (typeof window !== "undefined" && window.localStorage && typeof window.localStorage.getItem === "function") {
      return window.localStorage.getItem("blind.reviewer") || "";
    }
  } catch {
    // ignore
  }
  return "";
}

function writeReviewer(value: string): void {
  try {
    if (typeof window !== "undefined" && window.localStorage && typeof window.localStorage.setItem === "function") {
      window.localStorage.setItem("blind.reviewer", value);
    }
  } catch {
    // ignore
  }
}

export function Blind() {
  const [packs, setPacks] = useState<string[]>([]);
  const [pack, setPack] = useState("");
  const [info, setInfo] = useState<Info | null>(null);
  const [reviewer, setReviewer] = useState(readReviewer);
  const [criteria, setCriteria] = useState<string[]>([]);
  const [picks, setPicks] = useState<Record<string, Pick>>({});
  const [sealed, setSealed] = useState(false);
  const [current, setCurrent] = useState("");
  const [unansweredOnly, setUnansweredOnly] = useState(false);
  const [view, setView] = useState<"both" | "left" | "right">("both");
  const [full, setFull] = useState(false);
  const [natural, setNatural] = useState(0);
  const [reveal, setReveal] = useState<Reveal | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    getJson<{ packs: string[] }>("/blind")
      .then((body) => {
        setPacks(body.packs);
        setPack(body.packs.includes("owner-pack-v2") ? "owner-pack-v2" : body.packs[0] || "");
      })
      .catch((reason: unknown) => setError(errorText(reason, "packs failed")));
  }, []);

  async function loadInfo(name: string) {
    const body = await getJson<Info>(`/blind/${name}`);
    setInfo(body);
    if (!current || !body.pairs.includes(current)) setCurrent(body.pairs[0] || "");
  }

  useEffect(() => {
    if (!pack) return;
    setReveal(null);
    loadInfo(pack).catch((reason: unknown) => setError(errorText(reason, "pack failed")));
  }, [pack]);

  async function loadReview() {
    if (!pack || !reviewer.trim()) return;
    setError("");
    try {
      writeReviewer(reviewer.trim());
      const body = await getJson<Review>(`/blind/${pack}/review?reviewer=${encodeURIComponent(reviewer.trim())}`);
      setSealed(body.submitted);
      setCriteria(body.criteria || []);
      setPicks(body.picks || {});
      setMessage(body.submitted ? "This review is submitted and locked." : body.exists ? "Draft loaded." : "New review.");
    } catch (reason: unknown) {
      setError(errorText(reason, "load failed"));
    }
  }

  function setPick(patch: Partial<Pick>) {
    if (!current) return;
    const old = picks[current] || { choice: "cannot_tell" as Choice, note: "", criteria: {} };
    setPicks({ ...picks, [current]: { ...old, ...patch } });
  }

  async function save(submit: boolean) {
    setError("");
    setMessage("");
    try {
      const sendable: Record<string, Pick> = {};
      for (const [n, p] of Object.entries(picks)) {
        const per: Record<string, Choice> = {};
        for (const [k, v] of Object.entries(p.criteria)) if (v) per[k] = v;
        sendable[n] = { ...p, criteria: per };
      }
      const body = await postJson<{ submitted: boolean; answered: number }>(`/blind/${pack}/review`, {
        reviewer: reviewer.trim(),
        criteria,
        picks: sendable,
        submit,
      });
      setSealed(body.submitted);
      setMessage(body.submitted ? "Submitted. Your picks are locked." : `Draft saved (${body.answered} answered).`);
      await loadInfo(pack);
    } catch (reason: unknown) {
      setError(errorText(reason, "save failed"));
    }
  }

  async function doReveal() {
    if (!window.confirm("Reveal which side was which? Picks lock for everyone and cannot be changed afterwards.")) return;
    setError("");
    try {
      setReveal(await postJson<Reveal>(`/blind/${pack}/reveal`, { confirm: true }));
      await loadInfo(pack);
    } catch (reason: unknown) {
      setError(errorText(reason, "reveal failed"));
    }
  }

  function downloadCsv() {
    if (!reveal) return;
    const url = URL.createObjectURL(new Blob([reveal.csv], { type: "text/csv" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `${pack}-reveal.csv`;
    link.click();
    URL.revokeObjectURL(url);
  }

  const src = useMemo(() => (pack && current ? pngUrl(`/blind/${pack}/pair?n=${current}`) : ""), [pack, current]);
  const pick = picks[current];
  const totalPairs = info?.pairs.length || 0;
  const answered = info ? info.pairs.filter((n) => picks[n]).length : 0;
  const locked = sealed || Boolean(info?.revealed);

  const visiblePairs = useMemo(() => {
    if (!info) return [];
    if (!unansweredOnly) return info.pairs;
    return info.pairs.filter((n) => !picks[n] || n === current);
  }, [info, unansweredOnly, picks, current]);

  const stepPair = (delta: number) => {
    if (!info || info.pairs.length === 0) return;
    const idx = Math.max(0, info.pairs.indexOf(current));
    const next = info.pairs[(idx + delta + info.pairs.length) % info.pairs.length];
    setCurrent(next);
  };

  useEffect(() => {
    if (!info) return;
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.tagName === "SELECT")) {
        return;
      }
      if (event.key === "[") {
        event.preventDefault();
        stepPair(-1);
      } else if (event.key === "]") {
        event.preventDefault();
        stepPair(1);
      } else if (!locked) {
        if (event.key === "1") {
          event.preventDefault();
          setPick({ choice: "left" });
        } else if (event.key === "2") {
          event.preventDefault();
          setPick({ choice: "right" });
        } else if (event.key === "3") {
          event.preventDefault();
          setPick({ choice: "neither" });
        } else if (event.key === "4") {
          event.preventDefault();
          setPick({ choice: "cannot_tell" });
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const half = view !== "both";
  const innerStyle = {
    position: "relative" as const,
    overflow: "hidden" as const,
    width: full ? (half ? natural / 2 : natural) : "100%",
  };
  const imgStyle = full
    ? { display: "block", width: natural, maxWidth: "none", marginLeft: view === "right" ? -natural / 2 : 0 }
    : { display: "block", width: half ? "200%" : "100%", maxWidth: "none", marginLeft: view === "right" ? "-100%" : 0 };
  const sides: ("left" | "right")[] = view === "both" ? ["left", "right"] : [view];
  const pickText = !pick
    ? "No pick yet for this pair."
    : pick.choice === "left"
      ? "You picked the LEFT image, as it appears on screen."
      : pick.choice === "right"
        ? "You picked the RIGHT image, as it appears on screen."
        : pick.choice === "neither"
          ? "You picked: neither."
          : "You picked: cannot tell.";

  function overlay(side: "left" | "right") {
    const chosen = pick?.choice === side;
    const pos = view === "both" ? { left: side === "left" ? 0 : "50%", width: "50%" } : { left: 0, width: "100%" };
    return (
      <div
        key={side}
        role="button"
        tabIndex={locked ? -1 : 0}
        aria-pressed={chosen}
        aria-label={`Pick the ${side} image`}
        onClick={() => {
          if (!locked) setPick({ choice: side });
        }}
        onKeyDown={(event) => {
          if (!locked && (event.key === "Enter" || event.key === " ")) {
            event.preventDefault();
            setPick({ choice: side });
          }
        }}
        style={{
          position: "absolute",
          top: 0,
          bottom: 0,
          ...pos,
          boxSizing: "border-box",
          border: chosen ? "8px solid #ffb400" : "2px dashed rgba(255,255,255,0.18)",
          background: chosen ? "rgba(255,180,0,0.10)" : "transparent",
          cursor: locked ? "default" : "pointer",
        }}
      >
        <span
          style={{
            position: "absolute",
            bottom: 8,
            left: 8,
            padding: "2px 8px",
            borderRadius: 4,
            fontWeight: 700,
            color: chosen ? "#1a120c" : "#fff",
            background: chosen ? "#ffb400" : "rgba(0,0,0,0.6)",
          }}
        >
          {side === "left" ? "LEFT" : "RIGHT"}
          {chosen ? " ✓ your pick" : ""}
        </span>
      </div>
    );
  }

  return (
    <div className="grid">
      <section className="card">
        <h2>
          <span>Blind pairs</span>
          {info && (
            <span className={locked ? "badge badge-warn" : "badge badge-ok"}>
              {info.revealed ? "Revealed" : sealed ? "Sealed" : `${answered}/${totalPairs} answered`}
            </span>
          )}
        </h2>
        <p className="muted">
          You choose the criteria and the verdicts. The desk records them and does not score, rank or approve anything. Which side is the baseline is hidden until you reveal.
        </p>

        <label htmlFor="pack">Pack</label>
        <select id="pack" value={pack} onChange={(event) => setPack(event.target.value)}>
          {packs.map((name) => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </select>

        <label htmlFor="reviewer">Reviewer name</label>
        <input id="reviewer" value={reviewer} onChange={(event) => setReviewer(event.target.value)} placeholder="Your name" />
        <div className="row">
          <button type="button" onClick={loadReview} disabled={!reviewer.trim()}>
            Start or resume
          </button>
        </div>

        {info && totalPairs > 0 && (
          <div style={{ marginTop: "0.75rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.82rem" }}>
              <span className="muted">Review completion</span>
              <strong>{Math.round((answered / totalPairs) * 100)}%</strong>
            </div>
            <div className="progress-track">
              <div
                className="progress-fill ok"
                style={{ width: `${Math.round((answered / totalPairs) * 100)}%` }}
              />
            </div>
          </div>
        )}

        <h3>My criteria (optional)</h3>
        <p className="muted">Add what you want to look at, such as hands or lighting. Each pair then gets an optional choice per criterion.</p>
        {criteria.map((text, index) => (
          <div className="row" key={index}>
            <input
              value={text}
              disabled={locked}
              placeholder="e.g. hands, rim light, lineart"
              onChange={(event) => setCriteria(criteria.map((c, i) => (i === index ? event.target.value : c)))}
            />
            <button
              type="button"
              className="quiet sm"
              disabled={locked}
              onClick={() => setCriteria(criteria.filter((_, i) => i !== index))}
            >
              Remove
            </button>
          </div>
        ))}
        <div className="row">
          <button type="button" className="quiet sm" disabled={locked} onClick={() => setCriteria([...criteria, ""])}>
            + Add criterion
          </button>
        </div>

        <p className={error ? "error" : "ok"}>{error || message}</p>
        {info && (
          <p className="muted">
            {answered} of {info.pairs.length} answered. Reviewers:{" "}
            {info.reviewers.map((r) => `${r.name}${r.submitted ? " (submitted)" : " (draft)"}`).join(", ") || "none"}.
          </p>
        )}
        <div className="row">
          <button type="button" disabled={locked || !reviewer.trim()} onClick={() => save(false)}>
            Save draft
          </button>
          <button
            type="button"
            disabled={locked || !reviewer.trim() || !info || answered < info.pairs.length}
            onClick={() => save(true)}
          >
            Submit and lock
          </button>
          <button type="button" className="quiet" disabled={!info || info.reviewers.length === 0} onClick={doReveal}>
            Reveal
          </button>
        </div>
      </section>

      {info && (
        <section className="card">
          <h2>
            <span>Pair {current}</span>
            <div className="row compact" style={{ marginTop: 0 }}>
              <button type="button" className="quiet sm" onClick={() => stepPair(-1)}>
                ← Prev ([)
              </button>
              <button type="button" className="quiet sm" onClick={() => stepPair(1)}>
                Next (]) →
              </button>
              <button
                type="button"
                className="quiet sm"
                aria-current={unansweredOnly ? "true" : undefined}
                onClick={() => setUnansweredOnly((u) => !u)}
              >
                {unansweredOnly ? "Unanswered only" : "All pairs"}
              </button>
            </div>
          </h2>

          <div className="row compact">
            {visiblePairs.map((n) => (
              <button
                key={n}
                type="button"
                className="quiet sm"
                aria-current={n === current ? "true" : undefined}
                onClick={() => setCurrent(n)}
              >
                {n}
                {picks[n] ? " ✓" : ""}
              </button>
            ))}
          </div>

          <div className="row compact">
            {(["both", "left", "right"] as const).map((v) => (
              <button
                key={v}
                type="button"
                className="quiet sm"
                aria-current={view === v ? "true" : undefined}
                onClick={() => setView(v)}
              >
                {v === "both" ? "Both" : v === "left" ? "Left only" : "Right only"}
              </button>
            ))}
            <button type="button" className="quiet sm" onClick={() => setFull(!full)}>
              {full ? "Fit to window" : "Actual size (1:1)"}
            </button>
          </div>

          <div style={{ overflow: "auto", maxWidth: "100%", marginTop: "0.5rem" }}>
            <div style={innerStyle}>
              {src && (
                <img
                  src={src}
                  alt={`Pair ${current}`}
                  style={imgStyle}
                  onLoad={(event) => setNatural((event.target as HTMLImageElement).naturalWidth)}
                />
              )}
              {src && sides.map((side) => overlay(side))}
            </div>
          </div>

          {!reviewer.trim() && (
            <p className="error">
              Enter your reviewer name (left panel) and press Start or resume, or nothing can be saved. Picks made now stay on this page until you reload it.
            </p>
          )}
          <p>
            <strong>{pickText}</strong> Left and right always mean the image&apos;s position on the screen, not on the computer. Click an image, a button, or press <code>1</code>–<code>4</code> to pick.
          </p>

          <h3>My pick</h3>
          <div className="row">
            {CHOICES.map((c, idx) => (
              <button
                key={c}
                type="button"
                className="quiet"
                disabled={locked}
                aria-current={pick?.choice === c ? "true" : undefined}
                onClick={() => setPick({ choice: c })}
              >
                {pick?.choice === c ? "✓ " : ""}
                {c === "left" ? "Left image (1)" : c === "right" ? "Right image (2)" : `${LABEL[c]} (${idx + 1})`}
              </button>
            ))}
          </div>

          {criteria.filter((c) => c.trim()).map((text) => (
            <div className="row" key={text}>
              <span>{text}</span>
              <select
                disabled={locked}
                value={pick?.criteria[text] || ""}
                onChange={(event) =>
                  setPick({ criteria: { ...(pick?.criteria || {}), [text]: event.target.value as Choice | "" } })
                }
              >
                <option value="">no choice</option>
                {CHOICES.map((c) => (
                  <option key={c} value={c}>
                    {LABEL[c]}
                  </option>
                ))}
              </select>
            </div>
          ))}

          <label htmlFor="note">Notes</label>
          <textarea
            id="note"
            disabled={locked}
            value={pick?.note || ""}
            onChange={(event) => setPick({ note: event.target.value })}
          />
        </section>
      )}

      {reveal && (
        <section className="card grid-wide">
          <h2>Revealed</h2>
          <p className="muted">{reveal.note}</p>
          <table>
            <thead>
              <tr>
                <th>Candidate</th>
                <th>Picked baseline</th>
                <th>Picked candidate</th>
                <th>Neither</th>
                <th>Cannot tell</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(reveal.counts).map(([variant, c]) => (
                <tr key={variant}>
                  <td>
                    <strong>{variant}</strong>
                  </td>
                  <td>{c.baseline || 0}</td>
                  <td>{c.candidate || 0}</td>
                  <td>{c.neither || 0}</td>
                  <td>{c.cannot_tell || 0}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <h3>By pair</h3>
          <ul className="plain">
            {reveal.pairs.map((p) => (
              <li key={p.pair}>
                Pair <strong>{p.pair}</strong>: <code>{p.variant}</code>, seed <code>{p.seed}</code>; left was the{" "}
                <span className="badge">{p.left_is}</span>
              </li>
            ))}
          </ul>
          <div className="row compact">
            <button type="button" onClick={downloadCsv}>
              Download CSV
            </button>
          </div>
        </section>
      )}
    </div>
  );
}
