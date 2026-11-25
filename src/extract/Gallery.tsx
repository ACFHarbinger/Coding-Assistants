import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent, type MouseEvent } from "react";
import FileBrowser from "../components/FileBrowser";
import { formatTimeMs, type ExtractedFrame } from "../extractApi";
import {
  deleteOutputs, dirOf, listOutputs, outputToFrame, thumbSrc,
  type GalleryFrame,
} from "../extractGalleryApi";
import {
  applyClick, copyText, filterFrames, formatBytes, frameName, invertSelection, sortFrames, useExtractSettings,
  type SortKey,
} from "./galleryActions";
import Lightbox from "./Lightbox";

export interface GalleryProps {
  galleryFrames: ExtractedFrame[];
  selectedFrameIds: string[];
  selectedFrames: ExtractedFrame[];
  activeRunId: string | null;
  activeRunMode: string | null;
  stitchHref: string;
  onSelectionChange: (ids: string[]) => void;
  onToggle: (frameId: string) => void;
  onSendToStitcher: () => void;
  /** Jump the player to a frame's source time (lightbox, card button). */
  onSeek?: (tMs: number) => void;
  /** Frames whose files were moved to the trash; the container drops them from its list. */
  onFramesRemoved?: (paths: string[]) => void;
  /** An output folder was loaded through GET /extract/outputs (replaces the gallery). */
  onLoadFrames?: (frames: GalleryFrame[], dir: string) => void;
  /** Known output folders (snapshots, exports) offered as one-click loads. */
  outputDirs?: { label: string; path: string }[];
}

export default function Gallery({
  galleryFrames, selectedFrameIds, selectedFrames, activeRunId, activeRunMode, stitchHref,
  onSelectionChange, onToggle, onSendToStitcher, onSeek, onFramesRemoved, onLoadFrames, outputDirs,
}: GalleryProps) {
  const [settings, updateSettings] = useExtractSettings();
  const [query, setQuery] = useState("");
  const [sortKey, setSortKey] = useState<SortKey>("time");
  const [descending, setDescending] = useState(false);
  const [fill, setFill] = useState(true);
  const [viewer, setViewer] = useState<number | null>(null);
  const [focusId, setFocusId] = useState<string | null>(null);
  const [status, setStatus] = useState("");
  const [problem, setProblem] = useState("");
  const [browsing, setBrowsing] = useState(false);
  const [broken, setBroken] = useState<Record<string, boolean>>({});
  const [enriched, setEnriched] = useState<Record<string, GalleryFrame>>({});
  const anchor = useRef<string | null>(null);
  const triedDirs = useRef<Set<string>>(new Set());
  const gridRef = useRef<HTMLDivElement | null>(null);

  // Frames without a url (snapshots, exports) get one from GET /extract/outputs of their folder.
  useEffect(() => {
    const dirs = new Set<string>();
    for (const f of galleryFrames) {
      if (!f.url && f.path && !enriched[f.path]) {
        const d = dirOf(f.path);
        if (d && !triedDirs.current.has(d)) dirs.add(d);
      }
    }
    dirs.forEach((dir) => {
      triedDirs.current.add(dir);
      listOutputs(dir)
        .then((res) => {
          setEnriched((prev) => {
            const next = { ...prev };
            res.items.forEach((item, i) => { next[item.path] = outputToFrame(item, i); });
            return next;
          });
        })
        .catch(() => { /* older server: tiles stay placeholders */ });
    });
  }, [galleryFrames, enriched]);

  const frames: GalleryFrame[] = useMemo(
    () =>
      galleryFrames.map((f) => {
        const extra = enriched[f.path];
        const base = f as GalleryFrame;
        if (!extra) return base;
        return {
          ...base,
          url: base.url || extra.url,
          thumb_url: base.thumb_url || extra.thumb_url,
          size: base.size ?? extra.size,
          mtime: base.mtime ?? extra.mtime,
          kind: base.kind ?? extra.kind,
          name: base.name ?? extra.name,
        };
      }),
    [galleryFrames, enriched]
  );

  const visible = useMemo(
    () => sortFrames(filterFrames(frames, query), sortKey, descending),
    [frames, query, sortKey, descending]
  );
  const order = useMemo(() => visible.map((f) => f.id), [visible]);

  const select = (ids: string[]) => onSelectionChange(ids);

  const handleCardClick = (frame: GalleryFrame, e: MouseEvent) => {
    setFocusId(frame.id);
    if (e.shiftKey && anchor.current) {
      const r = applyClick(order, selectedFrameIds, anchor.current, frame.id, { shift: true });
      select(r.selected);
      return;
    }
    anchor.current = frame.id;
    onToggle(frame.id);
  };

  const pathsOf = (list: GalleryFrame[]) => list.map((f) => f.path).filter(Boolean);

  const runDelete = useCallback(
    async (targets: GalleryFrame[], what: string) => {
      const paths = pathsOf(targets);
      if (paths.length === 0) return;
      const ok = window.confirm(
        `Move ${paths.length} ${what} to the trash folder?\n\nFiles are not erased: they go to extract/_trash/<timestamp>/ and can be moved back from there.`
      );
      if (!ok) return;
      setProblem("");
      try {
        const res = await deleteOutputs(paths);
        const moved = res.moved.map((m) => m.path);
        if (moved.length > 0) onFramesRemoved?.(moved);
        const keep = selectedFrameIds.filter((id) => !targets.some((t) => t.id === id && moved.includes(t.path)));
        select(keep);
        setStatus(
          `Moved ${moved.length} to trash${res.trash_dir ? ` (${res.trash_dir}); move them back from there to undo` : ""}.` +
            (res.skipped.length ? ` Skipped ${res.skipped.length}: ${res.skipped.map((s) => `${frameNameOf(s.path)} (${s.reason})`).join(", ")}.` : "")
        );
      } catch (reason: unknown) {
        setProblem(reason instanceof Error ? reason.message : "Delete failed");
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [selectedFrameIds, onFramesRemoved]
  );

  const selectedVisible = visible.filter((f) => selectedFrameIds.includes(f.id));

  const copyPaths = async (list: GalleryFrame[]) => {
    if (list.length === 0) return;
    const ok = await copyText(pathsOf(list).join("\n"));
    setStatus(ok ? `Copied ${list.length} ${list.length === 1 ? "path" : "paths"}.` : "Copy failed (clipboard blocked).");
  };

  const loadFolder = async (dir: string) => {
    setBrowsing(false);
    setProblem("");
    try {
      const res = await listOutputs(dir);
      const next = res.items.map(outputToFrame);
      triedDirs.current.add(res.dir);
      onLoadFrames?.(next, res.dir);
      anchor.current = null;
      setStatus(`Loaded ${next.length} ${next.length === 1 ? "file" : "files"} from ${res.dir}${res.truncated ? " (list truncated)" : ""}.`);
    } catch (reason: unknown) {
      setProblem(reason instanceof Error ? reason.message : "Could not load that folder");
    }
  };

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    const target = e.target as HTMLElement;
    if (target.tagName === "INPUT" && (target as HTMLInputElement).type !== "checkbox") return;
    if (target.tagName === "SELECT") return;
    const mod = e.ctrlKey || e.metaKey;
    if (mod && e.key.toLowerCase() === "a") { e.preventDefault(); select(order); return; }
    if (mod && e.key.toLowerCase() === "d") { e.preventDefault(); select([]); return; }
    if (mod && e.key.toLowerCase() === "i") { e.preventDefault(); select(invertSelection(order, selectedFrameIds)); return; }
    if (e.key === "Delete" && selectedVisible.length > 0) { e.preventDefault(); void runDelete(selectedVisible, "selected files"); return; }
    if (visible.length === 0) return;
    const cur = Math.max(0, order.indexOf(focusId ?? ""));
    const cols = Math.max(1, (gridRef.current ? getComputedStyle(gridRef.current).gridTemplateColumns.split(" ").filter(Boolean).length : 1) || 1);
    let next = -1;
    if (e.key === "ArrowRight") next = Math.min(order.length - 1, cur + 1);
    else if (e.key === "ArrowLeft") next = Math.max(0, cur - 1);
    else if (e.key === "ArrowDown") next = Math.min(order.length - 1, cur + cols);
    else if (e.key === "ArrowUp") next = Math.max(0, cur - cols);
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = order.length - 1;
    if (next >= 0) {
      e.preventDefault();
      const id = order[next];
      setFocusId(id);
      if (e.shiftKey) select(applyClick(order, selectedFrameIds, anchor.current ?? order[cur], id, { shift: true }).selected);
      else anchor.current = id;
      gridRef.current?.querySelector<HTMLElement>(`[data-frame-id="${CSS.escape(id)}"]`)?.focus();
      return;
    }
    if ((e.key === " " || e.key === "Enter") && target.tagName !== "BUTTON" && target.tagName !== "INPUT") {
      e.preventDefault();
      const id = focusId ?? order[0];
      if (e.key === " ") onToggle(id);
      else setViewer(Math.max(0, order.indexOf(id)));
    }
  };

  const tile = settings.thumbSize;
  const hasFrames = galleryFrames.length > 0;

  return (
    <section className="card">
      <h2>
        <span>4. Kept Frames Gallery</span>
        <span className="badge">{galleryFrames.length} frames</span>
      </h2>

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", flexWrap: "wrap", marginBottom: "0.5rem" }}>
        <span className="muted" style={{ fontSize: "0.86rem" }}>
          {activeRunId ? `Run ${activeRunId}` : activeRunMode === "snapshot" ? "Snapshots" : "No run open"}
          {activeRunMode && activeRunId ? ` (${activeRunMode})` : ""} ·{" "}
          <strong>{selectedFrameIds.length}</strong> of {galleryFrames.length} selected
          {visible.length !== galleryFrames.length ? ` · ${visible.length} shown` : ""}
        </span>
        <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
          <button type="button" className="quiet sm" disabled={visible.length === 0} onClick={() => select(order)}>Select All</button>
          <button type="button" className="quiet sm" disabled={selectedFrameIds.length === 0} onClick={() => select([])}>Clear Selection</button>
          <button type="button" className="quiet sm" disabled={visible.length === 0} onClick={() => select(invertSelection(order, selectedFrameIds))}>Invert Selection</button>
          <button type="button" className="quiet sm" disabled={selectedVisible.length === 0} onClick={() => void copyPaths(selectedVisible)}>Copy Paths</button>
          <button type="button" className="quiet sm" disabled={selectedVisible.length === 0} onClick={() => void runDelete(selectedVisible, "selected files")}>Delete Selected</button>
          <button type="button" className="quiet sm" disabled={visible.length === 0} onClick={() => void runDelete(visible, "files (everything shown)")}>Discard All</button>
          <button type="button" className="sm" disabled={selectedFrames.length === 0} onClick={onSendToStitcher} data-stitch-href={stitchHref}>Send to stitcher</button>
        </div>
      </div>

      <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap", alignItems: "center", marginBottom: "0.6rem" }}>
        <input
          type="search"
          aria-label="Filter frames"
          placeholder="Filter (name, time, -exclude, a|b)"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          style={{ flex: "1 1 200px" }}
        />
        <label className="muted" style={{ display: "inline-flex", gap: "0.3rem", alignItems: "center" }}>
          Sort
          <select aria-label="Sort frames by" value={sortKey} onChange={(e) => setSortKey(e.target.value as SortKey)}>
            <option value="time">Time</option>
            <option value="name">Name</option>
            <option value="size">Size</option>
          </select>
        </label>
        <button type="button" className="quiet sm" aria-label="Toggle sort direction" onClick={() => setDescending((d) => !d)}>
          {descending ? "Descending" : "Ascending"}
        </button>
        <label className="muted" style={{ display: "inline-flex", gap: "0.3rem", alignItems: "center" }}>
          Thumbnail size
          <input
            type="range"
            min={64}
            max={512}
            step={8}
            aria-label="Thumbnail size"
            value={tile}
            onChange={(e) => updateSettings({ thumbSize: Number(e.target.value) })}
          />
          <span style={{ minWidth: "2.6rem" }}>{tile}px</span>
        </label>
        <label className="muted" style={{ display: "inline-flex", gap: "0.3rem", alignItems: "center" }}>
          <input type="checkbox" checked={fill} onChange={(e) => setFill(e.target.checked)} aria-label="Crop thumbnails to fill" />
          Crop to fill
        </label>
        {onLoadFrames && (
          <>
            <button type="button" className="quiet sm" onClick={() => setBrowsing(true)}>Load Output Folder...</button>
            {(outputDirs ?? []).map((d) => (
              <button key={d.path} type="button" className="quiet sm" onClick={() => void loadFolder(d.path)}>{d.label}</button>
            ))}
          </>
        )}
      </div>

      {problem && <p className="error" role="alert">{problem}</p>}
      {status && <p className="muted" role="status" style={{ fontSize: "0.84rem" }}>{status}</p>}

      {browsing && (
        <FileBrowser
          purpose="extract-outputs"
          mode="folder"
          kinds="any"
          title="Choose an extract output folder to load"
          onPick={(paths) => { if (paths[0]) void loadFolder(paths[0]); else setBrowsing(false); }}
          onClose={() => setBrowsing(false)}
        />
      )}

      {!hasFrames ? (
        <p className="muted">
          No kept frames loaded yet. Run an extraction, take a snapshot, click View Frames on a completed run, or load an output folder.
        </p>
      ) : (
        <div
          ref={gridRef}
          role="group"
          aria-label="Frame gallery"
          tabIndex={0}
          onKeyDown={onKeyDown}
          style={{ display: "grid", gap: "0.6rem", gridTemplateColumns: `repeat(auto-fill, minmax(${tile}px, 1fr))`, outline: "none" }}
        >
          {visible.map((frame, i) => {
            const checked = selectedFrameIds.includes(frame.id);
            const src = broken[frame.id] ? null : thumbSrc(frame);
            const ratio = frame.width && frame.height ? `${frame.width} / ${frame.height}` : "16 / 9";
            const focused = (focusId ?? order[0]) === frame.id;
            return (
              <div
                key={frame.path || frame.id}
                data-frame-id={frame.id}
                tabIndex={focused ? 0 : -1}
                onFocus={() => setFocusId(frame.id)}
                onClick={(e) => handleCardClick(frame, e)}
                onDoubleClick={() => setViewer(i)}
                style={{
                  display: "flex", flexDirection: "column", gap: "0.3rem", padding: "0.4rem",
                  borderRadius: "var(--radius)",
                  border: `1px solid ${checked ? "var(--accent)" : "var(--line)"}`,
                  background: checked ? "var(--accent-soft)" : "var(--panel-raised)",
                  cursor: "pointer", userSelect: "none",
                  boxShadow: focusId === frame.id ? "0 0 0 2px var(--accent)" : undefined,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.25rem" }}>
                  <input
                    type="checkbox"
                    aria-label={`Select frame ${frame.id}`}
                    checked={checked}
                    onClick={(e) => { e.stopPropagation(); handleCardClick(frame, e); }}
                    onChange={() => { /* handled in onClick so shift-click works */ }}
                  />
                  <span className="badge" title={`${Math.round(frame.t_ms)} ms`}>{formatTimeMs(frame.t_ms)}</span>
                </div>
                {src ? (
                  <img
                    src={src}
                    loading="lazy"
                    decoding="async"
                    draggable={false}
                    alt={`Frame ${frame.id} at ${formatTimeMs(frame.t_ms)}`}
                    onError={() => setBroken((b) => ({ ...b, [frame.id]: true }))}
                    style={{ width: "100%", aspectRatio: fill ? "16 / 9" : ratio, objectFit: fill ? "cover" : "contain", background: "var(--ink)", borderRadius: "4px" }}
                  />
                ) : (
                  <div
                    className="muted"
                    style={{ aspectRatio: fill ? "16 / 9" : ratio, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", background: "var(--ink)", borderRadius: "4px", fontSize: "0.8rem", gap: "0.15rem" }}
                  >
                    <strong>#{frame.id.length > 12 ? frameName(frame).slice(0, 12) : frame.id}</strong>
                    {frame.kind && frame.kind !== "image" ? <span style={{ fontSize: "0.7rem" }}>{frame.kind.toUpperCase()}</span> : null}
                    {frame.mode && <span style={{ fontSize: "0.7rem" }}>{frame.mode}</span>}
                  </div>
                )}
                <span style={{ fontSize: "0.75rem", wordBreak: "break-all" }} className="muted" title={`${frame.path}${frame.size ? ` (${formatBytes(frame.size)})` : ""}`}>
                  {frameName(frame)}
                </span>
                <div style={{ display: "flex", gap: "0.25rem", flexWrap: "wrap" }}>
                  <button type="button" className="quiet sm" aria-label={`View frame ${frame.id}`} onClick={(e) => { e.stopPropagation(); setViewer(i); }}>View</button>
                  {onSeek && (
                    <button type="button" className="quiet sm" aria-label={`Seek to frame ${frame.id}`} onClick={(e) => { e.stopPropagation(); onSeek(frame.t_ms); }}>Seek</button>
                  )}
                  <button type="button" className="quiet sm" aria-label={`Copy path of frame ${frame.id}`} onClick={(e) => { e.stopPropagation(); void copyPaths([frame]); }}>Copy</button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {viewer !== null && visible[viewer] && (
        <Lightbox
          frames={visible}
          index={Math.min(viewer, visible.length - 1)}
          onIndexChange={setViewer}
          onClose={() => setViewer(null)}
          onSeek={onSeek}
        />
      )}
    </section>
  );
}

function frameNameOf(path: string): string {
  return path.split(/[\\/]/).pop() || path;
}
