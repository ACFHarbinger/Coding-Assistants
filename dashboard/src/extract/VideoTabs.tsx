import { stemFromPath } from "../extractApi";
import type { VideoTab } from "./extractSession";

export interface VideoTabsProps {
  tabs: VideoTab[];
  activeId: string;
  message: string;
  onSelect: (id: string) => void;
  onClose: (id: string) => void;
}

/** One closable tab per opened video; each keeps its own range, cuts, tags, size, fps and position. */
export default function VideoTabs({ tabs, activeId, message, onSelect, onClose }: VideoTabsProps) {
  if (tabs.length === 0) return null;
  return (
    <div style={{ marginTop: "0.6rem" }}>
      <div role="tablist" aria-label="Active videos" style={{ display: "flex", gap: "0.3rem", flexWrap: "wrap" }}>
        {tabs.map((tab) => {
          const active = tab.id === activeId;
          const hasWork = tab.config.startMs !== null || tab.config.endMs !== null || tab.config.cutsMs.length > 0;
          return (
            <span key={tab.id} style={{ display: "inline-flex", alignItems: "center", gap: "0.15rem" }}>
              <button
                type="button"
                role="tab"
                aria-selected={active}
                className={`quiet sm${active ? " active" : ""}`}
                title={tab.id}
                onClick={() => onSelect(tab.id)}
              >
                {stemFromPath(tab.id)}
                {hasWork ? " •" : ""}
              </button>
              <button
                type="button"
                className="quiet sm"
                aria-label={`Close ${stemFromPath(tab.id)}`}
                title="Close this video tab"
                onClick={() => onClose(tab.id)}
              >
                ×
              </button>
            </span>
          );
        })}
      </div>
      {message && (
        <p className="muted" role="status" style={{ fontSize: "0.82rem" }}>
          {message}
        </p>
      )}
    </div>
  );
}
