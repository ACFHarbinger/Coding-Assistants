"""LLM and provider HTTP clients (``src-tauri/src/client``, lane P11 part 1).

Standard library only. Every request has a timeout, every key is read at call time through
``src.agents.secret.resolve`` and sent only in ``Authorization`` (or a child's environment), and
no key reaches an error text, an event or a log. Rust's async functions are blocking functions
here; a streaming callback is a callable argument; ``bus`` is where ``agent-event`` events go
(``None``: ``src.agents.events.publish``); ``token`` is the cancel flag (``threading.Event``).
Rust's ``Err(String)`` is ``JobError`` with the same text; the HTTP paths raise
``DirectHttpError`` (a ``JobError``).

| Rust file | Module | Public names |
| --- | --- | --- |
| ``client/mod.rs`` | ``llm`` (this package) | the modules below |
| ``client/llm.rs`` | ``llm.llm`` | ``ModelConfig``, ``LLMClient`` (``new``, ``chat_completion``, ``list_models``); private in Rust but named the same: ``ProviderLimiter``, ``provider_limiter``, ``wait_for_rate_limit``, ``is_vibe_provider``, ``direct_http_completion``, ``muse_completion``, ``vibe_completion``, ``deepseek_completion``, ``opencode_completion``; the endpoint seam ``set_attached_endpoint`` |
| ``client/deepseek.rs`` | ``llm.deepseek`` | ``deepseek_unavailable``, ``deepseek_headless_args`` |
| ``client/providers.rs`` | ``llm.providers`` | ``VIBE_FALLBACK_MODELS``, ``opencode_model_spec``, ``opencode_run_args``, ``parse_opencode_models``, ``vibe_programmatic_supported``, ``vibe_is_authenticated``, ``vibe_home_from_env``, ``vibe_run_args``, ``vibe_unavailable_not_installed``, ``vibe_unavailable_unsupported``, ``vibe_unavailable_unauthenticated``, ``MUSE_MODEL_API_BASE_URL``, ``MUSE_DEFAULT_MODEL``, ``MUSE_FALLBACK_MODELS``, ``MUSE_REQUEST_TIMEOUT_SECS``, ``is_muse_provider``, ``canonical_rate_limit_key``, ``muse_is_authenticated``, ``muse_chat_completions_url``, ``muse_request_body``, ``muse_response_text``, ``muse_unavailable_unauthenticated``, ``muse_unavailable_request`` |
| ``client/stream.rs`` | ``llm.stream`` | ``stream_cli_child`` (and ``exit_status_text``) |
| ``client/events.rs`` | ``llm.events`` | ``emit_http_result`` |
| ``client/openrouter_turn.rs`` | ``llm.openrouter_turn`` | ``openrouter_completion`` |
| ``client/grok_bot_turn.rs`` | ``llm.grok_bot_turn`` | ``grok_bot_completion`` |
| ``client/muse_http.rs`` | ``llm.muse_http`` | ``muse_chat_request``, ``muse_chat_request_to``, ``muse_chat_turn``, ``muse_chat_turn_to`` |
| ``client/http/mod.rs`` | ``llm.http`` | ``http_catalog_models``, ``is_openai_provider``, ``is_lm_studio_provider``, ``is_direct_http_provider``, ``LM_STUDIO_DEFAULT_BASE``, ``openai_is_authenticated``, ``openai_unavailable_unauthenticated``, and the ``pub use`` re-exports |
| ``client/http/complete.rs`` | ``llm.http.complete`` | ``OPENAI_DEFAULT_BASE``, ``OPENAI_DEFAULT_MODEL``, ``OPENAI_FALLBACK_MODELS``, ``OPENAI_REQUEST_TIMEOUT_SECS``, ``TokenUsage`` (``from_openai``, ``to_json``, ``to_json_with_cost``), ``ChatResult`` (``usage_json``), ``normalize_api_base``, ``chat``, ``chat_stream`` |
| ``client/http/error.rs`` | ``llm.http.error`` | ``DirectHttpError`` (variants ``Unauthenticated``, ``Transport``, ``Timeout``, ``Api``, ``InvalidResponse``, ``Cancelled``; ``code``, ``unavailable``, ``is_retryable``), ``map_openai_error`` (with ``OpenAIError`` standing in for async-openai's error) |
| ``client/http/gateway.rs`` | ``llm.http.gateway`` | ``OPENROUTER_DEFAULT_BASE``, ``OPENROUTER_DEFAULT_MODEL``, ``OPENROUTER_FALLBACK_MODELS``, ``OPENROUTER_REQUEST_TIMEOUT_SECS``, ``is_openrouter_provider``, ``openrouter_is_authenticated``, ``openrouter_unavailable_unauthenticated``, ``split_fallback_models``, ``usage_from_openrouter_json``, ``openrouter_chat_url``, ``openrouter_chat_to``, ``chat_with_fallback`` |
| ``client/http/grok_bot.rs`` | ``llm.http.grok_bot`` | ``GROK_BOT_DEFAULT_BASE``, ``GROK_BOT_DEFAULT_MODEL``, ``GROK_BOT_FALLBACK_MODELS``, ``GROK_BOT_REQUEST_TIMEOUT_SECS``, ``is_grok_bot_provider``, ``grok_bot_is_authenticated``, ``grok_bot_unavailable_unauthenticated``, ``resolve_grok_bot_key`` |

Not here: ``endpoint_auth.rs`` (``secret.endpoint``), ``endpoint_health.rs`` and
``endpoint_link.rs`` (other lanes). ``_wire`` (one HTTP request with a deadline and a cancel
flag, and the SSE reader), ``_shape`` (serde-style JSON checks) and ``_bus`` are this port's own.
"""
