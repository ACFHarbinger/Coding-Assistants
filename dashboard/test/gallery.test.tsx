import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Review } from "../src/screens/Review";

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { status: 200, headers: { "content-type": "application/json" } });

describe("Review screen (packs / gallery)", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders breadcrumbs, filters images by query, and extracts seed badges", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/gallery")) {
        return json({
          path: "claude",
          dirs: ["sub1"],
          images: ["v12-void__seed2026110718.png", "v12-rimlight__seed2026110719.png"],
          truncated: false,
        });
      }
      return json({ roots: [] });
    });

    render(<Review initialLibrary="packs" />);
    await waitFor(() => {
      expect(screen.getByText("v12-void__seed2026110718.png")).toBeTruthy();
    });
    expect(screen.getByText("seed 2026110718")).toBeTruthy();
    expect(screen.getByRole("heading", { name: /^Review/ })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Packs (game/build/art_samples)" })).toBeTruthy();

    const searchInput = screen.getByLabelText("Filter by name");
    fireEvent.change(searchInput, { target: { value: "rimlight" } });
    expect(screen.getByText("v12-rimlight__seed2026110719.png")).toBeTruthy();
    expect(screen.queryByText("v12-void__seed2026110718.png")).toBeNull();
  });

  it("Reload re-reads the folder so new galleries appear without a restart", async () => {
    let listing = { path: "", dirs: ["old"], images: [] as string[], truncated: false };
    const spy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/gallery")) return json(listing);
      return json({ roots: [] });
    });

    render(<Review initialLibrary="packs" />);
    await waitFor(() => expect(screen.getByText("old/")).toBeTruthy());
    expect(screen.queryByText("charlotte-neutral/")).toBeNull();

    const before = spy.mock.calls.filter(([u]) => String(u).includes("/gallery")).length;
    listing = { path: "", dirs: ["old", "charlotte-neutral"], images: [], truncated: false };
    fireEvent.click(screen.getByText("↻ Reload"));
    await waitFor(() => expect(screen.getByText("charlotte-neutral/")).toBeTruthy());
    const galleryCalls = spy.mock.calls.filter(([u]) => String(u).includes("/gallery"));
    expect(galleryCalls.length).toBeGreaterThan(before);
  });
});
