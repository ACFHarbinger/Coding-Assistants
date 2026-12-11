// PTY round trips with /bin/sh (lane S4; src-tauri/src/pty.rs): echo, a resize that `stty
// size` reports, exit codes, kill, the retained tail and the error texts. Qt-free; every
// wait polls the master fd with a deadline.

#include <poll.h>
#include <signal.h>
#include <sys/stat.h>
#include <unistd.h>

#include <chrono>
#include <cstdlib>
#include <filesystem>
#include <functional>
#include <iostream>
#include <string>

#include "screens/ca_terminals/pty_session.hpp"
#include "screens/ca_terminals/scratch_dir.hpp"

namespace {

using namespace rp::dashboard::ca_terminals;

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

// Reads output and polls for exit until `done` holds or 10 s pass. Returns the output read.
std::string pump_until(PtySessions& pty, const std::string& id,
                       const std::function<bool(const std::string&, bool)>& done,
                       std::optional<std::string>* exit_detail = nullptr) {
  std::string out;
  bool exited = false;
  const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(10);
  while (std::chrono::steady_clock::now() < deadline) {
    const int fd = pty.master_fd(id);
    if (fd >= 0) {
      pollfd p{fd, POLLIN, 0};
      ::poll(&p, 1, 20);
    }
    out += pty.read(id);
    if (auto detail = pty.poll(id)) {
      exited = true;
      if (exit_detail) *exit_detail = detail;
      out += pty.read(id);
    }
    if (done(out, exited)) return out;
  }
  return out;
}

bool contains(const std::string& hay, const std::string& needle) {
  return hay.find(needle) != std::string::npos;
}

bool alive(pid_t pid) { return pid > 0 && ::kill(pid, 0) == 0; }

}  // namespace

int main() {
  rp::dashboard::test::ScratchDir scratch("ca_terminals_pty_");  // first: removed last, on every path
  if (!scratch.ok()) {
    std::cerr << "pty_session_test: cannot make a temp dir\n";
    return 1;
  }
  const std::filesystem::path& tmp = scratch.path();
  ::setenv("HOME", tmp.c_str(), 1);  // the cwd fallback; nothing reads the real HOME

  // pty.rs push_tail_keeps_only_the_most_recent_bytes.
  {
    std::string tail;
    push_tail(tail, "hello ", 1024);
    push_tail(tail, "world", 1024);
    check(tail == "hello world", "push_tail appends under the cap");
    tail.clear();
    push_tail(tail, "prefix", 8);
    push_tail(tail, "0123456789", 8);
    check(tail == "23456789", "a chunk larger than the cap replaces the tail");
    tail.clear();
    for (int i = 0; i < 20; ++i) push_tail(tail, std::string(1, static_cast<char>('a' + i)), 8);
    check(tail == "mnopqrst", "many small chunks keep the last cap bytes");
    tail = "x";
    push_tail(tail, "", 0);
    push_tail(tail, "y", 0);
    check(tail == "x", "zero cap is a no-op");
    push_tail(tail, "", 8);
    check(tail == "x", "an empty chunk is a no-op");
  }

  // exit_status_detail over portable_pty's ExitStatus.
  check(exit_status_detail(0) == "success", "status 0 is success");
  check(exit_status_detail(3 << 8) == "code 3", "exit 3 is code 3");
  check(exit_status_detail(SIGHUP) == "code 1", "a signal death reports code 1");

  PtySessions pty;

  // Round trip: echo, resize, stty size, exit code, the retained tail.
  {
    const std::string id = "harness-terminal:shell:/ws:leaf-1";
    SpawnResult r = pty.spawn(id, {"/bin/sh", {}, tmp.string(), 24, 80});
    check(r.ok && r.pid > 0, "spawn /bin/sh: " + r.error);
    check(pty.status(id).found && pty.status(id).running, "status: found and running");

    check(!pty.write(id, "echo rt-$((40+2))\n"), "write accepted");
    pump_until(pty, id, [](const std::string& o, bool) { return contains(o, "rt-42"); });
    check(contains(pty.status(id).output_tail, "rt-42"), "echo output reaches the tail");

    check(!pty.write(id, "stty size\n"), "stty write");
    std::string out = pump_until(pty, id, [](const std::string& o, bool) { return contains(o, "24 80"); });
    check(contains(out, "24 80"), "stty reports the spawn size 24 80");

    check(!pty.resize(id, 30, 100), "resize accepted");
    check(!pty.write(id, "stty size\n"), "stty write after resize");
    out = pump_until(pty, id, [](const std::string& o, bool) { return contains(o, "30 100"); });
    check(contains(out, "30 100"), "stty reports the resize 30 100");

    check(!pty.write(id, "echo term=$TERM; pwd\n"), "TERM/pwd write");
    out = pump_until(pty, id, [&](const std::string& o, bool) {
      return contains(o, "term=xterm-256color") && contains(o, tmp.string());
    });
    check(contains(out, "term=xterm-256color"), "the child sees TERM=xterm-256color");
    check(contains(out, tmp.string()), "the child runs in the given cwd");

    std::optional<std::string> detail;
    check(!pty.write(id, "exit 3\n"), "exit write");
    pump_until(pty, id, [](const std::string&, bool exited) { return exited; }, &detail);
    check(detail == std::optional<std::string>("exited (code 3)"), "exit 3 reports exited (code 3)");
    const SessionStatus st = pty.status(id);
    check(st.found && st.exited && !st.running, "status after exit: found, exited");
    check(st.exit_detail == std::optional<std::string>("exited (code 3)"), "status keeps the exit detail");
    check(!alive(r.pid), "the child is reaped");

    // pty.rs: writes, resizes and kills after exit are quiet no-ops.
    check(!pty.write(id, "x"), "write after exit is a no-op");
    check(!pty.resize(id, 10, 10), "resize after exit is a no-op");
    check(!pty.kill(id), "kill after exit is a no-op");
    check(!pty.poll(id), "exit is reported once");
  }

  // A clean exit is "success".
  {
    const std::string id = "ok";
    check(pty.spawn(id, {"/bin/sh", {"-c", "echo done"}, tmp.string(), 24, 80}).ok, "spawn sh -c");
    std::optional<std::string> detail;
    pump_until(pty, id, [](const std::string&, bool exited) { return exited; }, &detail);
    check(detail == std::optional<std::string>("exited (success)"), "exit 0 reports exited (success)");
    check(contains(pty.status(id).output_tail, "done"), "fast-exit output is kept in the tail");
  }

  // Kill: SIGHUP ends a shell; the kill is idempotent.
  {
    const std::string id = "kill-me";
    SpawnResult r = pty.spawn(id, {"/bin/sh", {}, tmp.string(), 24, 80});
    check(r.ok, "spawn for kill");
    check(!pty.kill(id), "kill accepted");
    check(!pty.kill(id), "a second kill is accepted");
    std::optional<std::string> detail;
    pump_until(pty, id, [](const std::string&, bool exited) { return exited; }, &detail);
    check(detail == std::optional<std::string>("exited (code 1)"), "a killed shell reports code 1");
    check(!alive(r.pid), "the killed child is reaped");
  }

  // A child that ignores SIGHUP gets SIGKILL after the grace.
  {
    const std::string id = "stubborn";
    SpawnResult r = pty.spawn(id, {"/bin/sh", {"-c", "trap '' HUP; echo ready; while :; do sleep 1; done"},
                                   tmp.string(), 24, 80});
    check(r.ok, "spawn a SIGHUP-ignoring child");
    pump_until(pty, id, [](const std::string& o, bool) { return contains(o, "ready"); });
    check(!pty.kill(id), "kill accepted");
    std::optional<std::string> detail;
    pump_until(pty, id, [](const std::string&, bool exited) { return exited; }, &detail);
    check(detail == std::optional<std::string>("exited (code 1)"), "SIGKILL after the grace");
  }

  // Unknown sessions (pty.rs texts).
  check(pty.write("nope", "x") == std::optional<std::string>("no live pty session nope"), "write unknown");
  check(pty.resize("nope", 1, 1) == std::optional<std::string>("no live pty session nope"), "resize unknown");
  check(pty.kill("nope") == std::optional<std::string>("no live pty session nope"), "kill unknown");
  check(!pty.status("nope").found, "status unknown: not found");

  // Spawn errors (portable_pty's text after pty.rs's prefix).
  {
    SpawnResult r = pty.spawn("bad", {"/nonexistent/prog", {}, tmp.string(), 24, 80});
    check(!r.ok && r.error ==
                       "failed to spawn /nonexistent/prog: Unable to spawn /nonexistent/prog because it "
                       "doesn't exist on the filesystem (ENOENT: No such file or directory)",
          "missing absolute program: " + r.error);
    r = pty.spawn("bad", {"ca-no-such-program-xyz", {}, tmp.string(), 24, 80});
    check(!r.ok && r.error.rfind("failed to spawn ca-no-such-program-xyz: Unable to spawn "
                                 "ca-no-such-program-xyz because:\n", 0) == 0 &&
              contains(r.error, "No viable candidates found in PATH"),
          "missing program on PATH: " + r.error);
    r = pty.spawn("bad", {tmp.string(), {}, tmp.string(), 24, 80});
    check(!r.ok && contains(r.error, "because it is a directory"), "a directory is refused");
    const auto script = tmp / "not-exec.sh";
    std::filesystem::remove(script);
    { FILE* f = std::fopen(script.c_str(), "w"); std::fputs("echo hi\n", f); std::fclose(f); }
    ::chmod(script.c_str(), 0644);
    r = pty.spawn("bad", {"./not-exec.sh", {}, tmp.string(), 24, 80});
    check(!r.ok && r.error == "failed to spawn ./not-exec.sh: Unable to spawn " +
                                  (tmp / "./not-exec.sh").string() + " because it is not executable",
          "a cwd-relative non-executable is refused: " + r.error);
    check(!pty.status("bad").found, "a failed spawn registers nothing");
  }

  // A missing cwd falls back to $HOME (portable_pty).
  {
    const std::string id = "home";
    check(pty.spawn(id, {"/bin/sh", {"-c", "pwd"}, "/nonexistent/dir", 24, 80}).ok, "spawn with a bad cwd");
    std::string out = pump_until(pty, id, [](const std::string&, bool exited) { return exited; });
    check(contains(out, tmp.string()), "a missing cwd runs in $HOME: " + out);
  }

  // Same id replaces (and reaps) the old session; remove() and the destructor reap too.
  {
    SpawnResult first = pty.spawn("dup", {"/bin/sh", {}, tmp.string(), 24, 80});
    SpawnResult second = pty.spawn("dup", {"/bin/sh", {}, tmp.string(), 24, 80});
    check(first.ok && second.ok && first.pid != second.pid, "respawn under the same id");
    check(!alive(first.pid), "the replaced child is gone");
    check(alive(second.pid), "the new child runs");
    pty.remove("dup");
    check(!alive(second.pid), "remove() kills and reaps");
    pid_t scoped = -1;
    {
      PtySessions local;
      scoped = local.spawn("x", {"/bin/sh", {}, tmp.string(), 24, 80}).pid;
      check(alive(scoped), "scoped child runs");
    }
    check(!alive(scoped), "the destructor kills and reaps");
  }

  if (g_failures == 0) {
    std::cout << "ca_terminals_pty_tests: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_terminals_pty_tests: " << g_failures << " failure(s)\n";
  return 1;
}
