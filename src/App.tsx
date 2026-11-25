import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { getJson, putJson, MEDIA_CHANGED, WORKTREES_CHANGED } from "./api";
import { TaskAlerts } from "./components/TaskAlerts";
import { TaskBell } from "./components/TaskBell";
import { useOpenTasks } from "./useOpenTasks";
import { hashRoute, ROUTE_ALIASES, splitDeskHash } from "./deskHash";
import { Blind } from "./screens/Blind";
import { Curate } from "./screens/Curate";
import { Drafts } from "./screens/Drafts";
import { Economy } from "./screens/Economy";
import { Editor } from "./screens/Editor";
import { Library } from "./screens/Library";
import { Overview } from "./screens/Overview";
import { Presets } from "./screens/Presets";
import { Provenance } from "./screens/Provenance";
import { Report } from "./screens/Report";
import { JobQueue } from "./screens/JobQueue";
import { Inspect } from "./screens/Inspect";
import { Review } from "./screens/Review";
import { Tasks } from "./screens/Tasks";
import { Stats } from "./screens/Stats";
import { Studio } from "./screens/Studio";
import { Training } from "./screens/Training";
import { Crawl } from "./screens/Crawl";
import { Search } from "./screens/Search";
import { Dataset } from "./screens/Dataset";
import { Extract } from "./screens/Extract";
import { Stitch } from "./screens/Stitch";
import { StitchWorkspace } from "./screens/StitchWorkspace";

export type ThemeId = "velvet" | "obsidian" | "parchment";

export interface WorktreeEntry {
  id: string;
  path: string;
  branch: string | null;
  detached: boolean;
  is_current: boolean;
}

export interface WorktreeState {
  worktrees: WorktreeEntry[];
  read: string[];
  write: string;
}


function worktreeLabel(entry: WorktreeEntry): string {
  const extra = entry.is_current ? " (this desk)" : entry.detached ? " (detached)" : entry.branch ? ` (${entry.branch})` : "";
  return `${entry.id}${extra}`;
}

export interface NavLinkItem {
  id: string;
  label: string;
  group: string;
  summary: string;
}

export const LINKS: NavLinkItem[] = [
  { id: "", label: "Overview", group: "Command & Telemetry", summary: "Pipeline health, review queue counters, and quick jumps" },
  { id: "report", label: "Report", group: "Command & Telemetry", summary: "Weekly telemetry digest, ledger summary, and workflow audit" },
  { id: "stats", label: "Stats", group: "Command & Telemetry", summary: "Combat telemetry, Allure bands, card plays, and JSONL ingest" },
  { id: "economy", label: "Economy", group: "Command & Telemetry", summary: "Local monetization ledger and SKU breakdown" },
  { id: "review", label: "Review", group: "Art Review", summary: "Stills, clips and 3D assets in one grid: packs, concepts, frame-step playback, orbit viewer, and verdicts" },
  { id: "inspect", label: "Inspect", group: "Art Review", summary: "Compare two images: swipe, blink, difference heatmap, edges, pixel readout, and advisory metrics" },
  { id: "tasks", label: "Tasks", group: "Art Review", summary: "Owner task queue: pending, in progress, done, and rejected" },
  { id: "blind", label: "Blind pairs", group: "Art Review", summary: "Human-only A/B pair comparison and sealed reveal" },
  { id: "jobs", label: "Job Queue", group: "Art Review", summary: "Job queue, PNG attach, crop/rotate, and keep/reject decisions" },
  { id: "curate", label: "Curate", group: "Art Review", summary: "Dataset inbox/kept/rejected buckets, captions, tags, and promotion" },
  { id: "editor", label: "Editor", group: "Art Review", summary: "Non-destructive crop and rotation for review jobs and curation sets" },
  { id: "studio", label: "Studio", group: "Creation & Pipeline", summary: "Asset boards, prompt variants, and human-gated acceptance" },
  { id: "drafts", label: "Drafts", group: "Creation & Pipeline", summary: "Scratch prompts with optional local 9B wording assist" },
  { id: "library", label: "Library", group: "Creation & Pipeline", summary: "Pinned workflows, prompt catalog, custom nodes, and model ledger" },
  { id: "presets", label: "Presets", group: "Creation & Pipeline", summary: "Local LLM roles and desk working rules" },
  { id: "training", label: "Training", group: "Creation & Pipeline", summary: "Pinned LoRA network plans and dataset preflight gate" },
  { id: "provenance", label: "Provenance", group: "Creation & Pipeline", summary: "Immutable asset generation log and model hashes" },
  { id: "crawl", label: "Crawl", group: "Dataset & Models", summary: "Transient tag crawl jobs with §6.1.1 effective query and dry-run default" },
  { id: "search", label: "Search", group: "Dataset & Models", summary: "Catalog SQL search sharing the crawl query builder and compile preview" },
  { id: "dataset", label: "Dataset", group: "Dataset & Models", summary: "Catalog stats histograms, and gate pass rate" },
  { id: "extract", label: "Extract", group: "Dataset & Models", summary: "Video and folder frame extraction, snapshots, muted GIF/MP4 export, and Send to stitcher" },
  { id: "stitch", label: "Stitch", group: "Dataset & Models", summary: "Combine extracted frames across seven Merge layouts or ASP/OpenCV panorama" },
  { id: "stitch-workspace", label: "Stitch workspace", group: "Dataset & Models", summary: "Inspect and correct an ASP panorama: match graph, per-frame offsets, edge toggles, and re-run" },
];

const GROUPS = ["Command & Telemetry", "Art Review", "Creation & Pipeline", "Dataset & Models"];

function resolveRoute(name: string): string {
  const resolved = ROUTE_ALIASES[name] || name;
  return LINKS.some((link) => link.id === resolved) ? resolved : "";
}

function currentRoute(): string {
  return resolveRoute(hashRoute());
}

/** Old gallery/media hashes open Review; #/queue is an alias for Job Queue. Query params are kept. */
function redirectLegacyHash(): void {
  const { path, query } = splitDeskHash();
  const name = path.split("/")[0] || "";
  const next = resolveRoute(name);
  if (!next || next === name) return;
  const url = `#/${next}${query ? `?${query}` : ""}`;
  if (window.location.hash !== url) {
    window.history.replaceState(null, "", url);
  }
}

function initialTheme(): ThemeId {
  try {
    if (typeof window !== "undefined" && window.localStorage && typeof window.localStorage.getItem === "function") {
      const saved = window.localStorage.getItem("rp.desk.theme");
      if (saved === "velvet" || saved === "obsidian" || saved === "parchment") {
        return saved;
      }
    }
  } catch {
    // Ignore storage errors in restricted contexts
  }
  return "velvet";
}

export function App() {
  const [route, setRoute] = useState(currentRoute);
  const [health, setHealth] = useState("checking the desk");
  const [healthState, setHealthState] = useState<"checking" | "online" | "offline">("checking");
  const [filter, setFilter] = useState("");
  const [theme, setTheme] = useState<ThemeId>(initialTheme);
  const [worktrees, setWorktrees] = useState<WorktreeState | null>(null);
  const [worktreeError, setWorktreeError] = useState("");
  const [unreviewedTotal, setUnreviewedTotal] = useState(0);
  const inbox = useOpenTasks();
  const filterRef = useRef<HTMLInputElement | null>(null);

  const checkHealth = useCallback(() => {
    setHealthState("checking");
    setHealth("checking the desk");
    getJson<{ ok: boolean; service: string }>("/health")
      .then((body) => {
        if (body.ok) {
          setHealthState("online");
          setHealth(body.service);
        } else {
          setHealthState("offline");
          setHealth("desk reported a problem");
        }
      })
      .catch((error: unknown) => {
        setHealthState("offline");
        setHealth(error instanceof Error ? error.message : "desk is not reachable");
      });
  }, []);

  useEffect(() => {
    redirectLegacyHash();
    setRoute(currentRoute());
    const onHash = () => {
      redirectLegacyHash();
      setRoute(currentRoute());
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const loadWorktrees = useCallback(() => {
    getJson<WorktreeState>("/worktrees")
      .then((body) => {
        setWorktrees(body);
        setWorktreeError("");
      })
      .catch((error: unknown) => {
        setWorktreeError(error instanceof Error ? error.message : "could not load worktrees");
      });
  }, []);

  useEffect(() => {
    checkHealth();
    loadWorktrees();
  }, [checkHealth, loadWorktrees]);

  useEffect(() => {
    const loadUnreviewed = () => {
      getJson<{ total: number }>("/media/unreviewed")
        .then((body) => setUnreviewedTotal(body.total || 0))
        .catch(() => setUnreviewedTotal(0));
    };
    loadUnreviewed();
    const timer = window.setInterval(loadUnreviewed, 20000);
    window.addEventListener(WORKTREES_CHANGED, loadUnreviewed);
    window.addEventListener(MEDIA_CHANGED, loadUnreviewed);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener(WORKTREES_CHANGED, loadUnreviewed);
      window.removeEventListener(MEDIA_CHANGED, loadUnreviewed);
    };
  }, []);

  const applyWorktrees = async (next: { read: string[]; write: string }) => {
    if (next.read.length === 0) return;
    setWorktreeError("");
    try {
      const body = await putJson<WorktreeState>("/worktree", next);
      setWorktrees(body);
      window.dispatchEvent(new Event(WORKTREES_CHANGED));
    } catch (error: unknown) {
      setWorktreeError(error instanceof Error ? error.message : "could not update worktrees");
      loadWorktrees();
    }
  };

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      if (typeof window !== "undefined" && window.localStorage && typeof window.localStorage.setItem === "function") {
        window.localStorage.setItem("rp.desk.theme", theme);
      }
    } catch {
      // Ignore storage errors
    }
  }, [theme]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const inInput = target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.tagName === "SELECT" || target.isContentEditable);
      if (event.key === "/" && !inInput) {
        event.preventDefault();
        filterRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const activeLink = useMemo(() => LINKS.find((link) => link.id === route) || LINKS[0], [route]);

  const filteredLinks = useMemo(() => {
    const q = filter.trim().toLowerCase();
    if (!q) return LINKS;
    return LINKS.filter(
      (link) =>
        link.label.toLowerCase().includes(q) ||
        link.group.toLowerCase().includes(q) ||
        link.summary.toLowerCase().includes(q)
    );
  }, [filter]);

  return (
    <div className="app">
      <nav className="sidebar" aria-label="Desk navigation">
        <div className="brand">
          <h1>Rogue Play desk</h1>
          <span className="brand-tag">Local</span>
        </div>
        <div className="nav-filter">
          <input
            ref={filterRef}
            type="search"
            aria-label="Filter screens"
            placeholder="Filter screens (/)"
            value={filter}
            onChange={(event) => setFilter(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Escape") {
                setFilter("");
                filterRef.current?.blur();
              } else if (event.key === "Enter" && filteredLinks.length > 0) {
                window.location.hash = `#/${filteredLinks[0].id}`;
              }
            }}
          />
        </div>
        <div className="nav-groups">
          {GROUPS.map((group) => {
            const items = filteredLinks.filter((link) => link.group === group);
            if (items.length === 0) return null;
            return (
              <div key={group}>
                <div className="nav-group-label">{group}</div>
                {items.map((link) => (
                  <a
                    key={link.id || "home"}
                    href={`#/${link.id}`}
                    aria-current={route === link.id ? "page" : undefined}
                    title={link.summary}
                  >
                    <span>{link.label}</span>
                    {link.id === "review" && unreviewedTotal > 0 && (
                      <span className="badge badge-new" aria-label={`${unreviewedTotal} unreviewed`}>
                        {unreviewedTotal}
                      </span>
                    )}
                    {link.id === "tasks" && (inbox.list?.pending || 0) > 0 && (
                      <span className="badge badge-warn" aria-label={`${inbox.list?.pending} pending tasks`}>
                        {inbox.list?.pending}
                      </span>
                    )}
                  </a>
                ))}
              </div>
            );
          })}
          {filteredLinks.length === 0 && <p className="muted" style={{ padding: "0 0.45rem", fontSize: "0.85rem" }}>No matching screens.</p>}
        </div>
        <div className="sidebar-footer">
          <span className="theme-Readout">Theme palette</span>
          <div className="theme-switcher" role="group" aria-label="Theme palette">
            {(["velvet", "obsidian", "parchment"] as const).map((t) => (
              <button
                key={t}
                type="button"
                className="quiet"
                aria-current={theme === t ? "true" : undefined}
                onClick={() => setTheme(t)}
              >
                {t === "velvet" ? "Velvet" : t === "obsidian" ? "Obsidian" : "Paper"}
              </button>
            ))}
          </div>
        </div>
      </nav>
      <main>
        <header className="bar">
          <div className="bar-title">
            <span className="bar-eyebrow">{activeLink.group}</span>
            <div className="bar-heading">
              <strong>{activeLink.label}</strong>
              <span className="muted">{activeLink.summary}</span>
            </div>
          </div>
          <div className="bar-status">
            <span className="status-pill" aria-live="polite">
              <span className={`status-dot ${healthState}`} />
              <span className="muted">{health}</span>
            </span>
            {worktrees && worktrees.worktrees.length > 0 && (
              <div className="worktree-picker">
                <fieldset>
                  <legend>Read</legend>
                  <div className="worktree-reads" role="group" aria-label="Worktrees to read from">
                    {worktrees.worktrees.map((entry) => {
                      const checked = worktrees.read.includes(entry.id);
                      return (
                        <label key={entry.id} title={entry.path}>
                          <input
                            type="checkbox"
                            checked={checked}
                            disabled={checked && worktrees.read.length === 1}
                            onChange={(event) => {
                              const read = event.target.checked
                                ? [...worktrees.read, entry.id]
                                : worktrees.read.filter((id) => id !== entry.id);
                              void applyWorktrees({ read, write: worktrees.write });
                            }}
                          />
                          {worktreeLabel(entry)}
                        </label>
                      );
                    })}
                  </div>
                </fieldset>
                <label>
                  Write
                  <select
                    aria-label="Worktree to write to"
                    value={worktrees.write}
                    onChange={(event) => {
                      void applyWorktrees({ read: worktrees.read, write: event.target.value });
                    }}
                  >
                    {worktrees.worktrees.map((entry) => (
                      <option key={entry.id} value={entry.id} title={entry.path}>
                        {worktreeLabel(entry)}
                      </option>
                    ))}
                  </select>
                </label>
                <span className="worktree-active" aria-live="polite">
                  Reading {worktrees.read.join(", ") || "—"} · write {worktrees.write}
                </span>
              </div>
            )}
            {worktreeError && <span className="error">{worktreeError}</span>}
            <TaskBell />
            <button type="button" className="quiet sm" onClick={() => { checkHealth(); loadWorktrees(); }} title="Re-check loopback control server health">
              Check desk
            </button>
          </div>
        </header>
        <TaskAlerts list={inbox.list} arrivals={inbox.arrivals} onDismiss={inbox.dismissArrival} />
        {route === "" && <Overview />}
        {route === "review" && <Review />}
        {route === "inspect" && <Inspect />}
        {route === "tasks" && <Tasks />}
        {route === "jobs" && <JobQueue />}
        {route === "blind" && <Blind />}
        {route === "curate" && <Curate />}
        {route === "editor" && <Editor />}
        {route === "library" && <Library />}
        {route === "drafts" && <Drafts />}
        {route === "training" && <Training />}
        {route === "provenance" && <Provenance />}
        {route === "presets" && <Presets />}
        {route === "report" && <Report />}
        {route === "stats" && <Stats />}
        {route === "economy" && <Economy />}
        {route === "studio" && <Studio />}
        {route === "crawl" && <Crawl />}
        {route === "search" && <Search />}
        {route === "dataset" && <Dataset />}
        {route === "extract" && <Extract />}
        {route === "stitch" && <Stitch />}
        {route === "stitch-workspace" && <StitchWorkspace />}
      </main>
    </div>
  );
}
