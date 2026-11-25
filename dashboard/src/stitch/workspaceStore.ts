import { useCallback, useSyncExternalStore } from "react";
import type { FrameEdits, RerunResult, SavedAdjustments, WorkspaceData } from "./workspaceContract";

/**
 * Module-level Stitch workspace state, mirrored to sessionStorage so the owner's
 * edits survive tab switches and reloads (same pattern as stitchStore.ts).
 */
export interface WorkspaceState {
  pathDraft: string;
  data: WorkspaceData | null;
  edits: FrameEdits;
  /** Edge keys "src-dst" the owner toggled off. */
  disabledEdges: string[];
  saved: SavedAdjustments | null;
  rerun: RerunResult | null;
}

export const WORKSPACE_STORAGE_KEY = "rp-desk-stitch-workspace-v1";

export function defaultWorkspaceState(): WorkspaceState {
  return { pathDraft: "", data: null, edits: {}, disabledEdges: [], saved: null, rerun: null };
}

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

function load(): WorkspaceState {
  const out = defaultWorkspaceState();
  try {
    let text: string | null = null;
    try {
      text = window.localStorage.getItem(WORKSPACE_STORAGE_KEY);
    } catch {
      // fall back to sessionStorage
    }
    if (text === null) {
      text = window.sessionStorage.getItem(WORKSPACE_STORAGE_KEY);
    }
    if (!text) return out;
    const raw: unknown = JSON.parse(text);
    if (!isRecord(raw)) return out;
    if (typeof raw.pathDraft === "string") out.pathDraft = raw.pathDraft;
    if (isRecord(raw.data) && typeof raw.data.output_path === "string") out.data = raw.data as unknown as WorkspaceData;
    if (isRecord(raw.edits)) out.edits = raw.edits as FrameEdits;
    if (Array.isArray(raw.disabledEdges)) out.disabledEdges = raw.disabledEdges.filter((k): k is string => typeof k === "string");
    if (isRecord(raw.saved) && typeof raw.saved.adjustments_path === "string") out.saved = raw.saved as unknown as SavedAdjustments;
    if (isRecord(raw.rerun) && typeof raw.rerun.output_path === "string") out.rerun = raw.rerun as unknown as RerunResult;
  } catch {
    // storage blocked or corrupt: start empty
  }
  return out;
}

let state: WorkspaceState = load();
const listeners = new Set<() => void>();

export function getWorkspaceState(): WorkspaceState {
  return state;
}

export function setWorkspaceState(patch: Partial<WorkspaceState>): void {
  state = { ...state, ...patch };
  const serialized = JSON.stringify(state);
  try {
    window.localStorage.setItem(WORKSPACE_STORAGE_KEY, serialized);
  } catch {
    // keep working in memory
  }
  try {
    window.sessionStorage.setItem(WORKSPACE_STORAGE_KEY, serialized);
  } catch {
    // keep working in memory
  }
  for (const l of [...listeners]) l();
}

export function subscribeWorkspaceStore(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function resetWorkspaceStore(): void {
  state = defaultWorkspaceState();
  try {
    window.localStorage.removeItem(WORKSPACE_STORAGE_KEY);
  } catch {
    // ignore
  }
  try {
    window.sessionStorage.removeItem(WORKSPACE_STORAGE_KEY);
  } catch {
    // ignore
  }
  for (const l of [...listeners]) l();
}

export function rehydrateWorkspaceStore(): void {
  state = load();
  for (const l of [...listeners]) l();
}

type Updater<T> = T | ((prev: T) => T);

export function useWorkspaceField<K extends keyof WorkspaceState>(
  key: K
): [WorkspaceState[K], (next: Updater<WorkspaceState[K]>) => void] {
  const value = useSyncExternalStore(subscribeWorkspaceStore, () => state[key], () => state[key]);
  const set = useCallback(
    (next: Updater<WorkspaceState[K]>) => {
      const resolved =
        typeof next === "function" ? (next as (p: WorkspaceState[K]) => WorkspaceState[K])(state[key]) : next;
      setWorkspaceState({ [key]: resolved } as Partial<WorkspaceState>);
    },
    [key]
  );
  return [value, set];
}
