/** Pure gallery helpers (selection, sort, filter, clipboard) and the persisted Extract settings. */

import { useEffect, useState } from "react";
import type { GalleryFrame } from "../extractGalleryApi";
import { baseName } from "../extractGalleryApi";

export type SortKey = "time" | "name" | "size";

export function frameName(frame: GalleryFrame): string {
  return frame.name || baseName(frame.path);
}

const NATURAL = /(\d+)/;
function naturalCompare(a: string, b: string): number {
  const pa = a.toLowerCase().split(NATURAL);
  const pb = b.toLowerCase().split(NATURAL);
  for (let i = 0; i < Math.min(pa.length, pb.length); i += 1) {
    if (pa[i] === pb[i]) continue;
    const na = Number(pa[i]);
    const nb = Number(pb[i]);
    if (!Number.isNaN(na) && !Number.isNaN(nb) && pa[i] !== "" && pb[i] !== "") return na - nb;
    return pa[i] < pb[i] ? -1 : 1;
  }
  return pa.length - pb.length;
}

export function sortFrames(frames: GalleryFrame[], key: SortKey, descending: boolean): GalleryFrame[] {
  const dir = descending ? -1 : 1;
  const out = frames.map((f, i) => ({ f, i }));
  out.sort((a, b) => {
    let c = 0;
    if (key === "time") c = a.f.t_ms - b.f.t_ms;
    else if (key === "name") c = naturalCompare(frameName(a.f), frameName(b.f));
    else c = (a.f.size ?? 0) - (b.f.size ?? 0);
    return c !== 0 ? c * dir : a.i - b.i;
  });
  return out.map((x) => x.f);
}

/** Case-insensitive substring filter over name, path, mode and time; `-term` excludes, `a|b` is any-of. */
export function filterFrames(frames: GalleryFrame[], query: string): GalleryFrame[] {
  const terms = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (terms.length === 0) return frames;
  return frames.filter((f) => {
    const hay = `${frameName(f)} ${f.path} ${f.mode ?? ""} ${f.t_ms}ms ${f.kind ?? ""}`.toLowerCase();
    return terms.every((t) => {
      if (t.startsWith("-") && t.length > 1) return !hay.includes(t.slice(1));
      return t.split("|").some((alt) => alt !== "" && hay.includes(alt));
    });
  });
}

/**
 * Click selection: plain/ctrl toggles one id; shift extends from the anchor over the visible order.
 * Returns the new selection and the new anchor.
 */
export function applyClick(
  order: string[],
  selected: string[],
  anchor: string | null,
  id: string,
  mods: { shift?: boolean; ctrl?: boolean }
): { selected: string[]; anchor: string } {
  if (mods.shift && anchor && order.includes(anchor) && order.includes(id)) {
    const a = order.indexOf(anchor);
    const b = order.indexOf(id);
    const range = order.slice(Math.min(a, b), Math.max(a, b) + 1);
    const next = new Set(selected);
    for (const r of range) next.add(r);
    return { selected: order.filter((o) => next.has(o)).concat(selected.filter((s) => !order.includes(s))), anchor };
  }
  const has = selected.includes(id);
  return { selected: has ? selected.filter((s) => s !== id) : [...selected, id], anchor: id };
}

export function invertSelection(order: string[], selected: string[]): string[] {
  const set = new Set(selected);
  return order.filter((id) => !set.has(id));
}

export async function copyText(text: string): Promise<boolean> {
  try {
    if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    /* fall through */
  }
  try {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand?.("copy") ?? false;
    ta.remove();
    return ok;
  } catch {
    return false;
  }
}

export function formatBytes(bytes: number | undefined): string {
  if (typeof bytes !== "number") return "";
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB"];
  let v = bytes / 1024;
  let i = 0;
  while (v >= 1024 && i < units.length - 1) { v /= 1024; i += 1; }
  return `${v.toFixed(v >= 10 ? 0 : 1)} ${units[i]}`;
}

/* ---- Extract settings (Image-Toolkit parity, row 56) ---- */

export interface ExtractSettings {
  seekStepMs: number;
  gifColors: number;
  fpsClamp: number;
  threads: number;
  defaultOutDir: string;
  thumbSize: number;
}

export const DEFAULT_EXTRACT_SETTINGS: ExtractSettings = {
  seekStepMs: 5000,
  gifColors: 256,
  fpsClamp: 60,
  threads: 0,
  defaultOutDir: "",
  thumbSize: 160,
};

const SETTINGS_KEY = "rp.desk.extract.settings";
const SETTINGS_EVENT = "rp-extract-settings";
let memorySettings: ExtractSettings = { ...DEFAULT_EXTRACT_SETTINGS };

const clampInt = (v: unknown, lo: number, hi: number, fallback: number): number => {
  const n = typeof v === "number" ? v : Number(v);
  return Number.isFinite(n) ? Math.min(hi, Math.max(lo, Math.round(n))) : fallback;
};

export function sanitizeSettings(raw: Partial<ExtractSettings> | null | undefined): ExtractSettings {
  const d = DEFAULT_EXTRACT_SETTINGS;
  const r = raw || {};
  return {
    seekStepMs: clampInt(r.seekStepMs, 100, 600_000, d.seekStepMs),
    gifColors: clampInt(r.gifColors, 16, 256, d.gifColors),
    fpsClamp: clampInt(r.fpsClamp, 1, 120, d.fpsClamp),
    threads: clampInt(r.threads, 0, 64, d.threads),
    defaultOutDir: typeof r.defaultOutDir === "string" ? r.defaultOutDir : d.defaultOutDir,
    thumbSize: clampInt(r.thumbSize, 64, 512, d.thumbSize),
  };
}

export function loadExtractSettings(): ExtractSettings {
  try {
    const raw = window.localStorage.getItem(SETTINGS_KEY);
    if (raw) {
      memorySettings = sanitizeSettings(JSON.parse(raw) as Partial<ExtractSettings>);
    }
  } catch {
    /* keep the in-memory copy */
  }
  return memorySettings;
}

export function saveExtractSettings(next: Partial<ExtractSettings>): ExtractSettings {
  const merged = sanitizeSettings({ ...loadExtractSettings(), ...next });
  memorySettings = merged;
  try {
    window.localStorage.setItem(SETTINGS_KEY, JSON.stringify(merged));
  } catch {
    /* ignore */
  }
  try {
    window.dispatchEvent(new CustomEvent(SETTINGS_EVENT));
  } catch {
    /* ignore */
  }
  return merged;
}

/** Live settings: re-renders when any component saves them. */
export function useExtractSettings(): [ExtractSettings, (patch: Partial<ExtractSettings>) => void] {
  const [settings, setSettings] = useState<ExtractSettings>(() => loadExtractSettings());
  useEffect(() => {
    const on = () => setSettings(loadExtractSettings());
    window.addEventListener(SETTINGS_EVENT, on);
    return () => window.removeEventListener(SETTINGS_EVENT, on);
  }, []);
  return [settings, (patch) => setSettings(saveExtractSettings(patch))];
}
