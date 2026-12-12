#!/usr/bin/python3
"""Stand-in for the OpenToonz binary in fixture scenarios.

The first argument picks what it does. It never renders and never touches the
network; ``marker`` leaves a file beside ``bin/`` so a test can tell it ran.
"""

import json
import os
import signal
import sys

KEYS = ("HOME", "CA_HOME", "CA_MCP_WORKSPACE")


def main() -> int:
    argv = sys.argv[1:]
    mode = argv[0] if argv else "echo"
    out = sys.stdout.buffer
    if mode == "echo":
        report = {
            "argv": argv,
            "cwd": os.getcwd(),
            "env": {key: os.environ[key] for key in KEYS if key in os.environ},
            "stdin_bytes": len(sys.stdin.buffer.read()),
        }
        out.write((json.dumps(report, sort_keys=True) + "\n").encode())
    elif mode == "marker":
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "ran.marker"), "w", encoding="utf-8") as handle:
            handle.write("ran\n")
        out.write(b"marker written\n")
    elif mode == "exit":
        out.write(b"partial output\n")
        sys.stderr.write("render failed\n")
        return int(argv[1])
    elif mode == "both":
        out.write(b"to stdout\n")
        sys.stdout.flush()
        sys.stderr.write("to stderr\n")
    elif mode == "signal":
        out.write(b"about to die\n")
        out.flush()
        os.kill(os.getpid(), signal.SIGKILL)
    elif mode == "latin1":
        out.write(b"caf\xe9 \xff\xfe ok\n")
        sys.stderr.buffer.write(b"\xc3 truncated\xe2\x82\n")
    elif mode == "badutf8":
        out.write(b"\xed\xa0\x80|\xc0\xaf|\xf0\x9f\x98|\xf4\x90\x80\x80|\xe2\x82\xac|\xf0\x9f\x98\x80|\xe2\x28\xa1|\x80\x80|\xf0\x9f\n")
        sys.stderr.buffer.write(b"\xe0\x80\xaf \xef\xbf\xbe \xf8\x88\x80\x80\x80 end \xc3")
    elif mode == "whitespace":
        out.write(" 　 \x1c hi \x1f there  \x85\n\x0b\n".encode())
        sys.stderr.buffer.write(b"\r\n  err  \r\n\n")
    elif mode == "empty":
        pass
    elif mode == "big":
        out.write(("line of render output\n" * 400).encode())
    elif mode == "stdin":
        out.write(f"stdin bytes: {len(sys.stdin.buffer.read())}\n".encode())
    else:
        out.write(f"unknown mode {mode}\n".encode())
        return 64
    out.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
