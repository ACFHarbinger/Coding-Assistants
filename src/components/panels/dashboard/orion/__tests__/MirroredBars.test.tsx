/**
 * Mirrored token and message bars (#384): the Work dashboard switcher and
 * Operations Usage both draw the per-agent pair for the selected window, each
 * side keeps its own provenance, and a missing measurement draws no bar.
 */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getSampleOrionData } from "../../../../common/telemetry/orion";
import type { OrionMark } from "../../../../common/telemetry/orion/interaction";
import { OrionMirroredBars } from "../../../../common/telemetry/orion/OrionMirroredBars";
import { DashboardOrionTopology, type DashboardTopologyProps } from "../../DashboardOrionTopology";
import { UsageMirroredBars } from "../../../operations/UsageMirroredBars";
import UsagePanel from "../../../operations/UsagePanel";
import { UsageOrionSection, UsageSpendBubbles } from "../../../operations/UsageSpendBubbles";
import type { ProviderQuota } from "../../../hub/types";
import { TOPOLOGY_VIEWS } from "../topologyViews";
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

const MIN = 60_000;
const ago = (minutes: number) => new Date(Date.now() - minutes * MIN).toISOString();
const secondsAgo = (minutes: number) => Math.floor((Date.now() - minutes * MIN) / 1000);
const agents = [
  { id: "claude", display_name: "Claude" },
  { id: "codex", display_name: "Codex" },
  { id: "kimi", display_name: "Kimi" },
];

const MESSAGES: TopologyMessage[] = [
  { id: "m1", from_agent: "claude", to_agent: "codex", kind: "message", status: "done", created_at: ago(30) },
  { id: "m2", from_agent: "claude", to_agent: "codex", kind: "message", status: "done", created_at: ago(180) },
  { id: "m3", from_agent: "codex", to_agent: "claude", kind: "handoff", status: "done", created_at: ago(2 * 24 * 60) },
  { id: "m4", from_agent: "claude", to_agent: "kimi", kind: "message", status: "pending", created_at: ago(90), body: "/goal [GOAL] review" },
];

function props(messages: TopologyMessage[] = MESSAGES): DashboardTopologyProps {
  return { agents, metrics: [{ agent_id: "claude", lines_written: 1, tokens_used: 900, tokens_cached: 0, provider_calls: 2 }], budgets: [], tasks: [], messages, wakes: [] };
}

const side = (id: string) => document.querySelector(`[data-mark-id="${id}"]`) as HTMLElement;
const label = (id: string) => side(id).getAttribute("aria-label");
const provenance = (id: string) => side(id).getAttribute("data-provenance");
const hasBar = (id: string) => side(id).querySelector("[data-bar]") !== null;

function setWindow(preset: string, root: HTMLElement = document.body) {
  fireEvent.click(within(within(root).getAllByRole("group", { name: "Time window" })[0]).getByRole("button", { name: preset }));
}

function rightClick(el: Element) {
  act(() => { el.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, button: 2 })); });
}

function openMirrored() {
  render(<DashboardOrionTopology {...props()} />);
  fireEvent.click(screen.getByRole("button", { name: "Mirrored Bars" }));
}

describe("Work dashboard mirrored bars (#384)", () => {
  it("is registered in the switcher and draws only live agents, never sample data", () => {
    expect(TOPOLOGY_VIEWS.some((v) => v.id === "mirrored" && v.label === "Mirrored Bars")).toBe(true);
    openMirrored();
    const chart = screen.getByTestId("orion-mirrored-bars");
    expect(Array.from(chart.querySelectorAll("[data-row]")).map((r) => r.getAttribute("data-row"))).toEqual(["claude", "codex", "kimi"]);
    const s = getSampleOrionData();
    const samples = [...s.radarSeries.map((x) => x.name), ...s.constellationNodes.map((n) => n.label), ...s.orbitalBubbles.map((b) => b.label), ...s.matrixRows.map((r) => r.label)];
    const rendered = [chart.textContent ?? "", ...Array.from(chart.querySelectorAll("[aria-label]")).map((el) => el.getAttribute("aria-label"))].join("\n");
    for (const sample of samples) expect(rendered).not.toContain(sample);
  });

  it("counts messages sent vs received in the selected window (default 24h)", () => {
    openMirrored();
    expect(label("claude:sent")).toBe("Claude Sent: 3 messages");
    expect(label("claude:received")).toBe("Claude Received: 0 messages");
    expect(label("codex:received")).toBe("Codex Received: 2 messages");
    expect(label("kimi:received")).toBe("Kimi Received: 1 messages");
    expect(provenance("claude:sent")).toBe("measured");
    expect(hasBar("claude:sent")).toBe(true);
    expect(hasBar("claude:received")).toBe(false); // a measured zero has no length

    setWindow("1h");
    expect(label("claude:sent")).toBe("Claude Sent: 1 messages");
    expect(label("codex:received")).toBe("Codex Received: 1 messages");
    setWindow("7d");
    expect(label("codex:sent")).toBe("Codex Sent: 1 messages");
    expect(label("claude:received")).toBe("Claude Received: 1 messages");
  });

  it("at the list cap the window's counts are floors; inside coverage they stay measured", () => {
    const capped = Array.from({ length: MESSAGE_LIST_LIMIT }, (_, i) => ({ id: `c${i}`, from_agent: "claude", to_agent: "codex", status: "done", created_at: ago(i + 0.5) }));
    render(<DashboardOrionTopology {...props(capped)} />);
    fireEvent.click(screen.getByRole("button", { name: "Mirrored Bars" }));
    expect(label("claude:sent")).toBe(`Claude Sent: ≥ ${MESSAGE_LIST_LIMIT} messages`);
    expect(provenance("claude:sent")).toBe("estimated");
    expect(provenance("kimi:received")).toBe("estimated");
    expect(side("claude:sent").querySelector("[data-bar]")?.getAttribute("stroke-dasharray")).toBe("3 2");
    expect(screen.getByTestId("mirror-group-messages").textContent).toContain("counts are floors");
    setWindow("1h");
    expect(label("claude:sent")).toBe("Claude Sent: 60 messages");
    expect(provenance("claude:sent")).toBe("measured");
  });

  it("left click opens the newest in-window message in the D1 drawer and never filters", () => {
    openMirrored();
    fireEvent.click(side("codex:received"));
    const drawer = screen.getByRole("region", { name: "Event detail drawer" });
    expect(drawer.textContent).toContain("message from claude to codex");
    expect(screen.queryByTestId("orion-agent-filter")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Close event details" }));
    // No in-window message to the agent: the agent's latest event instead.
    fireEvent.click(side("claude:received"));
    expect(screen.getByRole("region", { name: "Event detail drawer" }).textContent).toMatch(/from claude to/);
  });

  it("right click (or Shift+F10) filters the charts to that agent", () => {
    openMirrored();
    rightClick(side("codex:sent"));
    expect(screen.getByTestId("orion-agent-filter").textContent).toContain("Codex");
    expect(Array.from(document.querySelectorAll("[data-row]")).map((r) => r.getAttribute("data-row"))).toEqual(["codex"]);
    fireEvent.click(screen.getByRole("button", { name: "Clear agent filter" }));
    fireEvent.keyDown(side("kimi:received"), { key: "F10", shiftKey: true });
    expect(screen.getByTestId("orion-agent-filter").textContent).toContain("Kimi");
  });
});

const mark = (id: string, value: number | null, provenance: OrionMark["provenance"], display?: string): OrionMark => ({
  kind: "message", id, label: id, value, unit: "messages", bucket: "last 24h", provenance, display,
});

describe("OrionMirroredBars missing measurements (#384)", () => {
  it("a missing side is an em dash with no bar; each side keeps its own provenance", () => {
    render(
      <OrionMirroredBars
        title="Pair"
        groups={[{ id: "g", title: "Sent vs received", leftLabel: "Sent", rightLabel: "Received", unit: "messages", rows: [
          { id: "a", label: "Alpha", left: mark("a:l", 4, "measured"), right: mark("a:r", null, "unknown") },
          { id: "b", label: "Beta", left: mark("b:l", 2, "estimated", "≥ 2 messages"), right: mark("b:r", 7, "unknown") },
        ] }]}
      />,
    );
    expect(hasBar("a:l")).toBe(true);
    expect(hasBar("a:r")).toBe(false);
    expect(side("a:r").textContent).toBe("—");
    expect(label("a:r")).toBe("Alpha Received: —");
    expect(provenance("a:r")).toBe("unknown");
    // An unknown side never draws, even when a stale number is attached.
    expect(hasBar("b:r")).toBe(false);
    expect(side("b:l").textContent).toBe("≥ 2");
    expect(provenance("b:l")).toBe("estimated");
    fireEvent.mouseEnter(side("a:r"));
    expect(within(screen.getByTestId("orion-mark-hud")).getByTestId("orion-mark-value").textContent).toBe("—");
  });
});

function quota(agentId: string, over: Partial<ProviderQuota> = {}, usage: Record<string, unknown> = {}): ProviderQuota {
  return {
    agent_id: agentId, provider: agentId, status: "ok", windows: [], fetched_at: secondsAgo(5),
    local_usage: { sessions: 3, prompt_tokens: 9000, completion_tokens: 5000, cached_tokens: 1200, tool_calls_succeeded: 0, tool_calls_failed: 0, tool_calls_rejected: 0, since: secondsAgo(120), ...usage } as ProviderQuota["local_usage"],
    ...over,
  };
}

const QUOTAS = [quota("kimi"), quota("codex", {}, { completion_tokens: 800, cached_tokens: 300, since: secondsAgo(3 * 24 * 60) })];

function mockHub(messages: Promise<unknown> = Promise.resolve(MESSAGES)) {
  invokeMock.mockImplementation((cmd: string) => {
    if (cmd === "hub_list_messages") return messages;
    if (cmd === "hub_list_agent_metrics") return Promise.resolve([{ agent_id: "kimi", lines_written: 1, tokens_used: 10, tokens_cached: 0, provider_calls: 2 }, { agent_id: "codex", lines_written: 1, tokens_used: 10, tokens_cached: 0, provider_calls: 4 }]);
    return Promise.resolve([]);
  });
}

const rowsOf = (group: string) => Array.from(screen.queryByTestId(`mirror-group-${group}`)?.querySelectorAll("[data-row]") ?? []).map((r) => r.getAttribute("data-row"));

describe("Operations Usage mirrored bars (#384)", () => {
  it("tokens out vs cached where reported for the window, else messages sent vs received", async () => {
    mockHub();
    render(<UsageOrionSection agents={agents}><UsageMirroredBars agents={agents} quotas={QUOTAS} /></UsageOrionSection>);
    await waitFor(() => expect(label("claude:sent")).toBe("Claude Sent: 3 messages"));
    // 24h: Kimi's counts start 2 h ago (inside); Codex's start 3 days ago and cannot be split.
    expect(rowsOf("tokens")).toEqual(["kimi"]);
    expect(rowsOf("messages")).toEqual(["claude", "codex"]);
    expect(label("kimi:tokens-out")).toBe("Kimi Tokens out: ≥ 5,000 tokens");
    expect(label("kimi:tokens-cached")).toBe("Kimi Cached returned: ≥ 1,200 tokens");
    expect(provenance("kimi:tokens-out")).toBe("estimated");
    expect(provenance("codex:received")).toBe("measured");
    expect(hasBar("kimi:tokens-out") && hasBar("kimi:tokens-cached")).toBe(true);

    setWindow("1h");
    expect(rowsOf("tokens")).toEqual([]);
    expect(label("kimi:received")).toBe("Kimi Received: 0 messages");
    setWindow("all");
    expect(rowsOf("tokens")).toEqual(["codex", "kimi"]);
    expect(label("codex:tokens-out")).toBe("Codex Tokens out: ≥ 800 tokens");
    // One message read on mount; window clicks only recompute (no new poll).
    expect(invokeMock.mock.calls.filter(([cmd]) => cmd === "hub_list_messages")).toHaveLength(1);
  });

  it("a missing measurement draws no bar: unloaded messages and an absent token field", async () => {
    mockHub(Promise.reject(new Error("hub offline")));
    const quotas = [quota("kimi", {}, { cached_tokens: undefined })];
    render(<UsageOrionSection agents={agents}><UsageMirroredBars agents={agents} quotas={quotas} /></UsageOrionSection>);
    await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("hub offline"));
    for (const id of ["claude:sent", "claude:received", "codex:sent"]) {
      expect(label(id)).toMatch(/: —$/);
      expect(provenance(id)).toBe("unknown");
      expect(hasBar(id)).toBe(false);
    }
    expect(hasBar("kimi:tokens-out")).toBe(true);
    expect(hasBar("kimi:tokens-cached")).toBe(false);
    expect(side("kimi:tokens-cached").textContent).toBe("—");
    expect(screen.getByTestId("mirror-group-messages").textContent).toContain("Message list not loaded");
  });

  it("right click filters the other Usage charts; left click opens the D1 drawer", async () => {
    mockHub();
    render(
      <UsageOrionSection agents={agents}>
        <UsageMirroredBars agents={agents} quotas={QUOTAS} />
        <UsageSpendBubbles agents={agents} budgets={[]} />
      </UsageOrionSection>,
    );
    await screen.findByRole("button", { name: /Codex: 4 calls/ });
    await waitFor(() => expect(label("codex:received")).toBe("Codex Received: 2 messages"));
    fireEvent.click(side("codex:received"));
    await waitFor(() => expect(screen.getByRole("region", { name: "Event detail drawer" }).textContent).toContain("message from claude to codex"));
    expect(screen.queryByTestId("orion-agent-filter")).toBeNull();
    rightClick(side("kimi:tokens-out"));
    expect(screen.getByTestId("orion-agent-filter").textContent).toContain("Kimi");
    expect(screen.queryByRole("button", { name: /Codex: 4 calls/ })).toBeNull();
    expect(rowsOf("messages")).toEqual([]);
    expect(rowsOf("tokens")).toEqual(["kimi"]);
  });

  it("UsagePanel shows the mirrored series beside the quota bars", async () => {
    mockHub();
    const noop = vi.fn();
    render(
      <UsagePanel agents={agents} budgetAgent="" setBudgetAgent={noop} budgetLimit="" setBudgetLimit={noop} setBudget={noop} refreshBudgets={noop}
        refreshQuotas={noop} refreshStaleQuotas={noop} budgets={[]} quotas={QUOTAS} refreshingQuotaIds={new Set()} refreshSingleQuota={noop}
        budgetSpend="" setBudgetSpend={noop} recordSpend={noop} resumeBudget={noop} />,
    );
    const bars = await screen.findByTestId("usage-mirrored-bars");
    expect(within(bars).getByText("Mirrored Usage Bars")).toBeTruthy();
    await waitFor(() => expect(label("claude:sent")).toBe("Claude Sent: 3 messages"));
    expect(label("kimi:tokens-out")).toBe("Kimi Tokens out: ≥ 5,000 tokens");
  });
});
