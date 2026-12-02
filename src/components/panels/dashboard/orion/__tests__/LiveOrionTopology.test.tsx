import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getSampleOrionData } from "../../../../common/telemetry/orion";
import { NOC_COLORS } from "../../../../common/telemetry/tokens";
import { DashboardOrionTopology, type DashboardTopologyProps } from "../../DashboardOrionTopology";
import { TOPOLOGY_VIEWS } from "../topologyViews";

const invokeMock = vi.fn();
vi.mock("../../../../../lib/tauri", () => ({
  invoke: (...args: unknown[]) => invokeMock(...args),
  isTauriRuntime: () => true,
}));

afterEach(() => {
  cleanup();
  invokeMock.mockReset();
});

const ago = (minutes: number) => new Date(Date.now() - minutes * 60_000).toISOString();

function liveProps(overrides: Partial<DashboardTopologyProps> = {}): DashboardTopologyProps {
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
    budgets: [{ agent_id: "codex", limit_units: 10, spent_units: 10, paused: true }],
    tasks: [
      { id: "t1", title: "Wire charts", status: "running", updated_at: ago(5) },
      { id: "t2", title: "Old task", status: "completed", updated_at: ago(90) },
    ],
    messages: [
      { id: "m1", from_agent: "claude", to_agent: "codex", kind: "message", status: "done", created_at: ago(10), body: "hello" },
      { id: "m2", from_agent: "codex", to_agent: "claude", kind: "handoff", status: "pending", created_at: ago(20), body: "take over" },
      { id: "m3", from_agent: "claude", to_agent: "kimi", kind: "message", status: "pending", created_at: ago(40), body: "/goal [GOAL] review the charts" },
    ],
    wakes: [{ id: "w1", target_agent: "kimi", status: "delivered", created_at: ago(30), reason: "review" }],
    ...overrides,
  };
}

const LIVE_NAMES = ["Claude", "Codex", "Kimi"];

// Identity strings of every sample chart, read from the generator itself so new sample data is covered too.
// Sample column labels ("00:00", ...) are left out: live hour buckets can share them.
function sampleStrings(): string[] {
  const s = getSampleOrionData();
  return [
    ...s.radarSeries.map((x) => x.name),
    ...s.constellationNodes.flatMap((n) => [n.label, n.role ?? "", n.metric ?? ""]),
    ...s.orbitalBubbles.flatMap((b) => [b.label, b.category ?? ""]),
    ...s.honeycombCells.flatMap((c) => [c.label ?? "", c.service ?? ""]),
    ...s.matrixRows.map((r) => r.label),
    ...s.radialRings.flatMap((r) => [r.label, r.valueText ?? "", r.detail ?? ""]),
  ].filter((v) => v.length > 0);
}

/** Visible text plus every aria-label: sample hex services only show up in aria-labels. */
function renderedStrings(root: HTMLElement): string {
  const labels = Array.from(root.querySelectorAll("[aria-label]")).map((el) => el.getAttribute("aria-label"));
  return [root.textContent ?? "", ...labels].join("\n");
}

function dotRows(): Map<string, number> {
  const totals = new Map<string, number>();
  for (const cell of within(screen.getByTestId("orion-dot-matrix-heatmap")).getAllByRole("gridcell")) {
    const match = /^(.*) at .*: (\d+) events$/.exec(cell.getAttribute("aria-label") ?? "");
    if (match) totals.set(match[1], (totals.get(match[1]) ?? 0) + Number(match[2]));
  }
  return totals;
}

function hexAgents(): string[] {
  return within(screen.getByTestId("orion-honeycomb-map")).getAllByRole("gridcell")
    .map((cell) => cell.getAttribute("aria-label") ?? "")
    .filter((label) => !label.startsWith("Cell ["))
    .map((label) => label.replace(/ \d+%$/, ""));
}

function rightClick(el: Element) {
  act(() => { el.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, button: 2 })); });
}

describe("live Orion topology (#382)", () => {
  it("switches among the six 2D views and never shows sample marketing numbers", async () => {
    invokeMock.mockResolvedValue([]);
    render(<DashboardOrionTopology {...liveProps()} />);
    const labels = ["Constellation Graph", "Radar Comparison", "Honeycomb Matrix", "Radial Arcs", "Orbital Bubbles", "Dot Field", "Ribbon Flow"];
    expect(TOPOLOGY_VIEWS.map((v) => v.label)).toEqual(labels);
    const testIds = ["orion-constellation-graph", "orion-radar-chart", "orion-honeycomb-map", "orion-radial-ring-meter", "orion-orbital-bubble-chart", "orion-dot-matrix-heatmap", "orion-ribbon-flow"];
    const samples = sampleStrings();
    expect(samples.length).toBeGreaterThan(30);
    for (const [i, label] of labels.entries()) {
      fireEvent.click(screen.getByRole("button", { name: label }));
      expect(screen.getByTestId(testIds[i])).toBeTruthy();
      const rendered = renderedStrings(screen.getByTestId("dashboard-orion-topology"));
      for (const sample of samples) expect(rendered, `${label} shows sample "${sample}"`).not.toContain(sample);
    }
    await waitFor(() => expect(invokeMock).toHaveBeenCalledWith("hub_get_activity_view", expect.anything()));
  });

  it("dot field rows are the live agents and their in-window events", () => {
    invokeMock.mockResolvedValue([]);
    render(<DashboardOrionTopology {...liveProps()} />);
    fireEvent.click(screen.getByRole("button", { name: "Dot Field" }));
    // Claude: m1, m2, m3 · Codex: m1, m2 · Kimi: m3, w1.
    expect(Object.fromEntries(dotRows())).toEqual({ Claude: 3, Codex: 2, Kimi: 2 });
  });

  it("honeycomb hexes are the live agents and arcs are real handoffs only", () => {
    const { unmount } = render(<DashboardOrionTopology {...liveProps()} />);
    fireEvent.click(screen.getByRole("button", { name: "Honeycomb Matrix" }));
    expect(hexAgents()).toEqual(LIVE_NAMES);
    const arcs = screen.getAllByTestId("hex-trajectory");
    expect(arcs.map((a) => a.getAttribute("data-trajectory-id"))).toEqual(["handoff:codex->claude"]);
    unmount();

    const noHandoff = liveProps().messages.map((m) => ({ ...m, kind: "message" }));
    render(<DashboardOrionTopology {...liveProps({ messages: noHandoff })} />);
    fireEvent.click(screen.getByRole("button", { name: "Honeycomb Matrix" }));
    expect(screen.queryAllByTestId("hex-trajectory")).toHaveLength(0);
  });

  it("honeycomb status tone decides colour and the Alert filter", () => {
    render(<DashboardOrionTopology {...liveProps({ messages: [], wakes: [] })} />);
    fireEvent.click(screen.getByRole("button", { name: "Honeycomb Matrix" }));
    const fill = (name: string) => screen.getByRole("gridcell", { name: new RegExp(`^${name} `) }).querySelector("polygon")?.getAttribute("fill");
    // Codex is paused with no in-window events: intensity 0, still crit.
    expect(screen.getByRole("gridcell", { name: "Codex 0%" })).toBeTruthy();
    expect(fill("Codex")).toBe(NOC_COLORS.crit);
    fireEvent.click(screen.getByRole("button", { name: "alert" }));
    expect(hexAgents()).toEqual(["Codex"]);
    fireEvent.click(screen.getByRole("button", { name: "active" }));
    expect(hexAgents()).toEqual(["Codex"]);
  });

  it("a recent but healthy agent is not painted as an alert", () => {
    render(<DashboardOrionTopology {...liveProps()} />);
    fireEvent.click(screen.getByRole("button", { name: "Honeycomb Matrix" }));
    const claude = screen.getByRole("gridcell", { name: /^Claude \d+%$/ });
    expect(Number(/(\d+)%$/.exec(claude.getAttribute("aria-label") ?? "")?.[1])).toBeGreaterThanOrEqual(85);
    expect(claude.querySelector("polygon")?.getAttribute("fill")).toBe(NOC_COLORS.purple);
    fireEvent.click(screen.getByRole("button", { name: "alert" }));
    expect(hexAgents()).toEqual(["Codex"]);
  });

  it("defaults to the 24h window with the five Activity presets", () => {
    render(<DashboardOrionTopology {...liveProps()} />);
    const group = screen.getByRole("group", { name: "Time window" });
    expect(within(group).getAllByRole("button").map((b) => b.textContent)).toEqual(["1h", "24h", "7d", "30d", "all"]);
    expect(within(group).getByRole("button", { name: "24h" }).getAttribute("aria-pressed")).toBe("true");
  });

  it("left click opens the D1 drawer and does not filter", () => {
    render(<DashboardOrionTopology {...liveProps()} />);
    fireEvent.click(screen.getByRole("button", { name: "Kimi (cyan)" }));
    const drawer = screen.getByRole("region", { name: "Event detail drawer" });
    expect(drawer.textContent).toContain("Wake for kimi");
    expect(drawer.textContent).toContain("review");
    expect(screen.queryByTestId("orion-agent-filter")).toBeNull();
  });

  it("right click filters the other charts to that agent and does not open the drawer", () => {
    render(<DashboardOrionTopology {...liveProps()} />);
    const node = screen.getByRole("button", { name: "Kimi (cyan)" });
    const evt = new MouseEvent("contextmenu", { bubbles: true, cancelable: true, button: 2 });
    act(() => { node.dispatchEvent(evt); });
    expect(evt.defaultPrevented).toBe(true);
    expect(screen.getByTestId("orion-agent-filter").textContent).toContain("Kimi");
    expect(screen.queryByRole("region", { name: "Event detail drawer" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Orbital Bubbles" }));
    // Kimi has no metrics, so the filtered bubble set is empty; Claude is gone.
    expect(screen.queryByText("Claude")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Clear agent filter" }));
    expect(screen.getAllByText("Claude").length).toBeGreaterThan(0);
  });

  it("shows provenance on hover and an em dash for unknown values", () => {
    render(<DashboardOrionTopology {...liveProps()} />);
    fireEvent.mouseEnter(screen.getByRole("button", { name: "Claude (cyan)" }));
    let hud = screen.getByTestId("orion-mark-hud");
    expect(within(hud).getByTestId("orion-mark-value").textContent).toBe("7 calls");
    expect(hud.textContent).toContain("measured");
    expect(hud.textContent).toContain("lifetime");
    fireEvent.mouseLeave(screen.getByRole("button", { name: "Claude (cyan)" }));
    fireEvent.mouseEnter(screen.getByRole("button", { name: "Kimi (cyan)" }));
    hud = screen.getByTestId("orion-mark-hud");
    expect(within(hud).getByTestId("orion-mark-value").textContent).toBe("—");
    expect(hud.textContent).toContain("unknown");
  });

  it("task marks open the Task Timeline for that task", () => {
    const onOpenTask = vi.fn();
    render(<DashboardOrionTopology {...liveProps()} onOpenTask={onOpenTask} />);
    fireEvent.click(screen.getByRole("button", { name: "Honeycomb Matrix" }));
    fireEvent.click(screen.getByRole("button", { name: "Open tasks" }));
    fireEvent.click(screen.getByRole("gridcell", { name: /Wire charts/ }));
    expect(onOpenTask).toHaveBeenCalledWith("t1");
  });

  it("dot field footer counts messages, wakes, goals, and tool calls in the window", async () => {
    invokeMock.mockResolvedValue([
      activityItem("a1", ["claude"], [ago(15)], { status: "failed" }),
    ]);
    render(<DashboardOrionTopology {...liveProps()} />);
    fireEvent.click(screen.getByRole("button", { name: "Dot Field" }));
    const counters = screen.getByTestId("dot-field-counters");
    await waitFor(() => expect(counters.textContent).toContain("Tool calls: 1"));
    expect(counters.textContent).toMatch(/Messages: 2\s*measured/);
    expect(counters.textContent).toMatch(/Wakes: 1\s*measured/);
    expect(counters.textContent).toMatch(/Goals: 1\s*measured/);
  });

  it("goal counter is unknown when message bodies are not loaded", () => {
    invokeMock.mockResolvedValue([]);
    const noBodies = liveProps().messages.map(({ body: _body, ...m }) => m);
    render(<DashboardOrionTopology {...liveProps({ messages: noBodies })} />);
    fireEvent.click(screen.getByRole("button", { name: "Dot Field" }));
    expect(screen.getByTestId("dot-field-counters").textContent).toMatch(/Goals: —\s*unknown/);
  });

  it("constellation draws goal sends as their own edges", () => {
    render(<DashboardOrionTopology {...liveProps()} />);
    const goal = screen.getByRole("button", { name: "Goals: claude to kimi" });
    fireEvent.mouseEnter(goal);
    const hud = screen.getByTestId("orion-mark-hud");
    expect(within(hud).getByTestId("orion-mark-value").textContent).toBe("1 goals");
    expect(hud.textContent).toContain("measured");
    // The goal row is not also counted on a message edge.
    expect(screen.queryByRole("button", { name: "Messages: claude to kimi" })).toBeNull();
    fireEvent.click(goal);
    expect(screen.getByRole("region", { name: "Event detail drawer" }).textContent).toContain("claude to kimi");
  });

  it("the agent filter narrows the tool-call counter and the activity query", async () => {
    invokeMock.mockResolvedValue([activityItem("a1", ["claude"], [ago(5), ago(6), ago(7)])]);
    render(<DashboardOrionTopology {...liveProps({
      agents: [{ id: "claude", display_name: "Claude" }, { id: "codex", display_name: "Codex" }],
      messages: [{ id: "m9", from_agent: "codex", to_agent: "claude", kind: "message", status: "done", created_at: ago(10), body: "hi" }],
      wakes: [],
    })} />);
    rightClick(screen.getByRole("button", { name: /^Codex \(/ }));
    fireEvent.click(screen.getByRole("button", { name: "Dot Field" }));
    await waitFor(() => expect(invokeMock).toHaveBeenCalledWith("hub_get_activity_view", { filter: expect.objectContaining({ agent: "codex" }) }));
    const counters = screen.getByTestId("dot-field-counters");
    // The mocked response ignores the filter; Claude's three commands must still not count for Codex.
    await waitFor(() => expect(counters.textContent).toMatch(/Tool calls: 0\s*measured/));
    expect(counters.textContent).toContain("Messages: 1");
    expect([...dotRows().keys()]).toEqual(["Codex"]);
  });

  it("under the agent filter a shared item's unattributed commands make the counter a floor", async () => {
    invokeMock.mockResolvedValue([activityItem("a1", ["claude", "codex"], [ago(5), ago(6)], { attributions: ["codex", null] })]);
    render(<DashboardOrionTopology {...liveProps()} />);
    rightClick(screen.getByRole("button", { name: /^Codex \(/ }));
    fireEvent.click(screen.getByRole("button", { name: "Dot Field" }));
    await waitFor(() => expect(screen.getByTestId("dot-field-counters").textContent).toMatch(/Tool calls: ≥ 1\s*estimated/));
    // Codex row: m1, m2, plus its one attributed command.
    expect(Object.fromEntries(dotRows())).toEqual({ Codex: 3 });
  });

  it("in the all window, old tool calls land in a bucket as well as the footer", async () => {
    invokeMock.mockResolvedValue([activityItem("a1", ["claude"], [ago(3 * 24 * 60)])]);
    render(<DashboardOrionTopology {...liveProps()} />);
    fireEvent.click(screen.getByRole("button", { name: "Dot Field" }));
    fireEvent.click(within(screen.getByRole("group", { name: "Time window" })).getByRole("button", { name: "all" }));
    await waitFor(() => expect(screen.getByTestId("dot-field-counters").textContent).toContain("Tool calls: 1"));
    expect(dotRows().get("Claude")).toBe(4);
  });

  it("the bubble side readout is the agent's scorecard row", async () => {
    invokeMock.mockImplementation((cmd: string) => cmd === "hub_get_scorecard"
      ? Promise.resolve({ agents: [{
        agent_id: "claude", display_name: "Claude", open_security_events: [], budget_paused: false, provenance: "measured",
        tokens: { value: 4321, provenance: "estimated", unit: "tokens" },
        cost: { value: null, provenance: "unknown", unit: "currency" },
        task_count: { value: 6, provenance: "measured", unit: "tasks" },
      }], harnesses: [], providers: [], aggregation_version: 1, generated_at: "" })
      : Promise.resolve([]));
    render(<DashboardOrionTopology {...liveProps()} />);
    fireEvent.click(screen.getByRole("button", { name: "Orbital Bubbles" }));
    await waitFor(() => expect(invokeMock).toHaveBeenCalledWith("hub_get_scorecard", { callerAgentId: null }));
    fireEvent.mouseEnter(screen.getByRole("button", { name: /Claude: 7 calls/ }));
    const readout = screen.getByTestId("bubble-readout");
    await waitFor(() => expect(readout.textContent).toMatch(/Tasks\s*6 tasks\s*measured/));
    expect(readout.textContent).toContain("Claude · scorecard");
    expect(readout.textContent).toMatch(/Tokens\s*4,321 tokens\s*estimated/);
    expect(readout.textContent).toMatch(/Cost\s*unknown/);
    expect(readout.textContent).not.toContain("$");
    expect(readout.textContent).not.toContain("Lines written");
  });
});

function activityItem(
  id: string,
  agents: string[],
  observed: string[],
  opts: { status?: string; attributions?: Array<string | null> } = {},
) {
  return {
    id, kind: "task", title: id, status: opts.status ?? "running", started_at: ago(60), updated_at: ago(5), agents,
    commands: observed.map((at, i) => ({ cmdline: ["ls"], raw: "ls", observed_at: at, attribution: opts.attributions?.[i] ?? null, source: "shell" })),
    files: [], message_count: 0, capture_count: 0,
  };
}
