/**
 * TOPOLOGY_VIEWS — the single registry for the Work dashboard topology
 * switcher (#381). To add a chart (#383 ribbon, #384 mirrored bars, #385
 * replay, #386 hex map): write a `({ ctx }) => JSX` view that reads only
 * `TopologyViewContext`, gives each live mark an `OrionMark`, and append one
 * entry here. The shell supplies the window, the right-click agent filter,
 * the D1 drawer, and the interaction provider.
 */
import type { ReactNode } from "react";
import { BubbleView } from "./BubbleView";
import { ConstellationView } from "./ConstellationView";
import { DotFieldView } from "./DotFieldView";
import { HoneycombView } from "./HoneycombView";
import { RadarView, RingsView } from "./RatioViews";
import type { TopologyViewContext } from "./topologyTypes";

export interface TopologyViewDefinition {
  /** Stable id (also the `data-view` attribute). */
  id: string;
  /** Switcher button label. */
  label: string;
  render: (ctx: TopologyViewContext) => ReactNode;
  /** Render even with an empty roster (e.g. workspace-wide ratios). */
  allowEmptyRoster?: boolean;
  /** Load `hub_get_activity_view` for the selected window (one query per window change, no timer). */
  needsActivity?: boolean;
  /** Agent filter keeps the agent's direct message peers (graph views). */
  filterKeepsPeers?: boolean;
}

export const TOPOLOGY_VIEWS: TopologyViewDefinition[] = [
  { id: "constellation", label: "Constellation Graph", render: (ctx) => <ConstellationView ctx={ctx} />, filterKeepsPeers: true },
  { id: "radar", label: "Radar Comparison", render: (ctx) => <RadarView ctx={ctx} /> },
  { id: "honeycomb", label: "Honeycomb Matrix", render: (ctx) => <HoneycombView ctx={ctx} /> },
  { id: "rings", label: "Radial Arcs", render: (ctx) => <RingsView ctx={ctx} />, allowEmptyRoster: true },
  { id: "bubbles", label: "Orbital Bubbles", render: (ctx) => <BubbleView ctx={ctx} /> },
  { id: "dots", label: "Dot Field", render: (ctx) => <DotFieldView ctx={ctx} />, needsActivity: true },
];
