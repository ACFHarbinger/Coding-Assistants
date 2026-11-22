import { useEffect, useMemo, useRef, useState } from "react";
import { controlBase, getJson, WORKTREES_CHANGED } from "../api";

type GalleryImage = { name: string; worktree?: string };
type Listing = { path: string; dirs: string[]; images: Array<string | GalleryImage>; truncated: boolean };

function asImages(images: Array<string | GalleryImage> | undefined): GalleryImage[] {
  return (images || []).map((item) => (typeof item === "string" ? { name: item } : item));
}

function imageKey(image: GalleryImage): string {
  return image.worktree ? `${image.worktree}::${image.name}` : image.name;
}


const THUMB_MIN = 60;
const THUMB_MAX = 700;
const THUMB_PRESETS = [
  { label: "Compact", px: 130 },
  { label: "Medium", px: 185 },
  { label: "Large", px: 260 },
] as const;
const ZOOM_MIN = 0.1;
const ZOOM_MAX = 4;

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

function loadThumb(): number {
  try {
    const v = Number(window.localStorage.getItem("gallery.thumbPx"));
    return v >= THUMB_MIN && v <= THUMB_MAX ? v : 185;
  } catch {
    return 185;
  }
}

function imageUrl(rel: string, version = 0, worktree?: string): string {
  const bust = version ? `&v=${version}` : "";
  const tree = worktree ? `&worktree=${encodeURIComponent(worktree)}` : "";
  return `${controlBase()}/gallery/image?path=${encodeURIComponent(rel)}${tree}${bust}`;
}

function extractSeed(name: string): string | null {
  const match = name.match(/seed[_-]?(\d+)/i);
  return match ? match[1] : null;
}

export function Gallery() {
  const [dir, setDir] = useState("");
  const [listing, setListing] = useState<Listing | null>(null);
  const [open, setOpen] = useState("");
  // zoom: null = fit to window; number = fraction of the image's natural size
  const [zoom, setZoom] = useState<number | null>(null);
  const [natural, setNatural] = useState(0);
  const [query, setQuery] = useState("");
  const [thumbPx, setThumbPx] = useState<number>(loadThumb);
  const [error, setError] = useState("");
  // Bumped by the Reload button: re-reads the folder from disk and busts the image cache.
  const [reloadTick, setReloadTick] = useState(0);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setError("");
    setLoading(true);
    getJson<Listing>(`/gallery?dir=${encodeURIComponent(dir)}`)
      .then(setListing)
      .catch((reason: unknown) => {
        setListing(null);
        setError(reason instanceof Error ? reason.message : "gallery failed");
      })
      .finally(() => setLoading(false));
  }, [dir, reloadTick]);

  useEffect(() => {
    const onChange = () => setReloadTick((n) => n + 1);
    window.addEventListener(WORKTREES_CHANGED, onChange);
    return () => window.removeEventListener(WORKTREES_CHANGED, onChange);
  }, []);

  const join = (name: string) => (dir ? `${dir}/${name}` : name);
  const up = () => {
    setOpen("");
    setDir(dir.split("/").slice(0, -1).join("/"));
  };

  const segments = useMemo(() => (dir ? dir.split("/").filter(Boolean) : []), [dir]);

  const allImages = useMemo(() => asImages(listing?.images), [listing]);

  const filteredImages = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return allImages;
    return allImages.filter((image) => image.name.toLowerCase().includes(q));
  }, [allImages, query]);

  const changeThumb = (px: number) => {
    const v = Math.round(clamp(px, THUMB_MIN, THUMB_MAX));
    setThumbPx(v);
    try {
      window.localStorage.setItem("gallery.thumbPx", String(v));
    } catch {
      /* per-viewer convenience only */
    }
  };
  const zoomBy = (factor: number) =>
    setZoom((z) => clamp((z ?? (natural ? Math.min(1, 920 / natural) : 1)) * factor, ZOOM_MIN, ZOOM_MAX));

  // Native non-passive wheel listeners so Ctrl+wheel zooms the images, not the whole page.
  const viewerRef = useRef<HTMLDivElement | null>(null);
  const gridRef = useRef<HTMLDivElement | null>(null);
  const zoomRef = useRef({ zoomBy, changeThumb, thumbPx });
  zoomRef.current = { zoomBy, changeThumb, thumbPx };
  useEffect(() => {
    const make = (kind: "viewer" | "grid") => (event: WheelEvent) => {
      if (!event.ctrlKey) return;
      event.preventDefault();
      const f = event.deltaY < 0 ? 1.1 : 1 / 1.1;
      if (kind === "viewer") zoomRef.current.zoomBy(f);
      else zoomRef.current.changeThumb(zoomRef.current.thumbPx * f);
    };
    const v = viewerRef.current;
    const g = gridRef.current;
    const onV = make("viewer");
    const onG = make("grid");
    v?.addEventListener("wheel", onV, { passive: false });
    g?.addEventListener("wheel", onG, { passive: false });
    return () => {
      v?.removeEventListener("wheel", onV);
      g?.removeEventListener("wheel", onG);
    };
  });

  const openImage = useMemo(() => filteredImages.find((image) => imageKey(image) === open) || allImages.find((image) => imageKey(image) === open) || null, [filteredImages, allImages, open]);
  const index = openImage ? filteredImages.findIndex((image) => imageKey(image) === open) : -1;

  const step = (delta: number) => {
    if (filteredImages.length === 0) return;
    const base = index >= 0 ? index : 0;
    setOpen(imageKey(filteredImages[(base + delta + filteredImages.length) % filteredImages.length]));
  };

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.tagName === "SELECT")) {
        return;
      }
      if (event.key === "ArrowLeft") {
        event.preventDefault();
        step(-1);
      } else if (event.key === "ArrowRight") {
        event.preventDefault();
        step(1);
      } else if (event.key === "Escape") {
        event.preventDefault();
        setOpen("");
      } else if (event.key === "f" || event.key === "F") {
        event.preventDefault();
        setZoom((z) => (z === null ? 1 : null));
      } else if (event.key === "+" || event.key === "=") {
        event.preventDefault();
        zoomBy(1.25);
      } else if (event.key === "-" || event.key === "_") {
        event.preventDefault();
        zoomBy(0.8);
      } else if (event.key === "0") {
        event.preventDefault();
        setZoom(null);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const allCount = allImages.length;

  return (
    <div className="grid">
      <section className="card">
        <h2>
          <span>Gallery</span>
          {listing && (
            <span className="badge">
              {listing.dirs.length} folders · {allCount} images
            </span>
          )}
        </h2>
        <p className="muted">
          Read-only view of generated images under game/build/art_samples. File names can show which variant made an image; use Blind pairs when you want to judge without that.
        </p>

        <div className="breadcrumbs" aria-label="Folder path">
          <button
            type="button"
            className="quiet"
            aria-current={segments.length === 0 ? "true" : undefined}
            onClick={() => {
              setOpen("");
              setDir("");
            }}
          >
            /root
          </button>
          {segments.map((seg, idx) => {
            const pathToHere = segments.slice(0, idx + 1).join("/");
            const isLast = idx === segments.length - 1;
            return (
              <span key={pathToHere} style={{ display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                <span className="muted">/</span>
                <button
                  type="button"
                  className="quiet"
                  aria-current={isLast ? "true" : undefined}
                  onClick={() => {
                    setOpen("");
                    setDir(pathToHere);
                  }}
                >
                  {seg}
                </button>
              </span>
            );
          })}
        </div>

        <div className="row compact">
          <button type="button" className="quiet sm" disabled={!dir} onClick={up}>
            ↑ Up
          </button>
          <button
            type="button"
            className="quiet sm"
            onClick={() => {
              setOpen("");
              setDir("");
            }}
          >
            Top
          </button>
          <button
            type="button"
            className="quiet sm"
            disabled={loading}
            title="Re-read this folder from disk to pick up new galleries and images"
            onClick={() => setReloadTick((n) => n + 1)}
          >
            {loading ? "Reloading…" : "↻ Reload"}
          </button>
        </div>

        {(listing?.dirs || []).length > 0 && (
          <>
            <h3>Subfolders</h3>
            <div className="row compact">
              {(listing?.dirs || []).map((name) => (
                <button
                  key={name}
                  type="button"
                  className="quiet sm"
                  onClick={() => {
                    setOpen("");
                    setDir(join(name));
                  }}
                >
                  {name}/
                </button>
              ))}
            </div>
          </>
        )}

        <p className={error ? "error" : "ok"}>
          {error ||
            (listing
              ? `${listing.dirs.length} folders, ${allCount} images${listing.truncated ? " (list truncated)" : ""}`
              : "loading")}
        </p>
      </section>

      {openImage && (
        <section className="card grid-wide">
          <h2>
            <span>{openImage ? openImage.name : open}</span>
            <span className="badge badge-accent">
              {index >= 0 ? `${index + 1} of ${filteredImages.length}` : open}
              {openImage && extractSeed(openImage.name) ? ` · seed ${extractSeed(openImage.name)}` : ""}
              {openImage?.worktree ? ` · ${openImage.worktree}` : ""}
            </span>
          </h2>
          <div className="toolbar">
            <div className="row compact" style={{ marginTop: 0 }}>
              <button type="button" className="quiet sm" onClick={() => step(-1)}>
                ← Previous
              </button>
              <button type="button" className="quiet sm" onClick={() => step(1)}>
                Next →
              </button>
              <button type="button" className="quiet sm" aria-label="Zoom out" onClick={() => zoomBy(0.8)}>
                −
              </button>
              <span className="muted" style={{ fontSize: "0.82rem", minWidth: "3.2rem", textAlign: "center" }}>
                {zoom === null ? "Fit" : `${Math.round(zoom * 100)}%`}
              </span>
              <button type="button" className="quiet sm" aria-label="Zoom in" onClick={() => zoomBy(1.25)}>
                +
              </button>
              <button type="button" className="quiet sm" onClick={() => setZoom(null)}>
                Fit (0)
              </button>
              <button type="button" className="quiet sm" onClick={() => setZoom(1)}>
                1:1 (F)
              </button>
            </div>
            <div className="row compact" style={{ marginTop: 0 }}>
              <span className="muted" style={{ fontSize: "0.78rem" }}>
                Keys: ← / → navigate · + / − zoom · 0 fit · F 1:1 · Ctrl+wheel zoom · Esc close
              </span>
              <button type="button" className="quiet sm" onClick={() => setOpen("")}>
                Close
              </button>
            </div>
          </div>
          <div
            ref={viewerRef}
            style={{ overflow: "auto", maxWidth: "100%", maxHeight: "80vh", textAlign: "center", background: "#090605", padding: "0.5rem", borderRadius: "6px" }}
          >
            <img
              src={openImage ? imageUrl(join(openImage.name), reloadTick, openImage.worktree) : ""}
              alt={openImage ? openImage.name : open}
              onLoad={(event) => setNatural(event.currentTarget.naturalWidth)}
              style={
                zoom === null || !natural
                  ? { width: "100%", maxWidth: 920, height: "auto" }
                  : { width: natural * zoom, maxWidth: "none", height: "auto" }
              }
            />
          </div>
        </section>
      )}

      <section className="card grid-wide">
        <div className="toolbar">
          <div style={{ flex: "1 1 240px", maxWidth: 420 }}>
            <input
              type="search"
              aria-label="Filter gallery images"
              placeholder="Filter images by filename, variant, or seed…"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </div>
          <div className="row compact" style={{ marginTop: 0 }}>
            <span className="muted" style={{ fontSize: "0.82rem" }}>
              Showing {filteredImages.length} of {allCount}
            </span>
            <button type="button" className="quiet sm" aria-label="Smaller thumbnails" onClick={() => changeThumb(thumbPx * 0.8)}>
              −
            </button>
            <input
              type="range"
              aria-label="Thumbnail size"
              min={THUMB_MIN}
              max={THUMB_MAX}
              step={5}
              value={thumbPx}
              onChange={(event) => changeThumb(Number(event.target.value))}
              style={{ width: 140 }}
            />
            <button type="button" className="quiet sm" aria-label="Larger thumbnails" onClick={() => changeThumb(thumbPx * 1.25)}>
              +
            </button>
            {THUMB_PRESETS.map((pre) => (
              <button
                key={pre.label}
                type="button"
                className="quiet sm"
                aria-current={thumbPx === pre.px ? "true" : undefined}
                onClick={() => changeThumb(pre.px)}
              >
                {pre.label}
              </button>
            ))}
          </div>
        </div>

        {filteredImages.length === 0 && (
          <p className="muted">{allCount === 0 ? "No images in this folder. Pick a subfolder above." : "No images match your filter."}</p>
        )}

        <div
          className="thumb-grid"
          ref={gridRef}
          style={{ "--thumb-size": `${thumbPx}px` } as React.CSSProperties}>
          {filteredImages.map((image) => {
            const seed = extractSeed(image.name);
            const key = imageKey(image);
            return (
              <button
                key={key}
                type="button"
                className="quiet thumb-card"
                aria-current={key === open ? "true" : undefined}
                onClick={() => setOpen(key)}
              >
                <img src={imageUrl(join(image.name), reloadTick, image.worktree)} alt={image.name} loading="lazy" />
                <span className="thumb-caption">{image.worktree ? `${image.name} · ${image.worktree}` : image.name}</span>
                {seed && (
                  <span className="badge" style={{ marginTop: "0.25rem", fontSize: "0.68rem" }}>
                    seed {seed}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </section>
    </div>
  );
}
