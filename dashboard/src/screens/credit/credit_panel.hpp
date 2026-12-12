#pragma once

#include <QWidget>

class QCheckBox;
class QComboBox;
class QLabel;
class QJsonObject;
class QLineEdit;
class QPlainTextEdit;
class QPushButton;
class QSpinBox;

namespace rp::dashboard {
class ApiClient;

class CreditPanel : public QWidget {
 public:
  explicit CreditPanel(ApiClient* api, QWidget* parent = nullptr);
  void refresh_balance();

 private:
  void submit();
  void update_actions();
  void show_balance(const QJsonObject& data);

  ApiClient* api_;
  QLabel* balance_;
  QPushButton* refresh_;
  QLineEdit* image_;
  QPlainTextEdit* brief_;
  QComboBox* provider_;
  QLineEdit* model_;
  QLineEdit* effort_;
  QSpinBox* tokens_;
  QCheckBox* paid_;
  QPushButton* submit_;
  QPlainTextEdit* result_;
  bool reading_balance_ = false;
  bool submitting_ = false;
};
}  // namespace rp::dashboard
