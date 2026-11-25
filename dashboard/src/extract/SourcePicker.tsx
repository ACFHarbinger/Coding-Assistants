export interface SourcePickerProps {
  sourceKind: "video" | "folder";
  sourcePath: string;
  busy: boolean;
  onKindChange: (kind: "video" | "folder") => void;
  onPathChange: (path: string) => void;
  onBrowse: () => void;
  onProbe: () => void;
}

export default function SourcePicker({
  sourceKind, sourcePath, busy, onKindChange, onPathChange, onBrowse, onProbe,
}: SourcePickerProps) {
  return (
    <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", alignItems: "end" }}>
      <div style={{ display: "flex", gap: "0.4rem" }} role="group" aria-label="Source kind">
        <button
          type="button"
          className={`quiet sm${sourceKind === "video" ? " active" : ""}`}
          aria-pressed={sourceKind === "video"}
          onClick={() => onKindChange("video")}
        >
          Video file
        </button>
        <button
          type="button"
          className={`quiet sm${sourceKind === "folder" ? " active" : ""}`}
          aria-pressed={sourceKind === "folder"}
          onClick={() => onKindChange("folder")}
        >
          Episode folder
        </button>
      </div>

      <label style={{ flex: "1 1 320px", display: "flex", flexDirection: "column", gap: "0.2rem" }}>
        <span className="muted">
          {sourceKind === "video" ? "Video path (read-only)" : "Episode folder path (read-only)"}
        </span>
        <input
          aria-label="Source path"
          value={sourcePath}
          onChange={(e) => onPathChange(e.target.value)}
          placeholder={sourceKind === "video" ? "/path/to/episode.mkv" : "/path/to/episode-folder"}
        />
      </label>

      <button type="button" aria-label="Browse for source" onClick={onBrowse}>
        {sourceKind === "video" ? "Browse for video…" : "Browse for folder…"}
      </button>

      <button
        type="button"
        className="quiet"
        disabled={busy || !sourcePath.trim() || sourceKind === "folder"}
        title={sourceKind === "folder" ? "Probe expects a single video file" : "Probe video stream with ffprobe"}
        onClick={onProbe}
      >
        Probe source
      </button>
    </div>
  );
}
