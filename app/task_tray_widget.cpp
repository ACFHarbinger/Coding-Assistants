#include "dashboard/app/task_tray_widget.hpp"

#include <QHBoxLayout>
#include <QLabel>
#include <QMouseEvent>
#include <QPushButton>
#include <QScrollArea>
#include <QTimer>
#include <QVBoxLayout>

#include <algorithm>
#include <functional>
#include <utility>

namespace rp::dashboard {

namespace {

constexpr int kTrayWidth = 340;
constexpr int kMaxBodyHeight = 560;
constexpr int kMargin = 16;

// A task row that opens the task when clicked anywhere on it.
class ClickableRow : public QFrame {
 public:
  ClickableRow(std::function<void()> on_click, QWidget* parent)
      : QFrame(parent), on_click_(std::move(on_click)) {
    setCursor(Qt::PointingHandCursor);
  }

 protected:
  void mouseReleaseEvent(QMouseEvent* event) override {
    if (event->button() == Qt::LeftButton && rect().contains(event->pos()) && on_click_) {
      on_click_();
    }
    QFrame::mouseReleaseEvent(event);
  }

 private:
  std::function<void()> on_click_;
};

QLabel* wrapped_label(const QString& text, QWidget* parent) {
  auto* label = new QLabel(text, parent);
  label->setWordWrap(true);
  label->setTextFormat(Qt::PlainText);
  label->setAttribute(Qt::WA_TransparentForMouseEvents);
  return label;
}

}  // namespace

TaskTrayWidget::TaskTrayWidget(QWidget* parent) : QFrame(parent) {
  setObjectName("taskTray");
  setFrameShape(QFrame::StyledPanel);
  setFixedWidth(kTrayWidth);

  auto* layout = new QVBoxLayout(this);
  layout->setContentsMargins(6, 6, 6, 6);
  layout->setSpacing(4);

  header_btn_ = new QPushButton(this);
  header_btn_->setObjectName("taskTrayHeader");
  header_btn_->setCursor(Qt::PointingHandCursor);
  header_btn_->setToolTip("Click to show or hide your open tasks");
  connect(header_btn_, &QPushButton::clicked, this, [this]() { toggle_collapsed(); });
  layout->addWidget(header_btn_);

  panel_header_ = new QWidget(this);
  panel_header_->setObjectName("taskTrayTitleBar");
  auto* ph_layout = new QHBoxLayout(panel_header_);
  ph_layout->setContentsMargins(4, 2, 2, 2);
  ph_layout->setSpacing(6);

  auto* title_lbl = new QLabel(QStringLiteral("Open Tasks"), panel_header_);
  title_lbl->setObjectName("taskTrayTitle");
  ph_layout->addWidget(title_lbl, 1);

  close_btn_ = new QPushButton(QStringLiteral("×"), panel_header_);
  close_btn_->setObjectName("taskTrayClose");
  close_btn_->setFixedSize(24, 24);
  close_btn_->setCursor(Qt::PointingHandCursor);
  close_btn_->setToolTip(QStringLiteral("Collapse task tray (Esc)"));
  close_btn_->setAccessibleName(QStringLiteral("Collapse task tray"));
  connect(close_btn_, &QPushButton::clicked, this, [this]() { set_collapsed(true); });
  ph_layout->addWidget(close_btn_);
  layout->addWidget(panel_header_);

  scroll_ = new QScrollArea(this);
  scroll_->setWidgetResizable(true);
  scroll_->setFrameShape(QFrame::NoFrame);
  scroll_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  if (QWidget* vp = scroll_->viewport()) {
    vp->setObjectName("taskTrayViewport");
  }
  body_ = new QWidget(scroll_);
  body_->setObjectName("taskTrayBody");
  body_layout_ = new QVBoxLayout(body_);
  body_layout_->setContentsMargins(2, 0, 2, 4);
  body_layout_->setSpacing(6);
  scroll_->setWidget(body_);
  layout->addWidget(scroll_);

  footer_btn_ = new QPushButton(QStringLiteral("Open all tasks →"), this);
  footer_btn_->setObjectName("taskTrayFooter");
  footer_btn_->setCursor(Qt::PointingHandCursor);
  footer_btn_->setToolTip(QStringLiteral("Open the full Tasks screen"));
  footer_btn_->setAccessibleName(QStringLiteral("Open all tasks"));
  connect(footer_btn_, &QPushButton::clicked, this, [this]() { emit open_all_tasks_requested(); });
  layout->addWidget(footer_btn_);

  rebuild();
}

void TaskTrayWidget::set_task_list(const tasks::TaskList& list) {
  list_ = list;
  rebuild();
}

void TaskTrayWidget::set_collapsed(bool collapsed) {
  if (collapsed_ == collapsed) return;
  collapsed_ = collapsed;
  if (panel_header_) panel_header_->setVisible(!collapsed_);
  if (scroll_) scroll_->setVisible(!collapsed_);
  if (footer_btn_) footer_btn_->setVisible(!collapsed_);
  apply_visibility();
  update_header();
  reposition(top_);
  emit collapsed_changed(collapsed_);
}

bool TaskTrayWidget::panel_shown() const {
  // With the toggle in the header bar, the panel only drops down when it is
  // expanded and has something to show; "nothing open" covers nothing.
  if (header_btn_->parentWidget() == this) return true;
  return !collapsed_ && row_count_ > 0;
}

void TaskTrayWidget::apply_visibility() { setVisible(panel_shown()); }

QString TaskTrayWidget::header_text() const { return header_btn_->text(); }

void TaskTrayWidget::update_header() {
  const QString arrow = collapsed_ ? QStringLiteral("▸") : QStringLiteral("▾");
  QString text;
  if (in_progress_ == 0 && waiting_ == 0) {
    text = arrow + QStringLiteral("  Tasks · nothing open");
  } else {
    text = arrow + QStringLiteral("  Tasks · %1 in progress · %2 waiting")
                       .arg(in_progress_)
                       .arg(waiting_);
  }
  header_btn_->setText(text);
}

QWidget* TaskTrayWidget::make_row(const tasks::Task& task, QWidget* parent) {
  const QString id = QString::fromStdString(task.id);
  auto* row = new ClickableRow([this, id]() { emit task_activated(id); }, parent);
  row->setObjectName("taskTrayRow");
  row->setToolTip("Open this task on the Tasks screen");
  auto* v = new QVBoxLayout(row);
  v->setContentsMargins(8, 6, 8, 6);
  v->setSpacing(2);

  auto* title = wrapped_label(QString::fromStdString(task.title), row);
  QFont f = title->font();
  f.setBold(true);
  title->setFont(f);
  v->addWidget(title);

  QStringList meta;
  meta << QString::fromStdString(tasks::status_label(task.status));
  if (!task.where.empty()) meta << QString::fromStdString(task.where);
  if (!task.created_by.empty()) meta << QStringLiteral("from ") + QString::fromStdString(task.created_by);
  auto* meta_label = wrapped_label(meta.join(QStringLiteral(" · ")), row);
  meta_label->setObjectName("taskTrayMeta");
  v->addWidget(meta_label);

  // Steps: the note's questions with a check once answered; else the description.
  if (task.doc && !task.doc->questions.empty()) {
    for (const auto& q : task.doc->questions) {
      const tasks::AnswerValue* value = nullptr;
      if (task.answers) {
        if (auto it = task.answers->values.find(q.id); it != task.answers->values.end()) {
          value = &it->second;
        }
      }
      const bool done = tasks::is_answered(q, value);
      ++steps_;
      if (done) ++answered_steps_;
      v->addWidget(wrapped_label(
          (done ? QStringLiteral("✓ ") : QStringLiteral("○ ")) + QString::fromStdString(q.prompt),
          row));
    }
  } else if (!task.description.empty()) {
    v->addWidget(wrapped_label(QStringLiteral("○ ") + QString::fromStdString(task.description), row));
    ++steps_;
  }
  return row;
}

void TaskTrayWidget::rebuild() {
  while (QLayoutItem* item = body_layout_->takeAt(0)) {
    if (QWidget* w = item->widget()) w->deleteLater();
    delete item;
  }

  std::vector<const tasks::Task*> in_progress;
  std::vector<const tasks::Task*> waiting;
  for (const auto& t : list_.tasks) {
    if (t.status == tasks::TaskStatus::InProgress) in_progress.push_back(&t);
    if (t.status == tasks::TaskStatus::Pending) waiting.push_back(&t);
  }
  in_progress_ = static_cast<int>(in_progress.size());
  waiting_ = static_cast<int>(waiting.size());
  row_count_ = 0;
  steps_ = 0;
  answered_steps_ = 0;

  auto add_section = [this](const QString& name, const std::vector<const tasks::Task*>& rows) {
    if (rows.empty()) return;
    auto* label = new QLabel(name, body_);
    label->setObjectName("taskTraySection");
    body_layout_->addWidget(label);
    for (const tasks::Task* t : rows) {
      body_layout_->addWidget(make_row(*t, body_));
      ++row_count_;
    }
  };
  add_section(QStringLiteral("IN PROGRESS"), in_progress);
  add_section(QStringLiteral("WAITING ON YOU"), waiting);
  if (row_count_ == 0) {
    auto* empty = new QLabel(QStringLiteral("No open tasks."), body_);
    empty->setObjectName("taskTraySection");
    body_layout_->addWidget(empty);
  }
  body_layout_->addStretch(1);

  update_header();
  apply_visibility();
  reposition(top_);
  QTimer::singleShot(0, this, [this]() { reposition(top_); });
}

void TaskTrayWidget::reposition(int top) {
  top_ = top;
  QWidget* p = parentWidget();
  if (!p) return;
  ensurePolished();
  header_btn_->ensurePolished();
  const QMargins m = layout()->contentsMargins();
  const int chrome = m.top() + m.bottom() + 2 * frameWidth();
  const bool header_inside = header_btn_->parentWidget() == this;
  const int header_h =
      header_inside ? std::max(header_btn_->sizeHint().height(),
                               header_btn_->minimumSizeHint().height())
                    : 0;
  int height = chrome + header_h;
  if (!collapsed_) {
    const int title_h =
        panel_header_
            ? std::max(panel_header_->sizeHint().height(), panel_header_->minimumSizeHint().height())
            : 0;
    const int footer_h =
        footer_btn_
            ? std::max(footer_btn_->sizeHint().height(), footer_btn_->minimumSizeHint().height())
            : 0;
    const int extra_chrome = title_h + footer_h + 2 * layout()->spacing();
    // Rows word-wrap, so measure the body at the tray's inner width.
    const int inner_w = kTrayWidth - m.left() - m.right() - 2 * frameWidth() - 4;
    body_layout_->activate();
    const int body_h = body_layout_->hasHeightForWidth()
                           ? body_layout_->totalHeightForWidth(inner_w)
                           : body_layout_->totalSizeHint().height();
    const int room = std::max(120, p->height() - top_ - kMargin - height - extra_chrome);
    const int scroll_h = std::min({body_h + 2, kMaxBodyHeight, room});
    scroll_->setFixedHeight(scroll_h);
    height += (header_inside ? layout()->spacing() : 0) + extra_chrome + scroll_h;
  }
  setFixedHeight(height);
  move(std::max(0, p->width() - width() - kMargin), top_);
  raise();
}

}  // namespace rp::dashboard
