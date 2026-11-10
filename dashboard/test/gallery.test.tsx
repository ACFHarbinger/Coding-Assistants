import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Gallery } from "../src/screens/Gallery";

describe("Gallery screen", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders breadcrumbs, filters images by query, and extracts seed badges", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          path: "claude",
          dirs: ["sub1"],
          images: [
            "v12-void__seed2026110718.png",
            "v12-rimlight__seed2026110719.png",
          ],
          truncated: false,
        }),
        { status: 200, headers: { "content-type": "application/json" } }
      )
    );

    render(<Gallery />);
    await waitFor(() => {
      expect(screen.getByText("v12-void__seed2026110718.png")).toBeTruthy();
    });
    expect(screen.getByText("seed 2026110718")).toBeTruthy();

    const searchInput = screen.getByLabelText("Filter gallery images");
    fireEvent.change(searchInput, { target: { value: "rimlight" } });
    expect(screen.getByText("v12-rimlight__seed2026110719.png")).toBeTruthy();
    expect(screen.queryByText("v12-void__seed2026110718.png")).toBeNull();
  });
  it("Reload re-reads the folder so new galleries appear without a restart", async () => {
    const first = { path: "", dirs: ["old"], images: [], truncated: false };
    const second = { path: "", dirs: ["old", "charlotte-neutral"], images: [], truncated: false };
    const spy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response(JSON.stringify(first), { status: 200, headers: { "content-type": "application/json" } }))
      .mockResolvedValue(new Response(JSON.stringify(second), { status: 200, headers: { "content-type": "application/json" } }));

    render(<Gallery />);
    await waitFor(() => expect(screen.getByText("old/")).toBeTruthy());
    expect(screen.queryByText("charlotte-neutral/")).toBeNull();

    fireEvent.click(screen.getByText("↻ Reload"));
    await waitFor(() => expect(screen.getByText("charlotte-neutral/")).toBeTruthy());
    expect(spy).toHaveBeenCalledTimes(2);
  });
});
