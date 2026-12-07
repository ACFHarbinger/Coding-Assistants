#include "tasks_screen.hpp"

#include <QButtonGroup>
#include <QCheckBox>
#include <QDialog>
#include <QKeyEvent>
#include <QLabel>
#include <QMouseEvent>
#include <QPixmap>
#include <QRegularExpression>
#include <QScreen>
#include <QVBoxLayout>
#include <QClipboard>
#include <QFrame>
#include <QGroupBox>
#include <QGuiApplication>
#include <QHBoxLayout>
#include <QKeySequence>
#include <QLineEdit>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPlainTextEdit>
#include <QRadioButton>
#include <QSet>
#include <QShortcut>
#include <QTextBrowser>
#include <QTimer>
#include <QUrl>

#include <algorithm>
#include <set>

#include "json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::tasks {

namespace {

#if RP_TASKS_HAS_SCREEN_IFACE
rp::dashboard::NavigationRequest parse_local_nav_uri(const std::string& raw) {
  rp::dashboard::NavigationRequest req;
  std::string s = raw;
  if (s.rfind("#/", 0) == 0) s.erase(0, 2);
  else if (!s.empty() && s[0] == '/') s.erase(0, 1);
  const size_t qpos = s.find('?');
  req.screen_id = (qpos == std::string::npos) ? s : s.substr(0, qpos);
  if (qpos != std::string::npos) {
    const std::string qs = s.substr(qpos + 1);
    size_t start = 0;
    while (start <= qs.size()) {
      size_t amp = qs.find('&', start);
      const std::string part =
          (amp == std::string::npos) ? qs.substr(start) : qs.substr(start, amp - start);
      if (!part.empty()) {
        size_t eq = part.find('=');
        if (eq == std::string::npos) {
          req.params[part] = "";
        } else {
          req.params[part.substr(0, eq)] = part.substr(eq + 1);
        }
      }
      if (amp == std::string::npos) break;
      start = amp + 1;
    }
  }
  return req;
}
#endif

QNetworkRequest make_request(const QString& base_url,
                             const QString& path,
                             const QString& auth_header,
                             bool json_body = false) {
  QString base = base_url;
  while (base.endsWith('/')) base.chop(1);
  const QString clean = path.startsWith('/') ? path : ("/" + path);
  QNetworkRequest req(QUrl(base + clean));
  req.setAttribute(QNetworkRequest::RedirectPolicyAttribute,
                   QNetworkRequest::ManualRedirectPolicy);
  req.setRawHeader("Cache-Control", "no-store");
  if (json_body) {
    req.setHeader(QNetworkRequest::ContentTypeHeader, "application/json");
  }
  if (!auth_header.isEmpty()) {
    req.setRawHeader("Authorization", auth_header.toUtf8());
  }
  return req;
}

// Embedded images: a markdown line that is only ``![label](path)`` renders as an image card
// instead of inside the note text. Double-click opens it full screen; double-click or Esc closes.
struct NotePart {
  bool image = false;
  QString text;   // markdown, or the image path
  QString label;  // image alt text
};

std::vector<NotePart> split_note_images(const QString& markdown) {
  static const QRegularExpression img_line(R"(^\s*!\[([^\]]*)\]\(([^)\s]+)\)\s*$)");
  std::vector<NotePart> parts;
  QStringList text;
  auto flush = [&] {
    const QString joined = text.join('\n');
    if (!joined.trimmed().isEmpty()) parts.push_back({false, joined, {}});
    text.clear();
  };
  for (const QString& line : markdown.split('\n')) {
    const auto m = img_line.match(line);
    if (m.hasMatch()) {
      flush();
      QString path = m.captured(2);
      if (path.startsWith("file://")) path = QUrl(path).toLocalFile();
      parts.push_back({true, path, m.captured(1)});
    } else {
      text << line;
    }
  }
  flush();
  return parts;
}

class FullscreenImage : public QLabel {
 public:
  explicit FullscreenImage(const QPixmap& pm) {
    setAttribute(Qt::WA_DeleteOnClose);
    setWindowFlag(Qt::Window);
    setAlignment(Qt::AlignCenter);
    setStyleSheet("background: black;");
    const QSize screen = QGuiApplication::primaryScreen() ? QGuiApplication::primaryScreen()->size() : pm.size();
    setPixmap(pm.scaled(screen, Qt::KeepAspectRatio, Qt::SmoothTransformation));
  }

 protected:
  void mouseDoubleClickEvent(QMouseEvent*) override { close(); }
  void keyPressEvent(QKeyEvent* e) override {
    if (e->key() == Qt::Key_Escape) close();
    else QLabel::keyPressEvent(e);
  }
};

class NoteImage : public QLabel {
 public:
  NoteImage(const QString& path, const QString& label, QWidget* parent) : QLabel(parent), full_(path) {
    if (full_.isNull()) {
      setText(QStringLiteral("Missing image: %1").arg(label.isEmpty() ? path : label));
      setObjectName("mutedLabel");
      return;
    }
    const int w = std::min(full_.width(), 760);
    setPixmap(full_.scaledToWidth(w, Qt::SmoothTransformation));
    setToolTip(QStringLiteral("%1 (double-click for full screen)").arg(label));
    setCursor(Qt::PointingHandCursor);
  }

 protected:
  void mouseDoubleClickEvent(QMouseEvent*) override {
    if (full_.isNull()) return;
    auto* view = new FullscreenImage(full_);
    view->showFullScreen();
  }

 private:
  QPixmap full_;
};

QString extract_reply_error(QNetworkReply* reply, const QByteArray& body) {
  json_lite::Value v;
  if (!body.isEmpty() && json_lite::parse(std::string_view(body.constData(), body.size()), v) &&
      v.is_object()) {
    const std::string err = v.string_or("error");
    if (!err.empty()) return QString::fromStdString(err);
  }
  const int status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
  if (status > 0) {
    return QString("HTTP %1: %2").arg(status).arg(reply->errorString());
  }
  return reply->errorString();
}

}  // namespace

// ===========================================================================
// NoteReaderWidget
// ===========================================================================

NoteReaderWidget::NoteReaderWidget(const Task& task,
                                   QString base_url,
                                   QString auth_header,
                                   QNetworkAccessManager* nam,
                                   QWidget* parent)
    : QWidget(parent),
      task_(task),
      base_url_(std::move(base_url)),
      auth_header_(std::move(auth_header)),
      nam_(nam) {
  if (task_.answers.has_value()) {
    values_ = task_.answers->values;
    if (task_.answers->submitted_at.has_value()) {
      status_text_ = QString("Submitted %1").arg(QString::fromStdString(*task_.answers->submitted_at));
    } else if (task_.answers->saved_at.has_value()) {
      status_text_ = QString("Saved %1").arg(QString::fromStdString(*task_.answers->saved_at));
    }
  }

  autosave_timer_ = new QTimer(this);
  autosave_timer_->setSingleShot(true);
  autosave_timer_->setInterval(700);
  connect(autosave_timer_, &QTimer::timeout, this, [this]() { save_answers(false); });

  auto* outer = new QVBoxLayout(this);
  outer->setContentsMargins(8, 8, 8, 8);
  outer->setSpacing(8);

  content_layout_ = new QVBoxLayout();
  content_layout_->setSpacing(8);
  outer->addLayout(content_layout_);

  // Footer controls.
  auto* footer = new QHBoxLayout();
  footer->setSpacing(8);
  progress_badge_ = new QLabel(this);
  missing_label_ = new QLabel(this);
  missing_label_->setStyleSheet("color: #f39c12;");
  status_label_ = new QLabel(status_text_, this);
  status_label_->setObjectName("mutedLabel");
  copy_btn_ = new QPushButton("Copy answers", this);
  edit_btn_ = new QPushButton("Edit answers", this);
  submit_btn_ = new QPushButton("Submit answers", this);

  footer->addWidget(progress_badge_);
  footer->addWidget(missing_label_);
  footer->addWidget(status_label_);
  footer->addStretch(1);
  footer->addWidget(copy_btn_);
  footer->addWidget(edit_btn_);
  footer->addWidget(submit_btn_);
  outer->addLayout(footer);

  error_label_ = new QLabel(this);
  error_label_->setStyleSheet("color: #eb3b5a;");
  error_label_->setWordWrap(true);
  error_label_->hide();
  outer->addWidget(error_label_);

  connect(copy_btn_, &QPushButton::clicked, this, [this]() {
    if (!task_.doc.has_value()) return;
    const std::string text = format_answers_summary(*task_.doc, values_);
    if (QClipboard* cb = QGuiApplication::clipboard()) {
      cb->setText(QString::fromStdString(text));
      status_label_->setText("Copied answers");
    }
  });
  connect(edit_btn_, &QPushButton::clicked, this, [this]() {
    editing_ = true;
    rebuild();
  });
  connect(submit_btn_, &QPushButton::clicked, this, &NoteReaderWidget::submit_now);

  rebuild();
}

bool NoteReaderWidget::is_submitted_locked() const {
  return task_.answers.has_value() && task_.answers->submitted_at.has_value() && !editing_;
}

void NoteReaderWidget::set_answer_value(const std::string& qid, std::optional<AnswerValue> value) {
  if (value.has_value()) {
    values_[qid] = std::move(*value);
  } else {
    values_.erase(qid);
  }
  update_footer();
  schedule_autosave();
}

void NoteReaderWidget::submit_now() {
  autosave_timer_->stop();
  save_answers(true);
}

void NoteReaderWidget::schedule_autosave() {
  if (!nam_) return;
  autosave_timer_->start();
}

void NoteReaderWidget::save_answers(bool submit) {
  if (!task_.doc.has_value() || !nam_) return;
  if (submit) {
    const auto missing = missing_required_ids(*task_.doc, values_);
    if (!missing.empty()) {
      error_label_->setText("Answer the required questions first.");
      error_label_->show();
      return;
    }
  }
  error_label_->hide();
  const std::string body = build_answers_payload(*task_.doc, values_, submit);
  const QString path = QString("/tasks/%1/answers").arg(QString::fromStdString(task_.id));
  QNetworkRequest req = make_request(base_url_, path, auth_header_, true);
  QNetworkReply* reply = nam_->put(req, QByteArray::fromStdString(body));
  connect(reply, &QNetworkReply::finished, this, [this, reply, submit]() {
    const QByteArray raw = reply->readAll();
    const int status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (reply->error() == QNetworkReply::NoError && status >= 200 && status < 300) {
      Task updated;
      if (parse_task_json(std::string_view(raw.constData(), raw.size()), updated)) {
        task_ = std::move(updated);
      }
      if (submit) {
        editing_ = false;
        const QString stamp =
            (task_.answers && task_.answers->submitted_at)
                ? QString::fromStdString(*task_.answers->submitted_at)
                : "";
        status_text_ = QString("Submitted %1").arg(stamp).trimmed();
        status_label_->setText(status_text_);
        rebuild();
        emit answers_submitted(QString::fromStdString(task_.id));
      } else {
        const QString stamp =
            (task_.answers && task_.answers->saved_at)
                ? QString::fromStdString(*task_.answers->saved_at)
                : "";
        status_text_ = QString("Saved %1").arg(stamp).trimmed();
        status_label_->setText(status_text_);
      }
      emit status_changed(status_text_);
    } else {
      error_label_->setText(extract_reply_error(reply, raw));
      error_label_->show();
    }
    reply->deleteLater();
  });
}

void NoteReaderWidget::rebuild() {
  while (QLayoutItem* item = content_layout_->takeAt(0)) {
    if (QWidget* w = item->widget()) w->deleteLater();
    delete item;
  }

  if (!task_.doc.has_value()) {
    update_footer();
    return;
  }

  const NoteDoc& doc = *task_.doc;
  std::map<std::string, const NoteQuestion*> by_id;
  for (const auto& q : doc.questions) {
    by_id[q.id] = &q;
  }
  const bool locked = is_submitted_locked();

  auto add_question_card = [&](const NoteQuestion& q) {
    auto* box = new QGroupBox(QString::fromStdString(q.prompt), this);
    box->setProperty("question_id", QString::fromStdString(q.id));
    box->setEnabled(!locked);
    auto* ql = new QVBoxLayout(box);
    ql->setSpacing(6);

    const QString meta = QString("%1%2")
                             .arg(QString::fromStdString(question_kind_label(q.type)))
                             .arg(q.required ? " · Required" : " · Optional");
    auto* meta_lbl = new QLabel(meta, box);
    meta_lbl->setObjectName("mutedLabel");
    ql->addWidget(meta_lbl);

    if (!q.hint.empty()) {
      auto* hint_lbl = new QLabel(QString::fromStdString(q.hint), box);
      hint_lbl->setWordWrap(true);
      hint_lbl->setObjectName("mutedLabel");
      ql->addWidget(hint_lbl);
    }

    auto existing_it = values_.find(q.id);
    const AnswerValue* existing = (existing_it != values_.end()) ? &existing_it->second : nullptr;
    const std::string qid = q.id;

    switch (q.type) {
      case QuestionType::Single: {
        auto* grp = new QButtonGroup(box);
        QPlainTextEdit* other_edit = nullptr;
        if (q.allow_other) {
          other_edit = new QPlainTextEdit(box);
          other_edit->setPlaceholderText("Write your own answer");
          other_edit->setMaximumHeight(64);
        }
        for (const auto& opt : q.options) {
          auto* rb = new QRadioButton(QString::fromStdString(opt), box);
          grp->addButton(rb);
          if (existing && existing->single_choice == opt) rb->setChecked(true);
          ql->addWidget(rb);
          connect(rb, &QRadioButton::toggled, this, [this, qid, opt, other_edit](bool checked) {
            if (!checked) return;
            if (other_edit) other_edit->setVisible(false);
            set_answer_value(qid, AnswerValue::make_single(opt, ""));
          });
        }
        if (q.allow_other) {
          auto* other_rb = new QRadioButton(QString::fromStdString(q.other_label), box);
          grp->addButton(other_rb);
          const bool other_sel = existing && existing->single_choice == kOtherChoice;
          other_rb->setChecked(other_sel);
          ql->addWidget(other_rb);

          if (other_sel) other_edit->setPlainText(QString::fromStdString(existing->other_text));
          other_edit->setVisible(other_sel);
          ql->addWidget(other_edit);

          connect(other_rb, &QRadioButton::toggled, this, [this, qid, other_edit](bool checked) {
            other_edit->setVisible(checked);
            if (checked) {
              set_answer_value(qid,
                               AnswerValue::make_single(kOtherChoice,
                                                        other_edit->toPlainText().toStdString()));
            }
          });
          connect(other_edit, &QPlainTextEdit::textChanged, this, [this, qid, other_rb, other_edit]() {
            if (other_rb->isChecked()) {
              set_answer_value(qid,
                               AnswerValue::make_single(kOtherChoice,
                                                        other_edit->toPlainText().toStdString()));
            }
          });
        }
        break;
      }

      case QuestionType::Multi: {
        auto* checks = new std::vector<std::pair<std::string, QCheckBox*>>();
        QPlainTextEdit* other_edit = nullptr;
        for (const auto& opt : q.options) {
          auto* cb = new QCheckBox(QString::fromStdString(opt), box);
          if (existing &&
              std::find(existing->choices.begin(), existing->choices.end(), opt) !=
                  existing->choices.end()) {
            cb->setChecked(true);
          }
          ql->addWidget(cb);
          checks->emplace_back(opt, cb);
        }
        if (q.allow_other) {
          other_edit = new QPlainTextEdit(box);
          other_edit->setPlaceholderText(
              QString::fromStdString(q.other_label + " (optional)"));
          other_edit->setMaximumHeight(64);
          if (existing) other_edit->setPlainText(QString::fromStdString(existing->other_text));
          ql->addWidget(other_edit);
        }

        auto sync_multi = [this, qid, checks, other_edit]() {
          std::vector<std::string> selected;
          for (const auto& kv : *checks) {
            if (kv.second->isChecked()) selected.push_back(kv.first);
          }
          const std::string other = other_edit ? other_edit->toPlainText().toStdString() : "";
          if (selected.empty() && other.empty()) {
            set_answer_value(qid, std::nullopt);
          } else {
            set_answer_value(qid, AnswerValue::make_multi(std::move(selected), other));
          }
        };

        for (const auto& kv : *checks) {
          connect(kv.second, &QCheckBox::toggled, this, [sync_multi](bool) { sync_multi(); });
        }
        if (other_edit) {
          connect(other_edit, &QPlainTextEdit::textChanged, this, sync_multi);
        }
        connect(box, &QObject::destroyed, this, [checks]() { delete checks; });
        break;
      }

      case QuestionType::Text: {
        auto* edit = new QPlainTextEdit(box);
        edit->setPlaceholderText("Write your answer");
        edit->setMaximumHeight(110);
        if (existing) edit->setPlainText(QString::fromStdString(existing->text));
        ql->addWidget(edit);
        connect(edit, &QPlainTextEdit::textChanged, this, [this, qid, edit]() {
          const std::string txt = edit->toPlainText().toStdString();
          if (txt.empty()) set_answer_value(qid, std::nullopt);
          else set_answer_value(qid, AnswerValue::make_text(txt, false));
        });
        break;
      }

      case QuestionType::Short: {
        auto* edit = new QLineEdit(box);
        edit->setPlaceholderText("One-line answer");
        if (existing) edit->setText(QString::fromStdString(existing->text));
        ql->addWidget(edit);
        connect(edit, &QLineEdit::textChanged, this, [this, qid](const QString& text) {
          const std::string txt = text.toStdString();
          if (txt.empty()) set_answer_value(qid, std::nullopt);
          else set_answer_value(qid, AnswerValue::make_text(txt, true));
        });
        break;
      }

      case QuestionType::Scale: {
        auto* row = new QHBoxLayout();
        if (!q.low_label.empty()) {
          auto* lo = new QLabel(QString::fromStdString(q.low_label), box);
          lo->setObjectName("mutedLabel");
          row->addWidget(lo);
        }
        auto* grp = new QButtonGroup(box);
        for (int n = q.min_value; n <= q.max_value; ++n) {
          auto* rb = new QRadioButton(QString::number(n), box);
          grp->addButton(rb, n);
          if (existing && existing->scale_value == n) rb->setChecked(true);
          row->addWidget(rb);
          connect(rb, &QRadioButton::toggled, this, [this, qid, n](bool checked) {
            if (checked) set_answer_value(qid, AnswerValue::make_scale(n));
          });
        }
        if (!q.high_label.empty()) {
          auto* hi = new QLabel(QString::fromStdString(q.high_label), box);
          hi->setObjectName("mutedLabel");
          row->addWidget(hi);
        }
        row->addStretch(1);
        ql->addLayout(row);
        break;
      }

      case QuestionType::YesNo: {
        auto* row = new QHBoxLayout();
        auto* grp = new QButtonGroup(box);
        auto* yes_rb = new QRadioButton("Yes", box);
        auto* no_rb = new QRadioButton("No", box);
        grp->addButton(yes_rb);
        grp->addButton(no_rb);
        if (existing && existing->text == "yes") yes_rb->setChecked(true);
        if (existing && existing->text == "no") no_rb->setChecked(true);
        row->addWidget(yes_rb);
        row->addWidget(no_rb);
        row->addStretch(1);
        ql->addLayout(row);
        connect(yes_rb, &QRadioButton::toggled, this, [this, qid](bool checked) {
          if (checked) set_answer_value(qid, AnswerValue::make_yesno("yes"));
        });
        connect(no_rb, &QRadioButton::toggled, this, [this, qid](bool checked) {
          if (checked) set_answer_value(qid, AnswerValue::make_yesno("no"));
        });
        break;
      }
    }

    if (!locked) {
      auto* clear_btn = new QPushButton("Clear", box);
      clear_btn->setMaximumWidth(80);
      connect(clear_btn, &QPushButton::clicked, this, [this, qid]() {
        set_answer_value(qid, std::nullopt);
        rebuild();
      });
      ql->addWidget(clear_btn, 0, Qt::AlignLeft);
    }

    content_layout_->addWidget(box);
  };

  const auto segments = split_note_markdown(doc.markdown);
  std::set<std::string> rendered_ids;

  for (const auto& seg : segments) {
    if (seg.kind == NoteSegment::Kind::Markdown) {
      for (const auto& part : split_note_images(QString::fromStdString(seg.markdown))) {
        if (part.image) {
          content_layout_->addWidget(new NoteImage(part.text, part.label, this));
          if (!part.label.isEmpty()) {
            auto* cap = new QLabel(part.label, this);
            cap->setObjectName("mutedLabel");
            content_layout_->addWidget(cap);
          }
          continue;
        }
        auto* md = new QTextBrowser(this);
        md->setOpenExternalLinks(false);
        md->setReadOnly(true);
        md->setFrameShape(QFrame::NoFrame);
        md->setStyleSheet("background: transparent; border: none;");
        md->document()->setDocumentMargin(4);
        md->setMarkdown(part.text);
        md->document()->setTextWidth(640);
        const int ideal_h = static_cast<int>(md->document()->size().height()) + 16;
        md->setFixedHeight(std::clamp(ideal_h, 44, 240));
        md->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
        content_layout_->addWidget(md);
      }
    } else {
      for (const auto& qid : seg.question_ids) {
        if (auto it = by_id.find(qid); it != by_id.end()) {
          add_question_card(*it->second);
          rendered_ids.insert(qid);
        }
      }
    }
  }

  // Fallback: render any questions present in doc.questions not already inline.
  for (const auto& q : doc.questions) {
    if (rendered_ids.find(q.id) == rendered_ids.end()) {
      add_question_card(q);
    }
  }

  update_footer();
}

void NoteReaderWidget::update_footer() {
  if (!task_.doc.has_value() || task_.doc->questions.empty()) {
    progress_badge_->setText("Note only (0 questions)");
    missing_label_->hide();
    copy_btn_->hide();
    submit_btn_->hide();
    edit_btn_->hide();
    return;
  }
  const int answered = count_answered(*task_.doc, values_);
  const int total = static_cast<int>(task_.doc->questions.size());
  const auto missing = missing_required_ids(*task_.doc, values_);

  progress_badge_->setText(QString("%1 of %2 answered").arg(answered).arg(total));
  if (!missing.empty()) {
    missing_label_->setText(QString("%1 required left").arg(missing.size()));
    missing_label_->show();
  } else {
    missing_label_->hide();
  }

  const bool locked = is_submitted_locked();
  copy_btn_->show();
  edit_btn_->setVisible(locked);
  submit_btn_->setVisible(!locked);
  submit_btn_->setEnabled(missing.empty());
}

// ===========================================================================
// TasksWidget
// ===========================================================================

TasksWidget::TasksWidget(QWidget* parent) : QWidget(parent) {
  build_ui();
  rebuild_cards();
}

void TasksWidget::build_ui() {
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(10, 10, 10, 10);
  root->setSpacing(8);

  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  root->addWidget(status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });

  auto* header = new QHBoxLayout();
  auto* title = new QLabel("<b>Tasks</b>", this);
  summary_badge_ = new QLabel("0 pending · 0 open · 0 unread", this);
  summary_badge_->setObjectName("mutedLabel");
  reload_btn_ = new QPushButton("Reload", this);
  reload_btn_->setToolTip("Reload tasks (F5)");
  mark_all_read_btn_ = new QPushButton("Mark all read", this);
  mark_all_read_btn_->hide();

  header->addWidget(title);
  header->addWidget(summary_badge_);
  header->addStretch(1);
  header->addWidget(mark_all_read_btn_);
  header->addWidget(reload_btn_);
  root->addLayout(header);

  auto* subtitle = new QLabel(
      "Agents file these when they need your decision or review. Expand note tasks to answer "
      "inline ask blocks and submit directly.",
      this);
  subtitle->setWordWrap(true);
  subtitle->setObjectName("mutedLabel");
  root->addWidget(subtitle);

  auto* filter_row = new QHBoxLayout();
  status_filter_combo_ = new QComboBox(this);
  status_filter_combo_->addItem("All statuses", "all");
  status_filter_combo_->addItem("Pending", "pending");
  status_filter_combo_->addItem("In progress", "in_progress");
  status_filter_combo_->addItem("Done", "done");
  status_filter_combo_->addItem("Rejected", "rejected");
  unread_only_check_ = new QCheckBox("Unread only", this);
  search_edit_ = new QLineEdit(this);
  search_edit_->setClearButtonEnabled(true);
  search_edit_->setPlaceholderText("Filter tasks by title, agent, or location…");
  sort_combo_ = new QComboBox(this);
  sort_combo_->addItem("Newest first", "newest");
  sort_combo_->addItem("Oldest first", "oldest");
  sort_combo_->addItem("Title (A–Z)", "title_asc");
  filter_row->addWidget(new QLabel("Status:", this));
  filter_row->addWidget(status_filter_combo_);
  filter_row->addWidget(unread_only_check_);
  filter_row->addWidget(search_edit_, 1);
  filter_row->addWidget(new QLabel("Sort:", this));
  filter_row->addWidget(sort_combo_);
  root->addLayout(filter_row);

  auto* filter_meta_row = new QHBoxLayout();
  filter_count_label_ = new QLabel("Showing 0 of 0 tasks", this);
  filter_count_label_->setObjectName("mutedLabel");
  reset_filters_btn_ = new QPushButton("Reset filters", this);
  reset_filters_btn_->hide();
  filter_meta_row->addWidget(filter_count_label_);
  filter_meta_row->addWidget(reset_filters_btn_);
  filter_meta_row->addStretch(1);
  root->addLayout(filter_meta_row);

  restoring_layout_ = true;
  {
    using rp::dashboard::common::LayoutStore;
    const QString saved_st = LayoutStore::load_filter_string("tasks", "status", "all");
    if (int idx = status_filter_combo_->findData(saved_st); idx >= 0) {
      status_filter_combo_->setCurrentIndex(idx);
    }
    unread_only_check_->setChecked(LayoutStore::load_filter_bool("tasks", "unread_only", false));
    search_edit_->setText(LayoutStore::load_filter_string("tasks", "search", ""));
    const QString saved_sort = LayoutStore::load_sort_string("tasks", "order", "newest");
    if (int idx = sort_combo_->findData(saved_sort); idx >= 0) {
      sort_combo_->setCurrentIndex(idx);
    }
  }
  restoring_layout_ = false;

  error_label_ = new QLabel(this);
  error_label_->setStyleSheet("color: #eb3b5a;");
  error_label_->setWordWrap(true);
  error_label_->hide();
  root->addWidget(error_label_);

  scroll_ = new QScrollArea(this);
  scroll_->setWidgetResizable(true);
  scroll_->setFrameShape(QFrame::NoFrame);
  cards_host_ = new QWidget(scroll_);
  cards_layout_ = new QVBoxLayout(cards_host_);
  cards_layout_->setContentsMargins(0, 0, 0, 0);
  cards_layout_->setSpacing(10);
  scroll_->setWidget(cards_host_);
  root->addWidget(scroll_, 1);

  auto* reload_sc = new QShortcut(QKeySequence(Qt::Key_F5), this);
  reload_sc->setContext(Qt::WidgetWithChildrenShortcut);
  connect(reload_sc, &QShortcut::activated, this, &TasksWidget::reload);

  connect(reload_btn_, &QPushButton::clicked, this, &TasksWidget::reload);
  connect(mark_all_read_btn_, &QPushButton::clicked, this, &TasksWidget::mark_all_read);
  connect(reset_filters_btn_, &QPushButton::clicked, this, &TasksWidget::reset_filters);
  connect(status_filter_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, [this](int) {
    if (!restoring_layout_) {
      rp::dashboard::common::LayoutStore::save_filter_string(
          "tasks", "status", status_filter_combo_->currentData().toString());
    }
    rebuild_cards();
  });
  connect(unread_only_check_, &QCheckBox::toggled, this, [this](bool on) {
    if (!restoring_layout_) {
      rp::dashboard::common::LayoutStore::save_filter_bool("tasks", "unread_only", on);
    }
    rebuild_cards();
  });
  connect(search_edit_, &QLineEdit::textChanged, this, [this](const QString& text) {
    if (!restoring_layout_) {
      rp::dashboard::common::LayoutStore::save_filter_string("tasks", "search", text);
    }
    rebuild_cards();
  });
  connect(sort_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, [this](int) {
    if (!restoring_layout_) {
      rp::dashboard::common::LayoutStore::save_sort_string(
          "tasks", "order", sort_combo_->currentData().toString());
    }
    rebuild_cards();
  });
}

void TasksWidget::set_control_endpoint(const QString& base_url, const QString& auth_header) {
  base_url_ = base_url;
  auth_header_ = auth_header;
}

void TasksWidget::set_navigate_callback(std::function<void(const std::string&)> cb) {
  navigate_cb_ = std::move(cb);
}

void TasksWidget::set_status_callback(std::function<void(const std::string&)> cb) {
  status_cb_ = std::move(cb);
}

void TasksWidget::set_open_task_id(const std::string& task_id) {
  open_id_ = task_id;
  if (!task_id.empty()) {
    open_notes_[task_id] = true;
  }
  rebuild_cards();
}

void TasksWidget::set_task_list(const TaskList& list) {
  list_ = list;
  error_label_->hide();
  rebuild_cards();
  emit tasks_loaded(static_cast<int>(list_.tasks.size()), list_.pending, list_.unread);
}

NoteReaderWidget* TasksWidget::open_note_reader(const std::string& task_id) const {
  auto it = note_readers_.find(task_id);
  return it != note_readers_.end() ? it->second : nullptr;
}

bool TasksWidget::is_note_open(const Task& task) const {
  if (auto it = open_notes_.find(task.id); it != open_notes_.end()) {
    return it->second;
  }
  return !open_id_.empty() && task.id == open_id_;
}

void TasksWidget::reload() {
  error_label_->hide();
  status_strip_->set_loading(QStringLiteral("Loading tasks…"));
  ++in_flight_;
  QNetworkRequest req = make_request(base_url_, "/tasks", auth_header_, false);
  QNetworkReply* reply = nam_.get(req);
  connect(reply, &QNetworkReply::finished, this, [this, reply]() {
    const QByteArray body = reply->readAll();
    const int status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (reply->error() == QNetworkReply::NoError && status >= 200 && status < 300) {
      TaskList parsed;
      std::string err;
      if (parse_task_list_json(std::string_view(body.constData(), body.size()), parsed, &err)) {
        if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
        set_task_list(parsed);
      } else {
        error_label_->setText(QString::fromStdString(err));
        error_label_->show();
        emit error_occurred(QString::fromStdString(err));
      }
    } else {
      in_flight_ = 0;
      const QString msg = extract_reply_error(reply, body);
      error_label_->setText(msg);
      error_label_->show();
      // Connection-level failures and 5xx paint the strip; plain 4xx stays a
      // local notice only (#252).
      if (status == 0 || status >= 500) {
        status_strip_->set_error(msg);
      }
      emit error_occurred(msg);
    }
    reply->deleteLater();
  });
}

void TasksWidget::patch_task(const Task& task,
                             std::optional<TaskStatus> status,
                             const std::string& note,
                             std::optional<bool> read) {
  error_label_->hide();
  const std::string payload = build_patch_task_payload(status, note, read);
  const QString path = QString("/tasks/%1").arg(QString::fromStdString(task.id));
  QNetworkRequest req = make_request(base_url_, path, auth_header_, true);
  QNetworkReply* reply = nam_.sendCustomRequest(req, "PATCH", QByteArray::fromStdString(payload));
  const std::string tid = task.id;
  connect(reply, &QNetworkReply::finished, this, [this, reply, tid]() {
    const QByteArray body = reply->readAll();
    const int st = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (reply->error() == QNetworkReply::NoError && st >= 200 && st < 300) {
      note_drafts_.erase(tid);
      if (status_cb_) status_cb_("Task updated.");
      reload();
    } else {
      const QString msg = extract_reply_error(reply, body);
      error_label_->setText(msg);
      error_label_->show();
      emit error_occurred(msg);
    }
    reply->deleteLater();
  });
}

void TasksWidget::mark_all_read() {
  error_label_->hide();
  QNetworkRequest req = make_request(base_url_, "/tasks/read", auth_header_, true);
  QNetworkReply* reply = nam_.post(req, QByteArray("{}"));
  connect(reply, &QNetworkReply::finished, this, [this, reply]() {
    const QByteArray body = reply->readAll();
    const int st = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (reply->error() == QNetworkReply::NoError && st >= 200 && st < 300) {
      reload();
    } else {
      const QString msg = extract_reply_error(reply, body);
      error_label_->setText(msg);
      error_label_->show();
    }
    reply->deleteLater();
  });
}

void TasksWidget::handle_go(const Task& task) {
  if (task.is_unread()) {
    patch_task(task, std::nullopt, "", true);
  }
  if (task.doc.has_value()) {
    open_notes_[task.id] = true;
    rebuild_cards();
    return;
  }
  if (!task.link.empty()) {
    if (navigate_cb_) navigate_cb_(task.link);
    emit navigate_requested(QString::fromStdString(task.link));
  }
}

void TasksWidget::rebuild_cards() {
  note_readers_.clear();
  while (QLayoutItem* item = cards_layout_->takeAt(0)) {
    if (QWidget* w = item->widget()) w->deleteLater();
    delete item;
  }

  summary_badge_->setText(QString("%1 pending · %2 open · %3 unread")
                              .arg(list_.pending)
                              .arg(list_.open)
                              .arg(list_.unread));
  mark_all_read_btn_->setVisible(list_.unread > 0);

  const QString status_flt = status_filter_combo_ ? status_filter_combo_->currentData().toString()
                                                  : QStringLiteral("all");
  const bool unread_only = unread_only_check_ && unread_only_check_->isChecked();
  const QString query = search_edit_ ? search_edit_->text().trimmed().toLower() : QString();
  const QString sort_order = sort_combo_ ? sort_combo_->currentData().toString()
                                         : QStringLiteral("newest");

  std::vector<Task> filtered_tasks;
  filtered_tasks.reserve(list_.tasks.size());
  for (const auto& t : list_.tasks) {
    if (unread_only && !t.is_unread()) continue;
    if (!query.isEmpty()) {
      const QString hay = QString::fromStdString(
                              t.title + " " + t.description + " " + t.where + " " + t.created_by)
                              .toLower();
      if (!hay.contains(query)) continue;
    }
    filtered_tasks.push_back(t);
  }
  if (sort_order == "oldest") {
    std::stable_sort(filtered_tasks.begin(), filtered_tasks.end(),
                     [](const Task& a, const Task& b) { return a.created_at < b.created_at; });
  } else if (sort_order == "title_asc") {
    std::stable_sort(filtered_tasks.begin(), filtered_tasks.end(), [](const Task& a, const Task& b) {
      return QString::fromStdString(a.title).toLower() < QString::fromStdString(b.title).toLower();
    });
  } else {
    std::stable_sort(filtered_tasks.begin(), filtered_tasks.end(),
                     [](const Task& a, const Task& b) { return a.created_at > b.created_at; });
  }

  const auto groups = group_tasks_by_status(filtered_tasks);
  size_t visible_count = 0;
  for (TaskStatus status : all_task_statuses()) {
    if (status_flt != "all" && QString::fromStdString(to_string(status)) != status_flt) {
      continue;
    }
    const auto& bucket = groups.at(status);
    visible_count += bucket.size();
    auto* section = new QGroupBox(
        QString("%1 (%2)").arg(QString::fromStdString(status_label(status))).arg(bucket.size()),
        cards_host_);
    auto* sl = new QVBoxLayout(section);
    sl->setSpacing(8);

    if (bucket.empty()) {
      auto* none = new QLabel("None.", section);
      none->setObjectName("mutedLabel");
      sl->addWidget(none);
    }

    for (const auto& task : bucket) {
      auto* card = new QFrame(section);
      card->setFrameShape(QFrame::StyledPanel);
      auto* cl = new QVBoxLayout(card);
      cl->setSpacing(6);

      // Header row.
      auto* head = new QHBoxLayout();
      auto* title_lbl = new QLabel(QString("<b>%1</b>").arg(QString::fromStdString(task.title).toHtmlEscaped()), card);
      title_lbl->setWordWrap(true);
      head->addWidget(title_lbl, 1);
      if (task.is_unread()) {
        auto* unread_lbl = new QLabel("Unread", card);
        unread_lbl->setStyleSheet("color: #f39c12; font-weight: bold;");
        head->addWidget(unread_lbl);
      }
      cl->addLayout(head);

      QString meta = QString("by %1 · %2")
                         .arg(QString::fromStdString(task.created_by))
                         .arg(QString::fromStdString(task.created_at));
      if (!task.where.empty()) meta += QString(" · %1").arg(QString::fromStdString(task.where));
      auto* meta_lbl = new QLabel(meta, card);
      meta_lbl->setObjectName("mutedLabel");
      cl->addWidget(meta_lbl);

      if (!task.description.empty()) {
        auto* desc_lbl = new QLabel(QString::fromStdString(task.description), card);
        desc_lbl->setWordWrap(true);
        cl->addWidget(desc_lbl);
      }

      // Inline markdown + ```ask note board.
      if (task.doc.has_value()) {
        const bool shown = is_note_open(task);
        auto* note_bar = new QHBoxLayout();
        const bool answered = task.answers.has_value() && task.answers->submitted_at.has_value();
        const QString toggle_text =
            shown ? "Hide note" : (answered ? "Read note / edit answers" : "Read note and answer");
        auto* toggle_btn = new QPushButton(toggle_text, card);
        const size_t qcount = task.doc->questions.size();
        const QString qbadge = QString("%1 question%2%3")
                                   .arg(qcount)
                                   .arg(qcount == 1 ? "" : "s")
                                   .arg(answered ? " · answered" : "");
        note_bar->addWidget(toggle_btn);
        note_bar->addWidget(new QLabel(qbadge, card));
        note_bar->addStretch(1);
        cl->addLayout(note_bar);

        const Task task_copy = task;
        connect(toggle_btn, &QPushButton::clicked, this, [this, task_copy, shown]() {
          open_notes_[task_copy.id] = !shown;
          if (!shown && task_copy.is_unread()) {
            patch_task(task_copy, std::nullopt, "", true);
          }
          rebuild_cards();
        });

        if (shown) {
          auto* reader = new NoteReaderWidget(task, base_url_, auth_header_, &nam_, card);
          note_readers_[task.id] = reader;
          connect(reader, &NoteReaderWidget::answers_submitted, this, [this](const QString&) {
            if (status_cb_) status_cb_("Task answers submitted.");
            reload();
          });
          cl->addWidget(reader);
        }
      }

      // Last note + items summary.
      const std::string ln = task.last_note();
      if (!ln.empty()) {
        auto* ln_lbl = new QLabel(
            QString("<b>Note</b> — %1").arg(QString::fromStdString(ln).toHtmlEscaped()), card);
        ln_lbl->setWordWrap(true);
        cl->addWidget(ln_lbl);
      }

      if (!task.items.empty()) {
        QStringList parts;
        for (const auto& it : task.items) parts << QString::fromStdString(it.display_label());
        auto* items_lbl = new QLabel(parts.join(" · "), card);
        items_lbl->setWordWrap(true);
        items_lbl->setObjectName("mutedLabel");
        cl->addWidget(items_lbl);
      }

      // Per-task note draft input.
      auto* note_edit = new QLineEdit(card);
      note_edit->setPlaceholderText("Optional note for a status change");
      if (auto it = note_drafts_.find(task.id); it != note_drafts_.end()) {
        note_edit->setText(QString::fromStdString(it->second));
      }
      const std::string tid = task.id;
      connect(note_edit, &QLineEdit::textChanged, this, [this, tid](const QString& text) {
        note_drafts_[tid] = text.toStdString();
      });
      cl->addWidget(note_edit);

      // Action buttons.
      auto* actions = new QHBoxLayout();
      const Task task_copy = task;
      if (!task.link.empty() && !task.doc.has_value()) {
        auto* go_btn = new QPushButton("Go", card);
        connect(go_btn, &QPushButton::clicked, this, [this, task_copy]() { handle_go(task_copy); });
        actions->addWidget(go_btn);
      }
      if (can_transition(task.status, TaskStatus::InProgress)) {
        auto* start_btn = new QPushButton("Start", card);
        connect(start_btn, &QPushButton::clicked, this, [this, task_copy, note_edit]() {
          patch_task(task_copy, TaskStatus::InProgress, note_edit->text().toStdString(), std::nullopt);
        });
        actions->addWidget(start_btn);
      }
      if (can_transition(task.status, TaskStatus::Done)) {
        auto* done_btn = new QPushButton("Done", card);
        connect(done_btn, &QPushButton::clicked, this, [this, task_copy, note_edit]() {
          patch_task(task_copy, TaskStatus::Done, note_edit->text().toStdString(), std::nullopt);
        });
        actions->addWidget(done_btn);
      }
      if (can_transition(task.status, TaskStatus::Rejected)) {
        auto* rej_btn = new QPushButton("Reject", card);
        connect(rej_btn, &QPushButton::clicked, this, [this, task_copy, note_edit]() {
          patch_task(task_copy, TaskStatus::Rejected, note_edit->text().toStdString(), std::nullopt);
        });
        actions->addWidget(rej_btn);
      }
      if (can_transition(task.status, TaskStatus::Pending)) {
        auto* reopen_btn = new QPushButton("Reopen", card);
        connect(reopen_btn, &QPushButton::clicked, this, [this, task_copy, note_edit]() {
          patch_task(task_copy, TaskStatus::Pending, note_edit->text().toStdString(), std::nullopt);
        });
        actions->addWidget(reopen_btn);
      }
      if (task.is_unread()) {
        auto* read_btn = new QPushButton("Mark read", card);
        connect(read_btn, &QPushButton::clicked, this, [this, task_copy]() {
          patch_task(task_copy, std::nullopt, "", true);
        });
        actions->addWidget(read_btn);
      }
      actions->addStretch(1);
      cl->addLayout(actions);

      if (!task.history.empty()) {
        QStringList hist_lines;
        for (const auto& ev : task.history) {
          QString line = QString("%1 · %2")
                             .arg(QString::fromStdString(status_label(parse_task_status(ev.status))))
                             .arg(QString::fromStdString(ev.at));
          if (!ev.note.empty()) line += QString(" — %1").arg(QString::fromStdString(ev.note));
          hist_lines << line;
        }
        auto* hist_lbl = new QLabel(hist_lines.join("\n"), card);
        hist_lbl->setObjectName("mutedLabel");
        hist_lbl->setWordWrap(true);
        cl->addWidget(hist_lbl);
      }

      sl->addWidget(card);
    }

    cards_layout_->addWidget(section);
  }
  cards_layout_->addStretch(1);

  if (filter_count_label_) {
    filter_count_label_->setText(
        QString("Showing %1 of %2 tasks").arg(visible_count).arg(list_.tasks.size()));
  }
  if (reset_filters_btn_) {
    const bool filters_active = (status_flt != "all") || unread_only || !query.isEmpty();
    const bool hides_tasks = visible_count < list_.tasks.size();
    reset_filters_btn_->setVisible(filters_active || hides_tasks);
  }
}

void TasksWidget::reset_filters() {
  restoring_layout_ = true;
  if (status_filter_combo_) status_filter_combo_->setCurrentIndex(0);
  if (unread_only_check_) unread_only_check_->setChecked(false);
  if (search_edit_) search_edit_->clear();
  restoring_layout_ = false;
  rp::dashboard::common::LayoutStore::save_filter_string("tasks", "status", "all");
  rp::dashboard::common::LayoutStore::save_filter_bool("tasks", "unread_only", false);
  rp::dashboard::common::LayoutStore::save_filter_string("tasks", "search", "");
  rebuild_cards();
}

void TasksWidget::reset_layout_state() {
  restoring_layout_ = true;
  if (status_filter_combo_) status_filter_combo_->setCurrentIndex(0);
  if (unread_only_check_) unread_only_check_->setChecked(false);
  if (search_edit_) search_edit_->clear();
  if (sort_combo_) sort_combo_->setCurrentIndex(0);
  restoring_layout_ = false;
  rebuild_cards();
}

QString TasksWidget::current_status_filter() const {
  return status_filter_combo_ ? status_filter_combo_->currentData().toString() : QStringLiteral("all");
}
bool TasksWidget::current_unread_only() const {
  return unread_only_check_ && unread_only_check_->isChecked();
}
QString TasksWidget::current_search_filter() const {
  return search_edit_ ? search_edit_->text() : QString();
}
QString TasksWidget::current_sort_order() const {
  return sort_combo_ ? sort_combo_->currentData().toString() : QStringLiteral("newest");
}
QString TasksWidget::filtered_count_text() const {
  return filter_count_label_ ? filter_count_label_->text() : QString();
}
bool TasksWidget::is_reset_filters_visible() const {
  return reset_filters_btn_ && !reset_filters_btn_->isHidden();
}
void TasksWidget::set_filters_and_sort(const QString& status, bool unread_only,
                                       const QString& search, const QString& sort_order) {
  if (int idx = status_filter_combo_->findData(status); idx >= 0) {
    status_filter_combo_->setCurrentIndex(idx);
  }
  unread_only_check_->setChecked(unread_only);
  search_edit_->setText(search);
  if (int idx = sort_combo_->findData(sort_order); idx >= 0) sort_combo_->setCurrentIndex(idx);
}

#if RP_TASKS_HAS_SCREEN_IFACE
TasksScreen::TasksScreen(QWidget* parent) : widget_(new TasksWidget(parent)) {}

rp::dashboard::ScreenDescriptor TasksScreen::descriptor() const {
  return {"tasks", "Tasks", "Art Review",
          "Overseer task queue: pending, in progress, done, rejected, and ask-block answers"};
}

void TasksScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  ctx_ = ctx;
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (ctx.api) {
    widget_->set_control_endpoint(
        QString::fromStdString(ctx.api->base_url().origin),
        QString::fromStdString(ctx.api->auth().authorization_header));
  }
#endif
  if (ctx.navigate) {
    widget_->set_navigate_callback([nav = ctx.navigate](const std::string& uri) {
      nav(parse_local_nav_uri(uri));
    });
  }
  if (ctx.set_status) {
    widget_->set_status_callback(ctx.set_status);
  }
}

void TasksScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  if (auto it = request.params.find("open"); it != request.params.end() && !it->second.empty()) {
    widget_->set_open_task_id(it->second);
  }
  widget_->reload();
}

std::vector<rp::dashboard::ScreenCommand> TasksScreen::commands() {
  if (!widget_) return {};
  return {
      {"tasks.reload", "Reload Tasks", "Tasks", "F5", "refresh queue pending unread",
       [this]() { if (widget_) widget_->reload(); }},
      {"tasks.mark_all_read", "Mark All Tasks Read", "Tasks", "", "read seen clear unread",
       [this]() { if (widget_) widget_->mark_all_read_now(); }},
  };
}

void TasksScreen::on_layout_reset() {
  if (widget_) widget_->reset_layout_state();
}
#endif

}  // namespace rp::dashboard::tasks
