#include "video_tabs_widget.hpp"

#include <QAction>
#include <QHBoxLayout>
#include <QMenu>

namespace rp::dashboard::extract {

VideoTabsWidget::VideoTabsWidget(QWidget* parent) : QWidget(parent) {
  auto* layout = new QHBoxLayout(this);
  layout->setContentsMargins(0, 0, 0, 0);
  layout->setSpacing(0);

  tab_bar_ = new QTabBar(this);
  tab_bar_->setTabsClosable(true);
  tab_bar_->setExpanding(false);
  tab_bar_->setElideMode(Qt::ElideMiddle);
  tab_bar_->setDocumentMode(true);
  tab_bar_->setContextMenuPolicy(Qt::CustomContextMenu);
  layout->addWidget(tab_bar_, 1);

  connect(tab_bar_, &QTabBar::currentChanged, this, [this](int index) {
    if (!syncing_ && index >= 0) {
      emit tab_selected(index);
    }
  });
  connect(tab_bar_, &QTabBar::tabCloseRequested, this, [this](int index) {
    if (!syncing_ && index >= 0) {
      emit tab_close_requested(index);
    }
  });
  connect(tab_bar_, &QTabBar::customContextMenuRequested, this,
          &VideoTabsWidget::show_tab_context_menu);
}

void VideoTabsWidget::sync_from_session(const PlayerSession& session) {
  syncing_ = true;
  while (tab_bar_->count() > 0) {
    tab_bar_->removeTab(0);
  }
  const auto& tabs = session.tabs();
  for (size_t i = 0; i < tabs.size(); ++i) {
    const QString label = QString::fromStdString(tabs[i].title);
    const int idx = tab_bar_->addTab(label);
    tab_bar_->setTabToolTip(idx, QString::fromStdString(tabs[i].path));
  }
  if (session.active_index() >= 0 && session.active_index() < tab_bar_->count()) {
    tab_bar_->setCurrentIndex(session.active_index());
  }
  setVisible(!tabs.empty());
  syncing_ = false;
}

void VideoTabsWidget::show_tab_context_menu(const QPoint& pos) {
  const int index = tab_bar_->tabAt(pos);
  if (index < 0) return;

  QMenu menu(this);
  QAction* close_act = menu.addAction("Close Tab");
  QAction* close_others = menu.addAction("Close Other Tabs");
  close_others->setEnabled(tab_bar_->count() > 1);

  QAction* chosen = menu.exec(tab_bar_->mapToGlobal(pos));
  if (chosen == close_act) {
    emit tab_close_requested(index);
  } else if (chosen == close_others) {
    emit close_other_tabs_requested(index);
  }
}

}  // namespace rp::dashboard::extract
