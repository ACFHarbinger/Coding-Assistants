/** Parse the desk location hash, including Review deep-link query params. */

export type ReviewType = "all" | "image" | "video" | "model";

export type ReviewHash = {
  route: string;
  worktrees: string[];
  library: string | null;
  type: ReviewType | null;
  paths: string[];
  /** Folder to open inside the library (for example batches/batch-01). Null when absent. */
  dir: string | null;
  unreviewedOnly: boolean;
};

export const ROUTE_ALIASES: Record<string, string> = {
  gallery: "review",
  media: "review",
  queue: "jobs",
};

export function splitDeskHash(hash = typeof window !== "undefined" ? window.location.hash : ""): {
  path: string;
  query: string;
} {
  const raw = hash.replace(/^#\/?/, "");
  const index = raw.indexOf("?");
  if (index < 0) return { path: raw, query: "" };
  return { path: raw.slice(0, index), query: raw.slice(index + 1) };
}

export function hashRoute(hash?: string): string {
  const path = splitDeskHash(hash).path;
  return path.split("/")[0] || "";
}

export function parseReviewHash(hash?: string): ReviewHash {
  const { path, query } = splitDeskHash(hash);
  const route = path.split("/")[0] || "";
  const params = new URLSearchParams(query);
  const typeRaw = params.get("type");
  const type =
    typeRaw === "all" || typeRaw === "image" || typeRaw === "video" || typeRaw === "model" ? typeRaw : null;
  const paths = [
    ...params.getAll("paths"),
    ...params.getAll("path"),
  ]
    .flatMap((value) => value.split(","))
    .map((value) => value.trim())
    .filter(Boolean);
  const worktrees = [
    ...params.getAll("worktree"),
    ...params.getAll("worktrees"),
  ]
    .flatMap((value) => value.split(","))
    .map((value) => value.trim())
    .filter(Boolean);
  const unreviewed = (params.get("unreviewed") || "").toLowerCase();
  const dirRaw = params.get("dir");
  const dir =
    dirRaw === null
      ? null
      : dirRaw
          .split("/")
          .map((part) => part.trim())
          .filter((part) => part && part !== "." && part !== "..")
          .join("/");
  return {
    route,
    worktrees,
    library: params.get("library"),
    type,
    paths,
    dir,
    unreviewedOnly: unreviewed === "1" || unreviewed === "true" || unreviewed === "yes",
  };
}
