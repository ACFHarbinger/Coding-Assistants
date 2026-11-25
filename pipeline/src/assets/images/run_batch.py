#!/usr/bin/env python3
"""RP-10E batch runner: send ComfyUI prompt files to a local server.

Usage:
    python3 run_batch.py --dry-run [--only <asset_id>]
    python3 run_batch.py [--only <asset_id>] [--models-root <dir>]

Dry-run validates every prompt file and workflow against the lock files with
no server. A run probes COMFYUI_URL (default http://127.0.0.1:8188), sends one
job at a time, saves outputs to the prompt's target path inside game/, and
appends a provenance row per asset to provenance.jsonl.

Workflow files use the rp-comfy-segments@1 format: ordered segments with
named boundary inputs/outputs. The runner assembles a plain ComfyUI API
graph per prompt, enabling only the stages the prompt selects (the rest are
bypassed). Generation is the owner's run: if no server answers, stop after
--dry-run passes (RP-10E step 6).
"""

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import NoReturn

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402

TOOLS_DIR = _paths.COMFY_DATA_DIR
GAME_DIR = _paths.GAME_DIR
WORKFLOWS_DIR = TOOLS_DIR / "workflows"
PROMPTS_DIR = TOOLS_DIR / "prompts"
PROVENANCE_PATH = _paths.PROVENANCE_PATH

CORE_NODES = {
    "CheckpointLoaderSimple",
    "VAELoader",
    "CLIPTextEncode",
    "EmptyLatentImage",
    "KSampler",
    "VAEDecode",
    "VAEEncode",
    "ImageScaleBy",
    "LoadImage",
    "Canny",
    "LoraLoader",
    "ControlNetLoader",
    "ControlNetApply",
    "UpscaleModelLoader",
    "ImageUpscaleWithModel",
    "ImageScale",
    "SaveImage",
    "LoadBackgroundRemovalModel",
    "RemoveBackground",
    "InvertMask",
    "JoinImageWithAlpha",
    "VAEEncodeTiled",
    "VAEDecodeTiled",
    "ImageToMask",
    "SetLatentNoiseMask",
    "CLIPSetLastLayer",
    "ImageCompositeMasked",
    "MaskComposite",
    "SolidMask",
    "ColorTransfer",
    "Morphology",
    "ImageRGBToYUV",
    "ImageInvert",
    "ImageBlend",
}
IMPACT_NODES = {
    "UltralyticsDetectorProvider",
    "FaceDetailer",
    "BboxDetectorCombined_v2",
    "ImpactGaussianBlurMask",
}
NODE_PACK = {
    "FaceDetailer": "comfyui-impact-pack",
    "BboxDetectorCombined_v2": "comfyui-impact-pack",
    "ImpactGaussianBlurMask": "comfyui-impact-pack",
    "UltralyticsDetectorProvider": "comfyui-impact-subpack",
}
IPADAPTER_NODES = {"IPAdapterModelLoader", "CLIPVisionLoader", "IPAdapterAdvanced"}
PACK_NODES = IMPACT_NODES | IPADAPTER_NODES

MODEL_LOCK_KEYS = {
    "Illustrious-XL-v2.0.safetensors": "checkpoints/Illustrious-XL-v2.0.safetensors",
    "WAI-Nsfw-Illustrious-16.safetensors": "checkpoints/WAI-Nsfw-Illustrious-16.safetensors",
    "sdxl_vae.safetensors": "vae/sdxl_vae.safetensors",
    "diffusion_pytorch_model.fp16.safetensors": (
        "controlnet/diffusion_pytorch_model.fp16.safetensors"
    ),
    "xinsir_openpose_sdxl.safetensors": "controlnet/xinsir_openpose_sdxl.safetensors",
    "RealESRGAN_x4plus_anime_6B.pth": "upscale_models/RealESRGAN_x4plus_anime_6B.pth",
    "ip-adapter_sdxl_vit-h.safetensors": "ipadapter/ip-adapter_sdxl_vit-h.safetensors",
    "CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors": (
        "clip_vision/CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors"
    ),
    "bbox/face_yolov8m.pt": "ultralytics/bbox/face_yolov8m.pt",
    "bbox/hand_yolov8n.pt": "ultralytics/bbox/hand_yolov8n.pt",
    "RealESRGAN_x4plus.pth": "upscale_models/RealESRGAN_x4plus.pth",
    "birefnet.safetensors": "background_removal/birefnet.safetensors",
}

MODEL_INPUT_KEYS = {
    "ckpt_name",
    "vae_name",
    "control_net_name",
    "ipadapter_name",
    "ipadapter_file",
    "clip_name",
    "model_name",
    "lora_name",
    "bg_removal_name",
}


def lock_key(node, value):
    """Model store key for a model input value, or None when it is not pinned."""
    if node["class_type"] == "LoraLoader":
        return f"loras/{value}" if value else None
    return MODEL_LOCK_KEYS.get(value)


def is_model_input(node, key):
    return key in MODEL_INPUT_KEYS


def sha256_of(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fail(message) -> NoReturn:
    print(f"run_batch: {message}", file=sys.stderr)
    sys.exit(1)


def load_json(path, label):
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"{label}: {exc}")


class Context:
    def __init__(self, models_root=None):
        self.nodes_lock = load_json(TOOLS_DIR / "custom_nodes.lock.json", "custom_nodes.lock.json")
        self.models_root = models_root
        self.workflows = {}
        self.errors = []
        self.provenance_rows = []

    def workflow(self, name):
        if name not in self.workflows:
            self.workflows[name] = load_json(WORKFLOWS_DIR / f"{name}.json", f"workflow {name}")
        return self.workflows[name]


def prompt_files(only=None):
    # Nested dirs (prompts/character1/) are concept batches, not extra workflows.
    files = sorted(
        p for p in PROMPTS_DIR.rglob("*.json") if p.is_file() and not p.name.startswith("_")
    )
    if only:
        files = [p for p in files if p.stem == only]
        if not files:
            fail(f"no prompt file for asset id {only}")
    return files


def lora_settings(ctx, prompt):
    """LoRA name, strengths and trigger, overridden per prompt."""
    settings = {"name": "", "strength_model": 1.0, "strength_clip": 1.0, "trigger": ""}
    settings.update(prompt.get("lora") or {})
    return settings


def validate_prompt(ctx, prompt):
    pid = prompt.get("asset_id", "<missing asset_id>")
    for key in (
        "asset_id",
        "workflow",
        "seed",
        "width",
        "height",
        "ship_width",
        "ship_height",
        "target",
        "positive",
        "steps",
        "cfg",
        "sampler",
        "scheduler",
    ):
        if key not in prompt:
            ctx.errors.append(f"{pid}: missing key {key}")
    workflow = ctx.workflow(prompt.get("workflow", ""))
    if workflow.get("format") != "rp-comfy-segments@1":
        ctx.errors.append(f"{pid}: workflow {prompt.get('workflow')} has bad format")
        return
    segments = workflow.get("segments", {})
    for stage in prompt.get("stages", {}):
        if stage not in segments:
            ctx.errors.append(f"{pid}: unknown stage {stage}")
    stages = {**workflow.get("stage_defaults", {}), **prompt.get("stages", {})}
    for name, segment in segments.items():
        if segment.get("required") or stages.get(name):
            for node in segment.get("nodes", {}).values():
                cls = node.get("class_type")
                if cls not in CORE_NODES and cls not in PACK_NODES:
                    ctx.errors.append(f"{pid}: segment {name}: unknown node class {cls}")
                if cls in NODE_PACK and NODE_PACK[cls] not in [
                    n["id"] for n in ctx.nodes_lock.get("nodes", [])
                ]:
                    ctx.errors.append(f"{pid}: segment {name}: {cls} needs {NODE_PACK[cls]}")
    # Model references in enabled segments must be pinned.
    for name, segment in segments.items():
        if not (segment.get("required") or stages.get(name)):
            continue
        for node_name, node in segment.get("nodes", {}).items():
            for input_key, value in node.get("inputs", {}).items():
                if is_model_input(node, input_key) and isinstance(value, str):
                    model = lora_settings(ctx, prompt)["name"] if value == "${lora_name}" else value
                    key = lock_key(node, model)
                    if key is None:
                        ctx.errors.append(f"{pid}: {name}.{node_name}: unpinned model {model!r}")
    target = GAME_DIR / prompt.get("target", "")
    if not target.resolve().is_relative_to(GAME_DIR.resolve()):
        ctx.errors.append(f"{pid}: target escapes the game directory")
    if (
        "lock" not in segments
        and prompt.get("stages", {}).get("controlnet")
        and not (prompt.get("controlnet_image") or prompt.get("pose_image"))
    ):
        ctx.errors.append(f"{pid}: controlnet stage on without controlnet_image or pose_image")
    if prompt.get("stages", {}).get("ipadapter") and not prompt.get("ipadapter_image"):
        ctx.errors.append(f"{pid}: ipadapter stage on without ipadapter_image")
    if "lock" in segments:
        # character_lock turns its image stages on by default, so check the merged stages.
        if stages.get("lock") and not prompt.get("init_image"):
            ctx.errors.append(f"{pid}: lock stage on without init_image")
        if stages.get("repose") and not (prompt.get("pose_image") and prompt.get("pose_mask")):
            ctx.errors.append(f"{pid}: repose stage on without pose_image and pose_mask")
        for stage in (
            "repose",
            "free_face",
            "color_init",
            "controlnet",
            "refine",
            "lock_paste",
            "ink",
            "color_match",
        ):
            if stages.get(stage) and not stages.get("lock"):
                ctx.errors.append(f"{pid}: {stage} stage needs the lock stage")
    if stages.get("lock_paste") and not prompt.get("lock_box"):
        ctx.errors.append(f"{pid}: lock_paste stage on without lock_box")
    if prompt.get("stages", {}).get("line") and not prompt.get("controlnet_image"):
        ctx.errors.append(f"{pid}: line stage on without controlnet_image")


# Symbolic socket names used by the checked-in segment format, in API output order.
OUTPUT_SOCKETS = {
    "CheckpointLoaderSimple": ("model", "clip", "vae"),
    "VAELoader": ("vae",),
    "CLIPTextEncode": ("conditioning",),
    "EmptyLatentImage": ("LATENT",),
    "KSampler": ("LATENT",),
    "VAEDecode": ("IMAGE",),
    "VAEEncode": ("LATENT",),
    "ImageScaleBy": ("IMAGE",),
    "LoadImage": ("IMAGE", "MASK"),
    "Canny": ("IMAGE",),
    "ControlNetLoader": ("CONTROL_NET",),
    "ControlNetApply": ("CONDITIONING",),
    "IPAdapterModelLoader": ("IPADAPTER",),
    "CLIPVisionLoader": ("CLIP_VISION",),
    "IPAdapterAdvanced": ("MODEL",),
    "UltralyticsDetectorProvider": ("BBOX_DETECTOR", "SEGM_DETECTOR"),
    "FaceDetailer": ("IMAGE",),
    "LoraLoader": ("MODEL", "CLIP"),
    "LoadBackgroundRemovalModel": ("BG_MODEL",),
    "RemoveBackground": ("MASK",),
    "InvertMask": ("MASK",),
    "JoinImageWithAlpha": ("IMAGE",),
    "UpscaleModelLoader": ("UPSCALE_MODEL",),
    "ImageUpscaleWithModel": ("IMAGE",),
    "ImageScale": ("IMAGE",),
    "VAEEncodeTiled": ("LATENT",),
    "VAEDecodeTiled": ("IMAGE",),
    "ImageToMask": ("MASK",),
    "SetLatentNoiseMask": ("LATENT",),
    "CLIPSetLastLayer": ("CLIP",),
    "ImageCompositeMasked": ("IMAGE",),
    "MaskComposite": ("MASK",),
    "SolidMask": ("MASK",),
    "ColorTransfer": ("IMAGE",),
    "Morphology": ("IMAGE",),
    "ImageRGBToYUV": ("Y", "U", "V"),
    "ImageInvert": ("IMAGE",),
    "ImageBlend": ("IMAGE",),
    "BboxDetectorCombined_v2": ("MASK",),
    "ImpactGaussianBlurMask": ("MASK",),
}


def output_slot(node, socket):
    try:
        return OUTPUT_SOCKETS[node["class_type"]].index(socket)
    except (KeyError, ValueError):
        fail(f"unknown output socket {node['class_type']}.{socket}")


def validate_server_graph(graph, object_info):
    """Check the actual installed node interfaces before submitting any GPU job."""
    for node_id, node in graph.items():
        spec = object_info.get(node["class_type"])
        if spec is None:
            raise ValueError(f"{node_id}: server lacks {node['class_type']}")
        for key, definition in spec.get("input", {}).get("required", {}).items():
            if key not in node["inputs"]:
                raise ValueError(f"{node_id}: missing required input {key}")
            value = node["inputs"][key]
            if isinstance(value, list) and len(value) == 2 and isinstance(value[0], str):
                source = graph.get(value[0])
                source_spec = object_info.get(source["class_type"], {}) if source else {}
                outputs = source_spec.get("output", [])
                if type(value[1]) is not int or not 0 <= value[1] < len(outputs):
                    raise ValueError(f"{node_id}.{key}: invalid output link")
                if isinstance(definition[0], str) and definition[0] != outputs[value[1]]:
                    raise ValueError(f"{node_id}.{key}: output type mismatch")


TOKEN_RE = re.compile(r"\$\{([^{}]*)\}")


def substitute_tokens(ctx, pid, name, segment, params, value):
    """Substitute every ${token} embedded in a larger string with its param."""

    def embed(match):
        token = match.group(1)
        if token in segment.get("inputs", []):
            ctx.errors.append(
                f"{pid}: {name}: boundary input ${{{token}}} used inside a larger string"
            )
            return match.group(0)
        if token in params:
            return str(params[token])
        ctx.errors.append(f"{pid}: {name}: unknown token ${{{token}}}")
        return match.group(0)

    return TOKEN_RE.sub(embed, value)


def resolve_token(ctx, pid, segment, name, producers, params, value):  # noqa: PLR0911 (one return per token kind)
    """Turn one input value into a ComfyUI API value."""
    if isinstance(value, str) and value.startswith("@"):
        ref, _, slot = value[1:].partition(".")
        if ref not in segment["nodes"]:
            ctx.errors.append(f"{pid}: {name}: dangling ref {value}")
            return None
        return [f"{segment['__seg__']}.{ref}", output_slot(segment["nodes"][ref], slot)]
    if isinstance(value, str) and TOKEN_RE.fullmatch(value):
        token = value[2:-1]
        # Boundary inputs are graph links; positive/negative params are prompt text
        # only in the base CLIP encoding segment.
        if token in segment.get("inputs", []):
            if token not in producers:
                ctx.errors.append(f"{pid}: {name}: no producer for ${{{token}}}")
                return None
            node_id, slot = producers[token]
            return [node_id, slot]
        if token in params:
            resolved = params[token]
            uploaded = (
                "controlnet_image",
                "ipadapter_image",
                "init_image",
                "pose_image",
                "pose_mask",
            )
            if token in uploaded and resolved:
                return {"__upload__": resolved}
            return resolved
        ctx.errors.append(f"{pid}: {name}: unknown token ${{{token}}}")
        return None
    if isinstance(value, str) and "${" in value:
        return substitute_tokens(ctx, pid, name, segment, params, value)
    return value


def box_params(box: list | None, prefix: str, default: tuple) -> dict:
    """`<prefix>_x/_y/_w/_h` from a [x0, y0, x1, y1] box in ship pixels."""
    x0, y0, x1, y1 = box or default
    return {
        f"{prefix}_x": int(x0),
        f"{prefix}_y": int(y0),
        f"{prefix}_w": max(1, int(x1) - int(x0)),
        f"{prefix}_h": max(1, int(y1) - int(y0)),
    }


def face_keep_params(prompt: dict) -> dict:
    """The rectangle the face pass is kept in; the whole image by default."""
    full = (0, 0, prompt["ship_width"], prompt["ship_height"])
    return box_params(prompt.get("face_keep_box"), "face_keep", full)


def build_graph(ctx, prompt):
    """Assemble the ComfyUI API graph for one prompt."""
    pid = prompt["asset_id"]
    workflow = ctx.workflow(prompt["workflow"])
    segments = workflow["segments"]
    stages = {**workflow.get("stage_defaults", {}), **prompt.get("stages", {})}
    lora = lora_settings(ctx, prompt)
    trigger = lora["trigger"] + ", " if stages.get("lora") and lora["trigger"] else ""
    workflow_positive = workflow.get("positive_block", "")
    workflow_negative = workflow.get("negative_block", "")
    positive = trigger + ", ".join(
        part
        for part in (prompt.get("positive_prefix", ""), workflow_positive, prompt["positive"])
        if part
    )
    # character_lock: the face pass may get its own, shorter text (no outfit tags).
    face_text = (
        ", ".join(part for part in (workflow_positive, prompt["face_positive"]) if part)
        if prompt.get("face_positive")
        else positive
    )
    # character_lock: the repose repaint may get its own text too, so outfit tags that belong
    # elsewhere in the picture (a glove on the other hand) are not painted onto the moved limb.
    repose_text = (
        ", ".join(part for part in (workflow_positive, prompt["repose_positive"]) if part)
        if prompt.get("repose_positive")
        else positive
    )
    negative = ", ".join(
        part for part in (workflow_negative, prompt.get("negative_extra", "")) if part
    )
    params = {
        "asset_id": pid,
        "lora_name": lora["name"],
        "lora_strength_model": lora["strength_model"],
        "lora_strength_clip": lora["strength_clip"],
        "positive": positive,
        "face_text": face_text,
        "repose_text": repose_text,
        "negative": negative,
        "seed": prompt["seed"],
        "steps": prompt["steps"],
        "cfg": prompt["cfg"],
        "sampler": prompt["sampler"],
        "scheduler": prompt["scheduler"],
        "width": prompt["width"],
        "height": prompt["height"],
        "ship_width": prompt["ship_width"],
        "ship_height": prompt["ship_height"],
        "controlnet_image": prompt.get("controlnet_image", ""),
        "ipadapter_image": prompt.get("ipadapter_image", ""),
        "denoise": float(prompt.get("denoise", 1.0)),
        "init_image": prompt.get("init_image", ""),
        "pose_image": prompt.get("pose_image", ""),
        # character_lock repose: the area to repaint and how hard.
        "pose_mask": prompt.get("pose_mask", ""),
        "repose_denoise": float(prompt.get("repose_denoise", 0.9)),
        "pose_strength": float(prompt.get("pose_strength", 0.8)),
        # character_lock: how much of the lock the start image keeps (1.0 sharp, 0.0625 colour
        # areas only), the strength of the high-resolution pass, and of the face pass.
        "color_init_scale": float(prompt.get("color_init_scale", 1.0)),
        "refine_denoise": float(prompt.get("refine_denoise", 0.3)),
        "face_denoise": float(prompt.get("face_denoise", 0.35)),
        "face_box_grow": int(prompt.get("face_box_grow", 0)),
        "free_face_shrink": float(prompt.get("free_face_shrink", 0.0625)),
        "face_pass_grow": int(prompt.get("face_pass_grow", 10)),
        "face_top_trim": int(prompt.get("face_top_trim", 0)),
        **face_keep_params(prompt),
        **box_params(prompt.get("lock_box"), "lock_box", (0, 0, 1, 1)),
        **box_params(prompt.get("lock_box2"), "lock_box2", (0, 0, 1, 1)),
        "lock_box2_on": 1.0 if prompt.get("lock_box2") else 0.0,
        "free_face_trim": round(
            int(prompt.get("face_top_trim", 0)) * prompt["height"] / prompt["ship_height"]
        ),
        "ink_strength": float(prompt.get("ink_strength", 1.0)),
    }
    graph = {}
    producers: dict[str, tuple[str, int]] = {}
    for name in workflow["pipeline"]:
        segment = segments[name]
        if not (segment.get("required") or stages.get(name)):
            continue
        segment = dict(segment)
        segment["__seg__"] = name
        for node_name, node in segment["nodes"].items():
            global_id = f"{name}.{node_name}"
            inputs = {}
            for input_key, value in node.get("inputs", {}).items():
                inputs[input_key] = resolve_token(
                    ctx,
                    pid,
                    segment,
                    f"{name}.{node_name}.{input_key}",
                    producers,
                    params,
                    value,
                )
            graph[global_id] = {"class_type": node["class_type"], "inputs": inputs}
        for token, ref in segment.get("outputs", {}).items():
            if ref is None:
                continue
            ref_node, _, slot = ref[1:].partition(".")
            producers[token] = (f"{name}.{ref_node}", output_slot(segment["nodes"][ref_node], slot))
    if not any(n["class_type"] == "SaveImage" for n in graph.values()):
        ctx.errors.append(f"{pid}: graph has no SaveImage node")
    for node_id, node in graph.items():
        for input_key, value in node["inputs"].items():
            if isinstance(value, str) and "${" in value:
                ctx.errors.append(f"{pid}: {node_id}.{input_key}: unresolved token in {value!r}")
    return graph


def verify_local_models(ctx, enabled_model_keys):
    """When --models-root is given, check presence of used models."""
    if not ctx.models_root:
        return
    root = Path(ctx.models_root)
    for key in sorted(enabled_model_keys):
        if not (root / key).is_file():
            ctx.errors.append(f"{key} not found under {root}")


def used_model_keys(graph):
    keys = set()
    for node in graph.values():
        for input_key, value in node["inputs"].items():
            if is_model_input(node, input_key) and isinstance(value, str) and lock_key(node, value):
                keys.add(lock_key(node, value))
    return keys


def comfy_get(url, timeout=5):
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.loads(response.read())


def comfy_post_json(url, payload, timeout=30):
    data = json.dumps(payload).encode()
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read())


def comfy_upload_image(base_url, path, timeout=60):
    boundary = "----rp10e"
    body = (
        (
            f'--{boundary}\r\nContent-Disposition: form-data; name="image"; '
            f'filename="{Path(path).name}"\r\nContent-Type: application/octet-stream\r\n\r\n'
        ).encode()
        + Path(path).read_bytes()
        + f"\r\n--{boundary}--\r\n".encode()
    )
    request = urllib.request.Request(
        f"{base_url}/upload/image",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read())["name"]


def upload_stage_images(ctx, base_url, graph):
    for node in graph.values():
        for input_key, value in node["inputs"].items():
            if isinstance(value, dict) and "__upload__" in value:
                source = Path(value["__upload__"])
                if not source.is_file():
                    fail(f"stage image not found: {source}")
                node["inputs"][input_key] = comfy_upload_image(base_url, source)


def run_job(base_url, graph):
    result = comfy_post_json(f"{base_url}/prompt", {"prompt": graph})
    prompt_id = result["prompt_id"]
    deadline = time.time() + 1800
    while time.time() < deadline:
        time.sleep(2)
        history = comfy_get(f"{base_url}/history/{prompt_id}")
        if prompt_id not in history:
            continue
        record = history[prompt_id]
        if record.get("status", {}).get("status_str") == "error":
            fail(f"ComfyUI job {prompt_id} failed: {record.get('status')}")
        outputs = record.get("outputs", {})
        if not outputs:
            continue
        return prompt_id, outputs
    fail("job timed out after 30 minutes")


def save_outputs(ctx, base_url, prompt, outputs, graph):
    pid = prompt["asset_id"]
    saved = []
    for node_id, node in graph.items():
        if node["class_type"] != "SaveImage":
            continue
        for image in outputs.get(node_id, {}).get("images", []):
            query = urllib.parse.urlencode(
                {
                    "filename": image["filename"],
                    "subfolder": image.get("subfolder", ""),
                    "type": image.get("type", "output"),
                }
            )
            with urllib.request.urlopen(f"{base_url}/view?{query}", timeout=120) as response:
                data = response.read()
            target = GAME_DIR / prompt["target"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            saved.append(str(target.relative_to(GAME_DIR)))
    if not saved:
        fail(f"{pid}: no images returned")
    return saved


def provenance_row(ctx, prompt, graph, prompt_id, saved):
    models = sorted(used_model_keys(graph))
    return {
        "asset_id": prompt["asset_id"],
        "date": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "prompt_id": prompt_id,
        "workflow": prompt["workflow"],
        "workflow_sha256": sha256_of(WORKFLOWS_DIR / f"{prompt['workflow']}.json"),
        "prompt_sha256": sha256_of(
            Path(prompt.get("_prompt_path") or (PROMPTS_DIR / f"{prompt['asset_id']}.json"))
        ),
        "seed": prompt["seed"],
        "models": models,
        "outputs": saved,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run", action="store_true", help="validate only; no server contact beyond nothing"
    )
    parser.add_argument("--only", help="run a single asset id")
    parser.add_argument("--models-root", help="ComfyUI models/ directory to verify hashes against")
    args = parser.parse_args()

    ctx = Context(models_root=args.models_root)
    files = prompt_files(args.only)
    prompts = []
    for path in files:
        prompt = load_json(path, path.name)
        prompt["_prompt_path"] = str(path)
        prompts.append(prompt)
    seen_ids = set()
    for prompt in prompts:
        asset_id = prompt.get("asset_id", "<missing>")
        if asset_id in seen_ids:
            ctx.errors.append(f"duplicate asset_id {asset_id}")
        seen_ids.add(asset_id)
    graphs = {}
    all_models = set()
    for prompt in prompts:
        before_errors = len(ctx.errors)
        validate_prompt(ctx, prompt)
        if len(ctx.errors) != before_errors:
            continue
        graph = build_graph(ctx, prompt)
        graphs[prompt["asset_id"]] = graph
        all_models |= used_model_keys(graph)
    if ctx.errors:
        for error in ctx.errors:
            print(f"run_batch: ERROR: {error}", file=sys.stderr)
        sys.exit(1)

    verify_local_models(ctx, all_models)
    if ctx.errors:
        for error in ctx.errors:
            print(f"run_batch: ERROR: {error}", file=sys.stderr)
        sys.exit(1)

    print(f"run_batch: {len(prompts)} prompt file(s) valid; {len(all_models)} model(s) referenced.")
    if args.dry_run:
        print("run_batch: dry-run PASS")
        return

    base_url = os.environ.get("COMFYUI_URL", "http://127.0.0.1:8188").rstrip("/")
    try:
        stats = comfy_get(f"{base_url}/system_stats", timeout=5)
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        print("run_batch: no ComfyUI server answered at", base_url, file=sys.stderr)
        print(
            "run_batch: generation is the owner's run (RP-10E step 6); stopping after dry-run.",
            file=sys.stderr,
        )
        sys.exit(2)
    print(f"run_batch: ComfyUI up (devices: {[d.get('name') for d in stats.get('devices', [])]})")

    if not args.models_root:
        fail("generation requires --models-root to verify the models are present")
    try:
        object_info = comfy_get(f"{base_url}/object_info")
        for graph in graphs.values():
            validate_server_graph(graph, object_info)
    except (ValueError, urllib.error.URLError) as exc:
        fail(f"server graph validation failed: {exc}")

    with PROVENANCE_PATH.open("a") as provenance:
        for prompt in prompts:
            graph = graphs[prompt["asset_id"]]
            upload_stage_images(ctx, base_url, graph)
            prompt_id, outputs = run_job(base_url, graph)
            saved = save_outputs(ctx, base_url, prompt, outputs, graph)
            row = provenance_row(ctx, prompt, graph, prompt_id, saved)
            provenance.write(json.dumps(row) + "\n")
            print(f"run_batch: {prompt['asset_id']} -> {saved}")
    print(f"run_batch: done; provenance in {PROVENANCE_PATH}")


if __name__ == "__main__":
    main()
