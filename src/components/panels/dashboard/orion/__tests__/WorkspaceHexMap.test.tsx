import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getSampleOrionData } from "../../../../common/telemetry/orion";
import { hexSpiral } from "../../../../common/telemetry/orion/OrionWorkspaceHexMap";
import { DashboardOrionTopology, type DashboardTopologyProps } from "../../DashboardOrionTopology";
import type { ActivityItem } from "../../types";
import { activityTargetEvent, activityTargetId } from "../activityEvents";
import { resolveDrawerTarget } from "../timelineEvents";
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

function item(
  id: string,
  workspace: string | null,
  agents: string[],
  files: Array<[string, number]>,
  commands: Array<[string, number, string | null]> = [],
): ActivityItem {
  return {
    id, kind: "work_session", title: id, status: "running", workspace_path: workspace, started_at: ago(120), updated_at: ago(2), agents,
    files: files.map(([path, min]) => ({ path, operation: "file.write", observed_at: ago(min), status: "observed" })),
    commands: commands.map(([raw, min, attribution]) => ({ cmdline: raw.split(" "), raw, observed_at: ago(min), attribution, source: "audit" })),
    message_count: 0, capture_count: 0,
  };
}

// /repo/main: Claude's two in-window touches and one command, plus one touch from a shared Claude+Kimi item.
// /repo/wt/fix: one Codex touch and its newer "npm test" command. The 3-day-old touch is out of the 24h window.
const ACTIVITY: ActivityItem[] = [
  item("s1", "/repo/main", ["claude"], [["/repo/main/src/a.ts", 5], ["/repo/main/src/b.ts", 50], ["/repo/main/src/a.ts", 3 * 24 * 60]], [["cargo test", 6, null]]),
  item("s2", "/repo/wt/fix", ["codex"], [["/repo/wt/fix/src/a.ts", 15]], [["npm test", 2, "codex"]]),
  item("s3", "/repo/main", ["claude", "kimi"], [["/repo/main/src/a.ts", 30]]),
];

function props(overrides: Partial<DashboardTopologyProps> = {}): DashboardTopologyProps {
  return {
    agents: [
      { id: "claude", display_name: "Claude" },
      { id: "codex", display_name: "Codex" },
      { id: "kimi", display_name: "Kimi" },
      { id: "gemini", display_name: "Gemini" },
    ],
    metrics: [], budgets: [], tasks: [],
    messages: [
      { id: "m1", from_agent: "claude", to_agent: "codex", kind: "message", status: "done", created_at: ago(10), body: "hello" },
      { id: "m2", from_agent: "codex", to_agent: "claude", kind: "handoff", status: "pending", created_at: ago(20), body: "take over" },
      { id: "m3", from_agent: "claude", to_agent: "kimi", kind: "message", status: "pending", created_at: ago(40), body: "/goal [GOAL] review" },
      { id: "m4", from_agent: "codex", to_agent: "gemini", kind: "wake", status: "done", created_at: ago(45), body: "wake up" },
      { id: "m5", from_agent: "claude", to_agent: "claude", kind: "message", status: "done", created_at: ago(8), body: "note to self" },
      { id: "m6", from_agent: "claude", to_agent: "codex", kind: "message", status: "done", created_at: ago(3 * 24 * 60), body: "old" },
    ],
    wakes: [{ id: "w1", target_agent: "gemini", status: "delivered", created_at: ago(44), reason: "wake up" }],
    ...overrides,
  };
}

function mockActivity(items: ActivityItem[] | Error) {
  invokeMock.mockImplementation((cmd: string) => {
    if (cmd !== "hub_get_activity_view") return Promise.resolve([]);
    return items instanceof Error ? Promise.reject(items) : Promise.resolve(items);
  });
}

async function openMap(p: DashboardTopologyProps = props()) {
  render(<DashboardOrionTopology {...p} />);
  fireEvent.click(screen.getByRole("button", { name: "Workspace Map" }));
  await waitFor(() => expect(invokeMock).toHaveBeenCalledWith("hub_get_activity_view", expect.anything()));
}

const hexLabels = () => screen.queryAllByTestId("workspace-hex").map((h) => h.getAttribute("aria-label"));
const curveIds = () => screen.queryAllByTestId("workspace-curve").map((c) => c.getAttribute("data-curve-id"));
const callout = (hexId: string) => screen.getAllByTestId("workspace-callout").find((c) => c.getAttribute("data-hex-id") === hexId)!;

describe("workspace hex map (#386)", () => {
  it("is a switcher view whose worktree hexes and counts come from in-window activity rows", async () => {
    mockActivity(ACTIVITY);
    await openMap();
    expect(TOPOLOGY_VIEWS.some((v) => v.id === "workspace-map" && v.needsActivity)).toBe(true);
    await waitFor(() => expect(hexLabels()).toEqual(["/repo/main: 4 events", "/repo/wt/fix: 2 events"]));
    const hexes = screen.getAllByTestId("workspace-hex");
    expect(hexes.map((h) => h.getAttribute("data-provenance"))).toEqual(["measured", "measured"]);
    const filter = invokeMock.mock.calls.find(([cmd]) => cmd === "hub_get_activity_view")![1].filter;
    expect(Date.now() - Date.parse(filter.since)).toBeGreaterThan(23.9 * 3600_000);
    fireEvent.mouseEnter(hexes[0]);
    const readout = screen.getByTestId("workspace-map-readout");
    expect(readout.textContent).toContain("3 file touches · 1 command");
    expect(readout.textContent).toContain("last 24h");
    expect(readout.textContent).toContain("measured");
    expect(screen.getByTestId("orion-workspace-hex-map").querySelector("animate, animateMotion, animateTransform")).toBeNull();
  });

  it("hot files mode ranks file paths by in-window touches and leaves commands out", async () => {
    mockActivity(ACTIVITY);
    await openMap();
    fireEvent.click(screen.getByRole("button", { name: "Hot files" }));
    await waitFor(() => expect(hexLabels()).toEqual([
      "/repo/main/src/a.ts: 2 touches",
      "/repo/wt/fix/src/a.ts: 1 touch",
      "/repo/main/src/b.ts: 1 touch",
    ]));
  });

  it("callouts name the agents that touched each hex, marking shared unattributed rows", async () => {
    mockActivity(ACTIVITY);
    await openMap();
    await waitFor(() => expect(screen.getAllByTestId("workspace-callout")).toHaveLength(2));
    const main = within(callout("worktree:/repo/main"));
    // Claude's three attributed rows plus a shared row that may be Claude's: a floor.
    const claude = main.getByRole("button", { name: "Claude on main: ≥ 3 events" });
    expect(claude.getAttribute("data-provenance")).toBe("estimated");
    const kimi = main.getByRole("button", { name: "Kimi on main: ≥ 0 events (unattributed)" });
    expect(kimi.textContent).toBe("Kimi?");
    expect(within(callout("worktree:/repo/wt/fix")).getAllByRole("button").map((b) => b.textContent)).toEqual(["Codex"]);
    // Kimi's callout opens the shared row that names it, with no agent claimed.
    fireEvent.click(kimi);
    const drawer = screen.getByRole("region", { name: "Event detail drawer" });
    expect(drawer.textContent).toContain("File file.write: /repo/main/src/a.ts");
    expect(drawer.textContent).toContain("unattributed");
    // Claude's callout opens Claude's newest attributed row: the 5-minute-old touch.
    fireEvent.click(claude);
    expect(screen.getByRole("region", { name: "Event detail drawer" }).textContent).not.toContain("unattributed");
  });

  it("curves are in-window message, wake, and goal rows between two agents; agents without a hex get a pin", async () => {
    mockActivity(ACTIVITY);
    await openMap();
    await waitFor(() => expect(curveIds()).toEqual([
      "handoff:claude->codex",
      "handoff:codex->claude",
      "handoff:claude->kimi",
      "handoff:codex->gemini",
    ]));
    expect(screen.getByRole("button", { name: "Claude → Kimi: 1 handoff (1 goal)" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Codex → Gemini: 1 handoff (1 wake send)" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Codex → Claude: 1 handoff (1 handoff message)" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Gemini (no hex in this view): 1 handoff" })).toBeTruthy();
    expect(screen.getByTestId("workspace-map-counters").textContent).toMatch(/Handoffs: 4\s*measured/);
    cleanup();

    mockActivity(ACTIVITY);
    await openMap(props({ messages: props().messages.filter((m) => m.from_agent === m.to_agent) }));
    await waitFor(() => expect(hexLabels()).toHaveLength(2));
    expect(curveIds()).toEqual([]);
    expect(screen.queryAllByTestId("workspace-pin")).toHaveLength(0);
  });

  it("left click opens the D1 drawer for the underlying command, file, or handoff and never filters", async () => {
    mockActivity(ACTIVITY);
    await openMap();
    await waitFor(() => expect(hexLabels()).toHaveLength(2));
    fireEvent.click(screen.getByRole("button", { name: "/repo/wt/fix: 2 events" }));
    let drawer = screen.getByRole("region", { name: "Event detail drawer" });
    expect(drawer.textContent).toContain("Tool execution: npm test");
    fireEvent.click(screen.getByRole("button", { name: "/repo/main: 4 events" }));
    drawer = screen.getByRole("region", { name: "Event detail drawer" });
    expect(drawer.textContent).toContain("File file.write: /repo/main/src/a.ts");
    fireEvent.click(screen.getByRole("button", { name: "Codex → Claude: 1 handoff (1 handoff message)" }));
    expect(screen.getByRole("region", { name: "Event detail drawer" }).textContent).toContain("handoff from codex to claude");
    expect(screen.queryByTestId("orion-agent-filter")).toBeNull();
  });

  it("right click on a callout agent filters the charts to that agent and re-queries activity for it", async () => {
    mockActivity(ACTIVITY);
    await openMap();
    await waitFor(() => expect(hexLabels()).toHaveLength(2));
    const codex = within(callout("worktree:/repo/wt/fix")).getByRole("button", { name: /^Codex on fix/ });
    const evt = new MouseEvent("contextmenu", { bubbles: true, cancelable: true, button: 2 });
    act(() => { codex.dispatchEvent(evt); });
    expect(evt.defaultPrevented).toBe(true);
    expect(screen.getByTestId("orion-agent-filter").textContent).toContain("Codex");
    expect(screen.queryByRole("region", { name: "Event detail drawer" })).toBeNull();
    await waitFor(() => expect(invokeMock).toHaveBeenCalledWith("hub_get_activity_view", { filter: expect.objectContaining({ agent: "codex" }) }));
    // The mock ignores the filter; only Codex's rows may count.
    await waitFor(() => expect(hexLabels()).toEqual(["/repo/wt/fix: 2 events"]));
    expect(curveIds()).toEqual(["handoff:claude->codex", "handoff:codex->claude", "handoff:codex->gemini"]);
    expect(screen.getAllByTestId("workspace-pin").map((p) => p.getAttribute("aria-label"))).toEqual([
      "Claude (no hex in this view): 2 handoffs",
      "Gemini (no hex in this view): 1 handoff",
    ]);
    // Keyboard: Shift+F10 on a pin moves the filter to that agent.
    fireEvent.keyDown(screen.getByRole("button", { name: /^Gemini \(no hex/ }), { key: "F10", shiftKey: true });
    expect(screen.getByTestId("orion-agent-filter").textContent).toContain("Gemini");
  });

  it("under the agent filter a shared item's unattributed rows make the hex a floor", async () => {
    mockActivity(ACTIVITY);
    await openMap();
    await waitFor(() => expect(hexLabels()).toHaveLength(2));
    act(() => { within(callout("worktree:/repo/main")).getByRole("button", { name: /^Kimi on main/ }).dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true })); });
    await waitFor(() => expect(hexLabels()).toEqual(["/repo/main: ≥ 0 events"]));
    expect(screen.getByTestId("workspace-hex").getAttribute("data-provenance")).toBe("estimated");
    expect(within(callout("worktree:/repo/main")).getAllByRole("button").map((b) => b.textContent)).toEqual(["Kimi?"]);
  });

  it("counts become floors when the activity query or the message list is capped", async () => {
    const filler = Array.from({ length: 197 }, (_, i) => item(`f${i}`, "/repo/old", ["claude"], []));
    mockActivity([...ACTIVITY, ...filler]);
    const capped = Array.from({ length: 200 }, (_, i) => ({
      id: `c${i}`, from_agent: "claude", to_agent: "codex", kind: "message", status: "done", created_at: ago(i + 0.5), body: "x",
    }));
    await openMap(props({ messages: capped }));
    await waitFor(() => expect(hexLabels()).toEqual(["/repo/main: ≥ 4 events", "/repo/wt/fix: ≥ 2 events"]));
    expect(screen.getAllByTestId("workspace-hex").map((h) => h.getAttribute("data-provenance"))).toEqual(["estimated", "estimated"]);
    const curve = screen.getByTestId("workspace-curve");
    expect(curve.getAttribute("aria-label")).toBe("Claude → Codex: ≥ 200 handoffs (200 messages)");
    expect(curve.getAttribute("data-provenance")).toBe("estimated");
    expect(screen.getByTestId("workspace-map-counters").textContent).toMatch(/Handoffs: ≥ 200\s*estimated/);
    expect(screen.getByTestId("orion-workspace-hex-map").textContent).toContain("hex counts are floors");

    // In 1h the window starts after the oldest loaded message: the 60 in-window rows are exact.
    fireEvent.click(within(screen.getByRole("group", { name: "Time window" })).getByRole("button", { name: "1h" }));
    await waitFor(() => expect(screen.getByTestId("workspace-curve").getAttribute("aria-label")).toBe("Claude → Codex: 60 handoffs (60 messages)"));
    expect(screen.getByTestId("workspace-curve").getAttribute("data-provenance")).toBe("measured");
  });

  it("caps the map at twelve hexes and counts the rest, and counts events with no workspace path", async () => {
    const many = Array.from({ length: 14 }, (_, i) => item(`w${i}`, `/repo/wt/b${i}`, ["codex"], [[`/repo/wt/b${i}/x.ts`, 5 + i]]));
    mockActivity([...many, item("loose", null, ["claude"], [["/tmp/x", 3]], [["ls", 4, null]])]);
    await openMap();
    await waitFor(() => expect(hexLabels()).toHaveLength(12));
    const counters = screen.getByTestId("workspace-map-counters").textContent;
    expect(counters).toMatch(/More worktrees not drawn: 2\s*measured/);
    expect(counters).toMatch(/Events without a workspace path: 2\s*measured/);
  });

  it("an empty workspace shows an empty-state chip, even with no enrolled agents", async () => {
    mockActivity([item("stale", "/repo/main", ["claude"], [["/repo/main/a.ts", 3 * 24 * 60]])]);
    await openMap();
    await waitFor(() => expect(screen.getByTestId("workspace-map-empty").textContent).toContain("No workspace activity in the last 24h"));
    expect(screen.queryByTestId("orion-workspace-hex-map")).toBeNull();
    cleanup();

    mockActivity([]);
    await openMap(props({ agents: [], messages: [], wakes: [] }));
    await waitFor(() => expect(screen.getByTestId("workspace-map-empty").textContent).toContain("No workspace activity"));
    expect(screen.queryByText("No workspace agents enrolled.")).toBeNull();
    cleanup();

    mockActivity(new Error("hub offline"));
    await openMap();
    await waitFor(() => expect(screen.getByTestId("workspace-map-empty").textContent).toContain("Workspace activity is not loaded"));
  });

  it("never shows sample Orion data", async () => {
    mockActivity(ACTIVITY);
    await openMap();
    await waitFor(() => expect(hexLabels()).toHaveLength(2));
    const s = getSampleOrionData();
    const samples = [
      ...s.honeycombCells.flatMap((c) => [c.label ?? "", c.service ?? ""]),
      ...s.constellationNodes.map((n) => n.label),
      ...s.matrixRows.map((r) => r.label),
    ].filter(Boolean);
    const root = screen.getByTestId("dashboard-orion-topology");
    const rendered = [root.textContent, ...Array.from(root.querySelectorAll("[aria-label]")).map((el) => el.getAttribute("aria-label"))].join("\n");
    for (const sample of samples) expect(rendered).not.toContain(sample);
  });
});

describe("workspace map helpers", () => {
  it("lays hexes out in distinct rings around the centre", () => {
    const cells = hexSpiral(19);
    expect(cells[0]).toEqual([0, 0]);
    expect(new Set(cells.map((c) => c.join(","))).size).toBe(19);
    const ring = (q: number, r: number) => Math.max(Math.abs(q), Math.abs(r), Math.abs(-q - r));
    expect(cells.slice(1, 7).every(([q, r]) => ring(q, r) === 1)).toBe(true);
    expect(cells.slice(7).every(([q, r]) => ring(q, r) === 2)).toBe(true);
  });

  it("resolves activity targets to D1 file and tool events, and reports rows no longer loaded", () => {
    const file = activityTargetEvent(activityTargetId("s3", "file", 0), ACTIVITY)!;
    expect(file).toMatchObject({ event_type: "file", actor: "unattributed", target: "/repo/main/src/a.ts", detail: "Workspace: /repo/main" });
    const cmd = activityTargetEvent(activityTargetId("s2", "command", 0), ACTIVITY)!;
    expect(cmd).toMatchObject({ event_type: "tool", actor: "codex", summary: "Tool execution: npm test" });
    const mark = { kind: "file" as const, id: "x", label: "x", value: 1, unit: "touches", bucket: "last 24h", provenance: "measured" as const, target: { kind: "activity" as const, id: activityTargetId("gone", "file", 0) } };
    expect(resolveDrawerTarget(mark, [], [], "24h", Date.now(), false, ACTIVITY)).toEqual({ kind: "empty", message: "That record is no longer loaded." });
  });
});
