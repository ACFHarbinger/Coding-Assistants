import { useEffect, useState } from "react";
import { getJson } from "../api";
import { isImageName, refText, type InspectRef } from "../inspect/helpers";

type Listing = { dirs: string[]; files: { name: string; kind: string }[] };
const ROOTS = ["concepts", "ui", "clips"];

type Props = { label: "A" | "B"; value: InspectRef | null; worktree: string; onPick: (ref: InspectRef | null) => void };

/** Compact folder browser for one slot. Lists images only. */
export function InspectPicker({ label, value, worktree, onPick }: Props) {
  const [root, setRoot] = useState(value?.root || "concepts");
  const [dir, setDir] = useState(() => (value ? value.path.split("/").slice(0, -1).join("/") : ""));
  const [listing, setListing] = useState<Listing | null>(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState(!value);

  useEffect(() => {
    if (!open) return;
    let live = true;
    const tree = worktree ? `&worktree=${encodeURIComponent(worktree)}` : "";
    getJson<Listing>(`/media/list?root=${encodeURIComponent(root)}&dir=${encodeURIComponent(dir)}${tree}`)
      .then((body) => {
        if (live) {
          setListing(body);
          setError("");
        }
      })
      .catch((reason: unknown) => {
        if (live) {
          setListing(null);
          setError(reason instanceof Error ? reason.message : "listing failed");
        }
      });
    return () => {
      live = false;
    };
  }, [root, dir, worktree, open]);

  const join = (name: string) => (dir ? `${dir}/${name}` : name);
  const images = (listing?.files || []).filter((f) => isImageName(f.name));

  return (
    <div className="inspect-picker" role="group" aria-label={`Image ${label} picker`}>
      <div className="inspect-picker-head">
        <strong>{label}</strong>
        <span className="muted inspect-ref" title={refText(value)}>{value ? refText(value) : "nothing chosen"}</span>
        <button type="button" className="quiet sm" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? "Close" : "Choose"}
        </button>
        {value && (
          <button type="button" className="quiet sm" aria-label={`Clear image ${label}`} onClick={() => onPick(null)}>
            Clear
          </button>
        )}
      </div>
      {open && (
        <div className="inspect-picker-body">
          <select aria-label={`Library for image ${label}`} value={root} onChange={(e) => { setRoot(e.target.value); setDir(""); }}>
            {ROOTS.map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
          <span className="muted">/{dir}</span>
          {dir && (
            <button type="button" className="quiet sm" aria-label={`Up one folder for image ${label}`} onClick={() => setDir(dir.split("/").slice(0, -1).join("/"))}>
              Up
            </button>
          )}
          {error && <p className="error" role="alert">{error}</p>}
          <ul className="inspect-list" aria-label={`Files for image ${label}`}>
            {(listing?.dirs || []).map((d) => (
              <li key={`d:${d}`}>
                <button type="button" className="quiet sm" onClick={() => setDir(join(d))}>{d}/</button>
              </li>
            ))}
            {images.map((f) => (
              <li key={f.name}>
                <button
                  type="button"
                  className="quiet sm"
                  aria-current={value?.root === root && value.path === join(f.name) ? "true" : undefined}
                  onClick={() => { onPick({ root, path: join(f.name) }); setOpen(false); }}
                >
                  {f.name}
                </button>
              </li>
            ))}
            {listing && images.length === 0 && (listing.dirs || []).length === 0 && <li className="muted">No images here.</li>}
          </ul>
        </div>
      )}
    </div>
  );
}
