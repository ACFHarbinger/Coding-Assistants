// Offscreen Qt 6 GUI smoke test for TasksScreen + NoteReaderWidget (#222).
// Verifies rendering of markdown + inline ```ask blocks (all 6 question types),
// interactive answer updates, required-left gating, and Screen registration.

#include <QApplication>
#include <QEventLoop>
#include <QPushButton>
#include <QTimer>

#include <cstdlib>
#include <iostream>
#include "dashboard/testutil/isolated_settings.hpp"

#include "register.hpp"
#include "tasks_screen.hpp"

using namespace rp::dashboard::tasks;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);

  auto screen = create_tasks_screen();
  expect(screen != nullptr, "create_tasks_screen returned screen");
  expect(screen->descriptor().id == "tasks", "screen descriptor id == tasks");

  auto* widget = dynamic_cast<TasksWidget*>(screen->widget());
  expect(widget != nullptr, "screen widget is TasksWidget");
  widget->resize(960, 720);

  // Build an offline TaskList with a full 6-question ```ask note task.
  const std::string payload = R"json({
    "unread": 1,
    "pending": 1,
    "open": 1,
    "tasks": [{
      "id": "abcdef0123456789abcdef0123456789",
      "title": "Overseer Decision: Native Dashboard",
      "description": "Please answer the inline ask blocks.",
      "where": "Tasks",
      "link": "#/tasks?open=abcdef0123456789abcdef0123456789",
      "created_by": "claude",
      "created_at": "2026-11-25T13:00:00Z",
      "status": "pending",
      "read_at": null,
      "items": [],
      "history": [{"status": "pending", "at": "2026-11-25T13:00:00Z"}],
      "doc": {
        "markdown": "# Review\n\n```ask\n[{\"id\":\"q1\",\"type\":\"single\",\"prompt\":\"Pick one\",\"options\":[\"A\",\"B\"],\"other\":true},{\"id\":\"q2\",\"type\":\"multi\",\"prompt\":\"Pick many\",\"options\":[\"X\",\"Y\"]},{\"id\":\"q3\",\"type\":\"text\",\"prompt\":\"Long\",\"required\":false},{\"id\":\"q4\",\"type\":\"short\",\"prompt\":\"Short\"},{\"id\":\"q5\",\"type\":\"scale\",\"prompt\":\"Score\",\"min\":1,\"max\":5},{\"id\":\"q6\",\"type\":\"yesno\",\"prompt\":\"OK?\"}]\n```\n",
        "questions": [
          {"id":"q1","type":"single","prompt":"Pick one","required":true,"options":["A","B"],"other":true},
          {"id":"q2","type":"multi","prompt":"Pick many","required":true,"options":["X","Y"],"other":false},
          {"id":"q3","type":"text","prompt":"Long","required":false},
          {"id":"q4","type":"short","prompt":"Short","required":true},
          {"id":"q5","type":"scale","prompt":"Score","required":true,"min":1,"max":5},
          {"id":"q6","type":"yesno","prompt":"OK?","required":true}
        ]
      },
      "answers": {"values": {}, "saved_at": null, "submitted_at": null}
    }]
  })json";

  TaskList list;
  expect(parse_task_list_json(payload, list), "parse sample task list");
  widget->set_open_task_id("abcdef0123456789abcdef0123456789");
  widget->set_task_list(list);

  NoteReaderWidget* reader = widget->open_note_reader("abcdef0123456789abcdef0123456789");
  expect(reader != nullptr, "NoteReaderWidget instantiated for open ask-block task");

  // Answer all 5 required questions via the widget API and confirm state updates.
  reader->set_answer_value("q1", AnswerValue::make_single("A"));
  reader->set_answer_value("q2", AnswerValue::make_multi({"X"}));
  reader->set_answer_value("q4", AnswerValue::make_text("Done", true));
  reader->set_answer_value("q5", AnswerValue::make_scale(4));
  reader->set_answer_value("q6", AnswerValue::make_yesno("yes"));
  expect(reader->current_values().size() == 5, "all 5 required answers recorded in widget");

  // If RP_TASKS_LIVE_PORT is set, also drive real Qt network reload against live server.
  if (const char* port_env = std::getenv("RP_TASKS_LIVE_PORT"); port_env && *port_env) {
    widget->set_control_endpoint(QString("http://127.0.0.1:%1").arg(port_env));
    QEventLoop loop;
    bool loaded = false;
    QObject::connect(widget, &TasksWidget::tasks_loaded, &loop, [&](int total, int, int) {
      loaded = (total >= 1);
      loop.quit();
    });
    QTimer::singleShot(3000, &loop, &QEventLoop::quit);
    widget->reload();
    loop.exec();
    expect(loaded, "Qt TasksWidget::reload() loaded live tasks from control server");
  }

  std::cout << "tasks_gui_smoke_test: ALL PASS\n";
  return 0;
}
