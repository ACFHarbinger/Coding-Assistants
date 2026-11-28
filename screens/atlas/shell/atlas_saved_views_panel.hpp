#pragma once

// Compact Saved Views manager dialog for the native Lore Atlas (#295).
// Allows saving the current Atlas view under a name, opening a saved view,
// copying its `#/atlas?view=<name>` deep link, renaming, and deleting.

#include <QDialog>
#include <QString>

#include <functional>
#include <vector>

#include "dashboard/screens/atlas/shell/atlas_saved_views.hpp"

class QLabel;
class QLineEdit;
class QListWidget;
class QPushButton;

namespace rp::dashboard::atlas_shell {

class AtlasSavedViewsDialog : public QDialog {
  Q_OBJECT

 public:
  using SaveCallback = std::function<bool(const QString& name, QString* error_out)>;
  using OpenCallback = std::function<bool(const QString& name, QString* notice_out)>;
  using RenameCallback =
      std::function<bool(const QString& old_name, const QString& new_name, QString* error_out)>;
  using DeleteCallback = std::function<bool(const QString& name)>;
  using ViewsSupplier = std::function<std::vector<SavedAtlasView>()>;

  explicit AtlasSavedViewsDialog(ViewsSupplier supplier, SaveCallback on_save, OpenCallback on_open,
                                 RenameCallback on_rename, DeleteCallback on_delete,
                                 const QString& active_view_name = {}, QWidget* parent = nullptr);

  void refresh_list(const QString& select_name = {});
  void focus_save_input();

 private:
  QString selected_view_name() const;
  void update_button_states();
  void handle_save();
  void handle_open();
  void handle_copy_link();
  void handle_rename();
  void handle_delete();

  ViewsSupplier supplier_;
  SaveCallback on_save_;
  OpenCallback on_open_;
  RenameCallback on_rename_;
  DeleteCallback on_delete_;

  QLineEdit* name_edit_ = nullptr;
  QPushButton* save_btn_ = nullptr;
  QListWidget* list_widget_ = nullptr;
  QPushButton* open_btn_ = nullptr;
  QPushButton* copy_link_btn_ = nullptr;
  QPushButton* rename_btn_ = nullptr;
  QPushButton* delete_btn_ = nullptr;
  QLabel* feedback_lbl_ = nullptr;
};

}  // namespace rp::dashboard::atlas_shell
