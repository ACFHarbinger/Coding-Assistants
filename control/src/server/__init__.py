"""The control HTTP server: CA's route table, Rogue Play's routes, accounts, logs and the request gate."""

from __future__ import annotations

# Module imports kept as package attributes (callers and tests patch some of them).
import argparse  # noqa: F401
import json  # noqa: F401
import math  # noqa: F401
import re  # noqa: F401
import threading  # noqa: F401
import uuid  # noqa: F401
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer  # noqa: F401
from pathlib import Path  # noqa: F401
from urllib.parse import urlparse  # noqa: F401

from src.config import allowed as config_allowed  # noqa: F401
from src.server.accounts import (  # noqa: F401
    access_log,
    accounts_initialized,
    audit,
    authenticate,
    bootstrap_overseer,
    list_accounts,
    require_grant,
    require_role,
    save_account,
    set_enabled,
)
from src.shared.errors import JobError  # noqa: F401
from src.shared.request import query_map  # noqa: F401

from .handler import (  # noqa: F401
    ArtLabHandler,
    ControlHandler,
)
from .security import (  # noqa: F401
    _ANNOTATIONS_LIMIT,
    _HOST_HEADER,
    _IMAGE_LIMIT,
    _JOB_PATH,
    _JSON_LIMIT,
    _LOOPBACK,
    _PIPELINE_PATH,
    _PREVIEW_FILE,
    _SAFE_METHODS,
    _STUDIO,
    _host_allowed,
    _host_parts,
    _same_origin_write,
    _sanitize_json,
    _static,
    is_loopback,
)
from .serving import (  # noqa: F401
    SESSION_KINDS,
    ControlHTTPServer,
    DashboardHTTPServer,
    bind_host,
    bind_warnings,
    check_start,
    client_url_host,
    main,
    serve,
    session_kind_for,
    worker_control_url,
)
