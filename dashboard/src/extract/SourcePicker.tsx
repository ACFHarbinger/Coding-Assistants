import { useEffect, useState } from "react";
import { listFolderVideos, previewMediaUrl, requestStill, stemFromPath, type FolderVideo } from "../extractApi";
import { formatSize } from "../components/FileBrowser";

const MAX_THUMBS = 24;

export interface FolderVideos {
  videos: FolderVideo[];
  loading: boolean;
  error: string;
  thumbs: Record<string, string>;
}

/** Lists the videos of an episode folder and lazily fetches a small still for each (one at a time). */
export function useFolderVideos(dir: string, enabled: boolean): FolderVideos {
  const [state, setState] = useState<FolderVideos>({ videos: [], loading: false, error: "", thumbs: {} });
  useEffect(() => {
    const trimmed = dir.trim();
    if (!enabled || !trimmed) {
      setState({ videos: [], loading: false, error: "", thumbs: {} });
      return;
    }
    let cancelled = false;
    setState({ videos: [], loading: true, error: "", thumbs: {} });
    (async () => {
      let videos: FolderVideo[];
      try {
        videos = await listFolderVideos(trimmed);
      } catch (reason: unknown) {
        if (!cancelled) setState({ videos: [], loading: false, error: reason instanceof Error ? reason.message : "Could not list the folder.", thumbs: {} });
        return;
      }
      if (cancelled) return;
      setState({ videos, loading: false, error: "", thumbs: {} });
      for (const video of videos.slice(0, MAX_THUMBS)) {
        if (cancelled) return;
        try {
          const still = await requestStill(video.path, 5000, 160);
          if (cancelled) return;
          if (still) setState((prev) => ({ ...prev, thumbs: { ...prev.thumbs, [video.path]: previewMediaUrl(still.url) } }));
        } catch {
          // no thumbnail for this one
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [dir, enabled]);
  return state;
}

export interface SourcePickerProps {
  sourceKind: "video" | "folder";
  sourcePath: string;
  busy: boolean;
  onKindChange: (kind: "video" | "folder") => void;
  onPathChange: (path: string) => void;
  onBrowse: () => void;
  onProbe: () => void;
  folder?: FolderVideos;
  /** Video paths that already have a finished extract run. */
  extractedPaths?: Set<string>;
  activeVideo?: string;
  onPickVideo?: (path: string) => void;
}

export default function SourcePicker({
  sourceKind, sourcePath, busy, onKindChange, onPathChange, onBrowse, onProbe,
  folder, extractedPaths, activeVideo, onPickVideo,
}: SourcePickerProps) {
  return (
    <>
    <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", alignItems: "end" }}>
      <div style={{ display: "flex", gap: "0.4rem" }} role="group" aria-label="Source kind">
        <button
          type="button"
          className={`quiet sm${sourceKind === "video" ? " active" : ""}`}
          aria-pressed={sourceKind === "video"}
          onClick={() => onKindChange("video")}
        >
          Video file
        </button>
        <button
          type="button"
          className={`quiet sm${sourceKind === "folder" ? " active" : ""}`}
          aria-pressed={sourceKind === "folder"}
          onClick={() => onKindChange("folder")}
        >
          Episode folder
        </button>
      </div>

      <label style={{ flex: "1 1 320px", display: "flex", flexDirection: "column", gap: "0.2rem" }}>
        <span className="muted">
          {sourceKind === "video" ? "Video path (read-only)" : "Episode folder path (read-only)"}
        </span>
        <input
          aria-label="Source path"
          value={sourcePath}
          onChange={(e) => onPathChange(e.target.value)}
          onKeyDown={(e) => {
            e.stopPropagation();
            if (e.key === "Enter" && sourceKind === "video" && sourcePath.trim()) onProbe();
          }}
          placeholder={sourceKind === "video" ? "/path/to/episode.mkv" : "/path/to/episode-folder"}
        />
      </label>

      <button type="button" aria-label="Browse for source" onClick={onBrowse}>
        {sourceKind === "video" ? "Browse for video…" : "Browse for folder…"}
      </button>

      <button
        type="button"
        className="quiet"
        disabled={busy || !sourcePath.trim() || sourceKind === "folder"}
        title={sourceKind === "folder" ? "Probe expects a single video file" : "Probe video stream with ffprobe"}
        onClick={onProbe}
      >
        Probe source
      </button>
    </div>
    {sourceKind === "folder" && sourcePath.trim() && folder && (
      <div style={{ marginTop: "0.6rem" }} data-testid="folder-videos">
        {folder.loading && <p className="muted" role="status">Listing videos…</p>}
        {folder.error && <p className="error" role="alert">{folder.error}</p>}
        {!folder.loading && !folder.error && folder.videos.length === 0 && (
          <p className="muted">No videos directly in this folder.</p>
        )}
        {folder.videos.length > 0 && (
          <>
            <p className="muted" style={{ fontSize: "0.82rem" }}>
              {folder.videos.length} {folder.videos.length === 1 ? "video" : "videos"}: pick one to open it in the player.
            </p>
            <ul style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: "0.5rem", gridTemplateColumns: "repeat(auto-fill, minmax(170px, 1fr))" }}>
              {folder.videos.map((v) => {
                const done = extractedPaths?.has(v.path) ?? false;
                const thumb = folder.thumbs[v.path];
                return (
                  <li key={v.path}>
                    <button
                      type="button"
                      className={`quiet${activeVideo === v.path ? " active" : ""}`}
                      aria-label={`Open ${stemFromPath(v.path)}`}
                      title={v.path}
                      onClick={() => onPickVideo?.(v.path)}
                      style={{ width: "100%", display: "flex", flexDirection: "column", gap: "0.25rem", alignItems: "stretch", textAlign: "left", padding: "0.35rem" }}
                    >
                      {thumb ? (
                        <img src={thumb} alt="" style={{ width: "100%", aspectRatio: "16 / 9", objectFit: "cover", background: "#000", borderRadius: "var(--radius)" }} />
                      ) : (
                        <span style={{ width: "100%", aspectRatio: "16 / 9", background: "#000", borderRadius: "var(--radius)", display: "block" }} />
                      )}
                      <span style={{ fontSize: "0.82rem", overflowWrap: "anywhere" }}>{v.name}</span>
                      <span className="muted" style={{ fontSize: "0.75rem" }}>
                        {formatSize(v.size)}
                        {done && <span className="badge" style={{ marginLeft: "0.4rem" }}>already extracted</span>}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </>
        )}
      </div>
    )}
    </>
  );
}
