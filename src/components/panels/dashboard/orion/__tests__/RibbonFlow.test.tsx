/**
 * Ribbon Flow (#383): Fan-out and Bowtie render from Hub rows, an empty window
 * shows a chip instead of a zero-width diagram, a ribbon click opens the D1
 * drawer (or the Task Timeline for outbound ribbons), right click filters, and
 * unknown amounts read as an em dash.
 */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getSampleOrionData } from "../../../../common/telemetry/orion";
import { DashboardOrionTopology, type DashboardTopologyProps } from "../../DashboardOrionTopology";
import type { ActivityItem } from "../../types";
import { wakeNamesTask } from "../ribbonFlow";
import { MESSAGE_LIST_LIMIT, type TopologyMessage } from "../topologyTypes";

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

function props(overrides: Partial<DashboardTopologyProps> = {}): DashboardTopologyProps {
  return {
    agents: [
      { id: "claude", display_name: "Claude" },
      { id: "codex", display_name: "Codex" },
    ],
    metrics: [],
    budgets: [],
    tasks: [{ id: "t1", title: "Fix login", status: "running", updated_at: ago(2) }],
    messages: [
      { id: "m1", from_agent: "human", to_agent: "claude", kind: "message", status: "done", created_at: ago(10), body: "start", task_id: "t1" },
      { id: "m2", from_agent: "human", to_agent: "codex", kind: "message", status: "pending", created_at: ago(20), body: "/goal [GOAL] ship it", task_id: "t1" },
      { id: "m3", from_agent: "claude", to_agent: "codex", kind: "wake", status: "done", created_at: ago(5), body: "review please", task_id: "t1" },
      { id: "m4", from_agent: "human", to_agent: "claude", kind: "message", status: "done", created_at: ago(3 * 24 * 60), body: "old", task_id: null },
    ],
    wakes: [
      { id: "w1", target_agent: "codex", status: "delivered", created_at: ago(4), reason: "review", message_id: "m3" },
      { id: "w2", target_agent: "claude", status: "pending", created_at: ago(9), reason: "start", message_id: "m1" },
    ],
    ...overrides,
  };
}

// A command and a file touch from the same audit row share one instant.
const BUILD_AT = ago(2);

function activityItem(overrides: Partial<ActivityItem> = {}): ActivityItem {
  return {
    id: "t1",
    kind: "task",
    title: "Fix login",
    status: "running",
    started_at: ago(30),
    updated_at: ago(1),
    agents: ["claude"],
    commands: [
      { cmdline: ["cargo", "test"], raw: "cargo test", observed_at: ago(3), source: "audit" },
      { cmdline: ["npm", "run", "build"], raw: "npm run build", observed_at: BUILD_AT, source: "audit" },
    ],
    files: [{ path: "src/login.ts", operation: "modify", observed_at: BUILD_AT, status: "ok" }],
    message_count: 3,
    capture_count: 0,
    ...overrides,
  };
}

const ACTIVITY: ActivityItem[] = [activityItem()];

/** `n` filler activity items: the read hits its 200-row limit. */
const filler = (n: number) => Array.from({ length: n }, (_, i) => activityItem({ id: `s${i}`, kind: "work_session", title: `session ${i}` }));

function mockActivity(items: ActivityItem[] | Error = ACTIVITY) {
  invokeMock.mockImplementation((cmd: string) =>
    cmd === "hub_get_activity_view" ? (items instanceof Error ? Promise.reject(items) : Promise.resolve(items)) : Promise.resolve([]));
}

function openRibbon(p = props(), extra: Partial<{ onOpenTask: (id: string) => void }> = {}) {
  render(<DashboardOrionTopology {...p} {...extra} />);
  fireEvent.click(screen.getByRole("button", { name: "Ribbon Flow" }));
}

const legend = () => screen.getByTestId("ribbon-legend").textContent ?? "";
const band = (name: RegExp) => within(screen.getByTestId("ribbon-svg")).getByRole("button", { name });
const setWindow = (preset: string) => fireEvent.click(within(screen.getByRole("group", { name: "Time window" })).getByRole("button", { name: preset }));

describe("Ribbon Flow fan-out (#383)", () => {
  it("splits the owner's in-window messages, goals, and linked wakes toward each agent", () => {
    mockActivity();
    openRibbon();
    expect(screen.getByTestId("orion-ribbon-flow")).toBeTruthy();
    const text = legend();
    expect(text).toMatch(/Claude · Messages: 1 messages\s*measured/);
    expect(text).toMatch(/Claude · Goals: 0 goals\s*measured/);
    expect(text).toMatch(/Claude · Wakes: 1 wakes\s*measured/);
    expect(text).toMatch(/Codex · Messages: 0 messages/);
    expect(text).toMatch(/Codex · Goals: 1 goals\s*measured/);
    // w1 was requested by claude's m3, not by the owner.
    expect(text).toMatch(/Codex · Wakes: 0 wakes\s*measured/);
    // Only non-zero bands are drawn: Claude messages, Claude wakes, Codex goals.
    expect(screen.getAllByTestId("ribbon-band")).toHaveLength(3);
    expect(band(/Goals Owner → Codex: 1 goals \(measured\)/)).toBeTruthy();
  });

  it("all senders counts every inbound row; a task source counts its rows only", () => {
    mockActivity();
    openRibbon();
    const source = screen.getByRole("combobox", { name: "Ribbon source" });
    fireEvent.change(source, { target: { value: "all" } });
    expect(legend()).toMatch(/Codex · Messages: 1 messages/);
    expect(legend()).toMatch(/Codex · Wakes: 1 wakes/);
    fireEvent.change(source, { target: { value: "task:t1" } });
    expect(screen.getByTestId("ribbon-svg").getAttribute("aria-label")).toContain("Fix login");
    expect(legend()).toMatch(/Claude · Wakes: 1 wakes/);
  });

  it("an empty window shows a chip, never a zero-width diagram", () => {
    mockActivity([]);
    const old = props().messages.map((m) => ({ ...m, created_at: ago(3 * 24 * 60) }));
    openRibbon(props({ messages: old, wakes: [] }));
    setWindow("1h");
    const chip = screen.getByTestId("ribbon-empty");
    expect(chip.textContent).toContain("No messages, goals, or wakes from Owner in the last 1h");
    expect(screen.queryByTestId("ribbon-svg")).toBeNull();
  });

  it("left click opens the first listed event in the D1 drawer; right click filters", () => {
    mockActivity();
    openRibbon();
    const claudeMsgs = band(/Messages Owner → Claude/);
    fireEvent.mouseEnter(claudeMsgs);
    expect(screen.getByTestId("ribbon-events").textContent).toContain("message human → claude · done");
    fireEvent.click(claudeMsgs);
    const drawer = screen.getByRole("region", { name: "Event detail drawer" });
    expect(drawer.textContent).toContain("message from human to claude");
    expect(screen.queryByTestId("orion-agent-filter")).toBeNull();

    act(() => { band(/Goals Owner → Codex/).dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, button: 2 })); });
    expect(screen.getByTestId("orion-agent-filter").textContent).toContain("Filtered to Codex");
    expect(legend()).not.toContain("Claude ·");
  });

  it("missing message bodies leave Goals as an em dash with unknown provenance", () => {
    mockActivity();
    const noBodies = props().messages.map(({ body: _body, ...rest }) => rest as TopologyMessage);
    openRibbon(props({ messages: noBodies }));
    expect(legend()).toMatch(/Codex · Goals: —\s*unknown/);
    expect(legend()).toMatch(/Codex · Messages: 1 messages\s*measured/);
  });

  it("at the message cap a ribbon is a ≥ floor in 24h and measured inside coverage", () => {
    mockActivity([]);
    const capped: TopologyMessage[] = Array.from({ length: MESSAGE_LIST_LIMIT }, (_, i) => ({
      id: `c${i}`, from_agent: "human", to_agent: "claude", kind: "message", status: "done", created_at: ago(i + 0.5), body: `n${i}`,
    }));
    openRibbon(props({ messages: capped, wakes: [] }));
    expect(legend()).toMatch(/Claude · Messages: ≥ 200 messages\s*estimated/);
    expect(screen.getByTestId("ribbon-subtitle").textContent).toContain("only the newest messages are loaded");
    setWindow("1h");
    expect(legend()).toMatch(/Claude · Messages: 60 messages\s*measured/);
  });
});

describe("Ribbon Flow stage-dispatch wakes (#383)", () => {
  const wake = (reason: string | null) => ({ id: "w", target_agent: "claude", status: "pending", reason, message_id: null });

  it("matches the Hub's `task <id> <stage>` reason with the id as a whole word", () => {
    expect(wakeNamesTask(wake("task t1 stage 1"), "t1")).toBe(true);
    expect(wakeNamesTask(wake("task t10 stage 1"), "t1")).toBe(false);
    expect(wakeNamesTask(wake("review t1"), "t1")).toBe(false);
    expect(wakeNamesTask(wake(null), "t1")).toBe(false);
  });

  it("a task source and the bowtie count the task's dispatch wakes; the owner source does not", async () => {
    mockActivity();
    const base = props();
    const dispatch = [
      { id: "w3", target_agent: "claude", status: "pending", created_at: ago(6), reason: "task t1 build", message_id: null },
      { id: "w4", target_agent: "claude", status: "pending", created_at: ago(7), reason: "task t10 build", message_id: null },
    ];
    openRibbon(props({ wakes: [...base.wakes, ...dispatch] }));
    expect(legend()).toMatch(/Claude · Wakes: 1 wakes/);
    fireEvent.change(screen.getByRole("combobox", { name: "Ribbon source" }), { target: { value: "task:t1" } });
    expect(legend()).toMatch(/Claude · Wakes: 2 wakes/);
    bowtie();
    await waitFor(() => expect(legend()).toMatch(/Commands run: 2 commands/));
    expect(legend()).toMatch(/Hub wakes · Wakes: 3 wakes/);
  });
});

const bowtie = () => fireEvent.click(within(screen.getByRole("group", { name: "Ribbon layout" })).getByRole("button", { name: "Bowtie" }));

describe("Ribbon Flow bowtie (#383)", () => {
  it("inbound senders enter the task and activity commands and files leave it", async () => {
    mockActivity();
    const onOpenTask = vi.fn();
    openRibbon(props(), { onOpenTask });
    bowtie();
    await waitFor(() => expect(legend()).toMatch(/Commands run · Commands run: 2 commands\s*measured/));
    const text = legend();
    expect(text).toMatch(/Owner · Messages: 1 messages/);
    expect(text).toMatch(/Owner · Goals: 1 goals/);
    expect(text).toMatch(/Claude · Messages: 1 messages/);
    expect(text).toMatch(/Hub wakes · Wakes: 2 wakes/);
    expect(text).toMatch(/Files touched · Files touched: 1 files\s*measured/);

    // Hover lists the underlying events, newest first; left click opens the first one in the drawer.
    const commands = band(/Commands run from Fix login/);
    fireEvent.mouseEnter(commands);
    const events = screen.getByTestId("ribbon-events").textContent ?? "";
    expect(events.indexOf("npm run build")).toBeLessThan(events.indexOf("cargo test"));
    fireEvent.click(commands);
    expect(screen.getByRole("region", { name: "Event detail drawer" }).textContent).toContain("Tool execution: npm run build");
    expect(onOpenTask).not.toHaveBeenCalled();

    fireEvent.click(band(/Files touched from Fix login/));
    expect(screen.getByRole("region", { name: "Event detail drawer" }).textContent).toContain("File modify: src/login.ts");

    fireEvent.click(band(/Messages Claude → Fix login/));
    const drawers = screen.getAllByRole("region", { name: "Event detail drawer" });
    expect(drawers).toHaveLength(1);
    expect(drawers[0].textContent).toContain("wake from claude to codex");
  });

  it("a command with no audit status falls back to the task's timeline", async () => {
    mockActivity([activityItem({ files: [] })]);
    const onOpenTask = vi.fn();
    openRibbon(props(), { onOpenTask });
    bowtie();
    await waitFor(() => expect(legend()).toMatch(/Commands run: 2 commands/));
    fireEvent.click(band(/Commands run from Fix login/));
    expect(onOpenTask).toHaveBeenCalledWith("t1");
  });

  it("an empty window shows a chip in the bowtie too", async () => {
    mockActivity([activityItem({ commands: [], files: [] })]);
    const old = props().messages.map((m) => ({ ...m, created_at: ago(3 * 24 * 60) }));
    openRibbon(props({ messages: old, wakes: [] }));
    bowtie();
    await waitFor(() => expect(invokeMock).toHaveBeenCalledWith("hub_get_activity_view", expect.anything()));
    await waitFor(() => expect(screen.getByTestId("ribbon-empty").textContent).toContain("No messages, wakes, commands, or files for Fix login"));
    expect(screen.queryByTestId("ribbon-svg")).toBeNull();
  });

  it("commands and files are an em dash when the activity read fails", async () => {
    mockActivity(new Error("offline"));
    openRibbon();
    bowtie();
    await waitFor(() => expect(invokeMock).toHaveBeenCalledWith("hub_get_activity_view", expect.anything()));
    expect(legend()).toMatch(/Commands run: —\s*unknown/);
    expect(legend()).toMatch(/Files touched: —\s*unknown/);
    expect(legend()).toMatch(/Owner · Messages: 1 messages\s*measured/);
  });

  it("a truncated activity read gives floors, or an em dash when the task fell outside it", async () => {
    mockActivity([activityItem(), ...filler(199)]);
    openRibbon();
    bowtie();
    await waitFor(() => expect(legend()).toMatch(/Commands run: ≥ 2 commands\s*estimated/));
    expect(legend()).toMatch(/Files touched: ≥ 1 files\s*estimated/);
    cleanup();

    mockActivity(filler(200));
    openRibbon();
    bowtie();
    await waitFor(() => expect(invokeMock).toHaveBeenCalledWith("hub_get_activity_view", expect.anything()));
    await waitFor(() => expect(legend()).toMatch(/Commands run: —\s*unknown/));
    expect(legend()).toMatch(/Files touched: —\s*unknown/);
  });

  it("under the agent filter a shared item's unattributed commands and files are floors", async () => {
    const shared = activityItem({
      agents: ["claude", "codex"],
      commands: [
        { cmdline: ["cargo", "test"], raw: "cargo test", observed_at: ago(3), source: "audit", attribution: "codex" },
        { cmdline: ["ls"], raw: "ls", observed_at: BUILD_AT, source: "audit" },
      ],
    });
    mockActivity([shared]);
    openRibbon();
    bowtie();
    await waitFor(() => expect(legend()).toMatch(/Commands run: 2 commands\s*measured/));
    act(() => { band(/Messages Claude → Fix login/).dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, button: 2 })); });
    expect(screen.getByTestId("orion-agent-filter").textContent).toContain("Filtered to Claude");
    await waitFor(() => expect(legend()).toMatch(/Commands run: ≥ 0 commands\s*estimated/));
    expect(legend()).toMatch(/Files touched: ≥ 0 files\s*estimated/);
  });

  it("missing task ids make the task's inbound amounts unknown, not zero", async () => {
    mockActivity();
    const noTaskIds = props().messages.map(({ task_id: _t, ...rest }) => rest as TopologyMessage);
    openRibbon(props({ messages: noTaskIds }));
    bowtie();
    await waitFor(() => expect(legend()).toMatch(/Commands run: 2 commands/));
    expect(legend()).toMatch(/Senders · Messages: —\s*unknown/);
    expect(legend()).toMatch(/Senders · Wakes: —\s*unknown/);
    fireEvent.click(screen.getByRole("button", { name: "Fan-out" }));
    fireEvent.change(screen.getByRole("combobox", { name: "Ribbon source" }), { target: { value: "task:t1" } });
    expect(legend()).toMatch(/Claude · Messages: —\s*unknown/);
    expect(legend()).toMatch(/Codex · Wakes: —\s*unknown/);
    expect(screen.getByTestId("ribbon-empty").textContent).toContain("amounts marked — are unknown");
    expect(screen.getByTestId("ribbon-empty").textContent).not.toContain("No messages");
    expect(screen.queryByTestId("ribbon-svg")).toBeNull();
  });
});

// Identity strings of every sample chart, read from the generator itself (as in LiveOrionTopology).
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

it("Ribbon Flow shows no sample-data strings in either layout (#383)", async () => {
  mockActivity();
  openRibbon();
  const samples = sampleStrings();
  expect(samples.length).toBeGreaterThan(30);
  const root = screen.getByTestId("orion-ribbon-flow");
  for (const layout of ["Fan-out", "Bowtie"]) {
    fireEvent.click(screen.getByRole("button", { name: layout }));
    await waitFor(() => expect(screen.getAllByTestId("ribbon-band").length).toBeGreaterThan(0));
    const labels = Array.from(root.querySelectorAll("[aria-label]")).map((el) => el.getAttribute("aria-label"));
    const rendered = [root.textContent ?? "", ...labels].join("\n");
    for (const sample of samples) expect(rendered, `${layout} shows sample "${sample}"`).not.toContain(sample);
  }
});

