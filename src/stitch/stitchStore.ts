import { useCallback, useSyncExternalStore } from "react";
import {
  DEFAULT_GIF_MS,
  DEFAULT_SPACING,
  isStitchMode,
  type ContentTier,
  type PanEngine,
  type PanMode,
  type StitchAlignment,
  type StitchInputItem,
  type StitchJobRecord,
  type StitchMode,
  type ResolvedStitchOutcome,
} from "./stitchContract";

/**
 * Module-level Stitch screen state. The Stitch component unmounts whenever the
 * owner switches tabs, so everything the owner chose lives here and is mirrored
 * to sessionStorage (survives a page reload). Storage access is always wrapped
 * in try/catch; the store works purely in memory when storage is unavailable.
 */
export interface StitchStoreState {
  inputs: StitchInputItem[];
  pathDraft: string;
  mode: StitchMode;
  spacing: number;
  alignment: StitchAlignment;
  gifMs: number;
  gridRowsRaw: string;
  gridColsRaw: string;
  panEngine: PanEngine;
  panMode: PanMode;
  outDir: string;
  stem: string;
  stemTouched: boolean;
  catalog: boolean;
  contentTier: ContentTier;
  importNotice: string;
  /** Last job the owner started or inspected (id, state, payload, result when known). */
  activeJob: StitchJobRecord | null;
  /** Last resolved result, kept so it survives even if the catalog lookup is unavailable later. */
  lastOutcome: (ResolvedStitchOutcome & { jobId: string }) | null;
}

export const STITCH_STORAGE_KEY = "rp-desk-stitch-state-v1";

export function defaultStitchState(): StitchStoreState {
  return {
    inputs: [],
    pathDraft: "",
    mode: "panorama",
    spacing: DEFAULT_SPACING,
    alignment: "default",
    gifMs: DEFAULT_GIF_MS,
    gridRowsRaw: "",
    gridColsRaw: "",
    panEngine: "asp",
    panMode: "skip",
    outDir: "",
    stem: "stitch",
    stemTouched: false,
    catalog: true,
    contentTier: "T1",
    importNotice: "",
    activeJob: null,
    lastOutcome: null,
  };
}

function readStorage(): string | null {
  try {
    const local = window.localStorage.getItem(STITCH_STORAGE_KEY);
    if (local !== null) return local;
  } catch {
    // fall back to sessionStorage
  }
  try {
    return window.sessionStorage.getItem(STITCH_STORAGE_KEY);
  } catch {
    return null;
  }
}

function writeStorage(value: string): void {
  try {
    window.localStorage.setItem(STITCH_STORAGE_KEY, value);
  } catch {
    // storage blocked or full: keep working in memory
  }
  try {
    window.sessionStorage.setItem(STITCH_STORAGE_KEY, value);
  } catch {
    // storage blocked or full: keep working in memory
  }
}

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

/** Merges a parsed (untrusted) blob over defaults, keeping only well-typed fields. */
function sanitize(raw: unknown): StitchStoreState {
  const out = defaultStitchState();
  if (!isRecord(raw)) return out;
  if (Array.isArray(raw.inputs)) {
    out.inputs = raw.inputs
      .filter((i): i is StitchInputItem => isRecord(i) && typeof i.path === "string" && i.path !== "")
      .map((i) => ({ ...i }));
  }
  const str = <K extends keyof StitchStoreState>(k: K) => {
    if (typeof raw[k] === "string") (out as unknown as Record<string, unknown>)[k] = raw[k];
  };
  const bool = <K extends keyof StitchStoreState>(k: K) => {
    if (typeof raw[k] === "boolean") (out as unknown as Record<string, unknown>)[k] = raw[k];
  };
  const num = <K extends keyof StitchStoreState>(k: K) => {
    if (typeof raw[k] === "number" && Number.isFinite(raw[k])) {
      (out as unknown as Record<string, unknown>)[k] = raw[k];
    }
  };
  if (typeof raw.mode === "string" && isStitchMode(raw.mode)) out.mode = raw.mode;
  for (const k of [
    "pathDraft", "alignment", "gridRowsRaw", "gridColsRaw", "panEngine", "panMode",
    "outDir", "stem", "contentTier", "importNotice",
  ] as const) str(k);
  bool("stemTouched");
  bool("catalog");
  num("spacing");
  num("gifMs");
  if (isRecord(raw.activeJob) && typeof raw.activeJob.id === "string") {
    out.activeJob = raw.activeJob as unknown as StitchJobRecord;
  }
  if (
    isRecord(raw.lastOutcome) &&
    typeof raw.lastOutcome.jobId === "string" &&
    isRecord(raw.lastOutcome.result) &&
    typeof raw.lastOutcome.result.output_path === "string"
  ) {
    out.lastOutcome = raw.lastOutcome as unknown as StitchStoreState["lastOutcome"];
  }
  return out;
}

function load(): StitchStoreState {
  const text = readStorage();
  if (!text) return defaultStitchState();
  try {
    return sanitize(JSON.parse(text));
  } catch {
    return defaultStitchState();
  }
}

let state: StitchStoreState = load();
const listeners = new Set<() => void>();

function emit(): void {
  for (const l of [...listeners]) l();
}

export function getStitchState(): StitchStoreState {
  return state;
}

export function setStitchState(patch: Partial<StitchStoreState>): void {
  state = { ...state, ...patch };
  writeStorage(JSON.stringify(state));
  emit();
}

export function subscribeStitchStore(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** Re-reads sessionStorage, as a fresh page load would. Used by tests. */
export function rehydrateStitchStore(): void {
  state = load();
  emit();
}

/** Clears memory and storage. Used by tests. */
export function resetStitchStore(): void {
  state = defaultStitchState();
  try {
    window.localStorage.removeItem(STITCH_STORAGE_KEY);
  } catch {
    // ignore
  }
  try {
    window.sessionStorage.removeItem(STITCH_STORAGE_KEY);
  } catch {
    // ignore
  }
  emit();
}

/** Adds `incoming` after `prev`, dropping entries whose path is already present. */
export function mergeInputs(
  prev: readonly StitchInputItem[],
  incoming: readonly StitchInputItem[]
): StitchInputItem[] {
  const seen = new Set(prev.map((i) => i.path));
  const next = [...prev];
  for (const item of incoming) {
    if (seen.has(item.path)) continue;
    seen.add(item.path);
    next.push(item);
  }
  return next;
}

type Updater<T> = T | ((prev: T) => T);

/** `useState`-shaped hook bound to one field of the persistent store. */
export function useStitchField<K extends keyof StitchStoreState>(
  key: K
): [StitchStoreState[K], (next: Updater<StitchStoreState[K]>) => void] {
  const value = useSyncExternalStore(
    subscribeStitchStore,
    () => state[key],
    () => state[key]
  );
  const set = useCallback(
    (next: Updater<StitchStoreState[K]>) => {
      const resolved =
        typeof next === "function"
          ? (next as (p: StitchStoreState[K]) => StitchStoreState[K])(state[key])
          : next;
      setStitchState({ [key]: resolved } as Partial<StitchStoreState>);
    },
    [key]
  );
  return [value, set];
}
