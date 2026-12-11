"""HTTP dashboard (loopback by default) for queue, edit, and human keep or reject."""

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

from src.artlab.jobs import (  # noqa: F401
    attach_image,
    create_job,
    decide_job,
    edit_job,
    get_job,
    image_bytes,
    list_jobs,
    record_comfy,
    undo_job,
    workflow_names,
)
from src.artlab.presets import describe_presets  # noqa: F401
from src.artlab.settings_routes import handle as settings_handle  # noqa: F401
from src.config import allowed as config_allowed  # noqa: F401
from src.server.accounts import (  # noqa: F401
    accounts_initialized,
    audit,
    authenticate,
    list_accounts,
    require_role,
    save_account,
)
from src.shared.errors import JobError  # noqa: F401
from src.shared.request import query_map  # noqa: F401
from src.supervise.catalog_bridge import CatalogBridge  # noqa: F401
from src.supervise.catalog_routes import handle as catalog_handle  # noqa: F401
from src.supervise.store import CONFIRM_KINDS, KIND_ALIASES, OVERSEER_KINDS  # noqa: F401
from src.supervise.supervisor import Supervisor  # noqa: F401
from src.supervise.training_routes import handle as training_handle  # noqa: F401

from .handler import (  # noqa: F401
    ArtLabHandler,
)
from .security import (  # noqa: F401
    _ANNOTATIONS_LIMIT,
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
)
from .serving import (  # noqa: F401
    SESSION_KINDS,
    DashboardHTTPServer,
    bind_host,
    bind_warnings,
    client_url_host,
    is_loopback,
    main,
    serve,
    session_kind_for,
    worker_control_url,
)
