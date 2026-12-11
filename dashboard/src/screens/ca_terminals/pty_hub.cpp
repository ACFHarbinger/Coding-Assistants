#include "pty_hub.hpp"

namespace rp::dashboard::ca_terminals {

PtyHub::PtyHub(QObject* parent) : QObject(parent) {
  poll_timer_.setInterval(50);
  connect(&poll_timer_, &QTimer::timeout, this, &PtyHub::poll_all);
}

PtyHub::~PtyHub() {
  watches_.clear();  // notifiers go before their fds close in ~PtySessions
}

SpawnResult PtyHub::spawn(const std::string& session_id, const SpawnSpec& spec) {
  watches_.erase(session_id);  // the old fd closes inside spawn()
  SpawnResult result = sessions_.spawn(session_id, spec);
  if (result.ok) {
    watch(session_id);
    if (!poll_timer_.isActive()) poll_timer_.start();
  }
  return result;
}

void PtyHub::kill(const std::string& session_id) { (void)sessions_.kill(session_id); }

std::optional<std::string> PtyHub::write(const std::string& session_id, const std::string& data) {
  auto error = sessions_.write(session_id, data);
  auto it = watches_.find(session_id);
  if (it != watches_.end() && it->second.write) {
    it->second.write->setEnabled(sessions_.has_pending_input(session_id));
  }
  return error;
}

std::optional<std::string> PtyHub::resize(const std::string& session_id, int rows, int cols) {
  return sessions_.resize(session_id, rows, cols);
}

void PtyHub::watch(const std::string& session_id) {
  const int fd = sessions_.master_fd(session_id);
  if (fd < 0) return;
  Watch w;
  w.read = std::make_unique<QSocketNotifier>(fd, QSocketNotifier::Read);
  connect(w.read.get(), &QSocketNotifier::activated, this, [this, session_id] { drain(session_id); });
  w.write = std::make_unique<QSocketNotifier>(fd, QSocketNotifier::Write);
  w.write->setEnabled(false);
  connect(w.write.get(), &QSocketNotifier::activated, this, [this, session_id] {
    sessions_.flush(session_id);
    auto it = watches_.find(session_id);
    if (it != watches_.end()) it->second.write->setEnabled(sessions_.has_pending_input(session_id));
  });
  watches_[session_id] = std::move(w);
}

void PtyHub::drain(const std::string& session_id) {
  bool eof = false;
  const std::string bytes = sessions_.read(session_id, &eof);
  if (!bytes.empty()) {
    emit output(QString::fromStdString(session_id), QByteArray(bytes.data(), static_cast<int>(bytes.size())));
  }
  if (eof) {
    auto it = watches_.find(session_id);
    if (it != watches_.end() && it->second.read) it->second.read->setEnabled(false);
  }
}

void PtyHub::poll_all() {
  bool any_live = false;
  for (const std::string& id : sessions_.ids()) {
    if (auto detail = sessions_.poll(id)) {
      drain(id);  // what the child wrote just before it exited
      auto it = watches_.find(id);
      if (it != watches_.end()) {
        if (it->second.read) it->second.read->setEnabled(false);
        if (it->second.write) it->second.write->setEnabled(false);
      }
      emit exited(QString::fromStdString(id), QString::fromStdString(*detail));
    }
    if (sessions_.status(id).running) any_live = true;
  }
  if (!any_live) poll_timer_.stop();
}

}  // namespace rp::dashboard::ca_terminals
