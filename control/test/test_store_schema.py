"""hub.db schema, version gate, the Rust-written seeded DB, WAL, and a DB for Rust to open."""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import golden_support as g
from src.agents.store import StoreError, agents, audit, hub as hubmod, open_hub, schema, workspaces

# Set to a directory to get a Python-written, seeded hub.db there (<dir>/hub.db) for Rust.
PY_DB_OUT = "CA_PY_DB_OUT"


def _without_vec0(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r["tbl_name"] not in schema.VEC0_TABLES]


class FreshSchemaTest(g.TempCaHome, unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        open_hub(self.ca_home).close()
        self.conn = g.read_connection(self.ca_home / "hub.db")
        self.addCleanup(self.conn.close)

    def test_sqlite_master_matches_rust_without_vec0(self) -> None:
        tables = g.load_fixture("schema", "tables.json")
        expected = _without_vec0(tables["sqlite_master"])
        self.assertEqual(g.master_rows(self.conn), expected)
        plain = [t for t in g.table_names(self.conn) if not t.startswith("sqlite_")]
        self.assertEqual(plain, tables["plain_tables"])
        self.assertEqual(len(plain), 36)

    def test_columns_match_rust_without_vec0(self) -> None:
        columns = g.load_fixture("schema", "columns.json")
        expected = {k: v for k, v in columns.items() if k not in schema.VEC0_TABLES}
        self.assertEqual(g.columns_fixture(self.conn), expected)

    def test_meta_and_pragmas(self) -> None:
        version = g.load_fixture("schema", "version.json")
        meta = g.query_objects(self.conn, "SELECT key, value FROM meta ORDER BY key")
        # The memory worker writes embedding_model together with memory_vectors.
        self.assertEqual(meta, [m for m in version["meta"] if m["key"] != "embedding_model"])
        self.assertEqual(self.conn.execute("PRAGMA journal_mode").fetchone()[0], version["pragma_journal_mode"])
        self.assertEqual(self.conn.execute("PRAGMA user_version").fetchone()[0], version["pragma_user_version"])
        self.assertEqual(self.conn.execute("PRAGMA application_id").fetchone()[0], version["pragma_application_id"])
        self.assertEqual(hubmod.hub_schema_version(self.conn), version["hub_schema_version"])
        self.assertFalse(schema.has_memory_vectors(self.conn))

    def test_connections_get_the_rust_pragmas(self) -> None:
        with open_hub(self.ca_home) as hub:
            self.assertEqual(hub.conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertEqual(hub.conn.execute("PRAGMA busy_timeout").fetchone()[0], 5000)
            self.assertEqual(hub.conn.execute("PRAGMA journal_mode").fetchone()[0], "wal")
        for sub in hubmod.DATA_SUBDIRS:
            self.assertTrue((self.ca_home / sub).is_dir(), sub)

    def test_reopening_changes_nothing(self) -> None:
        before = g.seeded_rows(self.conn)
        hubmod._migrated.clear()  # force the full migration again, as every Rust open does
        open_hub(self.ca_home).close()
        self.assertEqual(g.seeded_rows(self.conn), before)


class VersionGateTest(g.TempCaHome, unittest.TestCase):
    """``version.json`` gate_on_open: same as Rust, except that Python refuses a newer version."""

    def _reopen_with(self, stored: str | None) -> sqlite3.Connection:
        """Store ``stored`` as the version (None deletes the row) in a migrated hub.db."""
        if not (self.ca_home / "hub.db").exists():
            open_hub(self.ca_home).close()
        with closing(sqlite3.connect(self.ca_home / "hub.db", isolation_level=None)) as raw:
            if stored is None:
                raw.execute("DELETE FROM meta WHERE key = 'schema_version'")
            else:
                raw.execute("UPDATE meta SET value = ? WHERE key = 'schema_version'", (stored,))
        return g.read_connection(self.ca_home / "hub.db")

    def _meta(self) -> str | None:
        with closing(g.read_connection(self.ca_home / "hub.db")) as conn:
            row = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
        return row and row[0]

    def test_cases(self) -> None:
        cases = {c["stored_before_open"]: c for c in g.load_fixture("schema", "version.json")["gate_on_open"]}
        for stored in (None, "1", "3"):
            with self.subTest(stored=stored):
                self._reopen_with(stored).close()
                with open_hub(self.ca_home) as hub:
                    self.assertEqual(hubmod.hub_schema_version(hub.conn), cases[stored]["after_open"]["hub_schema_version"])
                self.assertEqual(self._meta(), cases[stored]["after_open"]["meta"])

        # Rust opens a newer hub.db and keeps its version; Python refuses it and leaves it alone.
        self.assertTrue(cases["99"]["open_ok"])
        self._reopen_with("99").close()
        with self.assertRaises(StoreError) as ctx:
            open_hub(self.ca_home)
        self.assertEqual(ctx.exception.kind, "schema")
        self.assertIn("schema_version 99 is newer", str(ctx.exception))
        self.assertEqual(self._meta(), "99")

        # Rust fails on a non-numeric version (``UNIQUE constraint failed: meta.key``); so does Python.
        self.assertFalse(cases["not-a-number"]["open_ok"])
        for bad in ("not-a-number", " 3", "3.0", "99999999999999999999"):
            self._reopen_with(bad).close()
            with self.assertRaises(StoreError, msg=bad):
                open_hub(self.ca_home)
            self.assertEqual(self._meta(), bad)

    def test_hub_schema_version_missing(self) -> None:
        with closing(self._reopen_with(None)) as conn, self.assertRaises(StoreError) as ctx:
            hubmod.hub_schema_version(conn)
        self.assertEqual(str(ctx.exception), "invalid argument: hub schema_version missing")


class RustSeededDbTest(unittest.TestCase):
    """``schema/seeded-hub.db``: a hub.db written by the Rust store, read by Python."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="ca-seeded-")
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.db = g.reassemble_seeded_db(self.dir)

    def _rows(self) -> dict:
        with closing(g.read_connection(self.db)) as conn:
            return g.seeded_rows(conn)

    def _master(self) -> list[dict]:
        with closing(g.read_connection(self.db)) as conn:
            return g.master_rows(conn)

    def test_rows_read_back_equal_seeded_rows_json(self) -> None:
        expected = g.load_fixture("schema", "seeded-rows.json")
        # memory_vectors is vec0: stdlib sqlite3 cannot read it. Its shadow tables are compared.
        del expected["memory_vectors"]
        self.assertEqual(self._rows(), expected)
        self.assertEqual(g.to_fixture_text(self._rows()), g.to_fixture_text(expected))

    def test_python_opens_it_and_changes_no_row_or_table(self) -> None:
        rows, master = self._rows(), self._master()
        with open_hub(self.dir) as hub:  # gate, migration (no-ops), WAL
            self.assertEqual(hubmod.hub_schema_version(hub.conn), 3)
            self.assertEqual(audit.verify_audit_chain(hub.conn), 4)  # Rust's hash chain verifies
            listed = {a["id"]: a for a in agents.list_agents(hub)}
            self.assertEqual(listed["alpha"]["display_name"], "Alpha Agent")
            self.assertTrue(listed["alpha"]["custom_display_name"])
            self.assertEqual([w["path"] for w in workspaces.list_workspaces(hub)], ["/work/golden-demo"])
            self.assertTrue(schema.has_memory_vectors(hub.conn))  # left alone
        self.assertEqual(self._rows(), rows)
        self.assertEqual(self._master(), master)


class WalTest(g.TempCaHome, unittest.TestCase):
    """Two connections on one WAL hub.db, as the Rust app and CA control will have."""

    def test_reader_sees_only_committed_rows(self) -> None:
        db = self.ca_home / "hub.db"
        with open_hub(self.ca_home) as writer, closing(hubmod.connect(db)) as reader:
            count = "SELECT COUNT(*) FROM workspaces"
            writer.conn.execute("BEGIN IMMEDIATE")
            writer.conn.execute(
                "INSERT INTO workspaces(id, name, path, created_at) VALUES ('w1', 'One', '/w/1', 't')"
            )
            self.assertEqual(reader.execute(count).fetchone()[0], 0)  # uncommitted: invisible
            writer.conn.execute("COMMIT")
            self.assertGreater(Path(f"{db}-wal").stat().st_size, 0)  # committed, not checkpointed
            self.assertEqual(reader.execute(count).fetchone()[0], 1)

            # A reader inside a transaction keeps its snapshot until it ends.
            reader.execute("BEGIN")
            self.assertEqual(reader.execute(count).fetchone()[0], 1)
            workspaces.save_workspace(writer, None, "Two", "/w/2")
            self.assertEqual(reader.execute(count).fetchone()[0], 1)
            reader.execute("COMMIT")
            self.assertEqual(reader.execute(count).fetchone()[0], 2)

            # A read-only connection reads the WAL while the writer holds it open.
            with closing(g.read_connection(db)) as ro:
                self.assertEqual(ro.execute(count).fetchone()[0], 2)
                self.assertEqual(ro.execute("PRAGMA journal_mode").fetchone()[0], "wal")

    def test_rust_written_db_switches_to_wal_and_stays_readable(self) -> None:
        g.reassemble_seeded_db(self.tmp)
        with open_hub(self.tmp) as writer, closing(g.read_connection(self.tmp / "hub.db")) as ro:
            agents.set_agent_role(writer, "alpha", "Lead")
            self.assertTrue(Path(f"{self.tmp}/hub.db-wal").stat().st_size > 0)
            row = ro.execute("SELECT role FROM agents WHERE id = 'alpha'").fetchone()
            self.assertEqual(row[0], "Lead")


def build_python_seeded_hub(data_dir: Path) -> None:
    """A hub.db written only by Python, folded back to one rollback-journal file."""
    with open_hub(data_dir) as hub:
        agents.register_agent(hub, "alpha", "Alpha Agent")
        agents.register_agent(hub, "cross/beta", "Beta Agent")
        agents.set_agent_display_name(hub, "claude", "Claude Architect")
        agents.set_agent_role(hub, "gemini", "Reviewer")
        agents.upsert_agent_card(
            hub,
            "gemini",
            {"name": "Gemini", "description": "Reviews pull requests", "input_schema": {"type": "object"}},
        )
        workspaces.save_workspace(hub, None, "golden-demo", "/work/golden-demo")
        hub.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        hub.conn.execute("PRAGMA journal_mode = DELETE").fetchone()


class PythonDbForRustTest(unittest.TestCase):
    """Writes a Python-created hub.db for the Rust check described in the lane notes."""

    def test_build(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ca-pydb-") as tmp:
            build_python_seeded_hub(Path(tmp))
            self.assertFalse(Path(tmp, "hub.db-wal").exists())
            with closing(g.read_connection(Path(tmp) / "hub.db")) as conn:
                self.assertEqual(audit.verify_audit_chain(conn), 4)
                self.assertEqual(conn.execute("PRAGMA journal_mode").fetchone()[0], "delete")

    @unittest.skipUnless(os.environ.get(PY_DB_OUT), f"set {PY_DB_OUT}=<dir> to write <dir>/hub.db")
    def test_write_for_rust(self) -> None:
        out = Path(os.environ[PY_DB_OUT]).expanduser().resolve()
        home = Path.home().resolve()
        for real in (home / ".coding-assistants", home / "RoguePlay-Data"):
            if out == real or real in out.parents:
                self.fail(f"{PY_DB_OUT} must not point into {real}")
        if (out / "hub.db").exists():
            self.fail(f"{out / 'hub.db'} exists; use an empty directory")
        build_python_seeded_hub(out)
        print(f"\nwrote {out / 'hub.db'}")


if __name__ == "__main__":
    unittest.main()
