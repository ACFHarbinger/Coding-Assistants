import { useCallback, useEffect, useMemo, useState } from "react";
import { getJson, patchJson, postJson, TASKS_CHANGED } from "../api";
import type { Task, TaskList, TaskStatus } from "../taskTypes";
import { TASK_LABEL, TASK_STATUSES } from "../taskTypes";
import { NoteReader } from "../components/NoteReader";
import { splitDeskHash } from "../deskHash";

function notifyTasksChanged() {
  window.dispatchEvent(new Event(TASKS_CHANGED));
}

const DRAFT_PREFIX = "rp.desk.taskNote.";

function lastNote(task: Task): string {
  for (let i = task.history.length - 1; i >= 0; i--) {
    const note = task.history[i]?.note?.trim();
    if (note) return note;
  }
  return "";
}

function readDraft(id: string): string {
  try {
    return window.localStorage?.getItem(DRAFT_PREFIX + id) || "";
  } catch {
    return "";
  }
}

function writeDraft(id: string, text: string) {
  try {
    const key = DRAFT_PREFIX + id;
    if (text) window.localStorage?.setItem(key, text);
    else window.localStorage?.removeItem(key);
  } catch {
    /* storage may be unavailable */
  }
}

function hashOpenId(): string {
  return new URLSearchParams(splitDeskHash().query).get("open") || "";
}

export function Tasks() {
  const [list, setList] = useState<TaskList | null>(null);
  const [openId, setOpenId] = useState(hashOpenId);
  const [openNotes, setOpenNotes] = useState<Record<string, boolean>>({});
  const [error, setError] = useState("");
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState("");

  const load = useCallback(() => {
    getJson<TaskList>("/tasks")
      .then(setList)
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "tasks failed"));
  }, []);

  useEffect(() => {
    load();
    window.addEventListener(TASKS_CHANGED, load);
    return () => window.removeEventListener(TASKS_CHANGED, load);
  }, [load]);

  useEffect(() => {
    const onHash = () => setOpenId(hashOpenId());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    if (!list) return;
    setNotes((current) => {
      let changed = false;
      const next = { ...current };
      for (const task of list.tasks) {
        if (next[task.id]) continue;
        const draft = readDraft(task.id);
        if (draft) {
          next[task.id] = draft;
          changed = true;
        }
      }
      return changed ? next : current;
    });
  }, [list]);

  const groups = useMemo(() => {
    const tasks = list?.tasks || [];
    const out: Record<TaskStatus, Task[]> = { pending: [], in_progress: [], done: [], rejected: [] };
    for (const task of tasks) {
      const status = TASK_STATUSES.includes(task.status) ? task.status : "pending";
      out[status].push(task);
    }
    return out;
  }, [list]);

  const act = async (task: Task, status: TaskStatus | null, extra: { note?: string; read?: boolean } = {}) => {
    setError("");
    setBusy(task.id);
    try {
      await patchJson(`/tasks/${task.id}`, {
        ...(status ? { status } : {}),
        note: extra.note || notes[task.id] || "",
        ...(extra.read != null ? { read: extra.read } : {}),
      });
      writeDraft(task.id, "");
      setNotes((current) => ({ ...current, [task.id]: "" }));
      notifyTasksChanged();
      load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "could not update the task");
    } finally {
      setBusy("");
    }
  };

  const go = async (task: Task) => {
    if (!task.read_at) await act(task, null, { read: true });
    if (task.doc) {
      setOpenNotes((current) => ({ ...current, [task.id]: true }));
      return;
    }
    if (task.link && task.link.startsWith("#/")) window.location.hash = task.link;
  };

  const noteShown = (task: Task) => openNotes[task.id] ?? (task.id === openId);

  return (
    <div className="grid">
      <section className="card grid-wide">
        <h2>
          <span>Tasks</span>
          <span className="badge">
            {list ? `${list.pending} pending · ${list.open} open · ${list.unread} unread` : "loading"}
          </span>
        </h2>
        <p className="muted">
          Agents file these when they need you to look at something. Start a task, finish it, or reject it with a
          note. A Go button jumps to the in-app screen, including a Review deep link that highlights the files.
        </p>
        <div className="row compact">
          <button type="button" className="quiet sm" onClick={load}>
            ↻ Reload
          </button>
          {!!list?.unread && (
            <button
              type="button"
              className="quiet sm"
              onClick={() => {
                void postJson("/tasks/read", {})
                  .then(() => {
                    notifyTasksChanged();
                    load();
                  })
                  .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "could not mark read"));
              }}
            >
              Mark all read
            </button>
          )}
        </div>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
      </section>

      {TASK_STATUSES.map((status) => (
        <section key={status} className="card grid-wide" aria-label={TASK_LABEL[status]}>
          <h2>
            <span>{TASK_LABEL[status]}</span>
            <span className="badge">{groups[status].length}</span>
          </h2>
          {groups[status].length === 0 && <p className="muted">None.</p>}
          {groups[status].map((task) => (
            <article key={task.id} className={`task-card ${task.read_at ? "" : "is-unread"}`}>
              <h3>
                <span>{task.title}</span>
                {!task.read_at && <span className="badge badge-warn">Unread</span>}
              </h3>
              <p className="muted">
                by {task.created_by} · {task.created_at}
                {task.where ? ` · ${task.where}` : ""}
              </p>
              <p>{task.description}</p>
              {task.doc && (
                <>
                  <div className="row compact">
                    <button
                      type="button"
                      onClick={() => {
                        setOpenNotes((current) => ({ ...current, [task.id]: !noteShown(task) }));
                        if (!task.read_at) void act(task, null, { read: true });
                      }}
                    >
                      {noteShown(task) ? "Hide note" : task.answers?.submitted_at ? "Read note / edit answers" : "Read note and answer"}
                    </button>
                    <span className="badge">
                      {task.doc.questions.length} question{task.doc.questions.length === 1 ? "" : "s"}
                      {task.answers?.submitted_at ? " · answered" : ""}
                    </span>
                  </div>
                  {noteShown(task) && <NoteReader task={task} onSubmitted={() => { notifyTasksChanged(); load(); }} />}
                </>
              )}
              {lastNote(task) && (
                <p className="task-last-note">
                  <strong>Note</strong> — <span>{lastNote(task)}</span>
                </p>
              )}
              {task.items.length > 0 && (
                <p className="muted">
                  {task.items
                    .map((item) => `${item.worktree}:${item.root ? `${item.root}/` : ""}${item.path}`)
                    .join(" · ")}
                </p>
              )}
              <label className="muted">
                Note
                <textarea
                  aria-label={`Note for ${task.title}`}
                  rows={2}
                  value={notes[task.id] || ""}
                  onChange={(event) => {
                    const value = event.target.value;
                    setNotes((current) => ({ ...current, [task.id]: value }));
                    writeDraft(task.id, value);
                  }}
                  placeholder="Optional note for a status change"
                  style={{ width: "100%" }}
                />
              </label>
              <div className="row compact">
                {task.link && !task.doc && (
                  <button type="button" onClick={() => void go(task)} disabled={busy === task.id}>
                    Go
                  </button>
                )}
                {task.status === "pending" && (
                  <button type="button" className="quiet" onClick={() => void act(task, "in_progress")} disabled={busy === task.id}>
                    Start
                  </button>
                )}
                {(task.status === "pending" || task.status === "in_progress") && (
                  <>
                    <button type="button" onClick={() => void act(task, "done")} disabled={busy === task.id}>
                      Done
                    </button>
                    <button type="button" className="quiet" onClick={() => void act(task, "rejected")} disabled={busy === task.id}>
                      Reject
                    </button>
                  </>
                )}
                {(task.status === "done" || task.status === "rejected" || task.status === "in_progress") && (
                  <button type="button" className="quiet" onClick={() => void act(task, "pending")} disabled={busy === task.id}>
                    Reopen
                  </button>
                )}
                {!task.read_at && (
                  <button type="button" className="quiet" onClick={() => void act(task, null, { read: true })} disabled={busy === task.id}>
                    Mark read
                  </button>
                )}
              </div>
              {task.history.length > 0 && (
                <details open={Boolean(lastNote(task))}>
                  <summary>History</summary>
                  <ul className="plain">
                    {task.history.map((event, index) => (
                      <li key={`${event.at}-${index}`}>
                        <strong>{TASK_LABEL[event.status] || event.status}</strong> · {event.at}
                        {event.note ? ` — ${event.note}` : ""}
                      </li>
                    ))}
                  </ul>
                </details>
              )}
            </article>
          ))}
        </section>
      ))}
    </div>
  );
}
