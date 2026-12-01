"""control/controllers: every registered command resolves and --help exits 0."""

from __future__ import annotations

import contextlib
import io
import unittest

from controllers import router, studio_dispatch, tools_dispatch
from controllers.cli.arg_parser import build_studio_parser
from controllers.cli.runner import import_target


def _subcommands(parser) -> set[str]:
    for action in parser._actions:  # noqa: SLF001 - argparse has no public accessor
        if getattr(action, "choices", None) and action.dest == "command":
            return set(action.choices)
    return set()


class ControllersTest(unittest.TestCase):
    def test_every_studio_subcommand_has_a_dispatcher(self):
        self.assertEqual(_subcommands(build_studio_parser()), set(studio_dispatch.COMMANDS))

    def test_every_tool_target_resolves(self):
        for name, target in tools_dispatch.TOOLS.items():
            with self.subTest(name=name):
                self.assertTrue(callable(import_target(target)))
                self.assertIn(name, tools_dispatch.HELP)

    def test_tool_and_studio_names_do_not_overlap(self):
        self.assertFalse(set(tools_dispatch.TOOLS) & set(studio_dispatch.COMMANDS))

    def test_src_main_is_the_studio_dispatcher(self):
        from src.main import main

        self.assertIs(main, studio_dispatch.main)

    def _help_exits_zero(self, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            try:
                rc = router.main(argv)
            except SystemExit as exc:
                rc = exc.code
        self.assertIn(rc, (0, None), argv)
        self.assertTrue(out.getvalue())

    def test_help(self):
        for argv in (["--help"], ["task", "--help"], ["serve", "--help"], ["board", "--help"],
                     ["lore-lint", "--help"], ["sandbox", "--help"], ["accounts", "--help"]):
            with self.subTest(argv=argv):
                self._help_exits_zero(argv)

    def test_unknown_command_exits_2(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(router.main(["no-such-command"]), 2)


if __name__ == "__main__":
    unittest.main()
