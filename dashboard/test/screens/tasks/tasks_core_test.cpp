#include <cstdlib>
#include <iostream>
#include <string>

#include "core/json/json_lite.hpp"
#include "screens/tasks/tasks_model.hpp"

using namespace rp::dashboard::tasks;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

void test_status_and_transitions() {
  expect(parse_task_status("pending") == TaskStatus::Pending, "parse pending");
  expect(parse_task_status("in_progress") == TaskStatus::InProgress, "parse in_progress");
  expect(parse_task_status("done") == TaskStatus::Done, "parse done");
  expect(parse_task_status("rejected") == TaskStatus::Rejected, "parse rejected");

  expect(can_transition(TaskStatus::Pending, TaskStatus::InProgress), "pending -> in_progress");
  expect(can_transition(TaskStatus::Pending, TaskStatus::Done), "pending -> done");
  expect(can_transition(TaskStatus::Pending, TaskStatus::Rejected), "pending -> rejected");
  expect(!can_transition(TaskStatus::Done, TaskStatus::Rejected), "done !-> rejected");
  expect(can_transition(TaskStatus::Done, TaskStatus::Pending), "done -> pending (reopen)");
  expect(can_transition(TaskStatus::Rejected, TaskStatus::Pending), "rejected -> pending");
}

void test_markdown_ask_splitting() {
  const std::string md =
      "# Decision Note\n\n"
      "Choose your toolkit.\n\n"
      "```ask\n"
      "{\"id\":\"q1\",\"type\":\"single\",\"prompt\":\"Toolkit?\",\"options\":[\"Qt\",\"GTK\"]}\n"
      "```\n\n"
      "## Follow-up\n\n"
      "```ask\n"
      "[{\"id\":\"q2\",\"type\":\"yesno\",\"prompt\":\"Proceed?\"},\n"
      " {\"id\":\"q3\",\"type\":\"scale\",\"prompt\":\"Priority\",\"min\":1,\"max\":5}]\n"
      "```\n\n"
      "Thanks.\n";

  const auto segs = split_note_markdown(md);
  expect(segs.size() == 5, "5 alternating markdown/ask segments");
  expect(segs[0].kind == NoteSegment::Kind::Markdown, "seg 0 markdown");
  expect(segs[1].kind == NoteSegment::Kind::AskBlock && segs[1].question_ids.size() == 1 &&
             segs[1].question_ids[0] == "q1",
         "seg 1 ask q1");
  expect(segs[2].kind == NoteSegment::Kind::Markdown, "seg 2 markdown");
  expect(segs[3].kind == NoteSegment::Kind::AskBlock && segs[3].question_ids.size() == 2 &&
             segs[3].question_ids[0] == "q2" && segs[3].question_ids[1] == "q3",
         "seg 3 ask array [q2, q3]");
  expect(segs[4].kind == NoteSegment::Kind::Markdown, "seg 4 trailing markdown");
}

void test_parse_tasks_and_answers_payload() {
  const std::string payload = R"json({
    "unread": 1,
    "pending": 1,
    "open": 1,
    "tasks": [
      {
        "id": "0123456789abcdef0123456789abcdef",
        "title": "Toolkit Decision",
        "description": "Pick C++ toolkit",
        "where": "Tasks",
        "link": "#/tasks?open=0123456789abcdef0123456789abcdef",
        "created_by": "claude",
        "created_at": "2026-11-25T12:00:00Z",
        "status": "pending",
        "read_at": null,
        "items": [{"worktree": "art-lab", "root": "concepts", "path": "mob-1/a.png"}],
        "history": [
          {"status": "pending", "at": "2026-11-25T12:00:00Z"},
          {"status": "pending", "at": "2026-11-25T12:05:00Z", "note": "Need answer soon"}
        ],
        "doc": {
          "markdown": "# Intro\n```ask\n{\"id\":\"q_single\",\"type\":\"single\",\"prompt\":\"Pick\",\"options\":[\"Qt\",\"SDL\"],\"other\":true}\n```\n",
          "questions": [
            {"id": "q_single", "type": "single", "prompt": "Pick", "required": true, "options": ["Qt", "SDL"], "other": true, "other_label": "Custom"},
            {"id": "q_multi", "type": "multi", "prompt": "Features", "required": true, "options": ["mpv", "tabs"], "other": true},
            {"id": "q_text", "type": "text", "prompt": "Notes", "required": false},
            {"id": "q_short", "type": "short", "prompt": "Codename", "required": true},
            {"id": "q_scale", "type": "scale", "prompt": "Urgency", "required": true, "min": 1, "max": 5, "low_label": "Low", "high_label": "High"},
            {"id": "q_yesno", "type": "yesno", "prompt": "Ship it?", "required": true}
          ]
        },
        "answers": {
          "values": {
            "q_single": {"choice": "Qt", "other": ""}
          },
          "saved_at": "2026-11-25T12:06:00Z",
          "submitted_at": null
        }
      }
    ]
  })json";

  TaskList list;
  std::string err;
  expect(parse_task_list_json(payload, list, &err), "parse_task_list_json succeeds");
  expect(list.unread == 1 && list.pending == 1 && list.open == 1, "counts parsed");
  expect(list.tasks.size() == 1, "1 task parsed");

  const Task& t = list.tasks[0];
  expect(t.is_unread() && t.is_open(), "unread & open");
  expect(t.last_note() == "Need answer soon", "last_note");
  expect(t.items.size() == 1 && t.items[0].display_label() == "art-lab:concepts/mob-1/a.png",
         "item display label");
  expect(t.doc.has_value() && t.doc->questions.size() == 6, "6 questions parsed");
  expect(t.answers.has_value() && t.answers->values.size() == 1, "1 pre-saved answer");

  std::map<std::string, AnswerValue> vals = t.answers->values;
  expect(count_answered(*t.doc, vals) == 1, "1 answered");
  expect(missing_required_ids(*t.doc, vals).size() == 4, "4 required left");

  // Single "other" without text does not count as answered.
  vals["q_single"] = AnswerValue::make_single(kOtherChoice, "   ");
  expect(!is_answered(t.doc->questions[0], &vals["q_single"]), "blank other not answered");
  vals["q_single"] = AnswerValue::make_single(kOtherChoice, "Qt 6 Widgets");
  expect(is_answered(t.doc->questions[0], &vals["q_single"]), "filled other answered");

  vals["q_multi"] = AnswerValue::make_multi({"mpv", "tabs"}, "shortcuts");
  vals["q_short"] = AnswerValue::make_text("NativeDashboard", true);
  vals["q_scale"] = AnswerValue::make_scale(5);
  vals["q_yesno"] = AnswerValue::make_yesno("yes");

  expect(missing_required_ids(*t.doc, vals).empty(), "0 required missing after answering all");
  expect(count_answered(*t.doc, vals) == 5, "5 answered (optional text blank)");

  const std::string summary = format_answers_summary(*t.doc, vals);
  expect(summary.find("[q_single] Pick\n  -> other: Qt 6 Widgets") != std::string::npos,
         "summary includes single other");
  expect(summary.find("[q_multi] Features\n  -> mpv; tabs; other: shortcuts") != std::string::npos,
         "summary includes multi");

  const std::string body = build_answers_payload(*t.doc, vals, true);
  rp::dashboard::json_lite::Value parsed;
  expect(rp::dashboard::json_lite::parse(body, parsed) && parsed.is_object(), "answers payload valid JSON");
  expect(parsed.bool_or("submit", false), "submit=true");
  const auto* ans = parsed.find("answers");
  expect(ans && ans->is_object(), "answers object present");
  expect(ans->find("q_text") == nullptr, "blank optional text omitted");
  expect(ans->int_or("q_scale", 0) == 5, "scale serialized as integer 5");
  expect(ans->string_or("q_yesno") == "yes", "yesno serialized as string");

  const std::string patch = build_patch_task_payload(TaskStatus::Done, "Approved", true);
  rp::dashboard::json_lite::Value pval;
  expect(rp::dashboard::json_lite::parse(patch, pval) && pval.string_or("status") == "done" &&
             pval.string_or("note") == "Approved" && pval.bool_or("read", false),
         "patch payload valid");
}

}  // namespace

int main() {
  test_status_and_transitions();
  test_markdown_ask_splitting();
  test_parse_tasks_and_answers_payload();
  std::cout << "tasks_core_tests: ALL PASS\n";
  return 0;
}
