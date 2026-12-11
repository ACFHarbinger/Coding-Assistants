"""A2A webhook configs and the notifier.

Ports ``crates/hub/src/a2a/tests.rs`` and ``review_tests.rs``; each test names its source.
Webhooks are sinks on 127.0.0.1 port 0. Tests that store a webhook credential use the file
vault, which the keyring worker encrypts, so they need ``CA_WORKER_PYTHON``.
"""

from __future__ import annotations

import json
import os
import queue
import socket
import threading
import time
import unittest
from unittest import mock

from src.agents import secret
from src.agents.a2a import a2a_task_state, notifier, push, rpc, task_result
from src.agents.listeners import sockets
from src.agents.store import open_hub
from src.agents.store.errors import StoreError
from src.agents.store.tasks import advance_task, cancel_task, create_task
from src.agents.store.tasks_steps import parse_step
from src.agents.store.wakes import set_wake_policy
from support import TempHome
from test_secret_support import SecretEnv, needs_worker

NO_RETRY = ()


def running_task(hub) -> dict:
    set_wake_policy(hub, {"default_requires_human_gate": False, "allow_auto_wake": True})
    task = create_task(hub, "push test", None, [parse_step({"agent": "worker", "instruction": "do the thing"})], 4,
                       False)
    return advance_task(hub, task["id"], "worker", None)


def call(hub, method: str, params: object, id_: object = 1) -> dict:
    response = rpc.handle_push_rpc(hub, method, params, id_)
    assert response is not None
    return response


def set_rpc(hub, task_id: str, url: str) -> dict:
    return call(hub, "tasks/pushNotificationConfig/set",
                {"taskId": task_id, "pushNotificationConfig": {"url": url, "token": "echo-1"}})


def closed_port() -> int:
    """A loopback port nothing listens on."""
    sock = sockets.listen("127.0.0.1", 0)
    port = sock.getsockname()[1]
    sock.close()
    return port


def webhook_sink(expected: int, status: bytes = b"200 OK") -> tuple[str, queue.Queue, socket.socket]:
    """``tests.rs`` ``webhook_sink``: captures (head, body) of ``expected`` requests."""
    listener = sockets.listen("127.0.0.1", 0)
    listener.settimeout(15)
    url = f"http://127.0.0.1:{listener.getsockname()[1]}/hook"
    got: queue.Queue = queue.Queue()

    def run() -> None:
        for _ in range(expected):
            try:
                conn, _ = listener.accept()
            except OSError:
                return
            with conn:
                conn.settimeout(5)
                raw = b""
                while not raw.endswith(b"\r\n\r\n"):
                    byte = conn.recv(1)
                    if not byte:
                        return
                    raw += byte
                head = raw.decode("utf-8", "replace")
                length = 0
                for line in head.split("\r\n"):
                    name, _, value = line.partition(":")
                    if name.strip().lower() == "content-length":
                        length = int(value.strip())
                body = b""
                while len(body) < length:
                    body += conn.recv(length - len(body))
                conn.sendall(b"HTTP/1.1 " + status + b"\r\nContent-Length: 0\r\n\r\n")
                got.put((head, body.decode("utf-8", "replace")))

    threading.Thread(target=run, daemon=True).start()
    return url, got, listener


class CallbackUrls(unittest.TestCase):
    def test_callback_url_validation(self) -> None:
        # tests.rs callback_url_validation
        push.validate_callback_url("http://127.0.0.1:9000/hook")
        push.validate_callback_url("https://agent.example.com/a2a")
        push.validate_callback_url("HTTP://Example.com")
        for bad in ("", "file:///etc/passwd", "gopher://x/", "http://", "http://user:pass@127.0.0.1:9/", "not a uri"):
            with self.assertRaises(ValueError, msg=bad):
                push.validate_callback_url(bad)
        with self.assertRaises(ValueError):
            push.validate_callback_url("http://h/" + "x" * 3000)

    def test_refusal_texts(self) -> None:
        cases = {
            "": "callback url must not be empty",
            "   ": "callback url must not be empty",
            "ftp://example.invalid/hook": "callback url must use http or https",
            "/relative": "callback url must use http or https",
            "http://user:pw@127.0.0.1:9/hook": "callback url must not embed userinfo credentials",
            "not a uri": "callback url is not a valid URI",
            "http://h/" + "x" * 3000: "callback url exceeds 2048 chars",
        }
        for url, text in cases.items():
            with self.subTest(url=url[:40]):
                with self.assertRaises(ValueError) as caught:
                    push.validate_callback_url(url)
                self.assertEqual(str(caught.exception), text)

    def test_ids_fit_a_secret_store_key(self) -> None:
        self.assertTrue(push.is_valid_id("cfg-1_a.b"))
        for bad in ("", "bad id!", "x" * 65, "é"):
            self.assertFalse(push.is_valid_id(bad))
        self.assertEqual(push.vault_key_for("t", "c"), "a2a.push.t.c")


class ConfigStore(TempHome):
    def test_config_store_crud_round_trip(self) -> None:
        # tests.rs config_store_crud_round_trip
        with open_hub() as hub:
            task = running_task(hub)
            data_dir = hub.data_dir

        def add(configs: push.PushConfigStore) -> None:
            self.assertEqual(configs.count_for_task(task["id"]), 0)
            configs.upsert(push.entry(task["id"], "c1", "http://127.0.0.1:1/", "now"))

        push.update_store(data_dir, add)
        reopened = push.PushConfigStore.open(data_dir)
        self.assertEqual(reopened.count_for_task(task["id"]), 1)
        self.assertEqual(reopened.find(task["id"], "c1")["url"], "http://127.0.0.1:1/")

        def remove(configs: push.PushConfigStore) -> None:
            self.assertIsNotNone(configs.remove(task["id"], "c1"))
            self.assertIsNone(configs.remove(task["id"], "c1"))

        push.update_store(data_dir, remove)
        self.assertEqual(push.PushConfigStore.open(data_dir).configs(), [])

    def test_file_is_serde_pretty_json_in_field_order(self) -> None:
        with open_hub() as hub:
            data_dir = hub.data_dir
        push.update_store(data_dir, lambda c: c.upsert(push.entry("t", "c", "http://h/", "now", token="tok")))
        text = (data_dir / push.PUSH_CONFIG_FILE).read_text(encoding="utf-8")
        self.assertEqual(text, '{\n  "configs": [\n    {\n      "task_id": "t",\n      "config_id": "c",\n'
                               '      "url": "http://h/",\n      "token": "tok",\n      "auth_schemes": [],\n'
                               '      "has_credentials": false,\n      "enabled": true,\n'
                               '      "created_at": "now",\n      "last_notified_state": null\n    }\n  ]\n}')
        self.assertFalse((data_dir / (push.PUSH_CONFIG_FILE + ".tmp")).exists())

    def test_defaults_fill_missing_fields_and_bad_files_are_refused(self) -> None:
        with open_hub() as hub:
            data_dir = hub.data_dir
        path = data_dir / push.PUSH_CONFIG_FILE
        path.write_text('{"configs":[{"task_id":"t","config_id":"c","url":"u","created_at":"x"}]}', encoding="utf-8")
        item = push.PushConfigStore.open(data_dir).find("t", "c")
        self.assertEqual((item["token"], item["auth_schemes"], item["has_credentials"], item["enabled"]),
                         (None, [], False, True))
        path.write_text("{}", encoding="utf-8")
        self.assertEqual(push.PushConfigStore.open(data_dir).configs(), [])
        path.write_text("[1]", encoding="utf-8")
        with self.assertRaisesRegex(StoreError, "^invalid argument: a2a push configs: "):
            push.PushConfigStore.open(data_dir)
        path.write_bytes(b"\xff")
        with self.assertRaisesRegex(StoreError, "valid UTF-8"):
            push.PushConfigStore.open(data_dir)

    def test_a_failed_mutation_saves_nothing(self) -> None:
        with open_hub() as hub:
            data_dir = hub.data_dir

        def fail(configs: push.PushConfigStore) -> None:
            configs.upsert(push.entry("t", "c", "http://h/", "now"))
            raise StoreError("invalid", "stop")

        with self.assertRaises(StoreError):
            push.update_store(data_dir, fail)
        self.assertFalse((data_dir / push.PUSH_CONFIG_FILE).exists())


class Verbs(TempHome):
    def test_set_get_list_delete_round_trip(self) -> None:
        # tests.rs set_get_list_delete_round_trip
        with open_hub() as hub:
            task = running_task(hub)
            result = set_rpc(hub, task["id"], "http://127.0.0.1:9100/hook")
            self.assertNotIn("error", result)
            config = result["result"]["pushNotificationConfig"]
            self.assertEqual(config["url"], "http://127.0.0.1:9100/hook")
            self.assertEqual(config["token"], "echo-1")
            config_id = config["id"]
            self.assertEqual(len(config_id), 32)  # Uuid::simple
            registry = push.PushConfigStore.open(hub.data_dir)
            self.assertEqual(registry.find(task["id"], config_id)["last_notified_state"], "working")
            got = call(hub, "tasks/pushNotificationConfig/get", {"id": task["id"]}, 2)
            self.assertEqual(got["result"]["pushNotificationConfig"]["id"], config_id)
            listed = call(hub, "tasks/pushNotificationConfig/list", {"taskId": task["id"]}, 3)
            self.assertEqual(len(listed["result"]), 1)
            deleted = call(hub, "tasks/pushNotificationConfig/delete",
                           {"id": task["id"], "pushNotificationConfigId": config_id}, 4)
            self.assertIsNone(deleted["result"])
            again = call(hub, "tasks/pushNotificationConfig/delete",
                         {"id": task["id"], "pushNotificationConfigId": "gone"}, 5)
            self.assertIsNone(again["result"])
            missing = call(hub, "tasks/pushNotificationConfig/get", {"id": task["id"]}, 6)
            self.assertEqual(missing["error"]["code"], -32001)

    def test_set_validates_task_url_and_params(self) -> None:
        # tests.rs set_validates_task_url_and_params
        with open_hub() as hub:
            task = running_task(hub)
            self.assertEqual(set_rpc(hub, "no-such-task", "http://127.0.0.1:1/")["error"]["code"], -32001)
            self.assertEqual(set_rpc(hub, task["id"], "file:///etc/passwd")["error"]["code"], -32602)
            no_url = call(hub, "tasks/pushNotificationConfig/set", {"taskId": task["id"], "pushNotificationConfig": {}})
            self.assertEqual(no_url["error"]["code"], -32602)
            no_task_id = call(hub, "tasks/pushNotificationConfig/set",
                              {"pushNotificationConfig": {"url": "http://127.0.0.1:1/"}})
            self.assertEqual(no_task_id["error"]["code"], -32602)
            bad_task_id = set_rpc(hub, "bad id", "http://127.0.0.1:1/")
            self.assertEqual(bad_task_id["error"]["message"], "invalid task id")
            self.assertEqual(call(hub, "tasks/pushNotificationConfig/list", {"taskId": "nope"})["error"]["code"],
                             -32001)
        self.assertTrue(rpc.is_push_method("tasks/pushNotificationConfig/set"))
        self.assertTrue(rpc.is_push_method("DeleteTaskPushNotificationConfig"))
        self.assertFalse(rpc.is_push_method("tasks/get"))
        self.assertIsNone(rpc.handle_push_rpc(None, "tasks/get", {}, 1))  # type: ignore[arg-type]

    def test_v1_pascal_case_alias_and_resource_params(self) -> None:
        # tests.rs v1_pascal_case_alias_and_resource_params
        with open_hub() as hub:
            task = running_task(hub)
            result = call(hub, "CreateTaskPushNotificationConfig",
                          {"parent": f"tasks/{task['id']}", "config": {"url": "http://127.0.0.1:9101/hook"}})
            self.assertNotIn("error", result)
            config_id = result["result"]["pushNotificationConfig"]["id"]
            got = call(hub, "GetTaskPushNotificationConfig",
                       {"name": f"tasks/{task['id']}/pushNotificationConfigs/{config_id}"}, 2)
            self.assertEqual(got["result"]["pushNotificationConfig"]["id"], config_id)
            listed = call(hub, "ListTaskPushNotificationConfigs", {"parent": f"tasks/{task['id']}"}, 3)
            self.assertEqual(len(listed["result"]), 1)

    def test_a_null_push_notification_config_does_not_fall_back_to_config(self) -> None:
        # rpc.rs set_config: params.get("pushNotificationConfig").or_else(|| params.get("config"))
        # is Some(Null) for a present null, so "config" is never read.
        with open_hub() as hub:
            task = running_task(hub)
            result = call(hub, "tasks/pushNotificationConfig/set",
                          {"taskId": task["id"], "pushNotificationConfig": None,
                           "config": {"id": "c1", "url": "http://127.0.0.1:9/h"}}, 2)
            self.assertEqual(result, {"jsonrpc": "2.0", "id": 2,
                                      "error": {"code": -32602, "message": "callback url must not be empty"}})
            self.assertEqual(push.PushConfigStore.open(hub.data_dir).list_for_task(task["id"]), [])
            fallback = call(hub, "tasks/pushNotificationConfig/set",
                            {"taskId": task["id"], "config": {"id": "c1", "url": "http://127.0.0.1:9/h"}}, 3)
            self.assertEqual(fallback["result"]["pushNotificationConfig"]["id"], "c1")

    def test_per_task_limit(self) -> None:
        with open_hub() as hub:
            task = running_task(hub)
            for _ in range(push.MAX_CONFIGS_PER_TASK):
                self.assertNotIn("error", set_rpc(hub, task["id"], "http://127.0.0.1:1/hook"))
            over = set_rpc(hub, task["id"], "http://127.0.0.1:1/hook")
        self.assertEqual(over["error"], {"code": -32000,
                                         "message": "invalid argument: per-task push config limit (10) reached"})

    def test_status_event_mirrors_tasks_get_shape(self) -> None:
        # tests.rs status_event_mirrors_tasks_get_shape
        with open_hub() as hub:
            task = running_task(hub)
            event = notifier.status_event(hub, task)
        self.assertEqual(event["status"]["state"], a2a_task_state("running"))
        self.assertIs(event["final"], False)
        self.assertEqual(event["contextId"], task["id"])
        self.assertIsInstance(event["status"]["message"]["parts"][0]["text"], str)

    def test_interrupted_tasks_are_nonterminal_on_both_wire_surfaces(self) -> None:
        # review_tests.rs interrupted_tasks_are_nonterminal_on_both_wire_surfaces
        with open_hub() as hub:
            task = running_task(hub)
            for stored, wire in (("input_required", "input-required"), ("auth_required", "auth-required")):
                task = {**task, "status": stored}
                event = notifier.status_event(hub, task)
                self.assertEqual(event["status"]["state"], wire)
                self.assertIs(event["final"], False)
                self.assertEqual(task_result(hub, task, task["id"])["status"]["state"], wire)


class Delivery(TempHome):
    def setUp(self) -> None:
        super().setUp()
        # tick reads webhook credentials: never let it probe a real keychain.
        patcher = mock.patch.dict(os.environ, {"CA_SECRET_BACKEND": "file"})
        patcher.start()
        self.addCleanup(patcher.stop)
        quiet = mock.patch.object(notifier, "_log")
        quiet.start()
        self.addCleanup(quiet.stop)

    def test_tick_delivers_state_changes_once_and_skips_baseline(self) -> None:
        # tests.rs tick_delivers_state_changes_once_and_skips_baseline
        url, got, listener = webhook_sink(1)
        self.addCleanup(listener.close)
        with open_hub() as hub:
            task = running_task(hub)
            self.assertNotIn("error", set_rpc(hub, task["id"], url))
            notifier.tick(hub, backoffs=NO_RETRY)
            with self.assertRaises(queue.Empty):
                got.get(timeout=0.3)
            advance_task(hub, task["id"], "worker", None)
            notifier.tick(hub, backoffs=NO_RETRY)
            head, body = got.get(timeout=5)
            self.assertTrue(head.startswith("POST /hook HTTP/1.1"), head)
            self.assertIn("x-a2a-notification-token: echo-1", head.lower())
            self.assertIn("content-type: application/json", head.lower())
            event = json.loads(body)
            self.assertEqual(event["kind"], "status-update")
            self.assertEqual(event["taskId"], task["id"])
            self.assertEqual(event["status"]["state"], "completed")
            self.assertIs(event["final"], True)
            notifier.tick(hub, backoffs=NO_RETRY)
            with self.assertRaises(queue.Empty):
                got.get(timeout=0.3)

    def test_notifier_thread_posts_to_a_live_loopback_webhook(self) -> None:
        # tests.rs notifier_thread_posts_to_a_live_loopback_webhook
        url, got, listener = webhook_sink(1)
        self.addCleanup(listener.close)
        with open_hub() as hub:
            task = running_task(hub)
            self.assertNotIn("error", set_rpc(hub, task["id"], url))
            data_dir = hub.data_dir
        running = notifier.PushNotifier.start(data_dir, 0.05)
        self.addCleanup(running.stop)
        time.sleep(0.2)
        with open_hub() as hub:
            cancel_task(hub, task["id"])
        head, body = got.get(timeout=10)
        running.stop()
        self.assertTrue(head.startswith("POST /hook HTTP/1.1"), head)
        event = json.loads(body)
        self.assertEqual(event["status"]["state"], "canceled")
        self.assertIs(event["final"], True)

    def test_deliver_reports_non_2xx_and_transport_failures(self) -> None:
        # tests.rs deliver_reports_non_2xx_and_transport_failures
        url, _got, listener = webhook_sink(1, b"500 Boom")
        self.addCleanup(listener.close)
        with self.assertRaises(RuntimeError) as caught:
            notifier.deliver(url, None, None, {"k": "v"})
        self.assertIn("500", str(caught.exception))
        with self.assertRaises(RuntimeError):
            notifier.deliver(f"http://127.0.0.1:{closed_port()}/", None, None, {"k": "v"})

    def test_deliver_refuses_redirects_and_never_follows_location(self) -> None:
        # tests.rs deliver_refuses_redirects_and_never_follows_location
        dest = sockets.listen("127.0.0.1", 0)
        self.addCleanup(dest.close)
        dest.settimeout(0.5)
        redirect = sockets.listen("127.0.0.1", 0)
        self.addCleanup(redirect.close)
        dest_url = f"http://127.0.0.1:{dest.getsockname()[1]}/destination"

        def answer() -> None:
            conn, _ = redirect.accept()
            with conn:
                conn.recv(4096)
                conn.sendall(f"HTTP/1.1 302 Found\r\nLocation: {dest_url}\r\nContent-Length: 0\r\n\r\n".encode())

        threading.Thread(target=answer, daemon=True).start()
        url = f"http://127.0.0.1:{redirect.getsockname()[1]}/redirect"
        with self.assertRaises(RuntimeError) as caught:
            notifier.deliver(url, "secret-token", "Bearer secret-vault-token", {"status": "completed"})
        self.assertIn("302", str(caught.exception))
        with self.assertRaises(OSError):
            dest.accept()

    def test_transport_errors_do_not_expose_callback_path_or_query(self) -> None:
        # review_tests.rs transport_errors_do_not_expose_callback_path_or_query
        with self.assertRaises(RuntimeError) as caught:
            notifier.deliver(f"http://127.0.0.1:{closed_port()}/private?token=sensitive", None, None, {})
        self.assertNotIn("private", str(caught.exception))
        self.assertNotIn("sensitive", str(caught.exception))
        self.assertEqual(notifier.sanitized_target("http://h:1/private?token=sensitive"), "http://h:1")

    def test_missing_credential_never_sends_an_unauthenticated_notification(self) -> None:
        # review_tests.rs missing_credential_never_sends_an_unauthenticated_notification
        listener = sockets.listen("127.0.0.1", 0)
        self.addCleanup(listener.close)
        listener.setblocking(False)
        url = f"http://127.0.0.1:{listener.getsockname()[1]}/hook"
        with open_hub() as hub:
            task = running_task(hub)
            config_id = set_rpc(hub, task["id"], url)["result"]["pushNotificationConfig"]["id"]

            def mark(configs: push.PushConfigStore) -> None:
                configs.find(task["id"], config_id)["has_credentials"] = True

            push.update_store(hub.data_dir, mark)
            cancel_task(hub, task["id"])
            notifier.tick(hub, backoffs=NO_RETRY)
            with self.assertRaises(BlockingIOError):
                listener.accept()
            registry = push.PushConfigStore.open(hub.data_dir)
        self.assertEqual(registry.find(task["id"], config_id)["last_notified_state"], "working")

    def test_delivery_does_not_acknowledge_a_replaced_configuration(self) -> None:
        # review_tests.rs delivery_does_not_acknowledge_a_replaced_configuration
        listener = sockets.listen("127.0.0.1", 0)
        self.addCleanup(listener.close)
        listener.settimeout(10)
        url = f"http://127.0.0.1:{listener.getsockname()[1]}/hook"
        with open_hub() as hub:
            task = running_task(hub)
            config_id = set_rpc(hub, task["id"], url)["result"]["pushNotificationConfig"]["id"]
            data_dir = hub.data_dir

        def callback() -> None:
            conn, _ = listener.accept()
            with conn:
                conn.settimeout(5)
                head = b""
                while not head.endswith(b"\r\n\r\n"):
                    head += conn.recv(1)
                length = next(int(line.split(b":")[1]) for line in head.split(b"\r\n")
                              if line.lower().startswith(b"content-length"))
                body = b""
                while len(body) < length:
                    body += conn.recv(length - len(body))

                def replace(configs: push.PushConfigStore) -> None:
                    item = configs.find(task["id"], config_id)
                    item["created_at"] = "replacement-generation"
                    item["last_notified_state"] = "new-baseline"

                push.update_store(data_dir, replace)
                conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n")

        thread = threading.Thread(target=callback, daemon=True)
        thread.start()
        with open_hub() as hub:
            cancel_task(hub, task["id"])
            notifier.tick(hub, backoffs=NO_RETRY)
        thread.join(10)
        registry = push.PushConfigStore.open(data_dir)
        self.assertEqual(registry.find(task["id"], config_id)["last_notified_state"], "new-baseline")

    def test_failed_delivery_retries_then_still_moves_the_baseline(self) -> None:
        sleeps: list[float] = []
        with open_hub() as hub:
            task = running_task(hub)
            config_id = set_rpc(hub, task["id"], f"http://127.0.0.1:{closed_port()}/hook")[
                "result"]["pushNotificationConfig"]["id"]
            cancel_task(hub, task["id"])
            notifier.tick(hub, sleep=sleeps.append)
            registry = push.PushConfigStore.open(hub.data_dir)
        self.assertEqual(sleeps, [0.2, 1.0])
        self.assertEqual(registry.find(task["id"], config_id)["last_notified_state"], "canceled")


@needs_worker
class Credentials(SecretEnv):
    def test_credentials_live_in_the_vault_never_in_files_or_replies(self) -> None:
        # tests.rs credentials_live_in_the_vault_never_in_files_or_replies
        with open_hub() as hub:
            task = running_task(hub)
            result = call(hub, "tasks/pushNotificationConfig/set", {
                "taskId": task["id"],
                "pushNotificationConfig": {"url": "http://127.0.0.1:9102/hook",
                                           "authentication": {"schemes": ["Bearer"], "credentials": "whsec-ultra"}},
            })
            self.assertNotIn("error", result)
            config_id = result["result"]["pushNotificationConfig"]["id"]
            resolved = secret.resolve(push.vault_key_for(task["id"], config_id))
            self.assertEqual(resolved.expose(), "whsec-ultra")
            raw_file = (hub.data_dir / push.PUSH_CONFIG_FILE).read_text(encoding="utf-8")
            self.assertNotIn("whsec-ultra", raw_file)
            for method in ("tasks/pushNotificationConfig/get", "tasks/pushNotificationConfig/list"):
                self.assertNotIn("whsec-ultra", json.dumps(call(hub, method, {"id": task["id"]}, 2)))
            got = call(hub, "tasks/pushNotificationConfig/get", {"id": task["id"]}, 3)
            self.assertEqual(got["result"]["pushNotificationConfig"]["authentication"]["schemes"], ["Bearer"])
            deleted = call(hub, "tasks/pushNotificationConfig/delete", {"id": task["id"]}, 4)
            self.assertIsNone(deleted["result"])
            self.assertIsNone(secret.resolve(push.vault_key_for(task["id"], config_id)))

    def test_rejected_registration_does_not_write_a_vault_secret(self) -> None:
        # review_tests.rs rejected_registration_does_not_write_a_vault_secret
        with open_hub() as hub:
            task = running_task(hub)
            for _ in range(push.MAX_CONFIGS_PER_TASK):
                self.assertNotIn("error", set_rpc(hub, task["id"], "http://127.0.0.1:1/hook"))
            response = call(hub, "tasks/pushNotificationConfig/set", {
                "taskId": task["id"],
                "pushNotificationConfig": {"id": "overflow", "url": "http://127.0.0.1:1/hook",
                                           "authentication": {"schemes": ["Bearer"],
                                                              "credentials": "rejected-secret"}},
            })
            self.assertIn("error", response)
            self.assertIsNone(secret.resolve(push.vault_key_for(task["id"], "overflow")))

    def test_the_credential_goes_out_as_a_bearer(self) -> None:
        url, got, listener = webhook_sink(1)
        self.addCleanup(listener.close)
        with open_hub() as hub:
            task = running_task(hub)
            call(hub, "tasks/pushNotificationConfig/set", {
                "taskId": task["id"],
                "pushNotificationConfig": {"id": "c", "url": url,
                                           "authentication": {"schemes": ["Bearer"], "credentials": "whsec-out"}},
            })
            cancel_task(hub, task["id"])
            notifier.tick(hub, backoffs=NO_RETRY)
        head, _body = got.get(timeout=5)
        self.assertIn("authorization: bearer whsec-out", head.lower())

    def test_replacing_without_credentials_clears_the_old_one(self) -> None:
        with open_hub() as hub:
            task = running_task(hub)
            base = {"taskId": task["id"], "pushNotificationConfig": {"id": "c", "url": "http://127.0.0.1:1/hook"}}
            with_secret = json.loads(json.dumps(base))
            with_secret["pushNotificationConfig"]["authentication"] = {"credentials": "first"}
            call(hub, "tasks/pushNotificationConfig/set", with_secret)
            self.assertIsNotNone(secret.resolve(push.vault_key_for(task["id"], "c")))
            call(hub, "tasks/pushNotificationConfig/set", base)
            self.assertIsNone(secret.resolve(push.vault_key_for(task["id"], "c")))


if __name__ == "__main__":
    unittest.main()
