#pragma once

// Qt 6 "Board" screen (id "ca-board", lane S2): the Kanban board (GitHub project plus
// Hub-only cards) and the workspace's git branches with their linked issues, as two tabs
// over one workspace field.

#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QPushButton>
#include <QTabWidget>
#include <QTableWidget>
#include <QWidget>

#include <functional>
#include <optional>
#include <string>
#include <vector>

#include "ca_board_core.hpp"
#include "core/screen.h"
#include "screens/ca_tasks/ca_widgets.hpp"

namespace rp::dashboard {
class ApiClient;
class SettingsStore;
}

namespace rp::dashboard::ca_board {

class CaBoardWidget : public QWidget {
  Q_OBJECT

 public:
  explicit CaBoardWidget(QWidget* parent = nullptr);

  void set_api(rp::dashboard::ApiClient* api);
  void set_settings(rp::dashboard::SettingsStore* settings);
  void set_workspace(const QString& workspace);
  void refresh();  // the board, and the branches when the workspace is absolute

  // Replies, also fed directly by the offscreen smoke test.
  void show_board(const ProjectBoard& board);
  void show_branches(const BranchList& list);
  void show_problem(int status, const QString& server_error, const QString& transport_error);
  void select_card(const QString& id);
  void select_branch(const QString& name);
  // Navigation: select card `id` now, or once a board that holds it loads.
  void open_card(const QString& id);

  // Introspection for the smoke test.
  QTabWidget* tabs() const { return tabs_; }
  QLineEdit* workspace_edit() const { return workspace_edit_; }
  QLineEdit* card_filter() const { return card_filter_; }
  int column_count() const { return static_cast<int>(column_lists_.size()); }
  QListWidget* column_list(int index) const { return column_lists_.at(static_cast<size_t>(index)); }
  QLabel* column_header(int index) const { return column_headers_.at(static_cast<size_t>(index)); }
  QLabel* notice_label() const { return notice_label_; }
  QLabel* selected_label() const { return selected_label_; }
  QComboBox* move_combo() const { return move_combo_; }
  QComboBox* new_status_combo() const { return new_status_combo_; }
  QPushButton* move_button() const { return move_btn_; }
  QLineEdit* assignees_edit() const { return assignees_edit_; }
  QLineEdit* deadline_edit() const { return deadline_edit_; }
  QPushButton* save_meta_button() const { return save_meta_btn_; }
  QLineEdit* new_title_edit() const { return new_title_edit_; }
  QPushButton* add_card_button() const { return add_card_btn_; }
  QLineEdit* new_deadline_edit() const { return new_deadline_edit_; }
  QTableWidget* branch_table() const { return branch_table_; }
  QLineEdit* issue_edit() const { return issue_edit_; }
  QPushButton* link_button() const { return link_btn_; }
  QPushButton* unlink_button() const { return unlink_btn_; }
  QLabel* branch_notice_label() const { return branch_notice_; }
  QString problem_text() const { return banner_.text(); }
  QString branch_problem_text() const { return branch_banner_.text(); }
  QString result_text() const { return result_label_->text(); }
  QString stat_text(int index) const;
  QString branch_stat_text(int index) const;
  std::optional<BoardCard> selected_card() const { return card_; }
  bool refreshing() const { return in_flight_; }  // a board GET is out

 private:
  void build_ui();
  QWidget* build_board_tab();
  QWidget* build_branches_tab();
  void render_board();
  void render_branches();
  // Shows the selected card. The assignee and deadline editors are filled from the card
  // unless they hold unsaved edits of that same card (a refresh or a filter keystroke).
  void show_card_detail();
  void fill_card_editors();  // fills them from card_, whatever they hold
  void load_branches();
  // Sends one write; on 2xx shows `done`, runs `on_ok` with the reply body, then refreshes
  // the board (or shows the returned branch list).
  void send_write(const QByteArray& verb, const QString& path, const std::string& body,
                  const QString& done, bool branches,
                  std::function<void(const QByteArray&)> on_ok);
  std::string workspace() const;

  rp::dashboard::ApiClient* api_ = nullptr;
  rp::dashboard::SettingsStore* settings_ = nullptr;
  bool in_flight_ = false;
  bool refresh_again_ = false;  // a refresh asked for while the board GET was out
  int branches_gen_ = 0;  // only the newest branch list is shown
  QString wanted_card_;  // from navigation, until a board holds it
  std::string branches_workspace_;  // the workspace the shown branch list belongs to
  ProjectBoard board_;
  BranchList branches_;
  std::optional<BoardCard> card_;
  // The card the editors were last filled for ("kind\nid", "" when none) and what with.
  std::string editors_card_;
  QString editors_assignees_;
  QString editors_deadline_;
  std::optional<std::string> branch_;

  QLineEdit* workspace_edit_ = nullptr;
  QTabWidget* tabs_ = nullptr;
  ca_work::ProblemBanner banner_;
  ca_work::ProblemBanner branch_banner_;
  QLabel* result_label_ = nullptr;

  // Board tab.
  QLineEdit* card_filter_ = nullptr;
  QLabel* notice_label_ = nullptr;
  std::vector<ca_work::StatTile> stats_;
  QWidget* columns_host_ = nullptr;
  std::vector<QLabel*> column_headers_;
  std::vector<QListWidget*> column_lists_;
  QLabel* selected_label_ = nullptr;
  QComboBox* move_combo_ = nullptr;
  QPushButton* move_btn_ = nullptr;
  QLineEdit* assignees_edit_ = nullptr;
  QLineEdit* deadline_edit_ = nullptr;
  QPushButton* save_meta_btn_ = nullptr;
  QLineEdit* new_title_edit_ = nullptr;
  QComboBox* new_status_combo_ = nullptr;
  QLineEdit* new_assignees_edit_ = nullptr;
  QLineEdit* new_deadline_edit_ = nullptr;
  QPushButton* add_card_btn_ = nullptr;

  // Branches tab.
  QLineEdit* branch_filter_ = nullptr;
  QLabel* branch_notice_ = nullptr;
  std::vector<ca_work::StatTile> branch_stats_;
  QTableWidget* branch_table_ = nullptr;
  QLabel* branch_selected_ = nullptr;
  QLineEdit* issue_edit_ = nullptr;
  QPushButton* link_btn_ = nullptr;
  QPushButton* unlink_btn_ = nullptr;
};

class CaBoardScreen : public rp::dashboard::Screen {
 public:
  explicit CaBoardScreen(QWidget* parent);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;

  CaBoardWidget* board_widget() const { return widget_; }

 private:
  CaBoardWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::ca_board
