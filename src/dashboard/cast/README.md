# Character statistics suite

Shows where the cast is crowded and where it has no coverage, so new characters can be
designed into the gaps. It reads the character cards (YAML front matter under
`docs/design/characters/`) and the card schema beside them.

## Use

```bash
just validation::character-stats             # Markdown summary, plus JSON and HTML in temp/character_stats/
just validation::character-stats --include-forms --category staff
just validation::character-stats-test        # unit tests
```

The recipes run through `uv` with control's declared dependencies (PyYAML and jsonschema).
Without `just`: `PYTHONPATH=control python3 -m src.dashboard.cast --help`, with an interpreter that has both.

The run validates every card first with `validate_cards.py`. If a card fails, nothing is
computed and the failures are listed (exit code 2). Card authors can run the validator alone:

```bash
just validation::character-cards     # every card
uv run --frozen --package rogue-play-control python control/src/dashboard/cast/validate_cards.py \
    docs/design/characters/_card.schema.json path/to/draft.md
```

| Output | What it is |
|---|---|
| stdout | Markdown summary: age, top gaps, top crowding, closest look-alikes, TBD count, what to design next |
| `character_stats.json` | every computed number, one view per category filter and forms setting, for other tools |
| `character_stats.html` | the explorer; one file, opens from disk, fetches nothing |

In the explorer, clicking a bar, age band, dot or name selects those characters and highlights
them in every section. The what-if designer lets you pick trait values for a new character and
shows the effect on diversity and the closest existing look-alikes.

## How values are read

- Countable fields and their allowed values are read from the schema at run time. Nothing is
  listed in the code, so a schema change needs no change here.
- A null is "TBD" and is counted as its own bucket. A key that is absent is "(unset)".
- Forms (personas, states, phases, skins) are laid over their base card. They are counted only
  with `--include-forms` or the Forms filter.
- When `age` is null, `apparent_age` stands in and the character is marked as estimated.

## Config

`config.yaml` holds every threshold and weight. The ones you are most likely to change:

| Key | Meaning |
|---|---|
| `coverage.max_share`, `coverage.max_count` | when a value counts as crowded |
| `coverage.min_decided` | fields with fewer decided characters are not judged |
| `coverage.exclude_fields` | fields left out of gaps, crowding and diversity |
| `coverage.gap_ignore_values` | values that mean "does not apply", never reported as a gap |
| `lookalike.features` | the visual features compared, and their weights |
| `lookalike.flag_threshold` | similarity from which a pair sharing a place, squad or scene is flagged |
| `lookalike.min_compared` | how much of the weight must be decided on both sides to score a pair |
| `tbd.ignore_paths` | fields where null means "none", not "undecided" |
| `explore.cluster_cut` | distance under which characters form one look group |
| `swatches` | display colour for each colour-family word |

Pass another file with `--config`.

## JSON service

`service.py` reads one JSON request on stdin and writes one JSON answer. It is what the control server calls.

```bash
echo '{"op": "health"}' | PYTHONPATH=control uv run --frozen --package rogue-play-control python -m src.dashboard.cast.service
```

| `op` | Extra keys | Answer |
|---|---|---|
| `meta` | | categories, fields and allowed values, swatches, character list |
| `view` | `category`, `forms` | every number for one filter, and the records behind it |
| `profile` | `id` | one character: card, nearest look-alikes, undecided fields, art locks, issues |
| `health` | | locked art that is missing or changed, moved briefs, wing disagreements, expression coverage |
| `composition` | | combat role, element and weapon cover per squad; who staffs each wing |
| `whatif` | `traits`, `category`, `forms` | a sketch scored against the cast |
| `suggest` | `fixed`, `count`, `seed` | trait sheets that fill gaps and look unlike everyone; the same seed gives the same sheets |
| `stub` | `traits`, `category` | a valid card with the sketch filled in, as text; nothing is saved |
| `html` | | writes the explorer to `temp/character_stats/` and returns its path |
| `art` | `id` | the card's art locks, each marked when the cards make its file T2; `/cast/art` asks this |

Its exit code is 0 except for a `profile` of an unknown id (3), which the server turns into a 404.

The suggester never proposes a name. Its youngest apparent age is `suggest.min_apparent_age`, and empty age
bands under `design_next.min_age` are counted but not proposed.

## HTTP routes

`routes.py` serves the service from the control API; its rows are in `src/server/routes.py`. Every body but an image is the service's answer unchanged.

| Route | Op |
|---|---|
| `GET /cast/meta`, `/cast/health`, `/cast/composition` | the op of the same name |
| `GET /cast/view?category=<name\|all>&forms=<0\|1>` | `view` |
| `GET /cast/profile?id=<id>` | `profile`; a form id is URL-encoded (`alder%2Fstorm`) |
| `POST /cast/whatif` `{traits, category, forms}` | `whatif` |
| `POST /cast/suggest` `{fixed, count, seed, category, forms}` | `suggest` |
| `POST /cast/stub` `{traits, category}` | `stub` |
| `POST /cast/html` `{}` | `html` |
| `GET /cast/art?id=<id>&index=<n>` | the bytes of the n-th lock the profile lists; `safe=1` masks anything not registered as T0 |

Status: 200; 400 `bad_request`; 404 for an unknown character, lock or route; 422 `invalid_cards`;
503 `missing_dependency`; 500 for anything else. Errors that the server itself finds (lock, route) have
`error: "not_found"`; an unknown profile id keeps the service's `bad_request` body under status 404.

Roles are those of the Atlas lore routes: any account, with a token once accounts exist.

The service runs as a subprocess, under the repo's `.venv` when there is one and otherwise under the
server's interpreter, and is stopped after 60 s. `/cast/art` serves only files that the card lists and
that resolve inside `game/art/concepts`, and never a T2 file: one that either asset manifest registers as
T2, or that a card locks under `art.tier: T2` or for a form with `tier: T2`.

## Layout

`schema.py` reads the schema, `parser.py` validates and normalises, `compute.py`,
`relations.py`, `explore.py`, `health.py`, `composition.py` and `design.py` do the numbers, `build.py` assembles the views, `summary.py`
writes the Markdown, `report.py` inlines `assets/` into the HTML, and `routes.py` is the HTTP side. Tests are
`control/test/test_cast_*.py`; their made-up fixture cards are in `control/test/fixtures/cast/`.
