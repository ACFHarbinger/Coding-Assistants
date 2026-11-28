#include "dashboard/screens/atlas/shell/atlas_saved_views_panel.hpp"

#include <QApplication>
#include <QClipboard>
#include <QHBoxLayout>
#include <QInputDialog>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QPushButton>
#include <QVBoxLayout>

namespace rp::dashboard::atlas_shell {

AtlasSavedViewsDialog::AtlasSavedViewsDialog(ViewsSupplier supplier, SaveCallback on_save,
                                             OpenCallback on_open, RenameCallback on_rename,
                                             DeleteCallback on_delete,
                                             const QString& active_view_name, QWidget* parent)
    : QDialog(parent),
      supplier_(std::move(supplier)),
      on_save_(std::move(on_save)),
      on_open_(std::move(on_open)),
      on_rename_(std::move(on_rename)),
      on_delete_(std::move(on_delete)) {
  setWindowTitle(QStringLiteral("Atlas Saved Views"));
  setMinimumSize(500, 390);
  resize(540, 420);
  setStyleSheet(
      "QDialog { background: #18110e; color: #f2e6d6; }"
      "QLabel { color: #e4d3be; }"
      "QLineEdit { background: #261b15; color: #f6ede0; border: 1px solid #5c4232; "
      "border-radius: 6px; padding: 6px 10px; font-size: 13px; }"
      "QLineEdit:focus { border-color: #e5b254; }"
      "QListWidget { background: #201611; color: #f2e6d6; border: 1px solid #493426; "
      "border-radius: 8px; padding: 4px; }"
      "QListWidget::item { padding: 7px 10px; border-radius: 5px; }"
      "QListWidget::item:selected { background: #3c2a1d; color: #f6d37b; border: 1px solid #e5b254; }"
      "QPushButton { background: #302119; color: #f2e6d6; border: 1px solid #6b4d38; "
      "border-radius: 6px; padding: 6px 12px; font-weight: bold; font-size: 12px; }"
      "QPushButton:hover { border-color: #e5b254; color: #f6d37b; }"
      "QPushButton:disabled { color: #756254; border-color: #3a2a20; }");

  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(16, 14, 16, 14);
  root->setSpacing(10);

  auto* header = new QLabel(
      QStringLiteral("Save the current Map/Graph view (zoom, pan, layers, selection, Safe Share) "
                     "under a name. Stored in LayoutStore — never in the repo."),
      this);
  header->setWordWrap(true);
  header->setStyleSheet(QStringLiteral("color: #bca893; font-size: 12px;"));
  root->addWidget(header);

  auto* save_row = new QHBoxLayout();
  save_row->setSpacing(8);
  name_edit_ = new QLineEdit(this);
  name_edit_->setPlaceholderText(QStringLiteral("View name (e.g. Causeway Deep Dive)…"));
  name_edit_->setMaxLength(static_cast<int>(kMaxSavedViewNameLength));
  if (!active_view_name.isEmpty()) {
    name_edit_->setText(active_view_name);
  }
  save_btn_ = new QPushButton(QStringLiteral("Save Current"), this);
  save_btn_->setStyleSheet(
      "QPushButton { background: #e5b254; color: #110b09; border: none; border-radius: 6px; "
      "padding: 6px 14px; font-weight: bold; font-size: 12px; }"
      "QPushButton:hover { background: #f2c771; }");
  connect(save_btn_, &QPushButton::clicked, this, &AtlasSavedViewsDialog::handle_save);
  connect(name_edit_, &QLineEdit::returnPressed, this, &AtlasSavedViewsDialog::handle_save);
  save_row->addWidget(name_edit_, 1);
  save_row->addWidget(save_btn_);
  root->addLayout(save_row);

  list_widget_ = new QListWidget(this);
  list_widget_->setSelectionMode(QAbstractItemView::SingleSelection);
  connect(list_widget_, &QListWidget::currentItemChanged, this,
          [this](QListWidgetItem*, QListWidgetItem*) { update_button_states(); });
  connect(list_widget_, &QListWidget::itemDoubleClicked, this,
          [this](QListWidgetItem*) { handle_open(); });
  root->addWidget(list_widget_, 1);

  auto* actions = new QHBoxLayout();
  actions->setSpacing(8);
  open_btn_ = new QPushButton(QStringLiteral("Open"), this);
  open_btn_->setStyleSheet(
      "QPushButton { background: #e5b254; color: #110b09; border: none; border-radius: 6px; "
      "padding: 6px 14px; font-weight: bold; font-size: 12px; }"
      "QPushButton:hover { background: #f2c771; }"
      "QPushButton:disabled { background: #4a3926; color: #8c7866; }");
  copy_link_btn_ = new QPushButton(QStringLiteral("Copy Deep Link"), this);
  rename_btn_ = new QPushButton(QStringLiteral("Rename…"), this);
  delete_btn_ = new QPushButton(QStringLiteral("Delete"), this);
  auto* close_btn = new QPushButton(QStringLiteral("Close"), this);

  connect(open_btn_, &QPushButton::clicked, this, &AtlasSavedViewsDialog::handle_open);
  connect(copy_link_btn_, &QPushButton::clicked, this, &AtlasSavedViewsDialog::handle_copy_link);
  connect(rename_btn_, &QPushButton::clicked, this, &AtlasSavedViewsDialog::handle_rename);
  connect(delete_btn_, &QPushButton::clicked, this, &AtlasSavedViewsDialog::handle_delete);
  connect(close_btn, &QPushButton::clicked, this, &QDialog::accept);

  actions->addWidget(open_btn_);
  actions->addWidget(copy_link_btn_);
  actions->addWidget(rename_btn_);
  actions->addWidget(delete_btn_);
  actions->addStretch(1);
  actions->addWidget(close_btn);
  root->addLayout(actions);

  feedback_lbl_ = new QLabel(this);
  feedback_lbl_->setWordWrap(true);
  feedback_lbl_->setStyleSheet(QStringLiteral("color: #bca893; font-size: 11px;"));
  root->addWidget(feedback_lbl_);

  refresh_list(active_view_name);
}

void AtlasSavedViewsDialog::focus_save_input() {
  if (name_edit_) {
    name_edit_->setFocus();
    name_edit_->selectAll();
  }
}

void AtlasSavedViewsDialog::refresh_list(const QString& select_name) {
  list_widget_->clear();
  const auto views = supplier_ ? supplier_() : std::vector<SavedAtlasView>{};
  int select_row = -1;
  for (int i = 0; i < static_cast<int>(views.size()); ++i) {
    const auto& v = views[static_cast<std::size_t>(i)];
    const QString qname = QString::fromStdString(v.name);
    const QString summary = QString::fromStdString(format_saved_view_summary(v));
    auto* item = new QListWidgetItem(QStringLiteral("%1\n%2").arg(qname, summary), list_widget_);
    item->setData(Qt::UserRole, qname);
    item->setToolTip(QString::fromStdString(format_atlas_saved_view_uri(v.name)));
    if (!select_name.isEmpty() && qname.compare(select_name, Qt::CaseInsensitive) == 0) {
      select_row = i;
    }
  }
  if (views.empty()) {
    feedback_lbl_->setText(
        QStringLiteral("No saved views yet. Enter a name above and click Save Current."));
  } else if (select_row >= 0) {
    list_widget_->setCurrentRow(select_row);
  } else if (list_widget_->count() > 0) {
    list_widget_->setCurrentRow(0);
  }
  update_button_states();
}

QString AtlasSavedViewsDialog::selected_view_name() const {
  if (!list_widget_ || !list_widget_->currentItem()) return {};
  return list_widget_->currentItem()->data(Qt::UserRole).toString();
}

void AtlasSavedViewsDialog::update_button_states() {
  const bool has_sel = !selected_view_name().isEmpty();
  open_btn_->setEnabled(has_sel);
  copy_link_btn_->setEnabled(has_sel);
  rename_btn_->setEnabled(has_sel);
  delete_btn_->setEnabled(has_sel);
}

void AtlasSavedViewsDialog::handle_save() {
  if (!on_save_) return;
  const QString name = name_edit_->text().trimmed();
  QString err;
  if (!on_save_(name, &err)) {
    feedback_lbl_->setStyleSheet(QStringLiteral("color: #f08a7a; font-size: 11px;"));
    feedback_lbl_->setText(err.isEmpty() ? QStringLiteral("Could not save view.") : err);
    return;
  }
  feedback_lbl_->setStyleSheet(QStringLiteral("color: #6cd6a6; font-size: 11px;"));
  const QString uri = QString::fromStdString(format_atlas_saved_view_uri(name.toStdString()));
  feedback_lbl_->setText(QStringLiteral("Saved '%1' (%2)").arg(name, uri));
  refresh_list(name);
}

void AtlasSavedViewsDialog::handle_open() {
  const QString name = selected_view_name();
  if (name.isEmpty() || !on_open_) return;
  QString notice;
  if (on_open_(name, &notice)) {
    accept();
  } else if (!notice.isEmpty()) {
    feedback_lbl_->setStyleSheet(QStringLiteral("color: #f0b26a; font-size: 11px;"));
    feedback_lbl_->setText(notice);
  }
}

void AtlasSavedViewsDialog::handle_copy_link() {
  const QString name = selected_view_name();
  if (name.isEmpty()) return;
  const QString uri = QString::fromStdString(format_atlas_saved_view_uri(name.toStdString()));
  if (QClipboard* cb = QApplication::clipboard()) {
    cb->setText(uri);
  }
  feedback_lbl_->setStyleSheet(QStringLiteral("color: #6cd6a6; font-size: 11px;"));
  feedback_lbl_->setText(QStringLiteral("Copied deep link: %1").arg(uri));
}

void AtlasSavedViewsDialog::handle_rename() {
  const QString old_name = selected_view_name();
  if (old_name.isEmpty() || !on_rename_) return;
  bool ok = false;
  const QString next = QInputDialog::getText(
      this, QStringLiteral("Rename Saved View"),
      QStringLiteral("New name for '%1':").arg(old_name), QLineEdit::Normal, old_name, &ok);
  if (!ok) return;
  QString err;
  if (!on_rename_(old_name, next, &err)) {
    feedback_lbl_->setStyleSheet(QStringLiteral("color: #f08a7a; font-size: 11px;"));
    feedback_lbl_->setText(err.isEmpty() ? QStringLiteral("Rename failed.") : err);
    return;
  }
  const QString trimmed = next.trimmed();
  name_edit_->setText(trimmed);
  feedback_lbl_->setStyleSheet(QStringLiteral("color: #6cd6a6; font-size: 11px;"));
  feedback_lbl_->setText(QStringLiteral("Renamed '%1' → '%2'.").arg(old_name, trimmed));
  refresh_list(trimmed);
}

void AtlasSavedViewsDialog::handle_delete() {
  const QString name = selected_view_name();
  if (name.isEmpty() || !on_delete_) return;
  if (on_delete_(name)) {
    feedback_lbl_->setStyleSheet(QStringLiteral("color: #f0b26a; font-size: 11px;"));
    feedback_lbl_->setText(QStringLiteral("Deleted saved view '%1'.").arg(name));
    refresh_list();
  }
}

}  // namespace rp::dashboard::atlas_shell
