// Minimal hash router: "#/<path>" with an optional in-page anchor "#/<path>#<id>".
import { useSyncExternalStore } from "react";

export type Route = { path: string; anchor: string | null };

export function parseHash(hash: string): Route {
  const s = hash.replace(/^#/, "");
  if (!s.startsWith("/")) return { path: "/overview", anchor: s || null };
  const i = s.indexOf("#", 1);
  const path = (i < 0 ? s : s.slice(0, i)).replace(/\/+$/, "") || "/overview";
  return { path, anchor: i < 0 ? null : decodeURIComponent(s.slice(i + 1)) || null };
}

let cache: { hash: string; route: Route } | null = null;
function snapshot(): Route {
  const hash = window.location.hash;
  if (!cache || cache.hash !== hash) cache = { hash, route: parseHash(hash) };
  return cache.route;
}
function subscribe(cb: () => void) {
  window.addEventListener("hashchange", cb);
  window.addEventListener("popstate", cb);
  return () => {
    window.removeEventListener("hashchange", cb);
    window.removeEventListener("popstate", cb);
  };
}

export function useRoute(): Route {
  return useSyncExternalStore(subscribe, snapshot, snapshot);
}

export function go(path: string, anchor?: string | null) {
  window.location.hash = `#${path}${anchor ? `#${anchor}` : ""}`;
}

/** Update the in-page anchor without triggering a route change scroll-to-top. */
export function setAnchor(path: string, anchor: string | null) {
  const url = `#${path}${anchor ? `#${anchor}` : ""}`;
  history.replaceState(null, "", url);
  cache = null;
}
