import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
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
      { id: "m1", from_agent: "claude", to_agent: "codex", kind: "message", status: "done", created_at: ago(10) },
      { id: "m2", from_agent: "codex", to_agent: "claude", kind: "handoff", status: "pending", created_at: ago(20) },
    ],
    wakes: [{ id: "w1", target_agent: "kimi", status: "delivered", created_at: ago(30), reason: "review" }],
    ...overrides,
  };
}

const SAMPLE_STRINGS = [
  "Nexus Coordinator", "Orchestrator v2", "Harness Runner", "99.8%", "98.2%", "Nominal",
  "GPT-4o", "Claude 3.5 Sonnet", "req/s", "Throughput", "Spherical", "Postgres", "Workspace Nexus",
  "Orchestration Ready", "Unavailable", "N/A",
];

describe("live Orion topology (#382)", () => {
  it("switches among the six 2D views and never shows sample marketing numbers", async () => {
    invokeMock.mockResolvedValue([]);
    render(<DashboardOrionTopology {...liveProps()} />);
    const labels = ["Constellation Graph", "Radar Comparison", "Honeycomb Matrix", "Radial Arcs", "Orbital Bubbles", "Dot Field"];
    expect(TOPOLOGY_VIEWS.map((v) => v.label)).toEqual(labels);
    const testIds = ["orion-constellation-graph", "orion-radar-chart", "orion-honeycomb-map", "orion-radial-ring-meter", "orion-orbital-bubble-chart", "orion-dot-matrix-heatmap"];
    for (const [i, label] of labels.entries()) {
      fireEvent.click(screen.getByRole("button", { name: label }));
      expect(screen.getByTestId(testIds[i])).toBeTruthy();
      const text = screen.getByTestId("dashboard-orion-topology").textContent ?? "";
      for (const sample of SAMPLE_STRINGS) expect(text).not.toContain(sample);
    }
    await waitFor(() => expect(invokeMock).toHaveBeenCalledWith("hub_get_activity_view", expect.anything()));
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

  it("dot field footer counts the window and leaves goals unknown", async () => {
    invokeMock.mockResolvedValue([
      { id: "a1", kind: "task", title: "x", status: "failed", started_at: ago(50), updated_at: ago(15), agents: ["claude"], commands: [{ cmdline: ["ls"], raw: "ls", observed_at: ago(15), source: "shell" }], files: [], message_count: 0, capture_count: 0 },
    ]);
    render(<DashboardOrionTopology {...liveProps()} />);
    fireEvent.click(screen.getByRole("button", { name: "Dot Field" }));
    const counters = screen.getByTestId("dot-field-counters");
    await waitFor(() => expect(counters.textContent).toContain("Tool calls: 1"));
    expect(counters.textContent).toContain("Messages: 2");
    expect(counters.textContent).toContain("Wakes: 1");
    expect(counters.textContent).toMatch(/Goals: —\s*unknown/);
  });
});
