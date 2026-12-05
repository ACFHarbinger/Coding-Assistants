#pragma once

// Ctrl+K Command Palette dialog for the native Rogue Play Dashboard (#250).

#include <QDialog>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QString>
#include <QStringList>

#include <functional>
#include <string>
#include <vector>

#include "dashboard/core/command_palette.hpp"

namespace rp::dashboard {

class CommandPaletteDialog : public QDialog {
  Q_OBJECT

 public:
  using ExecuteCallback = std::function<void(const PaletteEntry&)>;

  CommandPaletteDialog(std::vector<PaletteEntry> entries,
                       ExecuteCallback on_execute,
                       const std::string& theme_id = "velvet",
                       QWidget* parent = nullptr);

  void set_query(const QString& query);
  QString query() const;
  int result_count() const;
  QStringList result_labels() const;
  std::string selected_entry_id() const;
  void select_row(int row);
  bool execute_selected();
  bool execute_row(int row);

 protected:
  bool eventFilter(QObject* watched, QEvent* event) override;
  void showEvent(QShowEvent* event) override;

 private:
  void rebuild_results();
  void move_selection(int delta);
  void center_over_parent();

  std::vector<PaletteEntry> all_entries_;
  std::vector<RankedPaletteEntry> filtered_;
  ExecuteCallback on_execute_;
  std::string theme_id_;

  QLineEdit* search_edit_ = nullptr;
  QListWidget* list_ = nullptr;
  QLabel* empty_label_ = nullptr;
  QLabel* count_label_ = nullptr;
};

}  // namespace rp::dashboard
