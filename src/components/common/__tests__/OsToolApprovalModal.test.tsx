import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { invoke } from "../../../lib/tauri";
import type { AuditEvent } from "../../panels/hub/types";
import { OsToolApprovalModal } from "../OsToolApprovalModal";
import { pendingOsToolProposals } from "../osToolProposal";

vi.mock("../../../lib/tauri", () => ({
  invoke: vi.fn(),
  isTauriRuntime: vi.fn(() => true),
}));

const mockedInvoke = vi.mocked(invoke);

function audit(partial: Partial<AuditEvent> & Pick<AuditEvent, "id" | "operation" | "status" | "process_json">): AuditEvent {
  return {
    root_path: "/workspace",
    path: "/workspace",
    observed_at: "2026-12-05T00:00:00Z",
    event_hash: "abc",
    ...partial,
  };
}

const gitProposal = audit({
  id: "prop-git",
  operation: "os_tool.proposed",
  status: "pending",
  path: "/workspace",
  process_json: JSON.stringify({
    kind: "os_tool",
    cmdline: ["git", "commit", "-m", "ship it", "; rm -rf /"],
    cwd: "/workspace/app",
  }),
});

describe("pendingOsToolProposals", () => {
  it("keeps each argument separate, including text that looks like a shell", () => {
    const [proposal] = pendingOsToolProposals([gitProposal]);
    expect(proposal.program).toBe("git");
    expect(proposal.args).toEqual(["commit", "-m", "ship it", "; rm -rf /"]);
    expect(proposal.cwd).toBe("/workspace/app");
    expect(proposal.unreadable).toBeNull();
  });

  it("ignores other operations and non-pending proposals", () => {
    const events = [
      audit({ id: "ran", operation: "os_tool.ran", status: "approved", process_json: gitProposal.process_json }),
      audit({ id: "file", operation: "os_tool.file_write", status: "pending", process_json: "{}" }),
      audit({ id: "done", operation: "os_tool.proposed", status: "approved", process_json: gitProposal.process_json }),
    ];
    expect(pendingOsToolProposals(events)).toEqual([]);
  });

  it("refuses a command line that cannot be read", () => {
    const [proposal] = pendingOsToolProposals([
      audit({ id: "bad", operation: "os_tool.proposed", status: "pending", process_json: "{" }),
    ]);
    expect(proposal.unreadable).toMatch(/not valid JSON/);
  });
});

describe("OsToolApprovalModal", () => {
  beforeEach(() => {
    mockedInvoke.mockReset();
  });

  it("lists the exact command and runs it only through hub_approve_os_tool", async () => {
    mockedInvoke.mockImplementation(async (command: string) => {
      if (command === "hub_list_audit_events") return [gitProposal];
      if (command === "hub_approve_os_tool") return { status: "ran" };
      throw new Error(`unexpected ${command}`);
    });
    render(<OsToolApprovalModal pollMs={60_000} />);

    expect(await screen.findByRole("dialog", { name: "Tool approval required" })).toBeInTheDocument();
    expect(screen.getByTestId("os-tool-program")).toHaveTextContent("git");
    const args = screen.getAllByTestId("os-tool-arg").map((node) => node.textContent);
    expect(args).toEqual(["commit", "-m", "ship it", "; rm -rf /"]);

    fireEvent.click(screen.getByRole("button", { name: "Approve and run" }));
    await waitFor(() => {
      expect(mockedInvoke).toHaveBeenCalledWith("hub_approve_os_tool", { auditId: "prop-git" });
    });
    expect(mockedInvoke.mock.calls.some(([command]) => command === "hub_approve_audit" || command === "hub_approve_audit_event")).toBe(false);
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
  });

  it("reject quarantines the proposal and does not run it", async () => {
    mockedInvoke.mockImplementation(async (command: string) => {
      if (command === "hub_list_audit_events") return [gitProposal];
      if (command === "hub_quarantine_audit") return undefined;
      throw new Error(`unexpected ${command}`);
    });
    render(<OsToolApprovalModal pollMs={60_000} />);
    fireEvent.click(await screen.findByRole("button", { name: "Reject" }));
    await waitFor(() => {
      expect(mockedInvoke).toHaveBeenCalledWith("hub_quarantine_audit", { id: "prop-git" });
    });
    expect(mockedInvoke.mock.calls.some(([command]) => command === "hub_approve_os_tool")).toBe(false);
  });

  it("does not open for unrelated pending audits", async () => {
    mockedInvoke.mockResolvedValue([
      audit({ id: "file", operation: "os_tool.file_write", status: "pending", process_json: "{}" }),
    ]);
    render(<OsToolApprovalModal pollMs={60_000} />);
    await waitFor(() => {
      expect(mockedInvoke).toHaveBeenCalled();
    });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("disables approve when the stored command cannot be read", async () => {
    mockedInvoke.mockResolvedValue([
      audit({ id: "bad", operation: "os_tool.proposed", status: "pending", process_json: "not-json" }),
    ]);
    render(<OsToolApprovalModal pollMs={60_000} />);
    const approve = await screen.findByRole("button", { name: "Approve and run" });
    expect(approve).toBeDisabled();
    fireEvent.click(approve);
    expect(mockedInvoke.mock.calls.some(([command]) => command === "hub_approve_os_tool")).toBe(false);
    expect(screen.getByText(/not valid JSON/)).toBeInTheDocument();
  });

  it("shows the command error and leaves the dialog open", async () => {
    mockedInvoke.mockImplementation(async (command: string) => {
      if (command === "hub_list_audit_events") return [gitProposal];
      if (command === "hub_approve_os_tool") throw new Error("os_tool proposal is hard-denied and cannot be approved");
      throw new Error(`unexpected ${command}`);
    });
    render(<OsToolApprovalModal pollMs={60_000} />);
    fireEvent.click(await screen.findByRole("button", { name: "Approve and run" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("hard-denied");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });
});
