import type { ExportFormat } from "../extractApi";
import type { ExtractMode, ExtractSize } from "../extractApi";
import { formatDuration } from "./extractSession";

export type PendingExport = "gif" | "mp4" | "extract";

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
  /** Length (ms) the next export/extract really covers (range minus cuts). */
  exportMs?: number;
  /** Length (ms) Extract Range covers (cuts are not applied to frame extraction). */
  extractMs?: number;
  hasRange?: boolean;
  cutsCount?: number;
  pending?: PendingExport | null;
  onConfirmPending?: () => void;
  onCancelPending?: () => void;
}

export default function ExportPanel({
  busy, sourcePath, sourceKind, outDirError, v0TooLong, mode, size, vertical, statusLine, exportWarning,
  onSnapshot, onExtractRange, onExport, exportMs, extractMs, hasRange = true, cutsCount = 0, pending = null,
  onConfirmPending, onCancelPending,
}: ExportPanelProps) {
  const durLabel = exportMs !== undefined ? ` (${formatDuration(exportMs)})` : "";
  const noSpan = exportMs !== undefined && exportMs <= 0;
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
          Extract Range{extractMs !== undefined ? ` (${formatDuration(extractMs)})` : ""}
        </button>
        <button
          type="button"
          className="quiet"
          disabled={busy || !sourcePath.trim() || sourceKind === "folder" || Boolean(outDirError) || noSpan}
          onClick={() => onExport("gif")}
        >
          Export Muted GIF{durLabel}
        </button>
        <button
          type="button"
          className="quiet"
          disabled={busy || !sourcePath.trim() || sourceKind === "folder" || Boolean(outDirError) || noSpan}
          onClick={() => onExport("mp4")}
        >
          Export Muted MP4{durLabel}
        </button>
      </div>

      {exportMs !== undefined && sourcePath.trim() !== "" && sourceKind === "video" && (
        <p className="muted" style={{ fontSize: "0.82rem" }} data-testid="export-span">
          {hasRange ? "Range" : "No range set: the whole file"} to export: <strong>{formatDuration(exportMs)}</strong>
          {cutsCount > 0 ? ` (after ${cutsCount} ${cutsCount === 1 ? "cut" : "cuts"})` : ""}
        </p>
      )}

      {pending && (
        <div role="alertdialog" aria-label="Confirm long export" className="error" style={{ fontSize: "0.86rem", display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
          <span>
            This {pending === "extract" ? "extraction" : `${pending.toUpperCase()} export`} covers{" "}
            <strong>{formatDuration((pending === "extract" ? extractMs : exportMs) ?? 0)}</strong>
            {hasRange ? "" : " (the whole file, no range is set)"}. Continue?
          </span>
          <button type="button" onClick={onConfirmPending}>Yes, run it</button>
          <button type="button" className="quiet" onClick={onCancelPending}>Cancel</button>
        </div>
      )}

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
