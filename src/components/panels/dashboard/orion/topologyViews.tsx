/**
 * TOPOLOGY_VIEWS — the single registry for the Work dashboard topology
 * switcher (#381). To add a chart (#383 ribbon, #384 mirrored bars, #385
 * replay, #386 hex map, #387 3D template): write a `({ ctx }) => JSX` view that reads only
 * `TopologyViewContext`, gives each live mark an `OrionMark`, and append one
 * entry here. The shell supplies the window, the right-click agent filter,
 * the D1 drawer, and the interaction provider.
 *
 * `ctx.data.messages` and `ctx.data.wakes` are capped lists. Anything built
 * from them takes its provenance from the window-aware coverage on the ctx
 * (`messagesPartial`, `wakesPartial`, and the coverage starts): counts use
 * `countFields` / `floorText` (a `≥ n` floor, estimated, when partial),
 * ratios become estimated without `≥`, a bucket uses `coveredFrom(ctx,
 * bucketStart)`, and an agent's last-seen uses `lastSeenProvenance` (unknown
 * reads as an em dash and is never toned idle or quiet).
 */
import type { ReactNode } from "react";
import { BubbleView } from "./BubbleView";
import { Collaboration3dSlot } from "./collaboration3d/Collaboration3dSlot";
import { ConstellationView } from "./ConstellationView";
import { DotFieldView } from "./DotFieldView";
import { HoneycombView } from "./HoneycombView";
import { MirroredBarsView } from "./MirroredBarsView";
import { RadarView, RingsView } from "./RatioViews";
import { RibbonFlowView } from "./RibbonFlowView";
import type { TopologyViewContext } from "./topologyTypes";
import { WorkspaceMapView } from "./WorkspaceMapView";

export interface TopologyViewDefinition {
  /** Stable id (also the `data-view` attribute). */
  id: string;
  /** Switcher button label. */
  label: string;
  render: (ctx: TopologyViewContext) => ReactNode;
  /** Render even with an empty roster (e.g. workspace-wide ratios). */
  allowEmptyRoster?: boolean;
  /** Load `hub_get_activity_view` for the selected window and agent filter (one query per change, no timer). */
  needsActivity?: boolean;
  /** Load the `hub_get_scorecard` agent rows into `ctx.scorecard` (one read per data refresh, no timer). */
  needsScorecard?: boolean;
  /** Agent filter keeps the agent's direct message peers (graph views). */
  filterKeepsPeers?: boolean;
  /** Show the #385 replay scrubber; while replaying, `ctx.replay` is set and messages/wakes stop at its cursor. */
  replay?: boolean;
}

export const TOPOLOGY_VIEWS: TopologyViewDefinition[] = [
  { id: "constellation", label: "Constellation Graph", render: (ctx) => <ConstellationView ctx={ctx} />, filterKeepsPeers: true, replay: true },
  { id: "radar", label: "Radar Comparison", render: (ctx) => <RadarView ctx={ctx} /> },
  { id: "honeycomb", label: "Honeycomb Matrix", render: (ctx) => <HoneycombView ctx={ctx} />, replay: true },
  { id: "rings", label: "Radial Arcs", render: (ctx) => <RingsView ctx={ctx} />, allowEmptyRoster: true },
  { id: "bubbles", label: "Orbital Bubbles", render: (ctx) => <BubbleView ctx={ctx} />, needsScorecard: true },
  { id: "dots", label: "Dot Field", render: (ctx) => <DotFieldView ctx={ctx} />, needsActivity: true },
  { id: "ribbon", label: "Ribbon Flow", render: (ctx) => <RibbonFlowView ctx={ctx} />, needsActivity: true },
  { id: "mirrored", label: "Mirrored Bars", render: (ctx) => <MirroredBarsView ctx={ctx} /> },
  { id: "workspace-map", label: "Workspace Map", render: (ctx) => <WorkspaceMapView ctx={ctx} />, needsActivity: true, allowEmptyRoster: true },
  { id: "collaboration-3d", label: "3D Collaboration", render: (ctx) => <Collaboration3dSlot ctx={ctx} />, filterKeepsPeers: true, replay: true },
];
