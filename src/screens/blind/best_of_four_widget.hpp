#pragma once

#include <QComboBox>
#include <QDoubleSpinBox>
#include <QGroupBox>
#include <QLabel>
#include <QLineEdit>
#include <QPixmap>
#include <QPushButton>
#include <QWidget>

#include <array>
#include <string>

#include "best_of_four_model.hpp"

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::blind {

class BestOfFourWidget : public QWidget {
  Q_OBJECT

 public:
  explicit BestOfFourWidget(QWidget* parent = nullptr);

  void set_api(ApiClient* api);
  void set_sheet(const FourSheet& sheet);
  void set_slot_image(int slot, const QPixmap& image);
  // Queue flow: the server picks the next unpicked sheet; the widget never sees recipes or scores.
  void set_next(const FourNext& next, const QString& note = QString());
  void trigger_next();
  void trigger_queue();
  QString progress_text() const;
  bool manual_form_hidden() const;
  void trigger_create();
  void trigger_pick(int selected_slot);
  QString sheet_id() const;
  QString status_text() const;
  int displayed_candidate_count() const;
  int last_selected_slot() const { return last_selected_slot_; }

 private:
  struct CandidateEditors {
    QLineEdit* run = nullptr;
    QLineEdit* file = nullptr;
    QLineEdit* recipe = nullptr;
    QLineEdit* seed = nullptr;
    QDoubleSpinBox* score = nullptr;
  };

  void build_ui();
  void fetch_next(const QString& note);
  void build_queue();
  void create_sheet();
  void submit_pick(int selected_slot);
  void load_images();
  void set_error(const QString& text);

  ApiClient* api_ = nullptr;
  FourSheet sheet_{};
  bool active_ = false;
  int last_selected_slot_ = -1;
  std::array<CandidateEditors, 4> editors_;
  std::array<QLabel*, 4> image_labels_ = {nullptr, nullptr, nullptr, nullptr};
  std::array<QPushButton*, 4> pick_buttons_ = {nullptr, nullptr, nullptr, nullptr};
  QLineEdit* reviewer_edit_ = nullptr;
  QLineEdit* set_id_edit_ = nullptr;
  QGroupBox* setup_box_ = nullptr;
  QPushButton* create_button_ = nullptr;
  QPushButton* reset_button_ = nullptr;
  QComboBox* reject_reason_box_ = nullptr;
  QPushButton* reject_button_ = nullptr;
  QLabel* status_label_ = nullptr;
  QLabel* progress_label_ = nullptr;
  QPushButton* next_button_ = nullptr;
  QPushButton* queue_button_ = nullptr;
  QPushButton* manual_button_ = nullptr;
};

}  // namespace rp::dashboard::blind
