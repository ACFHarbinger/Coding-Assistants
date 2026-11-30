#pragma once

// Runs tab side views (round 11m): the lineage tree, the leaderboard and the
// live queue watcher. RunsPanel hosts them next to the run list; a click on a
// run in the lineage or leaderboard selects it in the run browser.

#include <QWidget>

#include <string>
#include <vector>

#include "research_insights.hpp"

class QCheckBox;
class QComboBox;
class QLabel;
class QLineEdit;
class QPushButton;
class QTableWidget;
class QTimer;
class QTreeWidget;
class QTreeWidgetItem;

namespace rp::dashboard::research {

class ResearchClient;

class LineageView : public QWidget {
  Q_OBJECT

 public:
  explicit LineageView(QWidget* parent = nullptr);

  void set_nodes(const std::vector<LineageNode>& nodes);
  void set_error(const QString& text);
  void mark_selected(const QString& run);

  QTreeWidget* tree() const { return tree_; }
  const std::vector<LineageNode>& nodes() const { return nodes_; }
  QTreeWidgetItem* item_for(const QString& run) const;

 signals:
  void run_activated(const QString& run);

 private:
  std::vector<LineageNode> nodes_;
  QLabel* summary_ = nullptr;
  QTreeWidget* tree_ = nullptr;
};

class LeaderboardView : public QWidget {
  Q_OBJECT

 public:
  explicit LeaderboardView(QWidget* parent = nullptr);

  void set_nodes(const std::vector<LineageNode>& nodes);
  void set_filter(const LeaderboardFilter& filter);
  LeaderboardFilter filter() const { return filter_; }
  void sort_by(BoardColumn column, bool ascending);

  QTableWidget* table() const { return table_; }
  const std::vector<LineageNode>& visible_rows() const { return visible_; }

 signals:
  void run_activated(const QString& run);

 private:
  void rebuild_choices();
  void rebuild();

  std::vector<LineageNode> nodes_;
  std::vector<LineageNode> visible_;
  LeaderboardFilter filter_;
  BoardColumn sort_column_ = BoardColumn::Eval;
  bool sort_ascending_ = false;
  bool updating_ = false;

  QComboBox* agent_ = nullptr;
  QComboBox* verdict_ = nullptr;
  QComboBox* seeds_ = nullptr;
  QLineEdit* text_ = nullptr;
  QLabel* count_ = nullptr;
  QTableWidget* table_ = nullptr;
};

// Live view of the launcher's jobs, ComfyUI's own queue and the GPU lock.
// Polls every 2 s while visible; stops when hidden.
class QueueWatcher : public QWidget {
  Q_OBJECT

 public:
  explicit QueueWatcher(ResearchClient* client, QWidget* parent = nullptr);

  void poll();  // one refresh of all three sources
  void cancel_selected();
  bool is_polling() const;
  int poll_interval_ms() const;

  QTableWidget* jobs_table() const { return jobs_; }
  const std::vector<LaunchJob>& jobs() const { return jobs_data_; }
  QString comfy_text() const;
  QString gpu_text() const;
  QPushButton* cancel_button() const { return cancel_; }

 signals:
  void polled();
  void job_cancelled(const QString& id);
  void run_activated(const QString& run);

 protected:
  void showEvent(QShowEvent* event) override;
  void hideEvent(QHideEvent* event) override;

 private:
  void set_jobs(const std::vector<LaunchJob>& jobs);
  void update_cancel();

  ResearchClient* client_ = nullptr;
  std::vector<LaunchJob> jobs_data_;
  int pending_ = 0;
  QTimer* timer_ = nullptr;
  QLabel* gpu_ = nullptr;
  QLabel* comfy_ = nullptr;
  QLabel* launcher_ = nullptr;
  QTableWidget* jobs_ = nullptr;
  QPushButton* cancel_ = nullptr;
};

}  // namespace rp::dashboard::research
