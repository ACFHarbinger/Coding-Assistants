import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { UsageOrionSection, UsageSpendBubbles, scorecardReadoutRows } from "../UsageSpendBubbles";
import type { AgentScorecardRow } from "../../hub/types";

const invokeMock = vi.fn();
vi.mock("../../../../lib/tauri", () => ({
  invoke: (...args: unknown[]) => invokeMock(...args),
  isTauriRuntime: () => true,
}));

afterEach(() => {
  cleanup();
  invokeMock.mockReset();
});

const agents = [
  { id: "claude", display_name: "Claude" },
  { id: "codex", display_name: "Codex" },
];
const budgets = [{ agent_id: "codex", limit_units: 10, spent_units: 10, paused: true, updated_at: "2026-12-01T00:00:00Z" }];

const row = (over: Partial<AgentScorecardRow>): AgentScorecardRow => ({
  agent_id: "claude",
  display_name: "Claude",
  open_security_events: [],
  tokens: { value: 1200, provenance: "estimated", unit: "tokens" },
  cost: { value: null, provenance: "unknown", unit: "currency" },
  budget_paused: false,
  provenance: "measured",
  task_count: { value: 2, provenance: "measured", unit: "tasks" },
  ...over,
});

function mockHub() {
  invokeMock.mockImplementation((cmd: string) => {
    if (cmd === "hub_list_agent_metrics") {
      return Promise.resolve([
        { agent_id: "claude", lines_written: 4, tokens_used: 1200, tokens_cached: 0, provider_calls: 7 },
        { agent_id: "codex", lines_written: 1, tokens_used: 300, tokens_cached: 0, provider_calls: 2 },
      ]);
    }
    if (cmd === "hub_get_scorecard") return Promise.resolve({ agents: [row({})], harnesses: [], providers: [], aggregation_version: 1, generated_at: "" });
    return Promise.resolve([]);
  });
}

describe("Operations Usage spend bubbles (#382)", () => {
  it("draws one bubble per agent from agent_metrics, with no sample data", async () => {
    mockHub();
    render(<UsageOrionSection agents={agents}><UsageSpendBubbles agents={agents} budgets={budgets} /></UsageOrionSection>);
    await waitFor(() => expect(screen.getByTestId("orion-orbital-bubble-chart")).toBeTruthy());
    const text = screen.getByTestId("usage-spend-bubbles").textContent ?? "";
    for (const sample of ["GPT-4o", "Claude 3.5 Sonnet", "Gemini 1.5 Pro", "1.72M", "Spherical"]) expect(text).not.toContain(sample);
    expect(screen.getByRole("button", { name: /Claude: 7 calls/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: /Codex: 2 calls/ })).toBeTruthy();
    expect(invokeMock).toHaveBeenCalledTimes(2);
  });

  it("side readout is the scorecard row; a missing cost stays blank", async () => {
    mockHub();
    render(<UsageOrionSection agents={agents}><UsageSpendBubbles agents={agents} budgets={budgets} /></UsageOrionSection>);
    const bubble = await screen.findByRole("button", { name: /Claude: 7 calls/ });
    fireEvent.mouseEnter(bubble);
    const readout = screen.getByTestId("bubble-readout");
    expect(readout.textContent).toContain("Claude");
    expect(readout.textContent).toMatch(/Cost\s*unknown/);
    expect(readout.textContent).not.toContain("$");
  });

  it("right click filters the Usage charts to one agent", async () => {
    mockHub();
    render(<UsageOrionSection agents={agents}><UsageSpendBubbles agents={agents} budgets={budgets} /></UsageOrionSection>);
    const bubble = await screen.findByRole("button", { name: /Codex: 2 calls/ });
    act(() => { bubble.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, button: 2 })); });
    expect(screen.getByTestId("orion-agent-filter").textContent).toContain("Codex");
    expect(screen.queryByRole("button", { name: /Claude: 7 calls/ })).toBeNull();
  });

  it("scorecard readout rows keep provenance and blank money", () => {
    const rows = scorecardReadoutRows(row({ cost: { value: 0.25, provenance: "measured", unit: "currency" } }));
    expect(rows.find((r) => r.label === "Cost")).toEqual({ label: "Cost", value: "$0.25", provenance: "measured" });
    expect(scorecardReadoutRows(undefined).find((r) => r.label === "Cost")?.value).toBe("");
    expect(scorecardReadoutRows(undefined).find((r) => r.label === "Tokens")?.value).toBe("—");
  });
});
