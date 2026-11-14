import type {
  ChipBadge,
  ClientSideClause,
  CompiledQuery,
  LockedChip,
  QueryPreviewRequest,
  QueryPreviewResponse,
  TagQueryDraft,
} from "./pipelineQueryTypes";

// TEST-ONLY fixture: mockPreviewQuery fabricates counts, drop stats and
// permanent-rule chips. Vitest may inject it (e.g. by stubbing the fetch
// handler for PREVIEW_PATH); production code must never call it — the real
// previewQuery surfaces errors so the UI shows an unavailable state instead
// of invented policy data (review P2, #159).

const MOCK_LOCKED_AGE: LockedChip[] = [
  { tag: "loli", badge: "age", locked: true, reason: "§10.2 hard deny vtest", removable: false },
  { tag: "shota", badge: "age", locked: true, reason: "§10.2 hard deny vtest", removable: false },
  { tag: "aged down", badge: "age", locked: true, reason: "§10.2 review only (never pushed as -tag)", removable: false },
];

const MOCK_CHARACTER: LockedChip = {
  tag: "character_block_seed",
  badge: "character",
  locked: true,
  reason: "§10.4 block",
  removable: false,
};

const MOCK_STYLE_ARTIST: LockedChip = {
  tag: "blocked_artist_style",
  badge: "style-artist",
  locked: true,
  reason: "§10.3 artist",
  removable: false,
};

function jobExcludeChips(exclude: string[], permanent: Set<string>): LockedChip[] {
  return exclude
    .filter((tag) => !permanent.has(tag))
    .map((tag) => ({
      tag,
      badge: "job" as ChipBadge,
      locked: false,
      reason: "transient exclude",
      removable: true,
    }));
}

function danbooruCompile(
  source: string,
  includes: string[],
  includeOr: string[][],
  excludeTags: string[],
  locked: LockedChip[],
  slots: number,
): CompiledQuery {
  const sentParts: string[] = [];
  const client: ClientSideClause[] = [];

  for (const tag of includes) {
    const native = tag.replace(/ /g, "_");
    if (sentParts.length < slots) {
      sentParts.push(native);
    } else {
      client.push({ text: tag, badge: "job", locked: false, kind: "include" });
    }
  }

  if (includeOr.length > 0 && includeOr[0].length > 0) {
    const group = includeOr[0];
    const native = group.map((t) => `~${t.replace(/ /g, "_")}`).join(" ");
    if (sentParts.length < slots) {
      sentParts.push(native);
    } else {
      client.push({ text: group.join(" OR "), badge: "job", locked: false, kind: "include_or" });
    }
  }

  for (const tag of [...excludeTags].sort()) {
    if (tag === "aged down") continue;
    const chip = locked.find((c) => c.tag === tag);
    const native = `-${tag.replace(/ /g, "_")}`;
    if (sentParts.length < slots) {
      sentParts.push(native);
    } else {
      client.push({
        text: tag,
        badge: chip?.badge ?? "job",
        locked: chip?.locked ?? false,
        kind: "exclude",
      });
    }
  }

  return {
    source,
    sent: sentParts.join(" "),
    sent_native_parts: sentParts,
    client_side: client,
    post_download_checks: [
      "tagfilter.screen on download",
      "characters.screen_characters layer 2",
      "artist block when enabled",
    ],
    count_upper_bound_only: client.length > 0 || includes.length + excludeTags.length > slots,
    tag_slots: slots,
  };
}

export function emptyQueryDraft(): TagQueryDraft {
  return {
    include: [],
    include_or: [],
    exclude: [],
    min_site_score: null,
    rating: null,
    source: null,
    artist: null,
  };
}

export function mockPreviewQuery(req: QueryPreviewRequest): QueryPreviewResponse {
  const permanent = new Set(MOCK_LOCKED_AGE.map((c) => c.tag));
  permanent.add(MOCK_CHARACTER.tag);
  if (req.style_filter) {
    permanent.add(MOCK_STYLE_ARTIST.tag);
  }

  const locked: LockedChip[] = [
    ...MOCK_LOCKED_AGE,
    MOCK_CHARACTER,
    ...(req.style_filter ? [MOCK_STYLE_ARTIST] : []),
    ...jobExcludeChips(req.query.exclude, permanent),
  ];

  const effectiveExclude = new Set([...permanent, ...req.query.exclude]);
  const compiled = danbooruCompile(
    req.source,
    req.query.include,
    req.query.include_or,
    [...effectiveExclude],
    locked,
    2,
  );

  const preview = 1200 + req.query.include.length * 37 - effectiveExclude.size * 11;

  return {
    effective: {
      transient: req.query,
      locked_excludes: locked,
      locked_includes: [],
      effective_exclude_tags: [...effectiveExclude],
      effective_include_tags: [...req.query.include],
    },
    compiled,
    preview_count: Math.max(0, preview),
    drop_stats: [
      { reason: "§10.2 hard deny", count: 42 },
      { reason: "§10.4 character block", count: 7 },
      { reason: "transient exclude", count: req.query.exclude.length },
    ],
  };
}

export const PRESET_STORAGE_KEY = "rp.query.presets";

export function loadPresetsFromStorage(): { id: string; label: string; query: TagQueryDraft; source: string }[] {
  try {
    const raw = window.localStorage.getItem(PRESET_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    return Array.isArray(parsed) ? (parsed as { id: string; label: string; query: TagQueryDraft; source: string }[]) : [];
  } catch {
    return [];
  }
}

export function savePresetsToStorage(presets: { id: string; label: string; query: TagQueryDraft; source: string }[]): void {
  window.localStorage.setItem(PRESET_STORAGE_KEY, JSON.stringify(presets));
}