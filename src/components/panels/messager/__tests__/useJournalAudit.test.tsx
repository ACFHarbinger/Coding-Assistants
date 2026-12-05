import { renderHook, act, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useJournalAudit } from "../useJournalAudit";

const mockInvoke = vi.fn(async (cmd: string) => {
  if (cmd === "hub_list_audit_events") return [];
  return null;
});

vi.mock("@tauri-apps/api/core", () => ({
  invoke: (...args: unknown[]) => (mockInvoke as unknown as (...a: unknown[]) => unknown)(...args),
}));

describe("useJournalAudit", () => {
  beforeEach(() => {
    (window as unknown as { __TAURI_INTERNALS__?: unknown }).__TAURI_INTERNALS__ = {};
    mockInvoke.mockClear();
  });

  it("approves and quarantines with the registered command names and id", async () => {
    const { result } = renderHook(() => useJournalAudit());
    await waitFor(() => expect(mockInvoke).toHaveBeenCalledWith("hub_list_audit_events", { pendingOnly: true }));

    await act(async () => {
      await result.current.approveAudit("ev-1");
    });
    expect(mockInvoke).toHaveBeenCalledWith("hub_approve_audit", { id: "ev-1" });

    await act(async () => {
      await result.current.quarantineAudit("ev-2");
    });
    expect(mockInvoke).toHaveBeenCalledWith("hub_quarantine_audit", { id: "ev-2" });
  });
});
