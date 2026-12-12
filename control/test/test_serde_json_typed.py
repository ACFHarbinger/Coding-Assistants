"""``src.agents.serde_json.from_str`` against serde_json 1.0.151.

``ORACLE`` rows were recorded from the Rust ``ca`` (``task create --steps``, ``guardrail add --spec``,
``schedule create --gate-criteria`` / ``--handoff-metadata``, ``agent register-card``): the input and
serde's message, or None where serde accepted it.
"""

from __future__ import annotations

import unittest

from src.agents import serde_json
from src.agents.cli import serde_errors
from src.agents.serde_json import SerdeError, custom, from_str

CHECKS = {
    "steps": serde_errors.check_steps,
    "spec": serde_errors.check_guardrail_spec,
    "criteria": serde_errors.check_gate_criteria,
    "card": serde_errors.check_agent_card,
    "value": serde_errors.check_json,
}

ORACLE = [
    ('steps', '[]', None),
    ('steps', '{}', 'invalid type: map, expected a sequence at line 1 column 0'),
    ('steps', '[1]', 'invalid type: integer `1`, expected struct WorkflowStep at line 1 column 2'),
    ('steps', '[{}]', 'missing field `agent` at line 1 column 3'),
    ('steps', '[{"agent":"a"}]', 'missing field `instruction` at line 1 column 14'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":-1}]', 'invalid value: integer `-1`, expected u32 at line 1 column 48'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":4294967296}]', 'invalid value: integer `4294967296`, expected u32 at line 1 column 56'),
    ('steps', '[{"agent":"a","instruction":"i","role":5}]', 'invalid type: integer `5`, expected a string at line 1 column 40'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{}}]', 'missing field `criteria` at line 1 column 43'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[]}}]', 'missing field `on_pass` at line 1 column 56'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"on_pass":{"kind":"nope"}}}]', 'unknown variant `nope`, expected one of `next`, `stage`, `done`, `fail` at line 1 column 80'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"on_pass":{"kind":"stage"}}}]', 'missing field `index` at line 1 column 83'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"on_pass":{"kind":"stage","index":-2}}}]', 'invalid value: integer `-2`, expected u32 at line 1 column 94'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"min_tokens_written"}],"on_pass":{"kind":"done"}}}]', 'missing field `min_tokens` at line 1 column 84'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":"bogus"}],"on_pass":{"kind":"done"}}}]', 'unknown variant `bogus`, expected `exit_code_zero` or `at_most` at line 1 column 113'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":{"at_most":{}}}],"on_pass":{"kind":"done"}}}]', 'missing field `max` at line 1 column 120'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":"at_most"}],"on_pass":{"kind":"done"}}}]', 'invalid type: unit variant, expected struct variant at line 1 column 115'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":{"exit_code_zero":1}}],"on_pass":{"kind":"done"}}}]', 'invalid type: integer `1`, expected unit at line 1 column 126'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"combinator":"some","on_pass":{"kind":"done"}}}]', 'unknown variant `some`, expected `all` or `any` at line 1 column 75'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"combinator":{"any":null},"on_pass":{"kind":"done"}}}]', None),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"combinator":5,"on_pass":{"kind":"done"}}}]', 'expected value at line 1 column 70'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"combinator":{"any":1},"on_pass":{"kind":"done"}}}]', 'invalid type: integer `1`, expected unit at line 1 column 77'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"combinator":{},"on_pass":{"kind":"done"}}}]', 'expected value at line 1 column 71'),
    ('steps', '[{"agent":"a","instruction":"i","branch":5}]', 'invalid type: integer `5`, expected struct StepBranch at line 1 column 42'),
    ('steps', '[{"agent":"a","instruction":"i","branch":null}]', None),
    ('steps', '[{"agent":"a","instruction":"i","agent":"b"}]', 'duplicate field `agent` at line 1 column 39'),
    ('steps', '[{"agent":"a","instruction":"i"},]', 'trailing comma at line 1 column 34'),
    ('steps', '[{"agent":"a","instruction":"i"}', 'EOF while parsing a list at line 1 column 32'),
    ('steps', '[{"agent":"a","instruction":"i"} x]', 'expected `,` or `]` at line 1 column 34'),
    ('steps', '[{"agent":"a","instruction":"i","x":[1,{"a":tru}]}]', 'expected ident at line 1 column 48'),
    ('steps', '[{"agent":"a","instruction":"i","x":[1,2,]}]', 'expected value at line 1 column 42'),
    ('steps', '[{"agent":"a","instruction":"i","x":"\\ud800"}]', None),
    ('steps', '[{"agent":"a","instruction":"\\ud800"}]', 'unexpected end of hex escape at line 1 column 36'),
    ('steps', '[{"agent":"a","instruction":"\\udc00"}]', 'lone leading surrogate in hex escape at line 1 column 35'),
    ('steps', '[{"agent":"a","instruction":"\\ud800\\u0041"}]', 'lone leading surrogate in hex escape at line 1 column 41'),
    ('steps', '[{"agent":"a","instruction":"\\ud800\\n"}]', 'unexpected end of hex escape at line 1 column 37'),
    ('steps', '[{"agent":"a","instruction":"\\ud800', 'EOF while parsing a string at line 1 column 35'),
    ('steps', '[{"agent":"a","instruction":"\\u12"}]', 'invalid escape at line 1 column 35'),
    ('steps', '[{"agent":"a","instruction":"\\uZZZZ"}]', 'invalid escape at line 1 column 35'),
    ('steps', '[{"agent":"a","instruction":"\\q"}]', 'invalid escape at line 1 column 31'),
    ('steps', '[{"agent":"a","instruction":"a\tb"}]', 'control character (\\u0000-\\u001F) found while parsing a string at line 1 column 31'),
    ('steps', '[["a",null,"i"]]', None),
    ('steps', '[["a"]]', 'invalid length 2, expected struct WorkflowStep with 10 elements at line 1 column 6'),
    ('steps', '[["a",null]]', 'invalid length 2, expected struct WorkflowStep with 10 elements at line 1 column 11'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":01}]', 'invalid number at line 1 column 48'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":1.}]', 'invalid number at line 1 column 49'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":1e5}]', 'invalid type: floating point `100000.0`, expected u32 at line 1 column 49'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":-0}]', 'invalid type: floating point `-0.0`, expected u32 at line 1 column 48'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":"3"}]', 'invalid type: string "3", expected u32 at line 1 column 49'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":true}]', 'invalid type: boolean `true`, expected u32 at line 1 column 50'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":null}]', 'invalid type: null, expected u32 at line 1 column 50'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":[]}]', 'invalid type: sequence, expected u32 at line 1 column 46'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":{}}]', 'invalid type: map, expected u32 at line 1 column 46'),
    ('steps', '[{"agent":"a",\n "instruction":"i",\n "role":7}]', 'invalid type: integer `7`, expected a string at line 3 column 9'),
    ('steps', '\n\n  [1, \n 2]', 'invalid type: integer `1`, expected struct WorkflowStep at line 3 column 4'),
    ('steps', '', 'EOF while parsing a value at line 1 column 0'),
    ('steps', '   ', 'EOF while parsing a value at line 1 column 3'),
    ('steps', 'nul', 'EOF while parsing a value at line 1 column 3'),
    ('steps', '[1e400]', 'number out of range at line 1 column 6'),
    ('steps', '"x"', 'invalid type: string "x", expected a sequence at line 1 column 3'),
    ('steps', '[{"agent":"a","instruction":"i","handoff_metadata":{"a":1e999}}]', 'number out of range at line 1 column 61'),
    ('steps', '[{"agent":"a","instruction":"i","handoff_metadata":[[[[]]]]}]', None),
    ('steps', "[" * 130 + "]" * 130, 'invalid type: sequence, expected a string at line 1 column 2'),
    ('steps', '[{"agent":"a","instruction":"i","x":' + "[" * 200 + "]" * 200 + '}]', None),
    ('steps', '[{"agent":"a","instruction":"i","handoff_metadata":' + "[" * 130 + "]" * 130 + '}]', 'recursion limit exceeded at line 1 column 177'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"max_lines_per_file","max_lines":1,"globs":[2]}],"on_pass":{"kind":"done"}}}]', 'invalid type: integer `2`, expected a string at line 1 column 110'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[["min_tokens_written"]],"on_pass":["stage",3]}}]', 'invalid length 0, expected struct variant GateCriterion::MinTokensWritten with 1 element at line 1 column 77'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[["min_tokens_written",1,2]],"on_pass":["done"]}}]', 'invalid length 2, expected 1 element in sequence at line 1 column 81'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"min_tokens_written","min_tokens":1,"kind":"x"}],"on_pass":{"kind":"done"}}}]', 'duplicate field `kind` at line 1 column 104'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"min_tokens":1}],"on_pass":{"kind":"done"}}}]', 'missing field `kind` at line 1 column 70'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":5}],"on_pass":{"kind":"done"}}}]', 'invalid type: integer `5`, expected variant identifier at line 1 column 63'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"min_tokens_written","min_tokens":-5}],"on_pass":{"kind":"done"}}}]', 'invalid value: integer `-5`, expected u64 at line 1 column 100'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"min_tokens_written","min_tokens":1.5}],"on_pass":{"kind":"done"}}}]', 'invalid type: floating point `1.5`, expected u64 at line 1 column 101'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"min_tokens_written","min_tokens":1}],"on_pass":{"kind":"done","index":"x"}},"x":1}]', None),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"on_pass":"done"}}]', 'invalid type: string "done", expected internally tagged enum BranchTarget at line 1 column 72'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"on_pass":[]}}]', 'missing field `kind` at line 1 column 68'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"on_pass":{"kind":"next"},"on_pass":{"kind":"done"}}}]', 'duplicate field `on_pass` at line 1 column 91'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":{"at_most":{"max":-1}}}],"on_pass":{"kind":"done"}}}]', 'invalid value: integer `-1`, expected u64 at line 1 column 128'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":{"nah":{}}}],"on_pass":{"kind":"done"}}}]', 'unknown variant `nah`, expected `exit_code_zero` or `at_most` at line 1 column 116'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":{"at_most":{"max":1},"x":1}}],"on_pass":{"kind":"done"}}}]', 'invalid value: map, expected map with a single key at line 1 column 133'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":["at_most"]}],"on_pass":{"kind":"done"}}}]', 'invalid type: sequence, expected string or map at line 1 column 117'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":{"at_most":[5]}}],"on_pass":{"kind":"done"}}}]', None),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":{"at_most":5}}],"on_pass":{"kind":"done"}}}]', 'invalid type: integer `5`, expected struct variant at line 1 column 119'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":{"exit_code_zero":{}}}],"on_pass":{"kind":"done"}}}]', None),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":{"exit_code_zero":null}}],"on_pass":{"kind":"done"}}}]', None),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":{"exit_code_zero":[]}}],"on_pass":{"kind":"done"}}}]', 'invalid type: sequence, expected unit at line 1 column 127'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":0}],"on_pass":{"kind":"done"}}}]', 'invalid type: integer `0`, expected string or map at line 1 column 107'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[{"kind":"command","program":"x","args":[],"check":5}],"on_pass":{"kind":"done"}}}]', 'invalid type: integer `5`, expected string or map at line 1 column 107'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"combinator":"any","on_pass":{"kind":"stage","index":4294967296}}}]', 'invalid value: integer `4294967296`, expected u32 at line 1 column 121'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"combinator":{"any":null,"all":null},"on_pass":{"kind":"done"}}}]', 'expected value at line 1 column 80'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"combinator":{"any":null}x,"on_pass":{"kind":"done"}}}]', 'expected `,` or `}` at line 1 column 82'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"combinator":{1:null},"on_pass":{"kind":"done"}}}]', 'key must be a string at line 1 column 71'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"combinator":{"any"},"on_pass":{"kind":"done"}}}]', 'expected `:` at line 1 column 76'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"combinator":["any"],"on_pass":{"kind":"done"}}}]', 'expected value at line 1 column 70'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"combinator":null,"on_pass":{"kind":"done"}}}]', 'expected value at line 1 column 70'),
    ('steps', '[{"agent":"a","instruction":"i","branch":{"criteria":[],"combinator":"\\u0061ny","on_pass":{"kind":"done"}}}]', None),
    ('steps', '{"a":1,"a":2}', 'invalid type: map, expected a sequence at line 1 column 0'),
    ('steps', '[{"agent":"a","instruction":"i"}] ]', 'trailing characters at line 1 column 35'),
    ('steps', '[{"agent":"a","instruction":"i"}] \n x', 'trailing characters at line 2 column 2'),
    ('steps', '[{"agent":"a","instruction":"i", }]', 'trailing comma at line 1 column 34'),
    ('steps', '[{"agent":"a","instruction":"i" "x":1}]', 'expected `,` or `}` at line 1 column 33'),
    ('steps', '[{"agent" "a"}]', 'expected `:` at line 1 column 11'),
    ('steps', '[{agent:"a"}]', 'key must be a string at line 1 column 3'),
    ('steps', '[{"agent":"a","instruction":"i","x":{"y" 1}}]', 'expected `:` at line 1 column 42'),
    ('steps', '[{"agent":"a","instruction":"i","x":{"y":1,}}]', 'key must be a string at line 1 column 44'),
    ('steps', '[{"agent":"a","instruction":"i","x":{,}}]', 'key must be a string at line 1 column 38'),
    ('steps', '[{"agent":"a","instruction":"i","x":-}]', 'invalid number at line 1 column 38'),
    ('steps', '[{"agent":"a","instruction":"i","x":1.e5}]', 'invalid number at line 1 column 39'),
    ('steps', '[{"agent":"a","instruction":"i","x":1e}]', 'invalid number at line 1 column 39'),
    ('steps', '[{"agent":"a","instruction":"i","x":01}]', 'invalid number at line 1 column 38'),
    ('steps', '[{"agent":"a","instruction":"i","x":"a\x01"}]', 'control character (\\u0000-\\u001F) found while parsing a string at line 1 column 38'),
    ('steps', '[{"agent":"a","instruction":"i","x":"\\x"}]', 'invalid escape at line 1 column 39'),
    ('steps', '[{"agent":"a","instruction":"i","x":"\\u12g4"}]', 'invalid escape at line 1 column 43'),
    ('steps', '[{"agent":"a","instruction":"i","x":-1e5,"y":1E+5,"z":-0.0}]', None),
    ('steps', '[{"agent":"ééé","instruction":5}]', 'invalid type: integer `5`, expected a string at line 1 column 34'),
    ('steps', '[{"agent":"a","instruction":"i","role":"\\ud83d\\ude00"}] x', 'trailing characters at line 1 column 57'),
    ('steps', '[{"agent":"a","instruction":"i","handoff_metadata":{"r":"\\ud800\\udc00","n":18446744073709551616,"m":-9223372036854775809}}]', None),
    ('steps', '[{"agent":"a","instruction":"i","handoff_metadata":1.5}]', None),
    ('steps', '[1,', 'invalid type: integer `1`, expected struct WorkflowStep at line 1 column 2'),
    ('steps', '[', 'EOF while parsing a list at line 1 column 1'),
    ('steps', '[{"agent":"a","instruction":"i"},', 'EOF while parsing a value at line 1 column 33'),
    ('steps', '[{"agent":"a"', 'EOF while parsing an object at line 1 column 13'),
    ('steps', '[{"agent":"a",', 'EOF while parsing a value at line 1 column 14'),
    ('steps', '[{"agent":', 'EOF while parsing a value at line 1 column 10'),
    ('steps', '[{"agent"', 'EOF while parsing an object at line 1 column 9'),
    ('steps', '[{"agent', 'EOF while parsing a string at line 1 column 8'),
    ('steps', '[{', 'EOF while parsing an object at line 1 column 2'),
    ('steps', '[{"agent":"a","instruction":"i","x":[1,', 'EOF while parsing a value at line 1 column 39'),
    ('steps', '[{"agent":"a","instruction":"i","x":{"q":', 'EOF while parsing a value at line 1 column 41'),
    ('steps', '[{"agent":"a","instruction":"i","x":tr', 'EOF while parsing a value at line 1 column 38'),
    ('steps', '[{"agent":"a","instruction":"i","x":12', 'EOF while parsing an object at line 1 column 38'),
    ('steps', '[{"agent":"a","instruction":"i","x":1.', 'invalid number at line 1 column 38'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":1.', 'EOF while parsing a value at line 1 column 48'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":1e', 'EOF while parsing a value at line 1 column 48'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":-', 'EOF while parsing a value at line 1 column 47'),
    ('steps', '[{"agent":"a","instruction":"i","x":-', 'invalid number at line 1 column 37'),
    ('steps', '[{"agent":"a","instruction":"i","x":1e', 'invalid number at line 1 column 38'),
    ('steps', '[{"agent":"a","instruction":"i","x":"ab', 'EOF while parsing a string at line 1 column 39'),
    ('steps', '[{"agent":"a","instruction":"i","x":"a\\', 'EOF while parsing a string at line 1 column 39'),
    ('steps', '[{"agent":"a","instruction":"i","x":"\\u12', 'EOF while parsing a string at line 1 column 41'),
    ('steps', '[{"agent":"a","instruction":"\\ud800\\', 'EOF while parsing a string at line 1 column 36'),
    ('steps', '[{"agent":"a","instruction":"\\ud800', 'EOF while parsing a string at line 1 column 35'),
    ('steps', '[{"agent":"a","instruction":"\\ud800\\u', 'EOF while parsing a string at line 1 column 37'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":1e999}]', 'number out of range at line 1 column 51'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":0.0000000000000000000000000000001e-99999999999}]', 'invalid type: floating point `0.0`, expected u32 at line 1 column 92'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":123456789012345678901234567890}]', 'invalid type: floating point `1.2345678901234568e+29`, expected u32 at line 1 column 76'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":1.23456789012345678901234567890}]', 'invalid type: floating point `1.2345678901234567`, expected u32 at line 1 column 77'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":1e99999999999}]', 'number out of range at line 1 column 58'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":0e99999999999}]', 'invalid type: floating point `0.0`, expected u32 at line 1 column 59'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":-9223372036854775809}]', 'invalid type: floating point `-9.223372036854776e+18`, expected u32 at line 1 column 66'),
    ('steps', '[{"agent":"a","instruction":"i","max_retries":-9223372036854775808}]', 'invalid value: integer `-9223372036854775808`, expected u32 at line 1 column 66'),
    ('criteria', '{}', 'invalid type: map, expected a sequence at line 1 column 0'),
    ('criteria', '[{}]', 'missing field `kind` at line 1 column 3'),
    ('criteria', '[{"kind":"command"}]', 'missing field `program` at line 1 column 20'),
    ('criteria', '[{"kind":"command","program":"x","args":["a"],"check":"exit_code_zero"}] x', 'trailing characters at line 1 column 74'),
    ('criteria', '[1]', 'invalid type: integer `1`, expected internally tagged enum GateCriterion at line 1 column 2'),
    ('criteria', '[{"kind":"min_tokens_written","min_tokens":5},]', 'trailing comma at line 1 column 47'),
    ('criteria', '[["max_lines_per_file",3,["*"]]]', None),
    ('criteria', '[["max_lines_per_file",3]]', 'invalid length 1, expected struct variant GateCriterion::MaxLinesPerFile with 2 elements at line 1 column 26'),
    ('criteria', '[["max_lines_per_file",3,["*"],4]]', 'invalid length 3, expected 2 elements in sequence at line 1 column 34'),
    ('value', '{', 'EOF while parsing an object at line 1 column 1'),
    ('value', '{"a":1}x', 'trailing characters at line 1 column 8'),
    ('value', '[1,]', 'trailing comma at line 1 column 4'),
    ('value', '"\\ud800"', 'unexpected end of hex escape at line 1 column 8'),
    ('value', '1e999', 'number out of range at line 1 column 5'),
    ('value', 'nul', 'EOF while parsing a value at line 1 column 3'),
    ('value', '{"a":"\\ud83d\\ude00"}', None),
    ('card', '{}', 'missing field `name` at line 1 column 2'),
    ('card', '{"name":"n"}', 'missing field `description` at line 1 column 12'),
    ('card', '{"name":"n","description":5}', 'invalid type: integer `5`, expected a string at line 1 column 27'),
    ('card', '{"name":"n","description":"d","specializations":"x"}', 'invalid type: string "x", expected a sequence at line 1 column 51'),
    ('card', '{"name":"n","description":"d","input_schema":{"a":[1,2,}}', 'expected value at line 1 column 56'),
    ('card', '["n","d"]', None),
    ('card', '["n"]', 'invalid length 1, expected struct AgentCard with 5 elements at line 1 column 5'),
    ('card', '["n","d",[],null,null,1]', 'trailing characters at line 1 column 23'),
    ('card', '{"name":"n","description":"d"}x', 'trailing characters at line 1 column 31'),
    ('card', '', 'EOF while parsing a value at line 1 column 0'),
    ('card', '{"name":"n","description":"d","output_format":1}', 'invalid type: integer `1`, expected a string at line 1 column 47'),
    ('spec', '{"kind":"max_chars"}', 'missing field `max`'),
    ('spec', '{"kind":"max_chars","max":-1}', 'invalid value: integer `-1`, expected usize'),
    ('spec', '{"kind":"max_chars","max":1.5}', 'invalid type: floating point `1.5`, expected usize'),
    ('spec', '["max_chars",5]', None),
    ('spec', '["max_chars"]', 'invalid length 0, expected struct variant GuardrailSpec::MaxChars with 1 element'),
    ('spec', '["no_secrets", 1, 2]', 'invalid length 2, expected 0 elements in sequence'),
    ('spec', '{"kind":"deny_phrases","phrases":"x"}', 'invalid type: string "x", expected a sequence'),
    ('spec', '{"kind":"deny_phrases","phrases":[1]}', 'invalid type: integer `1`, expected a string'),
    ('spec', '{"kind":"deny_phrases","phrases":["a"],"phrases":["b"]}', 'duplicate field `phrases`'),
    ('spec', '{"kind":"no_secrets","kind":"no_secrets"}', 'duplicate field `kind` at line 1 column 27'),
    ('spec', '{"kind":1}', 'invalid type: integer `1`, expected variant identifier at line 1 column 9'),
    ('spec', '{"kind":"no_secrets"} x', 'trailing characters at line 1 column 23'),
    ('spec', '{"phrases":["a"]}', 'missing field `kind` at line 1 column 17'),
    ('spec', '[]', 'missing field `kind` at line 1 column 2'),
    ('spec', '"no_secrets"', 'invalid type: string "no_secrets", expected internally tagged enum GuardrailSpec at line 1 column 12'),
    ('spec', '{"kind":"max_chars","max":5,}', 'trailing comma at line 1 column 29'),
    ('spec', '{"kind":"x\\ud800"}', 'unexpected end of hex escape at line 1 column 17'),
    ('spec', '{"kind":"\\ud83d\\ude00"}', 'unknown variant `😀`, expected one of `deny_phrases`, `require_phrases`, `max_chars`, `no_secrets` at line 1 column 22'),
    ('spec', '{"kind":"deny_phrases","phrases":["\\ud800"]}', 'unexpected end of hex escape at line 1 column 42'),
    ('spec', '{"kind":"deny_phrases","phrases":["a\\u0001"],"case_insensitive":"yes"}', 'invalid type: string "yes", expected a boolean'),
    ('spec', '{"kind":"max_chars","max":1e999}', 'number out of range at line 1 column 31'),
    ('spec', '{"kind":"max_chars","max":18446744073709551616}', 'invalid type: floating point `1.8446744073709552e+19`, expected usize'),
    ('spec', '{"kind":"deny_phrases","phrases":[" "]}', None),
]


class OracleTest(unittest.TestCase):
    def test_messages_match_serde(self) -> None:
        for kind, text, expected in ORACLE:
            with self.subTest(kind=kind, text=text[:80]):
                try:
                    CHECKS[kind](text)
                    got = None
                except SerdeError as err:
                    got = str(err)
                self.assertEqual(got, expected)


class ReaderTest(unittest.TestCase):
    def test_values_agree_with_loads(self) -> None:
        for text in ('{"b":1,"a":[true,null,-0,1.5e3,18446744073709551616,-9223372036854775809]}', '"\\u00e9\\ud83d\\ude00"',
                     ' [ ] ', '{"a":1,"a":2}', '0.1', '-12', '"\\/\\b\\f\\n\\r\\t"'):
            with self.subTest(text=text):
                got, want = from_str(text), serde_json.loads(text)
                self.assertEqual(repr(got), repr(want))

    def test_rejects_what_loads_rejects(self) -> None:
        for text in ("", "nan", "[1,]", '"\\ud800"', "1e400", "[" * 200 + "]" * 200, "{} x", "'a'"):
            with self.subTest(text=text[:20]):
                with self.assertRaises(SerdeError):
                    from_str(text)
                with self.assertRaises(ValueError):
                    serde_json.loads(text)

    def test_depth_limit_matches_serde_and_loads(self) -> None:
        # Recorded from the Rust ca (--handoff-metadata, --steps); serde_json's remaining_depth is 128.
        for text in ("[" * 127 + "]" * 127, '{"a":' * 127 + "1" + "}" * 127):
            self.assertEqual(from_str(text), serde_json.loads(text))
        self.assertEqual(str(self._error("[" * 128 + "]" * 128)), "recursion limit exceeded at line 1 column 128")
        self.assertEqual(str(self._error('{"a":' * 128 + "1" + "}" * 128)),
                         "recursion limit exceeded at line 1 column 636")
        with self.assertRaises(ValueError):
            serde_json.loads("[" * 128 + "]" * 128)
        steps = '[{"agent":"a","instruction":"i","handoff_metadata":' + "[" * 126 + "]" * 126 + "}]"
        with self.assertRaises(SerdeError) as caught:
            serde_errors.check_steps(steps)
        self.assertEqual(str(caught.exception), "recursion limit exceeded at line 1 column 177")

    def test_display_and_positions(self) -> None:
        err = self._error('{"a":\n  tru}')
        self.assertEqual((err.message, err.line, err.column), ("expected ident", 2, 6))
        self.assertEqual(str(self._error("")), "EOF while parsing a value at line 1 column 0")
        self.assertEqual(str(SerdeError("missing field `x`")), "missing field `x`")

    def test_lone_surrogates_are_serde_errors(self) -> None:
        self.assertEqual(str(self._error('"\\udc00"')), "lone leading surrogate in hex escape at line 1 column 7")
        self.assertEqual(str(self._error('"\\ud800x"')), "unexpected end of hex escape at line 1 column 8")
        self.assertEqual(from_str('"\\ud83d\\ude00"'), "\U0001f600")

    def test_custom_reads_a_trailing_position(self) -> None:
        err = custom("bad thing at line 3 column 9")
        self.assertEqual((err.message, err.line, err.column), ("bad thing", 3, 9))
        self.assertEqual(custom("at line x column 2").line, 0)

    def test_defaults_are_filled(self) -> None:
        step = serde_errors.check_steps('[{"agent":"a","instruction":"i"}]')[0]
        self.assertEqual(step["max_retries"], 0)
        self.assertIsNone(step["branch"])
        branch = serde_errors.check_steps(
            '[{"agent":"a","instruction":"i","branch":{"criteria":[],"on_pass":{"kind":"stage","index":2}}}]')[0]["branch"]
        self.assertEqual(branch, {"criteria": [], "combinator": "all", "on_pass": {"kind": "stage", "index": 2},
                                  "on_fail": {"kind": "next"}})
        self.assertEqual(serde_errors.check_guardrail_spec('["max_chars",5]'), {"kind": "max_chars", "max": 5})

    def test_raw_surrogates_are_refused_as_from_slice_does(self) -> None:
        """Text decoded with surrogateescape: serde_json's from_slice refuses the bytes at the closing quote."""
        self.assertEqual(str(self._error('"\udcff"')), "invalid unicode code point at line 1 column 5")
        self.assertEqual(str(self._error('{"\ud800":1}')), "invalid unicode code point at line 1 column 6")


    def _error(self, text: str) -> SerdeError:
        with self.assertRaises(SerdeError) as caught:
            from_str(text)
        return caught.exception


def _canon(value: object) -> str:
    """The value with its JSON types (int vs float, -0.0) so the two readers compare exactly."""
    if value is None or isinstance(value, bool):
        return repr(value)
    if isinstance(value, (int, float)):
        return f"{type(value).__name__}{value!r}"
    if isinstance(value, str):
        return "s" + repr(value)
    if isinstance(value, list):
        return "[" + ",".join(map(_canon, value)) + "]"
    return "{" + ",".join(f"{k!r}:{_canon(v)}" for k, v in sorted(value.items())) + "}"


def _outcome(read, text: str) -> tuple:
    try:
        return ("ok", _canon(read(text)))
    except ValueError:  # SerdeError is a ValueError
        return ("refused",)


class TwoReadersAgreeTest(unittest.TestCase):
    """``loads`` (json-based) and ``from_str`` (the byte reader) must accept, refuse and read alike."""

    HOSTILE = [
        '"\\ud800"', '"\\ud83d\\ude00"', '"\\udc00"', '"\\ud800\\u0041"', '"\\ud800\\ud800"', '"\\ud83d"',
        '"\udcff"', '"\ud800"', '{"\\ud800":1}', '{"\\ud83d\\ude00":1}',
        '{"a":1,"a":2}', '-0', '-0.0', '0e0', '-0e5', '[-0]', '1e999', '-1e999', '1e-999', '1e-400', '[1e309]',
        '01', '-01', '1.', '.5', '+1', '1e', '1e+', '0.1e1', '1E2', '1e+2', 'NaN', 'Infinity', '-Infinity',
        '18446744073709551615', '18446744073709551616', '-9223372036854775808', '-9223372036854775809',
        '1.7976931348623157e308', '1.7976931348623159e308', '2.2250738585072014e-308', '4.9e-324',
        '1' * 400, '0.' + '0' * 400 + '1', '1' + '0' * 400 + 'e-400',
        '\ufeff1', '1 2', '1x', '[1] ', ' \t\n\r1', '\x0c1', '\x0b1', '"\x01"', '"\x7f"', '"\x1f"',
        '"\\x"', '"\\u12"', '"\\u12G4"', '"\\u0000"', '"\u2028"', '"\\/"',
        '[,]', '[1,]', '{,}', '{"a":1,}', '{"a" 1}', '{1:1}', 'tru', 'nul', 'true false', '"', '"abc', '[', '{',
        '{"a"', '', '   ',
        '[' * 127 + ']' * 127, '[' * 128 + ']' * 128, '[' * 129 + ']' * 129, '{"a":' * 128 + '1' + '}' * 128,
    ]

    def assertAgree(self, text: str) -> None:
        self.assertEqual(_outcome(serde_json.from_str, text), _outcome(serde_json.loads, text), text[:60])

    def test_hostile_corpus(self) -> None:
        for text in self.HOSTILE:
            with self.subTest(text=text[:40]):
                self.assertAgree(text)

    def test_random_fragments(self) -> None:
        import random
        rnd = random.Random(7)
        alphabet = [*'[]{}",:01-+.eE\\u dtrfalsenmunNI \n', '\\ud83d', '\\ude00', '\\ud800', 'true', 'null',
                    '1e400', '"a"', '\udcff']
        for _ in range(20000):
            self.assertAgree("".join(rnd.choice(alphabet) for _ in range(rnd.randint(1, 12))))


if __name__ == "__main__":
    unittest.main()
