"""``python -m rogue_play_pipeline <command>``.

Job kinds (crawl, enrich, train, …) are added by their issues. Today:

- ``check-config``   validate every file under pipeline/configs/ and the lock drift
- ``screen``         screen a tag string against the §10.2 lists
- job kinds          ``<kind> --job <id>`` validates a stored row; no backend work
- ``gpu-broker``     private stdio lease-pool bridge for the control supervisor
"""

from __future__ import annotations

import argparse
import json
import sys

from rogue_play_pipeline import config
from rogue_play_pipeline.enrich import artists, tagfilter


def check_config(argv: list[str]) -> int:
    report: dict[str, object] = {}
    ok = True
    try:
        lists = tagfilter.load_lists()
        drift = sorted(tagfilter.lock_drift(lists))
        report["tag_filter"] = {"version": lists.version, "hard_deny": len(lists.hard_deny),
                                "allowlist": len(lists.allowlist), "lock_drift": drift}
        ok = ok and not drift
        sources = config.load_sources()
        report["sources"] = {name: {"paid_tier": s["paid_tier"], "style_filter": s["style_filter"],
                                    "startable": config.startable(sources, name,
                                                                  next(iter(s["categories"]), None)
                                                                  if s.get("categories") else None)}
                             for name, s in sources.items()}
        models = config.load_models()
        report["models"] = {"primary": models["primary"]}
        pipeline_lock = config.load_pipeline_lock()
        report["pipeline_lock"] = {"entries": len(pipeline_lock["entries"])}
        storage = config.load_storage()
        report["storage"] = {tier: str(p) for tier, p in storage["roots"].items()}
        gpu = config.load_gpu()
        report["gpu"] = gpu["placement"]
        artist_block = artists.load_artist_block(lists=lists)
        report["artist_block"] = {
            "version": artist_block.version,
            "booru_artists": len(artist_block.booru_artists),
            "accounts": len(artist_block.accounts),
            "pass_rate_alarms": {
                "age_sfw": artist_block.pass_rate.age_sfw_alarm,
                "style_keep": artist_block.pass_rate.style_keep_alarm,
            },
        }
    except (config.ConfigError, tagfilter.TagFilterError) as exc:
        report["error"] = str(exc)
        ok = False
    report["ok"] = ok
    print(json.dumps(report, indent=2))
    return 0 if ok else 1


def screen(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m rogue_play_pipeline screen")
    parser.add_argument("tags", help="comma-separated tag string")
    parser.add_argument("--source", default=None)
    args = parser.parse_args(argv)
    decision = tagfilter.screen_caption(args.tags, tagfilter.load_lists(), args.source)
    print(json.dumps({"dropped": decision.dropped, "needs_review": decision.needs_review,
                      "hard_hits": decision.hard_hits, "review_hits": decision.review_hits,
                      "list_version": decision.list_version}))
    return 1 if decision.dropped else 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(prog="python -m rogue_play_pipeline")
    from rogue_play_pipeline.job_worker import JOB_KINDS

    parser.add_argument("command", choices=["check-config", "screen", "gpu-broker", "catalog-broker", *JOB_KINDS])
    args, rest = parser.parse_known_args(argv)
    if args.command in JOB_KINDS:
        from rogue_play_pipeline.job_worker import run

        return run(args.command, rest)
    if args.command == "catalog-broker":
        from rogue_play_pipeline.catalog.broker import main as catalog_broker

        return catalog_broker(rest)
    if args.command == "gpu-broker":
        from rogue_play_pipeline.gpu.broker import main as gpu_broker

        return gpu_broker(rest)
    return {"check-config": check_config, "screen": screen}[args.command](rest)


if __name__ == "__main__":
    sys.exit(main())
