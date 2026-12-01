#!/usr/bin/env python3
"""Ratcheted clang-tidy / clazy run for the native dashboard (roadmap layer L0).

Runs clang-tidy (dashboard/.clang-tidy) and, when present, clazy-standalone over
the translation units in compile_commands.json of a configured AND built tree
(default: dashboard/build/static-analysis, preset ``static-analysis``), turns
each diagnostic into a stable key and compares the multiset of keys with
``baseline.txt`` next to this script.

Key = tool | path relative to the repo | check | sha1 of the stripped source
line. Line numbers are not part of the key, so unrelated edits that shift code
do not create "new" findings.

Exit codes:
  0  no new findings (or no analyser found: SKIP printed)
  1  new findings not in the baseline
  2  setup problem or a compiler error (clang-diagnostic-error). Compiler
     errors mean the analyser could not parse a file; they are never written
     to the baseline, because baselining them would hide real findings.

Only the Python standard library is used.
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import glob
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DASHBOARD = HERE.parent.parent
REPO = DASHBOARD.parent
DEFAULT_BUILD = DASHBOARD / "build" / "static-analysis"
DEFAULT_BASELINE = HERE / "baseline.txt"
CLANG_TIDY_CONFIG = DASHBOARD / ".clang-tidy"
# level0 minus two checks that were 260 of the first 393 findings and are style, not
# bugs: qcolor-from-literal (QColor("#rrggbb") parses at run time) and connect-by-name
# (Qt's on_<object>_<signal> auto-connect naming). Overseer's call, 2026-12-01.
CLAZY_CHECKS_DEFAULT = "level0,no-qcolor-from-literal,no-connect-by-name"
EXCLUDED_UNITS = HERE / "excluded_units.txt"

# Source folders whose diagnostics count. Anything else (Qt headers, system
# headers, moc/uic output under dashboard/build*/) is dropped.
SOURCE_DIRS = ("app", "core", "screens", "test", "testutil")

# GCC-only flags that clang/libclang rejects. They are stripped from a filtered
# copy of compile_commands.json written into the build dir; the build itself
# is untouched.
GCC_ONLY_FLAGS = {
    "-mno-direct-extern-access",
    "-fno-direct-access-external-data",
    "-fconcepts-diagnostics-depth",
}
GCC_ONLY_PREFIXES = ("-fconcepts-diagnostics-depth=",)

# User-local unpack locations searched after --flag, env and PATH
# (see README.md: apt-get download + dpkg -x, no root needed).
LOCAL_PREFIX_GLOBS = (
    "~/.local/opt/clang-tools-*/root/usr/lib/llvm-*/bin/{name}",
    "~/.local/opt/clang-tools-*/root/usr/bin/{name}",
)

ERROR_RE = re.compile(
    r"^(?P<file>/[^:]+):(?P<line>\d+):(?P<col>\d+): "
    r"(?P<sev>error|fatal error): (?P<msg>.*?)\s*$"
)
DIAG_RE = re.compile(
    r"^(?P<file>/[^:]+):(?P<line>\d+):(?P<col>\d+): "
    r"(?P<sev>warning|error|fatal error): (?P<msg>.*?) \[(?P<check>[^\]]+)\]\s*$"
)


def log(msg: str) -> None:
    print(msg, flush=True)


# ---------------------------------------------------------------------------
# Tool discovery
# ---------------------------------------------------------------------------
def find_tool(explicit: str | None, env_var: str, names: tuple[str, ...]) -> str | None:
    for cand in (explicit, os.environ.get(env_var)):
        if cand:
            path = shutil.which(cand) or (cand if os.access(cand, os.X_OK) else None)
            if not path:
                log(f"error: {env_var or 'tool'} '{cand}' is not an executable")
                sys.exit(2)
            return path
    for name in names:
        path = shutil.which(name)
        if path:
            return path
    for name in names:
        for pattern in LOCAL_PREFIX_GLOBS:
            hits = sorted(glob.glob(os.path.expanduser(pattern.format(name=name))))
            hits = [h for h in hits if os.access(h, os.X_OK)]
            if hits:
                return hits[-1]
    return None


def tool_version(cmd: list[str], env: dict[str, str] | None = None) -> str:
    try:
        out = subprocess.run(cmd + ["--version"], capture_output=True, text=True,
                             env=env, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    m = re.search(r"clazy version ([\w.]+)", out) or re.search(r"LLVM version ([\w.]+)", out)
    return m.group(1) if m else "unknown"


def clazy_runtime(clazy: str) -> tuple[dict[str, str], list[str]]:
    """LD_LIBRARY_PATH for ClazyPlugin.so and -resource-dir for an unpacked clazy."""
    env = dict(os.environ)
    extra: list[str] = []
    prefix = Path(clazy).resolve().parent.parent  # .../usr
    plugin = sorted(prefix.glob("lib/*/ClazyPlugin.so")) + sorted(prefix.glob("lib/ClazyPlugin.so"))
    if plugin:
        env["LD_LIBRARY_PATH"] = os.pathsep.join(
            p for p in (str(plugin[0].parent), env.get("LD_LIBRARY_PATH", "")) if p)
    out = subprocess.run([clazy, "--version"], capture_output=True, text=True, env=env).stdout
    m = re.search(r"LLVM version (\d+)", out)
    if m:
        llvm_major = m.group(1)
        for root in (prefix / f"lib/llvm-{llvm_major}/lib/clang/{llvm_major}",
                     Path(f"/usr/lib/llvm-{llvm_major}/lib/clang/{llvm_major}")):
            if (root / "include" / "stddef.h").exists():
                extra.append(f"--extra-arg=-resource-dir={root}")
                break
    return env, extra


# ---------------------------------------------------------------------------
# compile_commands.json
# ---------------------------------------------------------------------------
def load_units(build: Path) -> tuple[Path, list[str]]:
    cc = build / "compile_commands.json"
    if not cc.exists():
        log(f"error: {cc} not found. Configure and build first:\n"
            "  cd dashboard && cmake --preset static-analysis && "
            "cmake --build --preset static-analysis")
        sys.exit(2)
    entries = json.loads(cc.read_text())
    filtered = []
    units = set()
    build_res = build.resolve()
    for e in entries:
        src = Path(e["directory"], e["file"]).resolve()
        if build_res in src.parents or not is_dashboard_source(src):
            continue  # moc/autogen/qrc units
        argv = e["arguments"] if "arguments" in e else shlex.split(e["command"])
        filtered.append({"directory": e["directory"], "file": e["file"],
                         "arguments": [a for a in argv if not gcc_only(a)]})
        units.add(str(src))
    outdir = build / "static-analysis-db"
    outdir.mkdir(exist_ok=True)
    (outdir / "compile_commands.json").write_text(json.dumps(filtered, indent=1))
    return outdir, sorted(units)


def read_excluded() -> set[str]:
    if not EXCLUDED_UNITS.exists():
        return set()
    return {ln.strip() for ln in EXCLUDED_UNITS.read_text().splitlines()
            if ln.strip() and not ln.lstrip().startswith("#")}


def gcc_only(arg: str) -> bool:
    return arg in GCC_ONLY_FLAGS or arg.startswith(GCC_ONLY_PREFIXES)


def is_dashboard_source(path: Path) -> bool:
    try:
        rel = path.resolve().relative_to(DASHBOARD)
    except ValueError:
        return False
    return bool(rel.parts) and rel.parts[0] in SOURCE_DIRS


# ---------------------------------------------------------------------------
# Running the analysers
# ---------------------------------------------------------------------------
def run_one(cmd: list[str], env: dict[str, str] | None) -> tuple[int, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return proc.returncode, proc.stdout + proc.stderr


def run_tool(tool: str, base_cmd: list[str], units: list[str], jobs: int,
             env: dict[str, str] | None) -> list[dict]:
    diags: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futs = {pool.submit(run_one, base_cmd + [u], env): u for u in units}
        done = 0
        for fut in concurrent.futures.as_completed(futs):
            done += 1
            if done % 25 == 0 or done == len(units):
                log(f"  {tool}: {done}/{len(units)} units")
            rc, output = fut.result()
            unit = futs[fut]
            unit_errors = 0
            for line in output.splitlines():
                m = DIAG_RE.match(line)
                if m:
                    d = m.groupdict()
                elif (m := ERROR_RE.match(line)):
                    # clazy prints plain clang errors without a [check] suffix,
                    # and fatal errors (missing include) have none either.
                    d = m.groupdict()
                else:
                    continue
                if d["sev"] != "warning":
                    # WarningsAsErrors is empty, so any error is the compiler's.
                    d["check"] = "clang-diagnostic-error"
                    unit_errors += 1
                d["tool"] = tool
                d["unit"] = unit
                diags.append(d)
            if rc != 0 and unit_errors == 0:
                # Backstop: an analyser that failed without a parsable error must
                # not count as "no findings" (that would silently shrink the run).
                diags.append({"tool": tool, "unit": unit, "file": unit, "line": "0", "col": "0",
                              "sev": "error", "check": "clang-diagnostic-error",
                              "msg": f"{tool} exited {rc} without a parsable diagnostic: "
                                     + " | ".join(output.strip().splitlines()[-3:])[:300]})
    return diags


_line_cache: dict[str, list[str]] = {}


def source_line(path: str, line: int) -> str:
    if path not in _line_cache:
        try:
            _line_cache[path] = Path(path).read_text(errors="replace").splitlines()
        except OSError:
            _line_cache[path] = []
    lines = _line_cache[path]
    return lines[line - 1] if 0 < line <= len(lines) else ""


def normalise(diags: list[dict]) -> tuple[list[tuple], list[dict]]:
    """Return (findings, compiler_errors). A finding is (key, location, message)."""
    seen = set()
    findings = []
    errors = []
    for d in diags:
        path = Path(d["file"]).resolve()
        if d["check"] == "clang-diagnostic-error":
            errors.append(d)
            continue
        if not is_dashboard_source(path):
            continue
        if d["tool"] == "clazy" and not d["check"].startswith("-Wclazy-"):
            continue  # plain clang -W warnings: clang-tidy reports them as clang-diagnostic-*
        loc = (d["tool"], str(path), int(d["line"]), int(d["col"]), d["check"])
        if loc in seen:  # same header finding reported once per including TU
            continue
        seen.add(loc)
        rel = path.relative_to(REPO).as_posix()
        text = " ".join(source_line(str(path), int(d["line"])).split())
        digest = hashlib.sha1(text.encode()).hexdigest()[:12]
        # Messages may embed absolute paths (e.g. clazy overloaded-signal); make
        # them repo-relative so the baseline is the same on every checkout.
        msg = " ".join(d["msg"].split()).replace(f"{REPO}/", "")
        key = (d["tool"], rel, d["check"], digest)
        findings.append((key, f"{rel}:{d['line']}:{d['col']}", msg))
    findings.sort(key=lambda f: (f[0], f[1]))
    return findings, errors


# ---------------------------------------------------------------------------
# Baseline
# ---------------------------------------------------------------------------
HEADER = """\
# Static-analysis baseline for dashboard/ (verification-suite roadmap L0).
# Generated by dashboard/tools/static-analysis/run_static_analysis.py --update-baseline.
# One line per known finding: tool<TAB>path<TAB>check<TAB>line-hash<TAB>message
# Line numbers are deliberately absent. Only NEW findings fail; fix a finding
# and rerun with --update-baseline to shrink this file. Do not hand-add lines.
"""


def read_baseline(path: Path) -> tuple[dict[str, str], list[tuple]]:
    versions: dict[str, str] = {}
    rows = []
    if not path.exists():
        return versions, rows
    for line in path.read_text().splitlines():
        if line.startswith("# version "):
            tool, _, ver = line[len("# version "):].partition(" ")
            versions[tool] = ver.strip()
        elif line and not line.startswith("#"):
            parts = line.split("\t")
            if len(parts) >= 4:
                rows.append((tuple(parts[:4]), parts[4] if len(parts) > 4 else ""))
    return versions, rows


def write_baseline(path: Path, versions: dict[str, str], rows: list[tuple]) -> None:
    out = [HEADER]
    for tool in sorted(versions):
        out.append(f"# version {tool} {versions[tool]}\n")
    for key, msg in sorted(rows):
        out.append("\t".join(key) + "\t" + msg + "\n")
    path.write_text("".join(out))


# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--build-dir", type=Path, default=DEFAULT_BUILD)
    ap.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    ap.add_argument("--clang-tidy", help="clang-tidy binary (else $CLANG_TIDY, PATH, ~/.local/opt/clang-tools-*)")
    ap.add_argument("--clazy", help="clazy-standalone binary (else $CLAZY_STANDALONE, PATH, ~/.local/opt/clang-tools-*)")
    ap.add_argument("--clazy-checks", default=os.environ.get("CLAZY_CHECKS", CLAZY_CHECKS_DEFAULT))
    ap.add_argument("--tools", default="clang-tidy,clazy", help="comma list: clang-tidy,clazy")
    ap.add_argument("-j", "--jobs", type=int, default=4, help="parallel analyser processes (default 4)")
    ap.add_argument("--filter", default="", help="only analyse units whose path contains this text")
    ap.add_argument("--update-baseline", action="store_true", help="rewrite the baseline (sorted)")
    ap.add_argument("--require-tools", action="store_true", help="exit 2 instead of skipping a missing analyser")
    args = ap.parse_args()

    wanted = {t.strip() for t in args.tools.split(",") if t.strip()}
    tools: dict[str, tuple[list[str], dict[str, str] | None, str]] = {}
    skipped = []
    if "clang-tidy" in wanted:
        tidy = find_tool(args.clang_tidy, "CLANG_TIDY", ("clang-tidy", "clang-tidy-21", "clang-tidy-20", "clang-tidy-19"))
        if tidy:
            ver = tool_version([tidy])
            tools["clang-tidy"] = ([tidy, f"--config-file={CLANG_TIDY_CONFIG}", "--quiet"], None, ver)
        else:
            skipped.append("clang-tidy")
    if "clazy" in wanted:
        clazy = find_tool(args.clazy, "CLAZY_STANDALONE", ("clazy-standalone",))
        if clazy:
            env, extra = clazy_runtime(clazy)
            ver = tool_version([clazy], env)
            cmd = [clazy, f"--checks={args.clazy_checks}", "--ignore-dirs=^/usr/|/build/"] + extra
            tools["clazy"] = (cmd, env, f"{ver} checks={args.clazy_checks}")
        else:
            skipped.append("clazy")
    for name in skipped:
        log(f"SKIP {name}: not found (flag, env, PATH or ~/.local/opt/clang-tools-*). "
            "See dashboard/tools/static-analysis/README.md to unpack it without root.")
    if skipped and args.require_tools:
        return 2
    if not tools:
        log("SKIP: no analyser available; nothing checked.")
        return 0

    db, units = load_units(args.build_dir)
    excluded = read_excluded()
    if excluded:
        units = [u for u in units if Path(u).relative_to(DASHBOARD).as_posix() not in excluded]
        log(f"EXCLUDED {len(excluded)} unit(s) listed in {EXCLUDED_UNITS.name} (not analysed): "
            + ", ".join(sorted(excluded)))
    if args.filter:
        units = [u for u in units if args.filter in u]
    log(f"{len(units)} translation units from {args.build_dir}")

    all_diags: list[dict] = []
    for name in sorted(tools):
        cmd, env, ver = tools[name]
        log(f"running {name} {ver} (-j{args.jobs})")
        all_diags += run_tool(name, cmd + ["-p", str(db)], units, args.jobs, env)

    findings, errors = normalise(all_diags)
    if errors:
        log(f"\nERROR: {len(errors)} compiler error(s); the analyser could not parse these "
            "units. Fix the toolchain/flags; errors are never baselined:")
        for d in sorted(errors, key=lambda d: (d["file"], int(d["line"]))):
            log(f"  {d['tool']}: {d['file']}:{d['line']}: {d['msg']}  (unit {d['unit']})")
        return 2

    base_versions, base_rows = read_baseline(args.baseline)
    ran = set(tools)
    current_versions = {n: tools[n][2] for n in tools}
    for n in sorted(ran):
        if n in base_versions and base_versions[n] != current_versions[n]:
            log(f"WARNING: baseline was made with {n} {base_versions[n]}, running {current_versions[n]}; "
                "new/fixed counts may reflect the version change.")

    if args.update_baseline:
        if args.filter:
            log("error: --update-baseline with --filter would drop findings; refusing.")
            return 2
        kept = [r for r in base_rows if r[0][0] not in ran]  # tools that did not run
        versions = {k: v for k, v in base_versions.items() if k not in ran}
        versions.update(current_versions)
        rows = kept + [(key, msg) for key, _loc, msg in findings]
        write_baseline(args.baseline, versions, rows)
        log(f"baseline written: {args.baseline} ({len(rows)} findings)")
        print_summary(findings)
        return 0

    base = collections.Counter(k for k, _ in base_rows if k[0] in ran)
    cur = collections.Counter(k for k, _l, _m in findings)
    new_keys = cur - base
    # With --filter only part of the tree ran, so "fixed" would be meaningless.
    fixed = collections.Counter() if args.filter else base - cur

    # Report every occurrence of a key whose count grew (deterministic order).
    new = []
    budget = dict(new_keys)
    for key, loc, msg in reversed(findings):
        if budget.get(key, 0) > 0:
            budget[key] -= 1
            new.append((key, loc, msg))
    new.sort(key=lambda f: (f[0], f[1]))

    print_summary(findings)
    if fixed:
        log(f"\n{sum(fixed.values())} baseline finding(s) no longer reported "
            "(run --update-baseline to shrink the baseline):")
        for key in sorted(fixed):
            log(f"  - {key[1]} [{key[2]}] ({key[0]})")
    if new:
        log(f"\nFAIL: {len(new)} new finding(s) not in the baseline:")
        for key, loc, msg in new:
            log(f"  + {loc}: {msg} [{key[2]}] ({key[0]})")
        return 1
    log(f"\nOK: {len(findings)} finding(s), all in the baseline; no new findings.")
    return 0


def print_summary(findings: list[tuple]) -> None:
    by_check = collections.Counter((k[0], k[2]) for k, _l, _m in findings)
    log("\nfindings by check:")
    for (tool, check), n in sorted(by_check.items(), key=lambda kv: (-kv[1], kv[0])):
        log(f"  {n:5d}  {tool}: {check}")


if __name__ == "__main__":
    sys.exit(main())
