#pragma once

// Board tab kanban (lane D2): one column per Project Status option from
// GET /board/project, GitHub and bus cards with their agent fill (lane D1).
// GitHub cards drag to another column (POST /board/project/move); bus cards
// do not move here. Nothing moves until the server answers: a refused move
// shows the error and redraws the board as it was.

#include <QFrame>
#include <QHash>
#include <QLabel>
#include <QPoint>
#include <QPushButton>
#include <QScrollArea>
#include <QString>
#include <QTimer>
#include <QWidget>
#include <functional>
#include <string>
#include <vector>

#include "kanban_model.hpp"

class QHBoxLayout;
class QVBoxLayout;

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::bus {

inline constexpr const char* kKanbanCardMime = "application/x-rp-kanban-card";

class KanbanCardWidget : public QFrame {
  Q_OBJECT

 public:
  using DragFn = std::function<void(bool active)>;

  KanbanCardWidget(const KanbanCard& card, QWidget* parent = nullptr);
  const std::string& card_id() const { return id_; }
  void set_drag_callback(DragFn fn) { drag_cb_ = std::move(fn); }
  bool movable() const { return movable_; }

 protected:
  void mousePressEvent(QMouseEvent* event) override;
  void mouseMoveEvent(QMouseEvent* event) override;

 private:
  std::string id_;
  bool movable_ = false;
  QPoint press_pos_;
  DragFn drag_cb_{};
};

class KanbanColumnWidget : public QFrame {
  Q_OBJECT

 public:
  using AcceptFn = std::function<bool(const std::string& id)>;
  using DropFn = std::function<void(const std::string& id)>;

  KanbanColumnWidget(const KanbanColumn& column, AcceptFn accept, DropFn drop,
                     QWidget* parent = nullptr);
  const std::string& column_name() const { return name_; }
  QVBoxLayout* cards_layout() const { return cards_; }

 protected:
  void dragEnterEvent(QDragEnterEvent* event) override;
  void dragMoveEvent(QDragMoveEvent* event) override;
  void dropEvent(QDropEvent* event) override;

 private:
  std::string name_;
  AcceptFn accept_;
  DropFn drop_;
  QVBoxLayout* cards_ = nullptr;
};

class KanbanBoard : public QWidget {
  Q_OBJECT

 public:
  // Test seam: replaces the POST; the handler reports back with apply_move_reply().
  using MoveHandler = std::function<void(const std::string& id, const std::string& status)>;

  explicit KanbanBoard(QWidget* parent = nullptr);

  void set_api(ApiClient* api);
  void set_move_handler(MoveHandler handler);
  void reload();

  // While a card is being dragged, a new board is held back (redrawing would delete
  // the drag source) and drawn when the drag ends.
  void set_board(const ProjectBoard& board);
  void set_drag_active(bool active);
  bool drag_active() const { return drag_active_; }
  void show_load_error(const QString& error);

  // The drop path. False (and nothing sent) when the card cannot move there.
  bool request_move(const std::string& id, const std::string& status);
  void apply_move_reply(const MoveReply& reply);

  const ProjectBoard& board() const { return board_; }
  int column_count() const { return static_cast<int>(columns_.size()); }
  KanbanColumnWidget* column_widget(int i) const { return columns_.at(static_cast<size_t>(i)); }
  std::vector<std::string> column_card_ids(int i) const;
  KanbanCardWidget* card_widget(const std::string& id) const;
  QLabel* notice_label() const { return notice_; }
  QLabel* error_label() const { return error_; }
  QLabel* summary_label() const { return summary_; }
  QPushButton* refresh_button() const { return refresh_btn_; }
  QTimer* refresh_timer() const { return refresh_timer_; }
  const std::string& last_move_body() const { return last_move_body_; }
  bool move_in_flight() const { return move_in_flight_; }

 private:
  void render();
  void send_move(const std::string& id, const std::string& status);

  ApiClient* api_ = nullptr;
  MoveHandler move_handler_{};
  ProjectBoard board_{};
  bool loaded_ = false;
  bool move_in_flight_ = false;
  bool drag_active_ = false;
  bool has_pending_board_ = false;
  ProjectBoard pending_board_{};
  std::string last_move_body_;

  QPushButton* refresh_btn_ = nullptr;
  QLabel* summary_ = nullptr;
  QLabel* notice_ = nullptr;
  QLabel* error_ = nullptr;
  QScrollArea* scroll_ = nullptr;
  QWidget* strip_ = nullptr;
  QHBoxLayout* strip_layout_ = nullptr;
  QTimer* refresh_timer_ = nullptr;
  std::vector<KanbanColumnWidget*> columns_;
  QHash<QString, KanbanCardWidget*> cards_;
};

}  // namespace rp::dashboard::bus
