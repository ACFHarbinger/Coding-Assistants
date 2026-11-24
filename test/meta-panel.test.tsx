import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MetaPanel, metaDraftKey, resetMetaSuggestions } from "../src/components/MetaPanel";
import { Review } from "../src/screens/Review";
import { parseReviewHash } from "../src/deskHash";

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { status: 200, headers: { "content-type": "application/json" } });

function installMemoryStorage() {
  const data = new Map<string, string>();
  const storage: Storage = {
    getItem: (key: string) => (data.has(key) ? data.get(key)! : null),
    setItem: (key: string, value: string) => {
      data.set(key, String(value));
    },
    removeItem: (key: string) => {
      data.delete(key);
    },
    clear: () => data.clear(),
    key: (index: number) => [...data.keys()][index] ?? null,
    get length() {
      return data.size;
    },
  };
  Object.defineProperty(window, "localStorage", { value: storage, configurable: true });
}

const PATH = "batches/batch-01/02_t1_desert-kit.jpg";
const T2_PATH = "batches/batch-01/03_t2_nun.jpg";
const SCHOOL_PATH = "batches/batch-01/19_t0_none.jpg";

const auto = {
  characters: ["Kuchiki Rukia"],
  series: "Bleach",
  concepts: ["desert-kit"],
  tags: ["midriff", "2girls"],
  labels: ["desert-kit", "T1"],
  tier: "T1",
  note: "",
};

const view = (manual: Record<string, unknown> = {}) => ({
  root: "outfits",
  path: PATH,
  worktree: "",
  auto,
  manual,
  manual_fields: Object.keys(manual),
  effective: { ...auto, ...manual },
  info: { curated_id: "b01-02", caption: "Two women in desert gear.", warnings: [], school_flag: false, allowed_target_tiers: ["T1", "T2"], source: "curated index" },
  updated: null,
});

function routes(posted: unknown[] = []) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    const method = (init as RequestInit | undefined)?.method || "GET";
    if (url.includes("/media/meta/suggest")) return json({ characters: ["Matsumoto Rangiku", "Soi Fon"], tags: ["midriff", "gold"], series: ["Bleach"] });
    if (url.includes("/media/meta/list")) {
      return json({
        root: "outfits",
        path: "batches/batch-01",
        files: [
          { name: "03_t2_nun.jpg", path: T2_PATH, worktree: "", tier: "T2", tier_source: "auto", school_flag: false, warnings: ["⚠ T2 (VLM)"], manual_fields: [] },
          { name: "19_t0_none.jpg", path: SCHOOL_PATH, worktree: "", tier: "T1", tier_source: "auto", school_flag: true, warnings: ["⚠ school-uniform flag"], manual_fields: ["characters"] },
        ],
      });
    }
    if (url.includes("/media/meta") && method === "POST") {
      const body = JSON.parse(String((init as RequestInit).body));
      posted.push(body);
      return json({ ...view(body.overrides), sync: { status: "synced", overrides: 1 } });
    }
    if (url.includes("/media/meta")) return json(view());
    if (url.endsWith("/media")) return json({ roots: [{ id: "outfits", present: true }] });
    if (url.includes("/media/list")) {
      return json({
        root: "outfits",
        path: "batches/batch-01",
        dirs: [],
        truncated: false,
        files: [
          { name: "03_t2_nun.jpg", kind: "image", size: 5000, mtime: 1, has_record: false },
          { name: "19_t0_none.jpg", kind: "image", size: 5000, mtime: 1, has_record: false },
        ],
      });
    }
    if (url.includes("/media/verdicts")) return json({ root: "outfits", verdicts: [] });
    if (url.includes("/media/unreviewed")) return json({ total: 2, by_root: { outfits: 2 } });
    return json({});
  });
}

describe("Review metadata panel", () => {
  beforeEach(() => {
    installMemoryStorage();
    resetMetaSuggestions();
  });
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.location.hash = "";
  });

  it("prefills automatic values, marks owner edits, resets a field and saves only overrides", async () => {
    const posted: Array<{ overrides: Record<string, unknown>; root: string; path: string }> = [];
    routes(posted);
    render(<MetaPanel root="outfits" path={PATH} />);
    await waitFor(() => expect(screen.getByText("Kuchiki Rukia")).toBeTruthy());
    expect(screen.getByText("Two women in desert gear.")).toBeTruthy();
    expect(screen.getAllByText("auto").length).toBe(7);
    expect((screen.getByLabelText("Series / franchise") as HTMLInputElement).value).toBe("Bleach");

    fireEvent.click(screen.getByLabelText("Remove Kuchiki Rukia from Characters"));
    const add = screen.getByLabelText("Add Characters");
    fireEvent.change(add, { target: { value: "Matsumoto Rangiku, Soi Fon" } });
    fireEvent.keyDown(add, { key: "Enter" });
    expect(screen.getByText("Matsumoto Rangiku")).toBeTruthy();
    expect(screen.getByText("Soi Fon")).toBeTruthy();
    expect(screen.getAllByText("yours").length).toBe(1);

    fireEvent.change(screen.getByLabelText("Tier"), { target: { value: "T2" } });
    expect(screen.getByText("⚠ T2")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Reset Tier"));
    expect((screen.getByLabelText("Tier") as HTMLSelectElement).value).toBe("T1");

    const tag = screen.getByLabelText("Add Tags");
    fireEvent.change(tag, { target: { value: "gold" } });
    fireEvent.click(screen.getByText("Save metadata"));
    await waitFor(() => expect(screen.getByText("Saved · synced to the curated index")).toBeTruthy());
    expect(posted).toHaveLength(1);
    expect(posted[0].root).toBe("outfits");
    expect(posted[0].path).toBe(PATH);
    expect(posted[0].overrides).toEqual({
      characters: ["Matsumoto Rangiku", "Soi Fon"],
      tags: ["midriff", "2girls", "gold"],
    });
    expect(window.localStorage.getItem(metaDraftKey("outfits", PATH))).toBeNull();
  });

  it("keeps a half-written edit across an unmount (tab switch) until saved or discarded", async () => {
    routes();
    const first = render(<MetaPanel root="outfits" path={PATH} />);
    await waitFor(() => expect(screen.getByText("Kuchiki Rukia")).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Add Tags"), { target: { value: "half-typed" } });
    fireEvent.change(screen.getByLabelText("Metadata note"), { target: { value: "check the belt" } });
    first.unmount();

    render(<MetaPanel root="outfits" path={PATH} />);
    await waitFor(() => expect(screen.getByText(/Unsaved edits restored/)).toBeTruthy());
    expect((screen.getByLabelText("Add Tags") as HTMLInputElement).value).toBe("half-typed");
    expect((screen.getByLabelText("Metadata note") as HTMLTextAreaElement).value).toBe("check the belt");
    expect(screen.getAllByText("yours").length).toBe(1);
    fireEvent.click(screen.getByText("Discard edits"));
    expect((screen.getByLabelText("Metadata note") as HTMLTextAreaElement).value).toBe("");
    expect(window.localStorage.getItem(metaDraftKey("outfits", PATH))).toBeNull();
  });

  it("opens an outfit batch from a task link with T2 and school-flag badges and the panel", async () => {
    const spy = routes();
    window.location.hash = "#/review?library=outfits&dir=batches/batch-01";
    render(<Review />);
    await waitFor(() => expect(screen.getByText("03_t2_nun.jpg")).toBeTruthy());
    const listUrls = spy.mock.calls.map((call) => String(call[0])).filter((url) => url.includes("/media/list?"));
    expect(listUrls.some((url) => url.includes("root=outfits") && url.includes("dir=batches%2Fbatch-01"))).toBe(true);
    expect(listUrls.every((url) => !url.includes("worktree="))).toBe(true);
    await waitFor(() => expect(screen.getAllByText("⚠ T2").length).toBeGreaterThan(0));
    expect(screen.getByText("⚠ school flag")).toBeTruthy();
    expect(screen.getByText("tagged")).toBeTruthy();
    fireEvent.click(screen.getByText("03_t2_nun.jpg"));
    await waitFor(() => expect(screen.getByRole("region", { name: "Image metadata" })).toBeTruthy());
    expect(screen.getByText("Save metadata")).toBeTruthy();
  });

  it("parses the dir deep-link parameter safely", () => {
    expect(parseReviewHash("#/review?library=outfits&dir=batches/batch-01").dir).toBe("batches/batch-01");
    expect(parseReviewHash("#/review?dir=../curated/./images").dir).toBe("curated/images");
    expect(parseReviewHash("#/review?library=outfits").dir).toBeNull();
  });
});
