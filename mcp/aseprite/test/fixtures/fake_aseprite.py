#!/usr/bin/env python3
"""Stand-in for ``aseprite -b --script dispatch.lua`` in fixture scenarios.

Reads ``--script-param key=value`` pairs and prints according to ``mode``.
Never opens a sprite; never touches the network.
"""

import json
import sys


def main() -> int:
    argv = sys.argv[1:]
    params = {}
    for i, arg in enumerate(argv):
        if arg == "--script-param" and i + 1 < len(argv):
            key, _, value = argv[i + 1].partition("=")
            params[key] = value
    mode = params.get("mode", "echo")
    out = sys.stdout.buffer
    if mode == "echo":
        out.write((json.dumps({"ok": True, "result": {"argv": argv}}) + "\n").encode())
    elif mode == "noise":
        out.write(b'Aseprite batch\n{not json yet\n{"ok":true,"result":"chosen"}\ndone\n')
    elif mode == "bad_json":
        out.write(b"{oops\n")
    elif mode == "error":
        out.write(b'{"ok":false,"error":"file not found: /x/missing.ase"}\n')
    elif mode == "nojson":
        out.write(b"hello\n")
        sys.stderr.write("  Lua error: boom  \n")
        return 1
    elif mode == "nojson_quiet":
        return 3
    elif mode == "string":
        out.write(b'{"ok":true,"result":"saved"}\n')
    elif mode == "crlf":
        out.write(b'{"ok":true,"result":"crlf"}\r\n')
    elif mode == "latin1":
        out.write(b'{"ok":true,"result":"caf\xe9"}\n')
    elif mode == "indented":
        out.write('　  {"ok":true,"result":{"w":2,"h":1}}'.encode())
    elif mode == "exit_code":
        out.write(b'{"ok":true,"result":null}\n')
        return 9
    elif mode == "no_newline":
        out.write(b'{"ok":true,"result":[1,2.5]}')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
