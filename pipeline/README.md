# Pipeline

Home of the Rogue Play asset and ML pipeline: the `rogue_play_pipeline` package, its configs, and the plan it implements, [docs/architecture_plan.md](docs/architecture_plan.md) (open owner choices in §13). GitHub epic #142.

```bash
cd pipeline && uv venv && uv pip install -e .     # once
just pipeline-test                                # tests + config check
cd pipeline && .venv/bin/python -m rogue_play_pipeline screen "1girl, solo, loli"
```

Reddit candidate list for owner review (not the crawl allowlist):
[docs/research/reddit_candidates.csv](docs/research/reddit_candidates.csv),
[docs/research/reddit_candidates_sources.yaml](docs/research/reddit_candidates_sources.yaml).
