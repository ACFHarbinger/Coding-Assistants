import { useState } from "react";
import { invoke } from "../../lib/tauri";
import { ModelSelect } from "./config/ModelSelect";
import WorkSessionSection from "./config/WorkSessionSection";
import DetectedProcessesSection from "./config/DetectedProcessesSection";
import WorkspaceRootSection from "./config/WorkspaceRootSection";
import McpExternalConfigSection from "./config/McpExternalConfigSection";
import type { AgentConfig, AgentResources, DetectedProcess, ModelConfig, RoleConfig, TeamMember, WorkSession } from "./config/types";
import { processTargetId, spawnedRoleTeamMember } from "./config/types";
import HarnessReadinessPanel from "./harness/HarnessReadinessPanel";
import { NOC_SURFACES } from "../common/telemetry/tokens";

export type { AgentConfig, AgentResources, DetectedProcess, ModelConfig, RoleConfig, TeamMember, WorkSession } from "./config/types";

interface ConfigPanelProps {
  config: AgentConfig;
  setConfig: React.Dispatch<React.SetStateAction<AgentConfig>>;
  availableModels: Record<string, string[]>;
  resources: AgentResources;
  PROVIDERS: Record<string, string>;
  onPreview: (type: string, name?: string) => Promise<void>;
  teamMemberIds: string[];
  onAddAgent: (agent: TeamMember) => void;
  onRemoveAgent: (agent: TeamMember) => void;
  onCreateWorkSession: (name: string) => Promise<void>;
  workSessions?: WorkSession[];
  activeWorkSessionId?: string | null;
  onSelectWorkSession?: (sessionId: string | null) => void;
  onSwitchToChatView?: () => void;
  activeWorkSessionName: string | null;
  onOpenTerminalGrid?: (harness?: string) => void;
}

export default function ConfigPanel({
  config,
  setConfig,
  availableModels,
  resources,
  PROVIDERS,
  onPreview,
  teamMemberIds,
  onAddAgent,
  onRemoveAgent,
  onCreateWorkSession,
  workSessions = [],
  activeWorkSessionId = null,
  onSelectWorkSession,
  onSwitchToChatView,
  activeWorkSessionName,
  onOpenTerminalGrid,
}: ConfigPanelProps) {
  const [detectedProcesses, setDetectedProcesses] = useState<DetectedProcess[]>([]);
  const [detecting, setDetecting] = useState(false);
  const [detectError, setDetectError] = useState("");
  const [hasScanned, setHasScanned] = useState(false);
  const [addedPids, setAddedPids] = useState<number[]>([]);
  const [workSessionName, setWorkSessionName] = useState("");
  const [creatingWorkSession, setCreatingWorkSession] = useState(false);
  const [sessionError, setSessionError] = useState("");
  const [workspaceNotice, setWorkspaceNotice] = useState("");

  const createWorkSession = async () => {
    const trimmed = workSessionName.trim();
    if (!trimmed || creatingWorkSession) return;
    if (trimmed.length > 120) {
      setSessionError("Work session name must be between 1 and 120 characters.");
      return;
    }
    setCreatingWorkSession(true);
    setSessionError("");
    try {
      await onCreateWorkSession(trimmed);
      setWorkSessionName("");
      if (onSwitchToChatView) onSwitchToChatView();
    } catch (error) {
      const msg = error instanceof Error ? error.message : String(error);
      setSessionError(msg.replace(/^Error:\s*/, ""));
    } finally {
      setCreatingWorkSession(false);
    }
  };

  const applyWorkspace = (newPath: string) => {
    const path = newPath.trim();
    if (!path) return;
    try {
      localStorage.setItem("ca.workspaceRoot", path);
    } catch {}
    setConfig(prev => ({ ...prev, work_dir: path }));
    setWorkspaceNotice(`Workspace active: ${path}`);
    setTimeout(() => setWorkspaceNotice(""), 4000);
  };


  const loadWorkSession = (sessionId: string) => {
    if (!sessionId) return;
    setSessionError("");
    try {
      if (onSelectWorkSession) onSelectWorkSession(sessionId);
      if (onSwitchToChatView) onSwitchToChatView();
    } catch (error) {
      const msg = error instanceof Error ? error.message : String(error);
      setSessionError(msg.replace(/^Error:\s*/, ""));
    }
  };

  const detectProcesses = async () => {
    if (hasScanned) {
      setHasScanned(false);
      setDetectedProcesses([]);
      setDetectError("");
      return;
    }
    setDetecting(true);
    setDetectError("");
    try {
      setDetectedProcesses(await invoke<DetectedProcess[]>("detect_agent_processes"));
      setHasScanned(true);
    } catch (error) {
      setDetectError(String(error));
    } finally {
      setDetecting(false);
    }
  };

  const addDetectedProcess = (process: DetectedProcess) => {
    setConfig(prev => ({
      ...prev,
      roles: [...prev.roles, {
        name: `${process.agent} · PID ${process.pid}`,
        config: { provider: process.provider, model: process.model },
        origin: "existing",
        process_pid: process.pid
      }]
    }));
    setAddedPids(prev => [...prev, process.pid]);
    onAddAgent({
      id: `process:${process.pid}`,
      target_id: processTargetId(process),
      name: process.agent,
      provider: process.provider,
      model: process.model,
      origin: "existing"
    });
  };

  const removeDetectedProcess = (process: DetectedProcess) => {
    setConfig(prev => ({
      ...prev,
      roles: prev.roles.filter(role => role.process_pid !== process.pid)
    }));
    setAddedPids(prev => prev.filter(pid => pid !== process.pid));
    onRemoveAgent({
      id: `process:${process.pid}`,
      target_id: processTargetId(process),
      name: process.agent,
      provider: process.provider,
      model: process.model,
      origin: "existing"
    });
  };

  const addSpawnedRole = (index: number, role: RoleConfig) => {
    onAddAgent(spawnedRoleTeamMember(index, role));
  };

  const removeSpawnedRole = (index: number, role: RoleConfig) => {
    onRemoveAgent(spawnedRoleTeamMember(index, role));
  };

  const handleProviderChange = (index: number, provider: string) => {
    setConfig(prev => {
      const newRoles = [...prev.roles];
      const models = availableModels[provider] || [];
      newRoles[index] = {
        ...newRoles[index],
        config: {
          ...newRoles[index].config,
          provider,
          model: models[0] || ""
        }
      };
      return { ...prev, roles: newRoles };
    });
  };

  const updateRoleConfig = (index: number, field: keyof ModelConfig, value: any) => {
    setConfig(prev => {
      const newRoles = [...prev.roles];
      newRoles[index] = {
        ...newRoles[index],
        config: { ...newRoles[index].config, [field]: value || undefined }
      };
      return { ...prev, roles: newRoles };
    });
  };

  const updateRoleName = (index: number, name: string) => {
    setConfig(prev => {
      const newRoles = [...prev.roles];
      newRoles[index] = { ...newRoles[index], name };
      return { ...prev, roles: newRoles };
    });
  };

  const removeRole = (index: number) => {
    setConfig(prev => ({
      ...prev,
      roles: prev.roles.filter((_, i) => i !== index)
    }));
  };

  const addRole = () => {
    setConfig(prev => ({
      ...prev,
      roles: [...prev.roles, {
        name: `New Role ${prev.roles.length + 1}`,
        config: { provider: "openai", model: "gpt-4o-mini" }
      }]
    }));
  };

  return (
    <div className="glass-card fade-in" style={{ animationDelay: '0.1s' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '1rem', flexWrap: 'wrap', marginBottom: '1.25rem' }}>
        <h2 style={{ margin: 0, color: NOC_SURFACES.textPrimary, fontSize: "1.35rem" }}>Agent Team Configuration</h2>
        <button
          className={`${hasScanned ? "btn-primary" : "btn-secondary"} noc-focusable`}
          onClick={detectProcesses}
          disabled={detecting}
          style={hasScanned ? { background: 'rgba(168, 85, 247, 0.92)' } : undefined}
        >
          {detecting ? "Scanning this machine…" : hasScanned ? "Hide local processes" : "Detect local processes"}
        </button>
      </div>

      {/* Vertically Aligned Sections */}
      <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem", marginBottom: "1.5rem" }}>
        <WorkspaceRootSection
          workDir={config.work_dir}
          onWorkDirChange={(workDir) => setConfig(prev => ({ ...prev, work_dir: workDir }))}
          onWorkspaceApplied={applyWorkspace}
          workspaceNotice={workspaceNotice}
          setWorkspaceNotice={setWorkspaceNotice}
          activeWorkSessionId={activeWorkSessionId}
          onSelectWorkSession={onSelectWorkSession}
          onSwitchToChatView={onSwitchToChatView}
        />

        <HarnessReadinessPanel workspace={config.work_dir} onOpenTerminalGrid={onOpenTerminalGrid} />

        <WorkSessionSection
          workSessions={workSessions}
          activeWorkSessionId={activeWorkSessionId}
          activeWorkSessionName={activeWorkSessionName}
          workSessionName={workSessionName}
          setWorkSessionName={setWorkSessionName}
          creatingWorkSession={creatingWorkSession}
          sessionError={sessionError}
          setSessionError={setSessionError}
          createWorkSession={() => void createWorkSession()}
          loadWorkSession={loadWorkSession}
          onSelectWorkSession={onSelectWorkSession}
        />

        <DetectedProcessesSection
          hasScanned={hasScanned}
          detectError={detectError}
          detectedProcesses={detectedProcesses}
          addedPids={addedPids}
          teamMemberIds={teamMemberIds}
          onAddProcess={addDetectedProcess}
          onRemoveProcess={removeDetectedProcess}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: '1.5rem' }}>
        {config.roles.map((role, index) => (
          <ModelSelect
            key={index}
            index={index}
            role={role}
            availableModels={availableModels}
            onProviderChange={handleProviderChange}
            onConfigChange={updateRoleConfig}
            onNameChange={updateRoleName}
            onRemove={removeRole}
            onPreview={onPreview}
            resources={resources}
            PROVIDERS={PROVIDERS}
            onAddToTeam={() => addSpawnedRole(index, role)}
            onRemoveFromTeam={() => removeSpawnedRole(index, role)}
            isOnTeam={teamMemberIds.includes(spawnedRoleTeamMember(index, role).target_id)}
          />
        ))}

        <div
          onClick={addRole}
          style={{
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            gap: '1rem',
            padding: '2rem',
            border: '2px dashed var(--border-color)',
            borderRadius: '12px',
            background: 'rgba(255, 255, 255, 0.02)',
            cursor: 'pointer',
            transition: 'transform 0.2s ease, border-color 0.2s ease, background 0.2s ease',
            minHeight: '220px'
          }}
          onMouseEnter={(e) => {
            e.currentTarget.style.borderColor = 'var(--primary)';
            e.currentTarget.style.background = 'rgba(99, 102, 241, 0.05)';
            e.currentTarget.style.transform = 'scale(1.02)';
          }}
          onMouseLeave={(e) => {
            e.currentTarget.style.borderColor = 'var(--border-color)';
            e.currentTarget.style.background = 'rgba(255, 255, 255, 0.02)';
            e.currentTarget.style.transform = 'scale(1)';
          }}
        >
          <span style={{ fontSize: '2.5rem', color: 'var(--text-muted)', lineHeight: 1 }}>+</span>
          <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>Add New Role</span>
        </div>

        <McpExternalConfigSection
          workDir={config.work_dir}
          mcpConfig={config.mcp_config}
          onMcpConfigChange={(mcpConfig) => setConfig((prev) => ({ ...prev, mcp_config: mcpConfig }))}
        />
      </div>
    </div>
  );
}
