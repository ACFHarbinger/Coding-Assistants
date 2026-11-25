import { useState } from "react";
import type { RecentExtractConfig } from "../extractApi";
import { pickRecentN, type RecentEntry } from "./recentsStore";

export interface RecentsProps {
  recentConfigs: RecentExtractConfig[];
  selectedRecentId: string;
  busy: boolean;
  onSelect: (id: string) => void;
  onLoad: () => void;
  onQueue: () => void;
  /** Remove one entry from the list. */
  onDelete?: (id: string) => void;
  /** Queue several entries (the N most recent) at once. */
  onQueueMany?: (entries: RecentEntry[]) => void;
}

export default function Recents({ recentConfigs, selectedRecentId, busy, onSelect, onLoad, onQueue, onDelete, onQueueMany }: RecentsProps) {
  const [count, setCount] = useState(3);
  const [note, setNote] = useState("");
  const empty = recentConfigs.length === 0;
  const selected = recentConfigs.find((r) => r.id === selectedRecentId) || recentConfigs[0];

  const addN = () => {
    if (!onQueueMany) return;
    const { picked, skipped } = pickRecentN(recentConfigs as RecentEntry[], count);
    onQueueMany(picked);
    setNote(`Queued ${picked.length}${skipped ? `, skipped ${skipped}` : ""}.`);
  };

  return (
    <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center", marginBottom: "0.85rem", paddingBottom: "0.75rem", borderBottom: "1px solid var(--line)" }}>
      <label htmlFor="extract-recent" className="muted">Recent configs:</label>
      <select
        id="extract-recent"
        aria-label="Recent extraction configs"
        value={selectedRecentId}
        onChange={(e) => onSelect(e.target.value)}
        style={{ flex: "1 1 260px" }}
        disabled={empty}
      >
        {empty ? (
          <option value="">No recent extraction runs yet</option>
        ) : (
          recentConfigs.map((item, i) => (
            <option key={item.id} value={item.id}>
              #{i + 1} {item.label}
            </option>
          ))
        )}
      </select>
      <button type="button" className="quiet sm" disabled={empty} onClick={onLoad}>Load Config</button>
      <button type="button" className="quiet sm" disabled={empty || busy} onClick={onQueue}>Add Recent to Queue</button>
      {onQueueMany && (
        <>
          <input
            type="number"
            min={1}
            max={100}
            aria-label="Number of recents to queue"
            value={count}
            onChange={(e) => setCount(Math.max(1, Math.min(100, Number(e.target.value) || 1)))}
            style={{ width: "4.5rem" }}
          />
          <button type="button" className="quiet sm" disabled={empty || busy} onClick={addN}>Add {count}</button>
        </>
      )}
      {onDelete && (
        <button
          type="button"
          className="quiet sm"
          disabled={empty || !selected}
          aria-label="Delete recent entry"
          onClick={() => selected && onDelete(selected.id)}
        >
          Delete
        </button>
      )}
      {note && <span className="muted" style={{ fontSize: "0.8rem" }}>{note}</span>}
    </div>
  );
}
