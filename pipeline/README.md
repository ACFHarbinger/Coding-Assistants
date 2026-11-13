# Pipeline

Planned home of the Rogue Play asset and ML pipeline. The architecture plan
is a draft under review: [docs/architecture_plan.md](docs/architecture_plan.md).

Research inputs for a Reddit **candidate list**, for the owner to review
(counts from ranking sites, 13 Nov 2026; pass 3 the same day):

- [docs/research/reddit_candidates.csv](docs/research/reddit_candidates.csv)
- [docs/research/reddit_candidates_sources.yaml](docs/research/reddit_candidates_sources.yaml)

Those two files are a candidate list for owner review. They are **not** the
crawl allowlist and must not be pasted wholesale into `sources.yaml`. The
YAML key is `research_candidates`, not `categories`. A future `sources.yaml`
loader must refuse a document that contains `research_candidates`. The plan
keeps the Reddit category in `sources.yaml` as a placeholder until the owner
fills it in.
