import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Inspect } from "../src/screens/Inspect";
import { InspectCanvas, type Layers } from "../src/components/InspectCanvas";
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

function makeMockCtx() {
  const calls: { op: string; args: unknown[] }[] = [];
  const ctx = {
    globalAlpha: 1,
    fillStyle: "",
    strokeStyle: "",
    lineWidth: 1,
    font: "",
    textAlign: "left",
    textBaseline: "alphabetic",
    imageSmoothingEnabled: true,
    clearRect: vi.fn((...args: unknown[]) => calls.push({ op: "clearRect", args })),
    save: vi.fn(),
    restore: vi.fn(),
    beginPath: vi.fn(),
    rect: vi.fn((...args: unknown[]) => calls.push({ op: "rect", args })),
    arc: vi.fn((...args: unknown[]) => calls.push({ op: "arc", args })),
    clip: vi.fn(),
    translate: vi.fn(),
    scale: vi.fn(),
    drawImage: vi.fn((...args: unknown[]) => calls.push({ op: "drawImage", args })),
    fillRect: vi.fn((...args: unknown[]) => calls.push({ op: "fillRect", args })),
    fill: vi.fn(),
    strokeRect: vi.fn(),
    stroke: vi.fn(),
    fillText: vi.fn((...args: unknown[]) => calls.push({ op: "fillText", args })),
    measureText: vi.fn((text: string) => ({ width: text.length * 7 })),
  };
  return { ctx: ctx as unknown as CanvasRenderingContext2D, calls };
}

function makeFakeLayers(): Layers {
  const tag = (name: string) => ({ name } as unknown as CanvasImageSource);
  return {
    a: tag("A"),
    b: tag("B"),
    heat: tag("HEAT"),
    edgesA: tag("EDGES_A"),
    edgesB: tag("EDGES_B"),
    edgesOverlay: tag("EDGES_OVERLAY"),
    edgesDiff: tag("EDGES_DIFF"),
  };
}

describe("InspectCanvas mode rendering regressions (#135)", () => {
  const frame = { width: 100, height: 80 };
  const view = { zoom: 1, x: 0, y: 0 };

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  function lastPass(calls: { op: string; args: unknown[] }[]) {
    let start = 0;
    for (let i = calls.length - 1; i >= 0; i--) {
      if (calls[i].op === "clearRect") {
        start = i + 1;
        break;
      }
    }
    return calls.slice(start);
  }

  function renderMode(mode: Parameters<typeof InspectCanvas>[0]["mode"], overrides?: Partial<Parameters<typeof InspectCanvas>[0]>) {
    const mock = makeMockCtx();
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(mock.ctx);
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({
      width: 600, height: 400, top: 0, left: 0, right: 600, bottom: 400, x: 0, y: 0, toJSON: () => ({}),
    });
    const layers = makeFakeLayers();
    const res = render(
      <InspectCanvas
        frame={frame}
        layers={layers}
        mode={mode}
        blinkB={false}
        diffUnderlay={true}
        edgeSel="overlay"
        swipe={0.5}
        view={view}
        pins={[]}
        onView={vi.fn()}
        onSize={vi.fn()}
        onSwipe={vi.fn()}
        onHover={vi.fn()}
        onPin={vi.fn()}
        {...overrides}
      />,
    );
    return { ...mock, layers, ...res };
  }

  it("renders Side by side with both A and B layers", () => {
    const { calls, layers } = renderMode("side");
    const drawn = lastPass(calls).filter((c) => c.op === "drawImage").map((c) => c.args[0]);
    expect(drawn).toEqual([layers.a, layers.b]);
  });

  it("renders Swipe with B base, clipped A split, divider line and handle", () => {
    const { calls, layers } = renderMode("swipe", { swipe: 0.4 });
    const pass = lastPass(calls);
    const drawn = pass.filter((c) => c.op === "drawImage").map((c) => c.args[0]);
    expect(drawn).toEqual([layers.b, layers.a]);
    expect(pass.some((c) => c.op === "arc")).toBe(true);
    expect(pass.some((c) => c.op === "fillText" && c.args[0] === "<>")).toBe(true);
  });

  it("renders Blink alternating cleanly between A and B with badge", () => {
    const first = renderMode("blink", { blinkB: false });
    const passA = lastPass(first.calls);
    expect(passA.filter((c) => c.op === "drawImage").map((c) => c.args[0])).toEqual([first.layers.a]);
    expect(passA.some((c) => c.op === "fillText" && c.args[0] === "A")).toBe(true);
    cleanup();
    const second = renderMode("blink", { blinkB: true });
    const passB = lastPass(second.calls);
    expect(passB.filter((c) => c.op === "drawImage").map((c) => c.args[0])).toEqual([second.layers.b]);
    expect(passB.some((c) => c.op === "fillText" && c.args[0] === "B")).toBe(true);
  });

  it("renders Difference with dimmed A underlay plus heatmap, and heatmap-only when underlay is off", () => {
    const withUnderlay = renderMode("diff", { diffUnderlay: true });
    expect(lastPass(withUnderlay.calls).filter((c) => c.op === "drawImage").map((c) => c.args[0])).toEqual([
      withUnderlay.layers.a,
      withUnderlay.layers.heat,
    ]);
    cleanup();
    const heatOnly = renderMode("diff", { diffUnderlay: false });
    expect(lastPass(heatOnly.calls).filter((c) => c.op === "drawImage").map((c) => c.args[0])).toEqual([heatOnly.layers.heat]);
  });

  it("renders Edges across overlay (cyan/coral), diff-only, A, and B selections", () => {
    const ov = renderMode("edges", { edgeSel: "overlay" });
    expect(lastPass(ov.calls).filter((c) => c.op === "drawImage").map((c) => c.args[0])).toEqual([ov.layers.edgesOverlay]);
    cleanup();
    const diff = renderMode("edges", { edgeSel: "diff" });
    expect(lastPass(diff.calls).filter((c) => c.op === "drawImage").map((c) => c.args[0])).toEqual([diff.layers.edgesDiff]);
    cleanup();
    const aOnly = renderMode("edges", { edgeSel: "a" });
    expect(lastPass(aOnly.calls).filter((c) => c.op === "drawImage").map((c) => c.args[0])).toEqual([aOnly.layers.edgesA]);
    cleanup();
    const bOnly = renderMode("edges", { edgeSel: "b" });
    expect(lastPass(bOnly.calls).filter((c) => c.op === "drawImage").map((c) => c.args[0])).toEqual([bOnly.layers.edgesB]);
  });

  it("redraws the canvas when ResizeObserver updates the viewport size", () => {
    let resizeCb: (() => void) | null = null;
    class FakeResizeObserver {
      constructor(cb: ResizeObserverCallback) {
        resizeCb = () => cb([], this as unknown as ResizeObserver);
      }
      observe() {}
      disconnect() {}
    }
    vi.stubGlobal("ResizeObserver", FakeResizeObserver);
    let width = 400;
    const mock = makeMockCtx();
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(mock.ctx);
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(
      () => ({ width, height: 300, top: 0, left: 0, right: width, bottom: 300, x: 0, y: 0, toJSON: () => ({}) }),
    );
    render(
      <InspectCanvas
        frame={frame}
        layers={makeFakeLayers()}
        mode="swipe"
        blinkB={false}
        diffUnderlay={true}
        edgeSel="overlay"
        swipe={0.5}
        view={view}
        pins={[]}
        onView={vi.fn()}
        onSize={vi.fn()}
        onSwipe={vi.fn()}
        onHover={vi.fn()}
        onPin={vi.fn()}
      />,
    );
    const drawsBefore = mock.calls.filter((c) => c.op === "drawImage").length;
    width = 620;
    act(() => {
      resizeCb?.();
    });
    const drawsAfter = mock.calls.filter((c) => c.op === "drawImage").length;
    expect(drawsAfter).toBeGreaterThan(drawsBefore);
  });
});

describe("Inspect screen blink & edge controls (#135)", () => {
  beforeEach(() => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  });
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.location.hash = "";
  });

  it("toggles Blink on repeated clicks and exposes Auto blink, Difference underlay, and Edges overlay options", async () => {
    window.location.hash = "#/inspect";
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ dirs: [], files: [] }))));
    render(<Inspect />);
    fireEvent.click(screen.getByRole("button", { name: "Blink" }));
    expect(screen.getByRole("button", { name: /Showing A/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: /Auto blink: On/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Blink" }));
    expect(screen.getByRole("button", { name: /Showing B/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Difference" }));
    expect((screen.getByLabelText("Difference image underlay") as HTMLInputElement).checked).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Edges" }));
    expect((screen.getByLabelText("Edges source") as HTMLSelectElement).value).toBe("overlay");
  });
});
