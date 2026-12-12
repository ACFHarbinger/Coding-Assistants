#include "terminal_view.hpp"

#include <QApplication>
#include <QClipboard>
#include <QFontDatabase>
#include <QFontMetrics>
#include <QKeyEvent>
#include <QPainter>
#include <QWheelEvent>

#include <algorithm>

#include "screens/ca_overview/ca_tone.hpp"

namespace rp::dashboard::ca_terminals {

namespace {

QColor rgb(const Rgb& c) { return QColor(c.r, c.g, c.b); }

std::optional<Key> special_key(int qt_key) {
  switch (qt_key) {
    case Qt::Key_Return:
    case Qt::Key_Enter: return Key::kEnter;
    case Qt::Key_Tab:
    case Qt::Key_Backtab: return Key::kTab;
    case Qt::Key_Backspace: return Key::kBackspace;
    case Qt::Key_Escape: return Key::kEscape;
    case Qt::Key_Up: return Key::kUp;
    case Qt::Key_Down: return Key::kDown;
    case Qt::Key_Left: return Key::kLeft;
    case Qt::Key_Right: return Key::kRight;
    case Qt::Key_Insert: return Key::kInsert;
    case Qt::Key_Delete: return Key::kDelete;
    case Qt::Key_Home: return Key::kHome;
    case Qt::Key_End: return Key::kEnd;
    case Qt::Key_PageUp: return Key::kPageUp;
    case Qt::Key_PageDown: return Key::kPageDown;
    default: break;
  }
  if (qt_key >= Qt::Key_F1 && qt_key <= Qt::Key_F12) {
    return static_cast<Key>(static_cast<int>(Key::kF1) + (qt_key - Qt::Key_F1));
  }
  return std::nullopt;
}

}  // namespace

TerminalView::TerminalView(QWidget* parent) : QWidget(parent) {
  setObjectName("caTerminalView");
  setFocusPolicy(Qt::StrongFocus);
  setAttribute(Qt::WA_OpaquePaintEvent);
  setAttribute(Qt::WA_InputMethodEnabled, false);
  font_ = QFontDatabase::systemFont(QFontDatabase::FixedFont);
  font_.setStyleHint(QFont::TypeWriter);
  font_.setPointSizeF(std::max(8.0, font_.pointSizeF() > 0 ? font_.pointSizeF() : 10.0));
  setMinimumSize(120, 60);
}

QSize TerminalView::cell_size() const {
  const QFontMetrics fm(font_);
  return {std::max(1, fm.horizontalAdvance(QLatin1Char('M'))), std::max(1, fm.height())};
}

void TerminalView::attach(PtyHub* hub, const std::string& session_id) {
  if (hub_) disconnect(hub_, nullptr, this, nullptr);
  hub_ = hub;
  session_id_ = session_id;
  scroll_ = 0;
  screen_ = std::make_unique<TerminalScreen>(24, 80);
  screen_->set_output([this](const std::string& bytes) { send(bytes); });
  if (!hub_) return;
  // pty_session_status on mount: a session that already printed (or exited) is not blank.
  const SessionStatus status = hub_->status(session_id_);
  screen_->feed(status.output_tail);
  connect(hub_, &PtyHub::output, this, [this](const QString& id, const QByteArray& bytes) {
    if (id.toStdString() != session_id_ || !screen_) return;
    screen_->feed(bytes.toStdString());
    if (screen_->take_dirty()) update();
  });
  connect(hub_, &PtyHub::exited, this, [this](const QString& id, const QString& detail) {
    if (id.toStdString() == session_id_) emit exited(detail);
  });
  apply_size(true);  // the new PTY started at the launch's size, not necessarily the view's
  update();
}

void TerminalView::send(const std::string& bytes) {
  if (hub_ && !session_id_.empty()) (void)hub_->write(session_id_, bytes);
}

void TerminalView::apply_size(bool force) {
  if (!screen_) return;
  const QSize cell = cell_size();
  const int rows = std::max(2, (height() - 4) / cell.height());
  const int cols = std::max(10, (width() - 4) / cell.width());
  if (!force && rows == screen_->rows() && cols == screen_->cols()) return;
  screen_->resize(rows, cols);
  if (hub_ && !session_id_.empty()) (void)hub_->resize(session_id_, rows, cols);
}

void TerminalView::resizeEvent(QResizeEvent* event) {
  QWidget::resizeEvent(event);
  apply_size();
}

void TerminalView::paintEvent(QPaintEvent*) {
  const auto& theme = ca_overview_ops::active_palette(this);
  const AnsiPalette& ansi = ansi_palette_for(theme.id);
  const QColor default_bg(theme.bg_input);
  const QColor default_fg(theme.text);
  QPainter painter(this);
  painter.fillRect(rect(), default_bg);
  if (!screen_) return;
  const QSize cell = cell_size();
  const QFontMetrics fm(font_);
  QFont bold = font_;
  bold.setBold(true);
  const int rows = screen_->rows();
  const int cols = screen_->cols();
  const int scroll = std::min<int>(scroll_, static_cast<int>(screen_->scrollback_size()));

  auto draw_cell = [&](int row, int col, const Cell& c, bool cursor_here) {
    if (c.width == 0) return;
    const QRect box(2 + col * cell.width(), 2 + row * cell.height(), cell.width() * std::max(1, c.width),
                    cell.height());
    const std::optional<Rgb> themed = cell_foreground(c, ansi);
    QColor fg = themed ? rgb(*themed) : default_fg;
    QColor bg = c.default_bg ? default_bg : rgb(c.bg);
    if (c.reverse) std::swap(fg, bg);
    if (cursor_here) std::swap(fg, bg);
    if (bg != default_bg) painter.fillRect(box, bg);
    if (!c.chars.empty() && c.chars != U" ") {
      painter.setFont(c.bold ? bold : font_);
      painter.setPen(fg);
      painter.drawText(box.left(), box.top() + fm.ascent(), QString::fromStdU32String(c.chars));
      if (c.underline) painter.drawLine(box.left(), box.bottom() - 1, box.right(), box.bottom() - 1);
      if (c.strike) painter.drawLine(box.left(), box.center().y(), box.right(), box.center().y());
    }
  };

  for (int r = 0; r < rows; ++r) {
    if (r < scroll) {
      const auto& line = screen_->scrollback_line(static_cast<std::size_t>(scroll - 1 - r));
      for (int col = 0; col < cols && col < static_cast<int>(line.size()); ++col) {
        draw_cell(r, col, line[static_cast<std::size_t>(col)], false);
      }
      continue;
    }
    const int screen_row = r - scroll;
    for (int col = 0; col < cols; ++col) {
      const bool cursor_here = hasFocus() && screen_->cursor_visible() && scroll == 0 &&
                               screen_row == screen_->cursor_row() && col == screen_->cursor_col();
      draw_cell(r, col, screen_->cell(screen_row, col), cursor_here);
    }
  }
  if (screen_->cursor_visible() && scroll == 0) {
    const QRect cursor(2 + screen_->cursor_col() * cell.width(), 2 + screen_->cursor_row() * cell.height(),
                       cell.width(), cell.height());
    if (hasFocus()) {
      // The cell was painted swapped above; an empty cell needs the block itself.
      const Cell under = screen_->cell(screen_->cursor_row(), screen_->cursor_col());
      if (under.chars.empty() || under.chars == U" ") painter.fillRect(cursor, QColor(theme.accent));
    } else {
      painter.setPen(QColor(theme.accent));
      painter.drawRect(cursor.adjusted(0, 0, -1, -1));
    }
  }
}

void TerminalView::keyPressEvent(QKeyEvent* event) {
  if (!screen_) return;
  const Qt::KeyboardModifiers m = event->modifiers();
  int mods = 0;
  if (m & Qt::ShiftModifier) mods |= kModShift;
  if (m & Qt::AltModifier) mods |= kModAlt;
  if (m & Qt::ControlModifier) mods |= kModCtrl;

  if ((m & Qt::ControlModifier) && (m & Qt::ShiftModifier) && event->key() == Qt::Key_V) {
    screen_->paste(QApplication::clipboard()->text().toStdString());
    return;
  }
  if ((m & Qt::ShiftModifier) && (event->key() == Qt::Key_PageUp || event->key() == Qt::Key_PageDown)) {
    const int page = std::max(1, screen_->rows() - 1);
    scroll_ += event->key() == Qt::Key_PageUp ? page : -page;
    scroll_ = std::clamp(scroll_, 0, static_cast<int>(screen_->scrollback_size()));
    update();
    return;
  }
  scroll_ = 0;
  if (auto key = special_key(event->key())) {
    screen_->key(*key, event->key() == Qt::Key_Backtab ? (mods | kModShift) : mods);
  } else if ((m & Qt::ControlModifier) && event->key() >= Qt::Key_A && event->key() <= Qt::Key_Z) {
    screen_->unichar(static_cast<char32_t>('a' + (event->key() - Qt::Key_A)), mods & ~kModShift);
  } else if (!event->text().isEmpty()) {
    for (char32_t c : event->text().toStdU32String()) {
      if (c < 0x20 || c == 0x7F) {
        send(std::string(1, static_cast<char>(c)));  // control characters Qt already composed
      } else {
        screen_->unichar(c, mods & kModAlt);
      }
    }
  } else {
    QWidget::keyPressEvent(event);
    return;
  }
  update();
}

void TerminalView::wheelEvent(QWheelEvent* event) {
  const int angle = event->angleDelta().y();
  if (!screen_ || angle == 0) {
    event->ignore();
    return;
  }
  WheelInput input;
  input.focused = hasFocus();
  input.session_id = session_id_;
  input.mouse_reporting = screen_->mouse_reporting();
  input.alt_screen = screen_->alt_screen();
  input.can_report_mouse = TerminalScreen::emulates();
  switch (wheel_action(input)) {
    case WheelAction::kIgnore:
      event->ignore();
      return;
    case WheelAction::kArrowKeys:
      scroll_ = 0;
      send(wheel_arrow_bytes(wheel_delta_y(angle)));
      break;
    case WheelAction::kMouseReport: {
      scroll_ = 0;
      const QSize cell = cell_size();
      const QPointF at = event->position();
      const int row = static_cast<int>((at.y() - 2) / cell.height());
      const int col = static_cast<int>((at.x() - 2) / cell.width());
      int mods = 0;
      if (event->modifiers() & Qt::ShiftModifier) mods |= kModShift;
      if (event->modifiers() & Qt::AltModifier) mods |= kModAlt;
      if (event->modifiers() & Qt::ControlModifier) mods |= kModCtrl;
      for (int i = 0; i < wheel_notches(angle); ++i) screen_->wheel_report(angle > 0, row, col, mods);
      break;
    }
    case WheelAction::kScrollback:
      scroll_ = std::clamp(scroll_ + wheel_scroll_lines(angle), 0, static_cast<int>(screen_->scrollback_size()));
      break;
  }
  event->accept();
  update();
}

void TerminalView::focusInEvent(QFocusEvent* event) {
  QWidget::focusInEvent(event);
  update();
}

void TerminalView::focusOutEvent(QFocusEvent* event) {
  QWidget::focusOutEvent(event);
  update();
}

}  // namespace rp::dashboard::ca_terminals
