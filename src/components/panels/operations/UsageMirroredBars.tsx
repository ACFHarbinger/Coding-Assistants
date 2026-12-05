/**
 * Operations Usage mirrored bars (#384), beside the quota bars and inside
 * `UsageOrionSection` (right-click agent filter + D1 drawer from #382).
 *
 * Agents whose quota row carries provider token counts for the selected
 * window show tokens out vs cached returned; the rest show messages sent vs
 * received. Reads: the `quotas` Usage already holds, and one
 * `hub_list_messages` read on mount (the list the Work dashboard loads). No
 * timer; a window click only recomputes.
 */
import { useEffect, useMemo, useState } from "react";
import { invoke } from "../../../lib/tauri";
import { DEFAULT_HUB_WINDOW, hubWindowLabel, type HubWindowPreset } from "../../common/telemetry/orion/hubWindow";
import { OrionWindowControl, useOrionInteraction } from "../../common/telemetry/orion/interaction";
import { OrionMirroredBars } from "../../common/telemetry/orion/OrionMirroredBars";
import { NOC_SURFACES } from "../../common/telemetry/tokens";
import { buildMirrorGroups } from "../dashboard/orion/mirrorSeries";
import { listCoverage, MESSAGE_LIST_LIMIT, type TopologyMessage } from "../dashboard/orion/topologyTypes";
import type { AgentRecord, ProviderQuota } from "../hub/types";

export function UsageMirroredBars({ agents, quotas }: { agents: AgentRecord[]; quotas: ProviderQuota[] }) {
  const interaction = useOrionInteraction();
  const [windowPreset, setWindowPreset] = useState<HubWindowPreset>(DEFAULT_HUB_WINDOW);
  // null until loaded, and on error: message sides are then unknown, never zero.
  const [messages, setMessages] = useState<TopologyMessage[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    invoke<TopologyMessage[]>("hub_list_messages", { to: null, status: null })
      .then((rows) => { if (alive) setMessages(Array.isArray(rows) ? rows : null); })
      .catch((e) => { if (alive) setError(String(e)); });
    return () => { alive = false; };
  }, []);

  // Captured once per window or data change; nothing ticks on its own.
  const now = useMemo(() => Date.now(), [windowPreset, quotas, messages]);
  // Judged on the unfiltered list: the backend cap applies before any agent filter.
  const partial = useMemo(() => (messages ? listCoverage(messages, MESSAGE_LIST_LIMIT, windowPreset, now).partial : false), [messages, windowPreset, now]);
  const filter = interaction?.agentFilter ?? null;
  const shown = filter ? agents.filter((a) => a.id === filter) : agents;
  const groups = buildMirrorGroups({ agents: shown, messages, messagesPartial: partial, quotas, windowPreset, now });

  return (
    <div data-testid="usage-mirrored-bars" style={{ display: "flex", flexDirection: "column", gap: "0.4rem" }}>
      {error && <p role="alert" style={{ color: NOC_SURFACES.textMuted, margin: 0, fontSize: "0.8rem" }}>{error}</p>}
      <OrionMirroredBars
        title="Mirrored Usage Bars"
        subtitle={`Per agent, ${hubWindowLabel(windowPreset)}: provider tokens out vs cached where reported for the window, else messages sent vs received. A missing side is an em dash.`}
        groups={groups}
        toolbar={<OrionWindowControl value={windowPreset} onChange={setWindowPreset} />}
        empty="No agents registered."
      />
    </div>
  );
}
