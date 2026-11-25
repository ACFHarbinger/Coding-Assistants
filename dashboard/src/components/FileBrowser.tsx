import { useCallback, useEffect, useRef, useState } from "react";
import { getJson } from "../api";

export type BrowseMode = "file" | "files" | "folder";
export type BrowseKinds = "video" | "image" | "any";

interface Root { label: string; path: string }
interface Listing {
  path: string;
  parent: string | null;
  dirs: { name: string }[];
  files: { name: string; size: number; mtime: number; kind: string }[];
  truncated: boolean;
}

export interface FileBrowserProps {
  /** Remembers the last folder per purpose in sessionStorage. */
  purpose: string;
  mode: BrowseMode;
  kinds?: BrowseKinds;
  title?: string;
  onPick: (paths: string[]) => void;
  onClose: () => void;
}

export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let value = bytes / 1024;
  let i = 0;
  while (value >= 1024 && i < units.length - 1) { value /= 1024; i += 1; }
  return `${value.toFixed(value >= 10 ? 0 : 1)} ${units[i]}`;
}

const join = (dir: string, name: string) => (dir.endsWith("/") ? dir : dir + "/") + name;
const storeKey = (purpose: string) => `rp.filebrowser.${purpose}`;

function remembered(purpose: string): string | null {
  try { return sessionStorage.getItem(storeKey(purpose)); } catch { return null; }
}
function remember(purpose: string, path: string) {
  try { sessionStorage.setItem(storeKey(purpose), path); } catch { /* ignore */ }
}

export function breadcrumbs(path: string): { label: string; path: string }[] {
  const parts = path.split("/").filter(Boolean);
  const out = [{ label: "/", path: "/" }];
  let acc = "";
  for (const part of parts) {
    acc += "/" + part;
    out.push({ label: part, path: acc });
  }
  return out;
}

export default function FileBrowser({ purpose, mode, kinds = "any", title, onPick, onClose }: FileBrowserProps) {
  const [roots, setRoots] = useState<Root[]>([]);
  const [listing, setListing] = useState<Listing | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<string[]>([]);
  const [showHidden, setShowHidden] = useState(false);
  const dialogRef = useRef<HTMLDivElement>(null);

  const load = useCallback(async (path: string, hidden: boolean): Promise<boolean> => {
    setLoading(true);
    try {
      const q = `path=${encodeURIComponent(path)}&kinds=${kinds}${hidden ? "&hidden=1" : ""}`;
      const res = await getJson<Listing>(`/fs/list?${q}`);
      setListing(res);
      setError("");
      setSelected([]);
      remember(purpose, res.path);
      return true;
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Could not list that folder.");
      return false;
    } finally {
      setLoading(false);
    }
  }, [kinds, purpose]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      let list: Root[] = [];
      try {
        list = (await getJson<{ roots: Root[] }>("/fs/roots")).roots;
      } catch (reason: unknown) {
        if (!cancelled) { setError(reason instanceof Error ? reason.message : "Could not load locations."); setLoading(false); }
        return;
      }
      if (cancelled) return;
      setRoots(list);
      const last = remembered(purpose);
      if (last && (await load(last, false))) return;
      if (list[0]) await load(list[0].path, false);
      else setLoading(false);
    })();
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => { dialogRef.current?.focus(); }, []);

  const open = (path: string) => void load(path, showHidden);
  const toggleHidden = () => {
    const next = !showHidden;
    setShowHidden(next);
    if (listing) void load(listing.path, next);
  };

  const finish = (paths: string[]) => {
    if (paths.length) onPick(paths);
  };

  const onFileClick = (path: string) => {
    if (mode === "files") setSelected((cur) => (cur.includes(path) ? cur.filter((p) => p !== path) : [...cur, path]));
    else setSelected([path]);
  };

  const confirmPaths = mode === "folder" ? (listing ? [listing.path] : []) : selected;
  const confirmLabel = mode === "folder" ? "Use this folder" : mode === "files" ? `Add ${selected.length || ""} selected`.replace("  ", " ") : "Select";

  return (
    <div
      style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.55)", zIndex: 1000, display: "grid", placeItems: "center" }}
      onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-label={title ?? "Choose a location"}
        tabIndex={-1}
        onKeyDown={(e) => { if (e.key === "Escape") onClose(); }}
        style={{ background: "var(--panel, #1c1c20)", border: "1px solid var(--line, #444)", borderRadius: 8,
          width: "min(860px, 94vw)", maxHeight: "86vh", display: "flex", flexDirection: "column", padding: "1rem", gap: "0.6rem", outline: "none" }}
      >
        <h2 style={{ margin: 0 }}>{title ?? (mode === "folder" ? "Choose a folder" : mode === "files" ? "Choose files" : "Choose a file")}</h2>

        <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }} role="group" aria-label="Locations">
          {roots.map((r) => (
            <button key={r.path} type="button" className="quiet sm" title={r.path} onClick={() => open(r.path)}>{r.label}</button>
          ))}
        </div>

        {listing && (
          <nav aria-label="Breadcrumb" style={{ display: "flex", flexWrap: "wrap", gap: "0.15rem", alignItems: "center" }}>
            {breadcrumbs(listing.path).map((c, i, all) => (
              <span key={c.path}>
                <button type="button" className="quiet sm" onClick={() => open(c.path)}>{c.label}</button>
                {i < all.length - 1 && i > 0 ? <span className="muted"> / </span> : null}
              </span>
            ))}
            <label style={{ marginLeft: "auto", display: "flex", gap: "0.3rem", alignItems: "center" }}>
              <input type="checkbox" checked={showHidden} onChange={toggleHidden} />
              <span className="muted">Show hidden</span>
            </label>
          </nav>
        )}

        {error && <div className="error" role="alert">{error}</div>}

        <ul
          aria-label="Folder contents"
          className="plain"
          style={{ listStyle: "none", margin: 0, padding: 0, overflowY: "auto", flex: "1 1 auto", minHeight: 160, border: "1px solid var(--line, #444)", borderRadius: 6 }}
        >
          {loading && <li className="muted" style={{ padding: "0.5rem" }}>Loading…</li>}
          {!loading && listing?.parent && (
            <li>
              <button type="button" className="quiet" style={{ width: "100%", textAlign: "left" }}
                onDoubleClick={() => open(listing.parent!)}
                onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); open(listing.parent!); } }}
                onClick={() => open(listing.parent!)}>
                ⬑ .. (parent folder)
              </button>
            </li>
          )}
          {!loading && listing?.dirs.map((d) => (
            <li key={"d:" + d.name}>
              <button type="button" className="quiet" style={{ width: "100%", textAlign: "left" }}
                aria-label={`Folder ${d.name}`}
                onDoubleClick={() => open(join(listing.path, d.name))}
                onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); open(join(listing.path, d.name)); } }}>
                📁 {d.name}
              </button>
            </li>
          ))}
          {!loading && mode !== "folder" && listing?.files.map((f) => {
            const path = join(listing.path, f.name);
            const isSel = selected.includes(path);
            return (
              <li key={"f:" + f.name} style={{ display: "flex", alignItems: "center", gap: "0.4rem", background: isSel ? "var(--accent-soft, rgba(120,120,255,0.2))" : undefined }}>
                {mode === "files" && (
                  <input type="checkbox" aria-label={`Select ${f.name}`} checked={isSel} onChange={() => onFileClick(path)} />
                )}
                <button type="button" className="quiet" aria-pressed={isSel} style={{ flex: 1, textAlign: "left" }}
                  onClick={() => onFileClick(path)}
                  onDoubleClick={() => { if (mode === "file") finish([path]); }}
                  onKeyDown={(e) => { if (e.key === "Enter" && mode === "file") { e.preventDefault(); finish([path]); } }}>
                  {f.name}
                </button>
                <span className="muted" style={{ whiteSpace: "nowrap" }}>{formatSize(f.size)}</span>
              </li>
            );
          })}
          {!loading && listing && listing.dirs.length === 0 && (mode === "folder" || listing.files.length === 0) && (
            <li className="muted" style={{ padding: "0.5rem" }}>{mode === "folder" ? "No subfolders here." : "Nothing to show here."}</li>
          )}
        </ul>
        {listing?.truncated && <div className="muted">Showing the first 2000 entries only.</div>}

        <div style={{ display: "flex", gap: "0.5rem", justifyContent: "flex-end", alignItems: "center" }}>
          {mode === "folder" && listing && <span className="muted" style={{ marginRight: "auto" }}>{listing.path}</span>}
          <button type="button" className="quiet" onClick={onClose}>Cancel</button>
          <button type="button" disabled={confirmPaths.length === 0} onClick={() => finish(confirmPaths)}>{confirmLabel}</button>
        </div>
      </div>
    </div>
  );
}
