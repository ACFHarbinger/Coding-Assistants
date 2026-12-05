import { open } from "@tauri-apps/plugin-dialog";
import { useEffect, useState, type CSSProperties } from "react";
import { invoke, isTauriRuntime } from "../../../lib/tauri";
import { nocPanelStyle } from "../../common/telemetry/panel";
import { NOC_SURFACES } from "../../common/telemetry/tokens";
import {
  NATIVE_FILE_DIALOG_NOTE,
  agentConfigDefaultPath,
  pathHasHiddenSegment,
  resolveExternalConfigPath,
} from "./hiddenPath";

export interface McpExternalConfigSectionProps {
  workDir: string;
  mcpConfig: string;
  onMcpConfigChange: (content: string) => void;
}

const PRESET_PATHS = [".agent/mcp_config.json", ".agent/mcp.json"];

const chipStyle: CSSProperties = {
  fontSize: "0.75rem",
  padding: "0.2rem 0.55rem",
  borderRadius: "6px",
  background: "rgba(255,255,255,0.06)",
  border: "1px solid var(--border-color)",
  color: "var(--text-primary)",
  cursor: "pointer",
};

export default function McpExternalConfigSection({
  workDir,
  mcpConfig,
  onMcpConfigChange,
}: McpExternalConfigSectionProps) {
  const [externalConfigPath, setExternalConfigPath] = useState("");
  const [loadingConfig, setLoadingConfig] = useState(false);
  const [agentConfigFiles, setAgentConfigFiles] = useState<string[]>([]);

  useEffect(() => {
    let cancelled = false;
    const trimmed = workDir.trim();
    if (!trimmed || !isTauriRuntime()) {
      setAgentConfigFiles([]);
      return;
    }
    void invoke<string[]>("list_agent_config_files", { workDir: trimmed })
      .then((files) => {
        if (!cancelled) setAgentConfigFiles(files);
      })
      .catch(() => {
        if (!cancelled) setAgentConfigFiles([]);
      });
    return () => {
      cancelled = true;
    };
  }, [workDir]);

  const loadConfigFromPath = async (inputPath: string) => {
    const trimmed = inputPath.trim();
    if (!trimmed || loadingConfig) return;
    const resolvedPath = resolveExternalConfigPath(trimmed, workDir);
    setLoadingConfig(true);
    try {
      const content = await invoke<string>("read_file_absolute", { path: resolvedPath });
      onMcpConfigChange(content);
      setExternalConfigPath(trimmed);
    } catch (err) {
      console.error("Failed to load config from path", err);
      alert(`Failed to load config from ${trimmed}: ${err}`);
    } finally {
      setLoadingConfig(false);
    }
  };

  const browseNativeDialog = async () => {
    if (loadingConfig) return;
    setLoadingConfig(true);
    try {
      // Portal FileChooser cannot reveal dotfiles or take a theme. defaultPath
      // only asks it to start in `.agent/` when the backend honors the folder.
      const selected = await open({
        multiple: false,
        directory: false,
        defaultPath: agentConfigDefaultPath(workDir) || workDir.trim() || undefined,
        filters: [
          { name: "JSON Config", extensions: ["json"] },
          { name: "All Files", extensions: ["*"] },
        ],
      });
      if (typeof selected === "string" && selected.trim()) {
        const content = await invoke<string>("read_file_absolute", { path: selected });
        onMcpConfigChange(content);
        setExternalConfigPath(selected);
      }
    } catch (err) {
      console.error("Failed to load config", err);
      alert(`Failed to load config: ${err}`);
    } finally {
      setLoadingConfig(false);
    }
  };

  const listedPaths = agentConfigFiles.filter((path) => !PRESET_PATHS.includes(path));

  return (
    <div style={{ ...nocPanelStyle, gridColumn: "1 / -1" }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: "0.5rem",
          gap: "0.75rem",
          flexWrap: "wrap",
        }}
      >
        <label
          className="label"
          htmlFor="external-config-path"
          style={{ margin: 0, fontWeight: 700, color: NOC_SURFACES.textPrimary }}
        >
          MCP Configuration (JSON)
        </label>
        <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
          <input
            id="external-config-path"
            aria-label="External config path"
            style={{
              width: "260px",
              padding: "0.4rem 0.65rem",
              borderRadius: "6px",
              background: "rgba(0,0,0,0.3)",
              color: "white",
              border: "1px solid var(--border-color)",
              outline: "none",
              fontSize: "0.85rem",
            }}
            placeholder=".agent/mcp_config.valid.json or ~/path.json"
            value={externalConfigPath}
            onChange={(event) => setExternalConfigPath(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") void loadConfigFromPath(externalConfigPath);
            }}
          />
          <button
            className="btn-secondary"
            style={{ fontSize: "0.85rem", padding: "0.4rem 0.8rem", marginTop: 0 }}
            onClick={() => void loadConfigFromPath(externalConfigPath)}
            disabled={!externalConfigPath.trim() || loadingConfig}
          >
            {loadingConfig ? "Loading…" : "Load External Config…"}
          </button>
          <button
            className="btn-secondary"
            style={{ fontSize: "0.85rem", padding: "0.4rem 0.8rem", marginTop: 0 }}
            disabled={loadingConfig}
            onClick={() => void browseNativeDialog()}
          >
            {loadingConfig ? "Loading…" : "Browse…"}
          </button>
        </div>
      </div>
      <p style={{ margin: "0 0 0.65rem", fontSize: "0.78rem", color: "var(--text-muted)" }}>
        {NATIVE_FILE_DIALOG_NOTE}
      </p>
      <div
        style={{
          display: "flex",
          gap: "0.5rem",
          alignItems: "center",
          marginBottom: "0.65rem",
          flexWrap: "wrap",
        }}
      >
        <span style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>Quick Presets:</span>
        {PRESET_PATHS.map((path) => (
          <button
            key={path}
            type="button"
            className="chip"
            style={chipStyle}
            onClick={() => void loadConfigFromPath(path)}
            title={`Load ${path} from the active workspace`}
          >
            {path}
          </button>
        ))}
        {listedPaths.map((path) => (
          <button
            key={path}
            type="button"
            className="chip"
            style={chipStyle}
            aria-label={`Select ${path}`}
            title={
              pathHasHiddenSegment(path)
                ? `Hidden path ${path}. The system dialog does not show this file.`
                : `Load ${path} from the active workspace`
            }
            onClick={() => void loadConfigFromPath(path)}
          >
            {path}
          </button>
        ))}
      </div>
      <textarea
        aria-label="MCP configuration JSON"
        value={mcpConfig}
        onChange={(event) => onMcpConfigChange(event.target.value)}
        placeholder="Paste mcp_servers.json content here..."
        style={{
          minHeight: "200px",
          fontFamily: "var(--font-mono)",
          fontSize: "0.9rem",
          lineHeight: "1.5",
          backgroundColor: "rgba(0, 0, 0, 0.4)",
          color: "var(--text-primary)",
          border: "1px solid var(--border-color)",
          borderRadius: "8px",
          padding: "1rem",
          width: "100%",
          resize: "vertical",
          outline: "none",
        }}
      />
    </div>
  );
}
