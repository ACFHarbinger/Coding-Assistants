#pragma once

#include <QTabBar>
#include <QWidget>

#include "player_session.hpp"

namespace rp::dashboard::extract {

// Multi-video closable tab strip (parity rows 12-16).
// Syncs with `PlayerSession` and emits user intent for switching/closing tabs.
class VideoTabsWidget : public QWidget {
  Q_OBJECT

 public:
  explicit VideoTabsWidget(QWidget* parent = nullptr);

  void sync_from_session(const PlayerSession& session);
  int count() const { return tab_bar_->count(); }
  int current_index() const { return tab_bar_->currentIndex(); }

 signals:
  void tab_selected(int index);
  void tab_close_requested(int index);
  void close_other_tabs_requested(int keep_index);

 private:
  void show_tab_context_menu(const QPoint& pos);

  QTabBar* tab_bar_ = nullptr;
  bool syncing_ = false;
};

}  // namespace rp::dashboard::extract
