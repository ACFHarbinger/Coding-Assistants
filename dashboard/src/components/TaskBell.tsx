import { useCallback, useEffect, useRef, useState } from "react";
import { getJson, patchJson, postJson, TASKS_CHANGED } from "../api";
import type { Task, TaskList } from "../taskTypes";
import { TASK_LABEL } from "../taskTypes";

function notifyTasksChanged() {
  window.dispatchEvent(new Event(TASKS_CHANGED));
}

export function TaskBell() {
  const [open, setOpen] = useState(false);
  const [list, setList] = useState<TaskList | null>(null);
  const [error, setError] = useState("");
  const rootRef = useRef<HTMLDivElement | null>(null);

  const load = useCallback(() => {
    getJson<TaskList>("/tasks?open=1")
      .then(setList)
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "tasks failed"));
  }, []);

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 15000);
    window.addEventListener(TASKS_CHANGED, load);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener(TASKS_CHANGED, load);
    };
  }, [load]);

  useEffect(() => {
    if (!open) return;
    const onDoc = (event: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    window.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const tasks = list?.tasks || [];
  const unread = list?.unread || 0;
  const pending = list?.pending || 0;
  const badge = unread || pending;

  const go = async (task: Task) => {
    if (!task.read_at) {
      try {
        await patchJson(`/tasks/${task.id}`, { read: true });
        notifyTasksChanged();
      } catch {
        /* navigation still happens */
      }
    }
    if (task.link && task.link.startsWith("#/")) {
      window.location.hash = task.link;
    }
    setOpen(false);
  };

  const markAll = async () => {
    setError("");
    try {
      await postJson("/tasks/read", {});
      notifyTasksChanged();
      load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "could not mark tasks read");
    }
  };

  return (
    <div className="task-bell" ref={rootRef}>
      <button
        type="button"
        className="quiet sm task-bell-button"
        aria-expanded={open}
        aria-haspopup="true"
        aria-label={badge ? `Tasks, ${unread} unread, ${pending} pending` : "Tasks"}
        onClick={() => {
          setOpen((value) => !value);
          load();
        }}
      >
        <span aria-hidden="true">🔔</span>
        <span>Tasks</span>
        {badge > 0 && (
          <span className="badge badge-warn task-bell-count" aria-hidden="true">
            {badge}
          </span>
        )}
      </button>
      {open && (
        <div className="task-bell-menu" role="menu" aria-label="Open tasks">
          <div className="task-bell-head">
            <strong>Open tasks</strong>
            <span className="muted">
              {unread} unread · {pending} pending
            </span>
          </div>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          {tasks.length === 0 && <p className="muted">No pending or in-progress tasks.</p>}
          <ul className="task-bell-list">
            {tasks.map((task) => (
              <li key={task.id} className={task.read_at ? "" : "is-unread"}>
                <div>
                  <strong>{task.title}</strong>
                  <div className="muted">
                    {TASK_LABEL[task.status]} · by {task.created_by}
                    {task.where ? ` · ${task.where}` : ""}
                    {!task.read_at ? " · unread" : ""}
                  </div>
                </div>
                <div className="row compact" style={{ marginTop: "0.35rem" }}>
                  {task.link && (
                    <button type="button" className="sm" onClick={() => void go(task)}>
                      Go
                    </button>
                  )}
                  {!task.read_at && (
                    <button
                      type="button"
                      className="quiet sm"
                      onClick={() => {
                        void patchJson(`/tasks/${task.id}`, { read: true })
                          .then(() => {
                            notifyTasksChanged();
                            load();
                          })
                          .catch(() => undefined);
                      }}
                    >
                      Mark read
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
          <div className="task-bell-foot">
            {unread > 0 && (
              <button type="button" className="quiet sm" onClick={() => void markAll()}>
                Mark all read
              </button>
            )}
            <a
              href="#/tasks"
              className="badge badge-accent"
              onClick={() => setOpen(false)}
            >
              Open Tasks
            </a>
          </div>
        </div>
      )}
    </div>
  );
}
