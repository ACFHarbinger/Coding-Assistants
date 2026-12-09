#pragma once

// Qt 6 Widgets Agent Bus screen: 4-tab view over the app-backed agent bus
// (/bus/board, /bus/questions + POST /bus/answer, /bus/claims, /bus/feed).

#include <QCheckBox>
#include <QComboBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QList>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QTabWidget>
#include <QTableWidget>
#include <QVBoxLayout>
#include <QWidget>
#include <functional>
#include <string>

#include "bus_model.hpp"
#include "core/screen.h"
#include "ui/frame/screen_status_strip.hpp"

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::bus {

class BusWidget : public QWidget {
  Q_OBJECT

 public:
  using AnswerHandler = std::function<void(const std::string& reply_to,
                                           const std::string& option_key,
                                           const std::string& body)>;

  explicit BusWidget(QWidget* parent = nullptr);

  void set_api(ApiClient* api);
  void set_answer_handler(AnswerHandler handler);
  void reload();

  void set_report(const Report& report);
  void set_board_report(const BoardReport& report);
  void set_questions_report(const QuestionsReport& report);
  void set_feed_report(const FeedReport& report);

  const Report& report() const { return report_; }
  const BoardReport& board_report() const { return board_report_; }
  const QuestionsReport& questions_report() const { return questions_report_; }
  const FeedReport& feed_report() const { return feed_report_; }

  QTabWidget* tabs() const { return tabs_; }
  QTableWidget* board_table() const { return board_table_; }
  QComboBox* board_status_filter() const { return board_filter_; }
  QTableWidget* questions_table() const { return questions_table_; }
  QCheckBox* show_answered_checkbox() const { return show_answered_; }
  QPlainTextEdit* question_body() const { return question_body_; }
  QLineEdit* reply_edit() const { return reply_edit_; }
  QPushButton* send_reply_button() const { return send_reply_btn_; }
  QList<QPushButton*> option_buttons() const { return option_buttons_; }
  QTableWidget* claims_table() const { return claims_table_; }
  QTableWidget* gpu_table() const { return gpu_table_; }
  QTableWidget* feed_table() const { return feed_table_; }
  QPlainTextEdit* feed_body() const { return feed_body_; }
  QLabel* summary_label() const { return summary_; }
  QPushButton* refresh_button() const { return refresh_btn_; }

 private:
  void build_ui();
  QWidget* build_board_tab();
  QWidget* build_questions_tab();
  QWidget* build_claims_tab();
  QWidget* build_feed_tab();

  void render_summary();
  void render_board();
  void render_questions();
  void render_selected_question(int row);
  void clear_option_buttons();
  void render_claims();
  void render_feed();
  void render_selected_feed_event(int row);
  void submit_answer(const std::string& option_key);
  void reload_questions_only();

  ApiClient* api_ = nullptr;
  AnswerHandler answer_handler_{};

  Report report_{};
  BoardReport board_report_{};
  QuestionsReport questions_report_{};
  FeedReport feed_report_{};
  bool claims_loaded_ = false;
  bool board_loaded_ = false;
  bool questions_loaded_ = false;
  bool feed_loaded_ = false;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;
  QLabel* summary_ = nullptr;
  QLabel* error_label_ = nullptr;
  QTabWidget* tabs_ = nullptr;

  // Tab 0: Board
  QComboBox* board_filter_ = nullptr;
  QLabel* board_summary_ = nullptr;
  QTableWidget* board_table_ = nullptr;

  // Tab 1: Waiting on Cross
  QCheckBox* show_answered_ = nullptr;
  QLabel* questions_summary_ = nullptr;
  QTableWidget* questions_table_ = nullptr;
  QLabel* question_title_ = nullptr;
  QPlainTextEdit* question_body_ = nullptr;
  QHBoxLayout* options_row_ = nullptr;
  QList<QPushButton*> option_buttons_{};
  QLineEdit* reply_edit_ = nullptr;
  QPushButton* send_reply_btn_ = nullptr;
  QLabel* answer_status_ = nullptr;
  std::string selected_question_id_;

  // Tab 2: Claims & GPU
  QTableWidget* gpu_table_ = nullptr;
  QTableWidget* claims_table_ = nullptr;

  // Tab 3: Raw Feed
  QLabel* feed_summary_ = nullptr;
  QTableWidget* feed_table_ = nullptr;
  QPlainTextEdit* feed_body_ = nullptr;
};

class BusScreen : public rp::dashboard::Screen {
 public:
  explicit BusScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;

 private:
  BusWidget* widget_ = nullptr;
  rp::dashboard::ScreenContext ctx_{};
};

}  // namespace rp::dashboard::bus
