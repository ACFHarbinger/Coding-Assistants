import { useEffect, useMemo, useState } from "react";
import { controlBase, getJson } from "../api";

type Listing = { path: string; dirs: string[]; images: string[]; truncated: boolean };
type ThumbSize = "compact" | "medium" | "large";

const THUMB_WIDTH: Record<ThumbSize, string> = {
  compact: "130px",
  medium: "185px",
  large: "260px",
};

function imageUrl(rel: string): string {
  return `${controlBase()}/gallery/image?path=${encodeURIComponent(rel)}`;
}

function extractSeed(name: string): string | null {
  const match = name.match(/seed[_-]?(\d+)/i);
  return match ? match[1] : null;
}

export function Gallery() {
  const [dir, setDir] = useState("claude");
  const [listing, setListing] = useState<Listing | null>(null);
  const [open, setOpen] = useState("");
  const [full, setFull] = useState(false);
  const [query, setQuery] = useState("");
  const [thumbSize, setThumbSize] = useState<ThumbSize>("medium");
  const [error, setError] = useState("");

  useEffect(() => {
    setError("");
    getJson<Listing>(`/gallery?dir=${encodeURIComponent(dir)}`)
      .then(setListing)
      .catch((reason: unknown) => {
        setListing(null);
        setError(reason instanceof Error ? reason.message : "gallery failed");
      });
  }, [dir]);

  const join = (name: string) => (dir ? `${dir}/${name}` : name);
  const up = () => {
    setOpen("");
    setDir(dir.split("/").slice(0, -1).join("/"));
  };

  const segments = useMemo(() => (dir ? dir.split("/").filter(Boolean) : []), [dir]);

  const filteredImages = useMemo(() => {
    const raw = listing?.images || [];
    const q = query.trim().toLowerCase();
    if (!q) return raw;
    return raw.filter((name) => name.toLowerCase().includes(q));
  }, [listing, query]);

  const index = open ? filteredImages.indexOf(open) : -1;

  const step = (delta: number) => {
    if (filteredImages.length === 0) return;
    const base = index >= 0 ? index : 0;
    setOpen(filteredImages[(base + delta + filteredImages.length) % filteredImages.length]);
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
        setFull((f) => !f);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const allCount = listing?.images.length || 0;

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

      {open && (
        <section className="card grid-wide">
          <h2>
            <span>{open}</span>
            <span className="badge badge-accent">
              {index >= 0 ? `${index + 1} of ${filteredImages.length}` : open}
              {extractSeed(open) ? ` · seed ${extractSeed(open)}` : ""}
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
              <button type="button" className="quiet sm" onClick={() => setFull(!full)}>
                {full ? "Fit to window (F)" : "Actual size 1:1 (F)"}
              </button>
            </div>
            <div className="row compact" style={{ marginTop: 0 }}>
              <span className="muted" style={{ fontSize: "0.78rem" }}>
                Keys: ← / → navigate · F zoom · Esc close
              </span>
              <button type="button" className="quiet sm" onClick={() => setOpen("")}>
                Close
              </button>
            </div>
          </div>
          <div style={{ overflow: "auto", maxWidth: "100%", textAlign: "center", background: "#090605", padding: "0.5rem", borderRadius: "6px" }}>
            <img
              src={imageUrl(join(open))}
              alt={open}
              style={full ? { maxWidth: "none" } : { width: "100%", maxWidth: 920, height: "auto" }}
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
            {(["compact", "medium", "large"] as const).map((sz) => (
              <button
                key={sz}
                type="button"
                className="quiet sm"
                aria-current={thumbSize === sz ? "true" : undefined}
                onClick={() => setThumbSize(sz)}
              >
                {sz === "compact" ? "Compact" : sz === "medium" ? "Medium" : "Large"}
              </button>
            ))}
          </div>
        </div>

        {filteredImages.length === 0 && (
          <p className="muted">{allCount === 0 ? "No images in this folder. Pick a subfolder above." : "No images match your filter."}</p>
        )}

        <div className="thumb-grid" style={{ "--thumb-size": THUMB_WIDTH[thumbSize] } as React.CSSProperties}>
          {filteredImages.map((name) => {
            const seed = extractSeed(name);
            return (
              <button
                key={name}
                type="button"
                className="quiet thumb-card"
                aria-current={name === open ? "true" : undefined}
                onClick={() => setOpen(name)}
              >
                <img src={imageUrl(join(name))} alt={name} loading="lazy" />
                <span className="thumb-caption">{name}</span>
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
