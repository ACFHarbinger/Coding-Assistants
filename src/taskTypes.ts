export type TaskStatus = "pending" | "in_progress" | "done" | "rejected";

export type TaskItem = { worktree: string; root?: string; path: string };

export type TaskEvent = { status: TaskStatus; at: string; note?: string };

export type Task = {
  id: string;
  title: string;
  description: string;
  where: string;
  link: string;
  created_by: string;
  created_at: string;
  status: TaskStatus;
  history: TaskEvent[];
  items: TaskItem[];
  read_at: string | null;
};

export type TaskList = { tasks: Task[]; unread: number; pending: number; open: number };

export const TASK_STATUSES: TaskStatus[] = ["pending", "in_progress", "done", "rejected"];

export const TASK_LABEL: Record<TaskStatus, string> = {
  pending: "Pending",
  in_progress: "In progress",
  done: "Done",
  rejected: "Rejected",
};
