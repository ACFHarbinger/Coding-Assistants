"""Media routes: gallery, media roots, verdicts, seen marks and the metadata sidecars."""

from __future__ import annotations

from src.dashboard.review import media, meta
from src.dashboard.review.gallery import image_file, list_dir
from src.shared.request import Request


def _tree(r: Request) -> str | None:
    return r.q("worktree") or None


def _body_tree(payload: dict) -> str | None:
    tree = payload.get("worktree")
    return str(tree) if tree else None


def gallery(r: Request):
    return list_dir(r.q("dir"), _tree(r))


def gallery_image(r: Request):
    return image_file(r.q("path"), _tree(r))


def listing(r: Request):
    return media.list_dir(r.q("root"), r.q("dir"), _tree(r))


def worktree_listing(r: Request):
    """``/media/<worktree>``: the same payload as ``/media/list`` for that tree."""
    return media.list_dir(r.q("root"), r.q("dir"), r.args[0])


def info(r: Request):
    return media.record(r.q("root"), r.q("path"), _tree(r))


def verdicts(r: Request):
    return media.latest_verdicts(r.q("root"), r.q("dir"), _tree(r))


def save_verdict(r: Request):
    payload = r.body
    return media.save_verdict(
        str(payload.get("root") or ""), str(payload.get("path") or ""),
        str(payload.get("verdict") or ""), str(payload.get("note") or ""),
        payload.get("watched_all") is True, _body_tree(payload), payload.get("score"))


def unreviewed(r: Request):
    return media.unreviewed(_tree(r))


def seen(r: Request):
    payload = r.body
    return media.mark_seen(str(payload.get("root") or ""), str(payload.get("path") or ""),
                           _body_tree(payload))


def seen_dir(r: Request):
    payload = r.body
    return media.mark_dir_seen(str(payload.get("root") or ""), str(payload.get("dir") or ""),
                               _body_tree(payload), payload.get("recursive") is not False)


def meta_get(r: Request):
    return meta.get(r.q("root"), r.q("path"), _tree(r))


def meta_list(r: Request):
    return meta.badges(r.q("root"), r.q("dir"), _tree(r))


def meta_save(r: Request):
    payload = r.body
    return meta.save(str(payload.get("root") or ""), str(payload.get("path") or ""),
                     _body_tree(payload), payload.get("overrides"))
