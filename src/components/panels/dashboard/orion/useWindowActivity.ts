import { useEffect, useState } from "react";
import { invoke } from "../../../../lib/tauri";
import { windowSince, type HubWindowPreset } from "../../../common/telemetry/orion/hubWindow";
import type { ActivityFilter, ActivityItem } from "../types";

export const ACTIVITY_LIMIT = 200;

/**
 * One `hub_get_activity_view` read per window change while `enabled`. No
 * timer: the dashboard's existing refresh is the only cadence.
 */
export function useWindowActivity(enabled: boolean, windowPreset: HubWindowPreset, now: number) {
  const [state, setState] = useState<{ items: ActivityItem[] | null; truncated: boolean }>({ items: null, truncated: false });
  useEffect(() => {
    if (!enabled) return;
    let alive = true;
    const filter: ActivityFilter = { since: windowSince(windowPreset, now), limit: ACTIVITY_LIMIT };
    invoke<ActivityItem[]>("hub_get_activity_view", { filter })
      .then((items) => {
        if (alive) setState({ items: Array.isArray(items) ? items : [], truncated: Array.isArray(items) && items.length >= ACTIVITY_LIMIT });
      })
      .catch(() => {
        if (alive) setState({ items: null, truncated: false });
      });
    return () => { alive = false; };
  }, [enabled, windowPreset, now]);
  return enabled ? state : { items: null, truncated: false };
}
