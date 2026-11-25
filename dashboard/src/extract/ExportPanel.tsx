import type { ExportFormat } from "../extractApi";
import type { ExtractMode, ExtractSize } from "../extractApi";

export interface ExportPanelProps {
  busy: boolean;
  sourcePath: string;
  sourceKind: "video" | "folder";
  outDirError: string | null;
  v0TooLong: boolean;
  mode: ExtractMode;
  size: ExtractSize;
  vertical: boolean;
  statusLine: string;
  exportWarning: string;
  onSnapshot: () => void;
  onExtractRange: () => void;
  onExport: (format: ExportFormat) => void;
}

export default function ExportPanel({
  busy, sourcePath, sourceKind, outDirError, v0TooLong, mode, size, vertical, statusLine, exportWarning,
  onSnapshot, onExtractRange, onExport,
}: ExportPanelProps) {
  return (
    <>
      <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
        <button
          type="button"
          className="quiet"
          disabled={busy || !sourcePath.trim() || sourceKind === "folder" || Boolean(outDirError)}
          onClick={onSnapshot}
        >
          Snapshot Frame
        </button>
        <button
          type="button"
          disabled={busy || !sourcePath.trim() || Boolean(outDirError) || v0TooLong}
          title={v0TooLong ? "Set a range or Max Frames first (v0 on a source over 2 minutes)" : undefined}
          onClick={onExtractRange}
        >
          Extract Range
        </button>
        <button
          type="button"
          className="quiet"
          disabled={busy || !sourcePath.trim() || sourceKind === "folder" || Boolean(outDirError)}
          onClick={() => onExport("gif")}
        >
          Export Muted GIF
        </button>
        <button
          type="button"
          className="quiet"
          disabled={busy || !sourcePath.trim() || sourceKind === "folder" || Boolean(outDirError)}
          onClick={() => onExport("mp4")}
        >
          Export Muted MP4
        </button>
      </div>

      {mode === "v0" && (size !== "native" || vertical) && (
        <p className="muted" style={{ fontSize: "0.82rem" }}>
          Note: Extractor v0 always writes native-size frames; switch to Frame Interval or Smart Extract to apply output size or Vertical Output.
        </p>
      )}

      <p className="ok" role="status" aria-live="polite" data-testid="extract-status-line" style={{ fontSize: "0.88rem" }}>
        {statusLine}
      </p>
      {exportWarning && (
        <p className="error" role="alert" data-testid="export-warning" style={{ fontSize: "0.86rem" }}>
          {exportWarning}
        </p>
      )}
    </>
  );
}
