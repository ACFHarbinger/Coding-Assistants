"""Entrypoints for the control package (thin: parse args, lazily import, call).

Run with ``control/`` on ``sys.path`` (``PYTHONPATH=control`` from the repo root, or
``PYTHONPATH=.`` from ``control/``)::

    python3 -m controllers --help
    python3 -m controllers task list --status pending     # studio verbs
    python3 -m controllers board list --ready             # tools
    python3 -m controllers lore-lint --json

Layout

- ``router.py``          top-level router (``__main__`` calls it)
- ``cli/arg_parser.py``  ``build_studio_parser`` (the studio CLI parser) and the
                         help-only router parser
- ``cli/runner.py``      ``import_target`` / ``call_main`` helpers
- ``studio_dispatch.py`` ``dispatch_<verb>(args)`` for serve, jobs, stats, economy,
                         networks, report, workflows, lore-index, lore-concordance,
                         lore-open-questions, lore-decisions, docs-links,
                         research-journals, research-runs, task, meta
- ``tools_dispatch.py``  ``TOOLS`` table name -> ``"module:main"`` for board,
                         accounts, lore-lint, lore-sync, lore-changes, sandbox,
                         character-stats, character-cards

Kept entry files (still work, used by the dashboard and other agents)

- ``src/main.py``                 shim over ``studio_dispatch.main``. The dashboard
  launches ``-m src.main serve`` and ``server_config.cpp`` both finds the repo root
  by that file and recognises the server process by ``src.main`` in its command
  line, so the serve path stays on ``src.main``.
- ``src/board/__main__.py``, ``src/artlab/__main__.py`` and the ``-m src.dashboard.<tool>``
  module mains.
"""
