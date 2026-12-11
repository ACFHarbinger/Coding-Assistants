"""Workspace routes, ``/ca/workspace`` (plan §5 row "workspace resources, file read, process detect").

| Tauri command | Route | Role |
| --- | --- | --- |
| ``get_agent_resources`` | ``GET /ca/workspace/resources?work_dir`` | ANY |
| ``get_resource_content`` | ``GET /ca/workspace/resource?work_dir&path`` | OVERSEER |
| ``read_file_absolute`` | ``GET /ca/workspace/file?path`` | OVERSEER |
| ``list_agent_config_files`` | ``GET /ca/workspace/config-files?work_dir`` | ANY |
| ``validate_workspace_path`` | ``GET /ca/workspace/validate?path`` | ANY |
| ``bootstrap_workspace`` | ``POST /ca/workspace/bootstrap`` ``{work_dir, create_dir?}`` | OVERSEER |
| ``detect_agent_processes`` | ``GET /ca/workspace/processes`` | ANY |

Paths travel in the query (reads) or the body, under the Rust parameter names. As in Tauri,
``~`` is expanded for the config-file list, the validation, the bootstrap and the absolute
read, and not for the resource list or a resource read. The two reads that return file
contents, and the bootstrap, need the overseer (plan §5: a route that touches a path).
``detect_agent_processes`` reads the table from ``PROCESS_SOURCE``; tests replace it.
"""

from __future__ import annotations

from src.agents.routes import ANY, OVERSEER, Route
from src.agents.routes import _body as b
from src.agents.routes.workspaces import expand_tilde
from src.agents.workspace import files, processes, validate
from src.shared.request import Request

PROCESS_SOURCE: processes.ProcessSource = processes.proc_process_lines


def _query(request: Request, key: str) -> str:
    """A string parameter; the query cannot carry a blank value, so missing reads as ``""``."""
    value = b.query_text(request, key)
    return "" if value is None else value


def get_agent_resources(request: Request) -> dict:
    return files.list_agent_resources(_query(request, "work_dir"))


def get_resource_content(request: Request) -> str:
    return files.get_resource_content(_query(request, "work_dir"), _query(request, "path"))


def read_file_absolute(request: Request) -> str:
    return files.read_file_absolute(_query(request, "path"))


def list_agent_config_files(request: Request) -> list[str]:
    return files.list_agent_config_files(expand_tilde(_query(request, "work_dir")))


def validate_workspace_path(request: Request) -> dict:
    return validate.validate_workspace(expand_tilde(_query(request, "path")))


def bootstrap_workspace(request: Request) -> None:
    body = b.body_of(request)
    work_dir = b.text_arg(body, "work_dir")
    create_dir = b.opt_bool(body, "create_dir")
    validate.bootstrap_workspace(expand_tilde(work_dir), create_dir)
    return None


def detect_agent_processes(_request: Request) -> list[dict]:
    return processes.detect_agent_processes(PROCESS_SOURCE)


ROUTES = (
    Route("GET", "/ca/workspace/resources", ANY, get_agent_resources),
    Route("GET", "/ca/workspace/resource", OVERSEER, get_resource_content),
    Route("GET", "/ca/workspace/file", OVERSEER, read_file_absolute),
    Route("GET", "/ca/workspace/config-files", ANY, list_agent_config_files),
    Route("GET", "/ca/workspace/validate", ANY, validate_workspace_path),
    Route("POST", "/ca/workspace/bootstrap", OVERSEER, bootstrap_workspace),
    Route("GET", "/ca/workspace/processes", ANY, detect_agent_processes),
)
