/**
 * Ribbon flow (#383): fan-out and bowtie from Hub rows, an empty-state chip
 * for empty windows, the D1 drawer on a ribbon click, and em dashes (never a
 * fake total) for unknown amounts.
 */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DashboardOrionTopology, type DashboardTopologyProps } from "../../DashboardOrionTopology";
import { wakeFromSource, wakeNamesTask } from "../ribbonFlow";
import { MESSAGE_LIST_LIMIT, type TopologyMessage } from "../topologyTypes";

const invokeMock = vi.fn();
vi.mock("../../../../../lib/tauri", () => ({
  invoke: (...args: unknown[]) => invokeMock(...args),
  isTauriRuntime: () => true,
}));

afterEach(() => {
  cleanup();
  invokeMock.mockReset();
  vi.unstubAllGlobals();
});

const ago = (minutes: number) => new Date(Date.now() - minutes * 60_000).toISOString();

function props(overrides: Partial<DashboardTopologyProps> = {}): DashboardTopologyProps {
  return {
    agents: [
      { id: "claude", display_name: "Claude" },
      { id: "codex", display_name: "Codex" },
      { id: "kimi", display_name: "Kimi" },
    ],
    metrics: [],
    budgets: [],
    tasks: [
      { id: "t2", title: "Old task", status: "completed", updated_at: ago(600) },
      { id: "t1", title: "Wire charts", status: "running", updated_at: ago(5) },
    ],
    messages: [
      { id: "h1", from_agent: "human", to_agent: "claude", kind: "message", status: "done", created_at: ago(10), body: "please wire the ribbons", task_id: "t1" },
      { id: "h2", from_agent: "human", to_agent: "claude", kind: "message", status: "pending", created_at: ago(20), body: "/goal [GOAL] ship ribbons", task_id: null },
      { id: "h3", from_agent: "human", to_agent: "codex", kind: "message", status: "done", created_at: ago(30), body: "review", task_id: "t1" },
      { id: "c1", from_agent: "claude", to_agent: "codex", kind: "handoff", status: "pending", created_at: ago(15), body: "take over", task_id: "t1" },
      { id: "old", from_agent: "human", to_agent: "kimi", kind: "message", status: "done", created_at: ago(3 * 24 * 60), body: "old", task_id: null },
    ],
    wakes: [
      { id: "w1", target_agent: "claude", status: "delivered", created_at: ago(11), reason: "tagged send: wire", message_id: "h1" },
      { id: "w2", target_agent: "codex", status: "pending", created_at: ago(25), reason: "task t1 stage 1", message_id: null },
    ],
    ...overrides,
  };
}

const command = (raw: string, minutes: number, attribution: string | null, source = "audit") =>
  ({ cmdline: raw.split(" "), raw, observed_at: ago(minutes), attribution, source });

const TASK_ITEM = {
  id: "t1", kind: "task", title: "Wire charts", status: "running", started_at: ago(60), updated_at: ago(5), agents: ["claude", "codex"],
  commands: [command("npm test", 5, "claude"), command("cargo build", 6, "codex"), command("ls", 7, null, "capture"), command("old cmd", 3 * 24 * 60, "claude")],
  files: [{ path: "src/a.ts", operation: "file.write", observed_at: ago(8), status: "allowed" }],
  message_count: 3, capture_count: 0,
};

function withActivity(items: unknown[] | Error) {
  invokeMock.mockImplementation((cmd: string) => cmd !== "hub_get_activity_view" ? Promise.resolve([]) : items instanceof Error ? Promise.reject(items) : Promise.resolve(items));
}

function openRibbons(overrides: Partial<DashboardTopologyProps> = {}) {
  render(<DashboardOrionTopology {...props(overrides)} />);
  fireEvent.click(screen.getByRole("button", { name: "Ribbon Flow" }));
}

const ribbons = (side?: "left" | "right") => screen.queryAllByTestId("ribbon")
  .filter((r) => !side || r.getAttribute("data-ribbon-side") === side)
  .map((r) => r.getAttribute("aria-label"));
const ribbon = (name: string) => screen.getByRole("button", { name });
const drawerText = () => screen.getByRole("region", { name: "Event detail drawer" }).textContent ?? "";
const setWindow = (preset: string) => fireEvent.click(within(screen.getByRole("group", { name: "Time window" })).getByRole("button", { name: preset }));
const rightClick = (el: Element) => act(() => { el.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, button: 2 })); });

describe("ribbon flow (#383)", () => {
  it("fan-out splits the owner's in-window messages, goals, and wakes into one ribbon per agent", () => {
    withActivity([]);
    openRibbons();
    // Claude: h1, goal h2, and w1 (triggered by h1). Codex: h3 (w2 is a task dispatch, not the owner's). Kimi's send is 3 days old.
    expect(ribbons()).toEqual(["Owner → Claude: 3 events", "Owner → Codex: 1 events"]);
    expect(ribbon("Owner → Claude: 3 events").getAttribute("data-provenance")).toBe("measured");
    expect(screen.getByTestId("ribbon-hub").getAttribute("aria-label")).toBe("Owner: 4 events");
    expect(screen.getByTestId("ribbon-legend").textContent).toContain("No traffic (last 24h): Kimi");
  });

  it("hover lists the ribbon's events newest first with its breakdown and provenance", () => {
    withActivity([]);
    openRibbons();
    fireEvent.mouseEnter(ribbon("Owner → Claude: 3 events"));
    const hud = screen.getByTestId("ribbon-hud");
    expect(within(hud).getByTestId("orion-mark-value").textContent).toBe("3 events");
    expect(hud.textContent).toContain("last 24h");
    expect(within(hud).getByTestId("ribbon-parts").textContent).toMatch(/Messages\s*1\s*measured\s*Goals\s*1\s*measured\s*Wakes\s*1\s*measured/);
    const rows = within(hud).getAllByRole("listitem").map((li) => li.textContent ?? "");
    expect(rows).toHaveLength(3);
    expect(rows[0]).toContain("message Owner → Claude: please wire the ribbons");
    expect(rows[1]).toContain("wake for Claude: tagged send: wire");
    expect(rows[2]).toContain("goal Owner → Claude: ship ribbons");
  });

  it("left click opens the first listed event in the D1 drawer and does not filter", () => {
    withActivity([]);
    openRibbons();
    fireEvent.click(ribbon("Owner → Claude: 3 events"));
    expect(drawerText()).toContain("message from human to claude");
    expect(screen.queryByTestId("orion-agent-filter")).toBeNull();
    fireEvent.keyDown(ribbon("Owner → Codex: 1 events"), { key: "Enter" });
    expect(drawerText()).toContain("message from human to codex");
  });

  it("right click filters the charts to the ribbon's agent and does not open the drawer", () => {
    withActivity([]);
    openRibbons();
    rightClick(ribbon("Owner → Codex: 1 events"));
    expect(screen.getByTestId("orion-agent-filter").textContent).toContain("Codex");
    expect(screen.queryByRole("region", { name: "Event detail drawer" })).toBeNull();
    expect(ribbons()).toEqual(["Owner → Codex: 1 events"]);
  });

  it("fan-out from a task follows task_id and the Hub's task wake rule", () => {
    withActivity([]);
    openRibbons();
    fireEvent.change(screen.getByRole("combobox", { name: "Ribbon source" }), { target: { value: "t1" } });
    // Codex: h3, c1, and w2 (reason "task t1 …"). Claude: h1 and w1 (its message h1 is a t1 message).
    expect(ribbons()).toEqual(["Wire charts → Codex: 3 events", "Wire charts → Claude: 2 events"]);
    expect(screen.getByTestId("ribbon-hub").getAttribute("aria-label")).toBe("Wire charts: 5 events");
  });

  it("bowtie: inbound sends enter the task, commands run and files touched leave it", async () => {
    withActivity([TASK_ITEM]);
    openRibbons();
    fireEvent.click(screen.getByRole("button", { name: "Bowtie" }));
    expect(ribbons("left")).toEqual(["Hub wakes → Wire charts: 2 events", "Owner → Wire charts: 2 events", "Claude → Wire charts: 1 events"]);
    // The shared item's file and the unattributed `ls` have no single owner; the 3-day-old command is outside 24h.
    await waitFor(() => expect(ribbons("right")).toEqual([
      "Wire charts → Unattributed: 2 events", "Wire charts → Claude: 1 events", "Wire charts → Codex: 1 events",
    ]));
    fireEvent.mouseEnter(ribbon("Wire charts → Unattributed: 2 events"));
    expect(within(screen.getByTestId("ribbon-hud")).getByTestId("ribbon-parts").textContent).toMatch(/Commands run\s*1\s*measured\s*Files touched\s*1\s*measured/);
    fireEvent.click(ribbon("Wire charts → Claude: 1 events"));
    expect(drawerText()).toContain("Tool execution: npm test");
    fireEvent.click(ribbon("Wire charts → Unattributed: 2 events"));
    expect(drawerText()).toContain("Tool execution: ls");
    expect(drawerText()).toContain("not confirmed by the audit log");
    fireEvent.click(ribbon("Hub wakes → Wire charts: 2 events"));
    expect(drawerText()).toContain("Wake for claude");
  });

  it("empty windows show an empty-state chip, not a zero-width diagram", async () => {
    withActivity([]);
    openRibbons({ messages: [props().messages[4]], wakes: [] });
    const panel = screen.getByTestId("orion-ribbon-flow");
    expect(within(panel).getByTestId("ribbon-empty").textContent).toMatch(/No messages, goals, or wakes from Owner \(last 24h\)\.\s*measured/);
    expect(within(panel).queryByRole("img")).toBeNull();
    expect(ribbons()).toEqual([]);
    fireEvent.click(screen.getByRole("button", { name: "Bowtie" }));
    await waitFor(() => expect(within(panel).getAllByTestId("ribbon-empty").map((c) => c.textContent)).toEqual([
      "No messages, goals, or wakes for this task (last 24h).measured",
      "No commands run or files touched (last 24h).measured",
    ]));
    expect(within(panel).queryByRole("img")).toBeNull();
  });

  it("unknown amounts are an em dash, not a fake total", async () => {
    withActivity(new Error("hub offline"));
    const noBodies = props().messages.map(({ body: _body, ...m }) => m);
    openRibbons({ messages: noBodies });
    fireEvent.mouseEnter(ribbon("Owner → Claude: 3 events"));
    expect(within(screen.getByTestId("ribbon-hud")).getByTestId("ribbon-parts").textContent).toMatch(/Messages \(may include goals\)\s*2\s*measured\s*Goals\s*—\s*unknown/);
    fireEvent.click(screen.getByRole("button", { name: "Bowtie" }));
    await waitFor(() => expect(invokeMock).toHaveBeenCalledWith("hub_get_activity_view", expect.anything()));
    expect(screen.getByTestId("ribbon-empty").textContent).toMatch(/Commands run and files touched: — \(activity not loaded\)\.\s*unknown/);
    expect(ribbons("right")).toEqual([]);
    fireEvent.mouseEnter(screen.getByTestId("ribbon-hub"));
    expect(within(screen.getByTestId("ribbon-hud")).getByTestId("ribbon-parts").textContent).toMatch(/Commands run\s*—\s*unknown\s*Files touched\s*—\s*unknown/);
  });

  it("at the message cap widths are floors, and a window inside coverage stays measured", () => {
    withActivity([]);
    const owner: TopologyMessage[] = Array.from({ length: MESSAGE_LIST_LIMIT }, (_, i) => ({
      id: `o${i}`, from_agent: "human", to_agent: "claude", kind: "message", status: "done", created_at: ago(i + 0.5), body: `hi ${i}`,
    }));
    openRibbons({ messages: owner, wakes: [] });
    expect(ribbons()).toEqual(["Owner → Claude: ≥ 200 events"]);
    expect(ribbon("Owner → Claude: ≥ 200 events").getAttribute("data-provenance")).toBe("estimated");
    expect(screen.getByTestId("orion-ribbon-flow").textContent).toContain("only the newest messages are loaded");
    expect(screen.getByTestId("ribbon-legend").textContent).toContain("No loaded events (older rows not loaded): Codex, Kimi");
    setWindow("1h");
    expect(ribbons()).toEqual(["Owner → Claude: 60 events"]);
    expect(ribbon("Owner → Claude: 60 events").getAttribute("data-provenance")).toBe("measured");
  });

  it("an empty fan-out over a partial list says the rows are not loaded, not that there were none", () => {
    withActivity([]);
    const others: TopologyMessage[] = Array.from({ length: MESSAGE_LIST_LIMIT }, (_, i) => ({
      id: `x${i}`, from_agent: "claude", to_agent: "codex", kind: "message", status: "done", created_at: ago(i + 0.5), body: "x",
    }));
    openRibbons({ messages: others, wakes: [] });
    const chip = screen.getByTestId("ribbon-empty").textContent ?? "";
    expect(chip).toContain("No loaded messages, goals, or wakes from Owner (last 24h). Only the newest messages are loaded");
    expect(chip).toMatch(/unknown$/);
  });

  it("under the agent filter, a shared task's unowned commands and files make the agent's outbound ribbon a floor", async () => {
    withActivity([TASK_ITEM]);
    openRibbons();
    rightClick(ribbon("Owner → Claude: 3 events"));
    fireEvent.click(screen.getByRole("button", { name: "Bowtie" }));
    await waitFor(() => expect(invokeMock).toHaveBeenCalledWith("hub_get_activity_view", { filter: expect.objectContaining({ agent: "claude" }) }));
    await waitFor(() => expect(ribbons("right")).toEqual(["Wire charts → Claude: ≥ 1 events"]));
    expect(ribbon("Wire charts → Claude: ≥ 1 events").getAttribute("data-provenance")).toBe("estimated");
    expect(ribbons("left")).toEqual(["Claude → Wire charts: 1 events", "Hub wakes → Wire charts: 1 events", "Owner → Wire charts: 1 events"]);
    expect(screen.getByTestId("ribbon-legend").textContent).toContain("2 commands or files in this shared task have no single owner");
  });

  it("switching layout or source reads nothing new from the Hub", async () => {
    withActivity([TASK_ITEM]);
    openRibbons();
    await waitFor(() => expect(invokeMock).toHaveBeenCalledTimes(1));
    fireEvent.click(screen.getByRole("button", { name: "Bowtie" }));
    fireEvent.change(screen.getByRole("combobox", { name: "Ribbon source" }), { target: { value: "t2" } });
    fireEvent.click(screen.getByRole("button", { name: "Fan-out" }));
    expect(invokeMock).toHaveBeenCalledTimes(1);
  });

  it("reduced motion drops the ribbon transition", () => {
    withActivity([]);
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce"), addEventListener: () => {}, removeEventListener: () => {} }));
    openRibbons();
    const band = ribbon("Owner → Claude: 3 events").querySelector("path") as SVGPathElement;
    expect(band.style.transition).toBe("none");
  });
});

describe("ribbon wake attribution", () => {
  const byId = new Map<string, TopologyMessage>([["h1", { id: "h1", from_agent: "human", to_agent: "claude", status: "done", task_id: "t1" }]]);
  const wake = (reason: string | null, message_id: string | null) => ({ id: "w", target_agent: "claude", status: "pending", reason, message_id });

  it("matches the task reason as a whole word, like the Hub's dispatch reason", () => {
    expect(wakeNamesTask(wake("task t1 stage 1", null), "t1")).toBe(true);
    expect(wakeNamesTask(wake("task t10 stage 1", null), "t1")).toBe(false);
  });

  it("follows the triggering message, and is unknown only when that message may be past the cap", () => {
    expect(wakeFromSource(wake("tagged send", "h1"), { kind: "owner" }, byId, true)).toBe("yes");
    expect(wakeFromSource(wake("tagged send", "h1"), { kind: "task", taskId: "t1" }, byId, true)).toBe("yes");
    expect(wakeFromSource(wake("tagged send", "h1"), { kind: "task", taskId: "t2" }, byId, true)).toBe("no");
    expect(wakeFromSource(wake("tagged send", "gone"), { kind: "owner" }, byId, true)).toBe("unknown");
    expect(wakeFromSource(wake("tagged send", "gone"), { kind: "owner" }, byId, false)).toBe("no");
    expect(wakeFromSource(wake(null, null), { kind: "owner" }, byId, true)).toBe("no");
  });
});
