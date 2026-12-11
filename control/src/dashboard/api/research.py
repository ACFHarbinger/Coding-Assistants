"""Research routes: journals, style-lab runs and their jobs, and the HPO study viewer.

Workbench-run studies (``wb-<id>``, ``source: "workbench"``) are listed by ``/hpo/studies``
too; their ``dry_run: true`` placeholders only with ``?include_dry_runs=1``.
"""

from __future__ import annotations

from src.dashboard.bridge import viz as viz_data
from src.dashboard.bridge import workbench as workbench_bridge
from src.dashboard.research import hpo_studies
from src.dashboard.research import journals as research_journals
from src.dashboard.research import runs as research_runs
from src.dashboard.research.runs import t1_batch
from src.shared.request import Request


def viz(r: Request):
    return viz_data.build(r.args[0], r.query)


def figure(r: Request):
    data, mime = research_journals.figure_image(*r.args)
    return data, mime


def journal(r: Request):
    return research_journals.get_journal(r.args[0])


def append_session(r: Request):
    return research_journals.append_session(r.args[0], r.body)


def append_row(r: Request):
    return research_journals.append_row(r.args[0], r.body)


def t1_preview(r: Request):
    return t1_batch.preview(r.q("shot", None), r.q("seed", None))


def runs(r: Request):
    return research_runs.list_runs(r.q("prefix"))


def submit_run(r: Request):
    return {"job": research_runs.launcher().submit(r.body)}


def jobs(r: Request):
    return research_runs.launcher().list()


def sweep(r: Request):
    return research_runs.launcher().submit_sweep(r.body)


def job(r: Request):
    return {"job": research_runs.launcher().get(r.args[0])}


def cancel_job(r: Request):
    return {"job": research_runs.launcher().cancel(r.args[0])}


def run(r: Request):
    return research_runs.get_run(r.args[0])


def run_image(r: Request):
    return research_runs.image_bytes(r.args[0], r.q("file"), r.q("set", "run"))


def run_graph(r: Request):
    return research_runs.graph_bytes(r.args[0], r.q("file"))


def save_t1(r: Request):
    return research_runs.save_t1(r.args[0], r.body)


def studies(r: Request):
    return hpo_studies.list_studies(workbench_bridge.want_dry(r.query))


def study(r: Request):
    return hpo_studies.get_study(r.args[0])


def trial_files(r: Request):
    return hpo_studies.trial_files(r.args[0], int(r.args[1]))


def trial_media(r: Request):
    return hpo_studies.media_bytes(r.args[0], int(r.args[1]), r.q("rel"))


def build_sheet(r: Request):
    """The lane-12 comparison sheet of one study."""
    return hpo_studies.build_sheet(r.args[0], r.body)


def sheet(r: Request):
    return hpo_studies.sheet_bytes(r.args[0])
