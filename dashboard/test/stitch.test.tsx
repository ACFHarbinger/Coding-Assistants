import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../src/App";
import { Stitch } from "../src/screens/Stitch";
import {
  buildStitchJobPayload,
  canOpenInWorkspace,
  computeLowestUnusedN,
  DEFAULT_GIF_MS,
  DEFAULT_STITCH_OUT_DIR_LABEL,
  deriveStemFromInputs,
  formatPlannedOutputName,
  PAN_ENGINES,
  parseStitchHash,
  posesSidecarPathForOutput,
  resolveStitchOutcome,
  selectFramesByIds,
  STITCH_ALIGNMENTS,
  STITCH_MODES,
  validateOutputDir,
} from "../src/stitch/stitchContract";
import { rehydrateStitchStore, resetStitchStore } from "../src/stitch/stitchStore";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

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

  it("computes lowest unused positive integer N (gap rule) and real #199 _poses.json sidecar path", () => {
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
    expect(posesSidecarPathForOutput("/data/stitch/pan_stitch6.png")).toBe(
      "/data/stitch/pan_stitch6_poses.json"
    );
  });

  it("parses #/stitch?inputs=<run-id>:<frame-ids> and matches both Extract f0001 IDs and numeric #202 indices", () => {
    expect(parseStitchHash("#/stitch?inputs=run-42:f0001,f0003&mode=grid")).toEqual({
      extractRun: { runId: "run-42", frameIds: ["f0001", "f0003"] },
      directPaths: [],
      mode: "grid",
    });

    const realFrames = [
      { index: 0, path: "/data/extract/ep01/f000001.png", t_ms: 0, mode: "interval" },
      { index: 2, path: "/data/extract/ep01/f000003.png", t_ms: 83.3, mode: "interval" },
      { index: 4, path: "/data/extract/ep01/f000005.png", t_ms: 166.7, mode: "interval" },
    ];
    expect(selectFramesByIds(realFrames, ["f0003", "f0001"]).map((f) => f.path)).toEqual([
      "/data/extract/ep01/f000005.png",
      "/data/extract/ep01/f000001.png",
    ]);
    expect(selectFramesByIds(realFrames, ["2", "0"]).map((f) => f.path)).toEqual([
      "/data/extract/ep01/f000003.png",
      "/data/extract/ep01/f000001.png",
    ]);
  });

  it("rejects forbidden output roots and unexpanded $VAR paths, while allowing blank default", () => {
    expect(validateOutputDir("")).toBeNull();
    expect(validateOutputDir(DEFAULT_STITCH_OUT_DIR_LABEL)).toBeNull();
    expect(validateOutputDir("~/RoguePlay-Data/stitch/custom")).toBeNull();
    expect(validateOutputDir("$CUSTOM_DIR/stitch")).toMatch(/shell \$VAR/i);
    expect(validateOutputDir("~/Downloads/Data/stitch")).toMatch(/Downloads\/Data/i);
    expect(validateOutputDir("/home/user/Rogue-Play-Datasets/Outfits/set1")).toMatch(/Outfits/i);
    expect(validateOutputDir("game/art/concepts/pan")).toMatch(/game\//i);
    expect(validateOutputDir("../escape")).toMatch(/\.\./);
  });

  it("sends out_dir: null when blank so naming.py expands $ROGUE_PLAY_DATA/stitch, plus grid_rows/grid_cols", () => {
    expect(deriveStemFromInputs(["/data/extract/run1/hallway_frame_001.png"])).toBe("hallway");
    expect(deriveStemFromInputs(["/tmp/frame1.png"])).toBe("frame");
    expect(deriveStemFromInputs(["/tmp/0001.png"])).toBe("0001");

    const payload = buildStitchJobPayload({
      inputs: ["/a.png", "/b.png"],
      mode: "grid",
      spacing: 8,
      alignment: "scaled_grow",
      gifMs: 120,
      panEngine: "asp",
      panMode: "skip",
      outDir: "",
      stem: "hallway.png",
      catalog: true,
      contentTier: "T1",
      gridRows: 2,
      gridCols: 3,
    });
    expect(payload).toEqual({
      inputs: ["/a.png", "/b.png"],
      mode: "grid",
      spacing: 8,
      alignment: "scaled_grow",
      gif_ms: 120,
      pan_engine: "asp",
      pan_mode: "skip",
      out_dir: null,
      stem: "hallway",
      catalog: true,
      content_tier: "T1",
      grid_rows: 2,
      grid_cols: 3,
    });
  });

  it("matches real catalog rows for succeeded jobs whose job row omits result", () => {
    const job = {
      id: "aaaa1111bbbb2222cccc3333dddd4444",
      kind: "stitch",
      state: "succeeded",
      created: "2026-11-25T05:00:00Z",
      started: "2026-11-25T05:00:01Z",
      finished: "2026-11-25T05:00:05Z",
      error: null,
      payload: {
        inputs: ["/tmp/f1.png", "/tmp/f2.png"],
        mode: "panorama" as const,
        pan_engine: "asp" as const,
        stem: "ep01",
        catalog: true,
      },
    };
    const outcome = resolveStitchOutcome(job, [
      {
        id: "cat-99",
        blob_path: "/home/user/RoguePlay-Data/stitch/ep01_stitch2.png",
        width: 2400,
        height: 1080,
        media_type: "stitch",
        content_tier: "T1",
        created_at: "2026-11-25T05:00:04Z",
        ingested_by_job: null,
      },
    ]);
    expect(outcome?.source).toBe("catalog");
    expect(outcome?.result.output_path).toBe("/home/user/RoguePlay-Data/stitch/ep01_stitch2.png");
    expect(outcome?.result.n).toBe(2);
    expect(outcome?.expectedPosesPath).toBe("/home/user/RoguePlay-Data/stitch/ep01_stitch2_poses.json");
  });

  it("hides workspace entry for OpenCV-only poses_path and allows it for ASP sidecars (#215)", () => {
    expect(
      canOpenInWorkspace({
        output_path: "/data/stitch/pan_stitch7.png",
        n: 7,
        engine_used: "opencv",
        poses_path: "/data/stitch/pan_stitch7_poses.json",
        match_graph_path: null,
        adjustments_path: null,
        catalog_row: null,
      })
    ).toBe(false);
    expect(
      canOpenInWorkspace({
        output_path: "/data/stitch/pan_stitch6.png",
        n: 6,
        engine_used: "asp",
        poses_path: "/data/stitch/pan_stitch6_poses.json",
        match_graph_path: "/data/stitch/pan_stitch6_match_graph.json",
        adjustments_path: "/data/stitch/pan_stitch6_adjustments.json",
        catalog_row: null,
      })
    ).toBe(true);
  });
});

describe("Stitch screen (real wiring, no stubs)", () => {
  beforeEach(() => {
    resetStitchStore();
    window.location.hash = "#/stitch";
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.location.hash = "#/";
  });

  function mockEmptyServer() {
    return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.includes("/catalog/images")) return jsonResponse({ images: [] });
      return jsonResponse({ error: "not found" }, 404);
    });
  }

  it("adds, reorders, reverses, and removes input frames", () => {
    mockEmptyServer();
    render(<Stitch />);
    const input = screen.getByLabelText("Add image path");
    fireEvent.change(input, { target: { value: "/data/f1.png, /data/f2.png, /data/f3.png" } });
    fireEvent.click(screen.getByRole("button", { name: "Add path" }));

    const list = screen.getByRole("list", { name: "Ordered input frames" });
    expect(list.querySelectorAll("li").length).toBe(3);

    fireEvent.click(screen.getByRole("button", { name: "Move f2.png up" }));
    const itemsAfterUp = Array.from(list.querySelectorAll(".stitch-input-name span:first-child")).map(
      (el) => el.textContent
    );
    expect(itemsAfterUp).toEqual(["f2.png", "f1.png", "f3.png"]);

    fireEvent.click(screen.getByRole("button", { name: "Remove f1.png" }));
    const itemsAfterRemove = Array.from(list.querySelectorAll(".stitch-input-name span:first-child")).map(
      (el) => el.textContent
    );
    expect(itemsAfterRemove).toEqual(["f2.png", "f3.png"]);

    fireEvent.click(screen.getByRole("button", { name: "Reverse order" }));
    const itemsAfterReverse = Array.from(list.querySelectorAll(".stitch-input-name span:first-child")).map(
      (el) => el.textContent
    );
    expect(itemsAfterReverse).toEqual(["f3.png", "f2.png"]);
  });

  it("loads Extract frames from real #202 GET /extract/runs/{id}/frames with Extract.tsx f0001 IDs", async () => {
    const runId = "1234567890abcdef1234567890abcdef";
    window.location.hash = `#/stitch?inputs=${runId}:f0003,f0001`;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes(`/extract/runs/${runId}/frames`)) {
        return jsonResponse({
          job_id: runId,
          kind: "extract",
          state: "succeeded",
          source: "/data/episodes/ep04.mkv",
          out_dir: "/home/user/RoguePlay-Data/extract/ep04/" + runId,
          frames: [
            { index: 0, path: "/home/user/RoguePlay-Data/extract/ep04/frame_000001.png", t_ms: 0, mode: "interval" },
            { index: 2, path: "/home/user/RoguePlay-Data/extract/ep04/frame_000003.png", t_ms: 83, mode: "interval" },
            { index: 4, path: "/home/user/RoguePlay-Data/extract/ep04/frame_000005.png", t_ms: 167, mode: "interval" },
          ],
        });
      }
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.includes("/catalog/images")) return jsonResponse({ images: [] });
      return jsonResponse({ error: "not found" }, 404);
    });

    render(<Stitch />);
    await waitFor(() => {
      const list = screen.getByRole("list", { name: "Ordered input frames" });
      const names = Array.from(list.querySelectorAll(".stitch-input-name span:first-child")).map(
        (el) => el.textContent
      );
      expect(names).toEqual(["frame_000005.png", "frame_000001.png"]);
    });
    expect(screen.getByTestId("planned-output").textContent).toBe("$ROGUE_PLAY_DATA/stitch/ep04_stitch1.png");
  });

  it("shows a real error (no stub fallback) when Extract run lookup fails", async () => {
    const runId = "deadbeefdeadbeefdeadbeefdeadbeef";
    window.location.hash = `#/stitch?inputs=${runId}:f0001,f0002`;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes(`/extract/runs/${runId}/frames`)) {
        return jsonResponse({ error: "pipeline job not found" }, 404);
      }
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.includes("/catalog/images")) return jsonResponse({ images: [] });
      return jsonResponse({ error: "not found" }, 404);
    });

    render(<Stitch />);
    await waitFor(() => expect(screen.getByRole("alert").textContent).toMatch(/pipeline job not found/i));
    expect(screen.queryByRole("list", { name: "Ordered input frames" })).toBeNull();
  });

  it("toggles mode-specific controls (spacing, alignment, grid dims, GIF duration, ASP/OpenCV panorama)", () => {
    mockEmptyServer();
    render(<Stitch />);

    const engineSelect = screen.getByLabelText("Panorama engine") as HTMLSelectElement;
    const panModeSelect = screen.getByLabelText("ASP match mode") as HTMLSelectElement;
    expect(engineSelect.value).toBe("asp");
    expect(panModeSelect.disabled).toBe(false);
    expect(screen.queryByLabelText("GIF duration (ms/frame)")).toBeNull();
    expect(screen.queryByLabelText("Spacing (px)")).toBeNull();

    fireEvent.change(engineSelect, { target: { value: "opencv" } });
    expect(panModeSelect.disabled).toBe(true);

    fireEvent.change(screen.getByLabelText("Mode"), { target: { value: "grid" } });
    expect(screen.getByLabelText("Spacing (px)")).toBeTruthy();
    expect(screen.getByLabelText("Alignment / Resize")).toBeTruthy();
    expect(screen.getByLabelText("Grid rows (optional)")).toBeTruthy();
    expect(screen.getByLabelText("Grid cols (optional)")).toBeTruthy();
    expect(screen.queryByLabelText("Panorama engine")).toBeNull();

    fireEvent.change(screen.getByLabelText("Mode"), { target: { value: "gif" } });
    const gifInput = screen.getByLabelText("GIF duration (ms/frame)") as HTMLInputElement;
    expect(gifInput.value).toBe(String(DEFAULT_GIF_MS));
    expect(screen.getByTestId("planned-output").textContent).toMatch(/_stitch1\.gif$/);
  });

  it("submits real stitch job (out_dir: null), polls queued -> succeeded, and displays result with poses_path", async () => {
    window.location.hash = "#/stitch?inputs=/tmp/frame1.png,/tmp/frame2.png";
    const jobId = "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4";
    let capturedBody: Record<string, unknown> | null = null;
    let pollCalls = 0;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/jobs/pipeline") && init?.method === "POST") {
        capturedBody = JSON.parse(String(init.body));
        return jsonResponse(
          {
            id: jobId,
            kind: "stitch",
            state: "queued",
            payload: (capturedBody as { payload: unknown }).payload,
            created: "2026-11-25T05:10:00Z",
            started: null,
            finished: null,
            error: null,
          },
          201
        );
      }
      if (url.endsWith(`/jobs/pipeline/${jobId}`)) {
        pollCalls += 1;
        return jsonResponse({
          id: jobId,
          kind: "stitch",
          state: "succeeded",
          progress: 1.0,
          status_text: "Wrote frame_stitch3.png",
          payload: (capturedBody as { payload: unknown })?.payload,
          result: {
            output_path: "/home/user/RoguePlay-Data/stitch/frame_stitch3.png",
            n: 3,
            poses_path: "/home/user/RoguePlay-Data/stitch/frame_stitch3_poses.json",
            match_graph_path: "/home/user/RoguePlay-Data/stitch/frame_stitch3_match_graph.json",
            adjustments_path: "/home/user/RoguePlay-Data/stitch/frame_stitch3_adjustments.json",
            engine_used: "asp",
            mode: "panorama",
            width: 2400,
            height: 1080,
            input_count: 2,
            catalog_row: { id: "row-99", content_tier: "T1", review_state: "inbox" },
          },
        });
      }
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.includes("/catalog/images")) return jsonResponse({ images: [] });
      return jsonResponse({ error: "not found" }, 404);
    });

    render(<Stitch />);

    // Forbidden output folder disables submit
    const outDirInput = screen.getByLabelText(/Output folder/);
    fireEvent.change(outDirInput, { target: { value: "game/art/concepts" } });
    expect(screen.getByText(/Never write stitch outputs into game\//)).toBeTruthy();
    expect((screen.getByRole("button", { name: /Run Panorama stitch/ }) as HTMLButtonElement).disabled).toBe(true);

    // Clear back to default (blank -> out_dir: null) and submit
    fireEvent.change(outDirInput, { target: { value: "" } });
    fireEvent.click(screen.getByRole("button", { name: /Run Panorama stitch/ }));

    await waitFor(() => expect(screen.getByTestId("job-state").textContent).toBe("queued"));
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
        out_dir: null,
        stem: "frame",
        catalog: true,
        content_tier: "T1",
      },
    });

    await waitFor(
      () => expect(screen.getByTestId("result-output-path").textContent).toContain("frame_stitch3.png"),
      { timeout: 3000 }
    );
    expect(pollCalls).toBeGreaterThanOrEqual(1);
    expect(screen.getByTestId("result-engine-used").textContent).toBe("asp");
    expect(screen.getByTestId("result-poses-path").textContent).toContain("frame_stitch3_poses.json");
    expect(screen.getByTestId("result-match-graph-path").textContent).toContain("frame_stitch3_match_graph.json");
    expect(screen.getByTestId("result-adjustments-path").textContent).toContain("frame_stitch3_adjustments.json");
    expect(screen.getByText("2400 × 1080")).toBeTruthy();
    // Output is under $ROGUE_PLAY_DATA/stitch, not a Review media root: plain path + copy, no dead Review/Inspect links.
    expect(screen.getByRole("button", { name: /Copy path/ })).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Open in Review" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Compare in Inspect (A/B)" })).toBeNull();
    expect(screen.getByText(/not a Review media root/)).toBeTruthy();
    expect(screen.queryByText(/older server/)).toBeNull();
    expect(screen.getByRole("link", { name: "Open Catalog / Search" }).getAttribute("href")).toBe("#/search");
    expect(screen.getByRole("link", { name: "View Job Queue" }).getAttribute("href")).toBe("#/jobs");
  });

  function mockSingleJob(jobId: string, job: Record<string, unknown>) {
    return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/jobs/pipeline") && init?.method === "POST") {
        const body = JSON.parse(String(init.body));
        return jsonResponse({ id: jobId, kind: "stitch", payload: body.payload, ...job }, 201);
      }
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.includes("/catalog/images")) return jsonResponse({ images: [] });
      return jsonResponse({ error: "not found" }, 404);
    });
  }

  it("keeps Review/Inspect links when job.result.output_path is inside a Review media root", async () => {
    window.location.hash = "#/stitch?inputs=/tmp/a.png,/tmp/b.png&mode=horizontal";
    mockSingleJob("d".repeat(32), {
      state: "succeeded",
      progress: 1,
      result: {
        output_path: "/repo/temp/renders/clips/a_stitch1.png",
        n: 1,
        poses_path: null,
        catalog_row: null,
        mode: "horizontal",
      },
    });
    render(<Stitch />);
    fireEvent.click(screen.getByRole("button", { name: /Run Horizontal stitch/ }));
    await waitFor(() => expect(screen.getByTestId("result-output-path").textContent).toContain("a_stitch1.png"));
    expect(screen.getByRole("link", { name: "Open in Review" }).getAttribute("href")).toContain("#/review?paths=");
    expect(screen.getByRole("link", { name: "Compare in Inspect (A/B)" })).toBeTruthy();
    expect(screen.queryByText(/not a Review media root/)).toBeNull();
  });

  it("shows progress and status_text while running and the worker's real error text on failure", async () => {
    window.location.hash = "#/stitch?inputs=/tmp/a.png,/tmp/b.png&mode=horizontal";
    const jobId = "e".repeat(32);
    let polls = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/jobs/pipeline") && init?.method === "POST") {
        const body = JSON.parse(String(init.body));
        return jsonResponse(
          { id: jobId, kind: "stitch", state: "running", progress: 0.4, status_text: "Matching features", payload: body.payload, result: null },
          201
        );
      }
      if (url.endsWith(`/jobs/pipeline/${jobId}`)) {
        polls += 1;
        return jsonResponse({
          id: jobId,
          kind: "stitch",
          state: "failed",
          progress: null,
          error: "ASP: not enough overlap between frame 2 and 3",
          result: null,
        });
      }
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.includes("/catalog/images")) return jsonResponse({ images: [] });
      return jsonResponse({ error: "not found" }, 404);
    });
    render(<Stitch />);
    fireEvent.click(screen.getByRole("button", { name: /Run Horizontal stitch/ }));
    await waitFor(() => expect(screen.getByRole("progressbar").getAttribute("aria-valuenow")).toBe("40"));
    expect(screen.getByText(/40% — Matching features/)).toBeTruthy();
    await waitFor(() => expect(screen.getByTestId("job-error").textContent).toBe("ASP: not enough overlap between frame 2 and 3"), {
      timeout: 3000,
    });
    expect(polls).toBeGreaterThanOrEqual(1);
    expect(screen.getByTestId("job-state").textContent).toBe("failed");
    expect(screen.queryByTestId("result-output-path")).toBeNull();
  });

  it("handles real #202 succeeded job without job.result via catalog lookup and shows honest error on old server", async () => {
    window.location.hash = "#/stitch?inputs=/tmp/a.png,/tmp/b.png&mode=horizontal";
    const jobId = "bbbb2222cccc3333dddd4444eeee5555";
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/jobs/pipeline") && init?.method === "POST") {
        const body = JSON.parse(String(init.body));
        return jsonResponse(
          {
            id: jobId,
            kind: "stitch",
            state: "succeeded",
            created: "2026-11-25T05:15:00Z",
            started: "2026-11-25T05:15:01Z",
            finished: "2026-11-25T05:15:03Z",
            error: null,
            payload: body.payload,
          },
          201
        );
      }
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.includes("/catalog/images")) {
        return jsonResponse({
          images: [
            {
              id: "cat-stitch-1",
              blob_path: "/home/user/RoguePlay-Data/stitch/a_stitch1.png",
              width: 3840,
              height: 1080,
              media_type: "stitch",
              content_tier: "T1",
              created_at: "2026-11-25T05:15:02Z",
              ingested_by_job: null,
            },
          ],
        });
      }
      return jsonResponse({ error: "not found" }, 404);
    });

    render(<Stitch />);
    fireEvent.click(screen.getByRole("button", { name: /Run Horizontal stitch/ }));

    await waitFor(() =>
      expect(screen.getByTestId("result-output-path").textContent).toContain("a_stitch1.png")
    );
    expect(screen.getByTestId("result-catalog").textContent).toContain("Registered");
    // Fallback is labelled as inferred, not as the worker's report.
    expect(screen.getByText(/older server/)).toBeTruthy();
  });

  it("shows a real error without stubbing when control server rejects kind='stitch' or job fails", async () => {
    window.location.hash = "#/stitch?inputs=/tmp/a.png,/tmp/b.png&mode=grid";
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/jobs/pipeline") && init?.method === "POST") {
        return jsonResponse({ error: "invalid pipeline job kind" }, 400);
      }
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.includes("/catalog/images")) return jsonResponse({ images: [] });
      return jsonResponse({ error: "not found" }, 404);
    });

    render(<Stitch />);
    fireEvent.click(screen.getByRole("button", { name: /Run Grid stitch/ }));

    await waitFor(() =>
      expect(screen.getByRole("alert").textContent).toMatch(/restart the control server/i)
    );
    expect(screen.queryByTestId("result-output-path")).toBeNull();
  });

  it("cancels an active queued stitch job via POST /jobs/pipeline/{id}/cancel", async () => {
    window.location.hash = "#/stitch?inputs=/tmp/a.png,/tmp/b.png";
    const jobId = "cccc3333dddd4444eeee5555ffff6666";
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/jobs/pipeline") && init?.method === "POST") {
        return jsonResponse({ id: jobId, kind: "stitch", state: "queued", payload: {} }, 201);
      }
      if (url.endsWith(`/jobs/pipeline/${jobId}/cancel`) && init?.method === "POST") {
        return jsonResponse({ id: jobId, kind: "stitch", state: "cancelled", payload: {} }, 200);
      }
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.includes("/catalog/images")) return jsonResponse({ images: [] });
      return jsonResponse({ error: "not found" }, 404);
    });

    render(<Stitch />);
    fireEvent.click(screen.getByRole("button", { name: /Run Panorama stitch/ }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Cancel job" })).toBeTruthy());

    fireEvent.click(screen.getByRole("button", { name: "Cancel job" }));
    await waitFor(() => expect(screen.getByTestId("job-state").textContent).toBe("cancelled"));
  });

  it("mounts Stitch in the Dataset & Models group in App shell", async () => {
    window.location.hash = "#/stitch";
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/health")) {
        return jsonResponse({ ok: true, service: "rogue-play-desk" });
      }
      if (url.endsWith("/worktrees")) {
        return jsonResponse({
          worktrees: [{ id: "main", path: "/repo", branch: "main", detached: false, is_current: true }],
          read: ["main"],
          write: "main",
        });
      }
      if (url.includes("/tasks")) {
        return jsonResponse({ tasks: [], unread: 0, pending: 0, open: 0 });
      }
      if (url.includes("/media/unreviewed")) {
        return jsonResponse({ total: 0, by_root: {}, truncated: false });
      }
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.includes("/catalog/images")) return jsonResponse({ images: [] });
      return jsonResponse({});
    });

    render(<App />);
    const navLink = screen.getByRole("link", { name: "Stitch" });
    expect(navLink.getAttribute("href")).toBe("#/stitch");
    expect(navLink.getAttribute("aria-current")).toBe("page");
    expect(screen.getByRole("heading", { name: /Merge & Stitch settings/ })).toBeTruthy();
  });
});

describe("Stitch state persistence across tab switches and reloads", () => {
  beforeEach(() => {
    resetStitchStore();
    window.location.hash = "#/stitch";
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.location.hash = "#/";
  });

  function mockEmptyServer() {
    return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.includes("/catalog/images")) return jsonResponse({ images: [] });
      return jsonResponse({ error: "not found" }, 404);
    });
  }

  function setUp() {
    const input = screen.getByLabelText("Add image path");
    fireEvent.change(input, { target: { value: "/tmp/a.png, /tmp/b.png" } });
    fireEvent.click(screen.getByRole("button", { name: "Add path" }));
    fireEvent.click(screen.getByRole("button", { name: "Move b.png up" }));
    fireEvent.change(screen.getByLabelText("Mode"), { target: { value: "gif" } });
    fireEvent.change(screen.getByLabelText("GIF duration (ms/frame)"), { target: { value: "250" } });
    fireEvent.change(screen.getByLabelText("Output folder (blank = default)"), {
      target: { value: "/tmp/out" },
    });
    fireEvent.change(screen.getByLabelText("Output stem"), { target: { value: "myscene" } });
  }

  function expectRestored() {
    expect((screen.getByLabelText("Mode") as HTMLSelectElement).value).toBe("gif");
    expect((screen.getByLabelText("GIF duration (ms/frame)") as HTMLInputElement).value).toBe("250");
    expect((screen.getByLabelText("Output folder (blank = default)") as HTMLInputElement).value).toBe(
      "/tmp/out"
    );
    expect((screen.getByLabelText("Output stem") as HTMLInputElement).value).toBe("myscene");
    const names = screen.getAllByRole("listitem").map((li) => li.textContent ?? "");
    expect(names[0]).toContain("b.png");
    expect(names[1]).toContain("a.png");
  }

  it("restores inputs, order, mode, gif ms, folder and stem after unmount + remount", () => {
    mockEmptyServer();
    const first = render(<Stitch />);
    setUp();
    first.unmount();
    render(<Stitch />);
    expectRestored();
  });

  it("restores the same state after a simulated page reload (re-read from sessionStorage)", () => {
    mockEmptyServer();
    const first = render(<Stitch />);
    setUp();
    first.unmount();
    rehydrateStitchStore();
    render(<Stitch />);
    expectRestored();
  });

  it("merges #/stitch?inputs= paths into persisted inputs without duplicates", () => {
    mockEmptyServer();
    const first = render(<Stitch />);
    fireEvent.change(screen.getByLabelText("Add image path"), { target: { value: "/tmp/a.png" } });
    fireEvent.click(screen.getByRole("button", { name: "Add path" }));
    first.unmount();
    window.location.hash = "#/stitch?inputs=/tmp/a.png,/tmp/c.png";
    render(<Stitch />);
    const paths = screen.getAllByRole("listitem").map((li) => li.textContent ?? "");
    expect(paths).toHaveLength(2);
    expect(paths[0]).toContain("a.png");
    expect(paths[1]).toContain("c.png");
  });

  it("keeps working in memory when sessionStorage throws", () => {
    mockEmptyServer();
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    const first = render(<Stitch />);
    setUp();
    first.unmount();
    render(<Stitch />);
    expectRestored();
  });

  it("resumes polling a running job after remount and shows the final state", async () => {
    const jobId = "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4";
    window.location.hash = "#/stitch?inputs=/tmp/f1.png,/tmp/f2.png";
    let state = "queued";
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const base = { id: jobId, kind: "stitch", payload: { mode: "panorama", stem: "f" }, created: "2026-11-25T05:10:00Z" };
      if (url.endsWith("/jobs/pipeline") && init?.method === "POST") return jsonResponse({ ...base, state }, 201);
      if (url.endsWith(`/jobs/pipeline/${jobId}`)) return jsonResponse({ ...base, state });
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.includes("/catalog/images")) return jsonResponse({ images: [] });
      return jsonResponse({ error: "not found" }, 404);
    });
    const first = render(<Stitch />);
    fireEvent.click(screen.getByRole("button", { name: /Run Panorama stitch/ }));
    await waitFor(() => expect(screen.getByTestId("job-state").textContent).toBe("queued"));
    first.unmount();
    rehydrateStitchStore();
    state = "succeeded";
    render(<Stitch />);
    expect(screen.getByTestId("job-state").textContent).toBe("queued");
    await waitFor(() => expect(screen.getByTestId("job-state").textContent).toBe("succeeded"), {
      timeout: 4000,
    });
    expect(fetchSpy).toHaveBeenCalled();
  });
});

describe("Stitch request shape against the real control API", () => {
  beforeEach(() => {
    resetStitchStore();
    window.location.hash = "#/stitch";
  });
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.location.hash = "#/";
  });

  it("POSTs /jobs/pipeline with {kind:'stitch', payload:{...}} (never `params`) using worker param names", async () => {
    window.location.hash = "#/stitch?inputs=/tmp/f1.png,/tmp/f2.png";
    let body: Record<string, unknown> | null = null;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/jobs/pipeline") && init?.method === "POST") {
        body = JSON.parse(String(init.body));
        return jsonResponse({ id: "a".repeat(32), kind: "stitch", state: "queued", payload: {} }, 201);
      }
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.includes("/catalog/images")) return jsonResponse({ images: [] });
      return jsonResponse({ id: "a".repeat(32), kind: "stitch", state: "queued" });
    });
    render(<Stitch />);
    fireEvent.change(screen.getByLabelText("Mode"), { target: { value: "gif" } });
    fireEvent.change(screen.getByLabelText("GIF duration (ms/frame)"), { target: { value: "120" } });
    fireEvent.click(screen.getByRole("button", { name: /Run GIF stitch/ }));
    await waitFor(() => expect(body).not.toBeNull());
    const sent = body as unknown as Record<string, unknown>;
    expect(Object.keys(sent).sort()).toEqual(["kind", "payload"]);
    expect(sent.kind).toBe("stitch");
    const payload = sent.payload as Record<string, unknown>;
    expect(payload).toMatchObject({
      inputs: ["/tmp/f1.png", "/tmp/f2.png"],
      mode: "gif",
      spacing: 0,
      alignment: "default",
      gif_ms: 120,
      pan_engine: "asp",
      pan_mode: "skip",
      out_dir: null,
      catalog: true,
    });
    expect(typeof payload.stem).toBe("string");
  });

  it("dedupes repeated paths on Add path and resets stem on Clear all (#215)", () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.includes("/catalog/images")) return jsonResponse({ images: [] });
      return jsonResponse({ error: "not found" }, 404);
    });
    render(<Stitch />);
    const input = screen.getByLabelText("Add image path");
    fireEvent.change(input, { target: { value: "/tmp/scene_frame_01.png, /tmp/scene_frame_02.png" } });
    fireEvent.click(screen.getByRole("button", { name: "Add path" }));
    fireEvent.change(input, { target: { value: "/tmp/scene_frame_01.png" } });
    fireEvent.click(screen.getByRole("button", { name: "Add path" }));
    expect(screen.getByRole("list", { name: "Ordered input frames" }).querySelectorAll("li").length).toBe(2);
    expect((screen.getByLabelText("Output stem") as HTMLInputElement).value).toBe("scene");

    fireEvent.click(screen.getByRole("button", { name: "Clear all" }));
    expect((screen.getByLabelText("Output stem") as HTMLInputElement).value).toBe("stitch");
  });
});
