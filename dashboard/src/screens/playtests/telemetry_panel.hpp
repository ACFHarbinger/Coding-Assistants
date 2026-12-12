#pragma once

// Telemetry panel: import a run .jsonl (or the newest run via {"auto":true}),
// list candidates, and show the summary stats table.

#include <QWidget>

#include <string>
#include <vector>

#include "playtests_model.hpp"

class QLabel;
class QListWidget;
class QTableWidget;

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::playtests {

class TelemetryPanel : public QWidget {
  Q_OBJECT
 public:
  explicit TelemetryPanel(QWidget* parent = nullptr);
  void set_api(rp::dashboard::ApiClient* api) { api_ = api; }
  void set_session(const std::string& sid, const std::vector<TelemetryItem>& items);
  void clear();
  void import_file(const QString& path);
  void import_newest();
  void refresh_candidates();
  int summary_row_count() const;

 signals:
  void session_changed();

 private:
  void show_item(int row);
  void set_message(const QString& text, bool error = false);

  rp::dashboard::ApiClient* api_ = nullptr;
  std::string sid_;
  std::vector<TelemetryItem> items_;
  int generation_ = 0;
  QListWidget* runs_ = nullptr;
  QListWidget* candidates_ = nullptr;
  QTableWidget* summary_ = nullptr;
  QTableWidget* cards_ = nullptr;
  QLabel* message_ = nullptr;
  QLabel* folder_ = nullptr;
};

}  // namespace rp::dashboard::playtests
