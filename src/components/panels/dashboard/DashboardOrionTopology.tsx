import { useMemo, useRef, useState } from "react";
import { DEFAULT_HUB_WINDOW, type HubWindowPreset } from "../../common/telemetry/orion/hubWindow";
import {
  OrionFilterChip,
  OrionInteractionProvider,
  OrionWindowControl,
  type OrionInteraction,
  type OrionMark,
} from "../../common/telemetry/orion/interaction";
import { nocCardDenseStyle } from "../../common/telemetry/panel";
import { NOC_COLORS, NOC_SURFACES } from "../../common/telemetry/tokens";
import { OrionTimelineDrawer } from "./orion/OrionTimelineDrawer";
import { ReplayScrubber } from "./orion/ReplayScrubber";
import { cutToReplay } from "./orion/replayTimeline";
import { resolveDrawerTarget, type DrawerResolution } from "./orion/timelineEvents";
import { TOPOLOGY_VIEWS } from "./orion/topologyViews";
import { useScorecardRows } from "./orion/scorecardReadout";
import {
  anyPartial,
  filterActivity,
  filterTopologyData,
  topologyCoverage,
  type TopologyData,
  type TopologyViewContext,
} from "./orion/topologyTypes";
import { useTopologyReplay } from "./orion/useTopologyReplay";
import { useWindowActivity } from "./orion/useWindowActivity";

export interface DashboardTopologyProps extends TopologyData {
  /** Task marks open the D1 Task Timeline for that task. */
  onOpenTask?: (taskId: string) => void;
}

export function DashboardOrionTopology({ onOpenTask, ...allData }: DashboardTopologyProps) {
  const [activeView, setActiveView] = useState(TOPOLOGY_VIEWS[0].id);
  const [windowPreset, setWindowPreset] = useState<HubWindowPreset>(DEFAULT_HUB_WINDOW);
  const [agentFilter, setAgentFilter] = useState<string | null>(null);
  const [drawer, setDrawer] = useState<DrawerResolution | null>(null);
  const { agents, metrics, budgets, tasks, messages, wakes } = allData;

  // Captured once per window or data change; nothing ticks on its own.
  const now = useMemo(() => Date.now(), [windowPreset, agents, metrics, budgets, tasks, messages, wakes]);
  // Captured once per data refresh only: the scorecard is not windowed, so a window click must not refetch it.
  const refreshedAt = useMemo(() => Date.now(), [agents, metrics, budgets, tasks, messages, wakes]);
  const view = TOPOLOGY_VIEWS.find((v) => v.id === activeView) ?? TOPOLOGY_VIEWS[0];
  const activity = useWindowActivity(Boolean(view.needsActivity), windowPreset, now, agentFilter);
  const scorecard = useScorecardRows(Boolean(view.needsScorecard), refreshedAt);
  // The one window-aware coverage rule for the capped lists, judged on the unfiltered
  // lists (the backend cap applies before the agent filter). Every view reads it from ctx.
  const coverage = useMemo(() => topologyCoverage(messages, wakes, windowPreset, now), [messages, wakes, windowPreset, now]);
  // Replay (#385): narrowed once per filter or data change, so frames only cut rows at the cursor.
  // Coverage, `now`, and the roster stay live; only messages and wakes stop at the cursor.
  const rootRef = useRef<HTMLDivElement>(null);
  const data = useMemo(
    () => filterTopologyData({ agents, metrics, budgets, tasks, messages, wakes }, agentFilter, view.filterKeepsPeers),
    [agents, metrics, budgets, tasks, messages, wakes, agentFilter, view.filterKeepsPeers],
  );
  const replay = useTopologyReplay({
    enabled: Boolean(view.replay), data, windowPreset, now, rootRef,
    resetKey: `${windowPreset}|${now}|${agentFilter ?? ""}|${Boolean(view.replay)}`,
  });
  const drawerLists = useMemo(
    () => (replay.cursor === null ? { messages, wakes } : cutToReplay({ messages, wakes }, replay.cursor)),
    [messages, wakes, replay.cursor],
  );

  const interaction = useMemo<OrionInteraction>(() => ({
    agentFilter,
    setAgentFilter,
    openMark: (mark: OrionMark) => {
      const resolution = resolveDrawerTarget(mark, drawerLists.messages, drawerLists.wakes, windowPreset, now, anyPartial(coverage), activity.items);
      if (resolution.kind === "task") {
        if (onOpenTask) onOpenTask(resolution.taskId);
        else setDrawer({ kind: "empty", message: "Open the Task Timeline tab to see this task." });
        return;
      }
      setDrawer(resolution);
    },
  }), [agentFilter, drawerLists, windowPreset, now, coverage, onOpenTask, activity.items]);

  const ctx: TopologyViewContext = replay.lens({
    data,
    allData: { agents, metrics, budgets, tasks, messages, wakes },
    windowPreset,
    now,
    agentFilter,
    // Narrowed here as well as in the query, so a stale unfiltered response never leaks through.
    activity: filterActivity(activity.items, agentFilter),
    activityTruncated: activity.truncated,
    ...coverage,
    scorecard,
  });
  const filterLabel = agentFilter ? agents.find((a) => a.id === agentFilter)?.display_name ?? agentFilter : null;

  return (
    <OrionInteractionProvider value={interaction}>
      <div ref={rootRef} style={{ display: "flex", flexDirection: "column", gap: "1rem" }} data-testid="dashboard-orion-topology">
        <div style={{ ...nocCardDenseStyle, display: "flex", flexDirection: "column", gap: "0.6rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", flexWrap: "wrap" }}>
            <div>
              <span style={{ fontSize: "0.85rem", fontWeight: 700, color: NOC_COLORS.cyan }}>Orion Hub Topology</span>
              <p style={{ margin: "0.15rem 0 0", fontSize: "0.74rem", color: NOC_SURFACES.textMuted }}>
                Hover a mark for value, unit, window, and provenance. Click opens its timeline event; right-click filters the charts to that agent.
              </p>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
              {filterLabel && <OrionFilterChip label={filterLabel} onClear={() => setAgentFilter(null)} />}
              <OrionWindowControl value={windowPreset} onChange={setWindowPreset} />
            </div>
          </div>
          <div role="group" aria-label="Topology views" style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
            {TOPOLOGY_VIEWS.map((tab) => {
              const active = tab.id === view.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  className="noc-focusable"
                  onClick={() => setActiveView(tab.id)}
                  aria-pressed={active}
                  style={{
                    background: active ? "rgba(56, 189, 248, 0.2)" : "transparent",
                    border: `1px solid ${active ? NOC_COLORS.cyan : NOC_SURFACES.border}`,
                    borderRadius: "4px",
                    padding: "0.25rem 0.6rem",
                    color: active ? "#ffffff" : NOC_SURFACES.textMuted,
                    fontSize: "0.74rem",
                    fontWeight: active ? 700 : 500,
                    cursor: "pointer",
                  }}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>
        </div>

        {view.replay && agents.length > 0 && <ReplayScrubber replay={replay} coverage={coverage} windowPreset={windowPreset} />}

        <div data-view={view.id}>
          {agents.length === 0 && !view.allowEmptyRoster ? (
            <p role="status">No workspace agents enrolled.</p>
          ) : (
            view.render(ctx)
          )}
        </div>

        <OrionTimelineDrawer resolution={drawer} onClose={() => setDrawer(null)} />
      </div>
    </OrionInteractionProvider>
  );
}
