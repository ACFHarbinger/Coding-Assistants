"""Multi-role task orchestration (``src-tauri/src/agent``, lane P11 part 2).

| Module | Rust |
| --- | --- |
| ``commands`` | ``run_agent_task``, ``submit_user_input``, ``cancel_task`` (``src-tauri/src/lib.rs``) |
| ``orchestrator`` | ``orchestrator.rs``: the role loop and the interactive completion |
| ``prompt_builder`` | ``prompt_builder.rs`` |
| ``write_bridge`` | ``write_bridge.rs``: ``[[WRITE]]``, ``[[APPEND]]``, ``[[EDIT]]`` markers |
| ``turn_markers`` | ``turn_markers.rs``: ASK_USER, SUBORCH, ASK_AGENT precedence |
| ``suborch`` | ``suborch.rs``: C16 specialist calls |
| ``budget`` | ``budget.rs``: the provider-call gate around each call |
| ``task_state`` | ``task_state.rs``: per-task cancel flag, input channel, MCP config path |
| ``memory_recall``, ``memory_format`` | ``memory_recall.rs``, ``memory_format.rs`` |
| ``periodic_consolidation`` | ``periodic_consolidation.rs`` (end of task, not a timer) |
| ``types`` | ``types.rs`` and ``ModelConfig`` |
| ``llm_seam`` | the one import of ``src.agents.llm`` (lane P11 part 1) |

File IO is ``src.agents.file_tools`` (``core/file_tools.rs``). The routes are
``routes/run.py``.
"""
