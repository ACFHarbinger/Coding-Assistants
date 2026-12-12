#pragma once

// One terminal pane's screen (plan D4): libvterm cells painted with QPainter, keys sent to the
// pane's PTY, the widget size sent as the PTY size. Default colours come from the active
// theme (core/theme.hpp); the 16 ANSI colours from that theme's AnsiPalette (terminal_screen.hpp),
// other SGR colours from libvterm. The wheel follows wheel_action(): a focused pane scrolls back,
// or gives the wheel to the program (Grok, mouse reporting, the alternate screen).

#include <QFont>
#include <QPointer>
#include <QString>
#include <QWidget>

#include <memory>
#include <string>

#include "pty_hub.hpp"
#include "terminal_screen.hpp"

namespace rp::dashboard::ca_terminals {

class TerminalView : public QWidget {
  Q_OBJECT

 public:
  explicit TerminalView(QWidget* parent = nullptr);

  // Shows `session_id` of `hub`: replays its retained output, then follows it live.
  void attach(PtyHub* hub, const std::string& session_id);
  const std::string& session_id() const { return session_id_; }

  TerminalScreen* screen() const { return screen_.get(); }
  int rows() const { return screen_ ? screen_->rows() : 0; }
  int cols() const { return screen_ ? screen_->cols() : 0; }
  QSize cell_size() const;

 signals:
  void exited(const QString& detail);

 protected:
  void paintEvent(QPaintEvent* event) override;
  void resizeEvent(QResizeEvent* event) override;
  void keyPressEvent(QKeyEvent* event) override;
  void wheelEvent(QWheelEvent* event) override;
  void focusInEvent(QFocusEvent* event) override;
  void focusOutEvent(QFocusEvent* event) override;
  bool focusNextPrevChild(bool) override { return false; }  // Tab goes to the program

 private:
  void apply_size(bool force = false);  // force: tell the PTY even when the grid is unchanged
  void send(const std::string& bytes);

  QPointer<PtyHub> hub_;
  std::string session_id_;
  std::unique_ptr<TerminalScreen> screen_;
  QFont font_;
  int scroll_ = 0;  // lines scrolled back
};

}  // namespace rp::dashboard::ca_terminals
