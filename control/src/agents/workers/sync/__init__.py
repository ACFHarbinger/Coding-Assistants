"""The sync encryption worker: seals and opens CAS1 objects with ChaCha20-Poly1305.

Runs under the repo ``.venv`` (``cryptography``); the control server calls it through
``src.agents.sync.crypto``. Methods, all bytes as base64:

| Method | Params | Result |
| --- | --- | --- |
| ``seal`` | ``{key, kind, data}`` | ``{object}``: the CAS1 bytes, with a fresh random nonce |
| ``open`` | ``{key, data}`` | ``{kind, data}``: the kind byte and the plaintext |

A refused object (bad header, wrong key, tampered bytes) is a 422 error with Rust's message,
never the key, the nonce or any plaintext. The key is used as is: there is no key derivation.
"""
