import {
  DEFAULT_EXPORT_OUT_DIR,
  DEFAULT_SNAPSHOT_OUT_DIR,
  EXTRACT_SIZES,
  SMART_METHODS,
  type BitDepth,
  type ContentTier,
  type ExtractMode,
  type ExtractSize,
  type SceneThreshold,
} from "../extractApi";

export function smartMethodIdFor(mode: ExtractMode, threshold: SceneThreshold): string {
  if (mode === "scene") return `scene:${threshold}`;
  return "mpdecimate";
}

export interface ExtractOptionsProps {
  mode: ExtractMode;
  interval: number;
  sceneThreshold: SceneThreshold;
  size: ExtractSize;
  vertical: boolean;
  bitDepth: BitDepth;
  maxFramesText: string;
  contentTier: ContentTier;
  catalog: boolean;
  gifFps: number;
  exportSpeed?: number;
  keepAudio?: boolean;
  outDir: string;
  outDirError: string | null;
  onModeChange: (mode: ExtractMode) => void;
  onIntervalChange: (frames: number) => void;
  onSceneThresholdChange: (threshold: SceneThreshold) => void;
  onSizeChange: (size: ExtractSize) => void;
  onVerticalChange: (vertical: boolean) => void;
  onBitDepthChange: (depth: BitDepth) => void;
  onMaxFramesTextChange: (text: string) => void;
  onContentTierChange: (tier: ContentTier) => void;
  onCatalogChange: (catalog: boolean) => void;
  onGifFpsChange: (fps: number) => void;
  onExportSpeedChange?: (speed: number) => void;
  onKeepAudioChange?: (keep: boolean) => void;
  onOutDirChange: (dir: string) => void;
  onBrowseOutDir: () => void;
}

const EXPORT_SPEEDS = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 3, 4];

export default function ExtractOptions({
  mode, interval, sceneThreshold, size, vertical, bitDepth, maxFramesText, contentTier, catalog, gifFps,
  exportSpeed = 1, keepAudio = false,
  outDir, outDirError, onModeChange, onIntervalChange, onSceneThresholdChange, onSizeChange, onVerticalChange,
  onBitDepthChange, onMaxFramesTextChange, onContentTierChange, onCatalogChange, onGifFpsChange,
  onExportSpeedChange, onKeepAudioChange,
  onOutDirChange, onBrowseOutDir,
}: ExtractOptionsProps) {
  const smartExtractOn = mode === "mpdecimate" || mode === "scene";
  const smartMethodId = smartMethodIdFor(mode, sceneThreshold);
  return (
        <div style={{ display: "grid", gap: "0.85rem", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))" }}>
          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
            <span className="muted">Extraction Mode</span>
            <select
              aria-label="Extraction Mode"
              value={mode}
              onChange={(e) => onModeChange(e.target.value as ExtractMode)}
            >
              <option value="v0">Extractor v0 (SBD + hold dedup)</option>
              <option value="interval">Frame Interval (every N frames)</option>
              <option value="mpdecimate">Smart Extract — mpdecimate (De-duplicate)</option>
              <option value="scene">Smart Extract — scene threshold</option>
            </select>
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
            <span className="muted">Frame Interval (1–1000 frames; stacks with Smart Extract)</span>
            <input
              aria-label="Frame Interval"
              type="number"
              min={1}
              max={1000}
              value={interval}
              onChange={(e) => {
                const v = Math.min(1000, Math.max(1, Number(e.target.value) || 1));
                onIntervalChange(v);
                // Keep Smart Extract (mpdecimate/scene) active so interval stacks before it; only switch off v0.
                if (mode === "v0") onModeChange("interval");
              }}
            />
          </label>

          <div style={{ display: "flex", flexDirection: "column", gap: "0.3rem" }}>
            <label className="inline-check" style={{ display: "inline-flex", alignItems: "center", gap: "0.45rem" }}>
              <input
                type="checkbox"
                aria-label="Smart Extract (FFmpeg)"
                checked={smartExtractOn}
                onChange={(e) => onModeChange(e.target.checked ? "mpdecimate" : "v0")}
              />
              <span>Smart Extract (FFmpeg)</span>
            </label>
            <select
              aria-label="Smart Extract method"
              value={smartMethodId}
              onChange={(e) => {
                const picked = SMART_METHODS.find((m) => m.id === e.target.value);
                if (!picked) return;
                onModeChange(picked.mode);
                if (picked.threshold !== undefined) {
                  onSceneThresholdChange(picked.threshold);
                }
              }}
            >
              {SMART_METHODS.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </select>
          </div>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
            <span className="muted">Output Size</span>
            <select
              aria-label="Output Size"
              value={size}
              onChange={(e) => onSizeChange(e.target.value as ExtractSize)}
            >
              {EXTRACT_SIZES.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>

          <div style={{ display: "flex", flexDirection: "column", gap: "0.35rem", justifyContent: "center" }}>
            <label style={{ display: "inline-flex", alignItems: "center", gap: "0.45rem" }}>
              <input
                type="checkbox"
                aria-label="Vertical Output"
                checked={vertical}
                onChange={(e) => onVerticalChange(e.target.checked)}
              />
              <span>Vertical Output (swap W×H)</span>
            </label>
            <label style={{ display: "inline-flex", alignItems: "center", gap: "0.45rem" }}>
              <input
                type="checkbox"
                aria-label="Ingest to catalog"
                checked={catalog}
                onChange={(e) => onCatalogChange(e.target.checked)}
              />
              <span>Ingest kept frames to catalog</span>
            </label>
          </div>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
            <span className="muted">GIF FPS (muted range export)</span>
            <input
              aria-label="GIF FPS"
              type="number"
              min={1}
              max={60}
              value={gifFps}
              onChange={(e) => onGifFpsChange(Math.min(60, Math.max(1, Number(e.target.value) || 24)))}
            />
          </label>

          {onExportSpeedChange && (
            <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
              <span className="muted">Export Speed (GIF/MP4)</span>
              <select
                aria-label="Export Speed"
                value={exportSpeed}
                onChange={(e) => onExportSpeedChange(Number(e.target.value) || 1)}
              >
                {EXPORT_SPEEDS.map((s) => (
                  <option key={s} value={s}>{s}x</option>
                ))}
              </select>
            </label>
          )}

          {onKeepAudioChange && (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.35rem", justifyContent: "center" }}>
              <label style={{ display: "inline-flex", alignItems: "center", gap: "0.45rem" }}>
                <input
                  type="checkbox"
                  aria-label="Keep audio in MP4 export"
                  checked={keepAudio}
                  onChange={(e) => onKeepAudioChange(e.target.checked)}
                />
                <span>Keep audio in MP4 export</span>
              </label>
            </div>
          )}

          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
            <span className="muted">Bit Depth</span>
            <select
              aria-label="Bit Depth"
              value={bitDepth}
              onChange={(e) => onBitDepthChange(Number(e.target.value) === 16 ? 16 : 8)}
            >
              <option value={8}>8-bit PNG</option>
              <option value={16}>16-bit PNG</option>
            </select>
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
            <span className="muted">Content Tier</span>
            <select
              aria-label="Content Tier"
              value={contentTier}
              onChange={(e) => onContentTierChange(e.target.value as ContentTier)}
            >
              <option value="T0">T0</option>
              <option value="T1">T1</option>
              <option value="T2">T2</option>
            </select>
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
            <span className="muted">Max Frames (optional)</span>
            <input
              aria-label="Max Frames"
              type="number"
              min={1}
              placeholder="Unlimited"
              value={maxFramesText}
              onChange={(e) => onMaxFramesTextChange(e.target.value)}
            />
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.25rem", gridColumn: "1 / -1" }}>
            <span className="muted">
              Output Folder (jobs default to $ROGUE_PLAY_DATA/extract/&lt;stem&gt;/&lt;run-id&gt;; snapshots → {DEFAULT_SNAPSHOT_OUT_DIR}, exports → {DEFAULT_EXPORT_OUT_DIR})
            </span>
            <input
              aria-label="Output folder"
              value={outDir}
              onChange={(e) => onOutDirChange(e.target.value)}
              placeholder="$ROGUE_PLAY_DATA/extract/<stem>/<run-id>"
            />
            <button type="button" className="quiet sm" style={{ alignSelf: "start" }} aria-label="Browse for output folder"
              onClick={onBrowseOutDir}>Browse…</button>
            {outDirError && <span className="error" style={{ fontSize: "0.84rem" }}>{outDirError}</span>}
          </label>
        </div>
  );
}
