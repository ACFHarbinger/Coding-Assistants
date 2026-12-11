// Offscreen GUI smoke for the Board tab kanban: columns and cards from a fixture,
// agent fills, STALE marking, drop -> move request, refused move snaps back.
// With RP_KANBAN_SHOT_DIR set it also saves one PNG per theme there (never by default).

#include <QApplication>
#include <QDir>
#include <QDropEvent>
#include <QFile>
#include <QMimeData>
#include <QVBoxLayout>
#include <iostream>
#include <string>

#include "core/json/json_lite.hpp"
#include "core/theme.hpp"
#include "screens/bus/kanban_board.hpp"
#include "support/isolated_settings.hpp"

using namespace rp::dashboard::bus;

namespace {

ProjectBoard load_board(const char* name) {
  QFile file(QStringLiteral(BUS_FIXTURE_DIR "/%1").arg(QLatin1String(name)));
  if (!file.open(QIODevice::ReadOnly)) qFatal("missing fixture %s", name);
  rp::dashboard::json_lite::Value root;
  ProjectBoard board;
  if (!rp::dashboard::json_lite::parse(file.readAll().toStdString(), root) ||
      !parse_project_board(root, board)) {
    qFatal("bad fixture %s", name);
  }
  return board;
}

int index_of(const std::vector<std::string>& ids, const std::string& id) {
  for (size_t i = 0; i < ids.size(); ++i) {
    if (ids[i] == id) return static_cast<int>(i);
  }
  return -1;
}

void save_shots(const QString& dir) {
  QDir().mkpath(dir);
  for (auto theme : rp::dashboard::known_theme_ids()) {
    for (const bool cached : {false, true}) {
      QWidget host;
      host.setStyleSheet(QString::fromStdString(rp::dashboard::stylesheet_for_theme(theme)));
      auto* layout = new QVBoxLayout(&host);
      auto* board = new KanbanBoard(&host);
      layout->addWidget(board);
      ProjectBoard b = load_board("project_board_live.json");
      if (cached) {
        b.source = "cache";
        b.notice = "GitHub unreachable: sample notice";
      }
      board->set_board(b);
      host.resize(1860, 640);
      host.show();
      QApplication::processEvents();
      const QString path = QString("%1/kanban-%2%3.png")
                               .arg(dir, QString::fromUtf8(theme.data(), static_cast<int>(theme.size())),
                                    cached ? "-cache" : "");
      if (!host.grab().save(path)) std::cerr << "could not save " << path.toStdString() << "\n";
      std::cout << "wrote " << path.toStdString() << "\n";
    }
  }
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  int failures = 0;
  auto check = [&](bool cond, const char* msg) {
    if (!cond) {
      std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
      ++failures;
    }
  };

  KanbanBoard board;
  std::string moved_id;
  std::string moved_status;
  int move_calls = 0;
  board.set_move_handler([&](const std::string& id, const std::string& status) {
    moved_id = id;
    moved_status = status;
    ++move_calls;
  });
  check(board.refresh_timer()->interval() == 60 * 1000, "refresh every 60 s");

  const ProjectBoard live = load_board("project_board_live.json");
  board.set_board(live);
  check(board.column_count() == 7, "one column per entry");
  check(board.column_widget(6)->column_name() == "Icebox", "trailing unknown column");
  check(board.column_card_ids(0).size() == 2, "Backlog has 2 cards");
  check(board.notice_label()->isHidden(), "no notice when live");
  check(board.summary_label()->text().contains("10 cards (3 bus)"), "summary");

  // Agent fill and STALE marking.
  auto* claude = board.card_widget("PVTI_item01");
  check(claude && claude->styleSheet().contains("#E8833A"), "claude fill");
  check(claude && claude->styleSheet().contains("color: #000000"), "claude black text");
  auto* nobody = board.card_widget("PVTI_item02");
  check(nobody && !nobody->styleSheet().contains("background: #"), "no agent, no fill");
  auto* cross = board.card_widget("PVTI_item07");
  check(cross && !cross->styleSheet().contains("background: #"), "Cross keeps theme background");
  auto* stale = board.card_widget("bus:T-0902");
  check(stale && stale->styleSheet().contains("#7E57C2"), "stale card keeps its fill");
  check(stale && stale->styleSheet().contains("border-left: 3px solid"), "stale red edge");
  check(stale && stale->findChild<QLabel*>("kanbanStaleBadge") != nullptr, "STALE badge");
  check(claude && claude->findChild<QLabel*>("kanbanStaleBadge") == nullptr, "fresh: no badge");
  auto* updated = claude ? claude->findChild<QLabel*>("kanbanCardUpdated") : nullptr;
  check(updated && updated->text() == "Updated 2026-12-11 03:10 UTC", "GitHub item update time");
  check(nobody && !nobody->findChild<QLabel*>("kanbanCardUpdated"), "missing time stays hidden");
  auto* labels = claude ? claude->findChild<QLabel*>("kanbanCardLabels") : nullptr;
  check(labels && labels->text().contains("lane:D1"), "GitHub card labels");
  auto* meta = claude ? claude->findChild<QLabel*>("kanbanCardMeta") : nullptr;
  check(meta && meta->text().contains("#101") && meta->text().contains("lane D1"), "card meta");
  check(claude && claude->movable() && !board.card_widget("bus:T-0901")->movable(),
        "github movable, bus not");

  // Bus cards do not move.
  check(!board.request_move("bus:T-0901", "Done"), "bus card refused");
  check(move_calls == 0, "no request for a bus card");

  // Dragging a bus card over a column is refused.
  QMimeData bus_mime;
  bus_mime.setData(kKanbanCardMime, QByteArray("bus:T-0901"));
  QDragEnterEvent bus_enter(QPoint(10, 10), Qt::MoveAction, &bus_mime, Qt::LeftButton,
                            Qt::NoModifier);
  QApplication::sendEvent(board.column_widget(5), &bus_enter);
  check(!bus_enter.isAccepted(), "column refuses a bus card");

  // A drop on the Done column (Qt needs the drag-enter first) sends the move.
  QMimeData mime;
  mime.setData(kKanbanCardMime, QByteArray("PVTI_item01"));
  auto* done_col = board.column_widget(5);
  QDragEnterEvent enter(QPoint(10, 10), Qt::MoveAction, &mime, Qt::LeftButton, Qt::NoModifier);
  QApplication::sendEvent(done_col, &enter);
  check(enter.isAccepted(), "column accepts a github card");
  QDropEvent drop(QPointF(10, 10), Qt::MoveAction, &mime, Qt::LeftButton, Qt::NoModifier);
  QApplication::sendEvent(done_col, &drop);
  check(move_calls == 1 && moved_id == "PVTI_item01" && moved_status == "Done", "drop -> move");
  check(board.last_move_body() == R"({"id":"PVTI_item01","status":"Done"})", "move body");
  check(board.move_in_flight(), "move in flight");
  check(index_of(board.column_card_ids(0), "PVTI_item01") >= 0, "no optimistic move");

  // Refused: error shown, card snaps back to Backlog.
  MoveReply refused;
  refused.error = "GitHub: HTTP 502";
  board.apply_move_reply(refused);
  QApplication::processEvents();
  check(!board.move_in_flight(), "move settled");
  check(!board.error_label()->isHidden(), "error shown");
  check(board.error_label()->text().contains("GitHub: HTTP 502"), "error text");
  check(index_of(board.column_card_ids(0), "PVTI_item01") >= 0, "snapped back to Backlog");
  check(index_of(board.column_card_ids(5), "PVTI_item01") < 0, "not in Done");

  // Accepted: redraw from the returned board.
  check(board.request_move("PVTI_item01", "Done"), "second move sent");
  MoveReply ok;
  ok.ok = true;
  ok.has_board = true;
  ok.board = live;
  KanbanCard card = ok.board.columns[0].cards[0];
  ok.board.columns[0].cards.erase(ok.board.columns[0].cards.begin());
  card.status = "Done";
  ok.board.columns[5].cards.push_back(card);
  board.apply_move_reply(ok);
  QApplication::processEvents();
  check(index_of(board.column_card_ids(5), "PVTI_item01") >= 0, "moved to Done");
  check(index_of(board.column_card_ids(0), "PVTI_item01") < 0, "left Backlog");
  check(board.error_label()->isHidden(), "error cleared");

  // A drop that lands on a card (as a real one does) reaches its column.
  MoveReply settle;
  settle.error = "test";
  QMimeData mime2;
  mime2.setData(kKanbanCardMime, QByteArray("PVTI_item03"));
  auto* target = board.card_widget("PVTI_item04");  // in Blocked
  QDragEnterEvent enter2(QPoint(5, 5), Qt::MoveAction, &mime2, Qt::LeftButton, Qt::NoModifier);
  QApplication::sendEvent(target, &enter2);
  QDropEvent drop2(QPointF(5, 5), Qt::MoveAction, &mime2, Qt::LeftButton, Qt::NoModifier);
  QApplication::sendEvent(target, &drop2);
  check(moved_id == "PVTI_item03" && moved_status == "Blocked", "drop on a card -> its column");
  board.apply_move_reply(settle);

  // A board arriving mid-drag waits for the drag to end.
  board.set_drag_active(true);
  board.set_board(load_board("project_board_cache.json"));
  check(board.column_count() == 7, "no redraw while dragging");
  board.set_drag_active(false);
  check(board.column_count() == 2, "held board drawn after the drag");

  // Cache and none sources show the notice line.
  board.set_board(load_board("project_board_cache.json"));
  check(!board.notice_label()->isHidden() &&
            board.notice_label()->text().contains("GitHub unreachable"),
        "cache notice");
  board.set_board(load_board("project_board_none.json"));
  check(board.notice_label()->text().contains("bus tasks only"), "none notice");
  check(board.column_count() == 6, "default columns");

  const QByteArray shot_dir = qgetenv("RP_KANBAN_SHOT_DIR");
  if (!shot_dir.isEmpty()) save_shots(QString::fromLocal8Bit(shot_dir));

  if (failures == 0) std::cout << "kanban_gui_smoke_test OK\n";
  return failures == 0 ? 0 : 1;
}
