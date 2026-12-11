#pragma once

// The grid canvas: a flat layer of panes placed from compute_rects() (as React's
// HarnessTerminalGrid did), so a terminal or web view is never reparented when the tree
// changes. Splitter handles drag a split's ratio; dragging a pane's title bar onto another
// pane moves it to that pane's edge or, in the middle, swaps the two.

#include <QLabel>
#include <QPointer>
#include <QPushButton>
#include <QString>
#include <QWidget>

#include <functional>
#include <map>
#include <string>

#include "browser_pane.hpp"
#include "grid_layout.hpp"
#include "pty_hub.hpp"
#include "terminal_grid_model.hpp"
#include "terminal_view.hpp"

class QWebEngineProfile;

namespace rp::dashboard::ca_terminals {

inline constexpr const char* kLeafMime = "application/x-ca-terminal-leaf";

// A terminal, llama.cpp or not-yet-connected pane.
class TerminalPane : public QWidget {
  Q_OBJECT

 public:
  TerminalPane(const NodePtr& leaf, QWidget* parent = nullptr);

  const std::string& leaf_id() const { return leaf_id_; }
  // Shows the leaf's state: a live session, a llama.cpp server, or a Connect prompt.
  // `spawn_serial` (TerminalGridModel::spawn_serial) tells a restart into the same session id
  // apart from the session already shown, so the view re-attaches and re-sizes the new PTY.
  void show_state(const NodePtr& leaf, const std::string& session_id, unsigned spawn_serial, PtyHub* hub,
                  bool busy, bool maximized);
  TerminalView* view() const { return view_; }
  QLabel* title_label() const { return title_; }
  QLabel* body_label() const { return body_; }
  QPushButton* connect_button() const { return connect_btn_; }
  QPushButton* maximize_button() const { return max_btn_; }
  QPushButton* close_button() const { return close_btn_; }
  QWidget* title_bar() const { return title_bar_; }
  const QString& exit_detail() const { return exit_detail_; }

 signals:
  void connect_clicked();
  void maximize_clicked();
  void close_clicked();
  void session_exited(const QString& detail);

 private:
  std::string leaf_id_;
  std::string attached_;
  unsigned attached_serial_ = 0;
  QWidget* title_bar_ = nullptr;
  QLabel* title_ = nullptr;
  QLabel* state_ = nullptr;
  QPushButton* connect_btn_ = nullptr;
  QPushButton* max_btn_ = nullptr;
  QPushButton* close_btn_ = nullptr;
  QLabel* body_ = nullptr;
  TerminalView* view_ = nullptr;
  QString exit_detail_;
};

class SplitterHandle : public QWidget {
  Q_OBJECT

 public:
  SplitterHandle(QWidget* parent, std::function<void(const SplitterHandle*, QPoint)> dragged);
  void set_info(const SplitterInfo& info);
  const SplitterInfo& info() const { return info_; }

 protected:
  void mousePressEvent(QMouseEvent* event) override;
  void mouseMoveEvent(QMouseEvent* event) override;
  void mouseReleaseEvent(QMouseEvent* event) override;
  void paintEvent(QPaintEvent* event) override;

 private:
  SplitterInfo info_;
  std::function<void(const SplitterHandle*, QPoint)> dragged_;
  bool dragging_ = false;
};

class GridCanvas : public QWidget {
  Q_OBJECT

 public:
  GridCanvas(TerminalGridModel* model, PtyHub* hub, QWidget* parent = nullptr);
  ~GridCanvas() override;

  void set_browser_profile(QWebEngineProfile* profile) { profile_ = profile; }
  void set_browser_policy(BrowserUrlPolicy policy) { policy_ = std::move(policy); }

  // Rebuilds the panes from the model (creating and deleting only what changed).
  void sync();

  TerminalPane* terminal_pane(const std::string& leaf_id) const;
  BrowserPane* browser_pane(const std::string& leaf_id) const;
  int pane_count() const { return static_cast<int>(panes_.size()); }
  int splitter_count() const { return static_cast<int>(splitters_.size()); }
  QLabel* empty_label() const { return empty_; }

  // Where a drop at `pos` (canvas coordinates) lands: the target leaf and the zone.
  std::pair<std::string, DropEdge> drop_target(QPoint pos) const;

 protected:
  void resizeEvent(QResizeEvent* event) override;
  void dragEnterEvent(QDragEnterEvent* event) override;
  void dragMoveEvent(QDragMoveEvent* event) override;
  void dropEvent(QDropEvent* event) override;
  bool eventFilter(QObject* watched, QEvent* event) override;

 private:
  void place();
  void start_drag(const std::string& leaf_id);

  TerminalGridModel* model_;
  PtyHub* hub_;
  QWebEngineProfile* profile_ = nullptr;
  BrowserUrlPolicy policy_;
  std::map<std::string, QPointer<QWidget>> panes_;
  std::map<std::string, SplitterHandle*> splitters_;
  QLabel* empty_ = nullptr;
  ComputedLayout computed_;
  QPoint press_pos_;
  std::string press_leaf_;
};

}  // namespace rp::dashboard::ca_terminals
