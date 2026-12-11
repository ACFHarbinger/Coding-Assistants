"""Review routes: blind comparisons, studio boards, drafts and curation sets."""

from __future__ import annotations

from src.dashboard.overseer.assist import assist
from src.dashboard.review.blind import best_of_four, best_of_four_queue
from src.dashboard.review.blind.pairs import get_review, pair_image, reveal, save_review
from src.dashboard.review.drafts import create_draft, draft_text
from src.dashboard.review.sets import (
    add_image,
    edit_image,
    image_bytes,
    move_image,
    promote,
    rate_image,
    set_caption,
    set_tags,
    undo_image,
)
from src.dashboard.review.studio import accept_variant, add_variant, create_board
from src.shared.errors import JobError
from src.shared.request import Request


def blind4_image(r: Request):
    try:
        slot = int(r.q("slot"))
    except ValueError as exc:
        raise JobError("slot must be an integer from 1 to 4") from exc
    return best_of_four.image_bytes(r.q("sheet"), slot)


def blind4_queue(r: Request):
    payload = r.body
    limit = payload.get("limit", best_of_four_queue.DEFAULT_LIMIT)
    return best_of_four_queue.build_queue(limit, payload.get("dry_run") is True)


def blind_pair(r: Request):
    return pair_image(r.args[0], r.q("n"))


def blind_review(r: Request):
    return get_review(r.args[0], r.q("reviewer"))


def blind_save_review(r: Request):
    payload = r.body
    return save_review(r.args[0], str(payload.get("reviewer") or ""), payload.get("criteria") or [],
                       payload.get("picks") or {}, payload.get("submit") is True)


def blind_reveal(r: Request):
    return reveal(r.args[0], r.body.get("confirm") is True)


def board_create(r: Request):
    payload = r.body
    return create_board(
        asset_id=payload.get("asset_id"),
        brief=str(payload.get("brief") or ""),
        prompt=payload.get("prompt"),
        workflow=payload.get("workflow"),
        seed=payload.get("seed"),
    )


def board_variant(r: Request):
    return add_variant(r.args[0], r.body.get("prompt"))


def board_accept(r: Request):
    payload = r.body
    return accept_variant(r.args[0], str(payload.get("variant_id") or ""),
                          queue=payload.get("queue") is True)


def draft_create(r: Request):
    payload = r.body
    return create_draft(
        title=str(payload.get("title") or ""),
        workflow=payload.get("workflow"),
        asset_id=str(payload.get("asset_id") or ""),
        prompt=payload.get("prompt"),
        seed=payload.get("seed"),
    )


def draft_assist(r: Request):
    payload = r.body
    port = payload.get("port", 9933)
    if isinstance(port, bool) or not isinstance(port, int):
        raise JobError("port must be 9932 or 9933")
    prompt = payload.get("prompt")
    text = prompt if isinstance(prompt, str) and prompt.strip() else draft_text(r.args[0])
    return assist(text, port)


def set_image(r: Request):
    return image_bytes(r.args[0], r.q("name"), r.q("bucket"))


def set_add_image(r: Request):
    return add_image(r.args[0], r.raw, r.image_name)


def set_move(r: Request):
    payload = r.body
    return move_image(r.args[0], str(payload.get("image") or ""), str(payload.get("to") or ""))


def set_set_caption(r: Request):
    payload = r.body
    return set_caption(r.args[0], str(payload.get("image") or ""), str(payload.get("text") or ""))


def set_set_tags(r: Request):
    payload = r.body
    return set_tags(r.args[0], str(payload.get("image") or ""), payload.get("tags"))


def set_rate(r: Request):
    payload = r.body
    return rate_image(r.args[0], str(payload.get("image") or ""), payload.get("overseer_rating"))


def set_edit(r: Request):
    payload = r.body
    return edit_image(
        r.args[0],
        str(payload.get("image") or ""),
        str(payload.get("bucket") or ""),
        x=payload.get("x"),
        y=payload.get("y"),
        w=payload.get("w"),
        h=payload.get("h"),
        rotate_degrees=payload.get("rotate"),
    )


def set_undo(r: Request):
    payload = r.body
    return undo_image(r.args[0], str(payload.get("image") or ""), str(payload.get("bucket") or ""))


def set_promote(r: Request):
    return promote(r.args[0], adult_confirmed=r.body.get("adult_confirmed") is True)
