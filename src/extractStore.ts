/**
 * Module-level store for the Desk Extract screen so its state survives tab
 * switches (the screen unmounts), page reloads and app restarts (mirrored to
 * localStorage under a versioned envelope; the old sessionStorage v1 blob is
 * migrated on first load). Blob URLs and proxy-window URLs are never restored.
 * Storage failures are tolerated.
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
import type { TimeFormat } from "./extract/TimeInput";
import { migrateSession, SESSION_VERSION, stripVolatile, type VideoTab } from "./extract/extractSession";

/** Legacy (v1, sessionStorage) key; only read for migration. */
export const EXTRACT_STORE_KEY = "rp.desk.extract.state.v1";
/** Current persistent key (localStorage, `{version, state}`). */
export const EXTRACT_SESSION_KEY = "rp.desk.extract.session";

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
  // WP-C: tabs, cuts/tags, player prefs, remembered folders.
  videos: VideoTab[];
  activeVideoId: string;
  cutStartMs: number | null;
  cutEndMs: number | null;
  cutsMs: [number, number][];
  tags: { label: string; t_ms: number }[];
  lastSourceDir: string;
  lastOutDir: string;
  skipValue: number;
  skipUnit: "ms" | "s" | "m";
  wheelSeekMs: number;
  speed: number;
  volume: number;
  muted: boolean;
  timeFormat: TimeFormat;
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
    videos: [],
    activeVideoId: "",
    cutStartMs: null,
    cutEndMs: null,
    cutsMs: [],
    tags: [],
    lastSourceDir: "",
    lastOutDir: "",
    skipValue: 5,
    skipUnit: "s",
    wheelSeekMs: 100,
    speed: 1,
    volume: 0.5,
    muted: true,
    timeFormat: "hms",
  };
}

/** localStorage, or sessionStorage where localStorage is missing (some embedded webviews and test runners). */
function persistent(): Storage {
  return window.localStorage ?? window.sessionStorage;
}

function parse(raw: string | null): unknown {
  if (!raw) return undefined;
  try {
    return JSON.parse(raw) as unknown;
  } catch {
    return undefined;
  }
}

/** Read the persisted session: localStorage v2 first, then the legacy sessionStorage v1 blob. */
function readStorage(): Partial<ExtractPersisted> {
  let raw: unknown;
  try {
    raw = parse(persistent().getItem(EXTRACT_SESSION_KEY));
  } catch {
    raw = undefined;
  }
  if (raw === undefined) {
    try {
      raw = parse(window.sessionStorage.getItem(EXTRACT_STORE_KEY));
    } catch {
      raw = undefined;
    }
  }
  const migrated = migrateSession(raw);
  return Object.keys(migrated).length > 0 ? (stripVolatile(migrated) as Partial<ExtractPersisted>) : {};
}

let state: ExtractPersisted = { ...defaultExtractState(), ...readStorage() };

/** Current store contents (seeded from sessionStorage at module load). */
export function loadExtractState(): ExtractPersisted {
  return state;
}

export function saveExtractState(next: ExtractPersisted): void {
  state = next;
  const write = (value: ExtractPersisted) =>
    persistent().setItem(EXTRACT_SESSION_KEY, JSON.stringify({ version: SESSION_VERSION, state: value }));
  try {
    write(next);
  } catch {
    try {
      // Quota: keep the session itself, drop the bulky regenerable lists.
      write({ ...next, galleryFrames: [], queueJobs: [] });
    } catch {
      // Storage unavailable or full: the in-memory store still survives tab switches.
    }
  }
}

/** Test helper: reset memory and storage. */
export function resetExtractState(): void {
  state = defaultExtractState();
  try {
    window.sessionStorage.removeItem(EXTRACT_STORE_KEY);
    persistent().removeItem(EXTRACT_SESSION_KEY);
  } catch {
    // ignore
  }
}

/** Test helper: re-seed from storage, simulating a page reload / app restart. */
export function reloadExtractStateFromStorage(): void {
  state = { ...defaultExtractState(), ...readStorage() };
}
