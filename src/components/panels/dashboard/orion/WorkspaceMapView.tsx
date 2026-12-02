import { useState } from "react";
import { hubWindowLabel } from "../../../common/telemetry/orion/hubWindow";
import { OrionWorkspaceHexMap } from "../../../common/telemetry/orion/OrionWorkspaceHexMap";
import { ProvenanceBadge, type ProvenanceKind } from "../../../common/telemetry/gauges";
import { EmptyStateChip } from "../../../common/telemetry/status";
import { NOC_COLORS, NOC_SURFACES } from "../../../common/telemetry/tokens";
import { buildWorkspaceMap, type WorkspaceMapMode } from "./workspaceMapModel";
import { floorText, sameAgent, type TopologyViewContext } from "./topologyTypes";

const MODES: Array<{ id: WorkspaceMapMode; label: string; noun: string }> = [
  { id: "worktrees", label: "Worktrees", noun: "worktrees" },
  { id: "files", label: "Hot files", noun: "files" },
];

function Counter({ label, count, floor }: { label: string; count: number; floor: boolean }) {
  const provenance: ProvenanceKind = floor ? "estimated" : "measured";
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
      {label}: <strong className="tabular-nums" style={{ color: NOC_SURFACES.textPrimary }}>{floorText(count, floor)}</strong>
      <ProvenanceBadge provenance={provenance} />
    </span>
  );
}

/** Workspace hex map (#386): places from Hub activity, agent callouts, handoff curves. */
export function WorkspaceMapView({ ctx }: { ctx: TopologyViewContext }) {
  const [mode, setMode] = useState<WorkspaceMapMode>("worktrees");
  const meta = MODES.find((m) => m.id === mode)!;
  const windowLabel = hubWindowLabel(ctx.windowPreset);
  const who = ctx.agentFilter ? ` for ${ctx.allData.agents.find((a) => sameAgent(a.id, ctx.agentFilter))?.display_name ?? ctx.agentFilter}` : "";

  const toggle = (
    <div role="group" aria-label="Workspace map mode" style={{ display: "inline-flex", gap: "0.3rem" }}>
      {MODES.map((m) => (
        <button key={m.id} type="button" className="noc-focusable" aria-pressed={mode === m.id} onClick={() => setMode(m.id)}
          style={{ background: mode === m.id ? "rgba(56, 189, 248, 0.2)" : "transparent", border: `1px solid ${mode === m.id ? NOC_COLORS.cyan : NOC_SURFACES.border}`, borderRadius: "4px", padding: "0.15rem 0.5rem", color: mode === m.id ? "#fff" : NOC_SURFACES.textMuted, fontSize: "0.72rem", cursor: "pointer" }}>
          {m.label}
        </button>
      ))}
    </div>
  );

  if (ctx.activity === null) {
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
        {toggle}
        <EmptyStateChip testId="workspace-map-empty" title="Workspace activity is not loaded" detail={`The Hub activity query has not returned rows for the ${windowLabel}.`} />
      </div>
    );
  }

  const model = buildWorkspaceMap(ctx, mode);
  if (model.hexes.length === 0) {
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
        {toggle}
        <EmptyStateChip
          testId="workspace-map-empty"
          title={`No workspace activity${who} in the ${windowLabel}`}
          detail={mode === "files"
            ? "No file touches were recorded in this window."
            : "No file touches or commands with a workspace path were recorded in this window."}
        />
      </div>
    );
  }

  const notes = [
    ctx.activityTruncated ? "the activity query hit its row limit: hex counts are floors" : null,
    ctx.messagesPartial ? "only the newest messages are loaded: handoff counts are floors and older curves may be missing" : null,
  ].filter(Boolean);
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
      {toggle}
      <OrionWorkspaceHexMap
        title={mode === "files" ? "Hot File Map" : "Worktree Map"}
        subtitle={`${meta.label}${who} from Hub activity · callouts name the agents that touched each hex · curves are message, wake, and goal handoffs · ${windowLabel}${notes.length ? ` · ${notes.join("; ")}` : ""}`}
        hexes={model.hexes}
        curves={model.curves}
        pins={model.pins}
        footer={
          <div data-testid="workspace-map-counters" style={{ display: "flex", gap: "1rem", flexWrap: "wrap", fontSize: "0.74rem", color: NOC_SURFACES.textMuted }}>
            <Counter label="Handoffs" count={model.handoffs} floor={ctx.messagesPartial} />
            {model.hiddenHexes > 0 && <Counter label={`More ${meta.noun} not drawn`} count={model.hiddenHexes} floor={model.activityFloor} />}
            {model.unplaced > 0 && <Counter label="Events without a workspace path" count={model.unplaced} floor={model.activityFloor} />}
          </div>
        }
      />
    </div>
  );
}
