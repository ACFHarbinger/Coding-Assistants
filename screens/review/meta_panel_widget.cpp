// Qt 6 MetaPanel for the Review viewer (#224). See meta_panel_widget.hpp.
#include "meta_panel_widget.hpp"

#include <QComboBox>
#include <QCompleter>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QSizePolicy>
#include <QNetworkAccessManager>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QSettings>
#include <QToolButton>
#include <QUrl>
#include <QVBoxLayout>

#include <functional>

namespace rp::dashboard::review {

namespace {

QString qstr(const std::string& s) { return QString::fromStdString(s); }
std::string stdstr(const QString& s) { return s.toStdString(); }

QStringList to_qstringlist(const std::vector<std::string>& values) {
  QStringList out;
  for (const std::string& value : values) out << qstr(value);
  return out;
}

std::vector<std::string> suggest_list(const meta::Suggestions& suggest, meta::MetaField field) {
  switch (field) {
    case meta::MetaField::Characters: return suggest.characters;
    case meta::MetaField::Concepts: return suggest.concepts;
    case meta::MetaField::Tags: return suggest.tags;
    case meta::MetaField::Labels: return suggest.labels;
    case meta::MetaField::Series: return suggest.series;
    case meta::MetaField::Tier:
    case meta::MetaField::Note: return {};
  }
  return {};
}

}  // namespace

MetaPanelWidget::MetaPanelWidget(QNetworkAccessManager* nam, QWidget* parent)
    : QWidget(parent), nam_(nam) {
  auto* layout = new QVBoxLayout(this);
  layout->setContentsMargins(4, 4, 4, 4);
  info_label_ = new QLabel(this);
  info_label_->setObjectName(QStringLiteral("mutedLabel"));
  info_label_->setWordWrap(true);
  info_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
  restored_label_ = new QLabel(this);
  restored_label_->setObjectName(QStringLiteral("mutedLabel"));
  restored_label_->setWordWrap(true);
  restored_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
  discard_button_ = new QPushButton(QStringLiteral("Discard edits"), this);
  restored_label_->setText(QStringLiteral("Unsaved edits restored. "));
  QHBoxLayout* restored_row = new QHBoxLayout();
  restored_row->addWidget(restored_label_, 1);
  restored_row->addWidget(discard_button_);
  form_host_ = new QWidget(this);
  form_layout_ = new QVBoxLayout(form_host_);
  form_layout_->setContentsMargins(0, 0, 0, 0);
  auto* save_row = new QHBoxLayout();
  save_button_ = new QPushButton(QStringLiteral("Save metadata"), this);
  status_label_ = new QLabel(this);
  status_label_->setObjectName(QStringLiteral("mutedLabel"));
  status_label_->setWordWrap(true);
  status_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
  error_label_ = new QLabel(this);
  error_label_->setWordWrap(true);
  error_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
  save_row->addWidget(save_button_);
  save_row->addWidget(status_label_, 1);
  save_row->addWidget(error_label_);
  layout->addWidget(info_label_);
  layout->addLayout(restored_row);
  layout->addWidget(form_host_);
  layout->addLayout(save_row);
  restored_label_->setVisible(false);
  discard_button_->setVisible(false);

  connect(save_button_, &QPushButton::clicked, this, &MetaPanelWidget::save);
  connect(discard_button_, &QPushButton::clicked, this, &MetaPanelWidget::discard_draft);
  setVisible(false);
}

void MetaPanelWidget::clear() {
  setVisible(false);
  root_.clear();
  path_.clear();
  worktree_.reset();
}

void MetaPanelWidget::load(const std::string& root, const std::string& path,
                           const std::optional<std::string>& worktree) {
  root_ = root;
  path_ = path;
  worktree_ = worktree;
  restored_ = false;
  status_label_->clear();
  error_label_->clear();
  setVisible(true);

  // Suggestions are cached app-wide in the web (module-level promise).
  static meta::Suggestions cached;
  static bool cached_loaded = false;
  if (!cached_loaded) {
    get_json(qstr(meta::meta_suggest_url()), [this](const QString& body) {
      parse_suggestions(stdstr(body), suggest_);
      cached = suggest_;
      cached_loaded = true;
    });
  } else {
    suggest_ = cached;
  }

  get_json(qstr(meta::meta_get_url(root_, path_, worktree_)),
           [this](const QString& body) {
             meta::MetaView loaded;
             if (!meta::parse_meta_view(stdstr(body), loaded)) {
               error_label_->setText(QStringLiteral("could not load metadata"));
               return;
             }
             view_ = loaded;
             restore_or_build_form();
           },
           [this](const QString& err) {
             error_label_->setText(QStringLiteral("could not load metadata: ") + err);
           });
}

void MetaPanelWidget::restore_or_build_form() {
  QSettings settings;
  const QString qkey = qstr(meta::draft_key(root_, path_, worktree_));
  if (settings.contains(qkey)) {
    meta::MetaForm draft;
    if (meta::form_from_draft_json(stdstr(settings.value(qkey).toString()), draft)) {
      form_ = std::move(draft);
      restored_ = true;
    } else {
      settings.remove(qkey);
      form_ = meta::form_from_view(view_);
    }
  } else {
    form_ = meta::form_from_view(view_);
  }
  build_form();
}

void MetaPanelWidget::build_form() {
  rows_.clear();
  series_edit_ = nullptr;
  tier_combo_ = nullptr;
  note_edit_ = nullptr;
  // Every form row is parented to form_host_ so the rebuild below reclaims it.
  const QList<QWidget*> stale = form_host_->findChildren<QWidget*>(QString(), Qt::FindDirectChildrenOnly);
  for (QWidget* widget : stale) widget->deleteLater();
  delete form_layout_;
  form_layout_ = new QVBoxLayout(form_host_);
  form_layout_->setContentsMargins(0, 0, 0, 0);

  const meta::MetaInfo& info = view_.info;
  QString info_text;
  if (!info.source.empty()) info_text += QStringLiteral("auto from %1 · ").arg(qstr(info.source));
  if (info.school_flag) info_text += QStringLiteral("⚠ school-uniform flag · ");
  for (const auto& warning : info.warnings) info_text += QStringLiteral("%1 · ").arg(qstr(warning));
  if (!info.caption.empty()) info_text += QStringLiteral("\n%1").arg(qstr(info.caption));
  if (!info.allowed_target_tiers.empty()) {
    QStringList tiers;
    for (const auto& tier : info.allowed_target_tiers) tiers << qstr(tier);
    info_text += QStringLiteral("\nUsable as an input for %1 targets%2")
                     .arg(tiers.join(QStringLiteral(", ")))
                     .arg(info.curated_id.has_value() ? QStringLiteral(" · curated %1").arg(qstr(*info.curated_id))
                                                      : QString());
  }
  info_label_->setText(info_text.trimmed());
  info_label_->setVisible(!info_text.trimmed().isEmpty());
  restored_label_->setVisible(restored_);
  discard_button_->setVisible(restored_);

  // List fields: characters, concepts, tags, labels.
  for (meta::MetaField field : {meta::MetaField::Characters, meta::MetaField::Concepts, meta::MetaField::Tags,
                                meta::MetaField::Labels}) {
    rebuild_field(field);
  }

  // Series: free text with autocomplete.
  {
    auto* badge = new QLabel(form_host_);
    auto* reset = new QPushButton(QStringLiteral("Reset"), form_host_);
    series_edit_ = new QLineEdit(qstr(form_.values.series), form_host_);
    auto* completer = new QCompleter(to_qstringlist(suggest_.series), series_edit_);
    completer->setCaseSensitivity(Qt::CaseInsensitive);
    series_edit_->setCompleter(completer);
    auto* row = new QHBoxLayout();
    row->addWidget(new QLabel(qstr(meta::field_label(meta::MetaField::Series)), form_host_));
    row->addWidget(badge);
    row->addWidget(reset);
    row->addWidget(series_edit_, 1);
    form_layout_->addLayout(row);
    rows_[meta::MetaField::Series] = {badge, reset, series_edit_, nullptr, nullptr};
    connect(series_edit_, &QLineEdit::textEdited, this, [this](const QString& text) {
      meta::set_text_field(form_, meta::MetaField::Series, stdstr(text));
      persist_draft();
      refresh_field_badges();
    });
    connect(reset, &QPushButton::clicked, this, [this] {
      meta::reset_field(form_, meta::MetaField::Series, view_.auto_values);
      series_edit_->setText(qstr(form_.values.series));
      persist_draft();
      refresh_field_badges();
    });
  }

  // Tier: fixed select.
  {
    auto* badge = new QLabel(form_host_);
    auto* reset = new QPushButton(QStringLiteral("Reset"), form_host_);
    tier_combo_ = new QComboBox(form_host_);
    tier_combo_->addItem(QStringLiteral("—"), QString());
    tier_combo_->addItem(QStringLiteral("T0 innocuous"), QStringLiteral("T0"));
    tier_combo_->addItem(QStringLiteral("T1 suggestive"), QStringLiteral("T1"));
    tier_combo_->addItem(QStringLiteral("T2 explicit"), QStringLiteral("T2"));
    const QString current = qstr(form_.values.tier);
    for (int i = 0; i < tier_combo_->count(); ++i) {
      if (tier_combo_->itemData(i).toString() == current) tier_combo_->setCurrentIndex(i);
    }
    auto* row = new QHBoxLayout();
    row->addWidget(new QLabel(qstr(meta::field_label(meta::MetaField::Tier)), form_host_));
    row->addWidget(badge);
    row->addWidget(reset);
    row->addWidget(tier_combo_);
    row->addStretch(1);
    form_layout_->addLayout(row);
    rows_[meta::MetaField::Tier] = {badge, reset, nullptr, nullptr, nullptr};
    connect(tier_combo_, &QComboBox::currentIndexChanged, this, [this](int index) {
      meta::set_text_field(form_, meta::MetaField::Tier, stdstr(tier_combo_->itemData(index).toString()));
      persist_draft();
      refresh_field_badges();
    });
    connect(reset, &QPushButton::clicked, this, [this] {
      meta::reset_field(form_, meta::MetaField::Tier, view_.auto_values);
      const QString current_tier = qstr(form_.values.tier);
      for (int i = 0; i < tier_combo_->count(); ++i) {
        if (tier_combo_->itemData(i).toString() == current_tier) tier_combo_->setCurrentIndex(i);
      }
      persist_draft();
      refresh_field_badges();
    });
  }

  // Note.
  {
    auto* badge = new QLabel(form_host_);
    auto* reset = new QPushButton(QStringLiteral("Reset"), form_host_);
    note_edit_ = new QPlainTextEdit(qstr(form_.values.note), form_host_);
    note_edit_->setMaximumHeight(56);
    auto* row = new QHBoxLayout();
    row->addWidget(new QLabel(qstr(meta::field_label(meta::MetaField::Note)), form_host_));
    row->addWidget(badge);
    row->addWidget(reset);
    row->addWidget(note_edit_, 1);
    form_layout_->addLayout(row);
    rows_[meta::MetaField::Note] = {badge, reset, nullptr, nullptr, nullptr};
    connect(note_edit_, &QPlainTextEdit::textChanged, this, [this] {
      meta::set_text_field(form_, meta::MetaField::Note, stdstr(note_edit_->toPlainText()));
      persist_draft();
      refresh_field_badges();
    });
    connect(reset, &QPushButton::clicked, this, [this] {
      meta::reset_field(form_, meta::MetaField::Note, view_.auto_values);
      note_edit_->setPlainText(qstr(form_.values.note));
      persist_draft();
      refresh_field_badges();
    });
  }

  refresh_field_badges();
}

void MetaPanelWidget::rebuild_field(meta::MetaField field) {
  FieldRow row;
  row.badge = new QLabel(form_host_);
  row.reset = new QPushButton(QStringLiteral("Reset"), form_host_);
  auto* head = new QHBoxLayout();
  head->addWidget(new QLabel(qstr(meta::field_label(field)), form_host_));
  head->addWidget(row.badge);
  head->addWidget(row.reset);
  head->addStretch(1);
  form_layout_->addLayout(head);

  row.chips_host = new QWidget(form_host_);
  row.chips = new QHBoxLayout(row.chips_host);
  row.chips->setContentsMargins(0, 0, 0, 0);
  row.input = new QLineEdit(form_host_);
  row.input->setPlaceholderText(QStringLiteral("type, Enter to add"));
  auto* completer = new QCompleter(to_qstringlist(suggest_list(suggest_, field)), row.input);
  completer->setCaseSensitivity(Qt::CaseInsensitive);
  row.input->setCompleter(completer);
  form_layout_->addWidget(row.chips_host);
  form_layout_->addWidget(row.input);
  rows_[field] = row;

  rebuild_chips(field);

  connect(row.input, &QLineEdit::returnPressed, this, [this, field] {
    if (meta::commit_pending(form_, field)) {
      rows_[field].input->clear();
      rebuild_chips(field);
      persist_draft();
      refresh_field_badges();
    }
  });
  connect(row.input, &QLineEdit::textEdited, this, [this, field](const QString& text) {
    meta::set_pending(form_, field, stdstr(text));
    persist_draft();
  });
  connect(row.reset, &QPushButton::clicked, this, [this, field] {
    meta::reset_field(form_, field, view_.auto_values);
    rows_[field].input->clear();
    rebuild_chips(field);
    persist_draft();
    refresh_field_badges();
  });
}

void MetaPanelWidget::rebuild_chips(meta::MetaField field) {
  FieldRow& row = rows_[field];
  if (!row.chips) return;
  while (QLayoutItem* item = row.chips->takeAt(0)) {
    delete item->widget();
    delete item;
  }
  for (const std::string& value : meta::list_value(form_.values, field)) {
    auto* chip = new QLabel(qstr(value), row.chips_host);
    chip->setStyleSheet(QStringLiteral("border: 1px solid #5a4f43; border-radius: 3px; padding: 1px 4px;"));
    auto* remove = new QToolButton(row.chips_host);
    remove->setText(QStringLiteral("×"));
    remove->setAutoRaise(true);
    remove->setAccessibleName(QStringLiteral("Remove %1").arg(qstr(value)));
    auto* box = new QHBoxLayout();
    box->setContentsMargins(2, 0, 2, 0);
    box->addWidget(chip);
    box->addWidget(remove);
    auto* host = new QWidget(row.chips_host);
    host->setLayout(box);
    row.chips->addWidget(host);
    connect(remove, &QToolButton::clicked, this, [this, field, value] {
      if (meta::remove_chip(form_, field, value)) {
        rebuild_chips(field);
        persist_draft();
        refresh_field_badges();
      }
    });
  }
  row.chips->addStretch(1);
}

void MetaPanelWidget::refresh_field_badges() {
  for (const auto& [field, row] : rows_) {
    const bool mine = meta::is_manual(form_, field);
    if (row.badge) {
      row.badge->setText(mine ? QStringLiteral("yours") : QStringLiteral("auto"));
      row.badge->setWordWrap(true);
      if (mine) {
        row.badge->setObjectName(QString());
        row.badge->setStyleSheet(QStringLiteral("color: #d8a657;"));
      } else {
        row.badge->setObjectName(QStringLiteral("mutedLabel"));
        row.badge->setStyleSheet(QString());
      }
      row.badge->style()->unpolish(row.badge);
      row.badge->style()->polish(row.badge);
    }
    if (row.reset) row.reset->setVisible(mine);
  }
}

void MetaPanelWidget::persist_draft() {
  QSettings settings;
  settings.setValue(qstr(meta::draft_key(root_, path_, worktree_)), qstr(meta::form_draft_json(form_)));
}

void MetaPanelWidget::save() {
  meta::flush_pending(form_);
  status_label_->clear();
  error_label_->clear();
  save_button_->setEnabled(false);
  post_json(QStringLiteral("/media/meta"), meta::meta_save_request_json(root_, path_, worktree_, form_),
            [this](const QString& body) {
              save_button_->setEnabled(true);
              QSettings settings;
              settings.remove(qstr(meta::draft_key(root_, path_, worktree_)));
              restored_ = false;
              restored_label_->setVisible(false);
              discard_button_->setVisible(false);
              if (meta::parse_meta_view(stdstr(body), view_)) {
                form_ = meta::form_from_view(view_);
                build_form();
                QString text = QStringLiteral("Saved");
                if (!view_.sync_status.empty())
                  text += QStringLiteral(" · ") + qstr(meta::sync_status_text(view_.sync_status));
                status_label_->setText(text);
              } else {
                status_label_->setText(QStringLiteral("Saved"));
              }
              emit saved();
              emit status_message(QStringLiteral("Metadata saved"));
            },
            [this](const QString& err) {
              save_button_->setEnabled(true);
              error_label_->setText(QStringLiteral("could not save metadata: ") + err);
            });
}

void MetaPanelWidget::discard_draft() {
  QSettings settings;
  settings.remove(qstr(meta::draft_key(root_, path_, worktree_)));
  restored_ = false;
  form_ = meta::form_from_view(view_);
  build_form();
}

void MetaPanelWidget::get_json(const QString& path, std::function<void(const QString&)> on_ok,
                               std::function<void(const QString&)> on_fail) {
  QNetworkRequest request{QUrl(base_url_ + path)};
  request.setHeader(QNetworkRequest::ContentTypeHeader, QStringLiteral("application/json"));
  QNetworkReply* reply = nam_->get(request);
  connect(reply, &QNetworkReply::finished, this, [this, reply, on_ok = std::move(on_ok),
                                                  on_fail = std::move(on_fail)] {
    const QByteArray body = reply->readAll();
    const bool ok = reply->error() == QNetworkReply::NoError;
    reply->deleteLater();
    if (ok) {
      on_ok(QString::fromUtf8(body));
    } else if (on_fail) {
      on_fail(reply->errorString());
    }
  });
}

void MetaPanelWidget::post_json(const QString& path, const std::string& body,
                                std::function<void(const QString&)> on_ok,
                                std::function<void(const QString&)> on_fail) {
  QNetworkRequest request{QUrl(base_url_ + path)};
  request.setHeader(QNetworkRequest::ContentTypeHeader, QStringLiteral("application/json"));
  QNetworkReply* reply = nam_->post(request, QByteArray::fromStdString(body));
  connect(reply, &QNetworkReply::finished, this, [this, reply, on_ok = std::move(on_ok),
                                                  on_fail = std::move(on_fail)] {
    const QByteArray body = reply->readAll();
    const bool ok = reply->error() == QNetworkReply::NoError;
    reply->deleteLater();
    if (ok) {
      on_ok(QString::fromUtf8(body));
    } else if (on_fail) {
      on_fail(reply->errorString());
    }
  });
}

}  // namespace rp::dashboard::review
