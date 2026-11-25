import type { RecentExtractConfig } from "../extractApi";

export interface RecentsProps {
  recentConfigs: RecentExtractConfig[];
  selectedRecentId: string;
  busy: boolean;
  onSelect: (id: string) => void;
  onLoad: () => void;
  onQueue: () => void;
}

export default function Recents({ recentConfigs, selectedRecentId, busy, onSelect, onLoad, onQueue }: RecentsProps) {
  return (
        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center", marginBottom: "0.85rem", paddingBottom: "0.75rem", borderBottom: "1px solid var(--line)" }}>
          <label htmlFor="extract-recent" className="muted">Recent configs:</label>
          <select
            id="extract-recent"
            aria-label="Recent extraction configs"
            value={selectedRecentId}
            onChange={(e) => onSelect(e.target.value)}
            style={{ flex: "1 1 260px" }}
            disabled={recentConfigs.length === 0}
          >
            {recentConfigs.length === 0 ? (
              <option value="">No recent extraction runs yet</option>
            ) : (
              recentConfigs.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))
            )}
          </select>
          <button type="button" className="quiet sm" disabled={recentConfigs.length === 0} onClick={onLoad}>
            Load Config
          </button>
          <button type="button" className="quiet sm" disabled={recentConfigs.length === 0 || busy} onClick={onQueue}>
            Add Recent to Queue
          </button>
        </div>
  );
}
