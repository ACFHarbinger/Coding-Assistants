/**
 * Data adapter for the 3D collaboration view (#387).
 * Same nodes and edges as the 2D constellation. Time is the #385 replay cursor
 * already applied to `ctx` (rows stop at the cursor). One mesh per agent, plus
 * the Hub, never one mesh per audit event.
 */
import type { OrionMark } from "../../../../common/telemetry/orion/interaction";
import { NOC_COLORS } from "../../../../common/telemetry/tokens";
import { buildConstellation } from "../ConstellationView";
import type { ConstellationNode } from "../../../../common/telemetry/orion";
import type { TopologyViewContext } from "../topologyTypes";

export interface ScenePoint {
  id: string;
  label: string;
  position: [number, number, number];
  radius: number;
  color: string;
  mark?: OrionMark;
}

export interface SceneLink {
  id: string;
  from: [number, number, number];
  to: [number, number, number];
  color: string;
  mark?: OrionMark;
}

export interface CollaborationScene {
  nodes: ScenePoint[];
  links: SceneLink[];
}

const RING = 2.4;

function statusColor(status: ConstellationNode["status"]): string {
  switch (status) {
    case "ok":
      return NOC_COLORS.ok;
    case "warn":
      return NOC_COLORS.warn;
    case "crit":
      return NOC_COLORS.crit;
    case "cyan":
      return NOC_COLORS.cyan;
    default:
      return NOC_COLORS.idle;
  }
}

function place(node: ConstellationNode, index: number, count: number): [number, number, number] {
  if (node.tier === 0) return [0, 0, 0];
  const degrees = node.angle !== undefined ? node.angle : (index * 360) / Math.max(1, count);
  const radians = (degrees * Math.PI) / 180;
  return [Math.cos(radians) * RING, 0, Math.sin(radians) * RING];
}

/** Live constellation graph laid out for one perspective camera. */
export function collaborationScene(ctx: TopologyViewContext): CollaborationScene {
  const graph = buildConstellation(ctx);
  const satellites = graph.nodes.filter((node) => node.tier !== 0);
  const positions = new Map<string, [number, number, number]>();
  const nodes: ScenePoint[] = graph.nodes.map((node, index) => {
    const position = place(node, index, satellites.length);
    positions.set(node.id, position);
    return {
      id: node.id,
      label: node.label,
      position,
      radius: node.tier === 0 ? 0.34 : 0.22,
      color: statusColor(node.status),
      mark: node.mark,
    };
  });
  const links: SceneLink[] = [];
  for (const edge of graph.edges) {
    const from = positions.get(edge.source);
    const to = positions.get(edge.target);
    if (!from || !to) continue;
    links.push({
      id: edge.id,
      from,
      to,
      color: edge.active ? NOC_COLORS.cyan : "#64748b",
      mark: edge.mark,
    });
  }
  return { nodes, links };
}
