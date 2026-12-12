#include "pty_session.hpp"

#include <fcntl.h>
#include <pty.h>
#include <pwd.h>
#include <signal.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>

#include <cerrno>
#include <cstring>
#include <thread>

extern char** environ;

namespace rp::dashboard::ca_terminals {

namespace {

std::string os_error(int err) {
  return std::string(std::strerror(err)) + " (os error " + std::to_string(err) + ")";
}

// nix's Errno display, as portable_pty's `{err:#}` prints it: "ENOENT: No such file or directory".
std::string nix_errno(int err) {
  const char* name = ::strerrorname_np(err);
  return std::string(name ? name : "UnknownErrno") + ": " + std::strerror(err);
}

bool is_dir(const std::string& path) {
  struct stat st{};
  return !path.empty() && ::stat(path.c_str(), &st) == 0 && S_ISDIR(st.st_mode);
}

std::string join_path(const std::string& dir, const std::string& name) {
  if (!name.empty() && name.front() == '/') return name;
  if (dir.empty()) return name;
  if (name.empty()) return dir;
  return dir.back() == '/' ? dir + name : dir + "/" + name;
}

// Rust's Path::components().next() is CurDir or ParentDir.
bool is_cwd_relative(const std::string& p) {
  const std::string first = p.substr(0, p.find('/'));
  return first == "." || first == "..";
}

std::string home_dir() {
  if (const char* home = std::getenv("HOME")) return home;
  if (const passwd* pw = ::getpwuid(::getuid()); pw && pw->pw_dir) return pw->pw_dir;
  return "/";
}

std::optional<std::string> env_value(const char* key) {
  if (const char* v = std::getenv(key)) return std::string(v);
  return std::nullopt;
}

// The child's environment: ours, with TERM set for libvterm and SHELL filled in when missing.
std::vector<std::string> child_environment() {
  std::vector<std::string> env;
  bool has_shell = false;
  for (char** e = environ; e && *e; ++e) {
    std::string entry(*e);
    if (entry.rfind("TERM=", 0) == 0) continue;
    if (entry.rfind("SHELL=", 0) == 0) has_shell = true;
    env.push_back(std::move(entry));
  }
  env.emplace_back("TERM=xterm-256color");
  if (!has_shell) {
    const passwd* pw = ::getpwuid(::getuid());
    env.emplace_back(std::string("SHELL=") + (pw && pw->pw_shell ? pw->pw_shell : "/bin/sh"));
  }
  return env;
}

std::vector<char*> c_strings(std::vector<std::string>& values) {
  std::vector<char*> out;
  out.reserve(values.size() + 1);
  for (auto& v : values) out.push_back(v.data());
  out.push_back(nullptr);
  return out;
}

void close_fds_from(int lowest, int keep) {
#ifdef SYS_close_range
  if (keep > lowest) ::syscall(SYS_close_range, lowest, keep - 1, 0);
  if (::syscall(SYS_close_range, keep + 1, ~0U, 0) == 0) return;
#endif
  const long max_fd = ::sysconf(_SC_OPEN_MAX);
  for (int fd = lowest; fd < (max_fd > 0 ? max_fd : 1024); ++fd) {
    if (fd != keep) ::close(fd);
  }
}

}  // namespace

void push_tail(std::string& tail, const std::string& chunk, std::size_t cap) {
  if (cap == 0 || chunk.empty()) return;
  if (chunk.size() >= cap) {
    tail.assign(chunk, chunk.size() - cap, cap);
    return;
  }
  if (tail.size() + chunk.size() > cap) tail.erase(0, tail.size() + chunk.size() - cap);
  tail += chunk;
}

std::string exit_status_detail(int wait_status) {
  if (WIFEXITED(wait_status)) {
    const int code = WEXITSTATUS(wait_status);
    return code == 0 ? "success" : "code " + std::to_string(code);
  }
  return "code 1";  // portable_pty: a signal death has no code, so ExitStatus holds 1
}

std::string resolve_program(const std::string& program, const std::string& dir,
                            const std::optional<std::string>& path_opt, std::string* error) {
  auto fail = [&](std::string text) {
    if (error) *error = std::move(text);
    return std::string();
  };
  if (program.empty() || program.front() != '/') {
    if (is_cwd_relative(program)) {
      const std::string abs = join_path(dir, program);
      if (is_dir(abs)) return fail("Unable to spawn " + abs + " because it is a directory");
      if (::access(abs.c_str(), X_OK) == 0) return abs;
      if (::access(abs.c_str(), F_OK) == 0) {
        return fail("Unable to spawn " + abs + " because it is not executable");
      }
      return fail("Unable to spawn " + abs + " because it does not exist");
    }
    if (!path_opt) {
      return fail("Unable to spawn " + program + " because:\nUnable to resolve the PATH");
    }
    const std::string& path_env = *path_opt;
    std::vector<std::string> errors;
    std::size_t start = 0;
    while (true) {
      const std::size_t colon = path_env.find(':', start);
      const std::string entry = path_env.substr(start, colon == std::string::npos ? std::string::npos
                                                                                  : colon - start);
      const std::string candidate = join_path(join_path(dir, entry), program);
      if (is_dir(candidate)) {
        errors.push_back(candidate + " exists but is a directory");
      } else if (::access(candidate.c_str(), X_OK) == 0) {
        return candidate;
      } else if (::access(candidate.c_str(), F_OK) == 0) {
        errors.push_back(candidate + " exists but is not executable");
      }
      if (colon == std::string::npos) break;
      start = colon + 1;
    }
    errors.push_back("No viable candidates found in PATH \"" + path_env + "\"");
    std::string joined;
    for (std::size_t i = 0; i < errors.size(); ++i) joined += (i ? ".\n" : "") + errors[i];
    return fail("Unable to spawn " + program + " because:\n" + joined);
  }
  if (is_dir(program)) return fail("Unable to spawn " + program + " because it is a directory");
  if (::access(program.c_str(), X_OK) != 0) {
    const int err = errno;
    if (::access(program.c_str(), F_OK) == 0) {
      return fail("Unable to spawn " + program + " because it is not executable (" +
                  nix_errno(err) + ")");
    }
    return fail("Unable to spawn " + program + " because it doesn't exist on the filesystem (" +
                nix_errno(err) + ")");
  }
  return program;
}

PtySessions::~PtySessions() {
  for (auto& [id, handle] : sessions_) destroy(handle);
  sessions_.clear();
}

void PtySessions::destroy(Handle& handle) {
  if (!handle.exited && handle.pid > 0) {
    // portable_pty's kill: SIGHUP, up to 5 checks 50 ms apart, then SIGKILL. Then reap.
    ::kill(handle.pid, SIGHUP);
    int status = 0;
    bool reaped = false;
    for (int attempt = 0; attempt < 5 && !reaped; ++attempt) {
      if (attempt > 0) std::this_thread::sleep_for(std::chrono::milliseconds(50));
      reaped = ::waitpid(handle.pid, &status, WNOHANG) == handle.pid;
    }
    if (!reaped) {
      ::kill(handle.pid, SIGKILL);
      while (::waitpid(handle.pid, &status, 0) < 0 && errno == EINTR) {
      }
    }
    handle.exited = true;
  }
  if (handle.master >= 0) {
    ::close(handle.master);
    handle.master = -1;
  }
}

void PtySessions::remove(const std::string& id) {
  auto it = sessions_.find(id);
  if (it == sessions_.end()) return;
  destroy(it->second);
  sessions_.erase(it);
}

SpawnResult PtySessions::spawn(const std::string& id, const SpawnSpec& spec) {
  remove(id);  // pty.rs kill_session

  const auto cutoff = std::chrono::steady_clock::now() - kExitedRetention;
  for (auto it = sessions_.begin(); it != sessions_.end();) {
    if (it->second.exited && it->second.exited_at < cutoff) {
      destroy(it->second);
      it = sessions_.erase(it);
    } else {
      ++it;
    }
  }

  SpawnResult result;
  struct winsize ws{};
  ws.ws_row = static_cast<unsigned short>(spec.rows);
  ws.ws_col = static_cast<unsigned short>(spec.cols);
  int master = -1;
  int slave = -1;
  if (::openpty(&master, &slave, nullptr, nullptr, &ws) != 0) {
    result.error = "failed to open a pty: " + os_error(errno);
    return result;
  }
  ::fcntl(master, F_SETFD, FD_CLOEXEC);
  ::fcntl(slave, F_SETFD, FD_CLOEXEC);

  const std::string dir = is_dir(spec.cwd) ? spec.cwd : home_dir();
  std::string resolve_error;
  const std::string resolved =
      resolve_program(spec.program, dir, env_value("PATH"), &resolve_error);
  if (resolved.empty()) {
    ::close(master);
    ::close(slave);
    result.error = "failed to spawn " + spec.program + ": " + resolve_error;
    return result;
  }

  // Everything the child needs is built before fork: after it, only async-signal-safe calls.
  std::vector<std::string> argv_strings;
  argv_strings.push_back(spec.program);
  argv_strings.insert(argv_strings.end(), spec.args.begin(), spec.args.end());
  std::vector<std::string> env_strings = child_environment();
  std::vector<char*> argv = c_strings(argv_strings);
  std::vector<char*> envp = c_strings(env_strings);

  int err_pipe[2];
  if (::pipe2(err_pipe, O_CLOEXEC) != 0) {
    const int err = errno;
    ::close(master);
    ::close(slave);
    result.error = "failed to spawn " + spec.program + ": " + os_error(err);
    return result;
  }

  const pid_t pid = ::fork();
  if (pid < 0) {
    const int err = errno;
    ::close(master);
    ::close(slave);
    ::close(err_pipe[0]);
    ::close(err_pipe[1]);
    result.error = "failed to spawn " + spec.program + ": " + os_error(err);
    return result;
  }
  if (pid == 0) {
    for (int sig = 1; sig < NSIG; ++sig) ::signal(sig, SIG_DFL);
    sigset_t empty;
    sigemptyset(&empty);
    ::sigprocmask(SIG_SETMASK, &empty, nullptr);
    int err = 0;
    if (::setsid() == -1 || ::ioctl(slave, TIOCSCTTY, 0) == -1) err = errno;
    if (err == 0) {
      for (int fd = 0; fd < 3; ++fd) {
        if (::dup2(slave, fd) < 0) err = errno;
      }
    }
    if (err == 0) {
      close_fds_from(3, err_pipe[1]);
      if (::chdir(dir.c_str()) != 0) err = errno;
    }
    if (err == 0) {
      ::execve(resolved.c_str(), argv.data(), envp.data());
      err = errno;
    }
    ssize_t ignored = ::write(err_pipe[1], &err, sizeof err);
    (void)ignored;
    ::_exit(127);
  }

  ::close(slave);  // the slave belongs to the child now (pty.rs drops pair.slave)
  ::close(err_pipe[1]);
  int child_errno = 0;
  ssize_t got;
  do {
    got = ::read(err_pipe[0], &child_errno, sizeof child_errno);
  } while (got < 0 && errno == EINTR);
  ::close(err_pipe[0]);
  if (got == static_cast<ssize_t>(sizeof child_errno)) {
    int status = 0;
    while (::waitpid(pid, &status, 0) < 0 && errno == EINTR) {
    }
    ::close(master);
    result.error = "failed to spawn " + spec.program + ": " + os_error(child_errno);
    return result;
  }

  ::fcntl(master, F_SETFL, ::fcntl(master, F_GETFL) | O_NONBLOCK);
  Handle handle;
  handle.master = master;
  handle.pid = pid;
  sessions_[id] = std::move(handle);
  result.ok = true;
  result.pid = pid;
  return result;
}

std::optional<std::string> PtySessions::write(const std::string& id, const std::string& data) {
  auto it = sessions_.find(id);
  if (it == sessions_.end()) return "no live pty session " + id;
  Handle& h = it->second;
  if (h.exited || h.master < 0) return std::nullopt;  // keystrokes into an exited session are moot
  h.pending_input += data;
  while (!h.pending_input.empty()) {
    const ssize_t n = ::write(h.master, h.pending_input.data(), h.pending_input.size());
    if (n > 0) {
      h.pending_input.erase(0, static_cast<std::size_t>(n));
      continue;
    }
    if (n < 0 && errno == EINTR) continue;
    if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) break;  // flush() sends the rest
    const int err = errno;
    h.pending_input.clear();
    return "failed to write to pty: " + os_error(err);
  }
  return std::nullopt;
}

bool PtySessions::has_pending_input(const std::string& id) const {
  auto it = sessions_.find(id);
  return it != sessions_.end() && !it->second.pending_input.empty();
}

void PtySessions::flush(const std::string& id) {
  if (has_pending_input(id)) (void)write(id, std::string());
}

std::optional<std::string> PtySessions::resize(const std::string& id, int rows, int cols) {
  auto it = sessions_.find(id);
  if (it == sessions_.end()) return "no live pty session " + id;
  if (it->second.exited || it->second.master < 0) return std::nullopt;
  struct winsize ws{};
  ws.ws_row = static_cast<unsigned short>(rows);
  ws.ws_col = static_cast<unsigned short>(cols);
  if (::ioctl(it->second.master, TIOCSWINSZ, &ws) != 0) {
    return "failed to resize pty: " + os_error(errno);
  }
  return std::nullopt;
}

std::optional<std::string> PtySessions::kill(const std::string& id) {
  auto it = sessions_.find(id);
  if (it == sessions_.end()) return "no live pty session " + id;
  Handle& h = it->second;
  if (h.exited) return std::nullopt;
  if (::kill(h.pid, SIGHUP) != 0) return "failed to kill pty session: " + os_error(errno);
  if (!h.hup_sent_at) h.hup_sent_at = std::chrono::steady_clock::now();
  return std::nullopt;
}

SessionStatus PtySessions::status(const std::string& id) const {
  SessionStatus out;
  auto it = sessions_.find(id);
  if (it == sessions_.end()) return out;
  out.found = true;
  out.running = !it->second.exited;
  out.exited = it->second.exited;
  out.exit_detail = it->second.exit_detail;
  out.output_tail = it->second.output_tail;
  return out;
}

std::string PtySessions::read(const std::string& id, bool* eof) {
  std::string out;
  auto it = sessions_.find(id);
  if (it == sessions_.end() || it->second.master < 0) {
    if (eof) *eof = true;
    return out;
  }
  Handle& h = it->second;
  char buf[8192];
  while (!h.eof) {
    const ssize_t n = ::read(h.master, buf, sizeof buf);
    if (n > 0) {
      out.append(buf, static_cast<std::size_t>(n));
      continue;
    }
    if (n < 0 && errno == EINTR) continue;
    if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) break;
    h.eof = true;  // 0, or EIO once every slave fd is closed
  }
  push_tail(h.output_tail, out, kOutputTailCap);
  if (eof) *eof = h.eof;
  return out;
}

std::optional<std::string> PtySessions::poll(const std::string& id) {
  auto it = sessions_.find(id);
  if (it == sessions_.end() || it->second.exited) return std::nullopt;
  Handle& h = it->second;
  if (h.hup_sent_at && std::chrono::steady_clock::now() - *h.hup_sent_at >= kKillGrace) {
    ::kill(h.pid, SIGKILL);
  }
  int status = 0;
  const pid_t got = ::waitpid(h.pid, &status, WNOHANG);
  if (got == 0 || (got < 0 && errno == EINTR)) return std::nullopt;
  const std::string detail = got == h.pid ? "exited (" + exit_status_detail(status) + ")"
                                          : std::string("exited (status unavailable)");
  h.exited = true;
  h.exit_detail = detail;
  h.exited_at = std::chrono::steady_clock::now();
  return detail;
}

int PtySessions::master_fd(const std::string& id) const {
  auto it = sessions_.find(id);
  return it == sessions_.end() ? -1 : it->second.master;
}

pid_t PtySessions::pid(const std::string& id) const {
  auto it = sessions_.find(id);
  return it == sessions_.end() ? -1 : it->second.pid;
}

std::vector<std::string> PtySessions::ids() const {
  std::vector<std::string> out;
  for (const auto& [id, h] : sessions_) out.push_back(id);
  return out;
}

}  // namespace rp::dashboard::ca_terminals
