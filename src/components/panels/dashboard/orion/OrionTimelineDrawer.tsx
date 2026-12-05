import { TimelineDetailDrawer } from "../timeline/TimelineDetailDrawer";
import { nocCardDenseStyle } from "../../../common/telemetry/panel";
import { NOC_SURFACES } from "../../../common/telemetry/tokens";
import type { DrawerResolution } from "./timelineEvents";

/**
 * The D1 timeline drawer opened by a left click on an Orion mark. Task marks
 * are routed by the caller (they switch to the Task Timeline tab instead).
 */
export function OrionTimelineDrawer({ resolution, onClose }: { resolution: DrawerResolution | null; onClose: () => void }) {
  if (!resolution || resolution.kind === "task") return null;
  if (resolution.kind === "empty") {
    return (
      <div role="region" aria-label="Event detail drawer" style={{ ...nocCardDenseStyle, display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem" }}>
        <span style={{ fontSize: "0.82rem", color: NOC_SURFACES.textMuted }}>{resolution.message}</span>
        <button type="button" aria-label="Close event details" className="btn-secondary noc-focusable" onClick={onClose} style={{ padding: "0.2rem 0.55rem", fontSize: "0.78rem" }}>
          {"✕"}
        </button>
      </div>
    );
  }
  return <TimelineDetailDrawer event={resolution.event} onClose={onClose} />;
}
