import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { controlBase, getJson, postJson, WORKTREES_CHANGED } from "../api";
import { GlbViewer } from "../components/GlbViewer";

type Kind = "video" | "image" | "model";
type MediaFile = { name: string; kind: Kind; size: number; mtime: number; has_record: boolean; worktree?: string };
type Listing = { root: string; path: string; dirs: string[]; files: MediaFile[]; truncated: boolean };
type Verdict = { verdict: "keep" | "maybe" | "reject"; note: string; watched_all: boolean; ts: number };
type Info = { size: number; record: Record<string, unknown> | null };
type Roots = { roots: { id: string; present: boolean }[] };

const ROOT_LABEL: Record<string, string> = {
  clips: "Clips (temp/renders/clips)",
  concepts: "Stills (game/art/concepts)",
  models: "3D models (temp/renders/models)",
};
const SPEEDS = [0.1, 0.25, 0.5, 1, 2] as const;

export const mediaUrl = (root: string, rel: string, worktree?: string) => {
  const tree = worktree ? `&worktree=${encodeURIComponent(worktree)}` : "";
  return `${controlBase()}/media/file?root=${encodeURIComponent(root)}&path=${encodeURIComponent(rel)}${tree}`;
};

const fileKey = (file: { name: string; worktree?: string }) => (file.worktree ? `${file.worktree}::${file.name}` : file.name);

const verdictKey = (path: string, worktree?: string) => (worktree ? `${worktree}::${path}` : path);

function indexVerdicts(payload: { verdicts?: unknown }): Record<string, Verdict> {
  const raw = payload.verdicts;
  const out: Record<string, Verdict> = {};
  if (Array.isArray(raw)) {
    for (const row of raw) {
      if (!row || typeof row !== "object") continue;
      const item = row as Verdict & { path?: string; worktree?: string };
      if (!item.path) continue;
      out[verdictKey(item.path, item.worktree)] = item;
      if (!item.worktree && !(item.path in out)) out[item.path] = item;
    }
    return out;
  }
  if (raw && typeof raw === "object") return raw as Record<string, Verdict>;
  return out;
}

const sizeText = (n: number) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1e3))} kB`);

function frameRate(record: Info["record"]): number {
  const fps = record && typeof record.fps === "number" ? record.fps : 16;
  return fps > 0 && fps <= 120 ? fps : 16;
}

/** One clip with frame stepping, slow motion and a loop switch. The owner's eye pass is the gate. */
function ClipPlayer({ url, fps, onWatched, sync }: { url: string; fps: number; onWatched?: () => void; sync?: React.MutableRefObject<HTMLVideoElement[]> }) {
  const ref = useRef<HTMLVideoElement | null>(null);
  const [speed, setSpeed] = useState<number>(1);
  const [loop, setLoop] = useState(true);
  const [time, setTime] = useState(0);
  const [dur, setDur] = useState(0);
  const [ended, setEnded] = useState(false);

  useEffect(() => {
    const v = ref.current;
    if (!v || !sync) return;
    sync.current.push(v);
    return () => {
      sync.current = sync.current.filter((x) => x !== v);
    };
  }, [sync, url]);

  useEffect(() => {
    if (ref.current) ref.current.playbackRate = speed;
  }, [speed, url]);

  const frame = (delta: number) => {
    const v = ref.current;
    if (!v) return;
    v.pause();
    v.currentTime = Math.max(0, Math.min(v.duration || 0, v.currentTime + delta / fps));
  };

  return (
    <div>
      <video
        ref={ref}
        key={url}
        src={url}
        controls
        loop={loop}
        muted
        playsInline
        preload="auto"
        aria-label="Clip player"
        style={{ width: "100%", maxHeight: 560, background: "#0a0705", borderRadius: 8 }}
        onLoadedMetadata={(e) => setDur(e.currentTarget.duration)}
        onTimeUpdate={(e) => setTime(e.currentTarget.currentTime)}
        onEnded={() => {
          setEnded(true);
          onWatched?.();
        }}
      />
      <div className="row compact" role="group" aria-label="Playback">
        <button type="button" className="quiet" onClick={() => frame(-1)} title="One frame back (,)">⏮ frame</button>
        <button type="button" className="quiet" onClick={() => frame(1)} title="One frame forward (.)">frame ⏭</button>
        {SPEEDS.map((s) => (
          <button key={s} type="button" className="quiet" aria-current={speed === s ? "true" : undefined} onClick={() => setSpeed(s)}>
            {s}×
          </button>
        ))}
        <label className="muted" style={{ display: "inline-flex", gap: "0.3rem", alignItems: "center" }}>
          <input type="checkbox" checked={loop} onChange={(e) => setLoop(e.target.checked)} /> loop
        </label>
      </div>
      <p className="muted">
        frame {Math.round(time * fps)} / {dur ? Math.round(dur * fps) : "?"} at {fps} fps
        {ended ? " · played to the end once" : ""}
      </p>
    </div>
  );
}

export function Media() {
  const [roots, setRoots] = useState<Roots["roots"]>([]);
  const [root, setRoot] = useState("clips");
  const [dir, setDir] = useState("");
  const [listing, setListing] = useState<Listing | null>(null);
  const [verdicts, setVerdicts] = useState<Record<string, Verdict>>({});
  const [kind, setKind] = useState<"all" | Kind>("all");
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState("");
  const [compare, setCompare] = useState("");
  const [info, setInfo] = useState<Info | null>(null);
  const [note, setNote] = useState("");
  const [watchedAll, setWatchedAll] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState("");
  const [tick, setTick] = useState(0);
  const sync = useRef<HTMLVideoElement[]>([]);

  useEffect(() => {
    getJson<Roots>("/media").then((r) => setRoots(r.roots)).catch(() => setRoots([]));
  }, []);

  useEffect(() => {
    const onChange = () => setTick((n) => n + 1);
    window.addEventListener(WORKTREES_CHANGED, onChange);
    return () => window.removeEventListener(WORKTREES_CHANGED, onChange);
  }, []);

  useEffect(() => {
    setError("");
    getJson<Listing>(`/media/list?root=${encodeURIComponent(root)}&dir=${encodeURIComponent(dir)}`)
      .then(setListing)
      .catch((reason: unknown) => {
        setListing(null);
        setError(reason instanceof Error ? reason.message : "media list failed");
      });
    getJson<{ verdicts: Record<string, Verdict> }>(`/media/verdicts?root=${encodeURIComponent(root)}&dir=${encodeURIComponent(dir)}`)
      .then((r) => setVerdicts(indexVerdicts(r)))
      .catch(() => setVerdicts({}));
  }, [root, dir, tick]);

  const join = useCallback((name: string) => (dir ? `${dir}/${name}` : name), [dir]);
  const openFile = useMemo(() => listing?.files.find((f) => fileKey(f) === open) || null, [listing, open]);
  const openRel = openFile ? join(openFile.name) : "";
  const openTree = openFile?.worktree;

  useEffect(() => {
    setInfo(null);
    setSaved("");
    setWatchedAll(false);
    const prior = openRel ? verdicts[verdictKey(openRel, openTree)] || verdicts[openRel] : undefined;
    setNote(prior?.note || "");
    if (!openRel) return;
    const tree = openTree ? `&worktree=${encodeURIComponent(openTree)}` : "";
    getJson<Info>(`/media/info?root=${encodeURIComponent(root)}&path=${encodeURIComponent(openRel)}${tree}`).then(setInfo).catch(() => setInfo(null));
  }, [openRel, openTree, root]);

  const files = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (listing?.files || []).filter((f) => (kind === "all" || f.kind === kind) && (!q || f.name.toLowerCase().includes(q)));
  }, [listing, kind, query]);

  const submit = async (verdict: Verdict["verdict"]) => {
    if (!openRel) return;
    setError("");
    try {
      await postJson("/media/verdict", { root, path: openRel, verdict, note, watched_all: watchedAll, worktree: openTree });
      setSaved(`Saved: ${verdict}`);
      setTick((t) => t + 1);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "could not save the verdict");
    }
  };

  const syncPlay = () => sync.current.forEach((v) => { v.currentTime = 0; void v.play(); });
  const segments = dir ? dir.split("/").filter(Boolean) : [];
  const fps = frameRate(info?.record ?? null);
  const compareFile = compare && listing?.files.find((f) => fileKey(f) === compare && f.kind === "video");

  return (
    <div className="grid">
      <section className="card">
        <h2>
          <span>Clips &amp; assets</span>
          {listing && <span className="badge">{listing.dirs.length} folders · {listing.files.length} files</span>}
        </h2>
        <p className="muted">
          Watch clips frame by frame, look at stills, orbit 3D models, and record your own verdict. Read-only: nothing here changes a file, a lock or a manifest.
          Your verdict is a note in your local data folder; the desk never decides for you.
        </p>

        <div className="row compact" role="tablist" aria-label="Media root">
          {(roots.length ? roots : Object.keys(ROOT_LABEL).map((id) => ({ id, present: true }))).map((r) => (
            <button
              key={r.id}
              type="button"
              role="tab"
              className="quiet"
              aria-current={root === r.id ? "true" : undefined}
              onClick={() => { setRoot(r.id); setDir(""); setOpen(""); setCompare(""); }}
            >
              {ROOT_LABEL[r.id] || r.id}{r.present ? "" : " (missing)"}
            </button>
          ))}
        </div>

        <div className="breadcrumbs" aria-label="Folder path">
          <button type="button" className="quiet" onClick={() => { setDir(""); setOpen(""); }}>/root</button>
          {segments.map((seg, i) => {
            const to = segments.slice(0, i + 1).join("/");
            return (
              <span key={to} style={{ display: "inline-flex", gap: "0.25rem", alignItems: "center" }}>
                <span className="muted">/</span>
                <button type="button" className="quiet" onClick={() => { setDir(to); setOpen(""); }}>{seg}</button>
              </span>
            );
          })}
          <button type="button" className="quiet" onClick={() => setTick((t) => t + 1)}>↻ Reload</button>
        </div>

        <div className="row compact">
          <input aria-label="Filter media" placeholder="Filter by name" value={query} onChange={(e) => setQuery(e.target.value)} />
          {(["all", "video", "image", "model"] as const).map((k) => (
            <button key={k} type="button" className="quiet" aria-current={kind === k ? "true" : undefined} onClick={() => setKind(k)}>
              {k === "all" ? "All" : k === "video" ? "Clips" : k === "image" ? "Stills" : "3D"}
            </button>
          ))}
        </div>
        {error && <p className="error" role="alert">{error}</p>}

        {listing && listing.dirs.length > 0 && (
          <div className="row compact">
            {listing.dirs.map((d) => (
              <button key={d} type="button" className="quiet" onClick={() => { setDir(join(d)); setOpen(""); }}>{d}/</button>
            ))}
          </div>
        )}

        <div className="thumb-grid" style={{ marginTop: "0.75rem" }}>
          {files.map((f) => {
            const key = fileKey(f);
            const v = verdicts[verdictKey(join(f.name), f.worktree)] || verdicts[join(f.name)];
            return (
              <button key={key} type="button" className="thumb-card" aria-current={open === key ? "true" : undefined} onClick={() => setOpen(key)}>
                {f.kind === "image" && <img src={mediaUrl(root, join(f.name), f.worktree)} alt={f.name} loading="lazy" />}
                {f.kind === "video" && (
                  <video src={`${mediaUrl(root, join(f.name), f.worktree)}#t=0.1`} muted preload="metadata" aria-label={`Preview of ${f.name}`} style={{ width: "100%", aspectRatio: "3 / 4", objectFit: "cover", borderRadius: 4, background: "#0a0705" }} />
                )}
                {f.kind === "model" && <div style={{ aspectRatio: "3 / 4", display: "grid", placeItems: "center", background: "#0a0705", borderRadius: 4 }}>3D</div>}
                <span className="thumb-caption">
                  <span>{f.name}{f.worktree ? ` · ${f.worktree}` : ""}</span>
                  <br />
                  {f.kind} · {sizeText(f.size)}{f.has_record ? " · take record" : ""}
                  {v && <><br /><span className={`badge ${v.verdict === "keep" ? "badge-ok" : v.verdict === "reject" ? "badge-error" : "badge-warn"}`}>{v.verdict}{v.watched_all ? " · watched" : ""}</span></>}
                </span>
              </button>
            );
          })}
        </div>
        {listing?.truncated && <p className="muted">Showing the first 500 files; narrow the folder or filter.</p>}
        {listing && files.length === 0 && <p className="muted">Nothing here yet. Rendered takes land in temp/renders/clips/&lt;sheet&gt;/.</p>}
      </section>

      {openFile && (
        <section className="card" aria-label="Viewer">
          <h2><span>{openFile.name}</span><span className="badge">{openFile.kind}{openFile.worktree ? ` · ${openFile.worktree}` : ""}</span></h2>
          {openFile.kind === "video" && (
            <>
              <div className="row compact">
                <label className="muted">
                  Compare with{" "}
                  <select aria-label="Compare with another clip" value={compare} onChange={(e) => setCompare(e.target.value)}>
                    <option value="">(none)</option>
                    {(listing?.files || []).filter((f) => f.kind === "video" && fileKey(f) !== open).map((f) => <option key={fileKey(f)} value={fileKey(f)}>{f.worktree ? `${f.name} · ${f.worktree}` : f.name}</option>)}
                  </select>
                </label>
                {compareFile && <button type="button" className="quiet" onClick={syncPlay}>▶ Play both from the start</button>}
              </div>
              <div style={{ display: "grid", gridTemplateColumns: compareFile ? "1fr 1fr" : "1fr", gap: "0.75rem" }}>
                <ClipPlayer url={mediaUrl(root, openRel, openTree)} fps={fps} onWatched={() => setWatchedAll(true)} sync={sync} />
                {compareFile && <ClipPlayer url={mediaUrl(root, join(compareFile.name), compareFile.worktree)} fps={fps} sync={sync} />}
              </div>
            </>
          )}
          {openFile.kind === "image" && (
            <img src={mediaUrl(root, openRel, openTree)} alt={openFile.name} style={{ maxWidth: "100%", maxHeight: 640, borderRadius: 8, background: "#0a0705" }} />
          )}
          {openFile.kind === "model" && <GlbViewer url={mediaUrl(root, openRel, openTree)} />}

          {info?.record && (
            <details open>
              <summary>Take record</summary>
              <pre className="code" style={{ maxHeight: 260, overflow: "auto" }}>{JSON.stringify(info.record, null, 2)}</pre>
            </details>
          )}

          <h3>Your verdict</h3>
          <p className="muted">
            Metrics and agent pre-checks are advisory. Tick "I watched every frame" only when you did; playing to the end once ticks it for you.
          </p>
          <label className="muted" style={{ display: "inline-flex", gap: "0.3rem", alignItems: "center" }}>
            <input type="checkbox" checked={watchedAll} onChange={(e) => setWatchedAll(e.target.checked)} /> I watched every frame
          </label>
          <textarea aria-label="Verdict note" rows={3} placeholder="What you saw: identity, hands, props, loop seam, anything off" value={note} onChange={(e) => setNote(e.target.value)} style={{ width: "100%" }} />
          <div className="row compact">
            <button type="button" onClick={() => submit("keep")}>Keep</button>
            <button type="button" className="quiet" onClick={() => submit("maybe")}>Maybe</button>
            <button type="button" className="quiet" onClick={() => submit("reject")}>Reject</button>
            {saved && <span className="badge badge-ok" role="status">{saved}</span>}
          </div>
          {(verdicts[verdictKey(openRel, openTree)] || verdicts[openRel]) && (
            <p className="muted">Last verdict: {(verdicts[verdictKey(openRel, openTree)] || verdicts[openRel]).verdict}{(verdicts[verdictKey(openRel, openTree)] || verdicts[openRel]).watched_all ? ", watched every frame" : ""}{(verdicts[verdictKey(openRel, openTree)] || verdicts[openRel]).note ? ` — ${(verdicts[verdictKey(openRel, openTree)] || verdicts[openRel]).note}` : ""}</p>
          )}
        </section>
      )}
    </div>
  );
}
