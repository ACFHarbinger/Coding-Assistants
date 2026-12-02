/**
 * Spend bubbles (#382), shared by the Work dashboard switcher and Operations
 * Usage. One bubble per agent with `agent_metrics`; area is provider calls
 * (measured) or estimated tokens; color is budget pressure or pause state.
 */
import type { OrbitalBubble } from "../../../common/telemetry/orion";
import { LIFETIME_BUCKET } from "../../../common/telemetry/orion/hubWindow";
import { NOC_COLORS } from "../../../common/telemetry/tokens";
import type { TopologyAgent, TopologyBudget, TopologyMetric } from "./topologyTypes";

export type BubbleMeasure = "calls" | "tokens";

export type BudgetPressure = "paused" | "crit" | "warn" | "ok" | "none";

export function budgetPressure(budget: TopologyBudget | undefined): BudgetPressure {
  if (!budget) return "none";
  if (budget.paused) return "paused";
  if (budget.limit_units <= 0) return "none";
  const used = (budget.spent_units / budget.limit_units) * 100;
  return used >= 90 ? "crit" : used >= 75 ? "warn" : "ok";
}

export const PRESSURE_COLOR: Record<BudgetPressure, string> = {
  paused: NOC_COLORS.crit,
  crit: NOC_COLORS.crit,
  warn: NOC_COLORS.warn,
  ok: NOC_COLORS.ok,
  none: NOC_COLORS.idle,
};

export const PRESSURE_LABEL: Record<BudgetPressure, string> = {
  paused: "Paused",
  crit: "Budget ≥ 90%",
  warn: "Budget ≥ 75%",
  ok: "Within budget",
  none: "No budget",
};

export function buildAgentBubbles(
  agents: TopologyAgent[],
  metrics: TopologyMetric[],
  budgets: TopologyBudget[],
  measure: BubbleMeasure,
): OrbitalBubble[] {
  return agents.flatMap((agent, idx) => {
    const metric = metrics.find((m) => m.agent_id === agent.id);
    if (!metric) return [];
    const pressure = budgetPressure(budgets.find((b) => b.agent_id === agent.id));
    const value = measure === "calls" ? metric.provider_calls : metric.tokens_used;
    const unit = measure === "calls" ? "calls" : "tokens (est.)";
    return [{
      id: agent.id,
      label: agent.display_name,
      category: PRESSURE_LABEL[pressure],
      value,
      unit,
      color: PRESSURE_COLOR[pressure],
      orbitIndex: idx % 3,
      mark: {
        kind: "agent",
        id: agent.id,
        label: measure === "calls" ? "Provider calls" : "Tokens",
        value,
        unit,
        bucket: LIFETIME_BUCKET,
        provenance: measure === "calls" ? "measured" : "estimated",
        agentId: agent.id,
        target: { kind: "agent", id: agent.id },
      },
    }];
  });
}
