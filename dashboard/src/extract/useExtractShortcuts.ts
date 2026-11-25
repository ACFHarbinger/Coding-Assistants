import { useEffect, useRef } from "react";

export type ShortcutAction =
  | "togglePlay"
  | "seekBack"
  | "seekForward"
  | "frameBack"
  | "frameForward"
  | "setStart"
  | "setEnd"
  | "snapshot"
  | "extract"
  | "toggleMute"
  | "fullscreen"
  | "goStart"
  | "goEnd"
  | "addTag"
  | "addCut"
  | "speedDown"
  | "speedUp";

export interface KeyLike {
  key: string;
  shiftKey?: boolean;
  ctrlKey?: boolean;
  altKey?: boolean;
  metaKey?: boolean;
}

/** Element categories that own the key themselves. */
export type KeyTarget = "text" | "button" | "select" | "other";

export function classifyTarget(el: EventTarget | null): KeyTarget {
  if (!(el instanceof HTMLElement)) return "other";
  if (el.isContentEditable || el instanceof HTMLTextAreaElement) return "text";
  if (el instanceof HTMLSelectElement) return "select";
  if (el instanceof HTMLInputElement) {
    const t = el.type;
    if (t === "range") return "other";
    if (t === "checkbox" || t === "radio" || t === "button") return "button";
    return "text";
  }
  if (el instanceof HTMLButtonElement || el instanceof HTMLAnchorElement) return "button";
  return "other";
}

/**
 * Map a key press to an Extractor action (Image-Toolkit parity):
 * Space play/pause, Left/Right seek by the skip step, Shift+Left/Right (or , and .) one frame,
 * [ and ] set start/end, S snapshot, Enter extract, M mute, F fullscreen, Home/End jump to range.
 */
export function resolveShortcut(e: KeyLike, target: KeyTarget = "other"): ShortcutAction | null {
  if (e.ctrlKey || e.altKey || e.metaKey) return null;
  if (target === "text" || target === "select") return null;
  const k = e.key;
  if (k === " " || k === "Spacebar") return target === "button" ? null : "togglePlay";
  if (k === "Enter") return target === "button" ? null : "extract";
  if (k === "ArrowLeft") return e.shiftKey ? "frameBack" : "seekBack";
  if (k === "ArrowRight") return e.shiftKey ? "frameForward" : "seekForward";
  switch (k) {
    case ",":
    case "<":
      return "frameBack";
    case ".":
    case ">":
      return "frameForward";
    case "[":
      return "setStart";
    case "]":
      return "setEnd";
    case "s":
    case "S":
      return "snapshot";
    case "m":
    case "M":
      return "toggleMute";
    case "f":
    case "F":
      return "fullscreen";
    case "Home":
      return "goStart";
    case "End":
      return "goEnd";
    case "t":
    case "T":
      return "addTag";
    case "c":
    case "C":
      return "addCut";
    case "-":
      return "speedDown";
    case "+":
    case "=":
      return "speedUp";
    default:
      return null;
  }
}

export type ShortcutHandlers = Partial<Record<ShortcutAction, () => void>>;

/** Window-level key handling for the Extract screen; handlers are read through a ref so they never go stale. */
export function useExtractShortcuts(handlers: ShortcutHandlers, enabled = true): void {
  const ref = useRef(handlers);
  ref.current = handlers;
  useEffect(() => {
    if (!enabled) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.defaultPrevented) return;
      // A modal (file browser, lightbox) owns the keyboard while it is open.
      if (document.querySelector('[role="dialog"], [aria-modal="true"]')) return;
      const action = resolveShortcut(e, classifyTarget(e.target));
      const fn = action ? ref.current[action] : undefined;
      if (!fn) return;
      e.preventDefault();
      fn();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [enabled]);
}
