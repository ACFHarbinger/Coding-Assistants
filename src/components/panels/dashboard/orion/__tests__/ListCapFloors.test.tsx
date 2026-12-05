import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DashboardOrionTopology, type DashboardTopologyProps } from "../../DashboardOrionTopology";
import { MESSAGE_LIST_LIMIT, WAKE_LIST_LIMIT, type TopologyMessage, type TopologyWake } from "../topologyTypes";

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
const GOALS = 5;
const PENDING_WAKES = 10;

/** `messageCount` in-window rows (the last `GOALS` are goal sends claude → kimi) and `wakeCount` wakes for kimi. */
function props(messageCount: number, wakeCount: number): DashboardTopologyProps {
  const messages: TopologyMessage[] = Array.from({ length: messageCount }, (_, i) => {
    const goal = i >= messageCount - GOALS;
    return {
      id: `m${i}`,
      from_agent: "claude",
      to_agent: goal ? "kimi" : "codex",
      kind: "message",
      status: "done",
      created_at: ago(i + 1),
      body: goal ? `/goal [GOAL] goal ${i}` : `hello ${i}`,
    };
  });
  const wakes: TopologyWake[] = Array.from({ length: wakeCount }, (_, i) => ({
    id: `w${i}`,
    target_agent: "kimi",
    status: i < PENDING_WAKES ? "pending" : "delivered",
    created_at: ago(i + 1),
    reason: "review",
  }));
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

const atCap = () => props(MESSAGE_LIST_LIMIT, WAKE_LIST_LIMIT);
const belowCap = () => props(MESSAGE_LIST_LIMIT - 1, WAKE_LIST_LIMIT - 1);

/** Hover a mark and return its HUD readout (value text, full text). */
function hud(el: Element): { value: string; text: string } {
  fireEvent.mouseEnter(el);
  const readout = screen.getByTestId("orion-mark-hud");
  const result = { value: within(readout).getByTestId("orion-mark-value").textContent ?? "", text: readout.textContent ?? "" };
  fireEvent.mouseLeave(el);
  return result;
}

function provenanceOf(selector: string): string[] {
  return Array.from(document.querySelectorAll(selector)).map((el) => el.getAttribute("data-provenance") ?? "");
}

function openDotField() {
  fireEvent.click(screen.getByRole("button", { name: "Dot Field" }));
  return screen.getByTestId("dot-field-counters");
}

describe("capped Hub lists make every derived count a floor (#382)", () => {
  it("at the cap, the dot field counters read ≥ n estimated, in every window", async () => {
    invokeMock.mockResolvedValue([]);
    render(<DashboardOrionTopology {...atCap()} />);
    const counters = openDotField();
    await waitFor(() => expect(counters.textContent).toMatch(/Tool calls: 0\s*measured/));
    expect(counters.textContent).toMatch(/Messages: ≥ 195\s*estimated/);
    expect(counters.textContent).toMatch(/Wakes: ≥ 100\s*estimated/);
    expect(counters.textContent).toMatch(/Goals: ≥ 5\s*estimated/);
    expect(screen.getByTestId("orion-dot-matrix-heatmap").textContent).toContain("counts are floors");

    for (const preset of ["7d", "30d", "all"]) {
      fireEvent.click(within(screen.getByRole("group", { name: "Time window" })).getByRole("button", { name: preset }));
      expect(counters.textContent, preset).toMatch(/Messages: ≥ 195\s*estimated/);
      expect(counters.textContent, preset).toMatch(/Wakes: ≥ 100\s*estimated/);
    }
    // In `all`, the bucket span starts at the oldest loaded row, so every bucket is a floor too.
    const cells = within(screen.getByTestId("orion-dot-matrix-heatmap")).getAllByRole("gridcell");
    expect(new Set(cells.map((c) => c.getAttribute("data-provenance")))).toEqual(new Set(["estimated"]));
    const busy = cells.find((c) => /^Claude at .*: [1-9]\d* events$/.test(c.getAttribute("aria-label") ?? ""))!;
    const readout = hud(busy);
    expect(readout.value).toMatch(/^≥ \d+ events$/);
    expect(readout.text).toContain("estimated");
  });

  it("below the cap, the dot field counters and buckets stay measured", async () => {
    invokeMock.mockResolvedValue([]);
    render(<DashboardOrionTopology {...belowCap()} />);
    const counters = openDotField();
    await waitFor(() => expect(counters.textContent).toMatch(/Tool calls: 0\s*measured/));
    expect(counters.textContent).toMatch(/Messages: 194\s*measured/);
    expect(counters.textContent).toMatch(/Wakes: 99\s*measured/);
    expect(counters.textContent).toMatch(/Goals: 5\s*measured/);
    expect(counters.textContent).not.toContain("≥");
    expect(screen.getByTestId("orion-dot-matrix-heatmap").textContent).not.toContain("counts are floors");
    const cells = within(screen.getByTestId("orion-dot-matrix-heatmap")).getAllByRole("gridcell");
    expect(new Set(cells.map((c) => c.getAttribute("data-provenance")))).toEqual(new Set(["measured"]));
  });

  it("constellation message, goal, and wake edges are floors only at the cap", () => {
    const { unmount } = render(<DashboardOrionTopology {...atCap()} />);
    let msg = hud(screen.getByRole("button", { name: "Messages: claude to codex" }));
    expect(msg.value).toBe("≥ 195 messages");
    expect(msg.text).toContain("estimated");
    let goal = hud(screen.getByRole("button", { name: "Goals: claude to kimi" }));
    expect(goal.value).toBe("≥ 5 goals");
    expect(goal.text).toContain("estimated");
    let wake = hud(screen.getByRole("button", { name: "Wakes: hub to kimi" }));
    expect(wake.value).toBe("≥ 100 wakes");
    expect(wake.text).toContain("estimated");
    unmount();

    render(<DashboardOrionTopology {...belowCap()} />);
    msg = hud(screen.getByRole("button", { name: "Messages: claude to codex" }));
    expect(msg.value).toBe("194 messages");
    expect(msg.text).toContain("measured");
    goal = hud(screen.getByRole("button", { name: "Goals: claude to kimi" }));
    expect(goal.value).toBe("5 goals");
    expect(goal.text).toContain("measured");
    wake = hud(screen.getByRole("button", { name: "Wakes: hub to kimi" }));
    expect(wake.value).toBe("99 wakes");
    expect(wake.text).toContain("measured");
  });

  it("share of messages and the pending-wakes ring are estimated only at the cap", () => {
    const { unmount } = render(<DashboardOrionTopology {...atCap()} />);
    fireEvent.click(screen.getByRole("button", { name: "Radar Comparison" }));
    expect(new Set(provenanceOf('[data-mark-id="claude:messages"]'))).toEqual(new Set(["estimated"]));
    fireEvent.click(screen.getByRole("button", { name: "Radial Arcs" }));
    expect(new Set(provenanceOf('[data-mark-id="wakes"]'))).toEqual(new Set(["estimated"]));
    fireEvent.mouseEnter(screen.getByRole("button", { name: /^Pending wakes:/ }));
    expect(screen.getByTestId("orion-radial-ring-meter").textContent).toContain("≥ 10 / ≥ 100 wakes");
    unmount();

    render(<DashboardOrionTopology {...belowCap()} />);
    fireEvent.click(screen.getByRole("button", { name: "Radar Comparison" }));
    expect(new Set(provenanceOf('[data-mark-id="claude:messages"]'))).toEqual(new Set(["measured"]));
    fireEvent.click(screen.getByRole("button", { name: "Radial Arcs" }));
    expect(new Set(provenanceOf('[data-mark-id="wakes"]'))).toEqual(new Set(["measured"]));
    fireEvent.mouseEnter(screen.getByRole("button", { name: /^Pending wakes:/ }));
    expect(screen.getByTestId("orion-radial-ring-meter").textContent).toContain("10 / 99 wakes");
    expect(screen.getByTestId("orion-radial-ring-meter").textContent).not.toContain("≥");
  });

  it("the agent filter keeps the floor: the cap applies to the unfiltered list", async () => {
    invokeMock.mockResolvedValue([]);
    render(<DashboardOrionTopology {...atCap()} />);
    act(() => {
      screen.getByRole("button", { name: /^Codex \(/ }).dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, button: 2 }));
    });
    expect(screen.getByTestId("orion-agent-filter").textContent).toContain("Codex");
    const counters = openDotField();
    await waitFor(() => expect(counters.textContent).toMatch(/Tool calls: 0\s*measured/));
    expect(counters.textContent).toMatch(/Messages: ≥ 195\s*estimated/);
    expect(counters.textContent).toMatch(/Wakes: ≥ 0\s*estimated/);
    expect(counters.textContent).toMatch(/Goals: ≥ 0\s*estimated/);
  });
});

describe("scorecard reads (#382)", () => {
  it("a window click does not refetch the scorecard; a data refresh does", async () => {
    invokeMock.mockImplementation((cmd: string) =>
      Promise.resolve(cmd === "hub_get_scorecard" ? { agents: [], harnesses: [], providers: [], aggregation_version: 1, generated_at: "" } : []));
    const scorecardCalls = () => invokeMock.mock.calls.filter(([cmd]) => cmd === "hub_get_scorecard").length;
    const { rerender } = render(<DashboardOrionTopology {...belowCap()} />);
    fireEvent.click(screen.getByRole("button", { name: "Orbital Bubbles" }));
    await waitFor(() => expect(scorecardCalls()).toBe(1));

    const windows = within(screen.getByRole("group", { name: "Time window" }));
    for (const preset of ["7d", "all", "1h", "24h"]) {
      fireEvent.click(windows.getByRole("button", { name: preset }));
      await act(async () => { await Promise.resolve(); });
    }
    expect(scorecardCalls()).toBe(1);

    await new Promise((resolve) => setTimeout(resolve, 2));
    rerender(<DashboardOrionTopology {...belowCap()} />);
    await waitFor(() => expect(scorecardCalls()).toBe(2));
  });
});
