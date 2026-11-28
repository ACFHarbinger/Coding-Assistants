#pragma once

// Shared loading / empty / error status strip for every dashboard screen
// (#252). One visual language across all 24 screens: a busy indicator and
// text while fetching, a plain-language empty state that says what to do
// next, and a clear error with an optional Retry button. Screens call
// setLoading() before a fetch batch and clear()/set the next state when a
// reply lands, so a stale "Connection refused" clears itself as soon as the
// server is back (the shell re-activates the active screen on recovery, and
// the retry button re-triggers the screen's own reload).

#include <QFrame>
#include <QString>

class QLabel;
class QProgressBar;
class QPushButton;

namespace rp::dashboard::common {

class ScreenStatusStrip : public QFrame {
  Q_OBJECT

 public:
  enum class State { Hidden, Loading, Empty, Error };
  Q_ENUM(State)

  explicit ScreenStatusStrip(QWidget* parent = nullptr);

  void set_loading(const QString& text = QString());
  // Empty state: what this view shows and the next action to take.
  void set_empty(const QString& title, const QString& hint = QString());
  void set_error(const QString& text);
  void clear();

  State state() const { return state_; }
  QString text() const;

  // Clears the strip only while it is still in Loading state — call when one
  // fetch of a batch completes so a later Empty/Error set by a sibling reply
  // is never wiped.
  void settle();

 signals:
  void retry_clicked();

 private:
  void rebuild();

  State state_ = State::Hidden;
  QString title_;
  QString hint_;
  QLabel* icon_label_ = nullptr;
  QLabel* title_label_ = nullptr;
  QLabel* hint_label_ = nullptr;
  QProgressBar* busy_ = nullptr;
  QPushButton* retry_button_ = nullptr;
};

}  // namespace rp::dashboard::common
