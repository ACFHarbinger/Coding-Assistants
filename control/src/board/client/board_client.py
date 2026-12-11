"""GitHub Projects board client: gh calls, schema, item updates and listing.

Part of :mod:`src.board.client` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import json
import os
import random
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

from .claims import _ClaimsMixin


class BoardClient(_ClaimsMixin):
    """High-level operations on GitHub Project #34 backed by ``gh``."""

    def __init__(
        self,
        config: BoardConfig | None = None,
        *,
        runner: GhRunner | None = None,
        now_fn: Callable[[], datetime] | None = None,
        sleep_fn: Callable[[float], None] | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self.config = config or BoardConfig.from_env()
        self._runner = runner or default_gh_runner
        self._now_fn = now_fn
        self._sleep_fn = sleep_fn or time.sleep
        self._rng = rng or random.Random()
        self._schema_mem: dict[str, Any] | None = None

    def _run_gh(self, args: list[str], *, input_text: str | None = None) -> str:
        attempts = max(1, self.config.max_retries + 1)
        last_err = ""
        for attempt in range(attempts):
            res = self._runner(args, input_text)
            if res.returncode == 0:
                return res.stdout
            last_err = (res.stderr or res.stdout or f"exit {res.returncode}").strip()
            if attempt + 1 < attempts and _is_transient(last_err):
                cap = self.config.base_backoff_s * (2**attempt)
                delay = self._rng.uniform(0.0, cap)
                self._sleep_fn(delay)
                continue
            raise BoardError(f"gh {' '.join(args[:3])} failed: {last_err}")
        raise BoardError(f"gh {' '.join(args[:3])} failed: {last_err}")

    def _run_gh_json(self, args: list[str], *, input_text: str | None = None) -> Any:
        out = self._run_gh(args, input_text=input_text)
        try:
            return json.loads(out) if out.strip() else {}
        except json.JSONDecodeError as exc:
            raise BoardError(f"gh returned invalid JSON for {' '.join(args[:3])}: {exc}") from exc

    def _run_graphql(self, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"query": query}
        if variables:
            payload["variables"] = variables
        data = self._run_gh_json(["api", "graphql", "--input", "-"], input_text=json.dumps(payload))
        if not isinstance(data, dict):
            raise BoardError("GraphQL response was not a JSON object")
        errors = data.get("errors")
        if isinstance(errors, list) and errors:
            msgs = "; ".join(str(err.get("message") or err) for err in errors if isinstance(err, dict))
            raise BoardError(f"GraphQL error: {msgs or errors}")
        return data

    # --- Schema discovery & caching ---

    def load_schema(self, *, refresh: bool = False) -> dict[str, Any]:
        if not refresh and self._schema_mem is not None:
            return self._schema_mem
        cache_path = self.config.schema_cache_path
        if not refresh and cache_path.is_file():
            try:
                cached = json.loads(cache_path.read_text(encoding="utf-8"))
                if (
                    isinstance(cached, dict)
                    and cached.get("owner") == self.config.owner
                    and cached.get("project_number") == self.config.project_number
                    and cached.get("project_id")
                    and isinstance(cached.get("fields"), dict)
                ):
                    self._schema_mem = cached
                    return cached
            except (OSError, json.JSONDecodeError):
                pass
        schema = self._fetch_schema_live()
        self._schema_mem = schema
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            os.replace(tmp, cache_path)
        except OSError:
            pass
        return schema

    def _fetch_schema_live(self) -> dict[str, Any]:
        view = self._run_gh_json(
            [
                "project",
                "view",
                str(self.config.project_number),
                "--owner",
                self.config.owner,
                "--format",
                "json",
            ]
        )
        project_id = str(view.get("id") or "")
        if not project_id:
            raise BoardError(f"project #{self.config.project_number} view did not return a node id")
        raw_fields = self._run_gh_json(
            [
                "project",
                "field-list",
                str(self.config.project_number),
                "--owner",
                self.config.owner,
                "--format",
                "json",
            ]
        )
        fields_list = raw_fields.get("fields") if isinstance(raw_fields, dict) else raw_fields
        if not isinstance(fields_list, list):
            raise BoardError("gh project field-list returned unexpected structure")
        fields: dict[str, dict[str, Any]] = {}
        for field in fields_list:
            if not isinstance(field, dict):
                continue
            name = str(field.get("name") or "")
            fid = str(field.get("id") or "")
            if not name or not fid:
                continue
            ftype = str(field.get("type") or "")
            options: dict[str, str] = {}
            for opt in field.get("options") or []:
                if isinstance(opt, dict) and opt.get("name") and opt.get("id"):
                    options[str(opt["name"])] = str(opt["id"])
            fields[name] = {
                "id": fid,
                "type": ftype,
                "options": options,
            }
        return {
            "owner": self.config.owner,
            "project_number": self.config.project_number,
            "project_id": project_id,
            "cached_at": format_utc(utc_now(self._now_fn)),
            "fields": fields,
        }

    # --- Batched GraphQL multi-field mutation ---

    def build_batch_update_payload(
        self,
        item_id: str,
        updates: dict[str, str | float | int],
        *,
        schema: dict[str, Any] | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """Build ONE aliased GraphQL mutation updating multiple ProjectV2 fields."""
        if not updates:
            raise BoardError("no field updates provided")
        sch = schema or self.load_schema()
        project_id = str(sch["project_id"])
        fields_map: dict[str, dict[str, Any]] = sch["fields"]

        var_decls = ["$projectId: ID!", "$itemId: ID!"]
        variables: dict[str, Any] = {"projectId": project_id, "itemId": item_id}
        aliases: list[str] = []

        for idx, (field_name, raw_value) in enumerate(updates.items()):
            found = _lookup_case_insensitive(fields_map, field_name)
            if found is None:
                raise BoardError(f"unknown project field {field_name!r}")
            canonical_name, meta = found
            field_id = str(meta["id"])
            options: dict[str, str] = meta.get("options") or {}
            ftype = str(meta.get("type") or "")

            fvar = f"f{idx}"
            vvar = f"v{idx}"
            var_decls.append(f"${fvar}: ID!")
            variables[fvar] = field_id

            if options or "SingleSelect" in ftype:
                opt_found = _lookup_case_insensitive(options, str(raw_value))
                if opt_found is None:
                    valid = ", ".join(sorted(options))
                    raise BoardError(
                        f"unknown option {raw_value!r} for field {canonical_name!r}; expected one of: {valid}"
                    )
                _, option_id = opt_found
                var_decls.append(f"${vvar}: String!")
                variables[vvar] = option_id
                value_expr = f"{{ singleSelectOptionId: ${vvar} }}"
            elif isinstance(raw_value, (int, float)) and not isinstance(raw_value, bool) and "Number" in ftype:
                var_decls.append(f"${vvar}: Float!")
                variables[vvar] = float(raw_value)
                value_expr = f"{{ number: ${vvar} }}"
            else:
                var_decls.append(f"${vvar}: String!")
                variables[vvar] = str(raw_value)
                value_expr = f"{{ text: ${vvar} }}"

            aliases.append(
                f"  u{idx}: updateProjectV2ItemFieldValue(input: {{\n"
                f"    projectId: $projectId\n"
                f"    itemId: $itemId\n"
                f"    fieldId: ${fvar}\n"
                f"    value: {value_expr}\n"
                f"  }}) {{ projectV2Item {{ id }} }}"
            )

        query = "mutation(" + ", ".join(var_decls) + ") {\n" + "\n".join(aliases) + "\n}"
        return query, variables

    def update_item_fields(self, item_id: str, updates: dict[str, str | float | int]) -> dict[str, Any]:
        """Execute a batched GraphQL update, refreshing cached schema once on miss."""
        try:
            query, variables = self.build_batch_update_payload(item_id, updates)
        except BoardError:
            schema = self.load_schema(refresh=True)
            query, variables = self.build_batch_update_payload(item_id, updates, schema=schema)
        return self._run_graphql(query, variables)

    # --- Listing and lookup ---

    def list_items(
        self,
        *,
        status: str | None = None,
        agent: str | None = None,
        lane: str | None = None,
        day: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        fetch_limit = 200 if limit is None else limit
        while True:
            raw = self._run_gh_json(
                [
                    "project",
                    "item-list",
                    str(self.config.project_number),
                    "--owner",
                    self.config.owner,
                    "--limit",
                    str(fetch_limit),
                    "--format",
                    "json",
                ]
            )
            rows = raw.get("items") if isinstance(raw, dict) else raw
            if not isinstance(rows, list):
                raise BoardError("gh project item-list returned unexpected structure")
            if limit is not None or len(rows) < fetch_limit:
                break
            total = raw.get("totalCount") if isinstance(raw, dict) else None
            if total == len(rows):
                break
            # Older runners omit the total. Grow the window until the listing fits.
            fetch_limit = total if isinstance(total, int) and total > fetch_limit else fetch_limit * 2
        items = [_normalize_item(row) for row in rows if isinstance(row, dict)]
        norm_agent = normalize_agent(agent) if agent else None
        filtered: list[dict[str, Any]] = []
        for item in items:
            if status and item["status"].strip().lower() != status.strip().lower():
                continue
            if norm_agent and item["agent"].strip().lower() != norm_agent.lower():
                continue
            if lane and lane.strip().lower() not in item["lane"].strip().lower():
                continue
            if day and item["day"].strip().lower() != day.strip().lower():
                continue
            filtered.append(item)
        return filtered

    def item_update_times(self, item_ids: list[str]) -> dict[str, str]:
        """Fetch project item timestamps in batches; deleted or hidden nodes can be null."""
        query = """
            query BoardItemTimes($ids: [ID!]!) {
              nodes(ids: $ids) { ... on ProjectV2Item { id updatedAt } }
            }
        """
        times: dict[str, str] = {}
        for start in range(0, len(item_ids), 100):
            result = self._run_graphql(query, {"ids": item_ids[start:start + 100]})
            data = result.get("data")
            nodes = data.get("nodes") if isinstance(data, dict) else None
            if not isinstance(nodes, list):
                raise BoardError("GitHub returned an invalid project item timestamp response")
            for node in nodes:
                if isinstance(node, dict) and isinstance(node.get("id"), str) and node.get("updatedAt"):
                    if not isinstance(node["updatedAt"], str):
                        raise BoardError("Invalid project item timestamp")
                    times[node["id"]] = node["updatedAt"]
        return times

    def find_item_for_issue(self, issue_number: int) -> dict[str, Any]:
        for item in self.list_items():
            if item["issue_number"] == issue_number:
                return item
        raise BoardError(
            f"issue #{issue_number} is not on Project #{self.config.project_number}"
        )

    def ensure_issue_on_board(self, issue_number: int) -> dict[str, Any]:
        for item in self.list_items():
            if item["issue_number"] == issue_number:
                return item
        issue_url = f"https://github.com/{self.config.repo}/issues/{issue_number}"
        added = self._run_gh_json(
            [
                "project",
                "item-add",
                str(self.config.project_number),
                "--owner",
                self.config.owner,
                "--url",
                issue_url,
                "--format",
                "json",
            ]
        )
        item_id = str(added.get("id") or "") if isinstance(added, dict) else ""
        if item_id:
            return {
                "item_id": item_id,
                "issue_number": issue_number,
                "issue_url": issue_url,
                "title": str(added.get("title") or ""),
                "status": "",
                "agent": "",
                "lane": "",
                "priority": "",
                "size": "",
                "day": "",
                "now": "",
                "next_action": "",
                "heartbeat": "",
                "dashboard_task": "",
            }
        return self.find_item_for_issue(issue_number)


# Sibling imports come last so the modules can import each other in any order.
from .config import (
    BoardConfig,
    BoardError,
    GhRunner,
    _is_transient,
    _lookup_case_insensitive,
    _normalize_item,
    default_gh_runner,
    format_utc,
    normalize_agent,
    utc_now,
)

