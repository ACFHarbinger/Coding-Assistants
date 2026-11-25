import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../src/App";
import { buildStitchHash, clearRecentConfigs, validateOutputDir } from "../src/extractApi";
import { Extract } from "../src/screens/Extract";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

describe("Extract screen (#200)", () => {
  beforeEach(() => {
    clearRecentConfigs();
    window.location.hash = "#/extract";
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.location.hash = "#/";
  });

  it("wires live contract routes for probe, range, snapshot, export, extract queue, gallery and Send to stitcher", async () => {
    const calls: { url: string; method: string; body?: unknown }[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method || "GET";
      const body = init?.body ? JSON.parse(String(init.body)) : undefined;
      calls.push({ url, method, body });

      if (url.endsWith("/jobs/pipeline") && method === "GET") {
        return jsonResponse({ jobs: [] });
      }
      if (url.endsWith("/extract/probe") && method === "POST") {
        return jsonResponse({ duration_ms: 90_000, fps: 23.976, width: 1920, height: 1080, stream_info: "h264 10-bit" });
      }
      if (url.endsWith("/extract/snapshot") && method === "POST") {
        return jsonResponse({ path: "/data/extract/ep01/ep01_snap_12000ms.png", t_ms: 12_000 });
      }
      if (url.endsWith("/extract/export") && method === "POST") {
        const req = body as { format: string; start_ms: number; end_ms: number };
        return jsonResponse({
          path: `/data/extract/ep01/ep01_${req.start_ms}ms_${req.end_ms}ms.${req.format}`,
          format: req.format,
          start_ms: req.start_ms,
          end_ms: req.end_ms,
          muted: true,
        });
      }
      if (url.endsWith("/jobs/pipeline") && method === "POST") {
        return jsonResponse({
          id: "run42",
          kind: "extract",
          state: "succeeded",
          progress: 1,
          status_text: "Extracted 2 kept frames",
          payload: (body as { payload: unknown }).payload,
          result: { mode_used: "scene", report_path: "/data/extract/ep01/extractor_report.json" },
        });
      }
      if (url.endsWith("/extract/runs/run42/frames") && method === "GET") {
        return jsonResponse({
          frames: [
            { id: "f0001", path: "/data/extract/ep01/f0001.png", t_ms: 12_000 },
            { id: "f0002", path: "/data/extract/ep01/f0002.png", t_ms: 36_000 },
          ],
        });
      }
      return jsonResponse({}, 404);
    });

    render(<Extract />);

    // Default mode is Extractor v0 and active mode is shown clearly.
    expect(screen.getByTestId("active-mode-line").textContent).toContain("Extractor v0 (SBD + hold dedup)");

    // Pick video path and probe it.
    fireEvent.change(screen.getByLabelText("Source path"), { target: { value: "/videos/ep01.mkv" } });
    fireEvent.click(screen.getByRole("button", { name: "Probe source" }));
    await waitFor(() => expect(screen.getByTestId("extract-status-line").textContent).toContain("Probed ep01"));

    // Scrub and set Start (12s) and End (36s).
    const slider = screen.getByLabelText("Timeline position");
    fireEvent.change(slider, { target: { value: "12000" } });
    fireEvent.click(screen.getByRole("button", { name: "Set Start [00:00]" }));
    expect(screen.getByRole("button", { name: "Start [00:12]" })).toBeTruthy();

    // Snapshot Frame at 12s.
    fireEvent.click(screen.getByRole("button", { name: "Snapshot Frame" }));
    await waitFor(() =>
      expect(screen.getByTestId("extract-status-line").textContent).toContain("ep01_snap_12000ms.png")
    );

    fireEvent.change(slider, { target: { value: "36000" } });
    fireEvent.click(screen.getByRole("button", { name: "Set End [00:00]" }));
    expect(screen.getByRole("button", { name: "End [00:36]" })).toBeTruthy();

    // Configure Smart Extract scene (0.4), 720p, Vertical Output, GIF FPS 15.
    fireEvent.change(screen.getByLabelText("Smart Extract method"), { target: { value: "scene:0.4" } });
    expect(screen.getByTestId("active-mode-line").textContent).toContain("Smart Extract — scene threshold 0.4");
    fireEvent.change(screen.getByLabelText("Output Size"), { target: { value: "720p" } });
    fireEvent.click(screen.getByLabelText("Vertical Output"));
    fireEvent.change(screen.getByLabelText("GIF FPS"), { target: { value: "15" } });

    // Export muted GIF and MP4 range.
    fireEvent.click(screen.getByRole("button", { name: "Export Muted GIF" }));
    await waitFor(() =>
      expect(screen.getByTestId("extract-status-line").textContent).toContain("ep01_12000ms_36000ms.gif")
    );
    fireEvent.click(screen.getByRole("button", { name: "Export Muted MP4" }));
    await waitFor(() =>
      expect(screen.getByTestId("extract-status-line").textContent).toContain("ep01_12000ms_36000ms.mp4")
    );

    // Enqueue Extract Range and verify contract payload.
    fireEvent.click(screen.getByRole("button", { name: "Extract Range" }));
    await waitFor(() => expect(screen.getByLabelText("Select frame f0001")).toBeTruthy());

    const jobCall = calls.find((c) => c.url.endsWith("/jobs/pipeline") && c.method === "POST");
    expect(jobCall?.body).toEqual({
      kind: "extract",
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
    });

    // Recent config saved and selectable.
    expect(screen.getByLabelText("Recent extraction configs")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Load Config" })).not.toHaveProperty("disabled", true);

    // Select both kept frames and Send to stitcher -> #/stitch?inputs=run42:f0001,f0002.
    fireEvent.click(screen.getByRole("button", { name: "Select All" }));
    fireEvent.click(screen.getByRole("button", { name: "Send to stitcher" }));
    expect(window.location.hash).toBe("#/stitch?inputs=run42:f0001,f0002");
  });

  it("falls back cleanly to contract stubs when #202 routes return 404, supports Frame Interval & recent reload", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => jsonResponse({ error: "not found" }, 404));

    render(<Extract />);
    fireEvent.change(screen.getByLabelText("Source path"), { target: { value: "/episodes/s01e04.mp4" } });
    fireEvent.change(screen.getByLabelText("Frame Interval"), { target: { value: "12" } });
    expect(screen.getByTestId("active-mode-line").textContent).toContain("Frame Interval (every 12 frames)");

    fireEvent.click(screen.getByRole("button", { name: "Extract Range" }));
    await waitFor(() => expect(screen.getByText("Contract stub active")).toBeTruthy());
    await waitFor(() => expect(screen.getByLabelText("Select frame f0001")).toBeTruthy());

    // Change settings, then Load Config restores Frame Interval 12.
    fireEvent.change(screen.getByLabelText("Extraction Mode"), { target: { value: "mpdecimate" } });
    expect(screen.getByTestId("active-mode-line").textContent).toContain("mpdecimate");
    fireEvent.click(screen.getByRole("button", { name: "Load Config" }));
    expect(screen.getByTestId("active-mode-line").textContent).toContain("Frame Interval (every 12 frames)");
  });

  it("rejects forbidden output roots per contract and builds exact stitch hashes", () => {
    expect(validateOutputDir("~/Downloads/Data/out")).toContain("Downloads/Data");
    expect(validateOutputDir("/home/user/Rogue-Play-Datasets/Outfits/ep1")).toContain("Outfits");
    expect(validateOutputDir("/repo/game/art/concepts")).toContain("game/");
    expect(validateOutputDir("/home/user/RoguePlay-Data/extract/ep1")).toBeNull();
    expect(buildStitchHash("run99", ["f0001", "f0003"])).toBe("#/stitch?inputs=run99:f0001,f0003");
  });

  it("cancels a running extract job in the queue and switches to episode folder mode", async () => {
    const cancelled: string[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method || "GET";
      if (url.endsWith("/jobs/pipeline") && method === "GET") {
        return jsonResponse({
          jobs: [
            {
              id: "run-active-1",
              kind: "extract",
              state: "running",
              progress: 0.45,
              status_text: "Decoding frame 45/100",
              payload: { source: "/episodes/season1", mode: "mpdecimate" },
            },
          ],
        });
      }
      if (url.endsWith("/jobs/pipeline/run-active-1/cancel") && method === "POST") {
        cancelled.push("run-active-1");
        return jsonResponse({ ok: true });
      }
      return jsonResponse({}, 404);
    });

    render(<Extract />);
    await waitFor(() => expect(screen.getByText(/45% · Decoding frame 45\/100/)).toBeTruthy());

    fireEvent.click(screen.getByRole("button", { name: "Episode folder" }));
    expect(screen.getByPlaceholderText("/path/to/episode-folder")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(cancelled).toEqual(["run-active-1"]));
    expect(screen.getByText("cancelled")).toBeTruthy();
  });

  it("registers #/extract in Dataset & Models navigation inside App", async () => {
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
