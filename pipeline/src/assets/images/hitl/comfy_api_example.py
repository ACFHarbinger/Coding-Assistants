#!/usr/bin/env python3
"""Validate a ComfyUI API-format graph, and optionally queue it.

The browser "Save" file is the UI format. The HTTP API wants the API format
(Save (API Format) in the menu): a JSON object of node id to
{class_type, inputs}. That is the shape POST /prompt expects. See
https://docs.comfy.org/development/comfyui-server/comms_routes

    python3 pipeline/src/assets/images/hitl/comfy_api_example.py --dry-run --graph graph.json
    python3 pipeline/src/assets/images/hitl/comfy_api_example.py --example
    # Live queue only when the owner has started ComfyUI and asked for it:
    python3 pipeline/src/assets/images/hitl/comfy_api_example.py --submit --graph graph.json

--submit polls GET /history/{prompt_id}. It does not open a WebSocket.
The official client uses ws://host/ws?clientId=... and waits for an
"executing" message whose node is null. run_batch.py remains the pinned
runner for assets in this repo. This file is the small example.
"""

import argparse
import json
import sys
import uuid
import urllib.request
from pathlib import Path

# A graph that validates offline. It is not a project workflow and it names
# no checkpoint, so a mistaken --submit cannot load a model by itself.
EXAMPLE_GRAPH = {
    "6": {
        "class_type": "CLIPTextEncode",
        "inputs": {
            "text": "original character, flat anime cel shading",
            "clip": ["4", 1],
        },
    },
    "4": {
        "class_type": "CheckpointLoaderSimple",
        "inputs": {"ckpt_name": "PUT_A_PINNED_CHECKPOINT_HERE.safetensors"},
    },
}


def validate_api_graph(graph):
    """Return problems. An API graph is a non-empty object of nodes."""
    problems = []
    if not isinstance(graph, dict) or not graph:
        return ["API graph must be a non-empty JSON object of node id to node"]
    for node_id, node in graph.items():
        if not isinstance(node, dict):
            problems.append(f"{node_id}: node is not an object")
            continue
        if not isinstance(node.get("class_type"), str) or not node["class_type"]:
            problems.append(f"{node_id}: missing class_type")
        if not isinstance(node.get("inputs"), dict):
            problems.append(f"{node_id}: missing inputs object")
        if "${" in json.dumps(node):
            problems.append(f"{node_id}: unsubstituted ${{ token")
    return problems


def queue_prompt(graph, base_url, client_id, opener=urllib.request.urlopen, timeout=30):
    """POST /prompt. Returns the parsed JSON. Does not run unless called."""
    body = json.dumps({"prompt": graph, "client_id": client_id}).encode("utf-8")
    request = urllib.request.Request(
        base_url.rstrip("/") + "/prompt",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with opener(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph")
    parser.add_argument("--example", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--submit", action="store_true")
    parser.add_argument("--url", default="http://127.0.0.1:8188")
    args = parser.parse_args(argv)
    if args.example and args.graph:
        print("pass either --example or --graph", file=sys.stderr)
        return 2
    if args.example:
        graph = EXAMPLE_GRAPH
    elif args.graph:
        graph = json.loads(Path(args.graph).read_text(encoding="utf-8"))
    else:
        print("pass --graph or --example", file=sys.stderr)
        return 2
    problems = validate_api_graph(graph)
    if problems:
        for problem in problems:
            print(f"comfy graph: {problem}", file=sys.stderr)
        return 1
    print(f"api graph ok: {len(graph)} nodes")
    if args.submit:
        client_id = str(uuid.uuid4())
        result = queue_prompt(graph, args.url, client_id)
        print(json.dumps(result, indent=2))
        return 0
    # Default and --dry-run both stop before the network.
    return 0


if __name__ == "__main__":
    sys.exit(main())
