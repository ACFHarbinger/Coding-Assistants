"""Checks for the G1 spike: the three schemas match schema.graphql, answer alike, and stream.

Run with the repo venv (the GraphQL packages are not in system Python):

    cd spikes/graphql && PYTHONDONTWRITEBYTECODE=1 <venv>/bin/python -m unittest test_spike -v
"""

from __future__ import annotations

import http.client
import json
import logging
import threading
import time
import unittest

from graphql import GraphQLSchema, build_schema, get_named_type, print_type
from graphql.pyutils import Undefined
from graphql.type import is_enum_type, is_input_object_type, is_object_type
from graphql.utilities import ast_from_value
from graphql.language import print_ast

import common as c

logging.disable(logging.CRITICAL)  # ariadne and strawberry log every resolver error
HOME = c.use_temp_home()
c.seed_agents(5)
c.MEMORY.load_seed()

import ariadne_app  # noqa: E402
import graphene_app  # noqa: E402
import strawberry_app  # noqa: E402

APPS = {"ariadne": ariadne_app, "graphene": graphene_app, "strawberry": strawberry_app}


def core_schema(app) -> GraphQLSchema:
    s = app.schema
    return getattr(s, "graphql_schema", None) or getattr(s, "_schema", None) or s


def shape(schema: GraphQLSchema) -> dict:
    """Types, fields, argument types and defaults; descriptions ignored."""
    def default(arg):
        if arg.default_value is Undefined:
            return None
        text = print_ast(ast_from_value(arg.default_value, arg.type))
        return None if text == "null" else text  # strawberry gives every Optional arg "= null"

    out = {}
    for name, t in schema.type_map.items():
        if name.startswith("__") or name in {"String", "Int", "Float", "Boolean", "ID"}:
            continue
        if is_object_type(t):
            out[name] = {f: (str(fd.type), {a: (str(ad.type), default(ad)) for a, ad in fd.args.items()})
                         for f, fd in t.fields.items()}
        elif is_input_object_type(t):
            out[name] = {f: str(fd.type) for f, fd in t.fields.items()}
        elif is_enum_type(t):
            out[name] = sorted(t.values)
        else:
            out[name] = "scalar"
    return out


QUERIES = [
    "{ agents { id display_name created_at team_member role card { name } memories { id title } } }",
    "{ memories(scope: global, include_stale: true) { id tier tags stale links { relation from { id } to { id } } } }",
    '{ search_memories(query: "checkout") { id } memories_for_topic(query: "checkout") { agent_id memories { id } } }',
    '{ search_memories_hybrid(query: "checkout payment retry", limit: 2) { score memory { id } } }',
    "{ events { next events { seq } } }",
    '{ search_memories(query: "  ") { id } }',
    "{ memories(tier: long) { id } }",
]


class SchemaTests(unittest.TestCase):
    def test_every_library_builds_the_sdl(self):
        want = shape(build_schema(c.SDL))
        for name, app in APPS.items():
            with self.subTest(name):
                got = shape(core_schema(app))
                for type_name in sorted(set(want) | set(got)):
                    self.assertEqual(got.get(type_name), want.get(type_name), type_name)

    def test_memory_family_has_19_commands(self):
        schema = build_schema(c.SDL)
        memory_reads = [f for f in schema.query_type.fields if f not in {"agents", "data_dir", "events"}]
        memory_writes = [f for f in schema.mutation_type.fields
                         if f not in {"init", "set_agent_display_name", "set_agent_role", "upsert_agent_card"}]
        self.assertEqual(len(memory_reads) + len(memory_writes), 19)

    def test_libraries_answer_alike(self):
        for query in QUERIES:
            # ariadne leaves "data" out when validation fails (as the spec says); the others send null.
            answers = {name: {"data": None, **app.execute(query)} for name, app in APPS.items()}
            with self.subTest(query):
                self.assertEqual(answers["graphene"], answers["ariadne"])
                self.assertEqual(answers["strawberry"], answers["ariadne"])

    def test_mutations_answer_alike(self):
        seed = sorted(c.MEMORY.memories)  # two live short_term memories to promote and link
        for name, app in APPS.items():
            with self.subTest(name):
                wrote = app.execute('mutation { write_memory(args: {tier: short_term, scope: global, '
                                    'body: "Spike note", tags: ["g1"]}) { id tier tags stale } }')
                mid = wrote["data"]["write_memory"].pop("id")
                self.assertEqual(wrote, {"data": {"write_memory": {"tier": "short_term", "tags": ["g1"],
                                                                   "stale": False}}})
                promoted = app.execute(f'mutation {{ promote_memory(id: "{mid}", to_tier: semantic) {{ tier }} }}')
                self.assertEqual(promoted, {"data": {"promote_memory": {"tier": "semantic"}}})
                linked = app.execute(f'mutation {{ link_memories(args: {{from_memory_id: "{mid}", '
                                     f'to_memory_id: "{seed[0]}", created_by: "{name}"}}) '
                                     '{ relation created_by from { body } } }')
                self.assertEqual(linked, {"data": {"link_memories": {"relation": None, "created_by": name,
                                                                     "from": {"body": "Spike note"}}}})
                role = app.execute('mutation { set_agent_role(agent_id: "claude", role: null) { id role } }')
                self.assertEqual(role, {"data": {"set_agent_role": {"id": "claude", "role": None}}})
                card = app.execute('mutation { upsert_agent_card(agent: "claude", '
                                   'card: {name: "Claude", description: "d"}) }')
                self.assertEqual(card, {"data": {"upsert_agent_card": True}})
                self.assertTrue(app.execute(f'mutation {{ delete_memory(id: "{mid}") }}')["data"]["delete_memory"])

    def test_agents_match_the_json_route(self):
        from src.agents.routes import agents as agent_routes
        from src.shared.request import Request
        fields = "id display_name created_at card_json team_member avatar_attachment_id role oversight_role " \
                 "effective_oversight_role custom_display_name animated_avatar vtuber_character"
        route = agent_routes.hub_list_agents(Request(args=(), query={}))
        for name, app in APPS.items():
            with self.subTest(name):
                self.assertEqual(app.execute(f"{{ agents {{ {fields} }} }}")["data"]["agents"], route)

    def test_cursor_gone_is_an_error_with_410(self):
        for name, app in APPS.items():
            with self.subTest(name):
                result = app.execute("{ events(after: 999999) { next } }")
                self.assertIsNone(result["data"])
                self.assertEqual(result["errors"][0]["extensions"]["status"], 410)
                self.assertEqual(result["errors"][0]["extensions"]["code"], "CURSOR_GONE")


SUB = "subscription($after: Int, $boot: String) { events(after: $after, boot: $boot) { seq topic payload } }"


def open_stream(port, variables, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    conn.request("POST", "/graphql", json.dumps({"query": SUB, "variables": variables}),
                 {"Content-Type": "application/json", "Accept": "text/event-stream", **(headers or {})})
    return conn, conn.getresponse()


def read_message(resp) -> dict:
    """One SSE message: {"event", "id", "data"}; comments (keep-alives) skipped."""
    msg = {}
    while True:
        line = resp.fp.readline()
        if not line:
            return msg
        text = line.decode().rstrip("\r\n")
        if text == "" and msg:
            return msg
        if not text or text.startswith(":") or all(ch in "0123456789abcdef" for ch in text):
            continue  # chunk sizes of the chunked body, blank lines, comments
        key, _, value = text.partition(": ") if ": " in text else text.partition(":")
        msg[key] = value


class StreamTests(unittest.TestCase):
    def setUp(self):
        c.events.reset(capacity=8)

    def start(self, app):
        server = c.serve(app.execute, app.subscribe, port=0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server.server_address[1]

    def test_events_stream_and_reconnect(self):
        for name, app in APPS.items():
            with self.subTest(name):
                c.events.reset(capacity=8)
                port = self.start(app)
                first = c.events.publish("agent-event", {"n": 0})
                conn, resp = open_stream(port, {"after": 0})
                self.assertEqual(resp.status, 200)
                msg = read_message(resp)
                self.assertEqual(msg["id"], f"{c.events.boot()}:{first}")
                self.assertEqual(json.loads(msg["data"])["data"]["events"]["payload"], {"n": 0})
                threading.Timer(0.05, c.events.publish, ("task-lifecycle", {"n": 1})).start()
                msg = read_message(resp)
                self.assertEqual(json.loads(msg["data"])["data"]["events"]["topic"], "task-lifecycle")
                conn.close()
                # Reconnect with Last-Event-ID: continues after the last seen seq.
                c.events.publish("agent-event", {"n": 2})
                conn, resp = open_stream(port, {}, {"Last-Event-ID": msg["id"]})
                self.assertEqual(json.loads(read_message(resp)["data"])["data"]["events"]["payload"], {"n": 2})
                conn.close()

    def test_stale_cursor_is_410_before_the_stream(self):
        for name, app in APPS.items():
            with self.subTest(name):
                port = self.start(app)
                conn, resp = open_stream(port, {"after": 0, "boot": "another-boot"})
                self.assertEqual(resp.status, 410)
                self.assertEqual(json.loads(resp.read())["errors"][0]["extensions"]["code"], "CURSOR_GONE")
                conn.close()

    def test_overrun_mid_stream_ends_with_an_error(self):
        app = APPS["strawberry"]
        port = self.start(app)
        conn, resp = open_stream(port, {})
        time.sleep(0.2)  # the stream is waiting in EventLog.since()
        # A burst bigger than the buffer between two reads of the stream.
        with c.events.log()._cond:
            for n in range(20):
                c.events.log()._seq += 1
                c.events.log()._events.append({"seq": c.events.log()._seq, "topic": "t", "payload": n, "at": ""})
            c.events.log()._cond.notify_all()
        msg = read_message(resp)
        self.assertEqual(json.loads(msg["data"])["errors"][0]["extensions"]["status"], 410)
        self.assertEqual(read_message(resp)["event"], "complete")
        conn.close()


if __name__ == "__main__":
    unittest.main()
