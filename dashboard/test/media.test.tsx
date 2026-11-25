import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { nextSharedTime, Review } from "../src/screens/Review";
import { parseGlb } from "../src/components/GlbViewer";

const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { "content-type": "application/json" } });

function routes(extra: Record<string, unknown> = {}) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    const method = (init as RequestInit | undefined)?.method || "GET";
    if (url.endsWith("/media")) return json({ roots: [{ id: "clips", present: true }, { id: "concepts", present: true }, { id: "models", present: false }] });
    if (url.includes("/media/list")) {
      return json({
        root: "clips", path: "", dirs: ["cut"], truncated: false,
        files: [
          { name: "take_seed7.ogv", kind: "video", size: 1_200_000, mtime: 1, has_record: true },
          { name: "still.png", kind: "image", size: 5000, mtime: 1, has_record: false },
          { name: "prop.glb", kind: "model", size: 9000, mtime: 1, has_record: false },
        ],
      });
    }
    if (url.includes("/media/verdicts")) return json({ root: "clips", verdicts: { "take_seed7.ogv": { verdict: "maybe", note: "blade", watched_all: false, ts: 1 } } });
    if (url.includes("/media/info")) return json({ size: 1_200_000, record: { seed: 7, branch: "fast", fps: 16 } });
    if (url.includes("/media/seen/dir") && method === "POST") return json({ root: "clips", dir: "cut", folders: 2, files: 5, marked: 4 });
    if (url.includes("/media/verdict") && method === "POST") return json({ ok: true, ...extra });
    return json({});
  });
}

describe("Review screen (clips and assets)", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("lists clips, stills and models with kind filters and the saved verdict badge", async () => {
    routes();
    render(<Review initialLibrary="clips" />);
    await waitFor(() => expect(screen.getByText("take_seed7.ogv")).toBeTruthy());
    expect(screen.getByText("still.png")).toBeTruthy();
    expect(screen.getByText("prop.glb")).toBeTruthy();
    expect(screen.getByText("maybe")).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Clips (temp/renders/clips)" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "UI assets (game/art/ui)" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "3D art models (game/art/models)" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: /^Review/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("tab", { name: "Models" }));
    expect(screen.queryByText("take_seed7.ogv")).toBeNull();
    expect(screen.getByText("prop.glb")).toBeTruthy();
  });

  it("shows the images of subfolders when a folder has none of its own", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/media")) return json({ roots: [{ id: "concepts", present: true }] });
      if (url.includes("/media/list") && url.includes("dir=annex%2Fwing")) {
        return json({ root: "concepts", path: "annex/wing", dirs: [], truncated: false, files: [{ name: "bg.png", kind: "image", size: 10, mtime: 1, has_record: false }] });
      }
      if (url.includes("/media/list") && url.includes("dir=annex")) {
        return json({ root: "concepts", path: "annex", dirs: ["wing"], truncated: false, files: [] });
      }
      if (url.includes("/media/list")) return json({ root: "concepts", path: "", dirs: ["annex"], truncated: false, files: [] });
      return json({});
    });
    render(<Review initialLibrary="concepts" />);
    await waitFor(() => expect(screen.getByText("annex/wing/bg.png")).toBeTruthy());
  });

  it("marks a whole folder as read from the right-click menu", async () => {
    const spy = routes();
    render(<Review initialLibrary="clips" />);
    await waitFor(() => expect(screen.getByText("cut/")).toBeTruthy());
    fireEvent.contextMenu(screen.getByText("cut/"));
    const all = await screen.findByRole("menuitem", { name: /Mark all as read/ });
    fireEvent.click(all);
    await waitFor(() => expect(screen.getByText(/Marked 4 new of 5 files as read in 2 folders/)).toBeTruthy());
    const call = spy.mock.calls.find(([url]) => String(url).includes("/media/seen/dir"));
    expect(call).toBeTruthy();
    const body = JSON.parse(String((call![1] as RequestInit).body));
    expect(body).toMatchObject({ root: "clips", dir: "cut", recursive: true });
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("offers the same menu for the folder being viewed and can limit it to that folder", async () => {
    const spy = routes();
    render(<Review initialLibrary="clips" />);
    await waitFor(() => expect(screen.getByText("take_seed7.ogv")).toBeTruthy());
    fireEvent.contextMenu(screen.getByText("take_seed7.ogv"));
    fireEvent.click(await screen.findByRole("menuitem", { name: /only this folder/ }));
    await waitFor(() => expect(spy.mock.calls.some(([url]) => String(url).includes("/media/seen/dir"))).toBe(true));
    const call = spy.mock.calls.find(([url]) => String(url).includes("/media/seen/dir"));
    expect(JSON.parse(String((call![1] as RequestInit).body))).toMatchObject({ dir: "", recursive: false });
  });

  it("opens a clip, shows its take record and posts the owner's verdict", async () => {
    const spy = routes();
    render(<Review initialLibrary="clips" />);
    await waitFor(() => expect(screen.getByText("take_seed7.ogv")).toBeTruthy());
    fireEvent.click(screen.getByText("take_seed7.ogv"));
    await waitFor(() => expect(screen.getByLabelText("Clip player")).toBeTruthy());
    await waitFor(() => expect(screen.getByText(/"branch": "fast"/)).toBeTruthy());
    fireEvent.click(screen.getByLabelText("I watched every frame"));
    fireEvent.change(screen.getByLabelText("Verdict note"), { target: { value: "blade holds" } });
    fireEvent.click(screen.getByText("Keep"));
    await waitFor(() => expect(screen.getByRole("status").textContent).toContain("keep"));
    const post = spy.mock.calls.find(([u, i]) => String(u).includes("/media/verdict") && (i as RequestInit)?.method === "POST");
    expect(JSON.parse(String((post![1] as RequestInit).body))).toEqual({ root: "clips", path: "take_seed7.ogv", verdict: "keep", note: "blade holds", watched_all: true });
  });

  it("sends an optional 0-4 score only when chosen and shows a prior score", async () => {
    const spy = routes();
    render(<Review initialLibrary="clips" />);
    await waitFor(() => expect(screen.getByText("take_seed7.ogv")).toBeTruthy());
    fireEvent.click(screen.getByText("take_seed7.ogv"));
    await waitFor(() => expect(screen.getByLabelText("Clip player")).toBeTruthy());
    expect(screen.getByLabelText("Score 3").getAttribute("aria-pressed")).toBe("false");
    fireEvent.click(screen.getByLabelText("Score 3"));
    expect(screen.getByLabelText("Score 3").getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByText("Maybe"));
    await waitFor(() => expect(screen.getByRole("status").textContent).toContain("maybe"));
    const post = spy.mock.calls.find(([u, i]) => String(u).includes("/media/verdict") && (i as RequestInit)?.method === "POST");
    expect(JSON.parse(String((post![1] as RequestInit).body)).score).toBe(3);
  });

  it("steps two compared takes together and posts a verdict for the second take", async () => {
    const spy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = (init as RequestInit | undefined)?.method || "GET";
      if (url.endsWith("/media")) return json({ roots: [{ id: "clips", present: true }] });
      if (url.includes("/media/list")) {
        return json({
          root: "clips", path: "", dirs: [], truncated: false,
          files: [
            { name: "take_seed7_fast.ogv", kind: "video", size: 1, mtime: 1, has_record: true },
            { name: "take_seed7_20step.ogv", kind: "video", size: 1, mtime: 2, has_record: true },
          ],
        });
      }
      if (url.includes("/media/verdicts")) return json({ root: "clips", verdicts: {} });
      if (url.includes("/media/info")) return json({ size: 1, record: { fps: 16, branch: "fast" } });
      if (url.includes("/media/verdict") && method === "POST") return json({ ok: true });
      if (url.includes("/media/seen")) return json({ ok: true });
      return json({});
    });
    vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(() => {});
    render(<Review initialLibrary="clips" />);
    await waitFor(() => expect(screen.getByText("take_seed7_fast.ogv")).toBeTruthy());
    fireEvent.click(screen.getByText("take_seed7_fast.ogv"));
    await waitFor(() => expect(screen.getByLabelText("Compare with another clip")).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Compare with another clip"), { target: { value: "clips::take_seed7_20step.ogv" } });
    expect(screen.getAllByLabelText("Clip player")).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Play both" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Pause both" })).toBeTruthy();
    const videos = screen.getAllByLabelText("Clip player") as HTMLVideoElement[];
    for (const video of videos) {
      Object.defineProperty(video, "duration", { configurable: true, value: 4 });
      video.currentTime = 1;
    }
    fireEvent.click(screen.getByRole("button", { name: "Step both forward" }));
    expect(videos[0].currentTime).toBeCloseTo(nextSharedTime(1, 1, 16, 4));
    expect(videos[1].currentTime).toBeCloseTo(nextSharedTime(1, 1, 16, 4));
    fireEvent.change(screen.getByLabelText("Verdict note for take_seed7_20step.ogv"), { target: { value: "less awkward" } });
    fireEvent.click(screen.getByRole("button", { name: "Reject take_seed7_20step.ogv" }));
    await waitFor(() => expect(screen.getByRole("status").textContent).toContain("reject"));
    const post = spy.mock.calls.find(([u, i]) => String(u).includes("/media/verdict") && (i as RequestInit)?.method === "POST");
    expect(JSON.parse(String((post![1] as RequestInit).body))).toMatchObject({
      root: "clips",
      path: "take_seed7_20step.ogv",
      verdict: "reject",
      note: "less awkward",
    });
  });
});

describe("shared clip time", () => {
  it("moves both takes by one frame and stays inside the clip", () => {
    expect(nextSharedTime(1, 1, 16, 4)).toBeCloseTo(1 + 1 / 16);
    expect(nextSharedTime(0, -1, 16, 4)).toBe(0);
    expect(nextSharedTime(3.9, 5, 16, 4)).toBe(4);
  });
});

describe("GLB parser", () => {
  function glb(): ArrayBuffer {
    const bin = new ArrayBuffer(36 + 6);
    const f = new Float32Array(bin, 0, 9);
    f.set([0, 0, 0, 1, 0, 0, 0, 1, 0]);
    new Uint16Array(bin, 36, 3).set([0, 1, 2]);
    const gltf = {
      asset: { version: "2.0" }, scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0 }],
      meshes: [{ primitives: [{ attributes: { POSITION: 0 }, indices: 1 }] }],
      accessors: [{ bufferView: 0, componentType: 5126, count: 3, type: "VEC3" }, { bufferView: 1, componentType: 5123, count: 3, type: "SCALAR" }],
      bufferViews: [{ byteOffset: 0 }, { byteOffset: 36 }],
    };
    let j = new TextEncoder().encode(JSON.stringify(gltf));
    const pad = (4 - (j.length % 4)) % 4;
    j = new Uint8Array([...j, ...new Array(pad).fill(0x20)]);
    const binPadded = new Uint8Array(44);
    binPadded.set(new Uint8Array(bin));
    const total = 12 + 8 + j.length + 8 + binPadded.length;
    const out = new ArrayBuffer(total);
    const dv = new DataView(out);
    dv.setUint32(0, 0x46546c67, true); dv.setUint32(4, 2, true); dv.setUint32(8, total, true);
    dv.setUint32(12, j.length, true); dv.setUint32(16, 0x4e4f534a, true);
    new Uint8Array(out, 20, j.length).set(j);
    const o = 20 + j.length;
    dv.setUint32(o, binPadded.length, true); dv.setUint32(o + 4, 0x004e4942, true);
    new Uint8Array(out, o + 8, binPadded.length).set(binPadded);
    return out;
  }

  it("reads a one-triangle GLB and makes flat normals when none are stored", () => {
    const prims = parseGlb(glb());
    expect(prims).toHaveLength(1);
    expect(prims[0].pos.length).toBe(9);
    expect(prims[0].nrm.length).toBe(9);
    expect(Array.from(prims[0].nrm.slice(0, 3))).toEqual([0, 0, 1]);
  });

  it("rejects a file that is not a GLB", () => {
    expect(() => parseGlb(new ArrayBuffer(32))).toThrow("not a GLB");
  });
});
