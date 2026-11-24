import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Inspect } from "../src/screens/Inspect";
import { InspectMetrics } from "../src/components/InspectMetrics";
import {
  actualView, buildInspectHash, channelDiff, fitView, MODES, nextMode, parseInspectHash, parseRef, pixelText, ratingNote, screenToImage, zoomAt,
} from "../src/inspect/helpers";

describe("inspect helpers", () => {
  it("parses and rebuilds the hash", () => {
    const h = parseInspectHash("#/inspect?a=ui:icons/a.png&b=concepts:x/b.webp&worktree=art-lab");
    expect(h.a).toEqual({ root: "ui", path: "icons/a.png" });
    expect(h.b).toEqual({ root: "concepts", path: "x/b.webp" });
    expect(h.worktree).toBe("art-lab");
    expect(parseInspectHash("#/inspect").a).toBeNull();
    expect(parseRef("noroot")).toBeNull();
    expect(parseInspectHash(buildInspectHash(h.a, h.b, "w"))).toMatchObject({ a: h.a, b: h.b, worktree: "w" });
    expect(buildInspectHash(null, null, "")).toBe("#/inspect");
  });

  it("fits, zooms about a point and maps pixels", () => {
    const v = fitView(200, 100, 100, 100);
    expect(v.zoom).toBe(1);
    expect(v.x).toBe(50);
    expect(actualView(200, 100, 100, 100)).toEqual({ zoom: 1, x: 50, y: 0 });
    const z = zoomAt({ zoom: 1, x: 0, y: 0 }, 2, 10, 10);
    expect(z).toEqual({ zoom: 2, x: -10, y: -10 });
    expect(screenToImage(z, 10, 10)).toEqual({ x: 10, y: 10 });
    expect(zoomAt({ zoom: 60, x: 0, y: 0 }, 10, 0, 0).zoom).toBe(64);
  });

  it("formats pixels, diffs, modes and notes", () => {
    const p = { r: 1, g: 2, b: 3, a: 255, hex: "#010203" };
    expect(pixelText(p)).toBe("1,2,3,255 #010203");
    expect(pixelText(null)).toBe("outside");
    expect(channelDiff(p, { ...p, r: 11 })).toEqual({ r: 10, g: 0, b: 0, a: 0 });
    expect(channelDiff(p, null)).toBeNull();
    expect(nextMode("side", -1)).toBe(MODES[MODES.length - 1].id);
    expect(ratingNote({ root: "ui", path: "a.png" }, "diff", "nice")).toContain("A=ui:a.png");
  });
});

describe("Inspect screen", () => {
  beforeEach(() => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.location.hash = "";
  });

  it("lists images only in the picker and switches modes", async () => {
    window.location.hash = "#/inspect";
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      if (String(input).includes("/media/list")) {
        return new Response(JSON.stringify({ dirs: [], files: [{ name: "a.png", kind: "image" }, { name: "c.ogv", kind: "video" }] }));
      }
      return new Response("{}");
    }));
    render(<Inspect />);
    await waitFor(() => expect(screen.getAllByRole("button", { name: "a.png" }).length).toBe(2));
    expect(screen.queryByText("c.ogv")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Difference" }));
    expect(screen.getByLabelText("Difference gain")).toBeTruthy();
    fireEvent.keyDown(window, { key: "b" });
    expect(screen.getByRole("button", { name: /Showing B/ })).toBeTruthy();
  });

  it("shows a load error when the image cannot be decoded", async () => {
    window.location.hash = "#/inspect?a=ui:x.png&b=ui:y.png";
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) =>
      String(input).includes("/media/list") ? new Response(JSON.stringify({ dirs: [], files: [] })) : new Response("nope", { status: 404 })));
    render(<Inspect />);
    await waitFor(() => expect(screen.getAllByRole("alert").length).toBeGreaterThan(0));
    expect(screen.getByText(/Choose image A and image B/)).toBeTruthy();
  });

  it("posts the rating for B with score and a note naming A", async () => {
    window.location.hash = "#/inspect?a=ui:x.png&b=ui:y.png";
    const calls: { url: string; body: string }[] = [];
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (init?.method === "POST") calls.push({ url, body: String(init.body) });
      if (url.includes("/media/list")) return new Response(JSON.stringify({ dirs: [], files: [] }));
      if (url.includes("/media/verdict")) return new Response("{}");
      return new Response("x", { status: 404 });
    }));
    render(<Inspect />);
    fireEvent.click(screen.getByRole("radio", { name: /Score 3 good/ }));
    fireEvent.change(screen.getByLabelText("Note for this pair"), { target: { value: "cleaner lines" } });
    fireEvent.click(screen.getByRole("button", { name: "Save keep for image B" }));
    await waitFor(() => expect(calls.length).toBe(1));
    const body = JSON.parse(calls[0].body);
    expect(calls[0].url).toContain("/media/verdict");
    expect(body).toMatchObject({ root: "ui", path: "y.png", verdict: "keep", score: 3 });
    expect(body.note).toContain("A=ui:x.png");
    expect(body.note).toContain("cleaner lines");
  });
});

describe("InspectMetrics", () => {
  it("shows the advisory line, tooltips and the resized label", () => {
    render(
      <InspectMetrics metrics={{ mae: 1, psnr: 30, ssim: 0.9, gmsd: 0.1, deltaE: 2, changedPct: 5 }} resized sizeNotice="Sizes differ" error="" />,
    );
    expect(screen.getByText(/your rating is the verdict/)).toBeTruthy();
    expect(screen.getByText(/Metrics \(resized\)/)).toBeTruthy();
    expect(screen.getByLabelText(/SSIM: .*flat cels/)).toBeTruthy();
    expect(screen.getByText("Sizes differ")).toBeTruthy();
  });
});
