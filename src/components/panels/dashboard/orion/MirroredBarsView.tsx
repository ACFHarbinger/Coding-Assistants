/**
 * Work dashboard mirrored bars (#384). The dashboard loads no provider token
 * counts (those live in Operations Usage quotas), so every agent shows
 * messages sent vs received in the selected window, with the #382 coverage
 * floors. The shell supplies the window, the right-click agent filter, and
 * the D1 drawer.
 */
import { OrionMirroredBars } from "../../../common/telemetry/orion/OrionMirroredBars";
import { hubWindowLabel } from "../../../common/telemetry/orion/hubWindow";
import { buildMirrorGroups } from "./mirrorSeries";
import type { TopologyViewContext } from "./topologyTypes";

export function MirroredBarsView({ ctx }: { ctx: TopologyViewContext }) {
  const groups = buildMirrorGroups({
    agents: ctx.data.agents,
    messages: ctx.data.messages,
    messagesPartial: ctx.messagesPartial,
    windowPreset: ctx.windowPreset,
    now: ctx.now,
  });
  return (
    <OrionMirroredBars
      title="Mirrored Message Bars"
      subtitle={`Per agent, ${hubWindowLabel(ctx.windowPreset)}: sent on the left, received on the right. Provider token counts are not loaded here; Operations Usage shows tokens out vs cached where providers report them.`}
      groups={groups}
      empty="No workspace agents to compare."
    />
  );
}
