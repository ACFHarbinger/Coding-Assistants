/**
 * Ribbon Flow topology view (#383): Fan-out and Bowtie layouts built from Hub
 * rows (`ctx.data` messages, wakes, tasks) and the windowed activity read.
 * An empty window shows an empty-state chip instead of a zero-width diagram.
 */
import { useState, type ReactNode } from "react";
import { hubWindowLabel } from "../../../common/telemetry/orion/hubWindow";
import { OrionInteractionProvider, useOrionInteraction, type OrionInteraction } from "../../../common/telemetry/orion/interaction";
import { nocCardDenseStyle } from "../../../common/telemetry/panel";
import { EmptyStateChip } from "../../../common/telemetry/status";
import { NOC_COLORS, NOC_SURFACES } from "../../../common/telemetry/tokens";
import type { TaskTimelineEvent } from "../timeline/types";
import { OrionTimelineDrawer } from "./OrionTimelineDrawer";
import { RibbonDiagram, RibbonLegend } from "./RibbonDiagram";
import { buildBowtie, buildFanOut, ribbonTaskOptions, type FanOutSource, type RibbonFlow } from "./ribbonFlow";
import { anyPartial, partialListsLabel, type TopologyViewContext } from "./topologyTypes";

type Layout = "fanout" | "bowtie";

const selectStyle = {
  background: NOC_SURFACES.bgDeep,
  color: NOC_SURFACES.textPrimary,
  border: `1px solid ${NOC_SURFACES.border}`,
  borderRadius: "4px",
  fontSize: "0.74rem",
  padding: "0.15rem 0.35rem",
  maxWidth: "16rem",
} as const;

function LayoutButton({ active, label, onClick }: { active: boolean; label: string; onClick: () => void }) {
  return (
    <button
      type="button"
      className="noc-focusable"
      aria-pressed={active}
      onClick={onClick}
      style={{
        background: active ? "rgba(56, 189, 248, 0.2)" : "transparent",
        border: `1px solid ${active ? NOC_COLORS.cyan : NOC_SURFACES.border}`,
        borderRadius: "4px",
        padding: "0.15rem 0.5rem",
        color: active ? "#ffffff" : NOC_SURFACES.textMuted,
        fontSize: "0.72rem",
        fontWeight: active ? 700 : 500,
        cursor: "pointer",
      }}
    >
      {label}
    </button>
  );
}

/** Wrap in the ribbon's provider only when the shell supplies one (callers without one stay inert). */
function RibbonInteraction({ value, children }: { value: OrionInteraction | null; children: ReactNode }) {
  return value ? <OrionInteractionProvider value={value}>{children}</OrionInteractionProvider> : <>{children}</>;
}

function emptyDetail(ctx: TopologyViewContext, what: string): string {
  const lists = partialListsLabel(ctx);
  return lists
    ? `No loaded ${what} in the ${hubWindowLabel(ctx.windowPreset)}. Only the newest ${lists} are loaded, so older ones in the window may exist.`
    : `No ${what} in the ${hubWindowLabel(ctx.windowPreset)}.`;
}

export function RibbonFlowView({ ctx }: { ctx: TopologyViewContext }) {
  const [layout, setLayout] = useState<Layout>("fanout");
  const [source, setSource] = useState<FanOutSource>("owner");
  const [pickedTask, setPickedTask] = useState<string | null>(null);
  const [activityEvent, setActivityEvent] = useState<TaskTimelineEvent | null>(null);
  const parent = useOrionInteraction();
  const tasks = ribbonTaskOptions(ctx);
  const taskId = pickedTask && tasks.some((t) => t.id === pickedTask) ? pickedTask : tasks[0]?.id ?? null;
  const fanSource: FanOutSource = source.startsWith("task:") && !tasks.some((t) => `task:${t.id}` === source) ? "owner" : source;

  let flow: RibbonFlow | null = null;
  let empty: { title: string; detail: string } | null = null;
  if (layout === "fanout") {
    flow = buildFanOut(ctx, fanSource);
  } else if (taskId) {
    flow = buildBowtie(ctx, taskId);
  } else {
    empty = { title: "No tasks to center on", detail: "The Hub has no tasks loaded yet." };
  }
  // Nothing measured to draw: a chip, never a zero-width diagram. Unknown amounts keep their legend (—).
  const hasUnknown = Boolean(flow && [...flow.left, ...flow.right].some((n) => n.bands.some((b) => b.count === null)));
  if (flow && flow.knownTotal === 0) {
    const what = layout === "fanout" ? `messages, goals, or wakes from ${flow.center.label}` : `messages, wakes, commands, or files for ${flow.center.label}`;
    empty = hasUnknown
      ? { title: "No measured ribbons in this window", detail: `Nothing measured to draw for ${flow.center.label} in the ${hubWindowLabel(ctx.windowPreset)}; amounts marked — are unknown.` }
      : { title: "No ribbons in this window", detail: emptyDetail(ctx, what) };
  }

  // Commands and files have no Hub record the shell drawer can look up: their click opens the
  // drawer here with the activity row's event. Every other mark goes to the shell unchanged.
  const bands = flow ? [...flow.left, ...flow.right].flatMap((n) => n.bands) : [];
  const interaction: OrionInteraction | null = parent && {
    ...parent,
    openMark: (mark) => {
      const event = bands.find((b) => b.mark.id === mark.id)?.events[0]?.timeline;
      setActivityEvent(event ?? null);
      if (!event) parent.openMark(mark);
    },
  };

  const lists = partialListsLabel(ctx);
  const subtitle = [
    layout === "fanout"
      ? "Width is the count of messages, goals, and wakes from the source to each agent"
      : "Messages, goals, and linked wakes enter the task; commands run and files touched leave it",
    hubWindowLabel(ctx.windowPreset),
    "a wake-tagged send counts as a message and a wake",
    lists ? `only the newest ${lists} are loaded: counts are floors where the window reaches past them` : null,
    layout === "bowtie" && ctx.activityTruncated ? "activity read hit its row limit" : null,
  ].filter(Boolean).join(" · ");

  return (
    <section data-testid="orion-ribbon-flow" aria-label="Ribbon flow" style={{ ...nocCardDenseStyle, display: "flex", flexDirection: "column", gap: "0.6rem" }}>
      <header style={{ display: "flex", justifyContent: "space-between", gap: "0.75rem", flexWrap: "wrap", alignItems: "flex-start" }}>
        <div>
          <span style={{ fontSize: "0.85rem", fontWeight: 700, color: NOC_SURFACES.textPrimary }}>Ribbon Flow</span>
          <p data-testid="ribbon-subtitle" style={{ margin: "0.15rem 0 0", fontSize: "0.72rem", color: NOC_SURFACES.textMuted }}>{subtitle}</p>
        </div>
        <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
          <div role="group" aria-label="Ribbon layout" style={{ display: "inline-flex", gap: "0.25rem" }}>
            <LayoutButton active={layout === "fanout"} label="Fan-out" onClick={() => setLayout("fanout")} />
            <LayoutButton active={layout === "bowtie"} label="Bowtie" onClick={() => setLayout("bowtie")} />
          </div>
          {layout === "fanout" ? (
            <select aria-label="Ribbon source" className="noc-focusable" style={selectStyle} value={fanSource} onChange={(e) => setSource(e.target.value as FanOutSource)}>
              <option value="owner">Owner</option>
              <option value="all">All senders</option>
              {tasks.map((t) => <option key={t.id} value={`task:${t.id}`}>Task: {t.title}</option>)}
            </select>
          ) : (
            tasks.length > 0 && (
              <select aria-label="Ribbon task" className="noc-focusable" style={selectStyle} value={taskId ?? ""} onChange={(e) => setPickedTask(e.target.value)}>
                {tasks.map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}
              </select>
            )
          )}
        </div>
      </header>
      {empty || !flow ? (
        <>
          <EmptyStateChip testId="ribbon-empty" title={empty?.title ?? "No ribbons"} detail={empty?.detail} tone={anyPartial(ctx) ? "warn" : "idle"} />
          {flow && hasUnknown && <RibbonLegend flow={flow} />}
        </>
      ) : (
        <RibbonInteraction value={interaction}>
          <RibbonDiagram flow={flow} ariaLabel={`${layout === "fanout" ? "Fan-out" : "Bowtie"} ribbons for ${flow.center.label}, ${hubWindowLabel(ctx.windowPreset)}`} />
        </RibbonInteraction>
      )}
      <OrionTimelineDrawer resolution={activityEvent ? { kind: "event", event: activityEvent } : null} onClose={() => setActivityEvent(null)} />
    </section>
  );
}
