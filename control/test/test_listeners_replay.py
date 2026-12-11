"""tcp-auth.json and tcp-messages.json replayed over a live 127.0.0.1:0 socket (fix round 2).

test_listeners_wire checks the same fixtures at codec level; here every client request line,
every undecodable line and every authorize case goes through ``TcpServer`` as the phone would
send it, and the reply lines are compared byte for byte.
"""

from __future__ import annotations

import json
import os
from unittest import mock

from golden_support import load_fixture
from src.agents.listeners import tcp_auth, wire
from test_listeners_tcp import Client, ListenerCase

AUTH = load_fixture("wire", "tcp-auth.json")
MESSAGES = load_fixture("wire", "tcp-messages.json")
PAIRING_TOKEN = MESSAGES["client_requests"][0]["value"]["token"]


def line(text: str) -> bytes:
    return (text + "\n").encode("utf-8")


def invalid_request(serde_error: str) -> bytes:
    return line(json.dumps({"type": "Error", "message": f"Invalid request: {serde_error}"},
                           separators=(",", ":"), ensure_ascii=False))


class ReplayCase(ListenerCase):
    def audit_reasons(self, client: Client) -> list[dict]:
        from src.agents.store import open_hub
        from src.agents.store.audit import list_audit_events

        host, port = client.sock.getsockname()[:2]
        with open_hub() as hub:
            rows = [e for e in list_audit_events(hub.conn) if e["operation"] == AUTH["rejection"]["audit_operation"]]
        found = [json.loads(row["process_json"]) for row in rows]
        for row in rows:
            self.assertEqual(row["path"], AUTH["rejection"]["audit_path"])
        return [entry for entry in found if entry["peer"] == f"{host}:{port}"]

    def assert_rejected(self, client: Client, reason: str) -> None:
        self.assertEqual(client.raw(), line(AUTH["rejection"]["response_line"]))
        self.assertEqual(client.raw(), b"")  # connection_closed_after
        self.assertEqual([entry["reason"] for entry in self.audit_reasons(client)], [reason])


class ClientRequestReplayTest(ReplayCase):
    def test_every_client_request_line_decodes_on_the_socket_as_recorded(self) -> None:
        decoded: list[dict] = []
        real = wire.decode_request

        def recording(text: str) -> dict:
            request = real(text)
            decoded.append(request)
            return request

        with mock.patch.dict(os.environ, {"CA_TCP_AUTH_TOKEN": PAIRING_TOKEN}), \
                mock.patch.object(wire, "decode_request", recording):
            server = self.serve(runner=lambda config, task, task_id: {"task_id": task_id, "result": "done"},
                                cancel=lambda task_id: None, submit=lambda task_id, text: None,
                                models=lambda: ["opencode/big-pickle"])
            client = Client(server)
            self.addCleanup(client.close)
            for case in MESSAGES["client_requests"]:
                client.sock.sendall(line(case["line"]))
                reply = client.raw()
                if case["variant"] == "Authenticate":
                    self.assertEqual(reply, line(AUTH["success_response_line"]))
                self.assertTrue(reply.endswith(b"\n"), case["variant"])
                message = json.loads(reply).get("message", "")
                self.assertFalse(message.startswith("Invalid request"), (case["variant"], reply))
                self.assertNotEqual(message, "authentication required", case["variant"])
            # Still open after every variant.
            client.sock.sendall(b'{"type":"GetStatus"}\n')
            self.assertEqual(client.raw(), b'{"type":"Status","running":true,"message":"Connected"}\n')
        self.assertEqual(decoded[:len(MESSAGES["client_requests"])],
                         [case["value"] for case in MESSAGES["client_requests"]])

    def test_two_lines_in_one_write_get_two_replies(self) -> None:
        # framing: one JSON object per line, '\n' terminated.
        client = self.connect(self.serve())
        client.sock.sendall(b'{"type":"GetStatus"}\n\n  {"type":"GetStatus"}  \r\n')
        status = b'{"type":"Status","running":true,"message":"Connected"}\n'
        self.assertEqual((client.raw(), client.raw()), (status, status))


class UndecodableReplayTest(ReplayCase):
    def test_after_auth_each_undecodable_line_is_an_error_and_the_connection_stays(self) -> None:
        client = self.connect(self.serve())
        for case in MESSAGES["undecodable_client_lines"]:
            client.sock.sendall(line(case["line"]))
            self.assertEqual(client.raw(), invalid_request(case["serde_error"]), case["line"])
        client.sock.sendall(b'{"type":"GetStatus"}\n')
        self.assertEqual(client.raw(), b'{"type":"Status","running":true,"message":"Connected"}\n')

    def test_before_auth_each_undecodable_line_is_rejected_and_closes(self) -> None:
        server = self.serve()
        for case in MESSAGES["undecodable_client_lines"]:
            client = self.connect(server, authenticate=False)
            client.sock.sendall(line(case["line"]))
            self.assert_rejected(client, tcp_auth.UNAUTHENTICATED_COMMAND)

    def test_a_lone_surrogate_fails_where_serde_json_meets_it(self) -> None:
        # Fix round 2: the error came from a second parse, without serde_json's position, and
        # an unknown field holding the surrogate said `missing field` instead.
        from test_orchestrator_support import published

        client = self.connect(self.serve())
        cases = [
            ('{"type":"SubmitInput","input":"\\ud800"}', "unexpected end of hex escape at line 1 column 38"),
            ('{"type":"SubmitInput","x":"\\ud800"}', "unexpected end of hex escape at line 1 column 34"),
            ('{"type":"SubmitInput","input":"\\udc00"}', "lone leading surrogate in hex escape at line 1 column 37"),
        ]
        for text, error in cases:
            client.sock.sendall(line(text))
            self.assertEqual(client.raw(), invalid_request(error), text)
        client.sock.sendall(line('{"type":"SubmitInput","input":"\\ud83d\\ude00"}'))
        self.assertEqual(client.raw(), b'{"type":"Status","running":true,"message":"Input submitted"}\n')
        self.assertEqual(published("android-input"), [{"topic": "android-input", "input": "\U0001F600"}])


class AuthorizeReplayTest(ReplayCase):
    def test_every_authorize_case_with_a_presented_token(self) -> None:
        server = self.serve()
        sent = 0
        for case in AUTH["authorize_cases"]:
            if case["presented"] is None:
                continue  # Authenticate's token is a required string: covered by the codec tests
            env = {"CA_TCP_AUTH_TOKEN": case["expected"]} if case["expected"] is not None else {}
            with mock.patch.dict(os.environ, env):
                if case["expected"] is None:
                    os.environ.pop("CA_TCP_AUTH_TOKEN", None)
                client = self.connect(server, authenticate=False)
                client.sock.sendall(line(json.dumps({"type": "Authenticate", "token": case["presented"]})))
                if case["result"] == "ok":
                    self.assertEqual(client.raw(), line(AUTH["success_response_line"]))
                    self.assertEqual(self.audit_reasons(client), [])
                else:
                    self.assert_rejected(client, case["result"]["rejected"])
            sent += 1
        self.assertEqual(sent, 8)

    def test_a_request_before_authenticate_is_unauthenticated_command(self) -> None:
        client = self.connect(self.serve(), authenticate=False)
        client.sock.sendall(b'{"type":"GetStatus"}\n')
        self.assert_rejected(client, tcp_auth.UNAUTHENTICATED_COMMAND)
