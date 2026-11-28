// Qt 6 MetaPanel for the Review viewer (#224): overseer metadata editor ported
// from dashboard/src/components/MetaPanel.tsx. Chips with autocomplete for the
// list fields, tier select, note, local draft autosave (QSettings stands in
// for window.localStorage) and POST /media/meta with sync-status feedback.
#pragma once

#include "meta/meta_model.hpp"

#include <map>
#include <optional>
#include <string>

#include <QWidget>

class QComboBox;
class QHBoxLayout;
class QLabel;
class QLineEdit;
class QNetworkAccessManager;
class QNetworkReply;
class QPlainTextEdit;
class QPushButton;
class QVBoxLayout;

namespace rp::dashboard::review {

class MetaPanelWidget : public QWidget {
  Q_OBJECT

 public:
  MetaPanelWidget(QNetworkAccessManager* nam, QWidget* parent = nullptr);

  void set_base_url(const QString& base_url) { base_url_ = base_url; }
  void load(const std::string& root, const std::string& path, const std::optional<std::string>& worktree);
  void clear();

 signals:
  // Web onSaved: the owning screen refreshes badges/listings.
  void saved();
  void status_message(const QString& msg);

 private slots:
  void save();
  void discard_draft();

 private:
  void build_form();
  void rebuild_field(meta::MetaField field);
  void rebuild_chips(meta::MetaField field);
  void refresh_field_badges();
  void restore_or_build_form();
  void persist_draft();
  void get_json(const QString& path, std::function<void(const QString&)> on_ok,
                std::function<void(const QString&)> on_fail = {});
  void post_json(const QString& path, const std::string& body, std::function<void(const QString&)> on_ok,
                 std::function<void(const QString&)> on_fail = {});

  QNetworkAccessManager* nam_;
  QString base_url_ = QStringLiteral("http://127.0.0.1:8877");

  std::string root_, path_;
  std::optional<std::string> worktree_;
  meta::MetaView view_;
  meta::MetaForm form_;
  meta::Suggestions suggest_;
  bool restored_ = false;

  QWidget* form_host_ = nullptr;
  QVBoxLayout* form_layout_ = nullptr;
  QLabel* info_label_ = nullptr;
  QLabel* restored_label_ = nullptr;
  QPushButton* discard_button_ = nullptr;
  QLabel* status_label_ = nullptr;
  QLabel* error_label_ = nullptr;
  QPushButton* save_button_ = nullptr;

  struct FieldRow {
    QLabel* badge = nullptr;
    QPushButton* reset = nullptr;
    QLineEdit* input = nullptr;         // list fields: chip input
    QHBoxLayout* chips = nullptr;
    QWidget* chips_host = nullptr;
  };
  std::map<meta::MetaField, FieldRow> rows_;
  QLineEdit* series_edit_ = nullptr;
  QComboBox* tier_combo_ = nullptr;
  QPlainTextEdit* note_edit_ = nullptr;
};

}  // namespace rp::dashboard::review
