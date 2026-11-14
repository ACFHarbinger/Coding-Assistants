import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Dataset } from "../src/screens/Dataset";
import { Curate } from "../src/screens/Curate";
import { STATS_PATH } from "../src/catalogTypes";
import type { CatalogStats } from "../src/catalogTypes";

const statsFixture: CatalogStats = {
  route: "GET /catalog/stats",
  dataset: null,
  images: 2,
  by_review_state: { kept: 2 },
  by_content_tier: { T1: 1, T2: 1 },
  by_source_site: { owner: 2 },
  by_site_rating: { e: 2 },
  by_media_type: { generated: 2 },
  tag_histogram: [
    { tag: "1girl", count: 2 },
    { tag: "solo", count: 1 },
  ],
  missing_captions: 0,
  near_dup_clusters: 0,
  widths: { min: 512, max: 1024 },
  aesthetic_waifu_v3: { min: 5.1, max: 6.2, mean: 5.65 },
  aesthetic_v25: null,
  filter_pass_rate: 0.5,
  blocking_tags: [{ tag: "loli", count: 1 }],
  allowlist_as_blocker: ["1girl"],
  character_block_hits: 0,
  style_artist_hits: 0,
  skip_log_by_rule: { age: 1 },
  list_version: "test",
};

function installCatalogFetch() {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      if (url.includes("/session")) {
        return new Response(JSON.stringify({ role: "owner" }), { status: 200 });
      }
      if (url.includes(STATS_PATH)) {
        return new Response(JSON.stringify(statsFixture), { status: 200 });
      }
      if (url.includes("/catalog/images/") && method === "POST") {
        return new Response(JSON.stringify({ error: "not implemented" }), { status: 501 });
      }
      if (url.includes("/catalog/images/t1") && method === "GET") {
        return new Response(
          JSON.stringify({
            id: "t1",
            sha256: "a".repeat(64),
            review_state: "kept",
            content_tier: "T1",
            tags: [{ tag: "1girl", origin: "wd14", confidence: 0.9 }],
            adult_review: { state: "unreviewed" },
          }),
          { status: 200 },
        );
      }
      if (url.includes("/catalog/images") && method === "GET") {
        return new Response(
          JSON.stringify({
            route: "GET /catalog/images",
            images: [
              {
                id: "t1",
                sha256: "a".repeat(64),
                review_state: "kept",
                content_tier: "T1",
                tags: [],
              },
            ],
          }),
          { status: 200 },
        );
      }
      if (url.includes("/sets")) {
        return new Response(JSON.stringify({ sets: [] }), { status: 200 });
      }
      return new Response(JSON.stringify({}), { status: 200 });
    }),
  );
}

describe("Dataset and catalog Curate (#60)", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders stats from GET /catalog/stats and flags pass-rate and allowlist defects", async () => {
    installCatalogFetch();
    render(<Dataset />);
    await waitFor(() => {
      expect(screen.getByText(/below 90% alarm/)).toBeTruthy();
      expect(screen.getByText(/Defect: allowlisted tag/)).toBeTruthy();
      expect(screen.getByText(/50\.0%/)).toBeTruthy();
    });
  });

  it("shows catalog tab with adult-review stub and trigger preview", async () => {
    installCatalogFetch();
    render(<Curate />);
    fireEvent.click(screen.getByRole("button", { name: "Catalog" }));
    await waitFor(() => {
      expect(screen.getByText(/Catalog curation/)).toBeTruthy();
      expect(screen.getByText(/rp_charlotte/)).toBeTruthy();
    });
    fireEvent.click(screen.getByRole("button", { name: "t1" }));
    await waitFor(() => {
      expect(screen.getByText(/Adult appearance/)).toBeTruthy();
    });
    fireEvent.click(screen.getByRole("button", { name: "Mark adult passed" }));
    await waitFor(() => {
      expect(screen.getByText(/adult-review is not wired/)).toBeTruthy();
    });
  });
});