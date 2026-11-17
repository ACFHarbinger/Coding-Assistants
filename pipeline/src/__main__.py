"""``python -m rogue_play_pipeline <command>``.

Job kinds (crawl, enrich, train, …) are added by their issues. Today:

- ``check-config``   validate every file under pipeline/configs/ and the lock drift
- job kinds          ``<kind> --job <id>`` validates a stored row; no backend work
- ``gpu-broker``     private stdio lease-pool bridge for the control supervisor
"""

from __future__ import annotations

import argparse
import json
import sys

from pipeline.src import config
from pipeline.src.filter import banned_tags


def check_config(argv: list[str]) -> int:
    report: dict[str, object] = {}
    ok = True
    try:
        report["banned_tags"] = {"deny_lines": len(banned_tags._lines())}
        sources = config.load_sources()
        report["sources"] = {name: {"paid_tier": s["paid_tier"],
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
    except (config.ConfigError, banned_tags.BannedTagsError) as exc:
        report["error"] = str(exc)
        ok = False
    report["ok"] = ok
    print(json.dumps(report, indent=2))
    return 0 if ok else 1



def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(prog="python -m rogue_play_pipeline")
    from pipeline.src.job_worker import JOB_KINDS

    parser.add_argument("command", choices=["check-config", "gpu-broker", "catalog-broker", *JOB_KINDS])
    args, rest = parser.parse_known_args(argv)
    if args.command in JOB_KINDS:
        from pipeline.src.job_worker import run

        return run(args.command, rest)
    if args.command == "catalog-broker":
        from pipeline.src.catalog.broker import main as catalog_broker

        return catalog_broker(rest)
    if args.command == "gpu-broker":
        from pipeline.src.gpu.broker import main as gpu_broker

        return gpu_broker(rest)
    return {"check-config": check_config}[args.command](rest)


if __name__ == "__main__":
    sys.exit(main())
