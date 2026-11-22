import { useEffect } from "react";
import type { Task, TaskList } from "../taskTypes";

type Props = {
  list: TaskList | null;
  arrivals: Task[];
  onDismiss: (id: string) => void;
};

export function TaskAlerts({ list, arrivals, onDismiss }: Props) {
  const pending = list?.pending || 0;
  const unread = list?.unread || 0;
  const openTasks = (list?.tasks || []).filter((task) => task.status === "pending" || task.status === "in_progress");
  const showBanner = pending > 0 || unread > 0;

  useEffect(() => {
    if (!arrivals.length) return;
    const timer = window.setTimeout(() => {
      arrivals.forEach((task) => onDismiss(task.id));
    }, 8000);
    return () => window.clearTimeout(timer);
  }, [arrivals, onDismiss]);

  const go = (task: Task) => {
    if (task.link && task.link.startsWith("#/")) window.location.hash = task.link;
    else window.location.hash = "#/tasks";
  };

  return (
    <>
      {showBanner && (
        <div className="task-banner" role="status">
          <div className="task-banner-copy">
            <strong>
              {pending > 0
                ? `You have ${pending} pending task${pending === 1 ? "" : "s"}`
                : `You have ${unread} unread task notification${unread === 1 ? "" : "s"}`}
            </strong>
            {openTasks.slice(0, 2).map((task) => (
              <span key={task.id} className="task-banner-item">
                {task.title} · by {task.created_by}
              </span>
            ))}
          </div>
          <div className="row compact" style={{ margin: 0 }}>
            {openTasks[0]?.link && (
              <button type="button" className="sm" onClick={() => go(openTasks[0])}>
                Go
              </button>
            )}
            <a href="#/tasks" className="badge badge-warn">
              Open Tasks
            </a>
          </div>
        </div>
      )}
      {arrivals.length > 0 && (
        <div className="task-toasts" aria-live="polite">
          {arrivals.map((task) => (
            <div key={task.id} className="task-toast" role="status">
              <div>
                <strong>New task</strong>
                <div>
                  {task.title} · by {task.created_by}
                </div>
              </div>
              <div className="row compact" style={{ margin: 0 }}>
                <button type="button" className="sm" onClick={() => go(task)}>
                  Go
                </button>
                <button type="button" className="quiet sm" onClick={() => onDismiss(task.id)}>
                  Dismiss
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </>
  );
}
