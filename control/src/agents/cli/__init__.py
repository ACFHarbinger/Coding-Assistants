"""The ``ca`` command line (``crates/cli``), in Python.

Same subcommands, flags, help text, output and exit codes as the Rust binary. It calls the store
modules in-process; ``ca tui`` runs the Rust TUI binary, which stays Rust.

| Module | Rust |
| --- | --- |
| ``clap`` | the clap 4.6 parser, help and error text the Rust binary links |
| ``spec`` | ``app/*.rs`` (the argument tree) |
| ``main`` | ``main.rs``, ``helpers::default_home`` |
| ``command`` | ``command/*.rs`` |
| ``agent``, ``inbox``, ``harness``, ``preflight`` | ``agent/``, ``io/``, ``harness/``, ``preflight.rs`` |
| ``serde_errors`` | serde_json's error text for typed CLI input |
| ``seams`` | store functions no lane has ported yet |
"""
