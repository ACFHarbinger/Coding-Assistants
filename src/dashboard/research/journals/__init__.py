"""Research journals (docs/design/journals/*.md): parse, list, validate and append.

The format is described in ``docs/design/journals/README.md``. The dashboard reads a
journal as front matter, level-2 sections, dated log sessions and one 8-column
experiment table per session. Appends splice new lines into the file and leave every
other byte as it was; the write goes to a temp file that is renamed over the journal.

Routes (control/src/dashboard/api.py): ``GET /research/journals``,
``GET /research/journals/<id>``, ``POST /research/journals/<id>/sessions`` and
``POST /research/journals/<id>/rows`` (the two POSTs are overseer routes).
"""

from __future__ import annotations

# Module imports kept as package attributes (callers and tests patch some of them).
import argparse  # noqa: F401
import datetime as _dt  # noqa: F401
import hashlib  # noqa: F401
import json  # noqa: F401
import os  # noqa: F401
import re  # noqa: F401
import sys  # noqa: F401
import tempfile  # noqa: F401
import threading  # noqa: F401
import unicodedata  # noqa: F401
from pathlib import Path  # noqa: F401

from common.paths import repo_root  # noqa: F401

from src.shared.errors import JobError  # noqa: F401

from .files import (  # noqa: F401
    _IMAGE_TYPES,
    _briefing,
    _figure_path,
    _find,
    _id_from_path,
    _journal_files,
    _rel,
    _tables,
    check_all,
    figure_image,
    get_journal,
    list_journals,
    parse_file,
)
from .parse import (  # noqa: F401
    _DATE,
    _EMPTY_CELL,
    _FENCE,
    _HEADING,
    _ID_SAFE,
    _MINUS,
    _SCORE,
    _SESSION,
    _WORD,
    _WRITE_LOCK,
    COLUMNS,
    EM_DASH,
    JOURNALS_REL,
    PAPERS_REL,
    VERDICTS,
    _is_separator,
    _number,
    _parse_row,
    _parse_session,
    _scalar,
    _strip_emphasis,
    _valid_date,
    journals_dir,
    parse_score,
    parse_text,
    parse_verdict,
    slug,
    split_row,
)
from .write import (  # noqa: F401
    _atomic_write,
    _cell,
    _check_main,
    _clean_line,
    _header_lines,
    _newline,
    _refuse_damage,
    _section_end,
    add_cli_parser,
    append_row,
    append_session,
    main,
    run_cli,
)
