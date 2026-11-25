/**
 * Module-level store for the Desk Extract screen so its state survives tab
 * switches (the screen unmounts) and page reloads (mirrored to sessionStorage).
 * Blob URLs are never persisted. Storage failures are tolerated.
 */

import type {
  BitDepth,
  ContentTier,
  ExtractedFrame,
  ExtractMode,
  ExtractQueueJob,
  ExtractSize,
  ProbeResult,
  SceneThreshold,
} from "./extractApi";

export const EXTRACT_STORE_KEY = "rp.desk.extract.state.v1";

export type PreviewState = "idle" | "building" | "ready" | "failed";

export interface ExtractPersisted {
  sourceKind: "video" | "folder";
  sourcePath: string;
  outDir: string;
  probe: ProbeResult | null;
  currentMs: number;
  startMs: number | null;
  endMs: number | null;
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
  queueJobs: ExtractQueueJob[];
  galleryFrames: ExtractedFrame[];
  selectedFrameIds: string[];
  activeRunId: string | null;
  activeRunMode: string | null;
  watchedJobId: string | null;
  statusLine: string;
  previewId: string | null;
  previewState: PreviewState;
  previewUrl: string | null;
  previewMessage: string;
  /** Absolute episode start (ms) of the proxied window. */
  previewOffsetMs: number;
  previewDurationMs: number;
  previewProgress: number;
}

export const DEFAULT_STATUS_LINE = "Pick a local video file or episode folder to begin.";

export function defaultExtractState(): ExtractPersisted {
  return {
    sourceKind: "video",
    sourcePath: "",
    outDir: "",
    probe: null,
    currentMs: 0,
    startMs: null,
    endMs: null,
    mode: "v0",
    interval: 1,
    sceneThreshold: 0.2,
    size: "native",
    vertical: false,
    bitDepth: 8,
    maxFramesText: "",
    contentTier: "T0",
    catalog: true,
    gifFps: 24,
    queueJobs: [],
    galleryFrames: [],
    selectedFrameIds: [],
    activeRunId: null,
    activeRunMode: null,
    watchedJobId: null,
    statusLine: DEFAULT_STATUS_LINE,
    previewId: null,
    previewState: "idle",
    previewUrl: null,
    previewMessage: "",
    previewOffsetMs: 0,
    previewDurationMs: 0,
    previewProgress: 0,
  };
}

function readStorage(): Partial<ExtractPersisted> {
  try {
    const raw = window.sessionStorage.getItem(EXTRACT_STORE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as unknown;
    return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? (parsed as Partial<ExtractPersisted>) : {};
  } catch {
    return {};
  }
}

let state: ExtractPersisted = { ...defaultExtractState(), ...readStorage() };

/** Current store contents (seeded from sessionStorage at module load). */
export function loadExtractState(): ExtractPersisted {
  return state;
}

export function saveExtractState(next: ExtractPersisted): void {
  state = next;
  try {
    window.sessionStorage.setItem(EXTRACT_STORE_KEY, JSON.stringify(next));
  } catch {
    // Storage unavailable or full: the in-memory store still survives tab switches.
  }
}

/** Test helper: reset memory and storage. */
export function resetExtractState(): void {
  state = defaultExtractState();
  try {
    window.sessionStorage.removeItem(EXTRACT_STORE_KEY);
  } catch {
    // ignore
  }
}

/** Test helper: re-seed from sessionStorage, simulating a page reload. */
export function reloadExtractStateFromStorage(): void {
  state = { ...defaultExtractState(), ...readStorage() };
}
