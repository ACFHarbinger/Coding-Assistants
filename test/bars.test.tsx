import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Bars } from "../src/components/Bars";
import { Overview } from "../src/screens/Overview";

describe("Bars", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders an svg for a positive row with value label and tooltip", () => {
    const { container } = render(<Bars rows={[{ label: "strike", value: 3 }]} />);
    expect(container.querySelector("svg")).not.toBeNull();
    expect(screen.getByText("3")).toBeTruthy();
    expect(screen.getByText("strike: 3")).toBeTruthy();
  });

  it("says there are no rows when the list is empty", () => {
    render(<Bars rows={[]} />);
    expect(screen.getByText("No rows yet.")).toBeTruthy();
  });
});

describe("Overview", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders KPI stat tiles, pipeline steps, and queue distribution", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          jobs: { pending: 4, ready_for_batch: 2, kept: 7, rejected: 1 },
          sets: 3,
          drafts: 5,
          prompts: 68,
          pipeline: [
            { id: "prompts", label: "Prompts", state: "ok", detail: "68 checked-in recipes" },
            { id: "review", label: "Human review", state: "pending", detail: "4 jobs waiting" },
          ],
        }),
        { status: 200, headers: { "content-type": "application/json" } }
      )
    );

    render(<Overview />);
    await waitFor(() => {
      expect(screen.getByText("Pending jobs")).toBeTruthy();
    });
    expect(screen.getByText("68")).toBeTruthy();
    expect(screen.getByText("14 total jobs")).toBeTruthy();
    expect(screen.getByText("68 checked-in recipes")).toBeTruthy();
  });
});
