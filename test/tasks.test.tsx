import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { TaskBell } from "../src/components/TaskBell";
import { Tasks } from "../src/screens/Tasks";
import { Review } from "../src/screens/Review";

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { status: 200, headers: { "content-type": "application/json" } });

function installMemoryStorage() {
  const data = new Map<string, string>();
  const storage: Storage = {
    getItem: (key: string) => (data.has(key) ? data.get(key)! : null),
    setItem: (key: string, value: string) => {
      data.set(key, String(value));
    },
    removeItem: (key: string) => {
      data.delete(key);
    },
    clear: () => data.clear(),
    key: (index: number) => [...data.keys()][index] ?? null,
    get length() {
      return data.size;
    },
  };
  Object.defineProperty(window, "localStorage", { value: storage, configurable: true });
}

const sampleTask = {
  id: "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  title: "Review Verdigris combat batch",
  description: "Five stills in concepts/mob-1",
  where: "Review / concepts / mob-1",
  link: "#/review?worktree=art-lab&library=concepts&paths=mob-1/new.png",
  created_by: "codex",
  created_at: "2026-11-22T12:00:00Z",
  status: "pending",
  history: [{ status: "pending", at: "2026-11-22T12:00:00Z" }],
  items: [{ worktree: "art-lab", root: "concepts", path: "mob-1/new.png" }],
  read_at: null,
};

function summarize(tasks: Array<typeof sampleTask>) {
  const open = tasks.filter((task) => task.status === "pending" || task.status === "in_progress");
  return {
    tasks,
    unread: open.filter((task) => !task.read_at).length,
    pending: tasks.filter((task) => task.status === "pending").length,
    open: open.length,
  };
}

function taskRoutes(extra: Record<string, unknown> = {}) {
  let current = { ...sampleTask, ...extra };
  const seen = new Set<string>();
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    const method = (init as RequestInit | undefined)?.method || "GET";
    if (url.includes("/media/seen") && method === "POST") {
      const body = JSON.parse(String((init as RequestInit).body || "{}"));
      seen.add(`${body.root}::${body.worktree || ""}::${body.path}`);
      return json({ root: body.root, path: body.path, worktree: body.worktree || "", seen_at: "2026-11-22T12:03:00Z" });
    }
    if (url.includes("/tasks/read") && method === "POST") {
      current = { ...current, read_at: "2026-11-22T12:01:00Z" };
      return json(summarize([current]));
    }
    if (url.includes("/tasks/") && method === "PATCH") {
      const body = JSON.parse(String((init as RequestInit).body || "{}"));
      const event = body.status || body.note
        ? [{ status: body.status || current.status, at: "2026-11-22T12:02:00Z", ...(body.note ? { note: body.note } : {}) }]
        : [];
      current = {
        ...current,
        status: body.status || current.status,
        read_at: body.read ? "2026-11-22T12:01:00Z" : current.read_at,
        history: [...current.history, ...event],
      };
      return json(current);
    }
    if (url.includes("/tasks")) {
      return json(summarize([current]));
    }
    if (url.includes("/media/unreviewed")) {
      const remaining = seen.has("concepts::art-lab::new.png") ? 1 : 2;
      return json({ total: remaining, by_root: { concepts: remaining, clips: 0, models: 0 }, truncated: false });
    }
    if (url.includes("/media/list")) {
      const opened = seen.has("concepts::art-lab::new.png");
      return json({
        root: "concepts",
        path: "mob-1",
        dirs: [],
        truncated: false,
        files: [
          { name: "new.png", kind: "image", size: 12, mtime: 1, has_record: false, worktree: "art-lab", reviewed: false, seen: opened },
          { name: "old.png", kind: "image", size: 12, mtime: 1, has_record: false, worktree: "art-lab", reviewed: true, seen: false },
        ],
      });
    }
    if (url.includes("/media/verdicts")) return json({ root: "concepts", verdicts: {} });
    if (url.endsWith("/media")) return json({ roots: [{ id: "concepts", present: true }, { id: "clips", present: true }, { id: "models", present: false }] });
    if (url.includes("/gallery")) return json({ path: "", dirs: [], images: [], truncated: false });
    return json({});
  });
}

describe("Task bell and Tasks screen", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.location.hash = "#/";
  });

  it("shows an unread count and a Go button that jumps to the Review deep link", async () => {
    const spy = taskRoutes();
    render(<TaskBell />);
    await waitFor(() => expect(screen.getByLabelText(/1 unread/)).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: /Tasks/ }));
    await waitFor(() => expect(screen.getByText("Review Verdigris combat batch")).toBeTruthy());
    expect(screen.getByText(/by codex/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Go" }));
    await waitFor(() => expect(window.location.hash).toBe("#/review?worktree=art-lab&library=concepts&paths=mob-1/new.png"));
    const patch = spy.mock.calls.find(([url, init]) => String(url).includes("/tasks/") && (init as RequestInit | undefined)?.method === "PATCH");
    expect(patch).toBeTruthy();
  });

  it("groups the queue by status and lets the owner start a task", async () => {
    const spy = taskRoutes();
    render(<Tasks />);
    await waitFor(() => expect(screen.getByRole("heading", { name: /^Pending/ })).toBeTruthy());
    expect(screen.getByText("Review Verdigris combat batch")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Start" }));
    await waitFor(() => {
      const patch = spy.mock.calls.find(([url, init]) => String(url).includes("/tasks/") && (init as RequestInit | undefined)?.method === "PATCH");
      expect(patch).toBeTruthy();
      expect(JSON.parse(String((patch![1] as RequestInit).body))).toEqual({ status: "in_progress", note: "" });
    });
  });
});

describe("Task notes", () => {
  beforeEach(() => {
    installMemoryStorage();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.localStorage.clear();
    window.location.hash = "#/";
  });

  it("saves the typed note when marking a task done and shows it on the card and in history", async () => {
    const spy = taskRoutes();
    render(<Tasks />);
    await waitFor(() => expect(screen.getByText("Review Verdigris combat batch")).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Note for Review Verdigris combat batch"), {
      target: { value: "Worse than the previous batch" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Done" }));
    await waitFor(() => {
      const patch = spy.mock.calls.find(([url, init]) => String(url).includes("/tasks/") && (init as RequestInit | undefined)?.method === "PATCH");
      expect(patch).toBeTruthy();
      expect(JSON.parse(String((patch![1] as RequestInit).body))).toMatchObject({
        status: "done",
        note: "Worse than the previous batch",
      });
    });
    await waitFor(() => expect(screen.getByText("Worse than the previous batch")).toBeTruthy());
    const noteOnCard = screen.getByText("Worse than the previous batch");
    expect(noteOnCard.closest("details")).toBeNull();
  });

  it("restores an in-progress note after leaving the Tasks screen and coming back", async () => {
    taskRoutes();
    const first = render(<Tasks />);
    await waitFor(() => expect(screen.getByLabelText("Note for Review Verdigris combat batch")).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Note for Review Verdigris combat batch"), {
      target: { value: "Draft I have not submitted yet" },
    });
    first.unmount();
    render(<Tasks />);
    await waitFor(() => expect((screen.getByLabelText("Note for Review Verdigris combat batch") as HTMLTextAreaElement).value).toBe("Draft I have not submitted yet"));
  });
});

describe("Review unreviewed filter and deep links", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.location.hash = "#/";
  });

  it("highlights unreviewed items and can hide reviewed ones", async () => {
    taskRoutes();
    window.location.hash = "#/review?library=concepts";
    render(<Review initialLibrary="concepts" />);
    await waitFor(() => expect(screen.getByText(/new\.png/)).toBeTruthy());
    expect(screen.getByText(/old\.png/)).toBeTruthy();
    expect(screen.getByText("New")).toBeTruthy();
    fireEvent.click(screen.getByRole("checkbox", { name: /Unreviewed only/ }));
    expect(screen.getByText(/new\.png/)).toBeTruthy();
    expect(screen.queryByText(/old\.png/)).toBeNull();
  });

  it("filters the grid to deep-linked paths and highlights them", async () => {
    taskRoutes();
    window.location.hash = "#/review?worktree=art-lab&library=concepts&paths=mob-1/new.png";
    render(<Review initialLibrary="concepts" />);
    await waitFor(() => expect(screen.getByText(/new\.png/)).toBeTruthy());
    expect(screen.queryByText(/old\.png/)).toBeNull();
    expect(screen.getByText(/linked item/)).toBeTruthy();
    const card = screen.getByText(/new\.png/).closest("button");
    expect(card?.className).toContain("is-linked");
    expect(card?.className).toContain("is-unreviewed");
  });

  it("clears the New badge after the owner opens an item, without a verdict", async () => {
    const spy = taskRoutes();
    window.location.hash = "#/review?library=concepts";
    render(<Review initialLibrary="concepts" />);
    await waitFor(() => expect(screen.getByText(/new\.png/)).toBeTruthy());
    expect(screen.getByText("New")).toBeTruthy();
    expect(screen.getByLabelText(/2 unreviewed media items/)).toBeTruthy();
    fireEvent.click(screen.getByText(/new\.png/));
    await waitFor(() => {
      const post = spy.mock.calls.find(([url, init]) => String(url).includes("/media/seen") && (init as RequestInit | undefined)?.method === "POST");
      expect(post).toBeTruthy();
      expect(JSON.parse(String((post![1] as RequestInit).body))).toMatchObject({
        root: "concepts",
        path: "new.png",
        worktree: "art-lab",
      });
    });
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByText("New")).toBeNull());
    expect(screen.getByText(/new\.png/)).toBeTruthy();
    fireEvent.click(screen.getByRole("checkbox", { name: /Unreviewed only/ }));
    expect(screen.queryByText(/new\.png/)).toBeNull();
  });
});
