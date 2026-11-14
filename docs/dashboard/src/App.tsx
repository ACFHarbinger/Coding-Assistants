import { useEffect, useMemo, useRef, useState } from "react";
import { Menu, Search, X } from "lucide-react";
import { useRoute, setAnchor } from "./shell/router";
import { agentOfPath, agents, groups, type AgentKey, type NavGroup } from "./shell/nav";
import { Overview } from "./shell/Overview";
import { Compare } from "./shell/Compare";
import { DocView } from "./shell/DocView";
import { DeckView, FieldView } from "./shell/AgentViews";

type Palette = "original" | "night" | "paper";
const PALETTE_KEY = "rogue-play-dashboard-palette";

function paletteFor(p: Palette, agent: AgentKey): "night" | "paper" {
  if (p !== "original") return p;
  return agent === "deck" || agent === "plan" || agent === "dossier" ? "paper" : "night";
}

function dotFor(agent: AgentKey) {
  return agent === "merged" ? "bg-foreground/60" : agents[agent].dot;
}

function NavList({ filtered, path, anchor, onPick }: { filtered: NavGroup[]; path: string; anchor: string | null; onPick: () => void }) {
  return (
    <nav aria-label="Dashboard views" className="space-y-5">
      {filtered.map((g) => (
        <div key={g.title}>
          <p className="flex items-center gap-2 px-2 font-mono text-[10px] tracking-[0.18em] text-muted-foreground uppercase">
            <span className={`inline-block size-2 rounded-full ${dotFor(g.agent)}`} />
            {g.title}
            {g.agent !== "merged" ? <span className="ml-auto tracking-normal normal-case opacity-70">{agents[g.agent].id}</span> : null}
          </p>
          <ul className="mt-1.5 space-y-0.5">
            {g.items.map((it) => {
              const active = it.path === path && (it.agent !== "field" || (it.anchor ?? null) === (anchor ?? null));
              return (
                <li key={it.href}>
                  <a
                    href={it.href}
                    onClick={onPick}
                    aria-current={active ? "page" : undefined}
                    className={`block truncate rounded-md px-2 py-1.5 text-sm transition-colors ${active ? "bg-primary/15 font-medium text-foreground" : "text-muted-foreground hover:bg-muted hover:text-foreground"}`}
                  >
                    {it.label}
                  </a>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
      {filtered.length === 0 ? <p className="px-2 text-sm text-muted-foreground">No view matches.</p> : null}
    </nav>
  );
}

function PaletteSwitch({ value, onChange }: { value: Palette; onChange: (p: Palette) => void }) {
  return (
    <div role="radiogroup" aria-label="Palette" className="grid grid-cols-3 gap-1 rounded-lg border border-border bg-background p-1 text-xs">
      {(["original", "night", "paper"] as const).map((p) => (
        <button key={p} type="button" role="radio" aria-checked={value === p} onClick={() => onChange(p)}
          className={`rounded-md px-2 py-1 capitalize ${value === p ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:bg-muted"}`}>
          {p}
        </button>
      ))}
    </div>
  );
}

export function App() {
  const { path, anchor } = useRoute();
  const agent = agentOfPath(path);
  const [palette, setPalette] = useState<Palette>(() => {
    try { return (localStorage.getItem(PALETTE_KEY) as Palette) || "original"; } catch { return "original"; }
  });
  const [query, setQuery] = useState("");
  const [drawer, setDrawer] = useState(false);
  const deskRef = useRef<HTMLInputElement>(null);
  const drawerRef = useRef<HTMLInputElement>(null);
  const pal = paletteFor(palette, agent);

  useEffect(() => {
    try { localStorage.setItem(PALETTE_KEY, palette); } catch { /* file:// in some browsers */ }
  }, [palette]);

  useEffect(() => {
    const el = document.documentElement;
    el.classList.toggle("pal-night", pal === "night");
    el.classList.toggle("dark", pal === "night");
    el.classList.toggle("pal-paper", pal === "paper");
  }, [pal]);

  // Route change: jump to the anchor if there is one, else to the top.
  useEffect(() => {
    if (anchor) {
      const t = window.setTimeout(() => {
        if (anchor === "top") window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
        else document.getElementById(anchor)?.scrollIntoView({ block: "start" });
      }, 30);
      return () => window.clearTimeout(t);
    }
    window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
  }, [path, anchor]);

  useEffect(() => {
    const title = groups.flatMap((g) => g.items).find((i) => i.path === path)?.label;
    const base = agent === "merged" ? "Merged" : agents[agent].name;
    document.title = `${title ? `${title} · ` : ""}${base} · AI game development plan`;
  }, [path, agent]);

  // In-page anchors written by the agents ("#market", "#top", "#sts2") stay inside the current route.
  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const a = (e.target as HTMLElement).closest?.("a");
      const href = a?.getAttribute("href");
      if (!href || !href.startsWith("#") || href.startsWith("#/")) return;
      e.preventDefault();
      const id = decodeURIComponent(href.slice(1));
      if (id === "top" || id === "") window.scrollTo({ top: 0, behavior: "smooth" });
      else document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
      setAnchor(path, id || null);
    };
    document.addEventListener("click", onClick);
    return () => document.removeEventListener("click", onClick);
  }, [path]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (e.key === "/" && !/INPUT|TEXTAREA|SELECT/.test(t.tagName) && !t.isContentEditable) {
        e.preventDefault();
        if (window.matchMedia("(min-width: 1024px)").matches) deskRef.current?.focus();
        else { setDrawer(true); window.setTimeout(() => drawerRef.current?.focus(), 50); }
      }
      if (e.key === "Escape") setDrawer(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => { setDrawer(false); }, [path, anchor]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return groups;
    return groups
      .map((g) => ({ ...g, items: g.title.toLowerCase().includes(q) ? g.items : g.items.filter((i) => i.label.toLowerCase().includes(q)) }))
      .filter((g) => g.items.length);
  }, [query]);

  let view: React.ReactNode;
  if (path === "/overview") view = <Overview />;
  else if (path === "/compare") view = <Compare />;
  else if (path === "/field") view = <FieldView />;
  else if (path.startsWith("/deckwright")) view = <DeckView sub={path.slice("/deckwright".length)} />;
  else if (path.startsWith("/docs/")) {
    const [, , set, slug] = path.split("/");
    view = <DocView key={path} setKey={set} slug={slug ?? "00-executive-summary"} />;
  } else view = <Overview />;

  const sidebar = (ref: React.RefObject<HTMLInputElement | null>) => (
    <>
      <a href="#/overview" className="block px-2">
        <span className="block font-mono text-[10px] tracking-[0.22em] text-primary uppercase">Project Rogue Play</span>
        <span className="font-display text-lg leading-tight font-medium">AI game development plan</span>
      </a>
      <label className="mt-4 flex items-center gap-2 rounded-lg border border-border bg-background px-2.5 py-1.5 text-sm">
        <Search className="size-4 text-muted-foreground" aria-hidden />
        <input ref={ref} value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Filter views"
          aria-label="Filter views" className="w-full bg-transparent outline-none placeholder:text-muted-foreground" />
        <kbd className="rounded border border-border px-1.5 font-mono text-[10px] text-muted-foreground">/</kbd>
      </label>
      <div className="mt-5 min-h-0 flex-1 overflow-y-auto pr-1 pb-4">
        <NavList filtered={filtered} path={path} anchor={anchor} onPick={() => setDrawer(false)} />
      </div>
      <div className="border-t border-border pt-3">
        <p className="mb-1.5 px-1 font-mono text-[10px] tracking-[0.18em] text-muted-foreground uppercase">Palette</p>
        <PaletteSwitch value={palette} onChange={setPalette} />
      </div>
    </>
  );

  return (
    <div className="min-h-screen bg-background text-foreground">
      <aside className="fixed inset-y-0 left-0 z-50 hidden w-72 flex-col border-r border-border bg-card/70 px-4 py-5 backdrop-blur-md lg:flex">
        {sidebar(deskRef)}
      </aside>

      <div className="sticky top-0 z-50 flex h-14 items-center gap-3 border-b border-border bg-background/90 px-4 backdrop-blur-md lg:hidden">
        <button type="button" onClick={() => setDrawer(true)} aria-label="Open navigation" className="rounded-md border border-border p-1.5 hover:bg-muted">
          <Menu className="size-5" />
        </button>
        <span className={`inline-block size-2 rounded-full ${dotFor(agent)}`} />
        <span className="truncate text-sm font-medium">{agent === "merged" ? "Merged views" : agents[agent].name}</span>
      </div>

      {drawer ? (
        <div className="fixed inset-0 z-[60] lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <button type="button" aria-label="Close navigation" className="absolute inset-0 bg-black/50" onClick={() => setDrawer(false)} />
          <div className="absolute inset-y-0 left-0 flex w-[min(20rem,88vw)] flex-col border-r border-border bg-card px-4 py-5 shadow-2xl">
            <button type="button" onClick={() => setDrawer(false)} aria-label="Close navigation" className="absolute top-4 right-3 rounded-md p-1 hover:bg-muted">
              <X className="size-5" />
            </button>
            {sidebar(drawerRef)}
          </div>
        </div>
      ) : null}

      <div className={`agent-host lg:pl-72 view-${agent}`}>{view}</div>
    </div>
  );
}
