/**
 * One 3D collaboration view (#387). The template is three pieces: the scene
 * adapter, the canvas host, and this panel (toggle, readout, 2D fallback).
 */
import { useCallback, useMemo, useState } from "react";
import { formatMarkValue, orionMarkProps, useOrionInteraction, usePrefersReducedMotion } from "../../../../common/telemetry/orion/interaction";
import { NOC_COLORS, NOC_SURFACES } from "../../../../common/telemetry/tokens";
import { ConstellationView } from "../ConstellationView";
import { partialListsLabel, type TopologyViewContext } from "../topologyTypes";
import { replayWindowLabel } from "../replayTimeline";
import type { WebglMount, WebglPick } from "./mountWebglScene";
import { collaborationScene, type CollaborationScene } from "./sceneModel";
import { WebglCanvasHost } from "./WebglCanvasHost";

export interface Collaboration3dViewProps {
  ctx: TopologyViewContext;
  /** Test seam. Production uses the three.js scene. */
  mountScene?: (canvas: HTMLCanvasElement, model: CollaborationScene) => WebglMount;
}

export function Collaboration3dView({ ctx, mountScene }: Collaboration3dViewProps) {
  const [unavailable, setUnavailable] = useState<"webgl-context" | "webgl-context-lost" | null>(null);
  const [orbit, setOrbit] = useState(false);
  const reducedMotion = usePrefersReducedMotion();
  const interaction = useOrionInteraction();
  const model = useMemo(
    () => collaborationScene(ctx),
    [ctx],
  );
  const onUnavailable = useCallback((reason: "webgl-context" | "webgl-context-lost") => {
    setUnavailable(reason);
  }, []);
  const onPick = useCallback((hit: WebglPick, button: "left" | "right") => {
    if (!interaction) return;
    const mark = hit.kind === "node"
      ? model.nodes.find((node) => node.id === hit.id)?.mark
      : model.links.find((link) => link.id === hit.id)?.mark;
    if (!mark) return;
    if (button === "right") {
      if (mark.agentId) interaction.setAgentFilter(mark.agentId);
      return;
    }
    if (mark.target) interaction.openMark(mark);
  }, [interaction, model]);

  if (unavailable) {
    const reason = unavailable === "webgl-context-lost" ? "WebGL context was lost" : "WebGL is unavailable";
    return (
      <div data-testid="orion-collaboration-fallback">
        <p role="status" style={{ margin: "0 0 0.6rem", color: NOC_SURFACES.textMuted, fontSize: "0.78rem" }}>
          {reason}. Showing the 2D constellation.
        </p>
        <ConstellationView ctx={ctx} />
      </div>
    );
  }

  const lists = partialListsLabel(ctx);
  const note = lists ? ` · only the newest ${lists} are loaded` : "";
  const marks = [
    ...model.nodes.map((node) => node.mark),
    ...model.links.map((link) => link.mark),
  ].filter((mark) => mark != null);

  return (
    <div data-testid="orion-collaboration-3d" data-node-count={model.nodes.length} data-link-count={model.links.length}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: "0.75rem", alignItems: "center", marginBottom: "0.45rem" }}>
        <p style={{ margin: 0, color: NOC_SURFACES.textMuted, fontSize: "0.75rem" }}>
          Agents, messages, goals, and Hub wakes · {replayWindowLabel(ctx)}{note}
        </p>
        <button
          type="button"
          className="noc-focusable"
          aria-pressed={orbit}
          onClick={() => setOrbit((on) => !on)}
          style={{
            background: orbit ? "rgba(56, 189, 248, 0.2)" : "transparent",
            border: `1px solid ${orbit ? NOC_COLORS.cyan : NOC_SURFACES.border}`,
            color: orbit ? "#ffffff" : NOC_SURFACES.textMuted,
            borderRadius: "4px",
            padding: "0.25rem 0.6rem",
            fontSize: "0.74rem",
            cursor: "pointer",
          }}
        >
          Cinematic orbit
        </button>
      </div>
      <WebglCanvasHost
        model={model}
        orbit={orbit}
        reducedMotion={reducedMotion}
        onUnavailable={onUnavailable}
        onPick={onPick}
        mountScene={mountScene}
      />
      <ul aria-label="3D collaboration marks" style={{ listStyle: "none", margin: "0.45rem 0 0", padding: 0, display: "flex", flexWrap: "wrap", gap: "0.35rem" }}>
        {marks.map((mark) => (
          <li key={mark.id}>
            <button
              type="button"
              className="noc-focusable"
              {...orionMarkProps(mark, interaction)}
              aria-label={`${mark.label}, ${mark.bucket}, ${mark.provenance}`}
              style={{
                background: "transparent",
                border: `1px solid ${NOC_SURFACES.border}`,
                color: NOC_SURFACES.textSecondary,
                borderRadius: "4px",
                padding: "0.15rem 0.4rem",
                fontSize: "0.72rem",
                cursor: "pointer",
              }}
            >
              {mark.label}: {formatMarkValue(mark)}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
