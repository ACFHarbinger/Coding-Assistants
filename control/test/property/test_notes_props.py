"""Property tests for the note (ask-block) validators in ``src.dashboard.overseer.notes`` (roadmap L3).

Documented behaviour: a question id is lowercase letters, digits, ``-`` or ``_`` (max 40,
starting with a letter or digit); answers are validated per question type and the stored
form of an answer is stable (cleaning it again changes nothing).
"""

from __future__ import annotations

import json
import re

from rp_host import package

pytest = package("pytest")

pytest.importorskip("hypothesis")

from hypothesis import given, strategies as st  # noqa: E402

from src.shared.errors import JobError  # noqa: E402
from src.dashboard.overseer import notes


def _fence(payload) -> str:
    return "```ask\n" + json.dumps(payload) + "\n```"


def _documented_id(text: str) -> bool:
    t = text.strip()
    return 1 <= len(t) <= 40 and t[0] in "abcdefghijklmnopqrstuvwxyz0123456789" and all(
        c in "abcdefghijklmnopqrstuvwxyz0123456789-_" for c in t)


_IDS = st.one_of(st.text(max_size=50), st.text(alphabet="abcxyz019-_ ", max_size=45))


@given(_IDS)
def test_question_id_accepted_exactly_when_it_has_the_documented_shape(qid):
    md = _fence({"id": qid, "type": "short", "prompt": "p"})
    try:
        questions = notes.parse_questions(md)
    except JobError:
        assert not _documented_id(qid)
        return
    assert _documented_id(qid)
    assert [q["id"] for q in questions] == [qid.strip()]
    assert re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", questions[0]["id"])


@given(st.text(max_size=400))
def test_parse_questions_and_make_doc_only_raise_joberror(text):
    for fn in (notes.parse_questions, notes.make_doc):
        try:
            fn(text)
        except JobError:
            pass


@given(st.lists(st.text(alphabet="abc", min_size=1, max_size=2), min_size=1, max_size=6))
def test_duplicate_ids_are_refused_and_unique_ones_keep_document_order(ids):
    md = "\n".join(_fence({"id": i, "type": "yesno", "prompt": "p"}) for i in ids)
    if len(set(ids)) != len(ids):
        with pytest.raises(JobError):
            notes.parse_questions(md)
    else:
        assert [q["id"] for q in notes.parse_questions(md)] == ids


_QUESTIONS = notes.parse_questions("\n".join(_fence(q) for q in [
    {"id": "t", "type": "text", "prompt": "p", "required": False},
    {"id": "s", "type": "short", "prompt": "p", "required": False},
    {"id": "y", "type": "yesno", "prompt": "p", "required": False},
    {"id": "n", "type": "scale", "prompt": "p", "min": 1, "max": 5, "required": False},
    {"id": "one", "type": "single", "prompt": "p", "options": ["a", "b", "c"], "other": True, "required": False},
    {"id": "many", "type": "multi", "prompt": "p", "options": ["a", "b", "c"], "other": True, "required": False},
]))
_JSON = st.recursive(
    st.none() | st.booleans() | st.integers(-20, 20) | st.text(alphabet="abc yes no", max_size=10),
    lambda kids: st.lists(kids, max_size=3) | st.dictionaries(st.sampled_from(["choice", "choices", "other"]), kids, max_size=3),
    max_leaves=6,
)
_ANSWER = st.fixed_dictionaries({}, optional={q["id"]: _JSON for q in _QUESTIONS})


@given(_ANSWER)
def test_clean_answers_raises_only_joberror_and_stored_form_is_stable(raw):
    try:
        values = notes.clean_answers(_QUESTIONS, raw, submit=False)
    except JobError:
        return
    assert set(values) <= {q["id"] for q in _QUESTIONS}
    assert notes.clean_answers(_QUESTIONS, values, submit=False) == values


@given(st.one_of(st.integers(-5, 15), st.booleans(), st.text(max_size=3), st.floats(allow_nan=False)))
def test_scale_answer_accepted_iff_an_integer_in_range(raw):
    scale = [q for q in _QUESTIONS if q["id"] == "n"]
    ok = isinstance(raw, int) and not isinstance(raw, bool) and 1 <= raw <= 5
    if raw == "":
        return  # empty means "no answer"
    try:
        out = notes.clean_answers(scale, {"n": raw}, submit=False)
    except JobError:
        assert not ok
        return
    assert ok and out == {"n": raw}


@given(st.dictionaries(st.text(max_size=5), st.integers(), max_size=3))
def test_unknown_question_keys_are_refused(raw):
    known = {q["id"] for q in _QUESTIONS}
    if set(raw) - known:
        with pytest.raises(JobError):
            notes.clean_answers(_QUESTIONS, raw, submit=False)
