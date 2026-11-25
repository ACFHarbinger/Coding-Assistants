import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { StitchWorkspace } from "../src/screens/StitchWorkspace";
import { LINKS } from "../src/App";
import { inspectAbHref, pathFromHash, reviewRef } from "../src/stitch/workspaceContract";
import { rehydrateWorkspaceStore, resetWorkspaceStore } from "../src/stitch/workspaceStore";

const OUT = "/data/stitch/pan_stitch1.png";

function frame(i: number) {
  return {
    index: i, path: `/frames/f${i}.png`, enabled: true,
    base_tx: i * 48, base_ty: 0, base_scale: 1, dtx: 0, dty: 0, dscale: 0, note: "",
  };
}

const WORKSPACE = {
  output_path: OUT,
  poses_path: "/data/stitch/pan_stitch1_poses.json",
  match_graph_path: "/data/stitch/pan_stitch1_match_graph.json",
  adjustments_path: "/data/stitch/pan_stitch1_adjustments.json",
  adjustment_versions: [],
  poses: { poses: [] },
  match_graph: {
    summary: { total_edges: 3, valid_edges: 2, inlier_edges: 1, outlier_edges: 1, mean_residual_px: 0.5 },
    edges: [
      { src_index: 0, dst_index: 1, ncc_peak: 0.93, valid: true, inlier: true },
      { src_index: 1, dst_index: 2, ncc_peak: 0.41, valid: true, inlier: false },
      { src_index: 0, dst_index: 2, ncc_peak: 0.1, valid: false, inlier: false },
    ],
  },
  adjustments: { frames: [frame(0), frame(1), frame(2)] },
  inputs: ["/frames/f0.png", "/frames/f1.png", "/frames/f2.png"],
};

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}

let calls: Array<{ url: string; method: string; body: unknown }>;

function mockFetch(overrides: Record<string, (body: unknown) => Response> = {}) {
  calls = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method || "GET";
      const body = init?.body ? JSON.parse(String(init.body)) : null;
      calls.push({ url, method, body });
      const key = `${method} ${new URL(url).pathname}`;
      if (overrides[key]) return overrides[key](body);
      if (key === "GET /stitch/workspace") return json(WORKSPACE);
      if (key === "POST /stitch/adjustments")
        return json({ adjustments_path: "/data/stitch/pan_stitch1_adjustments_v2.json", version: 2, output_path: OUT,
          disabled_edges: [], edge_disables_applied: false });
      if (key === "POST /stitch/rerun")
        return json({ output_path: "/data/stitch/pan_stitch2.png", width: 300, height: 200, enabled_frames: 2, total_frames: 3 });
      return json({ error: "unexpected " + key }, 404);
    })
  );
}

async function loadIt() {
  fireEvent.change(screen.getByLabelText("Stitched output path"), { target: { value: OUT } });
  fireEvent.click(screen.getByRole("button", { name: "Load" }));
  await screen.findByTestId("match-graph");
}

beforeEach(() => {
  window.location.hash = "#/stitch-workspace";
  resetWorkspaceStore();
  mockFetch();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("StitchWorkspace", () => {
  it("is in the nav under Dataset & Models", () => {
    const link = LINKS.find((l) => l.id === "stitch-workspace");
    expect(link?.label).toBe("Stitch workspace");
    expect(link?.group).toBe("Dataset & Models");
  });

  it("loads a result and draws nodes plus edges with weak edges flagged", async () => {
    render(<StitchWorkspace />);
    await loadIt();
    expect(calls[0].url).toContain("/stitch/workspace?path=" + encodeURIComponent(OUT));
    expect(screen.getByTestId("node-2")).toBeTruthy();
    expect(screen.getByTestId("edge-0-1").getAttribute("data-weak")).toBe("false");
    expect(screen.getByTestId("edge-1-2").getAttribute("data-weak")).toBe("true");
    expect(screen.getByTestId("edge-0-2").getAttribute("data-weak")).toBe("true");
    expect(screen.getByTestId("edge-0-1").textContent).toContain("0.93");
    expect(screen.getByTestId("edge-0-2").textContent).toContain("rejected");
    expect(screen.getByTestId("ws-summary").textContent).toContain("2/3 valid edges");
  });

  it("edits, resets, and toggles edges", async () => {
    render(<StitchWorkspace />);
    await loadIt();
    const rerun = screen.getByRole("button", { name: "Re-run" }) as HTMLButtonElement;
    expect(rerun.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("dty frame 2"), { target: { value: "8" } });
    expect(screen.getByTestId("row-2").getAttribute("data-edited")).toBe("true");
    expect(rerun.disabled).toBe(false);
    fireEvent.click(screen.getByLabelText("Reset frame 2"));
    expect(screen.getByTestId("row-2").getAttribute("data-edited")).toBe("false");
    expect(rerun.disabled).toBe(true);
    fireEvent.click(screen.getByTestId("edge-0-1"));
    expect(screen.getByTestId("edge-0-1").getAttribute("data-disabled")).toBe("true");
    expect(screen.getByTestId("ws-edge-note").textContent).toContain("0-1");
    expect(rerun.disabled).toBe(false);
  });

  it("re-runs: saves a new adjustments version, then calls rerun with that path", async () => {
    render(<StitchWorkspace />);
    await loadIt();
    fireEvent.change(screen.getByLabelText("dty frame 2"), { target: { value: "8" } });
    fireEvent.click(screen.getByLabelText("enabled frame 1"));
    fireEvent.click(screen.getByTestId("edge-1-2"));
    fireEvent.click(screen.getByRole("button", { name: "Re-run" }));
    await screen.findByTestId("ws-after");
    const post = calls.find((c) => c.url.endsWith("/stitch/adjustments"))!;
    expect(post.body).toMatchObject({
      output_path: OUT,
      adjustments: {
        frames: { "1": { enabled: false }, "2": { dty: 8, enabled: true } },
        disabled_edges: [[1, 2]],
      },
    });
    const rr = calls.find((c) => c.url.endsWith("/stitch/rerun"))!;
    expect(rr.body).toEqual({ adjustments_path: "/data/stitch/pan_stitch1_adjustments_v2.json" });
    expect(screen.getByTestId("ws-after").textContent).toContain("pan_stitch2.png");
    // Outside a Review root: path + copy, no Inspect link.
    expect(screen.getByTestId("ws-no-inspect")).toBeTruthy();
    expect(screen.queryByText("Compare in Inspect (A/B)")).toBeNull();
  });

  it("shows an Inspect A/B link when both outputs are under a Review media root", async () => {
    const base = "/home/x/repo/game/art/concepts/pan";
    mockFetch({
      "GET /stitch/workspace": () => json({ ...WORKSPACE, output_path: `${base}/a_stitch1.png` }),
      "POST /stitch/rerun": () => json({ output_path: `${base}/a_stitch2.png`, enabled_frames: 3, total_frames: 3 }),
    });
    render(<StitchWorkspace />);
    await loadIt();
    fireEvent.change(screen.getByLabelText("dtx frame 0"), { target: { value: "2" } });
    fireEvent.click(screen.getByRole("button", { name: "Re-run" }));
    const link = (await screen.findByText("Compare in Inspect (A/B)")) as HTMLAnchorElement;
    expect(link.getAttribute("href")).toBe("#/inspect?a=concepts%3Apan%2Fa_stitch1.png&b=concepts%3Apan%2Fa_stitch2.png");
  });

  it("surfaces server errors", async () => {
    mockFetch({ "GET /stitch/workspace": () => json({ error: "path is not under ROGUE_PLAY_DATA" }, 403) });
    render(<StitchWorkspace />);
    fireEvent.change(screen.getByLabelText("Stitched output path"), { target: { value: "/tmp/x_stitch1.png" } });
    fireEvent.click(screen.getByRole("button", { name: "Load" }));
    const alert = await screen.findByRole("alert");
    expect(within(alert).getByText(/not under ROGUE_PLAY_DATA/)).toBeTruthy();
  });

  it("keeps edits across unmount and sessionStorage rehydrate", async () => {
    const first = render(<StitchWorkspace />);
    await loadIt();
    fireEvent.change(screen.getByLabelText("dtx frame 1"), { target: { value: "3.5" } });
    first.unmount();
    render(<StitchWorkspace />);
    expect((screen.getByLabelText("dtx frame 1") as HTMLInputElement).value).toBe("3.5");
    cleanup();
    rehydrateWorkspaceStore();
    render(<StitchWorkspace />);
    await waitFor(() => expect((screen.getByLabelText("dtx frame 1") as HTMLInputElement).value).toBe("3.5"));
  });

  it("loads from the hash path", async () => {
    window.location.hash = `#/stitch-workspace?path=${encodeURIComponent(OUT)}`;
    render(<StitchWorkspace />);
    await screen.findByTestId("match-graph");
    expect(calls[0].url).toContain(encodeURIComponent(OUT));
  });

  it("sizes MatchGraph viewBox dynamically for long skip edges (span >= 4) without negative label y (#215)", async () => {
    const sixFrames = [0, 1, 2, 3, 4, 5].map(frame);
    mockFetch({
      "GET /stitch/workspace": () =>
        json({
          ...WORKSPACE,
          adjustments: { frames: sixFrames },
          match_graph: {
            summary: { total_edges: 2, valid_edges: 1, inlier_edges: 1, outlier_edges: 0, mean_residual_px: 0.2 },
            edges: [
              { src_index: 0, dst_index: 5, ncc_peak: 0.12, valid: false, inlier: false },
              { src_index: 0, dst_index: 1, ncc_peak: 0.99, valid: true, inlier: true },
            ],
          },
        }),
    });
    render(<StitchWorkspace />);
    await loadIt();
    const svg = screen.getByTestId("match-graph");
    const vb = (svg.getAttribute("viewBox") || "").split(" ").map(Number);
    expect(vb[3]).toBeGreaterThanOrEqual(260);
    const labelYs = Array.from(svg.querySelectorAll("g[data-testid^='edge-'] text")).map((t) =>
      Number(t.getAttribute("y"))
    );
    expect(labelYs.every((y) => y >= 16)).toBe(true);
  });

  it("blocks Re-run with inline error on invalid numeric edit, out-of-range scale, or 0 enabled frames (#215)", async () => {
    render(<StitchWorkspace />);
    await loadIt();
    const rerun = screen.getByRole("button", { name: "Re-run" }) as HTMLButtonElement;

    fireEvent.change(screen.getByLabelText("dtx frame 0"), { target: { value: "not-a-number" } });
    expect(screen.getByTestId("ws-validation-error").textContent).toMatch(/valid number/i);
    expect(rerun.disabled).toBe(true);

    fireEvent.click(screen.getByLabelText("Reset frame 0"));
    expect(screen.queryByTestId("ws-validation-error")).toBeNull();

    // Disable all 3 frames -> blocked
    fireEvent.click(screen.getByLabelText("enabled frame 0"));
    fireEvent.click(screen.getByLabelText("enabled frame 1"));
    fireEvent.click(screen.getByLabelText("enabled frame 2"));
    expect(screen.getByTestId("ws-validation-error").textContent).toMatch(/at least one frame/i);
    expect(rerun.disabled).toBe(true);
  });

  it("renders a Browse button that opens the server-side FileBrowser (#215)", async () => {
    mockFetch({
      "GET /fs/roots": () => json({ roots: [{ label: "Data", path: "/data/stitch" }] }),
      "GET /fs/list": () =>
        json({
          path: "/data/stitch",
          parent: "/data",
          dirs: [],
          files: [{ name: "pan_stitch1.png", size: 1024, mtime: 1, kind: "image" }],
          truncated: false,
        }),
    });
    render(<StitchWorkspace />);
    fireEvent.click(screen.getByLabelText("Browse for stitched output"));
    expect(await screen.findByText("Choose a stitched panorama (.png)")).toBeTruthy();
  });
});

describe("workspace helpers", () => {
  it("maps review roots and hash paths", () => {
    expect(reviewRef("/r/game/art/concepts/a/b.png")).toBe("concepts:a/b.png");
    expect(reviewRef("/r/temp/renders/clips/c.png")).toBe("clips:c.png");
    expect(reviewRef("/data/stitch/x.png")).toBeNull();
    expect(inspectAbHref("/data/a.png", "/r/game/art/ui/b.png")).toBeNull();
    expect(pathFromHash("#/stitch-workspace?path=%2Fa%2Fb.png")).toBe("/a/b.png");
    expect(pathFromHash("#/stitch-workspace")).toBe("");
  });
});
