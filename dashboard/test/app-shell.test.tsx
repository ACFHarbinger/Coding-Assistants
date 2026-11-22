import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../src/App";

describe("App shell", () => {
  beforeEach(() => {
    window.location.hash = "#/";
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method || "GET";
      if (url.endsWith("/health")) {
        return new Response(JSON.stringify({ ok: true, service: "rogue-play-desk" }), {
          status: 200,
          headers: { "content-type": "application/json" },
        });
      }
      if (url.endsWith("/worktrees") && method === "GET") {
        return new Response(
          JSON.stringify({
            worktrees: [
              { id: "main", path: "/repo", branch: "main", detached: false, is_current: true },
              { id: "art-lab", path: "/repo.worktrees/art-lab", branch: "agent/art-lab", detached: false, is_current: false },
            ],
            read: ["main"],
            write: "main",
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        );
      }
      if (url.endsWith("/worktree") && method === "PUT") {
        const body = JSON.parse(String(init?.body || "{}"));
        return new Response(
          JSON.stringify({
            worktrees: [
              { id: "main", path: "/repo", branch: "main", detached: false, is_current: true },
              { id: "art-lab", path: "/repo.worktrees/art-lab", branch: "agent/art-lab", detached: false, is_current: false },
            ],
            read: body.read,
            write: body.write,
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        );
      }
      if (url.includes("/workflows")) {
        return new Response(JSON.stringify({ workflows: [] }), {
          status: 200,
          headers: { "content-type": "application/json" },
        });
      }
      if (url.includes("/jobs")) {
        return new Response(JSON.stringify({ jobs: [] }), {
          status: 200,
          headers: { "content-type": "application/json" },
        });
      }
      return new Response(
        JSON.stringify({
          jobs: { pending: 1, ready_for_batch: 2, kept: 3, rejected: 0 },
          sets: 1,
          drafts: 2,
          prompts: 10,
          pipeline: [{ id: "step1", label: "Prompts", state: "ok", detail: "Ready" }],
        }),
        { status: 200, headers: { "content-type": "application/json" } }
      );
    });
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders grouped navigation and filters screens via the search input", () => {
    render(<App />);
    expect(screen.getAllByText("Command & Telemetry").length).toBeGreaterThan(0);
    expect(screen.getByText("Art Review")).toBeTruthy();
    expect(screen.getByText("Creation & Pipeline")).toBeTruthy();
    expect(screen.getByText("Dataset & Models")).toBeTruthy();

    const filterInput = screen.getByLabelText("Filter screens");
    fireEvent.change(filterInput, { target: { value: "Provenance" } });
    expect(screen.getByRole("link", { name: "Provenance" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Economy" })).toBeNull();
  });

  it("switches themes and updates document dataset", () => {
    render(<App />);
    const obsidianBtn = screen.getByRole("button", { name: "Obsidian" });
    fireEvent.click(obsidianBtn);
    expect(document.documentElement.dataset.theme).toBe("obsidian");
  });

  it("lets the owner pick read worktrees and one write target", async () => {
    render(<App />);
    await waitFor(() => expect(screen.getByLabelText("Worktree to write to")).toBeTruthy());
    expect(screen.getByText(/Reading main/)).toBeTruthy();
    const artLab = screen.getByRole("checkbox", { name: /art-lab/ });
    fireEvent.click(artLab);
    await waitFor(() => expect(screen.getByText(/Reading main, art-lab/)).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Worktree to write to"), { target: { value: "art-lab" } });
    await waitFor(() => expect(screen.getByText(/write art-lab/)).toBeTruthy());
    const put = (globalThis.fetch as unknown as { mock: { calls: unknown[][] } }).mock.calls.find(
      ([url, init]) => String(url).endsWith("/worktree") && (init as RequestInit | undefined)?.method === "PUT"
    );
    expect(put).toBeTruthy();
    const bodies = (globalThis.fetch as unknown as { mock: { calls: [string, RequestInit?][] } }).mock.calls
      .filter(([url, init]) => String(url).endsWith("/worktree") && init?.method === "PUT")
      .map(([, init]) => JSON.parse(String(init?.body)));
    expect(bodies).toContainEqual({ read: ["main", "art-lab"], write: "main" });
    expect(bodies).toContainEqual({ read: ["main", "art-lab"], write: "art-lab" });
  });

  it("lists Review and Job Queue in the Art Review group, not Gallery or Clips & assets", () => {
    render(<App />);
    expect(screen.getByRole("link", { name: "Review" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Job Queue" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Blind pairs" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Gallery" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Clips & assets" })).toBeNull();
  });

  it("redirects #/gallery and #/media to Review, and #/queue to Job Queue", async () => {
    window.location.hash = "#/gallery";
    const { unmount } = render(<App />);
    await waitFor(() => expect(window.location.hash).toBe("#/review"));
    expect(screen.getByRole("link", { name: "Review" }).getAttribute("aria-current")).toBe("page");
    unmount();

    window.location.hash = "#/media";
    const second = render(<App />);
    await waitFor(() => expect(window.location.hash).toBe("#/review"));
    expect(screen.getByRole("link", { name: "Review" }).getAttribute("aria-current")).toBe("page");
    second.unmount();

    window.location.hash = "#/queue";
    render(<App />);
    await waitFor(() => expect(window.location.hash).toBe("#/jobs"));
    expect(screen.getByRole("link", { name: "Job Queue" }).getAttribute("aria-current")).toBe("page");
    expect(screen.getByRole("heading", { name: /^Job Queue/ })).toBeTruthy();
  });
});
