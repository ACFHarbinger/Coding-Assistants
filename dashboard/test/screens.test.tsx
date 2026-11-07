import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Library } from "../src/screens/Library";
import { Provenance } from "../src/screens/Provenance";
import { Stats } from "../src/screens/Stats";
import { Economy } from "../src/screens/Economy";

describe("Library, Provenance, Stats, and Economy screens", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders Library KPI counters and filters prompts by search query", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/catalog")) {
          return new Response(
            JSON.stringify({
              workflows: [{ name: "character_cel", format: "api", pipeline: ["KSampler", "VAEDecode"], issues: [] }],
              prompts: [
                { asset_id: "character1.velvet", workflow: "character_cel", seed: 101, target: "character", issues: [] },
                { asset_id: "card.tempt", workflow: "card_illustration", seed: 202, target: "card", issues: ["missing ref"] },
              ],
              style: { positive_prefix: "masterpiece", negative_block: "lowres", lora_name: "none" },
              nodes: [{ id: "ComfyUI-Impact-Pack", commit: "abcdef1234567890", license: "GPL-3.0" }],
            }),
            { status: 200 },
          );
        }
        return new Response(
          JSON.stringify({
            models_root: "/models",
            rows: [
              {
                key: "illustriousXL_v20.safetensors",
                license: "Fair-AI-Public-License-1.0-SD",
                size: 6_938_000_000,
                sha256: "abc",
                present: true,
                size_matches: true,
              },
            ],
          }),
          { status: 200 },
        );
      }),
    );

    render(<Library />);
    await waitFor(() => {
      expect(screen.getByText("character1.velvet")).toBeTruthy();
      expect(screen.getByText("card.tempt")).toBeTruthy();
    });

    const search = screen.getByLabelText("Filter workflows and prompts");
    fireEvent.change(search, { target: { value: "tempt" } });
    expect(screen.queryByText("character1.velvet")).toBeNull();
    expect(screen.getByText("card.tempt")).toBeTruthy();
  });

  it("filters Provenance table rows by search query", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(
          JSON.stringify({
            missing: false,
            rows: [
              { asset_id: "character1.velvet", seed: 2026110718, workflow: "character_cel", prompt_sha256: "1234567890abcdef" },
              { asset_id: "card.strike", seed: 99, workflow: "card_illustration", prompt_sha256: "fedcba0987654321" },
            ],
          }),
          { status: 200 },
        ),
      ),
    );

    render(<Provenance />);
    await waitFor(() => {
      expect(screen.getByText(/character1\.velvet · seed 2026110718/)).toBeTruthy();
      expect(screen.getByText(/card\.strike · seed 99/)).toBeTruthy();
    });

    const search = screen.getByLabelText("Filter provenance rows");
    fireEvent.change(search, { target: { value: "strike" } });
    expect(screen.queryByText(/character1\.velvet · seed 2026110718/)).toBeNull();
    expect(screen.getByText(/card\.strike · seed 99/)).toBeTruthy();
  });

  it("renders Stats KPI cards and encounter win-rate table", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(
          JSON.stringify({
            events: 120,
            runs: 10,
            wins: 6,
            losses: 4,
            fights: 25,
            win_rate: 0.6,
            cards: [{ id: "strike", count: 30 }],
            bands: [{ band: 1, count: 12 }],
            encounters: [{ id: "succubus_scout", wins: 3, losses: 1 }],
            rejected_lines: 0,
            source: "local.jsonl",
            benchmarks: [{ name: "rp_sim", games_per_min: 14500, lines: 500, verdict: "pass", source: "G2" }],
            disclaimer: "Local telemetry only.",
          }),
          { status: 200 },
        ),
      ),
    );

    render(<Stats />);
    await waitFor(() => {
      expect(screen.getByText("60.0%")).toBeTruthy();
      expect(screen.getByText("succubus_scout")).toBeTruthy();
      expect(screen.getByText("75%")).toBeTruthy();
    });
  });

  it("renders Economy KPI cards and ledger entries", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(
          JSON.stringify({
            disclaimer: "Not Steamworks.",
            gross_cents: 1999,
            cost_cents: 500,
            net_cents: 1499,
            by_sku: [{ sku: "base", gross_cents: 1999, cost_cents: 500, units: 1 }],
            entries: [
              { id: "e1", sku: "base", kind: "sale", date: "2026-11-07", units: 1, price_cents: 1999, note: "test sale" },
            ],
          }),
          { status: 200 },
        ),
      ),
    );

    render(<Economy />);
    await waitFor(() => {
      expect(screen.getAllByText("$19.99").length).toBeGreaterThan(0);
      expect(screen.getByText("test sale")).toBeTruthy();
    });
  });
});
