#pragma once

#include <QLineEdit>

#include <cstdint>

#include "time_format.hpp"

namespace rp::dashboard::extract {

// Click-to-type editable timestamp widget (parity rows 20 & 21).
// Displays `format_time_ms(ms, format)` while unfocused; typing does not get
// clobbered by live playback ticks; Enter commits `parse_time_ms()`, Esc reverts.
class TimeInputWidget : public QLineEdit {
  Q_OBJECT

 public:
  explicit TimeInputWidget(QWidget* parent = nullptr);

  void set_time_ms(int64_t ms);
  void set_duration_ms(int64_t duration_ms);
  void set_display_format(TimeDisplayFormat fmt);

  int64_t time_ms() const { return time_ms_; }
  TimeDisplayFormat display_format() const { return format_; }

 signals:
  void time_committed(qint64 ms);
  void invalid_time_entered(const QString& raw_text);

 protected:
  void focusInEvent(QFocusEvent* event) override;
  void focusOutEvent(QFocusEvent* event) override;
  void keyPressEvent(QKeyEvent* event) override;

 private:
  void sync_display();
  void commit_current_text();
  void set_invalid_state(bool invalid);

  int64_t time_ms_ = 0;
  int64_t duration_ms_ = 0;
  TimeDisplayFormat format_ = TimeDisplayFormat::MsMs;
  bool editing_ = false;
};

}  // namespace rp::dashboard::extract
