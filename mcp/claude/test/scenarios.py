"""Whole stdio exchanges with an empty hub: the request lines sent and the exact bytes back.

No Rust transcript of ``coding-assistants-claude-channel`` was recorded; each expected line
is what ``crates/mcp/core`` writes for that request (``serde_json`` compact text, keys sorted
because the build has no ``preserve_order``). ``rust`` names the tests or code each pins.
"""

from __future__ import annotations

INITIALIZE_RESULT = (
    '{"capabilities":{"experimental":{"claude/channel":{},"claude/channel/permission":{}},"tools":{}},'
    '"protocolVersion":"2024-11-05","serverInfo":{"name":"coding-assistants-channel","version":"0.1.0"}}'
)
TOOLS = (
    '[{"description":"Send a reply back to the Coding-Assistants Hub, routed to the original sender or '
    'session that reached this Channel.","inputSchema":{"properties":{"in_reply_to":{"description":'
    '"Hub message id this replies to, if known.","type":"string"},"session_id":{"description":'
    '"Hub session id to reply within, if known.","type":"string"},"text":{"description":'
    '"The reply body.","type":"string"}},"required":["text"],"type":"object"},"name":"reply"},'
    '{"description":"Read and ack Hub chat traffic addressed to this session: any wake / task-tagged '
    'sends that were pushed as `notifications/claude/channel` (returned here too, so nothing is lost '
    "if this client doesn't surface that notification), followed by quieter plain messages and "
    'handoffs. Call this whenever you want to catch up; nothing is lost by not calling it, it just '
    'waits here.","inputSchema":{"properties":{},"type":"object"},"name":"check_inbox"}]'
)
EMPTY_BODY = "failed to relay reply: invalid argument: Channel reply body must not be empty"


def _result(request_id: str, body: str) -> str:
    return f'{{"id":{request_id},"jsonrpc":"2.0","result":{body}}}'


def _text(request_id: str, text: str, is_error: bool = False) -> str:
    flag = ',"isError":true' if is_error else ""
    return _result(request_id, f'{{"content":[{{"text":"{text}","type":"text"}}]{flag}}}')


def _error(request_id: str, code: int, message: str) -> str:
    return f'{{"error":{{"code":{code},"message":"{message}"}},"id":{request_id},"jsonrpc":"2.0"}}'


SCENARIOS = [
    {
        "name": "handshake",
        "rust": "mcp-core initialize_echoes_protocol_version_and_provider_identity, "
                "extra_capabilities_are_merged_not_replaced, tools_list_returns_provider_schemas; "
                "claude server.rs initialize_declares_both_channel_capabilities, "
                "tools_list_exposes_reply_and_check_inbox",
        "send": [
            '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18"}}',
            '{"jsonrpc":"2.0","method":"notifications/initialized"}',
            '{"jsonrpc":"2.0","id":2,"method":"tools/list"}',
        ],
        "receive": [_result("1", INITIALIZE_RESULT), _result("2", f'{{"tools":{TOOLS}}}')],
    },
    {
        "name": "protocol_errors",
        "rust": "mcp-core unknown_tool_is_a_protocol_error, "
                "notifications_reach_the_provider_and_never_get_a_response, McpServer::dispatch",
        "send": [
            '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"nope","arguments":{}}}',
            '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"arguments":{}}}',
            '{"jsonrpc":"2.0","id":5,"method":"tools/call"}',
            '{"jsonrpc":"2.0","id":6,"method":"tools/call","params":["reply"]}',
            '{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":7}}',
            # No id: never answered, whatever the method.
            '{"jsonrpc":"2.0","method":"tools/call","params":{"name":"check_inbox"}}',
            '{"jsonrpc":"2.0","method":"initialize"}',
            '{"jsonrpc":"2.0","method":"tools/list"}',
            # Other methods go to on_notification, which answers nothing, even with an id.
            '{"jsonrpc":"2.0","id":8,"method":"ping"}',
            '{"jsonrpc":"2.0","id":9,"method":"resources/list"}',
            '{"jsonrpc":"2.0","id":10}',
            '{"jsonrpc":"2.0","method":"notifications/claude/channel/permission_request","params":{}}',
        ],
        "receive": [
            _error("3", -32601, "unknown tool nope"),
            _error("4", -32602, "tools/call requires a params.name"),
            _error("5", -32602, "tools/call requires a params.name"),
            _error("6", -32602, "tools/call requires a params.name"),
            _error("7", -32602, "tools/call requires a params.name"),
        ],
    },
    {
        "name": "odd_lines",
        "rust": "McpServer::run: blank and unparsable lines are skipped; any JSON id is echoed",
        "send": [
            "",
            "   \t",
            "not json",
            '{"jsonrpc":"2.0","id":11,"method":"tools/list"} trailing',
            '{"jsonrpc":"2.0","id":12,"method":"tools/list",}',
            "[1,2,3]",
            "42",
            '"initialize"',
            '{"jsonrpc":"2.0","id":1e400,"method":"initialize"}',
            '{"jsonrpc":"2.0","id":"abc","method":"tools/call","params":{"name":"check_inbox"}}',
            '{"jsonrpc":"2.0","id":null,"method":"tools/call","params":{"name":"check_inbox"}}',
            '{"jsonrpc":"2.0","id":1.0,"method":"tools/call","params":{"name":"check_inbox"}}',
            '{"jsonrpc":"2.0","id":{"k":[1]},"method":"tools/call","params":{"name":"nope"}}',
            '{"jsonrpc":"2.0","id":13,"method":"tools/call","params":{"name":"check_inbox"}}\r',
            '  {"id":14,"method":"tools/call","params":{"name":"check_inbox","arguments":[1]}}  ',
        ],
        "receive": [
            _text('"abc"', "No new messages."),
            _text("null", "No new messages."),
            _text("1.0", "No new messages."),
            _error('{"k":[1]}', -32601, "unknown tool nope"),
            _text("13", "No new messages."),
            _text("14", "No new messages."),
        ],
    },
    {
        "name": "reply_refusals",
        "rust": "reply.rs reply_rejects_an_empty_body; protocol.rs reply_outcome_reports_success_and_failure_"
                "distinctly; server.rs call (`text` that is missing or not a string is \"\")",
        "send": [
            '{"jsonrpc":"2.0","id":20,"method":"tools/call","params":{"name":"reply","arguments":{"text":"   "}}}',
            '{"jsonrpc":"2.0","id":21,"method":"tools/call","params":{"name":"reply","arguments":{}}}',
            '{"jsonrpc":"2.0","id":22,"method":"tools/call","params":{"name":"reply"}}',
            '{"jsonrpc":"2.0","id":23,"method":"tools/call","params":{"name":"reply","arguments":{"text":5}}}',
            '{"jsonrpc":"2.0","id":24,"method":"tools/call","params":{"name":"reply","arguments":"hi"}}',
            '{"jsonrpc":"2.0","id":25,"method":"tools/call","params":{"name":"reply","arguments":'
            '{"text":"\\u2003\\n"}}}',
        ],
        "receive": [_text(str(i), EMPTY_BODY, True) for i in range(20, 26)],
    },
    {
        "name": "check_inbox_empty",
        "rust": "protocol.rs check_inbox_outcome_reports_success_and_failure_distinctly (empty case)",
        "send": [
            '{"jsonrpc":"2.0","id":30,"method":"tools/call","params":{"name":"check_inbox","arguments":{}}}',
            '{"jsonrpc":"2.0","id":31,"method":"tools/call","params":{"name":"check_inbox",'
            '"arguments":{"ignored":true}}}',
        ],
        "receive": [_text("30", "No new messages."), _text("31", "No new messages.")],
    },
]
