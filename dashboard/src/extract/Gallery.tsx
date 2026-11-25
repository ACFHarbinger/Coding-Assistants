import { frameImageUrl, formatTimeMs, type ExtractedFrame } from "../extractApi";

export interface GalleryProps {
  galleryFrames: ExtractedFrame[];
  selectedFrameIds: string[];
  selectedFrames: ExtractedFrame[];
  activeRunId: string | null;
  activeRunMode: string | null;
  stitchHref: string;
  onSelectionChange: (ids: string[]) => void;
  onToggle: (frameId: string) => void;
  onSendToStitcher: () => void;
}

export default function Gallery({
  galleryFrames, selectedFrameIds, selectedFrames, activeRunId, activeRunMode, stitchHref,
  onSelectionChange, onToggle, onSendToStitcher,
}: GalleryProps) {
  return (
      <section className="card">
        <h2>
          <span>4. Kept Frames Gallery</span>
          <span className="badge">{galleryFrames.length} frames</span>
        </h2>

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", flexWrap: "wrap", marginBottom: "0.75rem" }}>
          <span className="muted" style={{ fontSize: "0.86rem" }}>
            {activeRunId ? `Run ${activeRunId}` : activeRunMode === "snapshot" ? "Snapshots" : "No run open"}
            {activeRunMode && activeRunId ? ` (${activeRunMode})` : ""} ·{" "}
            <strong>{selectedFrameIds.length}</strong> of {galleryFrames.length} selected
          </span>
          <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
            <button
              type="button"
              className="quiet sm"
              disabled={galleryFrames.length === 0}
              onClick={() => onSelectionChange(galleryFrames.map((f) => f.id))}
            >
              Select All
            </button>
            <button
              type="button"
              className="quiet sm"
              disabled={selectedFrameIds.length === 0}
              onClick={() => onSelectionChange([])}
            >
              Clear Selection
            </button>
            <button
              type="button"
              className="sm"
              disabled={selectedFrames.length === 0}
              onClick={onSendToStitcher}
              data-stitch-href={stitchHref}
            >
              Send to stitcher
            </button>
          </div>
        </div>

        {galleryFrames.length === 0 ? (
          <p className="muted">
            No kept frames loaded yet. Run an extraction, take a snapshot, or click View Frames on a completed run.
          </p>
        ) : (
          <div style={{ display: "grid", gap: "0.6rem", gridTemplateColumns: "repeat(auto-fill, minmax(150px, 1fr))" }}>
            {galleryFrames.map((frame) => {
              const checked = selectedFrameIds.includes(frame.id);
              const imgSrc = frameImageUrl(frame);
              return (
                <label
                  key={frame.path || frame.id}
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: "0.3rem",
                    padding: "0.5rem",
                    borderRadius: "var(--radius)",
                    border: `1px solid ${checked ? "var(--accent)" : "var(--line)"}`,
                    background: checked ? "var(--accent-soft)" : "var(--panel-raised)",
                    cursor: "pointer",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.25rem" }}>
                    <input
                      type="checkbox"
                      aria-label={`Select frame ${frame.id}`}
                      checked={checked}
                      onChange={() => onToggle(frame.id)}
                    />
                    <span className="badge">{formatTimeMs(frame.t_ms)}</span>
                  </div>
                  {imgSrc ? (
                    <img
                      src={imgSrc}
                      alt={`Frame ${frame.id} at ${formatTimeMs(frame.t_ms)}`}
                      style={{ width: "100%", height: "90px", objectFit: "cover", borderRadius: "4px" }}
                    />
                  ) : (
                    <div
                      style={{
                        height: "72px",
                        display: "flex",
                        flexDirection: "column",
                        alignItems: "center",
                        justifyContent: "center",
                        background: "var(--ink)",
                        borderRadius: "4px",
                        fontSize: "0.8rem",
                        gap: "0.15rem",
                      }}
                      className="muted"
                    >
                      <strong>#{frame.id}</strong>
                      {frame.mode && <span style={{ fontSize: "0.7rem" }}>{frame.mode}</span>}
                    </div>
                  )}
                  <span style={{ fontSize: "0.75rem", wordBreak: "break-all" }} className="muted" title={frame.path}>
                    {frame.path.split(/[\\/]/).pop() || frame.path}
                  </span>
                </label>
              );
            })}
          </div>
        )}
      </section>
  );
}
