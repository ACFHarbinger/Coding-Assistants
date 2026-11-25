import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../src/App";
import {
  buildStitchHash,
  clearRecentConfigs,
  DEFAULT_EXPORT_OUT_DIR,
  DEFAULT_SNAPSHOT_OUT_DIR,
  validateOutputDir,
} from "../src/extractApi";
import { reloadExtractStateFromStorage, resetExtractState } from "../src/extractStore";
import { Extract } from "../src/screens/Extract";
import { parseStitchHash } from "../src/stitch/stitchContract";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

describe("Extract screen (#200, #203 real #202 wiring)", () => {
  beforeEach(() => {
    clearRecentConfigs();
    resetExtractState();
    window.location.hash = "#/extract";
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.location.hash = "#/";
  });

  it("wires real #202 request/response shapes for probe, snapshot, export, async job polling, gallery and Stitch subset handoff", async () => {
    const calls: { url: string; method: string; body?: unknown }[] = [];
    const jobId = "a".repeat(32);
    let jobPollCount = 0;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method || "GET";
      const body = init?.body ? JSON.parse(String(init.body)) : undefined;
      calls.push({ url, method, body });

      if (url.endsWith("/jobs/pipeline") && method === "GET") {
        jobPollCount += 1;
        if (jobPollCount === 1) {
          return jsonResponse({ jobs: [] });
        }
        return jsonResponse({
          jobs: [
            {
              id: jobId,
              kind: "extract",
              state: "succeeded",
              created: "2026-11-25T05:00:00Z",
              started: "2026-11-25T05:00:01Z",
              finished: "2026-11-25T05:00:03Z",
              error: null,
              payload: {
                source: "/videos/ep01.mkv",
                out_dir: null,
                range: { start_ms: 12_000, end_ms: 36_000 },
                mode: "scene",
                interval: 1,
                scene_threshold: 0.4,
                size: "720p",
                vertical: true,
                bit_depth: 8,
                max_frames: null,
                content_tier: "T0",
                catalog: true,
              },
            },
          ],
        });
      }
      if (url.endsWith("/extract/probe") && method === "POST") {
        return jsonResponse({
          available: true,
          path: "/videos/ep01.mkv",
          width: 1920,
          height: 1080,
          fps: 23.976,
          r_frame_rate: 24.0,
          duration_ms: 90_000,
          duration_seconds: 90.0,
          codec: null,
          pix_fmt: "yuv420p10le",
          color_space: "bt709",
          field_order: "progressive",
          nb_frames: 2160,
          is_folder: false,
        });
      }
      if (url.endsWith("/extract/snapshot") && method === "POST") {
        return jsonResponse({
          written: true,
          output_path: "/home/user/RoguePlay-Data/extract/snapshots/ep01_snap_12000ms.png",
          t_ms: 12_000,
          size: "native",
          vertical: false,
          width: 1920,
          height: 1080,
        });
      }
      if (url.endsWith("/extract/export") && method === "POST") {
        const req = body as { format: string; start_ms: number; end_ms: number; fps: number };
        return jsonResponse({
          written: true,
          output_path: `/home/user/RoguePlay-Data/extract/exports/ep01_${req.start_ms}ms_${req.end_ms}ms.${req.format}`,
          format: req.format,
          start_ms: req.start_ms,
          end_ms: req.end_ms,
          fps: req.fps,
          size: "720p",
          vertical: true,
          muted: true,
        });
      }
      if (url.endsWith("/jobs/pipeline") && method === "POST") {
        return jsonResponse(
          {
            id: jobId,
            kind: "extract",
            state: "queued",
            priority: 0,
            created: "2026-11-25T05:00:00Z",
            started: null,
            finished: null,
            error: null,
            payload: (body as { payload: unknown }).payload,
          },
          201
        );
      }
      if (url.endsWith(`/extract/runs/${jobId}/frames`) && method === "GET") {
        return jsonResponse({
          job_id: jobId,
          kind: "extract",
          state: "succeeded",
          source: "/videos/ep01.mkv",
          out_dir: `/home/user/RoguePlay-Data/extract/ep01/${jobId}`,
          frames: [
            { index: 0, path: `/home/user/RoguePlay-Data/extract/ep01/${jobId}/frames/frame_000001.png`, t_ms: 12_000, mode: "scene" },
            { index: 1, path: `/home/user/RoguePlay-Data/extract/ep01/${jobId}/frames/frame_000002.png`, t_ms: 24_000, mode: "scene" },
            { index: 2, path: `/home/user/RoguePlay-Data/extract/ep01/${jobId}/frames/frame_000003.png`, t_ms: 36_000, mode: "scene" },
          ],
        });
      }
      return jsonResponse({ error: "not found" }, 404);
    });

    render(<Extract />);

    expect(screen.getByTestId("active-mode-line").textContent).toContain("Extractor v0 (SBD + hold dedup)");

    // Probe real #202 response shape.
    fireEvent.change(screen.getByLabelText("Source path"), { target: { value: "/videos/ep01.mkv" } });
    fireEvent.click(screen.getByRole("button", { name: "Probe source" }));
    await waitFor(() => expect(screen.getByTestId("extract-status-line").textContent).toContain("Probed ep01"));
    expect(screen.getByText(/yuv420p10le · bt709 · progressive · 2160 frames/)).toBeTruthy();

    // Scrub to 12s, set start, take snapshot (must send `out`, not `out_dir`, and read `output_path`).
    const slider = screen.getByLabelText("Timeline position");
    fireEvent.change(slider, { target: { value: "12000" } });
    fireEvent.click(screen.getByRole("button", { name: "Set Start [00:00]" }));
    fireEvent.click(screen.getByRole("button", { name: "Snapshot Frame" }));
    await waitFor(() =>
      expect(screen.getByTestId("extract-status-line").textContent).toContain("ep01_snap_12000ms.png")
    );
    const snapCall = calls.find((c) => c.url.endsWith("/extract/snapshot"));
    expect(snapCall?.body).toEqual({
      source: "/videos/ep01.mkv",
      t_ms: 12_000,
      out: DEFAULT_SNAPSHOT_OUT_DIR,
      size: "native",
      vertical: false,
    });

    // Set end to 36s, Smart Extract scene (0.4), 720p, Vertical, GIF FPS 15.
    fireEvent.change(slider, { target: { value: "36000" } });
    fireEvent.click(screen.getByRole("button", { name: "Set End [00:00]" }));
    fireEvent.change(screen.getByLabelText("Smart Extract method"), { target: { value: "scene:0.4" } });
    fireEvent.change(screen.getByLabelText("Output Size"), { target: { value: "720p" } });
    fireEvent.click(screen.getByLabelText("Vertical Output"));
    fireEvent.change(screen.getByLabelText("GIF FPS"), { target: { value: "15" } });

    // Export muted GIF & MP4 (must send `out` and read `output_path`).
    fireEvent.click(screen.getByRole("button", { name: "Export Muted GIF" }));
    await waitFor(() =>
      expect(screen.getByTestId("extract-status-line").textContent).toContain("ep01_12000ms_36000ms.gif")
    );
    const exportCall = calls.find((c) => c.url.endsWith("/extract/export"));
    expect(exportCall?.body).toEqual({
      source: "/videos/ep01.mkv",
      start_ms: 12_000,
      end_ms: 36_000,
      format: "gif",
      fps: 15,
      out: DEFAULT_EXPORT_OUT_DIR,
      size: "720p",
      vertical: true,
    });

    // Enqueue real async extract job (returns 201 queued), then refresh transitions it to succeeded
    // and auto-loads GET /extract/runs/{id}/frames!
    fireEvent.click(screen.getByRole("button", { name: "Extract Range" }));
    await waitFor(() => expect(screen.getByText("queued")).toBeTruthy());

    fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    await waitFor(() => expect(screen.getByLabelText("Select frame 0")).toBeTruthy());
    expect(screen.getByLabelText("Select frame 2")).toBeTruthy();

    // Select subset (frames 0 and 2) and Send to stitcher -> matches Stitch's parseStitchHash!
    fireEvent.click(screen.getByLabelText("Select frame 0"));
    fireEvent.click(screen.getByLabelText("Select frame 2"));
    fireEvent.click(screen.getByRole("button", { name: "Send to stitcher" }));
    expect(window.location.hash).toBe(`#/stitch?inputs=${jobId}:0,2`);
    const parsedForStitch = parseStitchHash(window.location.hash);
    expect(parsedForStitch.extractRun).toEqual({ runId: jobId, frameIds: ["0", "2"] });
  });

  it("shows a clear outdated-control-server error banner instead of fabricating stubs when #202 routes return 404", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      return jsonResponse({ error: "Not Found" }, 404);
    });

    render(<Extract />);
    fireEvent.change(screen.getByLabelText("Source path"), { target: { value: "/episodes/s01e04.mp4" } });
    fireEvent.click(screen.getByRole("button", { name: "Probe source" }));

    await waitFor(() => expect(screen.getByTestId("control-server-error")).toBeTruthy());
    expect(screen.getByText("Control server outdated")).toBeTruthy();
    expect(screen.getByTestId("control-server-error").textContent).toContain("older control server");
    expect(screen.queryByText(/stub/i)).toBeNull();
  });

  it("treats real domain 404 ('source does not exist') as a normal error without blaming the server version", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      if (url.endsWith("/extract/probe")) return jsonResponse({ error: "source does not exist" }, 404);
      return jsonResponse({}, 404);
    });

    render(<Extract />);
    fireEvent.change(screen.getByLabelText("Source path"), { target: { value: "/missing/video.mp4" } });
    fireEvent.click(screen.getByRole("button", { name: "Probe source" }));

    await waitFor(() => expect(screen.getByText("source does not exist")).toBeTruthy());
    expect(screen.queryByTestId("control-server-error")).toBeNull();
  });

  it("cancels a running extract job via real POST /jobs/pipeline/{id}/cancel and handles episode folders", async () => {
    const cancelled: string[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method || "GET";
      if (url.endsWith("/jobs/pipeline") && method === "GET") {
        return jsonResponse({
          jobs: [
            {
              id: "b".repeat(32),
              kind: "extract",
              state: "running",
              created: "2026-11-25T05:00:00Z",
              started: "2026-11-25T05:00:01Z",
              payload: { source: "/episodes/season1", mode: "mpdecimate" },
            },
          ],
        });
      }
      if (url.endsWith(`/jobs/pipeline/${"b".repeat(32)}/cancel`) && method === "POST") {
        cancelled.push("b".repeat(32));
        return jsonResponse({ id: "b".repeat(32), kind: "extract", state: "cancelling" });
      }
      return jsonResponse({}, 404);
    });

    render(<Extract />);
    await waitFor(() => expect(screen.getByText("Running (worker active)")).toBeTruthy());

    fireEvent.click(screen.getByRole("button", { name: "Episode folder" }));
    expect(screen.getByPlaceholderText("/path/to/episode-folder")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(cancelled).toEqual(["b".repeat(32)]));
    expect(screen.getByText("cancelling")).toBeTruthy();
  });

  it("takes progress, status_text, mode_used, frames and real errors from the job result fields", async () => {
    const okId = "c".repeat(32);
    const badId = "d".repeat(32);
    const calls: string[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      calls.push(url);
      if (url.endsWith("/jobs/pipeline") && (init?.method || "GET") === "GET") {
        return jsonResponse({
          jobs: [
            {
              id: okId,
              kind: "extract",
              state: "succeeded",
              created: "2026-11-25T05:00:00Z",
              progress: 1,
              status_text: "Kept 2 frames",
              payload: { source: "/v/ep1.mkv", mode: "v0" },
              result: {
                mode_used: "mpdecimate",
                report_path: "/data/extract/ep1/r/extractor_report.json",
                frames: [
                  { path: "/data/extract/ep1/r/f1.png", t_ms: 100, index: 0 },
                  { path: "/data/extract/ep1/r/f2.png", t_ms: 900, index: 1 },
                ],
              },
            },
            {
              id: badId,
              kind: "extract",
              state: "failed",
              created: "2026-11-25T05:01:00Z",
              progress: 0.3,
              status_text: "Decoding",
              error: "ffmpeg exited 1: moov atom not found",
              payload: { source: "/v/broken.mp4", mode: "interval" },
              result: null,
            },
          ],
        });
      }
      return jsonResponse({}, 404);
    });

    render(<Extract />);
    await waitFor(() => expect(screen.getByText(/100% · Kept 2 frames/)).toBeTruthy());
    // mode_used from result wins over the requested payload mode.
    expect(screen.getByText("mpdecimate")).toBeTruthy();
    expect(screen.getByText(/ffmpeg exited 1: moov atom not found/)).toBeTruthy();
    expect(screen.getByText(/30% · Decoding/)).toBeTruthy();

    fireEvent.click(screen.getAllByRole("button", { name: /View Frames/ })[0]);
    await waitFor(() => expect(screen.getByText("2 frames")).toBeTruthy());
    // Gallery came from job.result.frames; no GET /extract/runs/<id>/frames was needed.
    expect(calls.some((u) => u.includes("/extract/runs/"))).toBe(false);
  });

  it("falls back to GET /extract/runs/<id>/frames when the job has no result (older server)", async () => {
    const id = "e".repeat(32);
    const calls: string[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      calls.push(url);
      if (url.endsWith("/jobs/pipeline") && (init?.method || "GET") === "GET") {
        return jsonResponse({
          jobs: [{ id, kind: "extract", state: "succeeded", created: "2026-11-25T05:00:00Z", payload: { source: "/v/a.mkv", mode: "v0" } }],
        });
      }
      if (url.includes(`/extract/runs/${id}/frames`)) {
        return jsonResponse({
          job_id: id,
          kind: "extract",
          state: "succeeded",
          source: "/v/a.mkv",
          out_dir: "/data/x",
          frames: [{ index: 0, path: "/data/x/f1.png", t_ms: 5, mode: "v0" }],
        });
      }
      return jsonResponse({}, 404);
    });
    render(<Extract />);
    await waitFor(() => expect(screen.getAllByRole("button", { name: /View Frames/ }).length).toBeGreaterThan(0));
    fireEvent.click(screen.getAllByRole("button", { name: /View Frames/ })[0]);
    await waitFor(() => expect(screen.getByText("1 frames")).toBeTruthy());
    expect(calls.some((u) => u.includes(`/extract/runs/${id}/frames`))).toBe(true);
  });

  it("rejects forbidden output roots and builds Stitch hashes for both run frames and standalone snapshots", () => {
    expect(validateOutputDir("~/Downloads/Data/out")).toContain("Downloads/Data");
    expect(validateOutputDir("/home/user/Rogue-Play-Datasets/Outfits/ep1")).toContain("Rogue-Play-Datasets");
    expect(validateOutputDir("/repo/game/art/concepts")).toContain("game/");
    expect(validateOutputDir("/home/user/RoguePlay-Data/extract/ep1")).toBeNull();

    expect(
      buildStitchHash("run99", [
        { id: "0", index: 0, path: "/data/f1.png", t_ms: 0 },
        { id: "3", index: 3, path: "/data/f4.png", t_ms: 300 },
      ])
    ).toBe("#/stitch?inputs=run99:0,3");

    expect(
      buildStitchHash(null, [
        { id: "ep1_snap_1000ms.png", path: "/data/snapshots/ep1_snap_1000ms.png", t_ms: 1000 },
      ])
    ).toBe("#/stitch?inputs=/data/snapshots/ep1_snap_1000ms.png");
  });

  it("mounts #/extract in Dataset & Models navigation inside App", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/health")) return jsonResponse({ ok: true, service: "rogue-play-desk" });
      if (url.includes("/worktrees")) {
        return jsonResponse({
          worktrees: [{ id: "main", path: "/repo", branch: "main", detached: false, is_current: true }],
          read: ["main"],
          write: "main",
        });
      }
      if (url.includes("/tasks")) return jsonResponse({ tasks: [], unread: 0, pending: 0, open: 0 });
      if (url.includes("/media/unreviewed")) return jsonResponse({ total: 0, by_root: {}, truncated: false });
      if (url.includes("/jobs/pipeline")) return jsonResponse({ jobs: [] });
      return jsonResponse({});
    });

    window.location.hash = "#/extract";
    render(<App />);
    const navLink = screen.getByRole("link", { name: "Extract" });
    expect(navLink.getAttribute("href")).toBe("#/extract");
    expect(navLink.getAttribute("aria-current")).toBe("page");
    await waitFor(() => expect(screen.getByRole("heading", { name: /1\. Source & Player Range/ })).toBeTruthy());
  });

  it("keeps Extract state across unmount/remount and reload", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => jsonResponse({ jobs: [] }));
    const first = render(<Extract />);
    fireEvent.change(screen.getByLabelText("Source path"), { target: { value: "/episodes/keep.mkv" } });
    fireEvent.change(screen.getByLabelText("Extraction Mode"), { target: { value: "interval" } });
    first.unmount();

    const second = render(<Extract />);
    expect((screen.getByLabelText("Source path") as HTMLInputElement).value).toBe("/episodes/keep.mkv");
    expect((screen.getByLabelText("Extraction Mode") as HTMLSelectElement).value).toBe("interval");
    second.unmount();

    reloadExtractStateFromStorage();
    render(<Extract />);
    expect((screen.getByLabelText("Source path") as HTMLInputElement).value).toBe("/episodes/keep.mkv");
    expect((screen.getByLabelText("Extraction Mode") as HTMLSelectElement).value).toBe("interval");
  });

  it("still works when sessionStorage throws", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => jsonResponse({ jobs: [] }));
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("denied");
    });
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("denied");
    });
    const first = render(<Extract />);
    fireEvent.change(screen.getByLabelText("Source path"), { target: { value: "/episodes/mem.mkv" } });
    first.unmount();
    render(<Extract />);
    expect((screen.getByLabelText("Source path") as HTMLInputElement).value).toBe("/episodes/mem.mkv");
  });

  function previewFetch(statuses: Record<string, unknown>[]) {
    let i = 0;
    return vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method || "GET";
      if (url.endsWith("/extract/probe")) {
        return jsonResponse({ duration_ms: 60000, fps: 24, width: 1920, height: 1080 });
      }
      if (url.endsWith("/extract/preview") && method === "POST") {
        return jsonResponse({ id: "p1", state: "building", url: null, error: null });
      }
      if (url.endsWith("/extract/preview/p1/status")) {
        return jsonResponse(statuses[Math.min(i++, statuses.length - 1)]);
      }
      return jsonResponse({ jobs: [] });
    });
  }

  it("builds a preview proxy and sets the video src when ready", async () => {
    previewFetch([{ id: "p1", state: "ready", url: "/extract/preview/p1/video.mp4", error: null }]);
    const { container } = render(<Extract />);
    fireEvent.change(screen.getByLabelText("Source path"), { target: { value: "/episodes/a.mkv" } });
    fireEvent.click(screen.getByRole("button", { name: "Probe source" }));
    await waitFor(() => expect(screen.getByText("Building preview…")).toBeTruthy());
    await waitFor(() => expect(container.querySelector("video")).toBeTruthy(), { timeout: 4000 });
    expect(container.querySelector("video")?.getAttribute("src")).toMatch(/\/extract\/preview\/p1\/video\.mp4$/);
    expect(screen.queryByText("Building preview…")).toBeNull();
  });

  it("shows the failure message and falls back when the preview build fails", async () => {
    previewFetch([{ id: "p1", state: "failed", url: null, error: "ffmpeg exploded" }]);
    const { container } = render(<Extract />);
    fireEvent.change(screen.getByLabelText("Source path"), { target: { value: "/episodes/a.mkv" } });
    fireEvent.click(screen.getByRole("button", { name: "Probe source" }));
    await waitFor(() => expect(screen.getByText(/ffmpeg exploded/)).toBeTruthy(), { timeout: 4000 });
    expect(container.querySelector("video")).toBeNull();
    expect(screen.getByRole("button", { name: "Snapshot Frame" })).toBeTruthy();
  });
});
