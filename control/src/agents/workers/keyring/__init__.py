"""The secret worker: the OS keychain (``keyring``) and the vault cipher (``cryptography``).

Runs under the repo ``.venv``; the control server calls it through ``src.agents.secret``. It
holds no policy: envelopes, key validation, the vault file and its format stay on the server.
Methods (bytes as base64):

| Method | Params | Result |
| --- | --- | --- |
| ``backend`` | ``{}`` | ``{name}``: the ``keyring`` backend class in use |
| ``probe`` | ``{service, account}`` | ``{available}``: false when the keychain is locked or missing |
| ``get`` | ``{service, account}`` | ``{password}``: the stored password, or null |
| ``set`` | ``{service, account, password}`` | ``{}``; every earlier entry for the key goes first |
| ``delete`` | ``{service, account}`` | ``{}``; removes every entry for the key; a missing one is fine |
| ``seal`` | ``{key, nonce, aad, data}`` | ``{data}``: ChaCha20-Poly1305 ciphertext and tag |
| ``open`` | ``{key, nonce, aad, data}`` | ``{data}``: the plaintext |

Refusals: a locked or unreachable keychain, or a fault from below ``keyring`` (D-Bus, OS), is
503; another ``keyring`` error 500; a ciphertext that does not open 422; bad params 400.
Every backend or cipher exception is answered with fixed text (its type name), so neither a
reply nor the worker log (no traceback is printed) ever carries a password or plaintext.

Secret Service holds items by attributes, and Rust's ``keyring`` tags its items differently
from Python's (``target``/``application``), so one service and account can hold two items.
``set`` and ``delete`` therefore remove every match, not just the first.
Tests point ``keyring`` at a fake backend (``keyringrc.cfg`` under a temp ``XDG_CONFIG_HOME``);
nothing here chooses a backend itself.
"""
