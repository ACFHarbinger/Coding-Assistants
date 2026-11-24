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
  doc?: NoteDoc;
  answers?: NoteAnswers;
};

export type TaskList = { tasks: Task[]; unread: number; pending: number; open: number };

export const TASK_STATUSES: TaskStatus[] = ["pending", "in_progress", "done", "rejected"];

export const TASK_LABEL: Record<TaskStatus, string> = {
  pending: "Pending",
  in_progress: "In progress",
  done: "Done",
  rejected: "Rejected",
};

export const OTHER_CHOICE = "__other__";

export type NoteQuestion = {
  id: string;
  type: "single" | "multi" | "text" | "short" | "scale" | "yesno";
  prompt: string;
  required: boolean;
  hint?: string;
  options?: string[];
  other?: boolean;
  other_label?: string;
  min?: number;
  max?: number;
  low_label?: string;
  high_label?: string;
};

export type AnswerValue =
  | string
  | number
  | { choice: string; other: string }
  | { choices: string[]; other: string };

export type NoteDoc = { markdown: string; questions: NoteQuestion[] };

export type NoteAnswers = {
  values: Record<string, AnswerValue>;
  saved_at: string | null;
  submitted_at: string | null;
};
