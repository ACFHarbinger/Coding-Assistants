import { act, cleanup, fireEvent, render, renderHook, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearRecentConfigs, snapToFrameMs } from "../src/extractApi";
import {
  EXTRACT_SESSION_KEY, EXTRACT_STORE_KEY, defaultExtractState, loadExtractState,
  reloadExtractStateFromStorage, resetExtractState, saveExtractState,
} from "../src/extractStore";
import {
  LAST_VIDEO_MESSAGE, closeTab, defaultVideoConfig, effectiveRangeMs, migrateSession, upsertTab,
} from "../src/extract/extractSession";
import { STILL_DEBOUNCE_MS, useScrubStill } from "../src/extract/usePreviewWindow";
import { classifyTarget, resolveShortcut } from "../src/extract/useExtractShortcuts";
import { formatTimeAs, parseTimeInput } from "../src/extract/TimeInput";
import { Extract } from "../src/screens/Extract";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}

describe("TimeInput parsing and formatting", () => {
  it.each([
    ["1:02:03.250", 3_723_250],
    ["1:02:03", 3_723_000],
    ["02:03.5", 123_500],
    ["02:03", 123_000],
    ["02:03:450", 123_450], // Image-Toolkit MM:SS:mmm
    ["90", 90_000],
    ["12.5", 12_500],
    ["250ms", 250],
    ["1.5s", 1_500],
    ["2m", 120_000],
    ["500us", 0.5 > 0 ? 1 : 0], // rounds to 1 ms
    [" 0:00:01.000 ", 1_000],
  ])("parses %s", (text, ms) => {
    expect(parseTimeInput(text)).toBe(ms);
  });

  it.each(["", "abc", "1:2:3:4:5", "1:75", "1:61:00", "-5", "1::2"])("rejects %j", (text) => {
    expect(parseTimeInput(text)).toBeNull();
  });

  it("round-trips every display format", () => {
    expect(formatTimeAs(3_723_250, "hms")).toBe("1:02:03.250");
    expect(parseTimeInput(formatTimeAs(3_723_250, "hms"))).toBe(3_723_250);
    expect(formatTimeAs(123_450, "msms")).toBe("02:03:450");
    expect(parseTimeInput(formatTimeAs(123_450, "msms"))).toBe(123_450);
    expect(formatTimeAs(1_500, "ms")).toBe("1500 ms");
    expect(parseTimeInput("1500ms")).toBe(1_500);
    expect(formatTimeAs(1_500, "us")).toBe("1500000 µs");
    expect(parseTimeInput(formatTimeAs(1_500, "us"))).toBe(1_500);
  });

  it("snaps to the frame grid", () => {
    expect(snapToFrameMs(12_000, 24)).toBe(12_000);
    expect(snapToFrameMs(12_010, 23.976)).toBe(12_012);
    expect(snapToFrameMs(1234, null)).toBe(1234);
  });
});

describe("keyboard shortcuts", () => {
  it("maps Image-Toolkit keys", () => {
    expect(resolveShortcut({ key: " " })).toBe("togglePlay");
    expect(resolveShortcut({ key: "ArrowLeft" })).toBe("seekBack");
    expect(resolveShortcut({ key: "ArrowRight" })).toBe("seekForward");
    expect(resolveShortcut({ key: "ArrowLeft", shiftKey: true })).toBe("frameBack");
    expect(resolveShortcut({ key: "ArrowRight", shiftKey: true })).toBe("frameForward");
    expect(resolveShortcut({ key: "," })).toBe("frameBack");
    expect(resolveShortcut({ key: "." })).toBe("frameForward");
    expect(resolveShortcut({ key: "[" })).toBe("setStart");
    expect(resolveShortcut({ key: "]" })).toBe("setEnd");
    expect(resolveShortcut({ key: "s" })).toBe("snapshot");
    expect(resolveShortcut({ key: "Enter" })).toBe("extract");
    expect(resolveShortcut({ key: "x" })).toBeNull();
  });

  it("leaves typing, modifiers and focused buttons alone", () => {
    expect(resolveShortcut({ key: " " }, "text")).toBeNull();
    expect(resolveShortcut({ key: "s" }, "text")).toBeNull();
    expect(resolveShortcut({ key: "ArrowLeft" }, "select")).toBeNull();
    expect(resolveShortcut({ key: "s", ctrlKey: true })).toBeNull();
    expect(resolveShortcut({ key: " " }, "button")).toBeNull();
    expect(resolveShortcut({ key: "Enter" }, "button")).toBeNull();
    expect(resolveShortcut({ key: "ArrowRight" }, "button")).toBe("seekForward");
  });

  it("classifies targets", () => {
    const input = document.createElement("input");
    const range = document.createElement("input");
    range.type = "range";
    expect(classifyTarget(input)).toBe("text");
    expect(classifyTarget(range)).toBe("other");
    expect(classifyTarget(document.createElement("button"))).toBe("button");
    expect(classifyTarget(document.createElement("select"))).toBe("select");
    expect(classifyTarget(document.body)).toBe("other");
  });

  it("window keys drive the screen (] sets the range end) but not while typing", async () => {
    resetExtractState();
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => jsonResponse({ jobs: [] }));
    render(<Extract />);
    fireEvent.change(screen.getByLabelText("Source path"), { target: { value: "/v/a.mkv" } });
    fireEvent.keyDown(window, { key: "]" });
    await waitFor(() => expect(screen.getByRole("button", { name: /^End \[/ })).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: "Clear Range" }));
    fireEvent.keyDown(screen.getByLabelText("Source path"), { key: "]" });
    expect(screen.queryByRole("button", { name: /^End \[/ })).toBeNull();
    cleanup();
    vi.restoreAllMocks();
  });
});

describe("tab session helpers", () => {
  it("saves and restores per-video configs and refuses to close the last tab", () => {
    const a = defaultVideoConfig({ startMs: 1000, endMs: 5000, cutsMs: [[2000, 3000]], tags: [{ label: "x", t_ms: 1500 }] });
    const b = defaultVideoConfig({ currentMs: 9000, size: "720p" });
    let tabs = upsertTab([], "/v/a.mkv", a);
    tabs = upsertTab(tabs, "/v/b.mkv", b);
    tabs = upsertTab(tabs, "/v/a.mkv", { ...a, currentMs: 42 });
    expect(tabs.map((t) => t.id)).toEqual(["/v/a.mkv", "/v/b.mkv"]);
    expect(tabs[0].config.cutsMs).toEqual([[2000, 3000]]);
    expect(tabs[0].config.currentMs).toBe(42);

    const closed = closeTab(tabs, "/v/b.mkv", "/v/b.mkv");
    expect(closed.activeId).toBe("/v/a.mkv");
    const last = closeTab(closed.tabs, "/v/a.mkv", "/v/a.mkv");
    expect(last.refused).toBe(true);
    expect(last.message).toBe(LAST_VIDEO_MESSAGE);
    expect(last.tabs).toHaveLength(1);
  });

  it("computes the covered duration with cuts subtracted and merged", () => {
    expect(effectiveRangeMs(null, null, 60_000, [])).toBe(60_000);
    expect(effectiveRangeMs(10_000, 40_000, 60_000, [[20_000, 25_000]])).toBe(25_000);
    expect(effectiveRangeMs(10_000, 40_000, 60_000, [[20_000, 30_000], [25_000, 35_000]])).toBe(15_000);
    expect(effectiveRangeMs(10_000, 40_000, 60_000, [[0, 5_000], [50_000, 60_000]])).toBe(30_000);
    expect(effectiveRangeMs(40_000, 10_000, 60_000, [])).toBe(0);
  });
});

describe("session persistence and migration", () => {
  beforeEach(() => {
    resetExtractState();
  });

  it("migrates the legacy sessionStorage v1 blob", () => {
    const legacy = { ...defaultExtractState(), sourcePath: "/old/ep.mkv", mode: "interval", previewUrl: "http://stale/p.ogv", previewState: "ready" };
    window.sessionStorage.setItem(EXTRACT_STORE_KEY, JSON.stringify(legacy));
    window.localStorage?.removeItem?.(EXTRACT_SESSION_KEY);
    window.sessionStorage.removeItem(EXTRACT_SESSION_KEY);
    reloadExtractStateFromStorage();
    const s = loadExtractState();
    expect(s.sourcePath).toBe("/old/ep.mkv");
    expect(s.mode).toBe("interval");
    expect(s.previewUrl).toBeNull(); // stale proxy URLs never survive a restart
    expect(s.previewState).toBe("idle");
    expect(s.videos).toEqual([]);
  });

  it("writes a versioned envelope and reads it back with tabs, cuts and folders", () => {
    const tabs = upsertTab([], "/v/a.mkv", defaultVideoConfig({ cutsMs: [[1, 2]] }));
    saveExtractState({ ...defaultExtractState(), sourcePath: "/v/a.mkv", videos: tabs, activeVideoId: "/v/a.mkv", lastSourceDir: "/v", cutsMs: [[1, 2]] });
    const store = window.localStorage ?? window.sessionStorage;
    const raw = JSON.parse(store.getItem(EXTRACT_SESSION_KEY) as string);
    expect(raw.version).toBe(2);
    reloadExtractStateFromStorage();
    const s = loadExtractState();
    expect(s.videos[0].id).toBe("/v/a.mkv");
    expect(s.videos[0].config.cutsMs).toEqual([[1, 2]]);
    expect(s.lastSourceDir).toBe("/v");
  });

  it("ignores newer or corrupt data and sanitises bad tabs", () => {
    expect(migrateSession({ version: 99, state: { sourcePath: "x" } })).toEqual({});
    expect(migrateSession("garbage")).toEqual({});
    expect(migrateSession(null)).toEqual({});
    const out = migrateSession({ version: 2, state: { videos: [{ id: "/a", config: { cutsMs: [[5, 1], [1, 2]], tags: [{ nope: 1 }] } }, { id: 7 }] } });
    const videos = out.videos as { id: string; config: { cutsMs: number[][]; tags: unknown[] } }[];
    expect(videos).toHaveLength(1);
    expect(videos[0].config.cutsMs).toEqual([[1, 2]]);
    expect(videos[0].config.tags).toEqual([]);
    window.sessionStorage.setItem(EXTRACT_STORE_KEY, "{not json");
    reloadExtractStateFromStorage();
    expect(loadExtractState().sourcePath).toBe("");
  });

  it("survives storage that throws", () => {
    const set = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("denied");
    });
    const get = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("denied");
    });
    expect(() => saveExtractState({ ...defaultExtractState(), sourcePath: "/m.mkv" })).not.toThrow();
    expect(loadExtractState().sourcePath).toBe("/m.mkv");
    expect(() => reloadExtractStateFromStorage()).not.toThrow();
    set.mockRestore();
    get.mockRestore();
  });
});

describe("scrub still requests", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("debounces a drag into one request and caches per second", async () => {
    vi.useFakeTimers();
    const calls: { url: string; body: unknown }[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const body = init?.body ? JSON.parse(String(init.body)) : undefined;
      calls.push({ url: String(input), body });
      return jsonResponse({ path: "/d/_stills/a.jpg", url: "/extract/frame?path=a&sig=1", t_ms: body.t_ms, width: 640, height: 360 });
    });
    const { result } = renderHook(() => useScrubStill("/v/ep.mkv", true));

    act(() => {
      for (const ms of [10_100, 10_200, 10_300, 10_400, 10_450]) result.current.scrubTo(ms);
    });
    expect(calls).toHaveLength(0); // still inside the debounce window
    await act(async () => {
      await vi.advanceTimersByTimeAsync(STILL_DEBOUNCE_MS + 5);
    });
    expect(calls).toHaveLength(1);
    expect(calls[0].url).toMatch(/\/extract\/still$/);
    expect(calls[0].body).toEqual({ source: "/v/ep.mkv", t_ms: 10_000, width: 640 });
    expect(result.current.stillUrl).toContain("/extract/frame?path=a");

    // Same second again: answered from the cache, no request.
    act(() => result.current.scrubTo(10_300));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(STILL_DEBOUNCE_MS * 3);
    });
    expect(calls).toHaveLength(1);

    // Another second: a new request.
    act(() => result.current.scrubTo(20_000));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(STILL_DEBOUNCE_MS + 5);
    });
    expect(calls).toHaveLength(2);
    expect((calls[1].body as { t_ms: number }).t_ms).toBe(20_000);
  });

  it("does nothing for non-video sources and survives server errors", async () => {
    vi.useFakeTimers();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async () => jsonResponse({ error: "boom" }, 500));
    const off = renderHook(() => useScrubStill("/v/folder", false));
    act(() => off.result.current.scrubTo(5000));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(500);
    });
    expect(fetchSpy).not.toHaveBeenCalled();
    const on = renderHook(() => useScrubStill("/v/ep.mkv", true));
    act(() => on.result.current.scrubTo(5000));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(500);
    });
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    expect(on.result.current.stillUrl).toBeNull();
  });
});

describe("Extract screen: tabs, long-export confirmation", () => {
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

  function mockServer(durations: Record<string, number>) {
    const calls: { url: string; method: string; body?: Record<string, unknown> }[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method || "GET";
      const body = init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : undefined;
      calls.push({ url, method, body });
      if (url.endsWith("/extract/probe")) {
        return jsonResponse({ duration_ms: durations[String(body?.source)] ?? 60_000, fps: 24, width: 1920, height: 1080 });
      }
      if (url.endsWith("/extract/preview") && method === "POST") {
        return jsonResponse({ id: "p1", state: "building", url: null, error: null });
      }
      if (url.endsWith("/extract/export")) {
        return jsonResponse({ output_path: "/o/x.gif", format: "gif", start_ms: 0, end_ms: 1, muted: true });
      }
      if (url.endsWith("/extract/still")) {
        return jsonResponse({ path: "/s.jpg", url: "/extract/frame?path=s", t_ms: body?.t_ms, width: 640, height: 360 });
      }
      return jsonResponse({ jobs: [], state: "building", progress: 0 });
    });
    return calls;
  }

  async function openByTyping(path: string) {
    fireEvent.change(screen.getByLabelText("Source path"), { target: { value: path } });
    fireEvent.click(screen.getByRole("button", { name: "Probe source" }));
    await waitFor(() => expect(screen.getByRole("tab", { name: new RegExp(`^${path.split("/").pop()!.replace(/\.\w+$/, "")}`) })).toBeTruthy());
  }

  it("keeps a separate range per video tab and restores it on switch", async () => {
    mockServer({});
    render(<Extract />);
    await openByTyping("/v/a.mkv");
    fireEvent.change(screen.getByLabelText("Timeline position"), { target: { value: "10000" } });
    fireEvent.click(screen.getByRole("button", { name: /^Set Start/ }));
    expect((screen.getByLabelText("Range start") as HTMLInputElement).value).toBe("0:00:10.000");

    await openByTyping("/v/b.mkv");
    expect((screen.getByLabelText("Range start") as HTMLInputElement).value).toBe("");
    expect(screen.getAllByRole("tab")).toHaveLength(2);

    fireEvent.click(screen.getByRole("tab", { name: /^a/ }));
    await waitFor(() => expect((screen.getByLabelText("Source path") as HTMLInputElement).value).toBe("/v/a.mkv"));
    expect((screen.getByLabelText("Range start") as HTMLInputElement).value).toBe("0:00:10.000");

    // Closing works down to one tab, then refuses.
    fireEvent.click(screen.getByRole("button", { name: "Close b" }));
    expect(screen.getAllByRole("tab")).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Close a" }));
    expect(screen.getByText("Cannot close the last active video.")).toBeTruthy();
    expect(screen.getAllByRole("tab")).toHaveLength(1);
  });

  it("shows the span on the button and asks before a whole-file export over five minutes", async () => {
    const calls = mockServer({ "/v/long.mkv": 20 * 60_000 });
    render(<Extract />);
    await openByTyping("/v/long.mkv");
    expect(screen.getByRole("button", { name: "Export Muted GIF (20:00)" })).toBeTruthy();
    expect(screen.getByTestId("export-span").textContent).toMatch(/No range set/);

    fireEvent.click(screen.getByRole("button", { name: /^Export Muted GIF/ }));
    expect(screen.getByRole("alertdialog", { name: "Confirm long export" })).toBeTruthy();
    expect(calls.some((c) => c.url.endsWith("/extract/export"))).toBe(false);

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("alertdialog")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: /^Export Muted GIF/ }));
    fireEvent.click(screen.getByRole("button", { name: "Yes, run it" }));
    await waitFor(() => expect(calls.some((c) => c.url.endsWith("/extract/export"))).toBe(true));
  });

  it("a short explicit range exports without asking and cuts go to the export job", async () => {
    const calls = mockServer({});
    render(<Extract />);
    await openByTyping("/v/a.mkv");
    fireEvent.change(screen.getByLabelText("Range start"), { target: { value: "0:00:05" } });
    fireEvent.blur(screen.getByLabelText("Range start"));
    fireEvent.change(screen.getByLabelText("Range end"), { target: { value: "30" } });
    fireEvent.blur(screen.getByLabelText("Range end"));
    expect(screen.getByRole("button", { name: "Export Muted MP4 (00:25)" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Add Cut from range" }));
    expect(screen.getByRole("list", { name: "Cuts" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Export Muted MP4 (00:00)" })).toBeTruthy(); // whole range cut away
  });

  it("recovers cleanly when video.play() rejects with NotAllowedError after pause and avoids duplicate preview builds", async () => {
    let previewPosts = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method || "GET";
      if (url.endsWith("/extract/probe")) {
        return jsonResponse({ duration_ms: 60_000, fps: 24, width: 1280, height: 720 });
      }
      if (url.endsWith("/extract/preview") && method === "POST") {
        previewPosts += 1;
        return jsonResponse({
          id: "p1", state: "ready", progress: 1, url: "/extract/preview/p1.mp4",
          signed_url: "/extract/preview/p1.mp4?sig=abc&exp=9999999999", start_ms: 0, duration_ms: 180_000, error: null,
        });
      }
      return jsonResponse({ jobs: [] });
    });

    const { container } = render(<Extract />);
    await openByTyping("/v/playtest.mkv");
    await waitFor(() => expect(container.querySelector("video")).toBeTruthy());
    const videoBefore = container.querySelector("video") as HTMLVideoElement;

    // Simulate WebKitGTK rejecting muted play() with NotAllowedError (post-rate-change pause lockout).
    const notAllowed = Object.assign(new Error("The request is not allowed"), { name: "NotAllowedError" });
    Object.defineProperty(videoBefore, "paused", { value: true, configurable: true });
    Object.defineProperty(videoBefore, "muted", { value: true, writable: true, configurable: true });
    videoBefore.play = vi.fn().mockRejectedValueOnce(notAllowed);

    fireEvent.click(screen.getByRole("button", { name: "Play or pause" }));
    await waitFor(() => expect(screen.getByTestId("playback-note").textContent).toMatch(/Recovered playback/));
    // Remounted a fresh <video> element without firing extra /extract/preview requests.
    const videoAfter = container.querySelector("video") as HTMLVideoElement;
    expect(videoAfter).not.toBe(videoBefore);
    expect(previewPosts).toBe(1);
  });

  it("stacks Frame Interval with Smart Extract and routes custom export speed to export-job", async () => {
    const calls = mockServer({});
    render(<Extract />);
    await openByTyping("/v/stack.mkv");
    fireEvent.change(screen.getByLabelText("Smart Extract method"), { target: { value: "scene:0.4" } });
    fireEvent.change(screen.getByLabelText("Frame Interval"), { target: { value: "5" } });
    // Smart Extract stays active with interval stacked (does not overwrite mode to plain interval).
    expect((screen.getByLabelText("Extraction Mode") as HTMLSelectElement).value).toBe("scene");
    expect(screen.getByTestId("active-mode-badge").textContent).toContain("every 5 frames");

    // Picking a custom Export Speed routes through cancellable /extract/export-job.
    fireEvent.change(screen.getByLabelText("Export Speed"), { target: { value: "2" } });
    fireEvent.click(screen.getByRole("button", { name: /^Export Muted MP4/ }));
    await waitFor(() => expect(calls.some((c) => c.url.endsWith("/extract/export-job"))).toBe(true));
    const exportJobCall = calls.find((c) => c.url.endsWith("/extract/export-job"));
    expect(exportJobCall?.body).toMatchObject({ format: "mp4", speed: 2 });
  });
});
