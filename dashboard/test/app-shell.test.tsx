import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../src/App";

describe("App shell", () => {
  beforeEach(() => {
    window.location.hash = "#/";
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/health")) {
        return new Response(JSON.stringify({ ok: true, service: "rogue-play-desk" }), {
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
    expect(screen.getByText("Art Review & Blind")).toBeTruthy();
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
});
