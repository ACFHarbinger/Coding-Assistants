#pragma once

// Embedded terminal sessions (src-tauri/src/pty.rs, plan §3): a real PTY per session, owned
// by the dashboard process. Qt-free. The Qt side (pty_hub.hpp) watches each master fd with a
// QSocketNotifier and calls poll() on a timer; nothing here blocks or starts a thread.
//
// Differences from pty.rs, on purpose:
//   - kill() sends SIGHUP and returns; poll() sends SIGKILL once the 250 ms grace has passed
//     (portable_pty sleeps through that grace on the caller's thread).
//   - The child always gets TERM=xterm-256color, the terminal libvterm emulates
//     (portable_pty passes the parent's TERM through).
//   - A replaced or destroyed session is reaped, so it never stays a zombie.

#include <sys/types.h>

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::ca_terminals {

// pty.rs OUTPUT_TAIL_CAP and EXITED_RETENTION.
inline constexpr std::size_t kOutputTailCap = 64 * 1024;
inline constexpr std::chrono::seconds kExitedRetention{60};
// portable_pty's kill: SIGHUP, then SIGKILL when the child is still alive after this long.
inline constexpr std::chrono::milliseconds kKillGrace{250};

// Appends `chunk` to `tail`, keeping only the most recent `cap` bytes (pty.rs push_tail).
void push_tail(std::string& tail, const std::string& chunk, std::size_t cap);

// "success", or "code N" (pty.rs exit_status_detail over portable_pty's ExitStatus: a death by
// signal has no exit code and reports "code 1").
std::string exit_status_detail(int wait_status);

struct SpawnSpec {
  std::string program;
  std::vector<std::string> args;
  std::string cwd;  // falls back to $HOME when it is not a directory (portable_pty)
  int rows = 24;
  int cols = 80;
};

struct SpawnResult {
  bool ok = false;
  std::string error;  // pty.rs text: "failed to open a pty: ...", "failed to spawn <program>: ..."
  pid_t pid = -1;
};

// pty.rs PtySessionStatus; `output_tail` is raw bytes (Rust sends it base64-encoded).
struct SessionStatus {
  bool found = false;
  bool running = false;
  bool exited = false;
  std::optional<std::string> exit_detail;
  std::string output_tail;
};

// The program portable_pty would run for `program` in `dir`: absolute paths as given,
// "./x" relative to `dir`, bare names searched on PATH (nullopt: PATH is unset). Empty with
// `error` set (portable_pty's text) when there is none.
std::string resolve_program(const std::string& program, const std::string& dir,
                            const std::optional<std::string>& path_env, std::string* error);

class PtySessions {
 public:
  PtySessions() = default;
  ~PtySessions();  // kills and reaps every live child
  PtySessions(const PtySessions&) = delete;
  PtySessions& operator=(const PtySessions&) = delete;

  // pty_spawn: replaces (kills) a session already registered under `id` and drops exited
  // sessions older than kExitedRetention.
  SpawnResult spawn(const std::string& id, const SpawnSpec& spec);

  // pty_write: "no live pty session <id>" when unknown; a no-op once the child exited. Bytes
  // the master cannot take now are queued; flush() sends them when the fd is writable.
  std::optional<std::string> write(const std::string& id, const std::string& data);
  bool has_pending_input(const std::string& id) const;
  void flush(const std::string& id);

  // pty_resize: TIOCSWINSZ, so the kernel sends the child SIGWINCH. A no-op after exit.
  std::optional<std::string> resize(const std::string& id, int rows, int cols);

  // pty_kill: idempotent after exit. Sends SIGHUP; poll() escalates to SIGKILL.
  std::optional<std::string> kill(const std::string& id);

  // pty_session_status.
  SessionStatus status(const std::string& id) const;

  // Reads what the master has now (non-blocking), appends it to the session's tail and
  // returns it. `eof` turns true once the slave side is closed (EIO) and stays true.
  std::string read(const std::string& id, bool* eof = nullptr);

  // Reaps the child without blocking (waitpid on its own pid only). Returns the exit detail
  // the first time the child is seen to have exited ("exited (success)", "exited (code 2)").
  std::optional<std::string> poll(const std::string& id);

  int master_fd(const std::string& id) const;  // -1 when unknown or closed
  pid_t pid(const std::string& id) const;      // -1 when unknown
  std::vector<std::string> ids() const;

  // Removes the session entirely: kills a live child (SIGKILL after SIGHUP) and reaps it.
  void remove(const std::string& id);

 private:
  struct Handle {
    int master = -1;
    pid_t pid = -1;
    std::string output_tail;
    std::string pending_input;
    bool exited = false;
    bool eof = false;
    std::optional<std::string> exit_detail;
    std::chrono::steady_clock::time_point exited_at{};
    std::optional<std::chrono::steady_clock::time_point> hup_sent_at;
  };

  static void destroy(Handle& handle);
  std::map<std::string, Handle> sessions_;
};

}  // namespace rp::dashboard::ca_terminals
