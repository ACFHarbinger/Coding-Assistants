"""Workspace files, checks, process discovery and the model list (lane P16).

| Module | Rust source |
| --- | --- |
| ``files`` | ``core/agent_resources.rs``, ``core/hidden_path.rs``; ``get_resource_content`` and ``read_file_absolute`` in ``lib.rs`` |
| ``validate`` | ``core/workspace.rs`` |
| ``processes`` | ``core/process_detector.rs``, ``crates/hub/src/proc.rs`` |
| ``models`` | ``get_available_models`` in ``lib.rs``, ``LLMClient::list_models`` |
| ``rustpath`` | the ``std::path`` component rules these ports compare with |

Routes: ``routes/workspace.py`` and ``routes/models.py``.
"""
