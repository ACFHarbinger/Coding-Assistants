"""The secret worker: the OS keychain (``keyring``) and the vault cipher (``cryptography``).

Runs under the repo ``.venv``; the control server calls it through ``src.agents.secret``. It
holds no policy: envelopes, key validation, the vault file and its format stay on the server.
Methods (bytes as base64):

| Method | Params | Result |
| --- | --- | --- |
| ``backend`` | ``{}`` | ``{name}``: the ``keyring`` backend class in use |
| ``probe`` | ``{service, account}`` | ``{available}``: false when the keychain is locked or missing |
| ``get`` | ``{service, account}`` | ``{password}``: the stored password, or null |
| ``set`` | ``{service, account, password}`` | ``{}`` |
| ``delete`` | ``{service, account}`` | ``{}``; deleting a missing entry is not an error |
| ``seal`` | ``{key, nonce, aad, data}`` | ``{data}``: ChaCha20-Poly1305 ciphertext and tag |
| ``open`` | ``{key, nonce, aad, data}`` | ``{data}``: the plaintext |

Refusals: a locked or unreachable keychain is 503, any other keychain fault 500, a ciphertext
that does not open 422, bad params 400. Messages never carry a password or plaintext.
Tests point ``keyring`` at a fake backend (``keyringrc.cfg`` under a temp ``XDG_CONFIG_HOME``);
nothing here chooses a backend itself.
"""
