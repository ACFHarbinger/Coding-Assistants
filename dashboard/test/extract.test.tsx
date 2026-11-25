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
});
