#include "dashboard/app/server_launcher.hpp"

#include <QProcessEnvironment>
#include <QStringList>

#if defined(__linux__)
#include <csignal>
#include <sys/prctl.h>
#endif

#include <utility>

namespace rp::dashboard {

ServerLauncher::ServerLauncher(std::filesystem::path repo_root,
                               std::string host,
                               int port,
                               std::filesystem::path data_root,
                               QObject* parent)
    : QObject(parent),
      repo_root_(std::move(repo_root)),
      host_(std::move(host)),
      port_(port),
      data_root_(std::move(data_root)),
      pid_path_(server_pid_file_path(data_root_)) {
  ready_timer_.setInterval(150);
  QObject::connect(&ready_timer_, &QTimer::timeout, this, &ServerLauncher::poll_ready);

  QObject::connect(&process_, &QProcess::readyReadStandardOutput, this, [this]() {
    const QString chunk = QString::fromUtf8(process_.readAllStandardOutput()).trimmed();
    if (!chunk.isEmpty()) {
      const QStringList lines = chunk.split('\n', Qt::SkipEmptyParts);
      if (!lines.isEmpty()) {
        last_output_ = lines.last().left(200);
      }
    }
  });

  QObject::connect(&process_, &QProcess::errorOccurred, this,
                   [this](QProcess::ProcessError) {
                     if (ownership_.started_by_us()) {
                       ready_timer_.stop();
                       remove_server_pid_file_if_matches(pid_path_, owned_pid_);
                       owned_pid_ = 0;
                       ownership_.mark_stopped();
                       const QString msg = QString("Control server process error: %1")
                                               .arg(process_.errorString());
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
                       QString msg =
                           (exit_status == QProcess::CrashExit)
                               ? QString("Control server crashed (signal/code %1)").arg(code)
                               : QString("Control server exited unexpectedly (code %1)").arg(code);
                       if (!last_output_.isEmpty()) {
                         msg += " — " + last_output_;
                       }
                       emit server_crashed(msg);
                       emit server_error(msg);
                     }
                   });
}

ServerLauncher::~ServerLauncher() {
  stop_if_owned();
}

void ServerLauncher::ensure_running() {
  if (!pid_path_.empty()) {
    const PidFileStatus st = inspect_and_clean_stale_pid_file(pid_path_);
    if (st.removed_stale) {
      emit status_changed(
          QString("Cleaned stale control server PID file (pid %1)").arg(st.pid));
    }
  }

  const PortProbeResult probe = probe_control_port(host_, port_, 250);
  if (probe.state == PortProbeState::RoguePlayDashboard) {
    ownership_.mark_reused_existing();
    emit status_changed("Connected to existing control server");
    emit server_ready(false);
    return;
  }
  if (probe.state == PortProbeState::OccupiedByOther) {
    const QString msg = QString::fromStdString(probe.detail);
    emit port_busy(msg);
    return;
  }

  if (process_.state() != QProcess::NotRunning) {
    emit status_changed("Local control server is already starting...");
    if (!ready_timer_.isActive()) {
      ready_attempts_ = 0;
      ready_timer_.start();
    }
    return;
  }

  if (repo_root_.empty()) {
    emit server_error("Could not locate repository root containing control/src/main.py");
    return;
  }

  const ServerLaunchSpec spec = build_server_launch_spec(repo_root_, host_, port_);
  QStringList args;
  args.reserve(static_cast<int>(spec.arguments.size()));
  for (const auto& arg : spec.arguments) {
    args.push_back(QString::fromStdString(arg));
  }

  QProcessEnvironment env = QProcessEnvironment::systemEnvironment();
  const QString existing_pp = env.value("PYTHONPATH");
  const QString ctrl_pp = QString::fromStdString(spec.pythonpath);
  env.insert("PYTHONPATH", existing_pp.isEmpty() ? ctrl_pp : (ctrl_pp + ":" + existing_pp));
  if (!data_root_.empty()) {
    env.insert("ROGUE_PLAY_DATA", QString::fromStdString(data_root_.string()));
  }
  process_.setProcessEnvironment(env);
  process_.setWorkingDirectory(QString::fromStdString(spec.working_directory.string()));
  process_.setProcessChannelMode(QProcess::MergedChannels);
#if defined(__linux__)
  // Ensure the owned control server terminates cleanly even if the dashboard exits via SIGTERM/SIGKILL.
  process_.setChildProcessModifier([]() { ::prctl(PR_SET_PDEATHSIG, SIGTERM); });
#endif

  last_output_.clear();
  emit status_changed("Starting local control server...");
  ownership_.mark_started_by_us();
  process_.start(QString::fromStdString(spec.program), args);
  if (process_.waitForStarted(1500)) {
    owned_pid_ = static_cast<int>(process_.processId());
    if (!pid_path_.empty() && owned_pid_ > 0) {
      write_server_pid_file(pid_path_, owned_pid_, host_, port_);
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
  const PortProbeResult probe = probe_control_port(host_, port_, 150);
  if (probe.state == PortProbeState::RoguePlayDashboard) {
    ready_timer_.stop();
    emit status_changed("Control server ready");
    emit server_ready(true);
    return;
  }
  if (probe.state == PortProbeState::OccupiedByOther) {
    ready_timer_.stop();
    emit port_busy(QString::fromStdString(probe.detail));
    return;
  }
  if (ready_attempts_ >= 60) {  // ~9 seconds
    ready_timer_.stop();
    emit server_error("Timed out waiting for local control server on port " +
                      QString::number(port_));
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
  if (process_.state() != QProcess::NotRunning) {
    process_.terminate();
    if (!process_.waitForFinished(3000)) {
      process_.kill();
      process_.waitForFinished(1000);
    }
  }
  remove_server_pid_file_if_matches(pid_path_, pid_to_clean);
}

}  // namespace rp::dashboard
