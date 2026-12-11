"""serde parity on the port 5555 wire (P14-SERVER-FINISH 4), and the public serde reader.

The oracle is serde 1.0.229 / serde_core 1.0.229 (Cargo.lock), read from the source:

* ``private/de.rs`` ``VariantDeserializer::unit_variant`` reads a map-form unit variant's value
  as ``()``; ``ContentDeserializer::deserialize_unit`` takes ``Content::Unit`` or an empty map,
  and refuses anything else with ``UnitVisitor``'s expecting text, ``unit``.
* ``InternallyTaggedUnitVisitor`` drains a map's other entries, but its ``visit_seq`` reads
  nothing, so ``visit_content_seq``'s ``SeqDeserializer::end`` refuses any element after the
  tag: ``invalid length N, expected 0 elements in sequence`` (``ExpectedInSeq``).
"""

from __future__ import annotations

import unittest

from src.agents.listeners import wire
from src.agents.store import serde_reader, wakes_serde
from src.agents.store.serde_reader import Reader, SerdeError
from test_listeners_tcp import ListenerCase

UNIT_VARIANTS = ("GetModels", "CancelTask", "GetStatus", "GetPendingWakes", "GetAgentCards", "GetAgentResources")


def start_task(endpoint_state: str) -> str:
    return ('{"type":"StartTask","task":"t","config":{"roles":[{"name":"Dev","config":{"provider":"ollama",'
            f'"model":"m","endpoint_state":{endpoint_state}}}}}],"work_dir":"/w","mcp_config":""}}}}')


class PublicReaderTest(unittest.TestCase):
    def test_wakes_serde_and_wire_use_the_public_reader(self) -> None:
        self.assertIs(wakes_serde._Reader, Reader)
        self.assertIs(wakes_serde.SerdeError, SerdeError)
        self.assertIs(wire.SerdeError, SerdeError)
        self.assertTrue(issubclass(wire._WireReader, serde_reader.Reader))
        self.assertFalse(hasattr(wire, "_Reader"))

    def test_reader_positions(self) -> None:
        r = Reader('{"a" 1}')
        r.i = 1
        self.assertEqual(r.next_key(True), "a")
        with self.assertRaises(SerdeError) as caught:
            r.colon()
        self.assertEqual(str(caught.exception), "expected `:` at line 1 column 6")


class UnitVariantMapTest(unittest.TestCase):
    def test_an_empty_map_is_a_unit_variant(self) -> None:
        for state in ("connected", "disconnected"):
            with self.subTest(state):
                decoded = wire.decode_request(start_task(f'{{"{state}":{{}}}}'))
                self.assertEqual(decoded["config"]["roles"][0]["config"]["endpoint_state"], state)
                decoded = wire.decode_request(start_task(f'{{"{state}":null}}'))
                self.assertEqual(decoded["config"]["roles"][0]["config"]["endpoint_state"], state)

    def test_any_other_value_is_refused_as_not_unit(self) -> None:
        cases = {
            '{"connected":{"a":1}}': "invalid type: map, expected unit",
            '{"connected":[]}': "invalid type: sequence, expected unit",
            '{"connected":true}': "invalid type: boolean `true`, expected unit",
            '{"connected":"x"}': 'invalid type: string "x", expected unit',
            '{"connected":1}': "invalid type: integer `1`, expected unit",
        }
        for state, text in cases.items():
            with self.subTest(state):
                with self.assertRaises(SerdeError) as caught:
                    wire.decode_request(start_task(state))
                self.assertEqual(str(caught.exception), text)


class UnitVariantSeqTest(unittest.TestCase):
    def test_elements_after_the_tag_are_an_invalid_length(self) -> None:
        for variant in UNIT_VARIANTS:
            with self.subTest(variant):
                self.assertEqual(wire.decode_request(f'["{variant}"]'), {"type": variant})
                for extra, count in (("1", 1), ('1,"x"', 2), ("{},[]", 2)):
                    with self.assertRaises(SerdeError) as caught:
                        wire.decode_request(f'["{variant}",{extra}]')
                    self.assertEqual(str(caught.exception),
                                     f"invalid length {count}, expected 0 elements in sequence")

    def test_map_form_extra_entries_are_drained(self) -> None:
        for variant in UNIT_VARIANTS:
            with self.subTest(variant):
                self.assertEqual(wire.decode_request(f'{{"type":"{variant}","x":[1,{{"y":2}}],"z":null}}'),
                                 {"type": variant})

    def test_the_length_error_comes_before_trailing_characters(self) -> None:
        # from_str runs T::deserialize (which reads the buffered Content) before de.end().
        with self.assertRaises(SerdeError) as caught:
            wire.decode_request('["GetStatus",1] x')
        self.assertEqual(str(caught.exception), "invalid length 1, expected 0 elements in sequence")
        with self.assertRaises(SerdeError) as caught:
            wire.decode_request('["GetStatus"] x')
        self.assertEqual(str(caught.exception), "trailing characters at line 1 column 15")


class SessionTest(ListenerCase):
    def test_an_authenticated_client_sees_the_serde_text(self) -> None:
        client = self.connect(self.serve())
        self.assertEqual(client.ask('["GetStatus",1]'),
                         {"type": "Error", "message": "Invalid request: invalid length 1, expected 0 elements in sequence"})
        reply = client.ask('["GetStatus"]')
        self.assertEqual(reply["type"], "Status")
        reply = client.ask('{"type":"GetStatus","extra":{}}')
        self.assertEqual(reply["type"], "Status")


if __name__ == "__main__":
    unittest.main()
