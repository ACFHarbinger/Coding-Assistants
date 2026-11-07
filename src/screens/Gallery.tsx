import { useEffect, useState } from "react";
import { controlBase, getJson } from "../api";

type Listing = { path: string; dirs: string[]; images: string[]; truncated: boolean };

function imageUrl(rel: string): string {
  return `${controlBase()}/gallery/image?path=${encodeURIComponent(rel)}`;
}

export function Gallery() {
  const [dir, setDir] = useState("claude");
  const [listing, setListing] = useState<Listing | null>(null);
  const [open, setOpen] = useState("");
  const [full, setFull] = useState(false);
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
  const up = () => setDir(dir.split("/").slice(0, -1).join("/"));
  const images = listing?.images || [];
  const index = open ? images.indexOf(open) : -1;
  const step = (delta: number) => {
    if (images.length === 0) return;
    setOpen(images[(Math.max(index, 0) + delta + images.length) % images.length]);
  };

  return (
    <div className="grid">
      <section className="card">
        <h2>Gallery</h2>
        <p className="muted">Read-only view of generated images under game/build/art_samples. File names can show which variant made an image; use Blind pairs when you want to judge without that.</p>
        <p><strong>/{dir}</strong></p>
        <div className="row">
          <button type="button" className="quiet" disabled={!dir} onClick={up}>Up</button>
          <button type="button" className="quiet" onClick={() => setDir("")}>Top</button>
        </div>
        <ul className="plain">
          {(listing?.dirs || []).map((name) => (
            <li key={name}><button type="button" className="quiet" onClick={() => { setOpen(""); setDir(join(name)); }}>{name}/</button></li>
          ))}
        </ul>
        <p className={error ? "error" : "ok"}>{error || (listing ? `${listing.dirs.length} folders, ${images.length} images${listing.truncated ? " (list truncated)" : ""}` : "loading")}</p>
      </section>
      {open && (
        <section className="card">
          <h2>{open}</h2>
          <div className="row">
            <button type="button" className="quiet" onClick={() => step(-1)}>Previous</button>
            <button type="button" className="quiet" onClick={() => step(1)}>Next</button>
            <button type="button" className="quiet" onClick={() => setFull(!full)}>{full ? "Fit to window" : "Actual size"}</button>
            <button type="button" className="quiet" onClick={() => setOpen("")}>Close</button>
          </div>
          <div style={{ overflow: "auto", maxWidth: "100%" }}>
            <img src={imageUrl(join(open))} alt={open} style={full ? { maxWidth: "none" } : { width: "100%", maxWidth: 900 }} />
          </div>
        </section>
      )}
      <section className="card" style={{ gridColumn: "1 / -1" }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 12 }}>
          {images.map((name) => (
            <button key={name} type="button" className="quiet" style={{ width: 180, padding: 4, textAlign: "left" }} aria-current={name === open ? "true" : undefined} onClick={() => setOpen(name)}>
              <img src={imageUrl(join(name))} alt={name} loading="lazy" style={{ width: "100%", display: "block" }} />
              <span className="muted" style={{ fontSize: 11, wordBreak: "break-all" }}>{name}</span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
