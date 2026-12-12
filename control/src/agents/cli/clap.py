"""The parts of clap 4.6.6 the ``ca`` CLI uses, so help and errors print the same bytes.

Ported from ``clap_builder`` 4.6.6 with the features the Rust ``ca`` was built with
(``std``, ``color``, ``help``, ``usage``, ``error-context``, ``suggestions``, ``derive``,
``env``; not ``wrap_help`` or ``unicode``). That fixes the terminal width at 100 for the
"help on the next line" decision, turns off text wrapping, and counts display width in chars.

| Python | clap_builder source |
| --- | --- |
| ``Arg`` / ``Command`` | ``builder/arg.rs``, ``builder/command.rs`` (the derive defaults) |
| ``_Parser`` | ``parser/parser.rs`` (``parse``, ``react``, ``resolve_pending``) |
| ``_validate`` | ``parser/validator.rs`` |
| ``help_text`` | ``output/help_template.rs`` |
| ``_usage`` / ``_smart_usage`` | ``output/usage.rs`` |
| ``ClapError.render`` | ``error/format.rs`` (``RichFormatter``) |

Only what ``ca`` needs is here: no groups, conflicts, short options other than ``-h``,
``require_equals``, ``last`` or external subcommands.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from src.agents.cli.output import lossy

TERM_W = 100
TAB = "  "
TAB_WIDTH = 2
NEXT_LINE_INDENT = "        "
SHORT_SIZE = 4

SET, APPEND, SET_TRUE, HELP = "set", "append", "set_true", "help"


class ValueError_(Exception):
    """A value parser's refusal; ``str()`` is the Rust ``Display`` of the source error."""


# ---------------------------------------------------------------------------- value parsers


def string(raw: str) -> str:
    return raw


def path(raw: str) -> str:
    """``PathBufValueParser``: an empty value is refused (``empty_value``)."""
    if raw == "":
        raise _EmptyValue()
    return raw


class _EmptyValue(Exception):
    pass


def _utf8(raw: str) -> bool:
    """False for argv bytes that were not UTF-8 (Python keeps them as ``surrogateescape``)."""
    try:
        raw.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _rust_int(raw: str, low: int, high: int) -> int:
    """``str::parse::<iN/uN>()`` for the bounds of the target type."""
    if raw == "":
        raise ValueError_("cannot parse integer from empty string")
    signed = low < 0
    digits, negative = raw, False
    if raw[0] in "+-":
        if len(raw) == 1 or (raw[0] == "-" and not signed):
            raise ValueError_("invalid digit found in string")
        digits, negative = raw[1:], raw[0] == "-"
    if not all("0" <= c <= "9" for c in digits):
        raise ValueError_("invalid digit found in string")
    value = -int(digits) if negative else int(digits)
    if value > high:
        raise ValueError_("number too large to fit in target type")
    if value < low:
        raise ValueError_("number too small to fit in target type")
    return value


I64 = (-(2**63), 2**63 - 1)


def ranged_i64(low: int, high: int) -> Callable[[str], int]:
    """``RangedI64ValueParser``: parse as i64, then check ``low..=high``."""

    def parse(raw: str) -> int:
        value = _rust_int(raw, *I64)
        if not low <= value <= high:
            raise ValueError_(f"{value} is not in {low}..={high}")
        return value

    return parse


def u64(raw: str) -> int:
    """``RangedU64ValueParser<u64>`` (full range: only parse errors)."""
    return _rust_int(raw, 0, 2**64 - 1)


def usize(raw: str) -> int:
    """``usize: FromStr`` (64-bit)."""
    return _rust_int(raw, 0, 2**64 - 1)


i64 = ranged_i64(*I64)
u32 = ranged_i64(0, 2**32 - 1)
u8 = ranged_i64(0, 255)

_FLOAT = re.compile(r"[+-]?(?:(?:inf|infinity|nan)|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)", re.IGNORECASE)


def f64(raw: str) -> float:
    """``f64: FromStr``: Rust's float grammar, no whitespace or underscores."""
    if raw == "":
        raise ValueError_("cannot parse float from empty string")
    if not raw.isascii() or not _FLOAT.fullmatch(raw):
        raise ValueError_("invalid float literal")
    return float(raw)


@dataclass(frozen=True)
class Choices:
    """``PossibleValuesParser`` (and ``BoolValueParser``, whose values are true and false)."""

    values: tuple[str, ...]
    convert: Callable[[str], object] = string

    def __call__(self, raw: str) -> object:
        if raw not in self.values:
            raise _BadChoice()
        return self.convert(raw)


class _BadChoice(Exception):
    pass


BOOL = Choices(("true", "false"), lambda raw: raw == "true")


# ---------------------------------------------------------------------------- model


@dataclass
class Arg:
    """One argument as clap derive builds it from a struct field."""

    id: str
    long: str | None = None
    short: str | None = None
    help: str = ""
    action: str = SET
    required: bool = False
    takes_value: bool = True
    value_name: str | None = None
    default: str | None = None
    env: str | None = None
    parser: Callable[[str], object] = string
    delimiter: str | None = None
    requires: tuple[str, ...] = ()
    aliases: tuple[str, ...] = ()
    allow_hyphen: bool = False
    trailing_var_arg: bool = False
    multiple: bool = False  # a positional Vec<T>
    index: int | None = None  # positionals only, from 1

    @property
    def positional(self) -> bool:
        return self.long is None and self.short is None

    def possible_values(self) -> tuple[str, ...]:
        if not self.takes_value or not isinstance(self.parser, Choices):
            return ()
        return self.parser.values

    def _val(self, required: bool) -> str:
        name = self.value_name or self.id.upper()
        rendered = f"[{name}]" if self.positional and not required else f"<{name}>"
        if self.positional and self.action == APPEND:
            rendered += "..."
        return rendered

    def stylized(self, required: bool | None = None) -> str:
        """``Arg::stylized``: ``--long <VAL>``, ``--flag`` or ``<POS>``."""
        out = f"--{self.long}" if self.long else (f"-{self.short}" if self.short else "")
        if self.takes_value and not self.positional:
            out += " "
        if self.takes_value or self.positional:
            out += self._val(self.required if required is None else required)
        return out

    def __str__(self) -> str:
        return self.stylized()


@dataclass
class Command:
    name: str
    about: str = ""
    args: list[Arg] = field(default_factory=list)
    subcommands: list[Command] = field(default_factory=list)
    allow_hyphen_values: bool = False
    path: str = ""  # usage name, e.g. "ca memory write"
    is_help_subcommand: bool = False

    def build(self, parent: str = "") -> Command:
        """Fill in what clap adds at build time: usage names, indices, ``-h`` and ``help``."""
        self.path = f"{parent} {self.name}" if parent else self.name
        index = 0
        for arg in self.args:
            if arg.positional:
                index += 1
                arg.index = index
            if self.allow_hyphen_values:
                arg.allow_hyphen = True
        self.args.append(Arg("help", long="help", short="h", help="Print help", action=HELP,
                             takes_value=False))
        if self.subcommands:
            self.subcommands.append(Command(
                "help", "Print this message or the help of the given subcommand(s)",
                is_help_subcommand=True))
        for sub in self.subcommands:
            if not sub.is_help_subcommand:
                sub.build(self.path)
            else:
                sub.path = f"{self.path} help"
        return self

    def find(self, arg_id: str) -> Arg:
        return next(a for a in self.args if a.id == arg_id)

    def find_long(self, long: str) -> Arg | None:
        for arg in self.args:
            if arg.long == long or long in arg.aliases:
                return arg
        return None

    def find_subcommand(self, name: str) -> Command | None:
        return next((s for s in self.subcommands if s.name == name), None)

    def positionals(self) -> list[Arg]:
        return [a for a in self.args if a.positional]

    def non_positionals(self) -> list[Arg]:
        return [a for a in self.args if not a.positional]

    def required_graph(self) -> list[str]:
        return [a.id for a in self.args if a.required]


@dataclass
class Matches:
    """``ArgMatches``: values by arg id, the explicitly given ids in order, the subcommand."""

    values: dict[str, object] = field(default_factory=dict)
    explicit: list[str] = field(default_factory=list)
    subcommand: tuple[str, Matches] | None = None

    def get(self, arg_id: str, default: object = None) -> object:
        return self.values.get(arg_id, default)


# ---------------------------------------------------------------------------- errors


class ClapError(Exception):
    """A clap error: ``render()`` is what clap prints; ``exit_code`` is 2, or 0 for help."""

    def __init__(self, text: str, *, to_stdout: bool = False) -> None:
        text = lossy(text)  # argv shows through ``OsStr::display`` / ``to_string_lossy``
        super().__init__(text)
        self.text = text
        self.to_stdout = to_stdout

    @property
    def exit_code(self) -> int:
        return 0 if self.to_stdout else 2


def _finish(message: str, *, usage: str | None = None, tips: tuple[str, ...] = (),
            suggested: str | None = None) -> ClapError:
    """``RichFormatter::format_error``: message, did-you-mean, tips, usage, try-help."""
    out = "error: " + message
    seen = False
    if suggested is not None:
        out += "\n\n" + suggested
        seen = True
    if tips:
        if not seen:
            out += "\n"
        for tip in tips:
            out += f"\n{TAB}tip: {tip}"
    if usage is not None:
        out += "\n\n" + usage
    out += "\n\nFor more information, try '--help'.\n"
    return ClapError(out)


def _did_you_mean(value: str, candidates: list[str]) -> list[str]:
    """``suggestions::did_you_mean``: jaro > 0.7, least similar first."""
    scored: list[tuple[float, str]] = []
    for cand in candidates:
        confidence = jaro(value, cand)
        if confidence > 0.7:
            pos = 0
            while pos < len(scored) and not scored[pos][0] > confidence:
                pos += 1
            scored.insert(pos, (confidence, cand))
    return [c for _, c in scored]


def jaro(a: str, b: str) -> float:
    """``strsim::jaro`` 0.11 (over chars)."""
    a_len, b_len = len(a), len(b)
    if a_len == 0 and b_len == 0:
        return 1.0
    if a_len == 0 or b_len == 0:
        return 0.0
    search = max(0, max(a_len, b_len) // 2 - 1)
    b_flags = [False] * b_len
    a_flags = [False] * a_len
    matches = 0
    for i, ch in enumerate(a):
        lo = max(0, i - search)
        hi = min(b_len, i + search + 1)
        for j in range(lo, hi):
            if not b_flags[j] and b[j] == ch:
                a_flags[i] = b_flags[j] = True
                matches += 1
                break
    if matches == 0:
        return 0.0
    transpositions = 0
    j = 0
    for i in range(a_len):
        if a_flags[i]:
            while not b_flags[j]:
                j += 1
            if a[i] != b[j]:
                transpositions += 1
            j += 1
    t = transpositions // 2
    m = float(matches)
    return (m / a_len + m / b_len + (m - t) / m) / 3.0


def _quoted(value: str) -> str:
    """``util::Escape``: a value with whitespace is shown in double quotes."""
    if any(c.isspace() for c in value):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return value


def _invalid_value(cmd: Command, bad: str, good: tuple[str, ...], arg: Arg) -> ClapError:
    if bad == "":
        message = f"a value is required for '{arg}' but none was supplied"
    else:
        message = f"invalid value '{bad}' for '{arg}'"
    if good:
        message += f"\n{TAB}[possible values: " + ", ".join(_quoted(v) for v in good) + "]"
    suggestion = _did_you_mean(bad, list(good))
    suggested = f"{TAB}tip: a similar value exists: '{suggestion[-1]}'" if suggestion else None
    return _finish(message, suggested=suggested)


# ---------------------------------------------------------------------------- usage


def _render_args(cmd: Command, required: list[str], incls: list[str], force_optional: bool) -> str:
    """``Usage::write_args``: required options, then every positional."""
    unrolled = _unrolled(cmd, required)
    opts: list[str] = []
    positionals: dict[int, str] = {}
    for arg_id in unrolled + incls:
        arg = cmd.find(arg_id)
        text = arg.stylized(not force_optional)
        if arg.positional:
            positionals[arg.index] = text
        elif text not in opts:
            opts.append(text)
    for pos in cmd.positionals():
        if pos.index not in positionals:
            positionals[pos.index] = pos.stylized(False)
    out = ""
    if not force_optional:
        out += "".join(f"{o} " for o in opts)
    out += "".join(f"{positionals[i]} " for i in sorted(positionals))
    return out


def _unrolled(cmd: Command, required: list[str]) -> list[str]:
    """Each required arg preceded by what it requires (``unroll_arg_requires``)."""
    out: list[str] = []
    for arg_id in required:
        out.extend(_requires_of(cmd, arg_id))
        out.append(arg_id)
    return out


def _requires_of(cmd: Command, arg_id: str) -> list[str]:
    processed: list[str] = []
    stack = [arg_id]
    out: list[str] = []
    while stack:
        current = stack.pop()
        if current in processed:
            continue
        processed.append(current)
        for req in cmd.find(current).requires:
            if cmd.find(req).requires:
                stack.append(req)
            out.append(req)
    return out


def _needs_options_tag(cmd: Command) -> bool:
    return any(a.action != HELP and not a.required for a in cmd.non_positionals())


def _usage(cmd: Command, required: list[str] | None = None, used: list[str] | None = None) -> str:
    """``create_usage_with_title``: help usage when nothing was used, else smart usage."""
    required = cmd.required_graph() if required is None else required
    out = f"{cmd.path} "
    if not used:
        if _needs_options_tag(cmd):
            out += "[OPTIONS] "
        out += _render_args(cmd, required, [], False)
        if cmd.subcommands:
            out += "<COMMAND>"
    else:
        out += _render_args(cmd, required, used, False)
        if cmd.subcommands:
            out += "<COMMAND>"
    return "Usage: " + out.rstrip()


def _help_usage(help_cmd: Command) -> str:
    """The usage line of clap's built-in ``help`` subcommand."""
    return f"Usage: {help_cmd.path} [COMMAND]..."


# ---------------------------------------------------------------------------- help

_ENV: Mapping[str, str] = os.environ


def _spec_vals(arg: Arg) -> str:
    vals: list[str] = []
    if arg.env is not None:
        vals.append(f"[env: {arg.env}={_ENV.get(arg.env, '')}]")
    if arg.takes_value and arg.default is not None:
        vals.append(f"[default: {_quoted(arg.default)}]")
    if arg.aliases:
        plural = "" if len(arg.aliases) == 1 else "es"
        vals.append(f"[alias{plural}: " + ", ".join(f"--{a}" for a in arg.aliases) + "]")
    possible = arg.possible_values()
    if possible:
        vals.append("[possible values: " + ", ".join(_quoted(v) for v in possible) + "]")
    return " ".join(vals)


def _next_line(help_text: str, spec: str, longest: int) -> bool:
    h_w = len(help_text) + len(spec)
    taken = longest + TAB_WIDTH * 2
    return TERM_W >= taken and taken / TERM_W > 0.40 and h_w > TERM_W - taken


def _help_body(help_text: str, spec: str, next_line: bool) -> str:
    out = ""
    if next_line:
        out += "\n" + TAB + NEXT_LINE_INDENT
    text = help_text
    if spec:
        text = f"{text} {spec}" if text else spec
    return out + text


def _write_args(args: list[Arg], positional: bool) -> str:
    longest = 2
    for arg in args:
        width = len(str(arg))
        longest = max(longest, width + SHORT_SIZE if arg.long else width)
    ordered = sorted(args, key=lambda a: a.index) if positional else args
    next_line = any(_next_line(a.help, _spec_vals(a), longest) for a in ordered)
    lines: list[str] = []
    for arg in ordered:
        line = TAB
        if arg.short:
            line += f"-{arg.short}"
        elif arg.long:
            line += "    "
        if arg.long:
            line += (", " if arg.short else "") + f"--{arg.long}"
        suffix = arg.stylized()
        if arg.long:
            suffix = suffix[len(arg.long) + 2:]
        line += suffix
        if not next_line:
            if arg.positional:
                line += " " * (longest + TAB_WIDTH - len(str(arg)))
            else:
                line += " " * (longest + TAB_WIDTH - (len(str(arg)) + SHORT_SIZE))
        line += _help_body(arg.help, _spec_vals(arg), next_line)
        lines.append(line)
    return "\n".join(lines)


def _write_subcommands(cmd: Command) -> str:
    longest = max([2] + [len(s.name) for s in cmd.subcommands])
    next_line = any(_next_line(s.about, "", longest) for s in cmd.subcommands)
    lines = []
    for sub in cmd.subcommands:
        line = TAB + sub.name
        if not next_line:
            line += " " * (longest + TAB_WIDTH - len(sub.name))
        lines.append(line + _help_body(sub.about, "", next_line))
    return "\n".join(lines)


def help_text(cmd: Command) -> str:
    """The ``--help`` page (no arg has a long help, so ``-h`` prints the same)."""
    out = f"{cmd.about}\n" if cmd.about else ""
    out += f"\n{_usage(cmd)}\n\n"
    sections: list[str] = []
    if cmd.subcommands:
        sections.append("Commands:\n" + _write_subcommands(cmd))
    if cmd.positionals():
        sections.append("Arguments:\n" + _write_args(cmd.positionals(), True))
    if cmd.non_positionals():
        sections.append("Options:\n" + _write_args(cmd.non_positionals(), False))
    out += "\n\n".join(sections)
    first, sep, rest = out.partition("\n")
    if sep and not first.strip():
        out = rest
    return out.rstrip() + "\n"


# ---------------------------------------------------------------------------- parser


@dataclass
class _Pending:
    arg: Arg
    values: list[str]


class _Parser:
    def __init__(self, cmd: Command) -> None:
        self.cmd = cmd
        self.m = Matches()
        self.pending: _Pending | None = None

    # -- helpers -------------------------------------------------------------

    def _present(self, arg_id: str) -> bool:
        return arg_id in self.m.explicit

    def _push(self, arg: Arg, raws: list[str], explicit: bool) -> None:
        if arg.delimiter:
            split: list[str] = []
            for raw in raws:
                split.extend(raw.split(arg.delimiter) if arg.delimiter in raw else [raw])
            raws = split
        if explicit and arg.id not in self.m.explicit:
            self.m.explicit.append(arg.id)  # ``start_custom_arg`` runs before the values parse
        parsed: list[object] = []
        for raw in raws:
            if arg.parser is not path and arg.parser is not BOOL and not _utf8(raw):
                # Every value parser but ``PathBuf``'s and ``bool``'s takes ``&str`` first
                # (``Error::invalid_utf8``); ``bool`` compares the ``OsStr`` (``invalid_value``).
                raise _finish("invalid UTF-8 was detected in one or more arguments", usage=_usage(self.cmd))
            try:
                parsed.append(arg.parser(raw))
            except _EmptyValue:
                raise _invalid_value(self.cmd, "", (), arg) from None
            except _BadChoice:
                raise _invalid_value(self.cmd, raw, arg.possible_values(), arg) from None
            except ValueError_ as exc:
                raise _finish(f"invalid value '{raw}' for '{arg}': {exc}") from None
        if arg.action == APPEND or arg.multiple:
            current = self.m.values.get(arg.id)
            self.m.values[arg.id] = (current if isinstance(current, list) else []) + parsed
        else:
            self.m.values[arg.id] = parsed[-1] if parsed else None

    def _react(self, arg: Arg, raws: list[str]) -> None:
        self._resolve_pending()
        if arg.action == HELP:
            raise ClapError(help_text(self.cmd), to_stdout=True)
        if arg.takes_value and not raws:
            raise _invalid_value(self.cmd, "", arg.possible_values(), arg)
        if arg.action in (SET, SET_TRUE) and not arg.multiple and self._present(arg.id):
            raise _finish(f"the argument '{arg}' cannot be used multiple times", usage=_usage(self.cmd))
        if arg.action == SET_TRUE:
            raws = ["true"]
            self.m.values[arg.id] = True
            if arg.id not in self.m.explicit:
                self.m.explicit.append(arg.id)
            return
        self._push(arg, raws, explicit=True)

    def _resolve_pending(self) -> None:
        pending, self.pending = self.pending, None
        if pending is not None:
            self._react(pending.arg, pending.values)

    def _unknown(self, arg: str, suggested_trailing: bool) -> ClapError:
        tips = (f"to pass '{arg}' as a value, use '-- {arg}'",) if suggested_trailing else ()
        return _finish(f"unexpected argument '{arg}' found", usage=_usage(self.cmd), tips=tips)

    def _did_you_mean_error(self, long: str, remaining: list[str], trailing: bool) -> ClapError:
        longs = [a.long for a in self.cmd.args if a.long] + [x for a in self.cmd.args for x in a.aliases]
        candidates = _did_you_mean(long, longs)
        found: tuple[str, str | None] | None = (candidates[-1], None) if candidates else None
        if found is None:
            for sub in self.cmd.subcommands:
                sub_longs = [a.long for a in sub.args if a.long] + ["help"]
                cand = _did_you_mean(long, sub_longs)
                if cand and sub.name in remaining:
                    found = (cand[-1], sub.name)
                    break
        if found is not None and found[1] is None:
            known = self.cmd.find_long(found[0])
            if known is not None and known.id not in self.m.explicit:
                self.m.explicit.append(known.id)
        used = list(self.m.explicit)
        has_capture = any(a.trailing_var_arg for a in self.cmd.positionals())
        suggest_trailing = ((found is None or has_capture) and not trailing
                            and bool(self.cmd.positionals()))
        tips: list[str] = []
        if suggest_trailing:
            tips.append(f"to pass '--{long}' as a value, use '-- --{long}'")
        suggested = None
        if found is not None:
            if found[1] is None:
                suggested = f"{TAB}tip: a similar argument exists: '--{found[0]}'"
            else:
                tips.append(f"'{found[1]} --{found[0]}' exists")
        return _finish(f"unexpected argument '--{long}' found", usage=_usage(self.cmd, None, used),
                       tips=tuple(tips), suggested=suggested)

    # -- main loop -----------------------------------------------------------

    def parse(self, raws: list[str]) -> Matches:
        cmd = self.cmd
        state: tuple[str, Arg] | None = None  # ("opt" | "pos", arg)
        pos_counter = 1
        trailing = False
        sub: Command | None = None
        i = 0
        while i < len(raws):
            raw = raws[i]
            i += 1
            if not trailing:
                if state is None or state[0] not in ("opt", "pos"):
                    found = cmd.find_subcommand(raw)
                    if found is not None:
                        if found.is_help_subcommand:
                            raise self._help_subcommand(raws[i:])
                        sub = found
                        break
                hyphen_state = state is not None and state[1].allow_hyphen
                if raw == "--":
                    if not hyphen_state:
                        trailing = True
                        continue
                elif raw.startswith("--"):
                    if not hyphen_state:
                        name, eq, value = raw[2:].partition("=")
                        arg = cmd.find_long(name)
                        if arg is not None:
                            if arg.takes_value:
                                if eq:
                                    self._react(arg, [value])
                                    state = None
                                else:
                                    self._resolve_pending()
                                    self.pending = _Pending(arg, [])
                                    state = ("opt", arg)
                                continue
                            if eq:
                                self._resolve_pending()
                                used = [x for x in self.m.explicit if x not in cmd.required_graph()]
                                used.append(arg.id)
                                raise _finish(
                                    f"unexpected value '{value}' for '{arg}' found; no more were expected",
                                    usage=_usage(cmd, None, used))
                            self._react(arg, [])
                            state = None
                            continue
                        pos_arg = self._positional_at(pos_counter)
                        if not (pos_arg is not None and pos_arg.allow_hyphen):
                            try:
                                self._resolve_pending()
                            except ClapError:
                                pass
                            raise self._did_you_mean_error(name, raws[i:], trailing)
                elif raw.startswith("-") and len(raw) > 1:
                    # A hyphen-accepting positional takes the token only when some character is
                    # not a known short flag (`parse_short_arg`); `echo -h` still asks for help.
                    pos_arg = self._positional_at(pos_counter)
                    hyphen_pos = pos_arg is not None and pos_arg.allow_hyphen and any(
                        all(a.short != c for a in cmd.args) for c in raw[1:])
                    if not hyphen_state and not hyphen_pos:
                        flags = raw[1:]
                        handled = False
                        for n, c in enumerate(flags):
                            arg = next((a for a in cmd.args if a.short == c), None)
                            if arg is None:
                                try:
                                    self._resolve_pending()
                                except ClapError:
                                    pass
                                raise self._unknown(f"-{c}", not trailing and bool(cmd.positionals()))
                            if not arg.takes_value:
                                self._react(arg, [])
                                handled = True
                                continue
                            rest = flags[n + 1:]
                            if rest:
                                self._react(arg, [rest[1:] if rest.startswith("=") else rest])
                                state = None
                            else:
                                self._resolve_pending()
                                self.pending = _Pending(arg, [])
                                state = ("opt", arg)
                            handled = True
                            break
                        if handled:
                            if state is None or state[0] != "opt" or state[1].takes_value is False:
                                pass
                            continue
                if state is not None and state[0] == "opt":
                    assert self.pending is not None
                    self.pending.values.append(raw)
                    state = None  # every option takes exactly one value
                    continue
            arg = self._positional_at(pos_counter)
            if arg is None:
                try:
                    self._resolve_pending()
                except ClapError:
                    pass
                raise self._match_arg_error(raw, trailing)
            if arg.trailing_var_arg:
                trailing = True
            if self.pending is None or self.pending.arg is not arg or not arg.multiple:
                self._resolve_pending()
            if self.pending is None:
                self.pending = _Pending(arg, [])
            self.pending.values.append(raw)
            if not arg.multiple:
                pos_counter += 1
                state = None
            else:
                state = ("pos", arg)
        if sub is not None:
            self.m.subcommand = (sub.name, _Parser(sub).parse(raws[i:]))
        self._resolve_pending()
        self._add_env_and_defaults()
        self._validate()
        return self.m

    def _positional_at(self, index: int) -> Arg | None:
        return next((a for a in self.cmd.positionals() if a.index == index), None)

    def _help_subcommand(self, names: list[str]) -> ClapError:
        """``Parser::parse_help_subcommand``: walk the names, then print the last one's help.

        ``help`` is itself a subcommand on the walk (``ca help help``); it has no subcommands and
        no ``--help`` flag, so a name after it is refused with its usage and no try-help line.
        """
        target = self.cmd
        for name in names:
            found = None if target.is_help_subcommand else target.find_subcommand(name)
            if found is None:
                if target.is_help_subcommand:
                    return ClapError(f"error: unrecognized subcommand '{name}'\n\n{_help_usage(target)}\n")
                return _finish(f"unrecognized subcommand '{name}'", usage=_usage(target))
            target = found
        if target.is_help_subcommand:
            return ClapError(f"{target.about}\n\n{_help_usage(target)}\n\nArguments:\n"
                             f"  [COMMAND]...  Print help for the subcommand(s)\n", to_stdout=True)
        return ClapError(help_text(target), to_stdout=True)

    def _match_arg_error(self, raw: str, trailing: bool) -> ClapError:
        cmd = self.cmd
        if trailing and cmd.find_subcommand(raw) is not None:
            # ``Error::unnecessary_double_dash``: a subcommand name after ``--``.
            return _finish(f"unexpected argument '{raw}' found", usage=_usage(cmd),
                           suggested=f"{TAB}tip: subcommand '{raw}' exists; to use it, remove the '--' before it")
        is_flag = raw.startswith("-") and raw != "-"
        suggested_trailing = not trailing and bool(cmd.positionals()) and is_flag
        if cmd.subcommands:
            names = [s.name for s in cmd.subcommands]
            candidates = _did_you_mean(raw, names)
            if candidates:
                tips = (f"to pass '{raw}' as a value, use '{cmd.path} -- {raw}'",) if suggested_trailing else ()
                if len(candidates) == 1:
                    sugg = f"{TAB}tip: a similar subcommand exists: '{candidates[0]}'"
                else:
                    sugg = f"{TAB}tip: some similar subcommands exist: " + ", ".join(f"'{c}'" for c in candidates)
                return _finish(f"unrecognized subcommand '{raw}'", usage=_usage(cmd), tips=tips,
                               suggested=sugg)
            if not cmd.positionals():
                return _finish(f"unrecognized subcommand '{raw}'", usage=_usage(cmd))
        return self._unknown(raw, suggested_trailing)

    def _add_env_and_defaults(self) -> None:
        for arg in self.cmd.args:
            if arg.id in self.m.values or arg.env is None:
                continue
            value = _ENV.get(arg.env)
            if value is not None:
                self._push(arg, [value], explicit=True)
        for arg in self.cmd.args:
            if arg.id in self.m.values:
                continue
            if arg.default is not None:
                if arg.action == SET_TRUE:
                    self.m.values[arg.id] = arg.default == "true"
                else:
                    self._push(arg, [arg.default], explicit=False)
            elif arg.action == SET_TRUE:
                self.m.values[arg.id] = False

    def _validate(self) -> None:
        cmd = self.cmd
        if self.m.subcommand is None and cmd.subcommands:
            if not self.m.explicit:
                # Derive sets ``arg_required_else_help`` with a required subcommand: nothing given
                # (an env value counts as given) prints the short help to stderr, exit 2.
                raise ClapError(help_text(cmd))
            names = ", ".join(s.name for s in cmd.subcommands)
            raise _finish(f"'{cmd.path}' requires a subcommand but one was not provided"
                          f"\n{TAB}[subcommands: {names}]", usage=_usage(cmd))
        if self.m.subcommand is not None:
            return  # derive sets subcommand_negates_reqs? no: but ca has no required root args
        required = list(cmd.required_graph())
        for arg_id in self.m.explicit:
            for req in _requires_of(cmd, arg_id):
                if req not in required:
                    required.append(req)
        missing: list[str] = []
        highest = 0
        for arg_id in required:
            if not self._present(arg_id):
                missing.append(arg_id)
                highest = max(highest, cmd.find(arg_id).index or 0)
        for pos in cmd.positionals():
            if not self._present(pos.id) and (pos.index or 0) < highest and pos.id not in missing:
                missing.append(pos.id)
        if not missing:
            return
        # get_required_usage_from(missing, matcher, incl_last=true)
        opts: list[str] = []
        positionals: dict[int, str] = {}
        for arg_id in _unrolled(cmd, required) + missing:
            if self._present(arg_id):
                continue
            arg = cmd.find(arg_id)
            text = arg.stylized(True)
            if arg.positional:
                positionals[arg.index] = text
            elif text not in opts:
                opts.append(text)
        listed = opts + [positionals[k] for k in sorted(positionals)]
        used = list(self.m.explicit) + missing
        message = "the following required arguments were not provided:" + "".join(
            f"\n{TAB}{v}" for v in listed)
        raise _finish(message, usage=_usage(cmd, required, used))


def parse(cmd: Command, argv: list[str], env: Mapping[str, str] | None = None) -> Matches:
    """Parse ``argv`` (without the program name); raises ``ClapError``.

    ``env`` (default ``os.environ``) supplies ``env = "..."`` defaults and the help's ``[env: ..]``.
    """
    global _ENV
    _ENV = os.environ if env is None else env
    try:
        return _Parser(cmd).parse(list(argv))
    finally:
        _ENV = os.environ
