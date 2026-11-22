import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { TaskBell } from "../src/components/TaskBell";
import { Tasks } from "../src/screens/Tasks";
import { Review } from "../src/screens/Review";

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { status: 200, headers: { "content-type": "application/json" } });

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

function taskRoutes(extra: Record<string, unknown> = {}) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    const method = (init as RequestInit | undefined)?.method || "GET";
    if (url.includes("/tasks/read") && method === "POST") {
      return json({ tasks: [{ ...sampleTask, ...extra, read_at: "2026-11-22T12:01:00Z" }], unread: 0, pending: 1, open: 1 });
    }
    if (url.includes("/tasks/") && method === "PATCH") {
      const body = JSON.parse(String((init as RequestInit).body || "{}"));
      return json({
        ...sampleTask,
        ...extra,
        status: body.status || sampleTask.status,
        read_at: body.read ? "2026-11-22T12:01:00Z" : sampleTask.read_at,
        history: [
          ...sampleTask.history,
          ...(body.status ? [{ status: body.status, at: "2026-11-22T12:02:00Z", note: body.note || "" }] : []),
        ],
      });
    }
    if (url.includes("/tasks")) {
      return json({ tasks: [{ ...sampleTask, ...extra }], unread: 1, pending: 1, open: 1 });
    }
    if (url.includes("/media/unreviewed")) {
      return json({ total: 2, by_root: { concepts: 2, clips: 0, models: 0 }, truncated: false });
    }
    if (url.includes("/media/list")) {
      return json({
        root: "concepts",
        path: "mob-1",
        dirs: [],
        truncated: false,
        files: [
          { name: "new.png", kind: "image", size: 12, mtime: 1, has_record: false, worktree: "art-lab", reviewed: false },
          { name: "old.png", kind: "image", size: 12, mtime: 1, has_record: false, worktree: "art-lab", reviewed: true },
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
});
