import { useExtractSettings, DEFAULT_EXTRACT_SETTINGS, type ExtractSettings } from "./galleryActions";

export interface ExtractSettingsPanelProps {
  /** Called after every change with the saved (clamped) settings. */
  onChange?: (settings: ExtractSettings) => void;
  /** Open the folder picker for the default output folder. */
  onBrowseOutDir?: () => void;
}

function NumberField({ label, value, min, max, step = 1, hint, onCommit }: {
  label: string; value: number; min: number; max: number; step?: number; hint?: string; onCommit: (n: number) => void;
}) {
  return (
    <label style={{ display: "flex", flexDirection: "column", gap: "0.2rem", minWidth: "9rem" }}>
      <span className="muted" style={{ fontSize: "0.82rem" }}>{label}</span>
      <input
        type="number"
        aria-label={label}
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => { const n = Number(e.target.value); if (Number.isFinite(n)) onCommit(n); }}
      />
      {hint && <span className="muted" style={{ fontSize: "0.72rem" }}>{hint}</span>}
    </label>
  );
}

export default function ExtractSettingsPanel({ onChange, onBrowseOutDir }: ExtractSettingsPanelProps) {
  const [settings, update] = useExtractSettings();
  const set = (patch: Partial<ExtractSettings>) => {
    update(patch);
    onChange?.({ ...settings, ...patch });
  };
  return (
    <details>
      <summary style={{ cursor: "pointer" }}>Extract settings</summary>
      <div style={{ display: "flex", gap: "0.85rem", flexWrap: "wrap", marginTop: "0.6rem", alignItems: "flex-start" }}>
        <NumberField label="Seek step (ms)" value={settings.seekStepMs} min={100} max={600000} step={100} hint="Arrow-key / step-button jump" onCommit={(n) => set({ seekStepMs: n })} />
        <NumberField label="GIF colours" value={settings.gifColors} min={16} max={256} hint="16 to 256 palette entries" onCommit={(n) => set({ gifColors: n })} />
        <NumberField label="Max export fps" value={settings.fpsClamp} min={1} max={120} hint="GIF/MP4 fps is clamped to this" onCommit={(n) => set({ fpsClamp: n })} />
        <NumberField label="Encoder threads" value={settings.threads} min={0} max={64} hint="0 = automatic" onCommit={(n) => set({ threads: n })} />
        <NumberField label="Thumbnail size (px)" value={settings.thumbSize} min={64} max={512} step={8} onCommit={(n) => set({ thumbSize: n })} />
        <label style={{ display: "flex", flexDirection: "column", gap: "0.2rem", flex: "1 1 260px" }}>
          <span className="muted" style={{ fontSize: "0.82rem" }}>Default output folder</span>
          <span style={{ display: "flex", gap: "0.4rem" }}>
            <input
              type="text"
              aria-label="Default output folder"
              value={settings.defaultOutDir}
              placeholder="empty = $ROGUE_PLAY_DATA/extract"
              onChange={(e) => set({ defaultOutDir: e.target.value })}
              style={{ flex: 1 }}
            />
            {onBrowseOutDir && <button type="button" className="quiet sm" onClick={onBrowseOutDir}>Browse...</button>}
          </span>
        </label>
        <button type="button" className="quiet sm" onClick={() => set({ ...DEFAULT_EXTRACT_SETTINGS })}>Reset</button>
      </div>
    </details>
  );
}
