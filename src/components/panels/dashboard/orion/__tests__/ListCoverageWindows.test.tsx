/**
 * Window-aware coverage of the capped message and wake lists (#382). A list at
 * its cap covers rows from its oldest loaded row on: a window starting at or
 * after that is exact (measured), a window reaching past it (and `all`) is
 * partial. Each view is checked both ways.
 */
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DashboardOrionTopology, type DashboardTopologyProps } from "../../DashboardOrionTopology";
import { UsageOrionSection, UsageSpendBubbles } from "../../../operations/UsageSpendBubbles";
import { resolveDrawerTarget } from "../timelineEvents";
import {
  coveredFrom,
  lastSeenProvenance,
  listCoverage,
  MESSAGE_LIST_LIMIT,
  topologyCoverage,
  WAKE_LIST_LIMIT,
  type TopologyMessage,
  type TopologyWake,
} from "../topologyTypes";

const invokeMock = vi.fn();
vi.mock("../../../../../lib/tauri", () => ({
  invoke: (...args: unknown[]) => invokeMock(...args),
  isTauriRuntime: () => true,
}));

afterEach(() => {
  cleanup();
  invokeMock.mockReset();
});

const MIN = 60_000;
const HOUR = 60 * MIN;
const ago = (minutes: number) => new Date(Date.now() - minutes * MIN).toISOString();
const IDLE_FILL = "rgba(148, 163, 184, 0.35)";

/** `count` claude → codex messages, one a minute from 30 s ago (the oldest ≈ count minutes back). */
function claudeToCodex(count: number): TopologyMessage[] {
  return Array.from({ length: count }, (_, i) => ({
    id: `m${i}`, from_agent: "claude", to_agent: "codex", kind: "message", status: "done", created_at: ago(i + 0.5), body: `hello ${i}`,
  }));
}

/** `count` wakes for codex, one a minute from 30 s ago; the first ten are pending. */
function codexWakes(count: number): TopologyWake[] {
  return Array.from({ length: count }, (_, i) => ({
    id: `w${i}`, target_agent: "codex", status: i < 10 ? "pending" : "delivered", created_at: ago(i + 0.5), reason: "review",
  }));
}

/** The verifier's probe: Kimi has no loaded message or wake. Defaults: both lists at their caps. */
function probe(messages = claudeToCodex(MESSAGE_LIST_LIMIT), wakes = codexWakes(WAKE_LIST_LIMIT)): DashboardTopologyProps {
  return {
    agents: [
      { id: "claude", display_name: "Claude" },
      { id: "codex", display_name: "Codex" },
      { id: "kimi", display_name: "Kimi" },
    ],
    metrics: [
      { agent_id: "claude", lines_written: 40, tokens_used: 1200, tokens_cached: 300, provider_calls: 7 },
      { agent_id: "codex", lines_written: 10, tokens_used: 800, tokens_cached: 0, provider_calls: 3 },
    ],
    budgets: [],
    tasks: [],
    messages,
    wakes,
  };
}

function setWindow(preset: string) {
  fireEvent.click(within(screen.getByRole("group", { name: "Time window" })).getByRole("button", { name: preset }));
}

function openView(label: string) {
  fireEvent.click(screen.getByRole("button", { name: label }));
}

/** Hover a mark and return its HUD (value text, full text). */
function hud(el: Element): { value: string; text: string } {
  fireEvent.mouseEnter(el);
  const readout = screen.getByTestId("orion-mark-hud");
  const result = { value: within(readout).getByTestId("orion-mark-value").textContent ?? "", text: readout.parentElement?.textContent ?? "" };
  fireEvent.mouseLeave(el);
  return result;
}

const markProvenance = (id: string) => document.querySelector(`[data-mark-id="${id}"]`)?.getAttribute("data-provenance");
const hex = (name: RegExp) => screen.getByRole("gridcell", { name });

describe("listCoverage: the one window-aware rule (#382)", () => {
  const now = Date.parse("2026-12-02T12:00:00Z");
  const at = (ms: number) => ({ created_at: new Date(ms).toISOString() });
  /** `limit` rows: all at `now` except the oldest, at `oldest`. */
  const rows = (limit: number, oldest: number) => [...Array.from({ length: limit - 1 }, () => at(now)), at(oldest)];

  it("a list below its cap is complete in every window", () => {
    for (const preset of ["1h", "24h", "all"] as const) {
      expect(listCoverage(rows(MESSAGE_LIST_LIMIT - 1, now - 30 * 24 * HOUR), MESSAGE_LIST_LIMIT, preset, now)).toEqual({ coverageStart: null, partial: false });
    }
  });

  it("at the cap a window is exact when it starts at or after the oldest loaded row, else partial; `all` is always partial", () => {
    const boundary = rows(WAKE_LIST_LIMIT, now - HOUR);
    expect(listCoverage(boundary, WAKE_LIST_LIMIT, "1h", now)).toEqual({ coverageStart: now - HOUR, partial: false });
    expect(listCoverage(boundary, WAKE_LIST_LIMIT, "24h", now).partial).toBe(true);
    expect(listCoverage(boundary, WAKE_LIST_LIMIT, "all", now).partial).toBe(true);
    expect(listCoverage(rows(WAKE_LIST_LIMIT, now - HOUR + 1), WAKE_LIST_LIMIT, "1h", now).partial).toBe(true);
  });

  it("at the cap with no parseable timestamp, every window is partial", () => {
    const blank = Array.from({ length: MESSAGE_LIST_LIMIT }, () => ({ created_at: "not a time" }));
    for (const preset of ["1h", "30d", "all"] as const) {
      expect(listCoverage(blank, MESSAGE_LIST_LIMIT, preset, now)).toEqual({ coverageStart: Infinity, partial: true });
    }
  });

  it("each list is judged on its own; coverage decides last-seen provenance", () => {
    const c = topologyCoverage(rows(MESSAGE_LIST_LIMIT, now - 3 * HOUR), rows(WAKE_LIST_LIMIT - 1, now - 48 * HOUR), "24h", now);
    expect(c).toEqual({ messagesPartial: true, wakesPartial: false, messagesCoverageStart: now - 3 * HOUR, wakesCoverageStart: null });
    expect(coveredFrom(c, now - 2 * HOUR)).toBe(true);
    expect(coveredFrom(c, now - 4 * HOUR)).toBe(false);
    expect(lastSeenProvenance(c, now - 2 * HOUR)).toBe("measured");
    expect(lastSeenProvenance(c, now - 4 * HOUR)).toBe("estimated");
    expect(lastSeenProvenance(c, null)).toBe("unknown");
    expect(lastSeenProvenance(topologyCoverage([], [], "24h", now), null)).toBe("measured");
  });
});

describe("Dot Field coverage (#382)", () => {
  it("at the cap, a narrow window inside coverage is exact and measured", async () => {
    invokeMock.mockResolvedValue([]);
    render(<DashboardOrionTopology {...probe()} />);
    openView("Dot Field");
    setWindow("1h");
    const counters = screen.getByTestId("dot-field-counters");
    await waitFor(() => expect(counters.textContent).toMatch(/Tool calls: 0\s*measured/));
    expect(counters.textContent).toMatch(/Messages: 60\s*measured/);
    expect(counters.textContent).toMatch(/Wakes: 60\s*measured/);
    expect(counters.textContent).toMatch(/Goals: 0\s*measured/);
    expect(counters.textContent).not.toContain("≥");
    expect(screen.getByTestId("orion-dot-matrix-heatmap").textContent).not.toContain("counts are floors");
    const cells = within(screen.getByTestId("orion-dot-matrix-heatmap")).getAllByRole("gridcell");
    expect(new Set(cells.map((c) => c.getAttribute("data-provenance")))).toEqual(new Set(["measured"]));
  });

  it("at the cap, a window reaching past coverage is partial: floors only where rows may be missing", async () => {
    invokeMock.mockResolvedValue([]);
    render(<DashboardOrionTopology {...probe()} />);
    openView("Dot Field");
    const counters = screen.getByTestId("dot-field-counters");
    await waitFor(() => expect(counters.textContent).toMatch(/Tool calls: 0\s*measured/));
    expect(counters.textContent).toMatch(/Messages: ≥ 200\s*estimated/);
    expect(counters.textContent).toMatch(/Wakes: ≥ 100\s*estimated/);
    expect(screen.getByTestId("orion-dot-matrix-heatmap").textContent).toContain("only the newest messages and wakes are loaded");
    // 24h → hourly buckets. The last hour is inside both lists' coverage (wakes reach ≈ 100 min back); older hours are not.
    expect(markProvenance("claude:23")).toBe("measured");
    expect(hud(document.querySelector('[data-mark-id="claude:23"]')!).value).toBe("60 events");
    expect(markProvenance("claude:0")).toBe("estimated");
    expect(markProvenance("kimi:20")).toBe("estimated");
    expect(hud(document.querySelector('[data-mark-id="kimi:20"]')!).value).toBe("≥ 0 events");
  });
});

describe("Constellation coverage (#382)", () => {
  it("partial: Kimi is neither idle nor quiet, edge counts are floors", () => {
    render(<DashboardOrionTopology {...probe()} />);
    expect(screen.queryByRole("button", { name: "Kimi (idle)" })).toBeNull();
    const kimi = screen.getByRole("button", { name: "Kimi (unknown)" });
    fireEvent.mouseEnter(kimi);
    const graph = screen.getByTestId("orion-constellation-graph");
    expect(graph.textContent).toContain("No loaded events (last 24h; older rows not loaded)");
    expect(graph.textContent).not.toContain("Quiet");
    fireEvent.mouseLeave(kimi);
    expect(graph.textContent).toContain("edge counts are floors");
    const msg = hud(screen.getByRole("button", { name: "Messages: claude to codex" }));
    expect(msg.value).toBe("≥ 200 messages");
    expect(msg.text).toContain("estimated");
    const wake = hud(screen.getByRole("button", { name: "Wakes: hub to codex" }));
    expect(wake.value).toBe("≥ 100 wakes");
  });

  it("exact: in a 1h window inside coverage Kimi is quiet and edge counts are measured", () => {
    render(<DashboardOrionTopology {...probe()} />);
    setWindow("1h");
    const kimi = screen.getByRole("button", { name: "Kimi (idle)" });
    fireEvent.mouseEnter(kimi);
    expect(screen.getByTestId("orion-constellation-graph").textContent).toContain("Quiet (last 1h)");
    fireEvent.mouseLeave(kimi);
    expect(screen.getByTestId("orion-constellation-graph").textContent).not.toContain("floors");
    const msg = hud(screen.getByRole("button", { name: "Messages: claude to codex" }));
    expect(msg.value).toBe("60 messages");
    expect(msg.text).toContain("measured");
    expect(hud(screen.getByRole("button", { name: "Wakes: hub to codex" })).value).toBe("60 wakes");
  });
});

describe("Radar and Rings coverage (#382)", () => {
  it("share of messages and pending wakes are estimated only when the window reaches past coverage", () => {
    render(<DashboardOrionTopology {...probe()} />);
    openView("Radar Comparison");
    expect(markProvenance("claude:messages")).toBe("estimated");
    openView("Radial Arcs");
    expect(markProvenance("wakes")).toBe("estimated");
    fireEvent.mouseEnter(screen.getByRole("button", { name: /^Pending wakes:/ }));
    expect(screen.getByTestId("orion-radial-ring-meter").textContent).toContain("≥ 10 / ≥ 100 wakes");

    setWindow("1h");
    expect(markProvenance("wakes")).toBe("measured");
    fireEvent.mouseEnter(screen.getByRole("button", { name: /^Pending wakes:/ }));
    expect(screen.getByTestId("orion-radial-ring-meter").textContent).toContain("10 / 60 wakes");
    expect(screen.getByTestId("orion-radial-ring-meter").textContent).not.toContain("≥");
    openView("Radar Comparison");
    expect(markProvenance("claude:messages")).toBe("measured");
  });
});

describe("Honeycomb coverage (#382)", () => {
  it("partial: an agent with no loaded event reads unknown, not 0% measured, and is not toned idle", () => {
    render(<DashboardOrionTopology {...probe(claudeToCodex(MESSAGE_LIST_LIMIT), [])} />);
    openView("Honeycomb Matrix");
    expect(screen.queryByRole("gridcell", { name: "Kimi 0%" })).toBeNull();
    const kimi = hex(/^Kimi —$/);
    expect(kimi.getAttribute("data-provenance")).toBe("unknown");
    expect(kimi.querySelector("polygon")?.getAttribute("fill")).not.toBe(IDLE_FILL);
    const readout = hud(kimi);
    expect(readout.value).toBe("—");
    expect(readout.text).toContain("Last event: — (no loaded events)");
    // Claude's newest loaded message is inside coverage: nothing newer can be missing.
    expect(hex(/^Claude \d+%$/).getAttribute("data-provenance")).toBe("measured");
    expect(screen.getByTestId("orion-honeycomb-map").textContent).toContain("an agent with no loaded event reads —");
  });

  it("exact: in a 1h window inside coverage the same agent is 0% measured and idle", () => {
    render(<DashboardOrionTopology {...probe(claudeToCodex(MESSAGE_LIST_LIMIT), [])} />);
    openView("Honeycomb Matrix");
    setWindow("1h");
    const kimi = hex(/^Kimi 0%$/);
    expect(kimi.getAttribute("data-provenance")).toBe("measured");
    expect(kimi.querySelector("polygon")?.getAttribute("fill")).toBe(IDLE_FILL);
    expect(screen.getByTestId("orion-honeycomb-map").textContent).not.toContain("loaded");
  });

  it("in `all` a partial list truncates the span: loaded recency is a floor, missing recency unknown", () => {
    render(<DashboardOrionTopology {...probe(claudeToCodex(MESSAGE_LIST_LIMIT), [])} />);
    openView("Honeycomb Matrix");
    setWindow("all");
    const claude = hex(/^Claude ≥ \d+%$/);
    expect(claude.getAttribute("data-provenance")).toBe("estimated");
    expect(hud(claude).value).toMatch(/^≥ \d+%$/);
    expect(hex(/^Kimi —$/).getAttribute("data-provenance")).toBe("unknown");
    expect(screen.getByTestId("orion-honeycomb-map").textContent).toContain("recency is a floor");
  });

  it("a loaded event older than another list's coverage is only a floor", () => {
    // Messages capped (coverage ≈ 200 min); wakes complete, with Kimi's only wake 10 h ago.
    const wakes: TopologyWake[] = [{ id: "wk", target_agent: "kimi", status: "delivered", created_at: ago(600), reason: "review" }];
    render(<DashboardOrionTopology {...probe(claudeToCodex(MESSAGE_LIST_LIMIT), wakes)} />);
    openView("Honeycomb Matrix");
    const kimi = hex(/^Kimi ≥ \d+%$/);
    expect(kimi.getAttribute("data-provenance")).toBe("estimated");
    expect(hud(kimi).text).toMatch(/Last event: .* or later/);
  });
});

describe("D1 drawer empty state under coverage (#382)", () => {
  it("never says an agent had no messages or wakes when the lists are partial", () => {
    const { unmount } = render(<DashboardOrionTopology {...probe()} />);
    fireEvent.click(screen.getByRole("button", { name: "Kimi (unknown)" }));
    let drawer = screen.getByRole("region", { name: "Event detail drawer" });
    expect(drawer.textContent).toContain("No loaded messages or wakes for kimi in this window");
    expect(drawer.textContent).not.toContain("No messages or wakes");
    unmount();

    render(<DashboardOrionTopology {...probe()} />);
    setWindow("1h");
    fireEvent.click(screen.getByRole("button", { name: "Kimi (idle)" }));
    drawer = screen.getByRole("region", { name: "Event detail drawer" });
    expect(drawer.textContent).toContain("No messages or wakes for kimi in this window.");
  });

  it("resolveDrawerTarget words the agent empty state by the partial flag", () => {
    const mark = { kind: "agent" as const, id: "kimi", label: "Recency", value: null, unit: "%", bucket: "last 24h", provenance: "unknown" as const, target: { kind: "agent" as const, id: "kimi" } };
    const partial = resolveDrawerTarget(mark, [], [], "24h", Date.now(), true);
    expect(partial.kind === "empty" && partial.message).toMatch(/^No loaded messages or wakes for kimi/);
    const exact = resolveDrawerTarget(mark, [], [], "24h", Date.now(), false);
    expect(exact.kind === "empty" && exact.message).toBe("No messages or wakes for kimi in this window.");
  });

  it("the Operations Usage drawer (window `all`) treats a capped list as partial", async () => {
    let messages = claudeToCodex(MESSAGE_LIST_LIMIT);
    invokeMock.mockImplementation((cmd: string) => {
      if (cmd === "hub_list_agent_metrics") return Promise.resolve([{ agent_id: "kimi", lines_written: 1, tokens_used: 10, tokens_cached: 0, provider_calls: 2 }]);
      if (cmd === "hub_list_messages") return Promise.resolve(messages);
      return Promise.resolve([]);
    });
    const kimiOnly = [{ id: "kimi", display_name: "Kimi" }];
    const { unmount } = render(<UsageOrionSection agents={kimiOnly}><UsageSpendBubbles agents={kimiOnly} budgets={[]} /></UsageOrionSection>);
    fireEvent.click(await screen.findByRole("button", { name: /Kimi: 2 calls/ }));
    await waitFor(() => expect(screen.getByRole("region", { name: "Event detail drawer" }).textContent).toContain("No loaded messages or wakes for kimi"));
    unmount();

    messages = claudeToCodex(MESSAGE_LIST_LIMIT - 1);
    render(<UsageOrionSection agents={kimiOnly}><UsageSpendBubbles agents={kimiOnly} budgets={[]} /></UsageOrionSection>);
    fireEvent.click(await screen.findByRole("button", { name: /Kimi: 2 calls/ }));
    await waitFor(() => expect(screen.getByRole("region", { name: "Event detail drawer" }).textContent).toContain("No messages or wakes for kimi in this window."));
  });
});
