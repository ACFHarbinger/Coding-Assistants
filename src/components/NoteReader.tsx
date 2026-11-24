import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { putJson } from "../api";
import { OTHER_CHOICE, type AnswerValue, type NoteQuestion, type Task } from "../taskTypes";
import { MarkdownView } from "./MarkdownView";

type Values = Record<string, AnswerValue>;

const isChoice = (v: AnswerValue | undefined): v is { choice: string; other: string } =>
  typeof v === "object" && v !== null && "choice" in v;
const isMulti = (v: AnswerValue | undefined): v is { choices: string[]; other: string } =>
  typeof v === "object" && v !== null && "choices" in v;

export function isAnswered(question: NoteQuestion, value: AnswerValue | undefined): boolean {
  if (value === undefined || value === "") return false;
  if (question.type === "single") return isChoice(value) && !!value.choice && (value.choice !== OTHER_CHOICE || !!value.other.trim());
  if (question.type === "multi") return isMulti(value) && (value.choices.length > 0 || !!value.other.trim());
  return true;
}

function QuestionCard({
  question,
  value,
  onChange,
  disabled,
}: {
  question: NoteQuestion;
  value: AnswerValue | undefined;
  onChange: (next: AnswerValue | undefined) => void;
  disabled: boolean;
}) {
  const name = `q-${question.id}`;
  const kind =
    question.type === "single"
      ? "Pick one"
      : question.type === "multi"
        ? "Pick all that apply"
        : question.type === "text"
          ? "Write freely"
          : question.type === "short"
            ? "One line"
            : question.type === "scale"
              ? "Pick a number"
              : "Yes or no";
  return (
    <fieldset className="note-q" disabled={disabled} data-question={question.id}>
      <legend>
        <span>{question.prompt}</span>
        <span className="badge">{kind}</span>
        {!question.required && <span className="badge">Optional</span>}
        {isAnswered(question, value) && <span className="badge badge-ok">Answered</span>}
      </legend>
      {question.hint && <p className="muted">{question.hint}</p>}

      {question.type === "single" && (
        <div className="note-options">
          {(question.options || []).map((option) => (
            <label key={option} className="note-option">
              <input
                type="radio"
                name={name}
                checked={isChoice(value) && value.choice === option}
                onChange={() => onChange({ choice: option, other: "" })}
              />
              <span>{option}</span>
            </label>
          ))}
          {question.other && (
            <label className="note-option">
              <input
                type="radio"
                name={name}
                checked={isChoice(value) && value.choice === OTHER_CHOICE}
                onChange={() => onChange({ choice: OTHER_CHOICE, other: isChoice(value) ? value.other : "" })}
              />
              <span>{question.other_label || "Something else"}</span>
            </label>
          )}
          {question.other && isChoice(value) && value.choice === OTHER_CHOICE && (
            <textarea
              aria-label={`${question.prompt} other answer`}
              rows={2}
              value={value.other}
              placeholder="Write your own answer"
              onChange={(event) => onChange({ choice: OTHER_CHOICE, other: event.target.value })}
            />
          )}
        </div>
      )}

      {question.type === "multi" && (
        <div className="note-options">
          {(question.options || []).map((option) => {
            const current = isMulti(value) ? value : { choices: [], other: "" };
            const checked = current.choices.includes(option);
            return (
              <label key={option} className="note-option">
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() =>
                    onChange({
                      choices: checked ? current.choices.filter((c) => c !== option) : [...current.choices, option],
                      other: current.other,
                    })
                  }
                />
                <span>{option}</span>
              </label>
            );
          })}
          {question.other && (
            <textarea
              aria-label={`${question.prompt} other answer`}
              rows={2}
              value={isMulti(value) ? value.other : ""}
              placeholder={`${question.other_label || "Something else"} (optional)`}
              onChange={(event) =>
                onChange({ choices: isMulti(value) ? value.choices : [], other: event.target.value })
              }
            />
          )}
        </div>
      )}

      {question.type === "text" && (
        <textarea
          aria-label={question.prompt}
          rows={5}
          value={typeof value === "string" ? value : ""}
          onChange={(event) => onChange(event.target.value || undefined)}
          placeholder="Write your answer"
        />
      )}

      {question.type === "short" && (
        <input
          type="text"
          aria-label={question.prompt}
          value={typeof value === "string" ? value : ""}
          onChange={(event) => onChange(event.target.value || undefined)}
        />
      )}

      {question.type === "scale" && (
        <div className="note-scale">
          {question.low_label && <span className="muted">{question.low_label}</span>}
          {Array.from({ length: (question.max ?? 5) - (question.min ?? 1) + 1 }, (_, i) => (question.min ?? 1) + i).map((n) => (
            <label key={n} className="note-option note-scale-n">
              <input type="radio" name={name} checked={value === n} onChange={() => onChange(n)} />
              <span>{n}</span>
            </label>
          ))}
          {question.high_label && <span className="muted">{question.high_label}</span>}
        </div>
      )}

      {question.type === "yesno" && (
        <div className="note-options note-row">
          {["yes", "no"].map((option) => (
            <label key={option} className="note-option">
              <input type="radio" name={name} checked={value === option} onChange={() => onChange(option)} />
              <span>{option === "yes" ? "Yes" : "No"}</span>
            </label>
          ))}
        </div>
      )}

      {!disabled && isAnswered(question, value) && (
        <button type="button" className="quiet sm" onClick={() => onChange(undefined)}>
          Clear
        </button>
      )}
    </fieldset>
  );
}

function renderAnswer(question: NoteQuestion, value: AnswerValue | undefined): string {
  if (!isAnswered(question, value)) return "(no answer)";
  if (isChoice(value)) return value.choice === OTHER_CHOICE ? `other: ${value.other}` : value.choice;
  if (isMulti(value)) {
    const parts = [...value.choices, ...(value.other.trim() ? [`other: ${value.other}`] : [])];
    return parts.join("; ");
  }
  return String(value);
}

/** Plain-text summary of the questions and the current answers. */
export function answersText(questions: NoteQuestion[], values: Values): string {
  return questions.map((q) => `[${q.id}] ${q.prompt}\n  -> ${renderAnswer(q, values[q.id])}`).join("\n");
}

function legacyCopy(text: string): boolean {
  const area = document.createElement("textarea");
  area.value = text;
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.opacity = "0";
  document.body.appendChild(area);
  area.select();
  try {
    return typeof document.execCommand === "function" && document.execCommand("copy");
  } catch {
    return false;
  } finally {
    document.body.removeChild(area);
  }
}

/** Markdown note with an answer board. Answers autosave; Submit finishes the task. */
export function NoteReader({ task, onSubmitted }: { task: Task; onSubmitted: () => void }) {
  const doc = task.doc;
  const questions = useMemo(() => doc?.questions ?? [], [doc]);
  const byId = useMemo(() => new Map(questions.map((q) => [q.id, q])), [questions]);
  const [values, setValues] = useState<Values>(() => ({ ...(task.answers?.values ?? {}) }));
  const [status, setStatus] = useState(task.answers?.saved_at ? `Saved ${task.answers.saved_at}` : "");
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);
  const valuesRef = useRef<Values>(values);
  const dirty = useRef(false);
  const timer = useRef<number | undefined>(undefined);
  const submitted = Boolean(task.answers?.submitted_at) && !editing;
  const [copied, setCopied] = useState("");
  const copyTimer = useRef<number | undefined>(undefined);

  const copyAnswers = async () => {
    const text = answersText(questions, values);
    let ok = false;
    try {
      await navigator.clipboard.writeText(text);
      ok = true;
    } catch {
      ok = legacyCopy(text);
    }
    setCopied(ok ? "Copied" : "Could not copy");
    window.clearTimeout(copyTimer.current);
    copyTimer.current = window.setTimeout(() => setCopied(""), 2000);
  };

  const save = useCallback(
    async (next: Values, submit: boolean) => {
      setError("");
      try {
        const row = await putJson<Task>(`/tasks/${task.id}/answers`, { answers: next, submit });
        dirty.current = false;
        setStatus(submit ? `Submitted ${row.answers?.submitted_at ?? ""}` : `Saved ${row.answers?.saved_at ?? ""}`);
        if (submit) {
          setEditing(false);
          onSubmitted();
        }
      } catch (reason) {
        setError(reason instanceof Error ? reason.message : "could not save the answers");
      }
    },
    [task.id, onSubmitted],
  );

  useEffect(
    () => () => {
      window.clearTimeout(timer.current);
      window.clearTimeout(copyTimer.current);
    },
    [],
  );

  const change = (id: string, next: AnswerValue | undefined) => {
    const copy = { ...valuesRef.current };
    if (next === undefined) delete copy[id];
    else copy[id] = next;
    valuesRef.current = copy;
    dirty.current = true;
    setValues(copy);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => void save(copy, false), 700);
  };

  const required = questions.filter((q) => q.required);
  const missing = required.filter((q) => !isAnswered(q, values[q.id]));
  const answeredCount = questions.filter((q) => isAnswered(q, values[q.id])).length;

  if (!doc) return null;
  return (
    <section className="note-reader" aria-label={`Note: ${task.title}`}>
      <MarkdownView
        source={doc.markdown}
        renderAsk={(id) => {
          const question = byId.get(id);
          if (!question) return null;
          return (
            <QuestionCard
              key={id}
              question={question}
              value={values[id]}
              onChange={(next) => change(id, next)}
              disabled={submitted}
            />
          );
        }}
      />
      {questions.length > 0 && (
        <div className="note-footer">
          <span className="badge">
            {answeredCount} of {questions.length} answered
          </span>
          {missing.length > 0 && <span className="muted">{missing.length} required left</span>}
          {status && <span className="muted">{status}</span>}
          <button type="button" className="quiet" onClick={() => void copyAnswers()}>
            Copy answers
          </button>
          {copied && (
            <span className="muted" role="status">
              {copied}
            </span>
          )}
          {submitted ? (
            <button type="button" className="quiet" onClick={() => setEditing(true)}>
              Edit answers
            </button>
          ) : (
            <button
              type="button"
              disabled={missing.length > 0}
              onClick={() => {
                window.clearTimeout(timer.current);
                void save(values, true);
              }}
            >
              Submit answers
            </button>
          )}
        </div>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
