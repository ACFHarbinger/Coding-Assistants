#include "desk/app/server_launcher.hpp"

#include <QProcessEnvironment>
#include <QStringList>

#if defined(__linux__)
#include <csignal>
#include <sys/prctl.h>
#endif

#include <utility>

namespace rp::desk {

ServerLauncher::ServerLauncher(std::filesystem::path repo_root,
                               std::string host,
                               int port,
                               QObject* parent)
    : QObject(parent),
      repo_root_(std::move(repo_root)),
      host_(std::move(host)),
      port_(port) {
  ready_timer_.setInterval(150);
  QObject::connect(&ready_timer_, &QTimer::timeout, this, &ServerLauncher::poll_ready);

  QObject::connect(&process_, &QProcess::errorOccurred, this,
                   [this](QProcess::ProcessError) {
                     if (ownership_.started_by_us()) {
                       ready_timer_.stop();
                       ownership_.mark_stopped();
                       emit server_error(QString("Control server process error: %1")
                                             .arg(process_.errorString()));
                     }
                   });
  QObject::connect(&process_,
                   QOverload<int, QProcess::ExitStatus>::of(&QProcess::finished),
                   this,
                   [this](int code, QProcess::ExitStatus) {
                     if (ownership_.started_by_us()) {
                       ready_timer_.stop();
                       ownership_.mark_stopped();
                       emit server_error(
                           QString("Control server exited unexpectedly (code %1)").arg(code));
                     }
                   });
}

ServerLauncher::~ServerLauncher() {
  stop_if_owned();
}

void ServerLauncher::ensure_running() {
  if (is_loopback_port_open(host_, port_, 200)) {
    ownership_.mark_reused_existing();
    emit status_changed("Connected to existing control server");
    emit server_ready(false);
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
  process_.setProcessEnvironment(env);
  process_.setWorkingDirectory(QString::fromStdString(spec.working_directory.string()));
  process_.setProcessChannelMode(QProcess::MergedChannels);
#if defined(__linux__)
  // Ensure the owned control server terminates cleanly even if the desk exits via SIGTERM/SIGKILL.
  process_.setChildProcessModifier([]() { ::prctl(PR_SET_PDEATHSIG, SIGTERM); });
#endif

  emit status_changed("Starting local control server...");
  ownership_.mark_started_by_us();
  process_.start(QString::fromStdString(spec.program), args);
  ready_attempts_ = 0;
  ready_timer_.start();
}

void ServerLauncher::poll_ready() {
  ++ready_attempts_;
  if (is_loopback_port_open(host_, port_, 150)) {
    ready_timer_.stop();
    emit status_changed("Control server ready");
    emit server_ready(true);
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
  ownership_.mark_stopped();
  if (process_.state() != QProcess::NotRunning) {
    process_.terminate();
    if (!process_.waitForFinished(3000)) {
      process_.kill();
      process_.waitForFinished(1000);
    }
  }
}

}  // namespace rp::desk
