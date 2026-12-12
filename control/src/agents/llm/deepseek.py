"""Official DeepSeek Harness (``dsh``) one-shot completions.

The attended surface is the web app (``dsh --profile web``), owned by ``harness.web_app``.
This module is the headless task path: one prompt in, the final answer on stdout, then exit.
There is no ``--model`` flag. ``deepseek_completion`` lives in ``llm.llm`` next to the other
CLI providers so it can reuse ``_spawn``.
"""

from __future__ import annotations

from src.agents.harness.deepseek_spawn import deepseek_headless_args

__all__ = ["deepseek_headless_args", "deepseek_unavailable"]


def deepseek_unavailable(error: object) -> str:
    return (
        "DeepSeek unavailable: the official dsh harness is not installed or failed to start "
        f"({error}). Install @deepseek-ai/dsh (https://github.com/deepseek-ai/deepseek-harness) "
        "or build vendor/deepseek-harness."
    )
