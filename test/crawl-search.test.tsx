import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Crawl } from "../src/screens/Crawl";
import { Search } from "../src/screens/Search";
import { PREVIEW_PATH, CATALOG_SEARCH_PATH } from "../src/pipelineQueryApi";
import type { QueryPreviewResponse } from "../src/pipelineQueryTypes";

const previewFixture: QueryPreviewResponse = {
  effective: {
    transient: {
      include: ["mature female"],
      include_or: [],
      exclude: [],
      min_site_score: null,
      rating: null,
      source: null,
      artist: null,
    },
    locked_excludes: [
      { tag: "loli", badge: "age", locked: true, reason: "§10.2 hard deny", removable: false },
      { tag: "shota", badge: "age", locked: true, reason: "§10.2 hard deny", removable: false },
      { tag: "extra_job", badge: "job", locked: false, reason: "transient exclude", removable: true },
    ],
    locked_includes: [],
    effective_exclude_tags: ["loli", "shota"],
    effective_include_tags: ["mature female"],
  },
  compiled: {
    source: "danbooru",
    sent: "mature_female -loli",
    sent_native_parts: ["mature_female", "-loli"],
    client_side: [
      { text: "shota", badge: "age", locked: true, kind: "exclude" },
    ],
    post_download_checks: ["tagfilter.screen on download"],
    count_upper_bound_only: true,
    tag_slots: 2,
  },
  preview_count: 999,
  drop_stats: [{ reason: "§10.2 hard deny", count: 12 }],
};

function installFetch(role: "owner" | "partner" = "owner", previewScope?: "catalog") {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";
    if (url.includes("/session")) {
      return new Response(JSON.stringify({ role }), { status: 200 });
    }
    if (url.includes(PREVIEW_PATH) && method === "POST") {
      const body = init?.body ? (JSON.parse(String(init.body)) as { query?: { exclude?: string[] } }) : {};
      const exclude = body.query?.exclude;
      const locked = previewFixture.effective.locked_excludes.filter((c) => {
        if (!c.removable) return true;
        if (exclude === undefined) return true;
        return exclude.includes(c.tag);
      });
      return new Response(
        JSON.stringify({
          ...previewFixture,
          ...(previewScope ? { preview_scope: previewScope } : {}),
          effective: { ...previewFixture.effective, locked_excludes: locked },
        }),
        { status: 200 },
      );
    }
    if (url.includes("/jobs/pipeline") && method === "POST") {
      return new Response(JSON.stringify({ id: "c0ffee00", state: "queued" }), { status: 200 });
    }
    if (url.includes(CATALOG_SEARCH_PATH) && method === "POST") {
      return new Response(
        JSON.stringify({
          hits: [{ image_id: "img-1", sha256_prefix: "abc123", tags: ["1girl", "solo"] }],
          cursor: null,
          total_estimate: 1,
        }),
        { status: 200 },
      );
    }
    return new Response(JSON.stringify({}), { status: 200 });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("Crawl and Search screens (#159)", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("shows locked age chips without remove controls for partner role", async () => {
    installFetch("partner");
    render(<Crawl />);
    await waitFor(() => {
      expect(screen.getByText(/−loli/)).toBeTruthy();
    });
    expect(screen.queryByRole("button", { name: "Remove loli" })).toBeNull();
    expect(screen.getByText(/Partner view: locked policy chips are read-only/)).toBeTruthy();
    const dryRun = screen.getByRole("checkbox") as HTMLInputElement;
    expect(dryRun.checked).toBe(true);
    expect(dryRun.disabled).toBe(true);
  });

  it("removes a removable job exclude chip for owner", async () => {
    installFetch("owner");
    render(<Crawl />);
    await waitFor(() => expect(screen.getByText("999")).toBeTruthy());
    const excludeInput = screen.getByPlaceholderText("Add job exclude");
    fireEvent.change(excludeInput, { target: { value: "extra_job" } });
    fireEvent.click(screen.getByRole("button", { name: "Add job exclude" }));
    await waitFor(() => {
      expect(screen.getByText(/−extra job/)).toBeTruthy();
    });
    fireEvent.click(screen.getByRole("button", { name: "Remove extra job" }));
    await waitFor(() => {
      expect(screen.queryByText(/−extra job/)).toBeNull();
    });
  });

  it("expands effective query compile sections from mocked preview API", async () => {
    installFetch("owner");
    render(<Crawl />);
    await waitFor(() => {
      expect(screen.getByText("999")).toBeTruthy();
    });
    fireEvent.click(screen.getByRole("button", { name: /Show effective query/ }));
    expect(screen.getByText("Sent to source")).toBeTruthy();
    expect(screen.getByText("Client-side only")).toBeTruthy();
    expect(screen.getByText(/tagfilter\.screen on download/)).toBeTruthy();
    expect(screen.getByText(/upper bound/)).toBeTruthy();
  });

  it("labels real catalog counts without claiming an upstream listing preview", async () => {
    installFetch("owner", "catalog");
    render(<Crawl />);
    await waitFor(() => expect(screen.getByText(/Catalog matches:/)).toBeTruthy());
    expect(screen.getByText(/source listing not queried/)).toBeTruthy();
    expect(screen.queryByText(/upper bound/)).toBeNull();
  });

  it("runs catalog search with shared query builder", async () => {
    installFetch("owner");
    render(<Search />);
    await waitFor(() => {
      expect(screen.getByText(/Catalog search uses the same effective union/)).toBeTruthy();
    });
    fireEvent.click(screen.getByRole("button", { name: "Search catalog" }));
    await waitFor(() => {
      expect(screen.getByText("img-1")).toBeTruthy();
      expect(screen.getByText(/Estimate: 1 rows/)).toBeTruthy();
    });
  });

  it("shows an unavailable state instead of fabricated preview data", async () => {
    // Review P2 (#159): when the preview route errors, the screen must say so;
    // invented counts/drop stats must never present as the effective policy.
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/session")) {
        return new Response(JSON.stringify({ role: "owner" }), { status: 200 });
      }
      if (url.includes(PREVIEW_PATH) && (init?.method ?? "GET") === "POST") {
        return new Response(JSON.stringify({ error: "route not implemented" }), { status: 501 });
      }
      return new Response(JSON.stringify({}), { status: 200 });
    }));
    render(<Crawl />);
    await waitFor(() => {
      expect(screen.getByText(/Query preview unavailable/)).toBeTruthy();
      expect(screen.getByRole("alert").textContent).toContain("route not implemented");
    });
    expect(screen.queryByText("1200")).toBeNull();
    expect(screen.queryByText(/§10\.2 hard deny/)).toBeNull();
  });
});