#pragma once

// F1 Keyboard Shortcut Help Overlay for the native Rogue Play Dashboard (#250).

#include <QDialog>
#include <QLabel>
#include <QLineEdit>
#include <QScrollArea>
#include <QString>
#include <QStringList>
#include <QVBoxLayout>

#include <string>
#include <vector>

#include "dashboard/core/command_palette.hpp"

namespace rp::dashboard {

class ShortcutHelpDialog : public QDialog {
  Q_OBJECT

 public:
  ShortcutHelpDialog(const std::string& active_screen_label,
                     std::vector<ShortcutGroup> groups,
                     const std::string& theme_id = "velvet",
                     QWidget* parent = nullptr);

  void set_filter(const QString& query);
  QString filter() const;
  int visible_group_count() const;
  int visible_shortcut_count() const;
  QStringList visible_group_titles() const;
  QStringList rendered_keys() const;

 protected:
  bool eventFilter(QObject* watched, QEvent* event) override;
  void keyPressEvent(QKeyEvent* event) override;
  void showEvent(QShowEvent* event) override;

 private:
  void rebuild_body();
  void center_over_parent();
  void handle_escape();

  std::string active_screen_label_;
  std::vector<ShortcutGroup> all_groups_;
  std::vector<ShortcutGroup> visible_groups_;
  std::string theme_id_;

  QLineEdit* filter_edit_ = nullptr;
  QScrollArea* scroll_ = nullptr;
  QWidget* body_host_ = nullptr;
  QVBoxLayout* body_layout_ = nullptr;
  QLabel* count_label_ = nullptr;
};

}  // namespace rp::dashboard
