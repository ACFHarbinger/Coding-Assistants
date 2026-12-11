"""Cloud adapters and auth helpers over ``ScriptedTransport`` (ports of the Rust
``google.rs``, ``firebase_tests.rs``, ``supabase_tests.rs``, ``onedrive_tests.rs``,
``dropbox_tests.rs`` and ``*_auth.rs`` tests). No network: every reply is scripted."""

from __future__ import annotations

import os
from pathlib import Path

from test_sync_support import SyncCase

from src.agents.sync import auth, credentials
from src.agents.sync.drive import ReplicaAdvance, ReplicaPut
from src.agents.sync.dropbox import DropboxStorage, parse_entry_list
from src.agents.sync.errors import SyncError, precondition
from src.agents.sync.firebase import FirebaseStorage, parse_object_list as firebase_list
from src.agents.sync.google import GoogleDrive, parse_file_list
from src.agents.sync.onedrive import OneDriveStorage, parse_object, parse_object_list as onedrive_list
from src.agents.sync.supabase import SupabaseStorage, parse_object_list as supabase_list
from src.agents.sync.transport import HttpResponse, ScriptedTransport
from src.agents.sync.types import device_prefix, generate_device_id, replica_prefix

SYNC_SRC = Path(__file__).resolve().parents[1] / "src" / "agents" / "sync"
FORBIDDEN_KEY_NAME = "cloud-sync" + "." + "key"


def blob(seed: int) -> str:
    return f"{seed:064x}"


def ok(body: bytes | str = b"", etag: str | None = None, status: int = 200) -> HttpResponse:
    return HttpResponse(status, etag, body.encode() if isinstance(body, str) else body)


def status(code: int, body: bytes = b"") -> HttpResponse:
    return HttpResponse(code, None, body)


def secret_free(test: SyncCase, lines: list[str]) -> None:
    for line in lines:
        for needle in ("Bearer", "ya29", "access_token", FORBIDDEN_KEY_NAME):
            test.assertNotIn(needle, line)


class TransportTest(SyncCase):
    needs_worker = False

    def test_record_format_and_authorization_never_recorded(self) -> None:
        transport = ScriptedTransport([ok("x")])
        transport.send("POST", "https://h/p", [("Authorization", "Bearer ya29.secret"), ("If-Match", '"e"')], b"body")
        self.assertEqual(transport.recorded,
                         ['POST https://h/p headers=["Authorization", "If-Match"] extra=["If-Match:\\"e\\""] body=body'])
        with self.assertRaisesRegex(SyncError, "^google drive request failed$"):
            transport.send("GET", "https://h/p", [], None)
        transport.responses.append(ok())
        transport.send("PUT", "https://h/q", [], b"\xff\xfe")
        self.assertTrue(transport.recorded[-1].endswith("body="))


class GoogleDriveTest(SyncCase):
    needs_worker = False

    def drive(self, responses: list[HttpResponse]) -> GoogleDrive:
        return GoogleDrive(ScriptedTransport(responses), {replica_prefix(): "folder1"})

    def test_parse_file_list_keeps_hashed_names_only(self) -> None:
        body = ('{"files": [{"id": "g1", "name": "' + "a" * 64 + '", "size": "4", "etag": "e1"},'
                ' {"id": "g2", "name": "journals/claude.md", "size": "9", "etag": "e2"}]}').encode()
        files = parse_file_list(body)
        self.assertEqual([(f.google_id, f.object.size, f.object.etag) for f in files], [("g1", 4, "e1")])
        with self.assertRaisesRegex(SyncError, "^google drive list is not json$"):
            parse_file_list(b'{"files": [{"name": "x"}]}')

    def test_repr_and_errors_omit_tokens(self) -> None:
        self.assertEqual(repr(GoogleDrive(ScriptedTransport(), {})), "GoogleDrive(***)")
        with self.assertRaisesRegex(SyncError, "^unknown drive folder prefix$"):
            GoogleDrive(ScriptedTransport(), {}).list(replica_prefix())

    def test_list_and_put_use_appdata_and_hashed_names(self) -> None:
        listed, created = blob(0xAA), blob(0xBB)
        drive = self.drive([ok('{"files":[{"id":"g1","name":"%s","size":"3","etag":"e1"}]}' % listed),
                            ok('{"files":[]}'), ok('{"id":"g-new","name":"x"}'), ok(etag="e-new")])
        self.assertEqual([item.blob_id for item in drive.list(replica_prefix())], [listed])
        self.assertEqual(drive.put_if_unmodified(replica_prefix(), created, b"enc", None), "e-new")
        recorded = drive.transport.recorded
        self.assertTrue(any("appDataFolder" in line for line in recorded))
        self.assertTrue(any(created in line and "enc" not in line for line in recorded))
        self.assertIn('{"name":"%s","parents":["folder1"]}' % created, recorded[2])
        self.assertTrue(recorded[3].startswith(f"PATCH https://www.googleapis.com/upload/drive/v3/files/g-new?uploadType=media"))
        secret_free(self, recorded)

    def test_stale_etag_does_not_replace_and_412_is_precondition(self) -> None:
        stale = self.drive([ok('{"files":[{"id":"g1","name":"%s","size":"3","etag":"old"}]}' % blob(0xCC))])
        with self.assertRaises(SyncError) as caught:
            stale.put_if_unmodified(replica_prefix(), blob(0xCC), b"x", "nope")
        self.assertEqual(caught.exception, precondition())
        refused = self.drive([status(412)])
        with self.assertRaises(SyncError) as caught:
            refused.put_if_unmodified(replica_prefix(), blob(0xDD), b"x", None)
        self.assertEqual(caught.exception, precondition())

    def test_delete_sends_if_match(self) -> None:
        drive = self.drive([ok('{"files":[{"id":"g9","name":"%s","etag":"e9"}]}' % blob(1)), ok(status=204)])
        drive.delete_if_match(blob(1), "e9")
        self.assertEqual(drive.transport.recorded[-1],
                         'DELETE https://www.googleapis.com/drive/v3/files/g9 headers=["If-Match"] extra=["If-Match:e9"] body=')


BUCKET = "ca-private.appspot.com"


class FirebaseTest(SyncCase):
    needs_worker = False

    def test_parse_object_list_keeps_hashed_names_only(self) -> None:
        body = ('{"items": [{"name": "replica/' + "a" * 64 + '", "generation": "1", "size": "4"},'
                ' {"name": "journals/claude.md", "generation": "2", "size": "9"}]}').encode()
        files = firebase_list(body)
        self.assertEqual([(f.object.blob_id, f.object.etag, f.object.size) for f in files], [("a" * 64, "1", 4)])
        self.assertEqual(firebase_list(b'{"items":[{"name":"%s","generation":7,"size":5}]}' % blob(2).encode())[0].object.etag, "7")

    def test_repr_and_bucket_rules(self) -> None:
        self.assertEqual(repr(FirebaseStorage(ScriptedTransport(), BUCKET)), "FirebaseStorage(***)")
        for bad in ("", "..", "a/b", "a b"):
            with self.subTest(bad=bad), self.assertRaisesRegex(SyncError, "^firebase storage bucket is invalid$"):
                FirebaseStorage(ScriptedTransport(), bad)

    def test_list_and_put_use_private_bucket_prefix_and_hashed_names(self) -> None:
        listed, created = blob(0xAA), blob(0xBB)
        storage = FirebaseStorage(ScriptedTransport([
            ok('{"items":[{"name":"replica/%s","generation":"1","size":"3"}]}' % listed), status(404),
            ok('{"name":"replica/%s","generation":"2","size":"3"}' % created)]), BUCKET)
        self.assertEqual([item.blob_id for item in storage.list(replica_prefix())], [listed])
        self.assertEqual(storage.put_if_unmodified(replica_prefix(), created, b"\xff\xfe\x01", None), "2")
        recorded = storage.transport.recorded
        self.assertTrue(any("firebasestorage.googleapis.com" in line and BUCKET in line for line in recorded))
        self.assertIn("x-goog-if-generation-match:0", recorded[-1])
        self.assertTrue(all("enc" not in line for line in recorded))
        secret_free(self, recorded)

    def test_stale_generation_412_and_failed_put_keeps_device_objects(self) -> None:
        stale = FirebaseStorage(ScriptedTransport([ok('{"name":"replica/%s","generation":"old","size":"3"}' % blob(0xCC))]), BUCKET)
        with self.assertRaises(SyncError) as caught:
            stale.put_if_unmodified(replica_prefix(), blob(0xCC), b"\xff", "nope")
        self.assertEqual(caught.exception, precondition())
        prefix = device_prefix(generate_device_id())
        storage = FirebaseStorage(ScriptedTransport([
            status(404), status(412), ok('{"items":[{"name":"%s%s","generation":"9","size":"1"}]}' % (prefix, blob(0x22)))]),
            BUCKET)
        with self.assertRaises(SyncError) as caught:
            storage.advance_replica(ReplicaAdvance([ReplicaPut(replica_prefix(), blob(0x11), b"\xff\xfe")], prefix))
        self.assertEqual(caught.exception, precondition())
        self.assertFalse(any(line.startswith("DELETE") for line in storage.transport.recorded))
        self.assertEqual([item.blob_id for item in storage.list(prefix)], [blob(0x22)])


ORIGIN, SUPA_BUCKET = "https://example.supabase.co", "ca-sync"


def supa_item(name: str, etag: str) -> str:
    return '[{"name":"%s","metadata":{"eTag":"%s","size":3}}]' % (name, etag)


class SupabaseTest(SyncCase):
    needs_worker = False

    def test_private_bucket_uses_hashed_names_and_no_secrets(self) -> None:
        listed, created = blob(0xAA), blob(0xBB)
        storage = SupabaseStorage(ScriptedTransport([
            ok(supa_item(f"replica/{listed}", "v1")), ok(b"[]"), ok(etag="v2", status=201),
            ok(supa_item(f"replica/{created}", "v2"))]), ORIGIN, SUPA_BUCKET)
        self.assertEqual(storage.list(replica_prefix())[0].blob_id, listed)
        self.assertEqual(storage.put_if_unmodified(replica_prefix(), created, b"\xff", None), "v2")
        recorded = storage.transport.recorded
        self.assertTrue(all("example.supabase.co" in line or "POST" in line for line in recorded))
        self.assertTrue(any(f"/object/{SUPA_BUCKET}/replica/{created}" in line and "x-upsert" in line
                            and "%2F" not in line for line in recorded))
        self.assertIn('body={"prefix":"replica/"}', recorded[0])
        secret_free(self, recorded)

    def test_list_keeps_hashed_names_only(self) -> None:
        hashed = blob(0xAA)
        body = ('[{"name":"replica/%s","metadata":{"eTag":"1","size":4}},'
                '{"name":"journals/claude.md","metadata":{"eTag":"2","size":9}}]' % hashed).encode()
        files = supabase_list(body)
        self.assertEqual([(f.object.blob_id, f.name) for f in files], [(hashed, f"replica/{hashed}")])
        with self.assertRaisesRegex(SyncError, "^supabase storage list is not json$"):
            supabase_list(b'{"name":"x"}')

    def test_409_is_precondition_stale_etag_and_failed_put(self) -> None:
        storage = SupabaseStorage(ScriptedTransport([ok(b"[]"), status(409, b'{"message":"secret-token"}')]),
                                  ORIGIN, SUPA_BUCKET)
        with self.assertRaises(SyncError) as caught:
            storage.put_if_unmodified(replica_prefix(), blob(0xDD), b"\xff", None)
        self.assertEqual(caught.exception, precondition())
        self.assertNotIn("secret-token", str(caught.exception))
        stale = SupabaseStorage(ScriptedTransport([ok(supa_item(f"replica/{blob(0xCC)}", "old"))]), ORIGIN, SUPA_BUCKET)
        with self.assertRaises(SyncError):
            stale.put_if_unmodified(replica_prefix(), blob(0xCC), b"\x01", "stale")
        self.assertEqual(len(stale.transport.recorded), 1)
        failing = SupabaseStorage(ScriptedTransport([ok(b"[]"), status(409)]), ORIGIN, SUPA_BUCKET)
        with self.assertRaises(SyncError):
            failing.advance_replica(ReplicaAdvance([ReplicaPut(replica_prefix(), blob(0x11), b"\x01")],
                                                   device_prefix(generate_device_id())))
        self.assertFalse(any(line.startswith("DELETE") for line in failing.transport.recorded))

    def test_rejects_unsafe_bucket_and_origin(self) -> None:
        with self.assertRaisesRegex(SyncError, "^supabase project url must use https$"):
            SupabaseStorage(ScriptedTransport(), "http://example", SUPA_BUCKET)
        with self.assertRaisesRegex(SyncError, "^supabase storage bucket is invalid$"):
            SupabaseStorage(ScriptedTransport(), ORIGIN, "a/b")
        self.assertEqual(repr(SupabaseStorage(ScriptedTransport(), ORIGIN, SUPA_BUCKET)), "SupabaseStorage(***)")


def od_item(name: str, etag: str) -> str:
    return '{"name":"%s","eTag":"\\"%s\\"","size":3}' % (name, etag)


class OneDriveTest(SyncCase):
    needs_worker = False

    def test_list_keeps_hashed_names_and_preserves_graph_etag(self) -> None:
        hashed = blob(0xAA)
        body = ('{"value":[{"name":"%s","eTag":"1","size":4},{"name":"claude.md","eTag":"2","size":9}]}' % hashed).encode()
        self.assertEqual([f.object.blob_id for f in onedrive_list(body, "replica/")], [hashed])
        parsed = parse_object(od_item(blob(0xAB), "v1").encode(), f"replica/{blob(0xAB)}")
        self.assertEqual(parsed.object.etag, '"v1"')

    def test_private_app_folder_uses_hashed_names_and_no_secrets(self) -> None:
        listed, created = blob(0xAA), blob(0xBB)
        storage = OneDriveStorage(ScriptedTransport([
            ok('{"value":[%s]}' % od_item(listed, "v1")), status(404), ok(od_item(created, "v2"))]))
        self.assertEqual(storage.list(replica_prefix())[0].blob_id, listed)
        self.assertEqual(storage.put_if_unmodified(replica_prefix(), created, b"\xff", None), '"v2"')
        recorded = storage.transport.recorded
        self.assertTrue(any("graph.microsoft.com" in line and "special/approot" in line and created in line
                            and line.startswith("PUT") and "%2F" not in line and "If-None-Match:*" in line
                            for line in recorded))
        secret_free(self, recorded)

    def test_stale_412_and_failed_put(self) -> None:
        stale = OneDriveStorage(ScriptedTransport([ok(od_item(blob(0xCC), "old"))]))
        with self.assertRaises(SyncError):
            stale.put_if_unmodified(replica_prefix(), blob(0xCC), b"\x01", "stale")
        self.assertEqual(len(stale.transport.recorded), 1)
        refused = OneDriveStorage(ScriptedTransport([status(404), status(412, b'{"error":"secret-token"}')]))
        with self.assertRaises(SyncError) as caught:
            refused.put_if_unmodified(replica_prefix(), blob(0xDD), b"\xff", None)
        self.assertEqual(caught.exception, precondition())
        failing = OneDriveStorage(ScriptedTransport([status(404), status(409)]))
        with self.assertRaises(SyncError):
            failing.advance_replica(ReplicaAdvance([ReplicaPut(replica_prefix(), blob(0x11), b"\x01")],
                                                   device_prefix(generate_device_id())))
        self.assertFalse(any(line.startswith("DELETE") for line in failing.transport.recorded))
        self.assertEqual(repr(failing), "OneDriveStorage(***)")

    def test_get_uses_search_result_item_id_for_nested_object(self) -> None:
        found = blob(0xEE)
        search = ('{"value":[{"id":"opaque-item-id","name":"%s","eTag":"v1","size":3,'
                  '"parentReference":{"path":"/drive/root:/Apps/Coding Assistants/replica"}}]}' % found)
        storage = OneDriveStorage(ScriptedTransport([ok(search), ok(b"\xff")]))
        self.assertEqual(storage.get(found), b"\xff")
        self.assertTrue(any("items/opaque-item-id/content" in line for line in storage.transport.recorded))
        self.assertTrue(all("Coding Assistants" not in line for line in storage.transport.recorded))


def db_entry(path: str, rev: str) -> str:
    name = path.rsplit("/", 1)[-1]
    return '{".tag":"file","name":"%s","path_display":"%s","rev":"%s","size":3}' % (name, path, rev)


class DropboxTest(SyncCase):
    needs_worker = False

    def test_list_keeps_hashed_names_only(self) -> None:
        hashed = blob(0xAA)
        body = ('{"entries":[%s,{".tag":"file","name":"claude.md","path_display":"/journals/claude.md",'
                '"rev":"2","size":9},{".tag":"folder","name":"%s"}]}' % (db_entry(f"/replica/{hashed}", "1"), blob(3)))
        self.assertEqual([f.object.blob_id for f in parse_entry_list(body.encode())], [hashed])

    def test_private_app_folder_uses_hashed_names_and_no_secrets(self) -> None:
        listed, created = blob(0xAA), blob(0xBB)
        storage = DropboxStorage(ScriptedTransport([
            ok('{"entries":[%s]}' % db_entry(f"/replica/{listed}", "v1")), status(409),
            ok(db_entry(f"/replica/{created}", "v2"))]))
        self.assertEqual(storage.list(replica_prefix())[0].blob_id, listed)
        self.assertEqual(storage.put_if_unmodified(replica_prefix(), created, b"\xff", None), "v2")
        recorded = storage.transport.recorded
        self.assertIn('body={"path":"/replica","recursive":false}', recorded[0])
        upload = recorded[-1]
        self.assertTrue(upload.startswith("POST https://content.dropboxapi.com/2/files/upload"))
        self.assertIn('Dropbox-API-Arg:{\\"autorename\\":false,\\"mode\\":\\"add\\",\\"path\\":\\"/replica/%s\\"}'
                      % created, upload)
        secret_free(self, recorded)

    def test_stale_409_and_failed_put(self) -> None:
        stale = DropboxStorage(ScriptedTransport([ok(db_entry(f"/replica/{blob(0xCC)}", "old"))]))
        with self.assertRaises(SyncError):
            stale.put_if_unmodified(replica_prefix(), blob(0xCC), b"\x01", "stale")
        self.assertEqual(len(stale.transport.recorded), 1)
        refused = DropboxStorage(ScriptedTransport([status(409), status(409, b'{"error_summary":"secret-token"}')]))
        with self.assertRaises(SyncError) as caught:
            refused.put_if_unmodified(replica_prefix(), blob(0xDD), b"\xff", None)
        self.assertEqual(caught.exception, precondition())
        self.assertNotIn("secret-token", str(caught.exception))
        failing = DropboxStorage(ScriptedTransport([status(409), status(409)]))
        with self.assertRaises(SyncError):
            failing.advance_replica(ReplicaAdvance([ReplicaPut(replica_prefix(), blob(0x11), b"\x01")],
                                                   device_prefix(generate_device_id())))
        self.assertFalse(any("delete_v2" in line for line in failing.transport.recorded))
        self.assertEqual(repr(failing), "DropboxStorage(***)")

    def test_update_mode_and_delete_use_rev_preconditions(self) -> None:
        found = blob(0xEE)
        path = f"/replica/{found}"
        storage = DropboxStorage(ScriptedTransport([ok(db_entry(path, "r1")), ok(db_entry(path, "r2")),
                                                    ok('{"entries":[%s]}' % db_entry(path, "r2")), ok()]))
        self.assertEqual(storage.put_if_unmodified(replica_prefix(), found, b"\x01", "r1"), "r2")
        self.assertIn('\\"mode\\":{\\".tag\\":\\"update\\",\\"update\\":\\"r1\\"}', storage.transport.recorded[1])
        storage.delete_if_match(found, "r2")
        self.assertIn('delete_v2', storage.transport.recorded[-1])
        self.assertIn('body={"parent_rev":"r2","path":"%s"}' % path, storage.transport.recorded[-1])


class AuthTest(SyncCase):
    needs_worker = False

    def test_token_parsers_redact_and_hide_bodies(self) -> None:
        google = auth.google_parse_access_token('{"access_token":"ya29.secret-access","expires_in":3600}')
        self.assertEqual((google.expose(), repr(google)), ("ya29.secret-access", "SecretString(***)"))
        with self.assertRaises(SyncError) as caught:
            auth.google_parse_access_token("not-json")
        self.assertEqual(str(caught.exception), "google token response is not json")
        camel = auth.firebase_parse_id_token('{"idToken":"eyJhbGciOi.secret-id","refreshToken":"keep-out"}')
        snake = auth.firebase_parse_id_token('{"id_token":"snake.secret-id"}')
        self.assertEqual((camel.expose(), snake.expose()), ("eyJhbGciOi.secret-id", "snake.secret-id"))
        with self.assertRaises(SyncError) as caught:
            auth.firebase_parse_id_token("not-json-eyJhbGciOi.secret-id")
        self.assertNotIn("secret-id", str(caught.exception))
        for parse, name in ((auth.supabase_parse_access_token, "supabase auth response"),
                            (auth.onedrive_parse_access_token, "onedrive token response"),
                            (auth.dropbox_parse_access_token, "dropbox token response")):
            with self.subTest(name=name):
                self.assertEqual(repr(parse('{"access_token":"secret"}')), "SecretString(***)")
                self.assertEqual(parse('{"accessToken":" secret "}').expose(), "secret")
                with self.assertRaises(SyncError) as caught:
                    parse("secret")
                self.assertEqual(str(caught.exception), f"{name} is not json")
                with self.assertRaises(SyncError) as caught:
                    parse('{"access_token":"  "}')
                self.assertEqual(str(caught.exception), f"{name} missing access token")

    def test_token_forms(self) -> None:
        self.assertEqual(auth.google_token_request_form("re fresh/+", "client", "cs"),
                         "grant_type=refresh_token&refresh_token=re+fresh%2F%2B&client_id=client&client_secret=cs")
        self.assertEqual(auth.firebase_token_request_form("refresh-secret"),
                         "grant_type=refresh_token&refresh_token=refresh-secret")
        form = auth.onedrive_token_request_form("refresh-secret", "client-id")
        self.assertTrue(form.endswith("&scope=offline_access+Files.ReadWrite.AppFolder"))
        self.assertNotIn("cloud-sync", form)
        self.assertEqual(auth.TOKEN_URL, "https://oauth2.googleapis.com/token")
        self.assertEqual(auth.ONEDRIVE_TOKEN_URL, "https://login.microsoftonline.com/common/oauth2/v2.0/token")

    def test_project_url_is_https_origin_only(self) -> None:
        self.assertEqual(auth.parse_project_url(" https://example.supabase.co "), "https://example.supabase.co")
        for bad in ("http://example.supabase.co", "https://user@example.supabase.co",
                    "https://example.supabase.co/path", "https://example.supabase.co?key=no", "https://"):
            with self.subTest(bad=bad), self.assertRaises(SyncError):
                auth.parse_project_url(bad)

    def test_credentials_backend_then_environment_and_presence_only_accounts(self) -> None:
        self.assertIsNone(auth.firebase_account())
        os.environ[auth.DROPBOX_ACCESS_TOKEN_KEY] = "from-env"
        self.assertEqual(auth.dropbox_resolve_access_token().expose(), "from-env")
        credentials.set_backend(lambda key: {"DROPBOX_ACCESS_TOKEN": "from-backend", "FIREBASE_REFRESH_TOKEN": ""}.get(key))
        self.assertEqual(auth.dropbox_resolve_access_token().expose(), "from-backend")
        self.assertIsNone(auth.firebase_account())  # empty backend value and no env value
        os.environ[auth.FIREBASE_REFRESH_TOKEN_KEY] = "refresh"
        account = auth.firebase_account()
        self.assertEqual(account, {"provider": "firebase", "label": "owner", "source": "auth"})
        self.assertEqual(auth.dropbox_account()["provider"], "dropbox")
        credentials.set_backend(lambda key: (_ for _ in ()).throw(RuntimeError("keyring down")))
        self.assertEqual(auth.dropbox_resolve_access_token().expose(), "from-env")
        os.environ[auth.SUPABASE_URL_KEY] = "http://bad"
        self.assertIsNone(auth.supabase_resolve_url())

    def test_adapter_sources_never_name_the_replica_key(self) -> None:
        for name in ("auth.py", "transport.py", "google.py", "firebase.py", "supabase.py", "onedrive.py",
                     "dropbox.py", "credentials.py"):
            text = (SYNC_SRC / name).read_text()
            self.assertNotIn(FORBIDDEN_KEY_NAME, text, name)
            self.assertNotIn("KeyEnvelope", text, name)
            self.assertNotIn("wrap" + "ping", text, name)
