/**
 * Ribbon Flow view for the Work dashboard topology switcher (#383). Fan-out
 * splits the owner (or a selected task) into ribbons toward each agent;
 * Bowtie shows a task's inbound sends and outbound commands and files.
 * Reads only the TopologyViewContext; the shell supplies window, filter,
 * drawer, and the activity rows (`needsActivity`).
 */
import { useState } from "react";
import { hubWindowLabel } from "../../../common/telemetry/orion/hubWindow";
import { OrionRibbonFlow, RibbonFlowChip } from "../../../common/telemetry/orion/OrionRibbonFlow";
import { NOC_COLORS, NOC_SURFACES } from "../../../common/telemetry/tokens";
import {
  buildBowtie,
  buildFanOut,
  defaultBowtieTask,
  FLOW_COLORS,
  FLOW_LABELS,
  taskOptions,
  type FlowPartKey,
  type SideState,
} from "./ribbonFlow";
import { partialListsLabel, type TopologyTask, type TopologyViewContext } from "./topologyTypes";

type Layout = "fan" | "bowtie";
const LAYOUTS: Array<{ id: Layout; label: string }> = [
  { id: "fan", label: "Fan-out" },
  { id: "bowtie", label: "Bowtie" },
];
const OWNER = "owner";

const chip = (state: SideState) => (state.kind === "empty" ? <RibbonFlowChip text={state.text} provenance={state.provenance} /> : undefined);

function toggleStyle(active: boolean) {
  return {
    background: active ? "rgba(56, 189, 248, 0.2)" : "transparent",
    border: `1px solid ${active ? NOC_COLORS.cyan : NOC_SURFACES.border}`,
    borderRadius: "4px",
    padding: "0.15rem 0.45rem",
    color: active ? "#ffffff" : NOC_SURFACES.textMuted,
    fontSize: "0.72rem",
    fontWeight: active ? 700 : 500,
    cursor: "pointer",
  } as const;
}

function SourcePicker({ value, tasks, withOwner, onChange }: { value: string; tasks: TopologyTask[]; withOwner: boolean; onChange: (next: string) => void }) {
  return (
    <select
      aria-label="Ribbon source"
      className="noc-focusable"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      style={{ background: NOC_SURFACES.bgDeep, color: NOC_SURFACES.textPrimary, border: `1px solid ${NOC_SURFACES.border}`, borderRadius: "4px", fontSize: "0.72rem", padding: "0.15rem 0.3rem", maxWidth: "16rem" }}
    >
      {withOwner && <option value={OWNER}>Owner</option>}
      {tasks.map((t) => (
        <option key={t.id} value={t.id}>{`Task: ${t.title} (${t.status})`}</option>
      ))}
    </select>
  );
}

function Legend({ keys, notes }: { keys: FlowPartKey[]; notes: string[] }) {
  return (
    <div data-testid="ribbon-legend" style={{ display: "flex", flexDirection: "column", gap: "0.3rem", fontSize: "0.72rem", color: NOC_SURFACES.textMuted }}>
      <div style={{ display: "flex", gap: "0.9rem", flexWrap: "wrap" }}>
        {keys.map((k) => (
          <span key={k} style={{ display: "inline-flex", alignItems: "center", gap: "0.3rem" }}>
            <span aria-hidden style={{ width: 10, height: 10, borderRadius: 2, background: FLOW_COLORS[k] }} />
            {FLOW_LABELS[k]}
          </span>
        ))}
      </div>
      {notes.map((note) => <span key={note}>{note}</span>)}
    </div>
  );
}

export function RibbonFlowView({ ctx }: { ctx: TopologyViewContext }) {
  const [layout, setLayout] = useState<Layout>("fan");
  const [fanSource, setFanSource] = useState(OWNER);
  const [taskChoice, setTaskChoice] = useState<string | null>(null);
  const tasks = taskOptions(ctx.data.tasks);
  const known = (id: string | null) => Boolean(id && tasks.some((t) => t.id === id));
  const fanValue = known(fanSource) ? fanSource : OWNER;
  const bowtieTask = known(taskChoice) ? taskChoice : defaultBowtieTask(ctx, tasks);

  const bucket = hubWindowLabel(ctx.windowPreset);
  const lists = partialListsLabel(ctx);
  const capNote = lists ? ` · only the newest ${lists} are loaded: widths are floors` : "";
  const controls = (
    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
      <div role="group" aria-label="Ribbon layout" style={{ display: "inline-flex", gap: "0.25rem" }}>
        {LAYOUTS.map((l) => (
          <button key={l.id} type="button" className="noc-focusable" aria-pressed={layout === l.id} onClick={() => setLayout(l.id)} style={toggleStyle(layout === l.id)}>
            {l.label}
          </button>
        ))}
      </div>
      {layout === "fan" ? (
        <SourcePicker value={fanValue} tasks={tasks} withOwner onChange={(next) => { setFanSource(next); if (next !== OWNER) setTaskChoice(next); }} />
      ) : (
        bowtieTask && <SourcePicker value={bowtieTask} tasks={tasks} withOwner={false} onChange={setTaskChoice} />
      )}
    </div>
  );

  if (layout === "bowtie" && !bowtieTask) {
    return (
      <OrionRibbonFlow
        title="Hub Ribbon Flow"
        subtitle={`Task bowtie · ${bucket}`}
        layout="bowtie"
        hub={null}
        right={[]}
        controls={controls}
        empty={<RibbonFlowChip text="No tasks loaded, so there is no task to centre the bowtie on." provenance="measured" />}
      />
    );
  }

  const diagram = layout === "fan"
    ? buildFanOut(ctx, fanValue === OWNER ? { kind: "owner" } : { kind: "task", taskId: fanValue })
    : buildBowtie(ctx, bowtieTask!);
  const nothing = diagram.left.length === 0 && diagram.right.length === 0;
  const empty = !nothing ? undefined : layout === "fan" ? chip(diagram.rightState) : (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-start", gap: "0.4rem" }}>
      {chip(diagram.leftState)}
      {chip(diagram.rightState)}
    </div>
  );
  const subtitle = layout === "fan"
    ? `Messages, goals, and wakes from ${diagram.hub.label} to each agent · ${bucket}${capNote}`
    : `Inbound messages, goals, and wakes; outbound commands run and files touched · ${bucket}${capNote}`;

  return (
    <OrionRibbonFlow
      title="Hub Ribbon Flow"
      subtitle={subtitle}
      layout={layout}
      hub={diagram.hub}
      left={diagram.left}
      right={diagram.right}
      leftChip={layout === "bowtie" ? chip(diagram.leftState) : undefined}
      rightChip={layout === "bowtie" ? chip(diagram.rightState) : undefined}
      empty={empty}
      controls={controls}
      footer={!nothing && <Legend keys={layout === "fan" ? ["messages", "goals", "wakes"] : ["messages", "goals", "wakes", "commands", "files"]} notes={diagram.notes} />}
    />
  );
}
