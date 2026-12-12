"""Property tests for the dashboard task validators and normalisers (roadmap L3).

Written from the documented behaviour of ``src.dashboard.overseer.tasks``: ``validate_link`` accepts
only in-app hash routes, ``_clip`` strips and bounds text, ``parse_item`` / ``link_from_items``
turn ``worktree:path`` items into a Review deep link, and ``update`` only ever moves a task
along the status table. The store is a temp dir (``ROGUE_PLAY_DATA``) set by the folder's
parent conftest. No GPU, network or repo files.
"""

from __future__ import annotations

from rp_host import package

pytest = package("pytest")

pytest.importorskip("hypothesis")

from hypothesis import given, strategies as st  # noqa: E402
from urllib.parse import parse_qs  # noqa: E402

from src.shared.errors import JobError  # noqa: E402
from src.dashboard.overseer import tasks

_ALNUM = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
_TREE = st.text(alphabet=_ALNUM + "._-", min_size=1, max_size=20).filter(lambda s: s[0] in _ALNUM)
_SEG = st.text(alphabet=_ALNUM + "._- ()", min_size=1, max_size=12).filter(
    lambda s: s[0] in _ALNUM and s.strip() == s and ".." not in s
)
_REL = st.lists(_SEG, min_size=1, max_size=4).map("/".join)
_ROOTS = [
    ("game/art/concepts/", "concepts"),
    ("game/art/ui/", "ui"),
    ("game/art/models/", "art_models"),
    ("temp/renders/clips/", "clips"),
    ("temp/renders/models/", "models"),
    ("outfits/", "outfits"),
]
_ITEM = st.tuples(_TREE, st.sampled_from(_ROOTS), _REL)


def _route_candidates() -> st.SearchStrategy[str]:
    routes = st.sampled_from(sorted(tasks._ALLOWED_ROUTES))
    good = st.builds(lambda r, q: f"#/{r}" + (f"?{q}" if q else ""), routes,
                     st.text(alphabet=_ALNUM + "=&,-_", max_size=30))
    hostile = st.sampled_from([
        "http://x", "//x", "javascript:alert(1)", "#/review?x=javascript:1", "data:text/html,x",
        "#/nope", "#/review?u=http://x", "  #/tasks  ", "mailto:a@b", "#/Tasks",
    ])
    return st.one_of(st.text(max_size=80), good, hostile)


@given(_route_candidates())
def test_validate_link_returns_stripped_route_or_raises_joberror(text):
    try:
        out = tasks.validate_link(text)
    except JobError:
        return
    assert out == text.strip()
    assert out == "" or out.startswith("#/")
    assert len(out) <= tasks._LINK
    lower = out.lower()
    assert "://" not in out and "javascript:" not in lower and "data:" not in lower
    assert tasks.validate_link(out) == out  # idempotent


@given(st.text(max_size=3000) | st.none())
def test_validate_link_never_raises_other_exceptions(text):
    try:
        tasks.validate_link(text)  # type: ignore[arg-type]
    except JobError:
        pass


@given(st.one_of(st.text(max_size=300), st.none(), st.integers(), st.lists(st.integers(), max_size=5)),
       st.integers(min_value=0, max_value=60), st.booleans())
def test_clip_is_bounded_stripped_and_required_is_enforced(value, limit, required):
    expected = "" if value is None else str(value).strip()
    try:
        out = tasks._clip(value, limit, "field", required=required)
    except JobError:
        assert len(expected) > limit or (required and not expected)
        return
    assert out == expected
    assert len(out) <= limit
    assert not (required and not out)


@given(_ITEM)
def test_parse_item_accepts_every_documented_prefix_and_normalises(item):
    tree, (prefix, root), rel = item
    parsed = tasks.parse_item(f"{tree}:{prefix}{rel}")
    assert parsed == {"worktree": tree, "root": root, "path": rel}
    # The short form worktree:root:rel names the same item.
    short_root = root
    assert tasks.parse_item(f"{tree}:{short_root}:{rel}") == parsed
    # Surrounding blanks and a leading slash on the path do not change the result.
    assert tasks.parse_item(f"  {tree}:/{prefix}{rel}  ") == parsed


@given(st.text(max_size=120))
def test_parse_item_only_raises_joberror_and_never_yields_traversal(text):
    try:
        out = tasks.parse_item(text)
    except JobError:
        return
    assert ".." not in out["path"].split("/")
    assert not out["path"].startswith("/") and "\\" not in out["path"]
    assert out["root"] in tasks._MEDIA_ROOTS
    assert out["worktree"].strip() == out["worktree"] and out["worktree"]
    assert len(out["path"]) <= tasks._PATH
    assert tasks.parse_item(f"{out['worktree']}:{out['root']}:{out['path']}") == out


@given(st.lists(_ITEM, min_size=1, max_size=6))
def test_link_from_items_is_a_valid_link_that_carries_every_path(raw):
    items = [tasks.parse_item(f"{t}:{p}{r}") for t, (p, _), r in raw]
    link = tasks.link_from_items(items)
    assert tasks.validate_link(link) == link
    assert link.startswith("#/review?")
    query = parse_qs(link.split("?", 1)[1], keep_blank_values=True)
    paths = query["paths"][0].split(",")
    assert len(paths) == len(items)
    for item, entry in zip(items, paths):
        assert entry.endswith(item["path"])
    roots = {i["root"] for i in items}
    if roots == {"outfits"}:
        assert "worktree" not in query
    else:
        trees = query["worktree"][0].split(",")
        assert trees == list(dict.fromkeys(i["worktree"] for i in items))  # first-seen order, no repeats
    if len(roots) == 1:
        assert query["library"] == [next(iter(roots))]


@given(st.lists(_ITEM, max_size=8))
def test_items_accepts_strings_and_dicts_alike(raw):
    strings = [f"{t}:{p}{r}" for t, (p, _), r in raw]
    from_strings = tasks._items(strings)
    from_dicts = tasks._items([dict(i) for i in from_strings])
    assert from_strings == from_dicts
    assert tasks._items(None) == []


@given(st.one_of(st.text(max_size=30), st.integers(), st.dictionaries(st.text(max_size=8), st.text(max_size=20), max_size=4),
                 st.lists(st.one_of(st.text(max_size=40), st.integers(), st.none(),
                                    st.dictionaries(st.sampled_from(["worktree", "path", "root"]), st.text(max_size=30), max_size=3)),
                          max_size=6)))
def test_items_only_raises_joberror(raw):
    try:
        out = tasks._items(raw)
    except JobError:
        return
    assert isinstance(out, list)
    for item in out:
        assert ".." not in item["path"].split("/")
        assert tasks._TREE_RE.fullmatch(item["worktree"])


_EVENTS = st.lists(
    st.one_of(
        st.tuples(st.sampled_from(list(tasks.STATUSES) + ["bogus", ""]), st.sampled_from(["", "note"])),
        st.tuples(st.none(), st.just("just a note")),
    ),
    max_size=12,
)


@given(_EVENTS)
def test_update_never_leaves_an_invalid_status_and_follows_the_table(events):
    task = tasks.create("t", "d", created_by="prop")
    tid = task["id"]
    model = "pending"
    for status, note in events:
        before = tasks.get_task(tid)
        legal = (status in tasks.STATUSES and (status == model or tasks.TASK_MACHINE.legal(model, status))) \
            or status is None
        try:
            row = tasks.update(tid, status=status, note=note)
        except JobError:
            assert tasks.get_task(tid) == before  # a refused update changes nothing
            assert not legal or (status is None and not note)
            continue
        assert legal
        if status is not None:
            model = status
        assert row["status"] == model in tasks.STATUSES
    final = tasks.get_task(tid)
    assert final["status"] == model
    # The history is a walk over the table (notes repeat the current status).
    walk = [h["status"] for h in final["history"]]
    assert walk[0] == "pending"
    for a, b in zip(walk, walk[1:]):
        assert a == b or tasks.TASK_MACHINE.legal(a, b)
    assert walk[-1] == model
