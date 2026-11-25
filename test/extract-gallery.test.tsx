import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Gallery from "../src/extract/Gallery";
import Queue from "../src/extract/Queue";
import Recents from "../src/extract/Recents";
import { applyClick, filterFrames, sortFrames } from "../src/extract/galleryActions";
import { buildRecentLabel, clearRecents, deleteRecent, loadRecents, recordRecent } from "../src/extract/recentsStore";
import type { ExtractJobParams, ExtractQueueJob, ExtractedFrame } from "../src/extractApi";
import { thumbSrc } from "../src/extractGalleryApi";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const frames: ExtractedFrame[] = [0, 1, 2, 3].map((i) => ({
  id: String(i),
  path: `/data/extract/run/frame_${i}.png`,
  t_ms: i * 1000,
  url: `/extract/frame?path=/data/extract/run/frame_${i}.png&sig=x&exp=9`,
}));

function Harness(props: {
  onSeek?: (t: number) => void;
  onRemoved?: (p: string[]) => void;
  initial?: ExtractedFrame[];
}) {
  const [list, setList] = useState(props.initial ?? frames);
  const [sel, setSel] = useState<string[]>([]);
  return (
    <Gallery
      galleryFrames={list}
      selectedFrameIds={sel}
      selectedFrames={list.filter((f) => sel.includes(f.id))}
      activeRunId="run1"
      activeRunMode="v0"
      stitchHref="#/stitch"
      onSelectionChange={setSel}
      onToggle={(id) => setSel((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]))}
      onSendToStitcher={() => undefined}
      onSeek={props.onSeek}
      onFramesRemoved={(paths) => {
        props.onRemoved?.(paths);
        setList((p) => p.filter((f) => !paths.includes(f.path)));
      }}
    />
  );
}

beforeEach(() => {
  const store = new Map<string, string>();
  vi.stubGlobal("localStorage", {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => void store.set(k, String(v)),
    removeItem: (k: string) => void store.delete(k),
    clear: () => store.clear(),
  });
  clearRecents();
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("gallery helpers", () => {
  const order = ["a", "b", "c", "d"];
  it("shift extends from the anchor, plain toggles", () => {
    expect(applyClick(order, [], null, "b", {}).selected).toEqual(["b"]);
    expect(applyClick(order, ["b"], "b", "d", { shift: true }).selected).toEqual(["b", "c", "d"]);
    expect(applyClick(order, ["b"], "b", "b", {}).selected).toEqual([]);
  });
  it("filters with exclusion and sorts by time/name", () => {
    expect(filterFrames(frames, "frame_1").map((f) => f.id)).toEqual(["1"]);
    expect(filterFrames(frames, "frame -frame_1").length).toBe(3);
    expect(sortFrames(frames, "time", true).map((f) => f.id)).toEqual(["3", "2", "1", "0"]);
    expect(sortFrames(frames, "name", false)[0].id).toBe("0");
  });
  it("derives a thumbnail url from the full url", () => {
    expect(thumbSrc({ ...frames[0] })).toMatch(/&w=240$/);
    expect(thumbSrc({ ...frames[0], thumb_url: "/t?w=1" })).toMatch(/\/t\?w=1$/);
  });
});

describe("Gallery", () => {
  it("renders real thumbnails (lazy) instead of grey tiles", () => {
    render(<Harness />);
    const img = screen.getByAltText(/Frame 1 at/) as HTMLImageElement;
    expect(img.getAttribute("src")).toContain("/extract/frame?path=");
    expect(img.getAttribute("src")).toContain("w=240");
    expect(img.getAttribute("loading")).toBe("lazy");
  });

  it("selects with click, shift range, invert, all and none", () => {
    render(<Harness />);
    fireEvent.click(screen.getByLabelText("Select frame 0"));
    fireEvent.click(screen.getByLabelText("Select frame 2"), { shiftKey: true });
    expect(screen.getByText(/of 4 selected/).textContent).toContain("3");
    fireEvent.click(screen.getByRole("button", { name: "Invert Selection" }));
    expect((screen.getByLabelText("Select frame 3") as HTMLInputElement).checked).toBe(true);
    expect((screen.getByLabelText("Select frame 0") as HTMLInputElement).checked).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Select All" }));
    expect((screen.getByLabelText("Select frame 1") as HTMLInputElement).checked).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Clear Selection" }));
    expect((screen.getByLabelText("Select frame 1") as HTMLInputElement).checked).toBe(false);
  });

  it("selects all with Ctrl+A from the keyboard", () => {
    render(<Harness />);
    fireEvent.keyDown(screen.getByRole("group", { name: "Frame gallery" }), { key: "a", ctrlKey: true });
    expect((screen.getByLabelText("Select frame 3") as HTMLInputElement).checked).toBe(true);
  });

  it("opens the lightbox on double click, navigates with arrows, seeks and closes", () => {
    const onSeek = vi.fn();
    render(<Harness onSeek={onSeek} />);
    fireEvent.doubleClick(screen.getByAltText(/Frame 1 at/));
    expect(screen.getByTestId("lightbox")).toBeTruthy();
    expect(screen.getByTestId("lightbox-title").textContent).toBe("frame_1.png");
    expect(screen.getByTestId("lightbox-time").textContent).toContain("1000 ms");
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(screen.getByTestId("lightbox-title").textContent).toBe("frame_2.png");
    fireEvent.keyDown(window, { key: "ArrowLeft" });
    fireEvent.keyDown(window, { key: "ArrowLeft" });
    expect(screen.getByTestId("lightbox-title").textContent).toBe("frame_0.png");
    fireEvent.keyDown(window, { key: "ArrowLeft" });
    expect(screen.getByTestId("lightbox-pos").textContent).toBe("4 / 4");
    fireEvent.keyDown(window, { key: "+" });
    expect(screen.getByTestId("lightbox-zoom").textContent).not.toBe("Fit");
    fireEvent.click(screen.getByRole("button", { name: "Jump to source time" }));
    expect(onSeek).toHaveBeenCalledWith(3000);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByTestId("lightbox")).toBeNull();
  });

  it("deletes the selection through POST /extract/delete after confirming", async () => {
    const calls: { url: string; body: string }[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      calls.push({ url: String(input), body: String(init?.body ?? "") });
      return json({ moved: [{ path: frames[1].path, trash_path: "/t/x" }], skipped: [{ path: frames[2].path, reason: "missing" }], trash_dir: "/data/extract/_trash/20260101" });
    });
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
    const removed = vi.fn();
    render(<Harness onRemoved={removed} />);
    fireEvent.click(screen.getByLabelText("Select frame 1"));
    fireEvent.click(screen.getByLabelText("Select frame 2"));
    fireEvent.click(screen.getByRole("button", { name: "Delete Selected" }));
    expect(confirm.mock.calls[0][0]).toMatch(/trash/);
    await waitFor(() => expect(removed).toHaveBeenCalledWith([frames[1].path]));
    expect(calls[0].url).toContain("/extract/delete");
    expect(JSON.parse(calls[0].body)).toEqual({ paths: [frames[1].path, frames[2].path] });
    expect(screen.getByRole("status").textContent).toMatch(/_trash\/20260101.*Skipped 1/);
    expect(screen.queryByLabelText("Select frame 1")).toBeNull();
  });

  it("does nothing when the confirmation is declined", () => {
    const f = vi.spyOn(globalThis, "fetch").mockResolvedValue(json({}));
    vi.spyOn(window, "confirm").mockReturnValue(false);
    render(<Harness />);
    fireEvent.click(screen.getByLabelText("Select frame 0"));
    fireEvent.click(screen.getByRole("button", { name: "Delete Selected" }));
    expect(f).not.toHaveBeenCalled();
  });

  it("fills a missing url from GET /extract/outputs of the folder", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      expect(String(input)).toContain("/extract/outputs?dir=");
      return json({ dir: "/data/snaps", items: [{ name: "s.png", path: "/data/snaps/s.png", url: "/extract/frame?path=/data/snaps/s.png&sig=1&exp=2", thumb_url: "/extract/frame?path=/data/snaps/s.png&w=240&sig=1&exp=2", size: 10, kind: "image" }] });
    });
    render(<Harness initial={[{ id: "s.png", path: "/data/snaps/s.png", t_ms: 5 }]} />);
    await waitFor(() => expect(screen.getByAltText(/Frame s.png at/).getAttribute("src")).toContain("w=240"));
  });
});

const job = (over: Partial<ExtractQueueJob>): ExtractQueueJob => ({
  id: "j1", kind: "extract", state: "queued", created: "", progress: null, status_text: "Queued", payload: { source: "/v/ep.mkv", mode: "v0" }, ...over,
});
const params: ExtractJobParams = {
  source: "/v/ep.mkv", out_dir: null, range: { start_ms: 1000, end_ms: 61000 }, mode: "interval", interval: 5, scene_threshold: 0.2,
  size: "720p", vertical: false, bit_depth: 8, max_frames: null, content_tier: "T1", catalog: false,
};

describe("Queue", () => {
  const base = { hasActiveJobs: false, onRefresh: vi.fn(), onViewFrames: vi.fn(), onCancel: vi.fn() };

  it("shows running progress, retries a failed job with its real error and removes finished", () => {
    const onSubmit = vi.fn();
    const onLoad = vi.fn();
    render(
      <Queue
        {...base}
        onSubmitParams={onSubmit}
        onLoadConfig={onLoad}
        queueJobs={[
          job({ id: "run", state: "running", progress: 0.4, status_text: "Decoding" }),
          job({ id: "bad", state: "failed", progress: 0.1, status_text: "Failed", error: "ffmpeg exited 1: moov atom not found", payload: params }),
        ]}
      />
    );
    expect(screen.getByText(/40% · Decoding/)).toBeTruthy();
    expect(screen.getByText(/moov atom not found/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Retry bad" }));
    expect(onSubmit).toHaveBeenCalledWith(params, "video", 12);
    fireEvent.click(screen.getByRole("button", { name: "Load config of bad" }));
    expect(onLoad).toHaveBeenCalledWith(params);
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(base.onCancel).toHaveBeenCalledWith("run");
    fireEvent.click(screen.getByRole("button", { name: "Clear Finished" }));
    expect(screen.queryByText(/moov atom/)).toBeNull();
    expect(screen.getByText("Running (1)")).toBeTruthy();
  });

  it("holds the current settings, reorders and starts them", () => {
    const onSubmit = vi.fn();
    const second = { ...params, source: "/v/two.mkv" };
    let cur = params;
    render(<Queue {...base} queueJobs={[]} onSubmitParams={onSubmit} currentParams={() => cur} />);
    fireEvent.click(screen.getByRole("button", { name: "Hold Current Settings" }));
    cur = second;
    fireEvent.click(screen.getByRole("button", { name: "Hold Current Settings" }));
    expect(screen.getByText("On Hold (2)")).toBeTruthy();
    fireEvent.click(screen.getAllByRole("button", { name: /^Move .* up$/ })[1]);
    fireEvent.click(screen.getByRole("button", { name: "Start All" }));
    expect(onSubmit.mock.calls.map((c) => c[0].source)).toEqual(["/v/two.mkv", "/v/ep.mkv"]);
    expect(screen.getByText("On Hold (0)")).toBeTruthy();
  });

  it("shows progress and the result link of an export job", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/extract/outputs")) {
        return json({ dir: "/d/exports", items: [{ name: "a.gif", path: "/d/exports/a.gif", url: "/extract/frame?path=/d/exports/a.gif&sig=1&exp=2" }] });
      }
      return json({ jobs: [{ id: "x1", kind: "extract", result: { output_path: "/d/exports/a.gif", size_bytes: 2048 } }] });
    });
    const exp = job({ id: "x1", state: "succeeded", progress: 1, status_text: "Succeeded", payload: { source: "/v/ep.mkv", action: "export", format: "gif" } as never });
    render(<Queue {...base} queueJobs={[exp, job({ id: "x2", state: "running", progress: 0.5, status_text: "Encoding", payload: { source: "/v/ep.mkv", action: "export", format: "mp4" } as never })]} />);
    expect(screen.getByText("export GIF")).toBeTruthy();
    expect(screen.getByText(/50% · Encoding/)).toBeTruthy();
    const link = await screen.findByRole("link", { name: "a.gif" });
    expect(link.getAttribute("href")).toContain("/extract/frame?path=/d/exports/a.gif");
    expect(screen.queryByRole("button", { name: "View Frames" })).toBeNull();
  });
});

describe("Recents", () => {
  it("records runs, snapshots and exports with date + range + mode and never duplicates", () => {
    const at = new Date(2026, 10, 25, 14, 3);
    recordRecent({ params, runKind: "extract", now: at });
    recordRecent({ params, runKind: "extract", now: new Date(at.getTime() + 1000) });
    recordRecent({ params: { ...params, range: null }, runKind: "snapshot", tMs: 65000, now: at });
    recordRecent({ params, runKind: "gif", now: at });
    const list = loadRecents();
    expect(list.map((e) => e.run_kind)).toEqual(["gif", "snapshot", "extract"]);
    expect(list[2].label).toBe("[2026-11-25 14:03] ep (00:01 - 01:01) [Interval · 720p]");
    expect(list[1].label).toContain("Snapshot @ 01:05");
    expect(list[0].label).toContain("GIF 00:01 - 01:01");
    expect(JSON.parse(window.localStorage.getItem("rp.desk.extract.recents.v2") || "[]").length).toBe(3);
    expect(buildRecentLabel(params, "extract", at)).toContain("2026-11-25");
    expect(deleteRecent(list[1].id).length).toBe(2);
  });

  it("survives blocked storage", () => {
    vi.stubGlobal("localStorage", {
      getItem: () => { throw new Error("blocked"); },
      setItem: () => { throw new Error("blocked"); },
      removeItem: () => { throw new Error("blocked"); },
    });
    expect(() => recordRecent({ params })).not.toThrow();
    expect(loadRecents().length).toBe(1);
  });

  it("deletes the selected entry and queues the N most recent", () => {
    recordRecent({ params, now: new Date(2026, 0, 1) });
    recordRecent({ params: { ...params, source: "/v/b.mkv" }, now: new Date(2026, 0, 2) });
    recordRecent({ params: { ...params, source: "/v/c.mkv" }, now: new Date(2026, 0, 3) });
    const list = loadRecents();
    const onDelete = vi.fn();
    const onMany = vi.fn();
    render(
      <Recents recentConfigs={list} selectedRecentId={list[0].id} busy={false} onSelect={() => undefined} onLoad={() => undefined} onQueue={() => undefined} onDelete={onDelete} onQueueMany={onMany} />
    );
    fireEvent.click(screen.getByRole("button", { name: "Delete recent entry" }));
    expect(onDelete).toHaveBeenCalledWith(list[0].id);
    fireEvent.change(screen.getByLabelText("Number of recents to queue"), { target: { value: "2" } });
    fireEvent.click(screen.getByRole("button", { name: "Add 2" }));
    expect(onMany.mock.calls[0][0].map((e: { params: ExtractJobParams }) => e.params.source)).toEqual(["/v/c.mkv", "/v/b.mkv"]);
  });
});
