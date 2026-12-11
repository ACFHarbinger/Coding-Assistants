// Journal: audit events for the overseer's review, and private journal entries.

#include "ca_journal_screen.hpp"

#include <QEvent>
#include <QFrame>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QVBoxLayout>

#include "core/theme.hpp"
#include "net/api_client.hpp"

namespace rp::dashboard::agents {

namespace {

QString qs(const std::string& text) { return QString::fromStdString(text); }

QLabel* card_title(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  QFont f = label->font();
  f.setBold(true);
  label->setFont(f);
  return label;
}

QLabel* muted(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  label->setObjectName("mutedLabel");
  label->setWordWrap(true);
  return label;
}

QString error_text(const rp::dashboard::ApiResponse& res) {
  if (!res.error.isEmpty()) return res.error;
  if (!res.transport_error.isEmpty()) return res.transport_error;
  return QStringLiteral("HTTP %1").arg(res.status);
}

QColor tone_colour(const QWidget* widget, journal::Tone tone) {
  const QWidget* top = widget ? widget->window() : nullptr;
  const auto& pal = rp::dashboard::palette_for(top ? top->property("theme_id").toString().toStdString() : "");
  switch (tone) {
    case journal::Tone::kWarn: return QColor(QString::fromLatin1(pal.warn));
    case journal::Tone::kError: return QColor(QString::fromLatin1(pal.error));
    case journal::Tone::kOk: return QColor(QString::fromLatin1(pal.ok));
    case journal::Tone::kNeutral: break;
  }
  return QColor(QString::fromLatin1(pal.text_muted));
}

enum Column { kStatus, kCategory, kOperation, kPath, kRoot, kObserved, kHash, kColumns };

}  // namespace

CaJournalWidget::CaJournalWidget(QWidget* parent) : QWidget(parent), link_(this) {
  build_ui();
  show_events({});
}

void CaJournalWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { refresh(); });
  layout->addWidget(status_strip_);

  // --- Audit events ----------------------------------------------------------
  auto* audit_card = new QFrame(this);
  audit_card->setObjectName("statCard");
  auto* audit_layout = new QVBoxLayout(audit_card);
  auto* head = new QHBoxLayout();
  auto* titles = new QVBoxLayout();
  titles->addWidget(card_title(audit_card, QStringLiteral("Audit events")));
  titles->addWidget(muted(audit_card, QStringLiteral(
      "Filesystem and tool operations observed by `ca audit watch`, awaiting the overseer's "
      "review. Approving or quarantining changes only the status, never the hash chain.")));
  head->addLayout(titles, 1);
  pending_label_ = new QLabel(audit_card);
  pending_label_->setObjectName("caJournalPendingLabel");
  head->addWidget(pending_label_);
  show_all_check_ = new QCheckBox(QStringLiteral("Show all (not just pending)"), audit_card);
  show_all_check_->setObjectName("caJournalShowAllCheck");
  connect(show_all_check_, &QCheckBox::toggled, this, [this] { refresh(); });
  head->addWidget(show_all_check_);
  refresh_btn_ = new QPushButton(QStringLiteral("Refresh"), audit_card);
  refresh_btn_->setObjectName("caJournalRefreshButton");
  connect(refresh_btn_, &QPushButton::clicked, this, [this] { refresh(); });
  head->addWidget(refresh_btn_);
  audit_layout->addLayout(head);

  event_tree_ = new QTreeWidget(audit_card);
  event_tree_->setObjectName("caJournalEventTree");
  event_tree_->setRootIsDecorated(false);
  event_tree_->setUniformRowHeights(true);
  event_tree_->setColumnCount(kColumns);
  event_tree_->setHeaderLabels({QStringLiteral("Status"), QStringLiteral("Category"), QStringLiteral("Operation"),
                                QStringLiteral("Path"), QStringLiteral("Root"), QStringLiteral("Observed"),
                                QStringLiteral("Hash")});
  event_tree_->header()->setSectionResizeMode(kPath, QHeaderView::Stretch);
  connect(event_tree_, &QTreeWidget::itemSelectionChanged, this, [this] { update_buttons(); });
  audit_layout->addWidget(event_tree_, 1);

  auto* actions = new QHBoxLayout();
  review_hint_ = muted(audit_card, QString());
  review_hint_->setObjectName("caJournalReviewHint");
  actions->addWidget(review_hint_, 1);
  approve_btn_ = new QPushButton(QStringLiteral("Approve"), audit_card);
  approve_btn_->setObjectName("caJournalApproveButton");
  connect(approve_btn_, &QPushButton::clicked, this, [this] { approve_selected(); });
  actions->addWidget(approve_btn_);
  quarantine_btn_ = new QPushButton(QStringLiteral("Quarantine"), audit_card);
  quarantine_btn_->setObjectName("caJournalQuarantineButton");
  connect(quarantine_btn_, &QPushButton::clicked, this, [this] { quarantine_selected(); });
  actions->addWidget(quarantine_btn_);
  audit_layout->addLayout(actions);
  layout->addWidget(audit_card, 3);

  // --- Private journal -------------------------------------------------------
  auto* journal_card = new QFrame(this);
  journal_card->setObjectName("statCard");
  auto* journal_layout = new QVBoxLayout(journal_card);
  journal_layout->addWidget(card_title(journal_card, QStringLiteral("Private journal entry")));
  journal_layout->addWidget(muted(journal_card, QStringLiteral(
      "Appends a timestamped entry to <data root>/journals/<agent>/journal.md. Journals are "
      "private to the agent and never enter the hub database.")));
  auto* row = new QHBoxLayout();
  agent_edit_ = new QLineEdit(journal_card);
  agent_edit_->setObjectName("caJournalAgentEdit");
  agent_edit_->setPlaceholderText(QStringLiteral("Agent id (claude)"));
  agent_edit_->setFixedWidth(200);
  row->addWidget(agent_edit_, 0, Qt::AlignTop);
  entry_edit_ = new QPlainTextEdit(journal_card);
  entry_edit_->setObjectName("caJournalEntryEdit");
  entry_edit_->setPlaceholderText(QStringLiteral("Entry (markdown)"));
  entry_edit_->setMaximumHeight(90);
  row->addWidget(entry_edit_, 1);
  append_btn_ = new QPushButton(QStringLiteral("Append"), journal_card);
  append_btn_->setObjectName("caJournalAppendButton");
  connect(append_btn_, &QPushButton::clicked, this, [this] { append_entry(); });
  row->addWidget(append_btn_, 0, Qt::AlignTop);
  journal_layout->addLayout(row);
  appended_label_ = muted(journal_card, QString());
  appended_label_->setObjectName("caJournalAppendedLabel");
  appended_label_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  journal_layout->addWidget(appended_label_);
  layout->addWidget(journal_card, 0);
}

void CaJournalWidget::set_api(rp::dashboard::ApiClient* api) {
  link_.use(api);
  api_set_ = api != nullptr;
}

bool CaJournalWidget::online() { return api_set_ && link_.has_shared(); }

void CaJournalWidget::refresh() {
  if (!online()) return;
  status_strip_->set_loading(QStringLiteral("Loading audit events..."));
  link_.get(qs(journal::audit_path(!show_all_check_->isChecked())),
            [this](const rp::dashboard::ApiResponse& res) {
              if (!res.ok) {
                return show_error(res.status == 403
                                      ? QStringLiteral("The audit chain is the overseer's record: this "
                                                       "account may not read it.")
                                      : error_text(res));
              }
              std::vector<journal::AuditEvent> events;
              std::string error;
              if (!journal::parse_audit_events(res.raw_body.toStdString(), events, &error)) {
                return show_error(qs(error));
              }
              status_strip_->clear();
              show_events(events);
            });
}

void CaJournalWidget::show_events(const std::vector<journal::AuditEvent>& events) {
  events_ = events;
  rebuild_tree();
  const int pending = journal::pending_count(events_);
  pending_label_->setText(QStringLiteral("%1 pending").arg(pending));
  if (events_.empty() && api_set_) {
    status_strip_->set_empty(show_all_check_->isChecked() ? QStringLiteral("No audit events recorded")
                                                          : QStringLiteral("No pending audit events"),
                             QStringLiteral("Events appear here when `ca audit watch` observes a change."));
  }
}

void CaJournalWidget::rebuild_tree() {
  const QString keep = event_tree_->currentItem() ? event_tree_->currentItem()->data(0, Qt::UserRole).toString()
                                                  : QString();
  QSignalBlocker block(event_tree_);
  event_tree_->clear();
  for (const journal::AuditEvent& e : events_) {
    auto* item = new QTreeWidgetItem(event_tree_);
    item->setText(kStatus, qs(e.status));
    item->setForeground(kStatus, tone_colour(this, journal::status_tone(e.status)));
    item->setText(kCategory, qs(journal::category(e.operation)));
    item->setText(kOperation, qs(e.operation));
    item->setText(kPath, qs(e.path));
    item->setToolTip(kPath, qs(e.path));
    item->setText(kRoot, qs(e.root_path));
    std::string observed = e.observed_at.substr(0, 19);
    if (observed.size() > 10 && observed[10] == 'T') observed[10] = ' ';
    item->setText(kObserved, qs(observed));
    item->setText(kHash, qs(journal::hash_snippet(e)));
    item->setToolTip(kHash, qs(e.event_hash));
    item->setData(0, Qt::UserRole, qs(e.id));
    if (qs(e.id) == keep) event_tree_->setCurrentItem(item);
  }
  // Nothing kept: select the first event awaiting review, so its actions are one click away.
  if (!event_tree_->currentItem()) {
    for (int i = 0; i < event_tree_->topLevelItemCount(); ++i) {
      if (journal::can_review(events_[static_cast<size_t>(i)])) {
        event_tree_->setCurrentItem(event_tree_->topLevelItem(i));
        break;
      }
    }
  }
  for (int col : {kStatus, kCategory, kOperation, kRoot, kObserved, kHash}) {
    event_tree_->resizeColumnToContents(col);
  }
  update_buttons();
}

const journal::AuditEvent* CaJournalWidget::selected() const {
  QTreeWidgetItem* item = event_tree_->currentItem();
  if (!item || !item->isSelected()) return nullptr;
  const QString id = item->data(0, Qt::UserRole).toString();
  for (const auto& e : events_) {
    if (qs(e.id) == id) return &e;
  }
  return nullptr;
}

void CaJournalWidget::update_buttons() {
  const journal::AuditEvent* e = selected();
  const bool reviewable = e && journal::can_review(*e) && !busy_;
  approve_btn_->setEnabled(reviewable);
  quarantine_btn_->setEnabled(reviewable);
  if (!e) {
    review_hint_->setText(QStringLiteral("Select a pending event to approve or quarantine it."));
  } else if (e->status == "pending" && e->operation == "os_tool.proposed") {
    review_hint_->setText(QStringLiteral("Approve or reject this command in the tool approval dialog."));
  } else if (e->status != "pending") {
    review_hint_->setText(QStringLiteral("Already ") + qs(e->status) + QStringLiteral("."));
  } else {
    review_hint_->setText(qs(e->path));
  }
}

void CaJournalWidget::review(bool approve) {
  const journal::AuditEvent* e = selected();
  if (!e || !journal::can_review(*e) || !online()) return;
  busy_ = true;
  update_buttons();
  const std::string id = e->id;
  link_.post(qs(approve ? journal::approve_path(id) : journal::quarantine_path(id)), QByteArray("{}"),
             [this, approve](const rp::dashboard::ApiResponse& res) {
               busy_ = false;
               if (!res.ok) {
                 update_buttons();
                 return show_error((approve ? QStringLiteral("Approve failed: ")
                                            : QStringLiteral("Quarantine failed: ")) + error_text(res));
               }
               refresh();
             });
}

void CaJournalWidget::approve_selected() { review(true); }
void CaJournalWidget::quarantine_selected() { review(false); }

void CaJournalWidget::append_entry() {
  const QString agent = agent_edit_->text().trimmed();
  const QString entry = entry_edit_->toPlainText();
  if (agent.isEmpty() || entry.trimmed().isEmpty() || !online()) return;
  append_btn_->setEnabled(false);
  link_.post(QStringLiteral("/ca/journal"),
             QByteArray::fromStdString(journal::append_body(agent.toStdString(), entry.toStdString())),
             [this](const rp::dashboard::ApiResponse& res) {
               append_btn_->setEnabled(true);
               if (!res.ok) return show_error(QStringLiteral("Append failed: ") + error_text(res));
               entry_edit_->clear();
               show_appended(qs(journal::appended_path(res.raw_body.toStdString())));
             });
}

void CaJournalWidget::show_appended(const QString& path) {
  appended_label_->setText(QStringLiteral("Appended to ") + path);
}

void CaJournalWidget::show_error(const QString& text) { status_strip_->set_error(text); }

void CaJournalWidget::changeEvent(QEvent* event) {
  QWidget::changeEvent(event);
  if (event->type() == QEvent::StyleChange && event_tree_) rebuild_tree();
}

// ---------------------------------------------------------------------------- screen

CaJournalScreen::CaJournalScreen(QWidget* parent) { widget_ = new CaJournalWidget(parent); }

rp::dashboard::ScreenDescriptor CaJournalScreen::descriptor() const {
  return {"ca-journal", "Journal", "Agents", "Audit events for review and agents' private journals"};
}

void CaJournalScreen::attach(const rp::dashboard::ScreenContext& ctx) { widget_->set_api(ctx.api); }

void CaJournalScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  if (auto it = request.params.find("all"); it != request.params.end()) {
    QSignalBlocker block(widget_->show_all_check());
    widget_->show_all_check()->setChecked(it->second != "0" && it->second != "false");
  }
  widget_->refresh();
}

std::vector<rp::dashboard::ScreenCommand> CaJournalScreen::commands() {
  return {{"ca-journal.refresh", "Refresh audit events", "Journal", "", "audit journal review reload",
           [w = widget_]() { w->refresh(); }},
          {"ca-journal.approve", "Approve selected audit event", "Journal", "", "audit approve review",
           [w = widget_]() { w->approve_selected(); }},
          {"ca-journal.quarantine", "Quarantine selected audit event", "Journal", "", "audit quarantine review",
           [w = widget_]() { w->quarantine_selected(); }}};
}

}  // namespace rp::dashboard::agents
