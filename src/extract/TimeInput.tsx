import { useState } from "react";

/** Image-Toolkit "Extractor Time Display Format": h:m:s, m:s:ms, microseconds, milliseconds. */
export type TimeFormat = "hms" | "msms" | "us" | "ms";

export const TIME_FORMATS: { value: TimeFormat; label: string }[] = [
  { value: "hms", label: "h:m:s" },
  { value: "msms", label: "m:s:ms" },
  { value: "us", label: "microseconds" },
  { value: "ms", label: "milliseconds" },
];

export const TIME_HINT = "Use h:mm:ss.mmm, mm:ss:mmm, mm:ss, seconds (12.5) or a unit (250ms, 1.5s, 2m).";

const pad = (n: number, w = 2) => String(n).padStart(w, "0");

/** Format absolute milliseconds in one of the Image-Toolkit display formats. */
export function formatTimeAs(ms: number, format: TimeFormat = "hms"): string {
  const t = Math.max(0, Math.round(Number.isFinite(ms) ? ms : 0));
  if (format === "ms") return `${t} ms`;
  if (format === "us") return `${t * 1000} µs`;
  const frac = t % 1000;
  const totalSec = Math.floor(t / 1000);
  if (format === "msms") return `${pad(Math.floor(totalSec / 60))}:${pad(totalSec % 60)}:${pad(frac, 3)}`;
  const h = Math.floor(totalSec / 3600);
  const m = Math.floor((totalSec % 3600) / 60);
  const s = totalSec % 60;
  return `${h}:${pad(m)}:${pad(s)}.${pad(frac, 3)}`;
}

const NUM = /^\d+(?:\.\d+)?$/;

/**
 * Parse a typed time into milliseconds, or null when it is not a valid time.
 * Accepts h:mm:ss.mmm, h:mm:ss, mm:ss.mmm, mm:ss:mmm (Image-Toolkit), mm:ss, plain seconds (12.5),
 * and unit suffixes (250ms, 1.5s, 2m, 1h, 500us).
 */
export function parseTimeInput(text: string): number | null {
  const raw = text.trim().toLowerCase().replace(/\s+/g, "");
  if (!raw) return null;
  const unit = /^(\d+(?:\.\d+)?)(ms|us|µs|s|m|h)$/.exec(raw);
  if (unit) {
    const n = Number(unit[1]);
    const mult: Record<string, number> = { ms: 1, us: 0.001, "µs": 0.001, s: 1000, m: 60000, h: 3600000 };
    return Math.round(n * mult[unit[2]]);
  }
  if (NUM.test(raw)) return Math.round(Number(raw) * 1000);
  if (!raw.includes(":")) return null;
  const parts = raw.split(":");
  if (parts.length < 2 || parts.length > 4 || !parts.every((p) => NUM.test(p))) return null;
  const last = parts[parts.length - 1];
  const lastIsMs = parts.length >= 3 && /^\d{3}$/.test(last);
  let h = 0;
  let m: number;
  let s: number;
  let ms = 0;
  if (parts.length === 2) {
    m = Number(parts[0]);
    s = Number(parts[1]);
  } else if (parts.length === 3 && lastIsMs) {
    m = Number(parts[0]);
    s = Number(parts[1]);
    ms = Number(last);
  } else if (parts.length === 3) {
    h = Number(parts[0]);
    m = Number(parts[1]);
    s = Number(parts[2]);
  } else {
    h = Number(parts[0]);
    m = Number(parts[1]);
    s = Number(parts[2]);
    if (!/^\d{1,3}$/.test(last)) return null;
    ms = Number(last.padEnd(3, "0"));
  }
  if (parts.length === 4 || (parts.length === 3 && !lastIsMs)) {
    if (m >= 60) return null;
  }
  if (s >= 60) return null;
  return Math.round(((h * 60 + m) * 60 + s) * 1000 + ms);
}

export interface TimeInputProps {
  label: string;
  valueMs: number | null;
  format?: TimeFormat;
  disabled?: boolean;
  /** When set, an empty entry commits null (clears the value). */
  nullable?: boolean;
  maxMs?: number;
  width?: string;
  onCommit: (ms: number | null) => void;
}

/** Click-to-type time field: Enter or blur commits, Escape reverts, invalid text is flagged and ignored. */
export default function TimeInput({ label, valueMs, format = "hms", disabled, nullable, maxMs, width = "9.5rem", onCommit }: TimeInputProps) {
  const shown = valueMs === null ? "" : formatTimeAs(valueMs, format);
  const [text, setText] = useState(shown);
  const [editing, setEditing] = useState(false);
  const [invalid, setInvalid] = useState(false);
  const displayValue = editing || invalid ? text : shown;

  const commit = () => {
    setEditing(false);
    if (!text.trim()) {
      if (nullable) {
        setInvalid(false);
        setText("");
        onCommit(null);
      } else {
        setInvalid(false);
        setText(shown);
      }
      return;
    }
    const parsed = parseTimeInput(text);
    if (parsed === null) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    const bounded = maxMs !== undefined ? Math.min(parsed, Math.max(0, maxMs)) : parsed;
    setText(formatTimeAs(bounded, format));
    onCommit(bounded);
  };

  return (
    <input
      aria-label={label}
      aria-invalid={invalid || undefined}
      title={invalid ? `Not a valid time. ${TIME_HINT}` : TIME_HINT}
      disabled={disabled}
      value={displayValue}
      placeholder={nullable ? "none" : undefined}
      style={{ width, fontVariantNumeric: "tabular-nums", ...(invalid ? { borderColor: "var(--bad, #c0392b)" } : {}) }}
      onFocus={(e) => {
        setText(shown);
        setEditing(true);
        e.currentTarget.select();
      }}
      onChange={(e) => {
        setEditing(true);
        setText(e.target.value);
        if (invalid) setInvalid(false);
      }}
      onBlur={() => editing && commit()}
      onKeyDown={(e) => {
        e.stopPropagation();
        if (e.key === "Enter") {
          e.preventDefault();
          commit();
          e.currentTarget.blur();
        } else if (e.key === "Escape") {
          setEditing(false);
          setInvalid(false);
          setText(shown);
          e.currentTarget.blur();
        }
      }}
    />
  );
}
