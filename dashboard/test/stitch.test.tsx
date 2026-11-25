import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../src/App";
import { Stitch } from "../src/screens/Stitch";
import {
  buildStitchJobPayload,
  computeLowestUnusedN,
  DEFAULT_GIF_MS,
  DEFAULT_STITCH_OUT_DIR,
  deriveStemFromInputs,
  formatPlannedOutputName,
  PAN_ENGINES,
  parseStitchHash,
  STITCH_ALIGNMENTS,
  STITCH_MODES,
  validateOutputDir,
} from "../src/stitch/stitchContract";

describe("stitchContract pure helpers", () => {
  it("exposes all seven Merge modes, six alignments, and exactly two pan engines (ASP and OpenCV)", () => {
    expect(STITCH_MODES.map((m) => m.id)).toEqual([
      "canvas",
      "horizontal",
      "vertical",
      "grid",
      "panorama",
      "sequential",
      "gif",
    ]);
    expect(STITCH_ALIGNMENTS.map((a) => a.id)).toEqual([
      "default",
      "top_left",
      "bottom_right",
      "center",
      "scaled_grow",
      "squish_shrink",
    ]);
    expect(PAN_ENGINES.map((e) => e.id)).toEqual(["asp", "opencv"]);
  });

  it("computes lowest unused positive integer N (gap rule: 1..5 & 7..12 -> 6)", () => {
    const existing = [
      "pan_stitch1.png",
      "pan_stitch2.png",
      "pan_stitch3.png",
      "pan_stitch4.png",
      "pan_stitch5.png",
      "pan_stitch7.png",
      "pan_stitch8.png",
      "pan_stitch9.png",
      "pan_stitch10.png",
      "pan_stitch11.png",
      "pan_stitch12.png",
      "other_stitch6.png",
    ];
    expect(computeLowestUnusedN(existing, "pan", "png")).toBe(6);
    expect(computeLowestUnusedN([], "pan", "png")).toBe(1);
    expect(computeLowestUnusedN(["clip_stitch1.gif"], "clip", "gif")).toBe(2);
    expect(formatPlannedOutputName("pan", "panorama", 6)).toBe("pan_stitch6.png");
    expect(formatPlannedOutputName("walk_loop", "gif", 2)).toBe("walk_loop_stitch2.gif");
  });

  it("parses #/stitch?inputs=<run-id>:<frame-ids> and direct path lists", () => {
    expect(parseStitchHash("#/stitch?inputs=run-42:0,2,5&mode=grid")).toEqual({
      extractRun: { runId: "run-42", frameIds: ["0", "2", "5"] },
      directPaths: [],
      mode: "grid",
    });

    expect(parseStitchHash("#/stitch?inputs=/tmp/a.png,/tmp/b.png")).toEqual({
      extractRun: null,
      directPaths: ["/tmp/a.png", "/tmp/b.png"],
      mode: null,
    });
  });

  it("rejects forbidden output roots and allows $ROGUE_PLAY_DATA/stitch", () => {
    expect(validateOutputDir(DEFAULT_STITCH_OUT_DIR)).toBeNull();
    expect(validateOutputDir("")).toBeNull();
    expect(validateOutputDir("~/Downloads/Data/stitch")).toMatch(/Downloads\/Data/i);
    expect(validateOutputDir("/home/user/Rogue-Play-Datasets/Outfits/set1")).toMatch(/Outfits/i);
    expect(validateOutputDir("game/art/concepts/pan")).toMatch(/game\//i);
    expect(validateOutputDir("../escape")).toMatch(/\.\./);
  });

  it("builds contract-compliant stitch payloads and derives clean stems", () => {
    expect(deriveStemFromInputs(["/data/extract/run1/hallway_frame_001.png"])).toBe("hallway");
    expect(deriveStemFromInputs(["/tmp/frame1.png"])).toBe("frame");
    expect(deriveStemFromInputs(["/tmp/0001.png"])).toBe("0001");
    const payload = buildStitchJobPayload({
      inputs: ["/a.png", "/b.png"],
      mode: "gif",
      spacing: 8,
      alignment: "scaled_grow",
      gifMs: 120,
      panEngine: "asp",
      panMode: "skip",
      outDir: DEFAULT_STITCH_OUT_DIR,
      stem: "hallway.png",
      catalog: true,
    });
    expect(payload).toEqual({
      inputs: ["/a.png", "/b.png"],
      mode: "gif",
      spacing: 8,
      alignment: "scaled_grow",
      gif_ms: 120,
      pan_engine: "asp",
      pan_mode: "skip",
      out_dir: DEFAULT_STITCH_OUT_DIR,
      stem: "hallway",
      catalog: true,
    });
  });
});

describe("Stitch screen", () => {
  beforeEach(() => {
    window.location.hash = "#/stitch";
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.location.hash = "#/";
  });

  it("adds, reorders, reverses, and removes input frames", () => {
    render(<Stitch />);
    const input = screen.getByLabelText("Add image path");
    fireEvent.change(input, { target: { value: "/data/f1.png, /data/f2.png, /data/f3.png" } });
    fireEvent.click(screen.getByRole("button", { name: "Add path" }));

    const list = screen.getByRole("list", { name: "Ordered input frames" });
    expect(list.querySelectorAll("li").length).toBe(3);

    fireEvent.click(screen.getByRole("button", { name: "Move f2.png up" }));
    const itemsAfterUp = Array.from(list.querySelectorAll(".stitch-input-name")).map((el) => el.textContent);
    expect(itemsAfterUp).toEqual(["f2.png", "f1.png", "f3.png"]);

    fireEvent.click(screen.getByRole("button", { name: "Remove f1.png" }));
    const itemsAfterRemove = Array.from(list.querySelectorAll(".stitch-input-name")).map((el) => el.textContent);
    expect(itemsAfterRemove).toEqual(["f2.png", "f3.png"]);

    fireEvent.click(screen.getByRole("button", { name: "Reverse order" }));
    const itemsAfterReverse = Array.from(list.querySelectorAll(".stitch-input-name")).map((el) => el.textContent);
    expect(itemsAfterReverse).toEqual(["f3.png", "f2.png"]);
  });

  it("loads Extract frames from #/stitch?inputs=<run-id>:<frame-ids> via GET /extract/runs/{id}/frames", async () => {
    window.location.hash = "#/stitch?inputs=run-77:1,0";
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      if (String(url).includes("/extract/runs/run-77/frames")) {
        return new Response(
          JSON.stringify({
            frames: [
              { id: "0", index: 0, path: "$ROGUE_PLAY_DATA/extract/run-77/f000.png" },
              { id: "1", index: 1, path: "$ROGUE_PLAY_DATA/extract/run-77/f001.png" },
              { id: "2", index: 2, path: "$ROGUE_PLAY_DATA/extract/run-77/f002.png" },
            ],
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        );
      }
      return new Response(JSON.stringify({ error: "not found" }), { status: 404 });
    });

    render(<Stitch />);
    await waitFor(() => {
      const list = screen.getByRole("list", { name: "Ordered input frames" });
      const names = Array.from(list.querySelectorAll(".stitch-input-name")).map((el) => el.textContent);
      expect(names).toEqual(["f001.png", "f000.png"]);
    });
    expect(screen.getByTestId("planned-output").textContent).toBe("$ROGUE_PLAY_DATA/stitch/run-77_stitch1.png");
  });

  it("toggles mode-specific controls (spacing, alignment, GIF duration, ASP/OpenCV panorama) and planned extension", () => {
    render(<Stitch />);

    // Default is panorama -> pan engine ASP + pan mode skip enabled, no spacing/gif_ms
    const engineSelect = screen.getByLabelText("Panorama engine") as HTMLSelectElement;
    const panModeSelect = screen.getByLabelText("ASP match mode") as HTMLSelectElement;
    expect(engineSelect.value).toBe("asp");
    expect(panModeSelect.disabled).toBe(false);
    expect(screen.queryByLabelText("GIF duration (ms/frame)")).toBeNull();
    expect(screen.queryByLabelText("Spacing (px)")).toBeNull();

    // Switching panorama engine to OpenCV disables ASP match mode
    fireEvent.change(engineSelect, { target: { value: "opencv" } });
    expect(panModeSelect.disabled).toBe(true);

    // Horizontal mode shows spacing + alignment, hides panorama & GIF
    fireEvent.change(screen.getByLabelText("Mode"), { target: { value: "horizontal" } });
    expect(screen.getByLabelText("Spacing (px)")).toBeTruthy();
    expect(screen.getByLabelText("Alignment / Resize")).toBeTruthy();
    expect(screen.queryByLabelText("Panorama engine")).toBeNull();

    // GIF mode shows gif_ms (default 100) + alignment and updates planned filename to .gif
    fireEvent.change(screen.getByLabelText("Mode"), { target: { value: "gif" } });
    const gifInput = screen.getByLabelText("GIF duration (ms/frame)") as HTMLInputElement;
    expect(gifInput.value).toBe(String(DEFAULT_GIF_MS));
    expect(screen.getByTestId("planned-output").textContent).toMatch(/_stitch1\.gif$/);
  });

  it("blocks forbidden output roots and submits exact contract payload when live #202 responds", async () => {
    window.location.hash = "#/stitch?inputs=/tmp/frame1.png,/tmp/frame2.png";
    let capturedBody: Record<string, unknown> | null = null;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/jobs/pipeline") && init?.method === "POST") {
        capturedBody = JSON.parse(String(init.body));
        return new Response(
          JSON.stringify({
            id: "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4",
            kind: "stitch",
            state: "succeeded",
            result: {
              output_path: "$ROGUE_PLAY_DATA/stitch/frame_stitch3.png",
              n: 3,
              poses_path: "$ROGUE_PLAY_DATA/stitch/frame_stitch3.poses.json",
              engine_used: "asp",
              catalog_row: { id: 99, source: "stitch" },
            },
          }),
          { status: 201, headers: { "content-type": "application/json" } }
        );
      }
      return new Response(JSON.stringify({ error: "not found" }), { status: 404 });
    });

    render(<Stitch />);

    // Forbidden output folder disables submit
    const outDirInput = screen.getByLabelText("Output folder");
    fireEvent.change(outDirInput, { target: { value: "game/art/concepts" } });
    expect(screen.getByText(/Never write stitch outputs into game\//)).toBeTruthy();
    expect((screen.getByRole("button", { name: /Run Panorama stitch/ }) as HTMLButtonElement).disabled).toBe(true);

    // Restore valid output folder & submit
    fireEvent.change(outDirInput, { target: { value: DEFAULT_STITCH_OUT_DIR } });
    fireEvent.click(screen.getByRole("button", { name: /Run Panorama stitch/ }));

    await waitFor(() => expect(screen.getByTestId("result-output-path").textContent).toContain("frame_stitch3.png"));
    expect(capturedBody).toEqual({
      kind: "stitch",
      payload: {
        inputs: ["/tmp/frame1.png", "/tmp/frame2.png"],
        mode: "panorama",
        spacing: 0,
        alignment: "default",
        gif_ms: 100,
        pan_engine: "asp",
        pan_mode: "skip",
        out_dir: DEFAULT_STITCH_OUT_DIR,
        stem: "frame",
        catalog: true,
      },
    });
    expect(screen.getByTestId("result-engine-used").textContent).toBe("asp");
    expect(screen.getByTestId("result-poses-path").textContent).toContain("frame_stitch3.poses.json");
    expect(screen.getByRole("link", { name: "Open in Review" }).getAttribute("href")).toContain("#/review?");
    expect(screen.getByRole("link", { name: "Compare in Inspect (A/B)" }).getAttribute("href")).toBe("#/inspect");
    expect(screen.getByRole("link", { name: "Open Catalog / Search" }).getAttribute("href")).toBe("#/search");
    expect(screen.getByRole("link", { name: "View Job Queue" }).getAttribute("href")).toBe("#/jobs");
  });

  it("falls back cleanly to stub preview when #202 stitch job kind is not yet registered", async () => {
    window.location.hash = "#/stitch?inputs=/tmp/a.png,/tmp/b.png&mode=grid";
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ error: "unsupported job kind: stitch" }), {
        status: 400,
        headers: { "content-type": "application/json" },
      })
    );

    render(<Stitch />);
    fireEvent.click(screen.getByRole("button", { name: /Run Grid stitch/ }));

    await waitFor(() => expect(screen.getByText(/stub preview \(#202 pending\)/i)).toBeTruthy());
    expect(screen.getByTestId("result-output-path").textContent).toContain("_stitch1.png");
    // Session history increments planned next N to 2
    expect(screen.getByTestId("planned-output").textContent).toContain("_stitch2.png");
  });

  it("mounts Stitch in the Dataset & Models group in App shell", async () => {
    window.location.hash = "#/stitch";
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/health")) {
        return new Response(JSON.stringify({ ok: true, service: "rogue-play-desk" }), {
          status: 200,
          headers: { "content-type": "application/json" },
        });
      }
      if (url.endsWith("/worktrees")) {
        return new Response(
          JSON.stringify({
            worktrees: [{ id: "main", path: "/repo", branch: "main", detached: false, is_current: true }],
            read: ["main"],
            write: "main",
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        );
      }
      if (url.includes("/tasks")) {
        return new Response(JSON.stringify({ tasks: [], unread: 0, pending: 0, open: 0 }), {
          status: 200,
          headers: { "content-type": "application/json" },
        });
      }
      if (url.includes("/media/unreviewed")) {
        return new Response(JSON.stringify({ total: 0, by_root: {}, truncated: false }), {
          status: 200,
          headers: { "content-type": "application/json" },
        });
      }
      return new Response(JSON.stringify({}), { status: 200, headers: { "content-type": "application/json" } });
    });

    render(<App />);
    const navLink = screen.getByRole("link", { name: "Stitch" });
    expect(navLink.getAttribute("href")).toBe("#/stitch");
    expect(navLink.getAttribute("aria-current")).toBe("page");
    expect(screen.getByRole("heading", { name: /Merge & Stitch settings/ })).toBeTruthy();
  });
});
