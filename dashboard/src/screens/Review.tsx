import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { controlBase, getJson, postJson, MEDIA_CHANGED, WORKTREES_CHANGED } from "../api";
import { parseReviewHash } from "../deskHash";
import { GlbViewer } from "../components/GlbViewer";
import { MetaPanel } from "../components/MetaPanel";

export type Library = "packs" | "concepts" | "ui" | "clips" | "models" | "art_models" | "outfits";
type Kind = "video" | "image" | "model";
type TypeFilter = "all" | Kind;

type MediaFile = { name: string; kind: Kind; size: number; mtime: number; has_record: boolean; worktree?: string; reviewed?: boolean; seen?: boolean };
type MediaListing = { root: string; path: string; dirs: string[]; files: MediaFile[]; truncated: boolean };
type PackImage = { name: string; worktree?: string };
type PackListing = { path: string; dirs: string[]; images: Array<string | PackImage>; truncated: boolean };
type Verdict = { verdict: "keep" | "maybe" | "reject"; note: string; watched_all: boolean; ts: number; score?: number | null };
type Info = { size: number; record: Record<string, unknown> | null };
type Roots = { roots: { id: string; present: boolean }[] };
type MetaBadge = { name: string; path: string; worktree?: string; tier: string; tier_source: string; school_flag: boolean; warnings: string[]; manual_fields: string[] };

/** The outfits root lives outside the repo and is the same for every worktree. */
const SHARED_ROOTS: Library[] = ["outfits"];
const badgeKey = (rel: string, worktree?: string) => `${worktree || ""}::${rel}`;

type GridItem = {
  library: Library;
  name: string;
  kind: Kind;
  worktree?: string;
  size?: number;
  has_record?: boolean;
  reviewed?: boolean;
  seen?: boolean;
  rel?: string;
};


function kindFromName(name: string): Kind {
  const ext = name.toLowerCase().includes(".") ? name.toLowerCase().slice(name.lastIndexOf(".")) : "";
  if (ext === ".ogv" || ext === ".mp4" || ext === ".webm") return "video";
  if (ext === ".glb") return "model";
  return "image";
}

function parseLinkedPath(raw: string, fallback: Library = "concepts"): { library: Library; rel: string; name: string; dir: string } {
  let library: Library = fallback === "packs" ? "concepts" : fallback;
  let rel = raw.replace(/^\/+/, "");
  for (const root of ["concepts", "ui", "clips", "models", "art_models", "outfits"] as const) {
    if (rel === root || rel.startsWith(`${root}/`)) {
      library = root;
      rel = rel.slice(root.length).replace(/^\/+/, "");
      break;
    }
  }
  const parts = rel.split("/").filter(Boolean);
  return { library, rel: parts.join("/"), name: parts[parts.length - 1] || rel, dir: parts.slice(0, -1).join("/") };
}

const LIBRARY_LABEL: Record<Library, string> = {
  packs: "Packs (game/build/art_samples)",
  concepts: "Stills (game/art/concepts)",
  ui: "UI assets (game/art/ui)",
  clips: "Clips (temp/renders/clips)",
  models: "3D models (temp/renders/models)",
  art_models: "3D art models (game/art/models)",
  outfits: "Outfit batches (outfit-mining, outside the repo)",
};

const LIBRARIES: Library[] = ["packs", "concepts", "ui", "clips", "models", "art_models", "outfits"];

const TYPE_TABS: { id: TypeFilter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "image", label: "Images" },
  { id: "video", label: "Clips" },
  { id: "model", label: "Models" },
];

const THUMB_MIN = 60;
const THUMB_MAX = 700;
const THUMB_PRESETS = [
  { label: "Compact", px: 130 },
  { label: "Medium", px: 185 },
  { label: "Large", px: 260 },
] as const;
const ZOOM_MIN = 0.1;
const ZOOM_MAX = 4;
const SPEEDS = [0.1, 0.25, 0.5, 1, 2] as const;

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

function loadThumb(): number {
  try {
    const v = Number(window.localStorage.getItem("gallery.thumbPx"));
    return v >= THUMB_MIN && v <= THUMB_MAX ? v : 185;
  } catch {
    return 185;
  }
}

export function imageUrl(rel: string, version = 0, worktree?: string): string {
  const bust = version ? `&v=${version}` : "";
  const tree = worktree ? `&worktree=${encodeURIComponent(worktree)}` : "";
  return `${controlBase()}/gallery/image?path=${encodeURIComponent(rel)}${tree}${bust}`;
}

export const mediaUrl = (root: string, rel: string, worktree?: string) => {
  const tree = worktree ? `&worktree=${encodeURIComponent(worktree)}` : "";
  return `${controlBase()}/media/file?root=${encodeURIComponent(root)}&path=${encodeURIComponent(rel)}${tree}`;
};

function asImages(images: Array<string | PackImage> | undefined): PackImage[] {
  return (images || []).map((item) => (typeof item === "string" ? { name: item } : item));
}

function extractSeed(name: string): string | null {
  const match = name.match(/seed[_-]?(\d+)/i);
  return match ? match[1] : null;
}

const itemKey = (item: { library: Library; name: string; worktree?: string }) =>
  item.worktree ? `${item.library}::${item.worktree}::${item.name}` : `${item.library}::${item.name}`;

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

function defaultLibraryForType(kind: TypeFilter, current: Library): Library {
  if (kind === "video") return "clips";
  if (kind === "model") return current === "art_models" ? "art_models" : "models";
  if (kind === "image" && (current === "clips" || current === "models" || current === "art_models")) return "packs";
  return current;
}

function pauseVideo(video: HTMLVideoElement) {
  try {
    video.pause();
  } catch {
    /* jsdom and other environments without a media backend */
  }
}

/** Next time after a shared frame step. Both players use the same delta so they stay aligned. */
export function nextSharedTime(current: number, deltaFrames: number, fps: number, duration: number): number {
  const span = Number.isFinite(duration) && duration > 0 ? duration : 0;
  const step = fps > 0 ? deltaFrames / fps : 0;
  const next = (Number.isFinite(current) ? current : 0) + step;
  return Math.max(0, Math.min(span, next));
}

/** One clip with frame stepping, slow motion and a loop switch. The owner's eye pass is the gate. */
function ClipPlayer({
  url,
  fps,
  onWatched,
  sync,
}: {
  url: string;
  fps: number;
  onWatched?: () => void;
  sync?: React.MutableRefObject<HTMLVideoElement[]>;
}) {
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
    const self = ref.current;
    const peers = sync && sync.current.length > 0 ? sync.current : self ? [self] : [];
    for (const video of peers) {
      pauseVideo(video);
      video.currentTime = nextSharedTime(video.currentTime, delta, fps, video.duration);
    }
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
        <button type="button" className="quiet" onClick={() => frame(-1)} title="One frame back (,)">
          ⏮ frame
        </button>
        <button type="button" className="quiet" onClick={() => frame(1)} title="One frame forward (.)">
          frame ⏭
        </button>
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

export function Review({ initialLibrary = "packs" }: { initialLibrary?: Library } = {}) {
  const [roots, setRoots] = useState<Roots["roots"]>([]);
  const [library, setLibrary] = useState<Library>(initialLibrary);
  const [dir, setDir] = useState("");
  const [packListing, setPackListing] = useState<PackListing | null>(null);
  const [mediaListing, setMediaListing] = useState<MediaListing | null>(null);
  const [verdicts, setVerdicts] = useState<Record<string, Verdict>>({});
  const [typeFilter, setTypeFilter] = useState<TypeFilter>("all");
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState("");
  const [compare, setCompare] = useState("");
  const [info, setInfo] = useState<Info | null>(null);
  const [note, setNote] = useState("");
  const [watchedAll, setWatchedAll] = useState(false);
  const [score, setScore] = useState<number | null>(null);
  const [compareNote, setCompareNote] = useState("");
  const [compareWatched, setCompareWatched] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState("");
  const [notice, setNotice] = useState("");
  const [menu, setMenu] = useState<{ x: number; y: number; dirRel: string; label: string; root?: string } | null>(null);
  const [tick, setTick] = useState(0);
  const [loading, setLoading] = useState(false);
  const [zoom, setZoom] = useState<number | null>(null);
  const [natural, setNatural] = useState(0);
  const [thumbPx, setThumbPx] = useState<number>(loadThumb);
  const [unreviewedOnly, setUnreviewedOnly] = useState(false);
  const [includeSub, setIncludeSub] = useState(false);
  const [linkedPaths, setLinkedPaths] = useState<string[]>([]);
  const [linkedWorktrees, setLinkedWorktrees] = useState<string[]>([]);
  const [unreviewed, setUnreviewed] = useState<{ total: number; by_root: Record<string, number> }>({ total: 0, by_root: {} });
  const [seenKeys, setSeenKeys] = useState<Set<string>>(() => new Set());
  const [metaBadges, setMetaBadges] = useState<Record<string, MetaBadge>>({});
  const markingSeen = useRef<Set<string>>(new Set());
  const sync = useRef<HTMLVideoElement[]>([]);
  const viewerRef = useRef<HTMLDivElement | null>(null);
  const gridRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    getJson<Roots>("/media")
      .then((r) => setRoots(Array.isArray(r.roots) ? r.roots : []))
      .catch(() => setRoots([]));
  }, [tick]);

  useEffect(() => {
    const onChange = () => setTick((n) => n + 1);
    window.addEventListener(WORKTREES_CHANGED, onChange);
    window.addEventListener(MEDIA_CHANGED, onChange);
    return () => {
      window.removeEventListener(WORKTREES_CHANGED, onChange);
      window.removeEventListener(MEDIA_CHANGED, onChange);
    };
  }, []);

  useEffect(() => {
    const apply = () => {
      const parsed = parseReviewHash();
      if (parsed.library && LIBRARIES.includes(parsed.library as Library)) {
        setLibrary(parsed.library as Library);
      }
      if (parsed.type) setTypeFilter(parsed.type);
      setUnreviewedOnly(parsed.unreviewedOnly);
      setLinkedWorktrees(parsed.worktrees);
      setLinkedPaths(parsed.paths);
      if (parsed.dir !== null && !parsed.paths.length) {
        setDir(parsed.dir);
        setOpen("");
        setCompare("");
      }
      if (parsed.paths.length) {
        const rows = parsed.paths.map((path) => parseLinkedPath(path, (parsed.library as Library) || "concepts"));
        const libs = new Set(rows.map((row) => row.library));
        if (libs.size === 1) setLibrary([...libs][0]);
        const dirs = new Set(rows.map((row) => row.dir));
        if (dirs.size === 1) setDir([...dirs][0]);
        setOpen("");
        setCompare("");
      }
      if (parsed.paths.length || parsed.worktrees.length || parsed.library || parsed.type || parsed.unreviewedOnly || parsed.dir !== null) {
        setTick((n) => n + 1);
      }
    };
    apply();
    window.addEventListener("hashchange", apply);
    return () => window.removeEventListener("hashchange", apply);
  }, []);

  useEffect(() => {
    getJson<{ total: number; by_root: Record<string, number> }>("/media/unreviewed")
      .then((body) => setUnreviewed({ total: body.total || 0, by_root: body.by_root || {} }))
      .catch(() => setUnreviewed({ total: 0, by_root: {} }));
  }, [tick]);

  useEffect(() => {
    setError("");
    setLoading(true);
    if (library === "packs") {
      setMediaListing(null);
      setVerdicts({});
      getJson<PackListing>(`/gallery?dir=${encodeURIComponent(dir)}`)
        .then(setPackListing)
        .catch((reason: unknown) => {
          setPackListing(null);
          setError(reason instanceof Error ? reason.message : "gallery failed");
        })
        .finally(() => setLoading(false));
      return;
    }
    setPackListing(null);
    const trees = SHARED_ROOTS.includes(library) ? [] : linkedWorktrees;
    const listUrls = trees.length
      ? trees.map((tree) => `/media/list?root=${encodeURIComponent(library)}&dir=${encodeURIComponent(dir)}&worktree=${encodeURIComponent(tree)}`)
      : [`/media/list?root=${encodeURIComponent(library)}&dir=${encodeURIComponent(dir)}`];
    const verdictUrls = trees.length
      ? trees.map((tree) => `/media/verdicts?root=${encodeURIComponent(library)}&dir=${encodeURIComponent(dir)}&worktree=${encodeURIComponent(tree)}`)
      : [`/media/verdicts?root=${encodeURIComponent(library)}&dir=${encodeURIComponent(dir)}`];
    // Images usually live a level or two down. Show them straight away when this folder has no
    // files of its own (or when "Include subfolders" is on), walking at most 4 levels and 500 files.
    const expandListing = async (listing: MediaListing, baseUrl: string): Promise<void> => {
      const own = (listing.files || []).length;
      const subs = listing.dirs || [];
      if (!(includeSub || (own === 0 && subs.length > 0)) || !subs.length) {
        setMediaListing(listing);
        return;
      }
      const files: MediaFile[] = [...(listing.files || [])];
      let truncated = Boolean(listing.truncated);
      const queue: { rel: string; depth: number }[] = subs.map((name) => ({ rel: name, depth: 1 }));
      while (queue.length && files.length < 500) {
        const next = queue.shift()!;
        try {
          const sep = baseUrl.includes("&dir=") ? "" : "";
          const url = baseUrl.replace(/dir=[^&]*/, `dir=${encodeURIComponent(dir ? `${dir}/${next.rel}` : next.rel)}`) + sep;
          const sub = await getJson<MediaListing>(url);
          for (const file of sub.files || []) files.push({ ...file, name: `${next.rel}/${file.name}` });
          if (next.depth < 4) for (const name of sub.dirs || []) queue.push({ rel: `${next.rel}/${name}`, depth: next.depth + 1 });
          truncated = truncated || Boolean(sub.truncated);
        } catch {
          /* a folder that cannot be listed is skipped */
        }
      }
      if (files.length >= 500) truncated = true;
      setMediaListing({ ...listing, files: files.slice(0, 500), truncated });
    };
    Promise.all(listUrls.map((url) => getJson<MediaListing>(url)))
      .then((rows) => {
        if (rows.length === 1) {
          return expandListing(rows[0], listUrls[0]);
        }
        const dirs: string[] = [];
        const seen = new Set<string>();
        const files: MediaFile[] = [];
        let truncated = false;
        for (const one of rows) {
          for (const name of one.dirs || []) {
            if (!seen.has(name)) {
              seen.add(name);
              dirs.push(name);
            }
          }
          files.push(...(one.files || []));
          truncated = truncated || Boolean(one.truncated);
        }
        return expandListing({ root: library, path: dir, dirs, files, truncated }, listUrls[0]);
      })
      .catch((reason: unknown) => {
        setMediaListing(null);
        setError(reason instanceof Error ? reason.message : "media list failed");
      })
      .finally(() => setLoading(false));
    Promise.all(verdictUrls.map((url) => getJson<{ verdicts: unknown }>(url)))
      .then((rows) => {
        const merged: Record<string, Verdict> = {};
        for (const row of rows) Object.assign(merged, indexVerdicts(row));
        setVerdicts(merged);
      })
      .catch(() => setVerdicts({}));
    const badgeUrls = trees.length
      ? trees.map((tree) => `/media/meta/list?root=${encodeURIComponent(library)}&dir=${encodeURIComponent(dir)}&worktree=${encodeURIComponent(tree)}`)
      : [`/media/meta/list?root=${encodeURIComponent(library)}&dir=${encodeURIComponent(dir)}`];
    Promise.all(badgeUrls.map((url) => getJson<{ files?: MetaBadge[] }>(url).catch(() => ({ files: [] as MetaBadge[] }))))
      .then((rows) => {
        const merged: Record<string, MetaBadge> = {};
        for (const row of rows) {
          for (const badge of Array.isArray(row?.files) ? row.files : []) {
            if (badge && badge.path) merged[badgeKey(badge.path, badge.worktree)] = badge;
          }
        }
        setMetaBadges(merged);
      })
      .catch(() => setMetaBadges({}));
  }, [library, dir, tick, linkedWorktrees, includeSub]);

  const join = useCallback((name: string) => (dir ? `${dir}/${name}` : name), [dir]);

  const dirs = library === "packs" ? packListing?.dirs || [] : mediaListing?.dirs || [];
  const truncated = library === "packs" ? Boolean(packListing?.truncated) : Boolean(mediaListing?.truncated);

  const linkedParsed = useMemo(
    () => linkedPaths.map((path) => parseLinkedPath(path, library === "packs" ? "concepts" : library)),
    [linkedPaths, library]
  );

  const items = useMemo<GridItem[]>(() => {
    let rows: GridItem[] = [];
    if (library === "packs") {
      rows = asImages(packListing?.images).map((image) => ({
        library: "packs" as const,
        name: image.name,
        kind: "image" as const,
        worktree: image.worktree,
        reviewed: true,
        rel: dir ? `${dir}/${image.name}` : image.name,
      }));
    } else {
      rows = (mediaListing?.files || []).map((file) => ({
        library,
        name: file.name,
        kind: file.kind,
        worktree: file.worktree,
        size: file.size,
        has_record: file.has_record,
        reviewed: file.reviewed,
        seen: file.seen,
        rel: dir ? `${dir}/${file.name}` : file.name,
      }));
    }
    if (linkedParsed.length) {
      const have = new Set(rows.map((row) => `${row.library}::${row.worktree || ""}::${row.rel || row.name}`));
      for (const item of linkedParsed) {
        const trees = linkedWorktrees.length && !SHARED_ROOTS.includes(item.library) ? linkedWorktrees : [undefined];
        for (const tree of trees) {
          const key = `${item.library}::${tree || ""}::${item.rel}`;
          if (have.has(key)) continue;
          have.add(key);
          rows.push({
            library: item.library,
            name: item.name,
            kind: kindFromName(item.name),
            worktree: tree,
            rel: item.rel,
            reviewed: false,
          });
        }
      }
    }
    return rows;
  }, [library, packListing, mediaListing, dir, linkedParsed, linkedWorktrees]);

  const itemRel = (item: GridItem) => item.rel || (dir ? `${dir}/${item.name}` : item.name);

  const isReviewed = (item: GridItem) => {
    if (item.library === "packs") return true;
    if (item.reviewed) return true;
    const rel = itemRel(item);
    return Boolean(verdicts[verdictKey(rel, item.worktree)] || verdicts[rel]);
  };

  const seenKeyOf = (item: GridItem) => `${item.library}::${item.worktree || ""}::${itemRel(item)}`;

  const badgeOf = (item: GridItem): MetaBadge | undefined =>
    item.library === "packs" ? undefined : metaBadges[badgeKey(itemRel(item), item.worktree)] || metaBadges[badgeKey(itemRel(item))];

  const metaMarks = (badge: MetaBadge | undefined) =>
    badge ? (
      <>
        {badge.tier === "T2" && (
          <span className="badge badge-error" title={badge.tier_source === "manual" ? "T2 (your tier)" : "T2 (automatic tier)"}>
            ⚠ T2
          </span>
        )}
        {badge.tier && badge.tier !== "T2" && <span className="badge">{badge.tier}</span>}
        {badge.school_flag && (
          <span className="badge badge-warn" title="School-uniform flag (a warning, not a veto)">
            ⚠ school flag
          </span>
        )}
        {badge.manual_fields.length > 0 && (
          <span className="badge badge-accent" title={`Your values: ${badge.manual_fields.join(", ")}`}>
            tagged
          </span>
        )}
      </>
    ) : null;

  const isSeen = (item: GridItem) => Boolean(item.seen) || seenKeys.has(seenKeyOf(item));

  const isNew = (item: GridItem) => item.library !== "packs" && !isReviewed(item) && !isSeen(item);

  const isLinkedItem = (item: GridItem) => {
    if (!linkedParsed.length) return false;
    const rel = itemRel(item);
    return linkedParsed.some((row) => row.rel === rel || row.name === item.name);
  };

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return items.filter((item) => {
      if (typeFilter !== "all" && item.kind !== typeFilter) return false;
      if (q && !item.name.toLowerCase().includes(q)) return false;
      if (unreviewedOnly && (item.library === "packs" || isReviewed(item) || isSeen(item))) return false;
      if (linkedParsed.length && !isLinkedItem(item)) return false;
      return true;
    });
  }, [items, typeFilter, query, unreviewedOnly, linkedParsed, verdicts, dir, seenKeys]);

  const openItem = useMemo(
    () => filtered.find((item) => itemKey(item) === open) || items.find((item) => itemKey(item) === open) || null,
    [filtered, items, open]
  );

  useEffect(() => {
    if (!openItem || openItem.library === "packs") return;
    if (isReviewed(openItem) || isSeen(openItem)) return;
    const key = seenKeyOf(openItem);
    if (markingSeen.current.has(key)) return;
    markingSeen.current.add(key);
    const rel = itemRel(openItem);
    const root = openItem.library;
    const tree = openItem.worktree || "";
    setSeenKeys((current) => {
      if (current.has(key)) return current;
      const next = new Set(current);
      next.add(key);
      return next;
    });
    setUnreviewed((current) => {
      const by_root = { ...current.by_root };
      if ((by_root[root] || 0) > 0) by_root[root] = by_root[root] - 1;
      return { total: Math.max(0, (current.total || 0) - 1), by_root };
    });
    void postJson("/media/seen", { root, path: rel, worktree: tree })
      .then(() => window.dispatchEvent(new Event(MEDIA_CHANGED)))
      .catch(() => undefined);
  }, [openItem]);
  const openRel = openItem ? itemRel(openItem) : "";
  const openTree = openItem?.worktree;
  const index = openItem ? filtered.findIndex((item) => itemKey(item) === open) : -1;
  const isMedia = Boolean(openItem && openItem.library !== "packs");

  useEffect(() => {
    setInfo(null);
    setSaved("");
    setWatchedAll(false);
    setScore(null);
    setZoom(null);
    setNatural(0);
    const prior = openRel && isMedia ? verdicts[verdictKey(openRel, openTree)] || verdicts[openRel] : undefined;
    setNote(prior?.note || "");
    if (!openRel || !openItem || openItem.library === "packs") return;
    const tree = openTree ? `&worktree=${encodeURIComponent(openTree)}` : "";
    getJson<Info>(`/media/info?root=${encodeURIComponent(openItem.library)}&path=${encodeURIComponent(openRel)}${tree}`)
      .then(setInfo)
      .catch(() => setInfo(null));
  }, [openRel, openTree, openItem?.library, isMedia]);

  const changeLibrary = (next: Library) => {
    if (next === library) return;
    setLibrary(next);
    setDir("");
    setOpen("");
    setCompare("");
    setQuery("");
  };

  const applyType = (next: TypeFilter) => {
    setTypeFilter(next);
    setOpen("");
    setCompare("");
    const dest = defaultLibraryForType(next, library);
    if (dest !== library) {
      setLibrary(dest);
      setDir("");
    }
  };

  const up = () => {
    setOpen("");
    setCompare("");
    setDir(dir.split("/").slice(0, -1).join("/"));
  };

  const openFolderMenu = (event: React.MouseEvent, dirRel: string, label: string, root?: string) => {
    if ((root ?? library) === "packs") return;
    event.preventDefault();
    event.stopPropagation();
    setMenu({ x: Math.min(event.clientX, window.innerWidth - 280), y: Math.min(event.clientY, window.innerHeight - 110), dirRel, label, root });
  };

  const markFolderRead = async (dirRel: string, recursive: boolean, root: string = library) => {
    setMenu(null);
    setError("");
    setNotice("");
    try {
      const out = await postJson<{ files: number; marked: number; folders: number }>("/media/seen/dir", {
        root,
        dir: dirRel,
        recursive,
        worktree: linkedWorktrees.length === 1 ? linkedWorktrees[0] : undefined,
      });
      setNotice(`Marked ${out.marked} new of ${out.files} files as read${recursive ? ` in ${out.folders} folder${out.folders === 1 ? "" : "s"}` : ""}`);
      window.dispatchEvent(new Event(MEDIA_CHANGED));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "could not mark the folder as read");
    }
  };

  useEffect(() => {
    setNotice("");
  }, [dir, library]);

  useEffect(() => {
    if (!menu) return;
    const close = () => setMenu(null);
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") close();
    };
    window.addEventListener("click", close);
    window.addEventListener("scroll", close, true);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("click", close);
      window.removeEventListener("scroll", close, true);
      window.removeEventListener("keydown", onKey);
    };
  }, [menu]);

  const segments = useMemo(() => (dir ? dir.split("/").filter(Boolean) : []), [dir]);

  const submit = async (verdict: Verdict["verdict"]) => {
    if (!openRel || !openItem || openItem.library === "packs") return;
    setError("");
    try {
      await postJson("/media/verdict", {
        root: openItem.library,
        path: openRel,
        verdict,
        note,
        watched_all: watchedAll,
        worktree: openTree,
        ...(score !== null ? { score } : {}),
      });
      setSaved(`Saved: ${verdict}`);
      window.dispatchEvent(new Event(MEDIA_CHANGED));
      setTick((t) => t + 1);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "could not save the verdict");
    }
  };

  const submitCompare = async (verdict: Verdict["verdict"]) => {
    if (!compareFile || compareFile.library === "packs") return;
    const rel = itemRel(compareFile);
    setError("");
    try {
      await postJson("/media/verdict", {
        root: compareFile.library,
        path: rel,
        verdict,
        note: compareNote,
        watched_all: compareWatched,
        worktree: compareFile.worktree,
      });
      setSaved(`Saved: ${verdict}`);
      window.dispatchEvent(new Event(MEDIA_CHANGED));
      setTick((t) => t + 1);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "could not save the verdict");
    }
  };

  const fps = frameRate(info?.record ?? null);
  const compareFile = compare ? filtered.find((item) => itemKey(item) === compare && item.kind === "video") : undefined;
  const syncPlay = () =>
    sync.current.forEach((v) => {
      v.currentTime = 0;
      if (typeof v.play === "function") void v.play();
    });
  const pauseBoth = () => sync.current.forEach((v) => pauseVideo(v));
  const stepBoth = (delta: number) => {
    for (const video of sync.current) {
      pauseVideo(video);
      video.currentTime = nextSharedTime(video.currentTime, delta, fps, video.duration);
    }
  };

  useEffect(() => {
    if (!compareFile) {
      setCompareNote("");
      setCompareWatched(false);
      return;
    }
    const rel = itemRel(compareFile);
    const prior = verdicts[verdictKey(rel, compareFile.worktree)] || verdicts[rel];
    setCompareNote(prior?.note || "");
    setCompareWatched(Boolean(prior?.watched_all));
  }, [compare, compareFile, verdicts]);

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

  const step = (delta: number) => {
    if (filtered.length === 0) return;
    const base = index >= 0 ? index : 0;
    setOpen(itemKey(filtered[(base + delta + filtered.length) % filtered.length]));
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

  const previewUrl = (item: GridItem, version = 0) => {
    const rel = itemRel(item);
    if (item.library === "packs") return imageUrl(rel, version, item.worktree);
    return mediaUrl(item.library, rel, item.worktree);
  };

  const folderCount = dirs.length;
  const allCount = items.length;
  const presentOf = (id: string) => (Array.isArray(roots) ? roots : []).find((r) => r.id === id)?.present;

  return (
    <div className="grid">
      <section className="card">
        <h2>
          <span>Review</span>
          <span className="badge">
            {folderCount} folders · {typeFilter === "all" ? allCount : filtered.length} items
          </span>
        </h2>
        <p className="muted">
          One place to review generated stills (art-sample packs and concepts), clips, and 3D models. Packs are a
          read-only browser of <code>game/build/art_samples</code>. Clips, concept stills, and models stay read-only;
          your verdict is a note in your local data folder. The desk never decides for you. Use Blind pairs when you want
          to judge a still without seeing which variant made it.
        </p>

        <div className="row compact" role="tablist" aria-label="Asset type">
          {TYPE_TABS.map((tab) => {
            const count =
              tab.id === "all"
                ? unreviewed.total
                : tab.id === "image"
                  ? (unreviewed.by_root.concepts || 0) + (unreviewed.by_root.ui || 0) + (unreviewed.by_root.outfits || 0)
                  : tab.id === "video"
                    ? unreviewed.by_root.clips || 0
                    : (unreviewed.by_root.models || 0) + (unreviewed.by_root.art_models || 0);
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                className="quiet"
                aria-current={typeFilter === tab.id ? "true" : undefined}
                onClick={() => applyType(tab.id)}
              >
                {tab.label}
                {count > 0 && <span className="badge badge-new">{count}</span>}
              </button>
            );
          })}
        </div>

        <div className="row compact" role="tablist" aria-label="Library">
          {LIBRARIES.map((id) => (
            <button
              key={id}
              type="button"
              role="tab"
              className="quiet"
              aria-current={library === id ? "true" : undefined}
              title={id === "packs" ? undefined : "Right-click for Mark all as read"}
              onContextMenu={(event) => openFolderMenu(event, "", `${LIBRARY_LABEL[id]} (whole library)`, id)}
              onClick={() => changeLibrary(id)}
            >
              {LIBRARY_LABEL[id]}
              {id !== "packs" && presentOf(id) === false ? " (missing)" : ""}
              {id !== "packs" && (unreviewed.by_root[id] || 0) > 0 && (
                <span className="badge badge-new">{unreviewed.by_root[id]}</span>
              )}
            </button>
          ))}
        </div>

        <div className="row compact">
          <label className="muted" style={{ display: "inline-flex", gap: "0.35rem", alignItems: "center" }}>
            <input
              type="checkbox"
              checked={unreviewedOnly}
              onChange={(event) => setUnreviewedOnly(event.target.checked)}
            />
            Unreviewed only
          </label>
          <label className="muted" style={{ display: "inline-flex", gap: "0.35rem", alignItems: "center" }}>
            <input type="checkbox" checked={includeSub} onChange={(event) => setIncludeSub(event.target.checked)} />
            Include subfolders
          </label>
          {unreviewed.total > 0 && (
            <span className="badge badge-new" aria-label={`${unreviewed.total} unreviewed media items`}>
              {unreviewed.total} unreviewed
            </span>
          )}
        </div>
        {(linkedPaths.length > 0 || linkedWorktrees.length > 0) && (
          <p className="ok" role="status">
            Showing {linkedPaths.length ? `${linkedPaths.length} linked item${linkedPaths.length === 1 ? "" : "s"}` : "a worktree filter"}
            {linkedWorktrees.length ? ` from ${linkedWorktrees.join(", ")}` : ""}.{" "}
            <button
              type="button"
              className="quiet sm"
              onClick={() => {
                setLinkedPaths([]);
                setLinkedWorktrees([]);
                setUnreviewedOnly(false);
              }}
            >
              Clear task filter
            </button>
          </p>
        )}

        <div className="breadcrumbs" aria-label="Folder path">
          <button
            type="button"
            className="quiet"
            aria-current={segments.length === 0 ? "true" : undefined}
            onContextMenu={(event) => openFolderMenu(event, "", "/root")}
            onClick={() => {
              setOpen("");
              setCompare("");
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
                  onContextMenu={(event) => openFolderMenu(event, pathToHere, seg)}
                  onClick={() => {
                    setOpen("");
                    setCompare("");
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
              setCompare("");
              setDir("");
            }}
          >
            Top
          </button>
          <button
            type="button"
            className="quiet sm"
            disabled={loading}
            title="Re-read this folder from disk to pick up new files"
            onClick={() => setTick((n) => n + 1)}
          >
            {loading ? "Reloading…" : "↻ Reload"}
          </button>
        </div>

        {dirs.length > 0 && (
          <>
            <h3>Subfolders</h3>
            <div className="row compact">
              {dirs.map((name) => (
                <button
                  key={name}
                  type="button"
                  className="quiet sm"
                  title="Right-click for Mark all as read"
                  onContextMenu={(event) => openFolderMenu(event, join(name), `${name}/`)}
                  onClick={() => {
                    setOpen("");
                    setCompare("");
                    setDir(join(name));
                  }}
                >
                  {name}/
                </button>
              ))}
            </div>
          </>
        )}

        <p className={error ? "error" : "ok"} role={error ? "alert" : undefined}>
          {error ||
            notice ||
            (library === "packs"
              ? packListing
                ? `${folderCount} folders, ${allCount} images${truncated ? " (list truncated)" : ""}`
                : "loading"
              : mediaListing
                ? `${folderCount} folders, ${allCount} files${truncated ? " (list truncated)" : ""}`
                : "loading")}
        </p>
      </section>

      {openItem && (
        <section className="card grid-wide" aria-label="Viewer">
          <h2>
            <span>{openItem.name}</span>
            <span className="badge badge-accent">
              {index >= 0 ? `${index + 1} of ${filtered.length}` : openItem.name}
              {extractSeed(openItem.name) ? ` · seed ${extractSeed(openItem.name)}` : ""}
              {openItem.worktree ? ` · ${openItem.worktree}` : ""}
              {` · ${openItem.kind}`}
            </span>
          </h2>
          {badgeOf(openItem) && (
            <div className="row compact" aria-label="Warnings" style={{ marginTop: 0 }}>
              {metaMarks(badgeOf(openItem))}
            </div>
          )}

          {openItem.kind === "image" && (
            <>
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
                style={{
                  overflow: "auto",
                  maxWidth: "100%",
                  maxHeight: "80vh",
                  textAlign: "center",
                  background: "#090605",
                  padding: "0.5rem",
                  borderRadius: "6px",
                }}
              >
                <img
                  src={previewUrl(openItem, tick)}
                  alt={openItem.name}
                  onLoad={(event) => setNatural(event.currentTarget.naturalWidth)}
                  style={
                    zoom === null || !natural
                      ? { width: "100%", maxWidth: 920, height: "auto" }
                      : { width: natural * zoom, maxWidth: "none", height: "auto" }
                  }
                />
              </div>
            </>
          )}

          {openItem.kind === "video" && (
            <>
              <div className="row compact">
                <label className="muted">
                  Compare with{" "}
                  <select aria-label="Compare with another clip" value={compare} onChange={(e) => setCompare(e.target.value)}>
                    <option value="">(none)</option>
                    {filtered
                      .filter((item) => item.kind === "video" && itemKey(item) !== open)
                      .map((item) => (
                        <option key={itemKey(item)} value={itemKey(item)}>
                          {item.worktree ? `${item.name} · ${item.worktree}` : item.name}
                        </option>
                      ))}
                  </select>
                </label>
                {compareFile && (
                  <>
                    <button type="button" className="quiet" onClick={syncPlay}>
                      Play both
                    </button>
                    <button type="button" className="quiet" onClick={pauseBoth}>
                      Pause both
                    </button>
                    <button type="button" className="quiet" onClick={() => stepBoth(-1)}>
                      Step both back
                    </button>
                    <button type="button" className="quiet" onClick={() => stepBoth(1)}>
                      Step both forward
                    </button>
                  </>
                )}
                <button type="button" className="quiet sm" onClick={() => setOpen("")}>
                  Close
                </button>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: compareFile ? "1fr 1fr" : "1fr", gap: "0.75rem" }}>
                <ClipPlayer url={previewUrl(openItem)} fps={fps} onWatched={() => setWatchedAll(true)} sync={sync} />
                {compareFile && <ClipPlayer url={previewUrl(compareFile)} fps={fps} sync={sync} />}
              </div>
            </>
          )}

          {openItem.kind === "model" && (
            <>
              <div className="row compact">
                <button type="button" className="quiet sm" onClick={() => setOpen("")}>
                  Close
                </button>
              </div>
              <GlbViewer url={previewUrl(openItem)} />
            </>
          )}

          {info?.record && (
            <details open>
              <summary>Take record</summary>
              <pre className="code" style={{ maxHeight: 260, overflow: "auto" }}>
                {JSON.stringify(info.record, null, 2)}
              </pre>
            </details>
          )}

          {isMedia && (
            <>
              <h3>Your verdict</h3>
              <p className="muted">
                Metrics and agent pre-checks are advisory. Tick &quot;I watched every frame&quot; only when you did; playing
                to the end once ticks it for you.
              </p>
              <label className="muted" style={{ display: "inline-flex", gap: "0.3rem", alignItems: "center" }}>
                <input type="checkbox" checked={watchedAll} onChange={(e) => setWatchedAll(e.target.checked)} /> I watched
                every frame
              </label>
              <textarea
                aria-label="Verdict note"
                rows={3}
                placeholder="What you saw: identity, hands, props, loop seam, anything off"
                value={note}
                onChange={(e) => setNote(e.target.value)}
                style={{ width: "100%" }}
              />
              <div className="row compact" role="group" aria-label="Coherence score">
                <span className="muted">Score (optional, 0 unusable to 4 excellent)</span>
                {[0, 1, 2, 3, 4].map((n) => (
                  <button
                    key={n}
                    type="button"
                    className={score === n ? undefined : "quiet"}
                    aria-label={`Score ${n}`}
                    aria-pressed={score === n}
                    onClick={() => setScore(score === n ? null : n)}
                  >
                    {n}
                  </button>
                ))}
              </div>
              <div className="row compact">
                <button type="button" onClick={() => submit("keep")}>
                  Keep
                </button>
                <button type="button" className="quiet" onClick={() => submit("maybe")}>
                  Maybe
                </button>
                <button type="button" className="quiet" onClick={() => submit("reject")}>
                  Reject
                </button>
                {saved && (
                  <span className="badge badge-ok" role="status">
                    {saved}
                  </span>
                )}
              </div>
              {(verdicts[verdictKey(openRel, openTree)] || verdicts[openRel]) && (
                <p className="muted">
                  Last verdict: {(verdicts[verdictKey(openRel, openTree)] || verdicts[openRel]).verdict}
                  {(verdicts[verdictKey(openRel, openTree)] || verdicts[openRel]).watched_all ? ", watched every frame" : ""}
                  {typeof (verdicts[verdictKey(openRel, openTree)] || verdicts[openRel]).score === "number"
                    ? `, score ${(verdicts[verdictKey(openRel, openTree)] || verdicts[openRel]).score}/4`
                    : ""}
                  {(verdicts[verdictKey(openRel, openTree)] || verdicts[openRel]).note
                    ? ` — ${(verdicts[verdictKey(openRel, openTree)] || verdicts[openRel]).note}`
                    : ""}
                </p>
              )}
              {openItem.kind === "image" && (
                <MetaPanel
                  key={itemKey(openItem)}
                  root={openItem.library}
                  path={openRel}
                  worktree={SHARED_ROOTS.includes(openItem.library) ? undefined : openTree}
                  onSaved={() => setTick((t) => t + 1)}
                />
              )}
              {compareFile && compareFile.library !== "packs" && (
                <>
                  <h3>Verdict · {compareFile.name}</h3>
                  <label className="muted" style={{ display: "inline-flex", gap: "0.3rem", alignItems: "center" }}>
                    <input
                      type="checkbox"
                      aria-label={`I watched every frame of ${compareFile.name}`}
                      checked={compareWatched}
                      onChange={(e) => setCompareWatched(e.target.checked)}
                    />{" "}
                    I watched every frame of {compareFile.name}
                  </label>
                  <textarea
                    aria-label={`Verdict note for ${compareFile.name}`}
                    rows={3}
                    placeholder="What you saw on this take"
                    value={compareNote}
                    onChange={(e) => setCompareNote(e.target.value)}
                    style={{ width: "100%" }}
                  />
                  <div className="row compact">
                    <button type="button" aria-label={`Keep ${compareFile.name}`} onClick={() => submitCompare("keep")}>
                      Keep
                    </button>
                    <button type="button" className="quiet" aria-label={`Maybe ${compareFile.name}`} onClick={() => submitCompare("maybe")}>
                      Maybe
                    </button>
                    <button type="button" className="quiet" aria-label={`Reject ${compareFile.name}`} onClick={() => submitCompare("reject")}>
                      Reject
                    </button>
                  </div>
                </>
              )}
            </>
          )}
        </section>
      )}

      <section className="card grid-wide">
        <div className="toolbar">
          <div style={{ flex: "1 1 240px", maxWidth: 420 }}>
            <input
              type="search"
              aria-label="Filter by name"
              placeholder="Filter by filename, variant, or seed…"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </div>
          <div className="row compact" style={{ marginTop: 0 }}>
            <span className="muted" style={{ fontSize: "0.82rem" }}>
              Showing {filtered.length} of {allCount}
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

        {filtered.length === 0 && (
          <p className="muted">
            {unreviewedOnly && library === "packs"
              ? "Pack stills are view-only and are not part of the unreviewed queue."
              : allCount === 0
                ? library === "clips"
                  ? "Nothing here yet. Rendered takes land in temp/renders/clips/<sheet>/."
                  : "No items in this folder. Pick a subfolder or another library above."
                : "No items match your filter."}
          </p>
        )}

        {menu && (
          <div className="ctx-menu" role="menu" style={{ left: menu.x, top: menu.y }} onClick={(event) => event.stopPropagation()} onContextMenu={(event) => event.preventDefault()}>
            <div className="ctx-title">{menu.label}</div>
            <button type="button" role="menuitem" onClick={() => void markFolderRead(menu.dirRel, true, menu.root)}>
              Mark all as read (with subfolders)
            </button>
            <button type="button" role="menuitem" onClick={() => void markFolderRead(menu.dirRel, false, menu.root)}>
              Mark only this folder as read
            </button>
          </div>
        )}

        <div className="thumb-grid" ref={gridRef} onContextMenu={(event) => openFolderMenu(event, dir, dir ? `${dir}/` : "/root")} style={{ "--thumb-size": `${thumbPx}px`, marginTop: "0.75rem" } as React.CSSProperties}>
          {filtered.map((item) => {
            const key = itemKey(item);
            const seed = extractSeed(item.name);
            const rel = itemRel(item);
            const isUnreviewed = isNew(item);
            const v = item.library !== "packs" ? verdicts[verdictKey(rel, item.worktree)] || verdicts[rel] : undefined;
            const url = previewUrl(item, tick);
            return (
              <button
                key={key}
                type="button"
                className={`quiet thumb-card${isUnreviewed ? " is-unreviewed" : ""}${isLinkedItem(item) ? " is-linked" : ""}`}
                aria-current={open === key ? "true" : undefined}
                onClick={() => setOpen(key)}
              >
                {item.kind === "image" && <img src={url} alt={item.name} loading="lazy" />}
                {item.kind === "video" && (
                  <video
                    src={`${url}#t=0.1`}
                    muted
                    preload="metadata"
                    aria-label={`Preview of ${item.name}`}
                    style={{ width: "100%", aspectRatio: "3 / 4", objectFit: "cover", borderRadius: 4, background: "#0a0705" }}
                  />
                )}
                {item.kind === "model" && (
                  <div style={{ aspectRatio: "3 / 4", display: "grid", placeItems: "center", background: "#0a0705", borderRadius: 4 }}>
                    3D
                  </div>
                )}
                <span className="thumb-caption">
                  <span>{item.worktree ? `${item.name} · ${item.worktree}` : item.name}</span>
                  {item.library !== "packs" && item.size != null && (
                    <>
                      <br />
                      {item.kind} · {sizeText(item.size)}
                      {item.has_record ? " · take record" : ""}
                    </>
                  )}
                  {v && (
                    <>
                      <br />
                      <span className={`badge ${v.verdict === "keep" ? "badge-ok" : v.verdict === "reject" ? "badge-error" : "badge-warn"}`}>
                        {v.verdict}
                        {v.watched_all ? " · watched" : ""}
                      </span>
                    </>
                  )}
                </span>
                {isUnreviewed && (
                  <span className="badge badge-new" style={{ marginTop: "0.25rem", fontSize: "0.68rem" }}>
                    New
                  </span>
                )}
                {badgeOf(item) && <span className="thumb-marks">{metaMarks(badgeOf(item))}</span>}
                {seed && (
                  <span className="badge" style={{ marginTop: "0.25rem", fontSize: "0.68rem" }}>
                    seed {seed}
                  </span>
                )}
              </button>
            );
          })}
        </div>
        {truncated && <p className="muted">Showing the first 500 files; narrow the folder or filter.</p>}
      </section>
    </div>
  );
}

/** Back-compat wrappers so existing tests and imports keep working. */
export function Gallery() {
  return <Review initialLibrary="packs" />;
}

export function Media() {
  return <Review initialLibrary="clips" />;
}
