import { useEffect, useRef, useState } from "react";
import { invoke } from "../../lib/tauri";
import type { AuditEvent } from "../panels/hub/types";
import { nocPanelStyle, nocSubsurfaceStyle } from "./telemetry/panel";
import { NOC_COLORS, NOC_ELEVATION, NOC_RADIUS, NOC_SURFACES } from "./telemetry/tokens";
import { pendingOsToolProposals, type OsToolProposalView } from "./osToolProposal";

const DEFAULT_POLL_MS = 4000;

const codeStyle = {
  fontFamily: "var(--font-mono)",
  fontSize: "0.82rem",
  color: NOC_SURFACES.textPrimary,
  background: NOC_SURFACES.bgDeep,
  borderRadius: NOC_RADIUS.s,
  padding: "0.1rem 0.35rem",
  whiteSpace: "pre-wrap" as const,
  wordBreak: "break-all" as const,
};

/**
 * Desktop gate for OS tool calls that policy left pending (#64).
 * Approving runs `hub_approve_os_tool`. Rejecting quarantines the proposal
 * and does not run it. The journal's status-only approve is not used here.
 */
export function OsToolApprovalModal({ pollMs = DEFAULT_POLL_MS }: { pollMs?: number }) {
  const [proposals, setProposals] = useState<OsToolProposalView[]>([]);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const busyRef = useRef<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      if (document.hidden || busyRef.current) return;
      try {
        const list = await invoke<AuditEvent[]>("hub_list_audit_events", { pendingOnly: true });
        if (!cancelled && !busyRef.current) setProposals(pendingOsToolProposals(list));
      } catch {
        // A missing desktop runtime, or a transient list failure, leaves the last list in place.
      }
    };
    void load();
    const timer = window.setInterval(() => void load(), pollMs);
    const onVisible = () => {
      if (!document.hidden) void load();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [pollMs]);

  if (proposals.length === 0) return null;

  const decide = async (proposal: OsToolProposalView, command: "hub_approve_os_tool" | "hub_quarantine_audit") => {
    if (busyRef.current) return;
    if (command === "hub_approve_os_tool" && proposal.unreadable) return;
    busyRef.current = proposal.id;
    setBusyId(proposal.id);
    setActionError(null);
    try {
      if (command === "hub_approve_os_tool") {
        await invoke("hub_approve_os_tool", { auditId: proposal.id });
      } else {
        await invoke("hub_quarantine_audit", { id: proposal.id });
      }
      setProposals((current) => current.filter((item) => item.id !== proposal.id));
    } catch (error) {
      setActionError(error instanceof Error ? error.message : String(error));
    } finally {
      busyRef.current = null;
      setBusyId(null);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="os-tool-approval-title"
      data-testid="os-tool-approval-modal"
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(9, 14, 26, 0.88)",
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        zIndex: 2200,
        padding: "1rem",
      }}
    >
      <div
        style={{
          ...nocPanelStyle,
          maxWidth: "640px",
          width: "100%",
          maxHeight: "85vh",
          overflow: "auto",
          boxShadow: NOC_ELEVATION.elev3,
          border: `1px solid ${NOC_SURFACES.borderStrong}`,
          padding: "1.5rem",
        }}
      >
        <h2 id="os-tool-approval-title" style={{ margin: "0 0 0.4rem", color: NOC_SURFACES.textPrimary, fontSize: "1.2rem" }}>
          Tool approval required
        </h2>
        <p style={{ margin: "0 0 1rem", color: NOC_SURFACES.textMuted, fontSize: "0.88rem", lineHeight: 1.5 }}>
          These commands have not run. Approving runs the program and arguments exactly as listed. Rejecting does not run them.
        </p>
        {actionError && (
          <p role="alert" style={{ color: NOC_COLORS.crit, fontSize: "0.85rem" }}>
            {actionError}
          </p>
        )}
        <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
          {proposals.map((proposal) => {
            const busy = busyId === proposal.id;
            return (
              <section key={proposal.id} data-testid={`os-tool-proposal-${proposal.id}`} style={{ ...nocSubsurfaceStyle, padding: "0.85rem" }}>
                {proposal.unreadable ? (
                  <p style={{ margin: 0, color: NOC_COLORS.warn }}>{proposal.unreadable}</p>
                ) : (
                  <>
                    <div style={{ fontSize: "0.75rem", color: NOC_SURFACES.textMuted, marginBottom: "0.35rem" }}>Program</div>
                    <code data-testid="os-tool-program" style={codeStyle}>
                      {proposal.program}
                    </code>
                    <div style={{ fontSize: "0.75rem", color: NOC_SURFACES.textMuted, margin: "0.55rem 0 0.35rem" }}>Arguments</div>
                    {proposal.args.length === 0 ? (
                      <p style={{ margin: 0, color: NOC_SURFACES.textMuted, fontSize: "0.82rem" }}>No arguments</p>
                    ) : (
                      <ol style={{ margin: 0, paddingLeft: "1.2rem" }}>
                        {proposal.args.map((arg, index) => (
                          <li key={`${proposal.id}-${index}`}>
                            <code data-testid="os-tool-arg" style={codeStyle}>
                              {arg}
                            </code>
                          </li>
                        ))}
                      </ol>
                    )}
                    <div style={{ fontSize: "0.75rem", color: NOC_SURFACES.textMuted, marginTop: "0.55rem" }}>
                      Working directory <code style={codeStyle}>{proposal.cwd}</code>
                    </div>
                  </>
                )}
                <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.5rem", marginTop: "0.75rem" }}>
                  <button
                    type="button"
                    className="btn-secondary noc-focusable"
                    disabled={busy}
                    onClick={() => void decide(proposal, "hub_quarantine_audit")}
                  >
                    {busy ? "Working…" : "Reject"}
                  </button>
                  <button
                    type="button"
                    className="btn-primary noc-focusable"
                    disabled={busy || proposal.unreadable !== null}
                    onClick={() => void decide(proposal, "hub_approve_os_tool")}
                  >
                    {busy ? "Working…" : "Approve and run"}
                  </button>
                </div>
              </section>
            );
          })}
        </div>
      </div>
    </div>
  );
}
