"""Property tests for the hash-chained transition log in ``src.core.fsm`` (roadmap L3).

Documented behaviour: ``verify`` recomputes the chain and reports the first broken link;
a log built by ``TransitionLog.append`` from legal advances verifies; any edit, deletion or
reordering is reported at that line or earlier; the chain is a pure function of the records.
"""

from __future__ import annotations

import json

from rp_host import package

pytest = package("pytest")

pytest.importorskip("hypothesis")

from hypothesis import assume, given, strategies as st  # noqa: E402

from src.core.fsm import GENESIS, WORKBENCH_RUN_MACHINE, Machine, TransitionLog, TransitionRecord, record_hash, replay, verify  # noqa: E402

M = WORKBENCH_RUN_MACHINE
_META = st.dictionaries(st.text(alphabet="abcdefgh", min_size=1, max_size=4),
                        st.one_of(st.integers(-1000, 1000), st.text(alphabet="abcdefg 123", max_size=8), st.booleans(), st.none()),
                        max_size=3)


@st.composite
def _plan(draw):
    """A list of (entity, to_state, at, meta) steps that are legal for the machine."""
    entities = draw(st.lists(st.sampled_from(["e1", "e2", "e3"]), min_size=1, max_size=25))
    state: dict[str, str | None] = {}
    steps = []
    for ent in entities:
        cur = state.get(ent)
        options = [M.initial] if cur is None else sorted(M.transitions[cur])
        if not options:
            continue  # terminal entity: nothing legal to do
        to = draw(st.sampled_from(options))
        at = draw(st.integers(0, 10**6)) / 4
        steps.append((ent, cur, to, at, draw(_META)))
        state[ent] = to
    assume(steps)
    return steps


def _build(path, plan):
    log = TransitionLog(path)
    for ent, cur, to, at, meta in plan:
        rec = M.advance(cur, to, entity=ent, **meta)
        log.append(TransitionRecord(rec.machine, ent, cur, to, at, rec.meta))
    return log


@given(_plan())
def test_legal_sequences_verify_with_and_without_tables(tmp_path_factory, plan):
    path = tmp_path_factory.mktemp("fsm") / "log.jsonl"
    _build(path, plan)
    for machines in (None, {M.name: M}):
        res = verify(path, machines)
        assert res.ok and res.count == len(plan) and res.line is None
    rows = TransitionLog(path).records()
    assert [r["seq"] for r in rows] == list(range(1, len(plan) + 1))
    assert rows[0]["prev_hash"] == GENESIS
    assert all(b["prev_hash"] == a["hash"] for a, b in zip(rows, rows[1:]))
    assert all(r["hash"] == record_hash(r) for r in rows)
    assert verify(path).head == rows[-1]["hash"]
    final = {}
    for ent, _cur, to, _at, _meta in plan:
        final[ent] = to
    assert replay(path, M.name) == final


@given(_plan())
def test_the_chain_is_deterministic(tmp_path_factory, plan):
    a = tmp_path_factory.mktemp("fsm") / "a.jsonl"
    b = tmp_path_factory.mktemp("fsm") / "b.jsonl"
    _build(a, plan)
    _build(b, plan)
    assert a.read_bytes() == b.read_bytes()


@given(_plan(), st.data())
def test_flipping_one_byte_breaks_verify_at_that_line_or_earlier(tmp_path_factory, plan, data):
    path = tmp_path_factory.mktemp("fsm") / "log.jsonl"
    _build(path, plan)
    lines = path.read_bytes().split(b"\n")
    assert lines[-1] == b""
    body = lines[:-1]
    idx = data.draw(st.integers(0, len(body) - 1))
    pos = data.draw(st.integers(0, len(body[idx]) - 1))
    new = data.draw(st.integers(0x20, 0x7E).filter(lambda c: c != body[idx][pos]))
    mutated = bytearray(body[idx])
    mutated[pos] = new
    body[idx] = bytes(mutated)
    path.write_bytes(b"\n".join(body) + b"\n")
    res = verify(path)
    assert not res.ok
    assert res.line is not None and res.line <= idx + 1
    assert res.count == res.line - 1
    assert res.reason


@given(_plan(), st.data())
def test_deleting_or_swapping_lines_is_detected(tmp_path_factory, plan, data):
    path = tmp_path_factory.mktemp("fsm") / "log.jsonl"
    _build(path, plan)
    body = path.read_bytes().split(b"\n")[:-1]
    assume(len(body) >= 2)
    i = data.draw(st.integers(0, len(body) - 2))  # not the last line: a truncated tail is a valid shorter log
    cut = body[:i] + body[i + 1:]
    path.write_bytes(b"\n".join(cut) + b"\n")
    res = verify(path)
    assert not res.ok and res.line <= i + 1
    swapped = list(body)
    swapped[i], swapped[i + 1] = swapped[i + 1], swapped[i]
    path.write_bytes(b"\n".join(swapped) + b"\n")
    res = verify(path)
    assert not res.ok and res.line <= i + 1


@given(_plan())
def test_every_prefix_of_a_good_log_is_a_good_log(tmp_path_factory, plan):
    path = tmp_path_factory.mktemp("fsm") / "log.jsonl"
    _build(path, plan)
    body = path.read_bytes().split(b"\n")[:-1]
    for n in range(len(body) + 1):
        path.write_bytes(b"".join(line + b"\n" for line in body[:n]))
        res = verify(path)
        assert res.ok and res.count == n


@given(st.sampled_from(sorted(M.states)), st.sampled_from(sorted(M.states)))
def test_advance_agrees_with_the_table(src, dst):
    assert M.legal(src, dst) == (dst in M.transitions[src])
    assert not M.legal(None, dst) or dst == M.initial
    # A terminal state has no exits, and a same-state write is never a transition.
    assert not M.legal(src, src)
    if src in M.terminal:
        assert not M.legal(src, dst)


def test_hash_ignores_its_own_key_but_covers_every_other_key():
    base = {"seq": 1, "x": [1, 2], "hash": "zzz"}
    assert record_hash(base) == record_hash({"seq": 1, "x": [1, 2]})
    assert record_hash(base) != record_hash({**base, "seq": 2})
    assert json.loads(json.dumps(base)) == base
