"""Ask a loopback llama.cpp server for prompt wording. The reply is not saved."""

from __future__ import annotations

import http.client
import json

_HOST = "127.0.0.1"
_PORTS = {9932, 9933}
_SYSTEM = (
    "Revise this into one T0 anime illustration prompt for a card game. "
    "No nudity, no sexual content, and every character is an adult. "
    "Return only the prompt text."
)


def assist(prompt: str, port: int = 9933) -> dict:
    if port not in _PORTS:
        return {"available": False, "text": "", "error": "llama.cpp port must be 9932 or 9933"}
    if not isinstance(prompt, str) or not prompt.strip():
        return {"available": False, "text": "", "error": "prompt is empty"}
    try:
        connection = http.client.HTTPConnection(_HOST, port, timeout=3)
        connection.request("GET", "/v1/models")
        response = connection.getresponse()
        payload = json.loads(response.read(8000).decode("utf-8", "replace") or "{}")
        models = payload.get("data") if isinstance(payload, dict) else None
        model = ""
        if isinstance(models, list) and models and isinstance(models[0], dict):
            model = str(models[0].get("id") or "")
        if response.status != 200 or not model:
            connection.close()
            return {"available": False, "text": "", "error": "local model did not list a model"}
        body = json.dumps(
            {
                "model": model,
                "temperature": 0.4,
                "max_tokens": 400,
                "messages": [
                    {"role": "system", "content": _SYSTEM},
                    {"role": "user", "content": prompt[:4000]},
                ],
            }
        ).encode()
        connection.request("POST", "/v1/chat/completions", body=body, headers={"Content-Type": "application/json"})
        reply = connection.getresponse()
        raw = reply.read(16000).decode("utf-8", "replace")
        connection.close()
        parsed = json.loads(raw or "{}")
        text = ""
        choices = parsed.get("choices") if isinstance(parsed, dict) else None
        if isinstance(choices, list) and choices:
            message = choices[0].get("message") if isinstance(choices[0], dict) else None
            if isinstance(message, dict):
                text = str(message.get("content") or "").strip()
        if reply.status != 200 or not text:
            return {"available": False, "text": "", "error": "local model returned no text"}
        return {"available": True, "text": text, "error": ""}
    except (OSError, http.client.HTTPException, TimeoutError, json.JSONDecodeError) as exc:
        return {"available": False, "text": "", "error": str(exc)}
