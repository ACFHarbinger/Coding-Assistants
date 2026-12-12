#include "app/server_launcher.hpp"

#include <QProcessEnvironment>
#include <QStringList>

#if defined(__linux__)
#include <csignal>
#include <sys/prctl.h>
#endif

#include <utility>

namespace rp::dashboard {

namespace {
constexpr int kMaxLogLines = 300;
constexpr int kMaxLogLineChars = 500;
}  // namespace

ServerLauncher::ServerLauncher(std::filesystem::path repo_root,
                               std::string host,
                               int port,
                               std::filesystem::path data_root,
                               QObject* parent)
    : QObject(parent),
      repo_root_(std::move(repo_root)),
      data_root_(std::move(data_root)),
      pid_path_(server_pid_file_path(data_root_)) {
  options_.host = std::move(host);
  options_.port = port;
  ready_timer_.setInterval(150);
  QObject::connect(&ready_timer_, &QTimer::timeout, this, &ServerLauncher::poll_ready);

  QObject::connect(&process_, &QProcess::readyReadStandardOutput, this, [this]() {
    append_log_chunk(QString::fromUtf8(process_.readAllStandardOutput()));
  });

  QObject::connect(&process_, &QProcess::errorOccurred, this,
                   [this](QProcess::ProcessError) {
                     if (ownership_.started_by_us()) {
                       ready_timer_.stop();
                       remove_server_pid_file_if_matches(pid_path_, owned_pid_);
                       owned_pid_ = 0;
                       ownership_.mark_stopped();
                       set_state(State::kCrashed);
                       const QString msg = QString("Control server process error: %1")
                                               .arg(process_.errorString());
                       post_status(msg);
                       emit server_crashed(msg);
                       emit server_error(msg);
                     }
                   });
  QObject::connect(&process_,
                   QOverload<int, QProcess::ExitStatus>::of(&QProcess::finished),
                   this,
                   [this](int code, QProcess::ExitStatus exit_status) {
                     if (ownership_.started_by_us()) {
                       ready_timer_.stop();
                       remove_server_pid_file_if_matches(pid_path_, owned_pid_);
                       owned_pid_ = 0;
                       ownership_.mark_stopped();
                       set_state(State::kCrashed);
                       QString msg =
                           (exit_status == QProcess::CrashExit)
                               ? QString("Control server crashed (signal/code %1)").arg(code)
                               : QString("Control server exited unexpectedly (code %1)").arg(code);
                       if (!last_output_.isEmpty()) {
                         msg += " — " + last_output_;
                       }
                       post_status(msg);
                       emit server_crashed(msg);
                       emit server_error(msg);
                     }
                   });
}

ServerLauncher::~ServerLauncher() {
  stop_if_owned();
}

void ServerLauncher::set_state(State state) {
  if (state != state_) {
    state_ = state;
    emit state_changed(state);
  }
}

void ServerLauncher::post_status(const QString& message) {
  last_status_ = message;
  emit status_changed(message);
}

void ServerLauncher::append_log_chunk(const QString& chunk) {
  const QStringList lines = chunk.split('\n', Qt::SkipEmptyParts);
  if (lines.isEmpty()) return;
  for (const QString& line : lines) {
    const QString trimmed = line.trimmed();
    if (trimmed.isEmpty()) continue;
    log_lines_.append(trimmed.left(kMaxLogLineChars));
    last_output_ = trimmed.left(200);
  }
  while (log_lines_.size() > kMaxLogLines) {
    log_lines_.removeFirst();
  }
  emit log_appended();
}

QStringList ServerLauncher::log_tail(int max_lines) const {
  if (max_lines <= 0 || log_lines_.size() <= max_lines) return log_lines_;
  return log_lines_.mid(log_lines_.size() - max_lines);
}

qint64 ServerLauncher::uptime_seconds() const {
  if (!ownership_.started_by_us() || !uptime_.isValid()) return -1;
  return uptime_.elapsed() / 1000;
}

bool ServerLauncher::set_options(const ServerLaunchOptions& options) {
  const std::string err = validate_server_launch_options(options);
  if (!err.empty()) {
    post_status(QString::fromStdString(err));
    emit server_error(QString::fromStdString(err));
    return false;
  }
  options_ = options;
  return true;
}

bool ServerLauncher::start_with_options(const ServerLaunchOptions& options) {
  const std::string err = validate_server_launch_options(options);
  if (!err.empty()) {
    post_status(QString::fromStdString(err));
    emit server_error(QString::fromStdString(err));
    return false;
  }
  const bool same = options.host == options_.host && options.port == options_.port &&
                    options.cpu_job_cap == options_.cpu_job_cap &&
                    options.session_kind == options_.session_kind;
  options_ = options;
  if (ownership_.started_by_us() && process_.state() != QProcess::NotRunning) {
    if (same) {
      post_status("Control server already running with these options");
      return true;
    }
    post_status("Launch options changed; restarting control server...");
    restart_server();
    return true;
  }
  ensure_running();
  return true;
}

bool ServerLauncher::stop_server() {
  if (!ownership_.should_stop_on_exit()) {
    post_status(
        "Control server was not started by this dashboard; leaving the external server running");
    return false;
  }
  stop_if_owned();
  set_state(State::kStopped);
  post_status("Control server stopped");
  return true;
}

void ServerLauncher::ensure_running() {
  if (!pid_path_.empty()) {
    const PidFileStatus st = inspect_and_clean_stale_pid_file(pid_path_);
    if (st.removed_stale) {
      post_status(
          QString("Cleaned stale control server PID file (pid %1)").arg(st.pid));
    }
  }

  const PortProbeResult probe = probe_control_port(options_.host, options_.port, 250);
  if (probe.state == PortProbeState::RoguePlayDashboard) {
    ownership_.mark_reused_existing();
    owned_pid_ = 0;
    // Read-only peek so the Server screen can show the external server's PID
    // when a previous dashboard run recorded it (0 for hand-started servers).
    const ServerPidInfo info = peek_server_pid_file(pid_path_);
    attached_pid_ = (info.alive) ? info.pid : 0;
    set_state(State::kRunningAttached);
    post_status("Connected to existing control server");
    emit server_ready(false);
    return;
  }
  if (probe.state == PortProbeState::OccupiedByOther) {
    set_state(State::kPortBusy);
    const QString msg = QString::fromStdString(probe.detail);
    post_status(msg);
    emit port_busy(msg);
    return;
  }

  if (process_.state() != QProcess::NotRunning) {
    set_state(State::kStarting);
    post_status("Local control server is already starting...");
    if (!ready_timer_.isActive()) {
      ready_attempts_ = 0;
      ready_timer_.start();
    }
    return;
  }

  if (repo_root_.empty()) {
    set_state(State::kStopped);
    post_status("Could not locate the CA repository root (control/src/agents/); set CA_REPO");
    emit server_error("Could not locate the CA repository root (control/src/agents/); set CA_REPO");
    return;
  }

  const ServerLaunchSpec spec = build_server_launch_spec(repo_root_, options_, "python3");
  QStringList args;
  args.reserve(static_cast<int>(spec.arguments.size()));
  for (const auto& arg : spec.arguments) {
    args.push_back(QString::fromStdString(arg));
  }

  QProcessEnvironment env = QProcessEnvironment::systemEnvironment();
  // Exactly PYTHONPATH=. (CA control's src package); an inherited path is dropped.
  env.insert("PYTHONPATH", QString::fromStdString(spec.pythonpath));
  if (!data_root_.empty()) {
    // data_root_ is the CA root itself; CA control reads it from CA_HOME as given.
    env.insert("CA_HOME", QString::fromStdString(data_root_.string()));
  }
  process_.setProcessEnvironment(env);
  process_.setWorkingDirectory(QString::fromStdString(spec.working_directory.string()));
  process_.setProcessChannelMode(QProcess::MergedChannels);
#if defined(__linux__)
  // Ensure the owned control server terminates cleanly even if the dashboard exits via SIGTERM/SIGKILL.
  process_.setChildProcessModifier([]() { ::prctl(PR_SET_PDEATHSIG, SIGTERM); });
#endif

  log_lines_.clear();
  last_output_.clear();
  attached_pid_ = 0;
  post_status("Starting local control server...");
  ownership_.mark_started_by_us();
  set_state(State::kStarting);
  process_.start(QString::fromStdString(spec.program), args);
  if (process_.waitForStarted(1500)) {
    owned_pid_ = static_cast<int>(process_.processId());
    uptime_.start();
    if (!pid_path_.empty() && owned_pid_ > 0) {
      write_server_pid_file(pid_path_, owned_pid_, options_.host, options_.port);
    }
  }
  ready_attempts_ = 0;
  ready_timer_.start();
}

void ServerLauncher::restart_server() {
  stop_if_owned();
  ensure_running();
}

void ServerLauncher::poll_ready() {
  ++ready_attempts_;
  const PortProbeResult probe = probe_control_port(options_.host, options_.port, 150);
  if (probe.state == PortProbeState::RoguePlayDashboard) {
    ready_timer_.stop();
    set_state(State::kRunningOwned);
    post_status("Control server ready");
    emit server_ready(true);
    return;
  }
  if (probe.state == PortProbeState::OccupiedByOther) {
    ready_timer_.stop();
    set_state(State::kPortBusy);
    post_status(QString::fromStdString(probe.detail));
    emit port_busy(QString::fromStdString(probe.detail));
    return;
  }
  if (ready_attempts_ >= 60) {  // ~9 seconds
    ready_timer_.stop();
    // A child that never answered /health is not usable; do not leave it running.
    stop_if_owned();
    set_state(State::kStopped);
    post_status("Timed out waiting for local control server on port " +
                QString::number(options_.port));
    emit server_error("Timed out waiting for local control server on port " +
                      QString::number(options_.port));
  }
}

void ServerLauncher::stop_if_owned() {
  ready_timer_.stop();
  if (!ownership_.should_stop_on_exit()) {
    return;
  }
  const int pid_to_clean = owned_pid_;
  ownership_.mark_stopped();
  owned_pid_ = 0;
  uptime_.invalidate();
  if (process_.state() != QProcess::NotRunning) {
    process_.terminate();
    if (!process_.waitForFinished(3000)) {
      process_.kill();
      process_.waitForFinished(1000);
    }
  }
  remove_server_pid_file_if_matches(pid_path_, pid_to_clean);
  set_state(State::kStopped);
}

}  // namespace rp::dashboard
