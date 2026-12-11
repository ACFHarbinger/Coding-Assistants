#pragma once

// Qt-free C++17 model for the native Dashboard Tasks screen (#222).
// Ports dashboard/src/screens/Tasks.tsx + dashboard/src/components/NoteReader.tsx
// against control/src/dashboard/{tasks,notes}.py.

#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace rp::dashboard::tasks {

inline constexpr const char* kOtherChoice = "__other__";

enum class TaskStatus {
  Pending,
  InProgress,
  Done,
  Rejected
};

enum class QuestionType {
  Single,
  Multi,
  Text,
  Short,
  Scale,
  YesNo
};

struct TaskItem {
  std::string worktree;
  std::string root;
  std::string path;

  std::string display_label() const;
};

struct HistoryEvent {
  std::string status;
  std::string at;
  std::string note;
};

struct NoteQuestion {
  std::string id;
  QuestionType type = QuestionType::Text;
  std::string prompt;
  bool required = true;
  std::string hint;

  // For Single & Multi.
  std::vector<std::string> options;
  bool allow_other = false;
  std::string other_label = "Something else";

  // For Scale.
  int min_value = 1;
  int max_value = 5;
  std::string low_label;
  std::string high_label;
};

// Typed answer value matching control/src/dashboard/overseer/notes.py `_clean_answer()`.
struct AnswerValue {
  QuestionType kind = QuestionType::Text;
  std::string text;                   // text / short / yesno ("yes" | "no")
  int scale_value = 0;                // scale integer
  std::string single_choice;          // single choice or kOtherChoice
  std::vector<std::string> choices;   // multi choices
  std::string other_text;             // single/multi "other" free text

  static AnswerValue make_text(std::string value, bool is_short = false);
  static AnswerValue make_yesno(std::string yn);
  static AnswerValue make_scale(int value);
  static AnswerValue make_single(std::string choice, std::string other = "");
  static AnswerValue make_multi(std::vector<std::string> selected, std::string other = "");
};

struct NoteDoc {
  std::string markdown;
  std::vector<NoteQuestion> questions;
};

struct TaskAnswers {
  std::map<std::string, AnswerValue> values;
  std::optional<std::string> saved_at;
  std::optional<std::string> submitted_at;
};

struct Task {
  std::string id;
  std::string title;
  std::string description;
  std::string where;
  std::string link;
  std::string created_by;
  std::string created_at;
  TaskStatus status = TaskStatus::Pending;
  std::optional<std::string> read_at;
  std::vector<TaskItem> items;
  std::vector<HistoryEvent> history;
  std::optional<NoteDoc> doc;
  std::optional<TaskAnswers> answers;

  bool is_unread() const { return !read_at.has_value(); }
  bool is_open() const {
    return status == TaskStatus::Pending || status == TaskStatus::InProgress;
  }
  std::string last_note() const;
};

struct TaskList {
  std::vector<Task> tasks;
  int unread = 0;
  int pending = 0;
  int open = 0;
};

// Document segment produced by splitting markdown around fenced ```ask blocks.
struct NoteSegment {
  enum class Kind { Markdown, AskBlock };
  Kind kind = Kind::Markdown;
  std::string markdown;                  // When Kind::Markdown
  std::vector<std::string> question_ids; // When Kind::AskBlock (in block order)
};

// Status & type conversions.
std::string to_string(TaskStatus status);
std::string status_label(TaskStatus status);
TaskStatus parse_task_status(std::string_view raw);
std::vector<TaskStatus> all_task_statuses();
bool can_transition(TaskStatus from, TaskStatus to);

std::string to_string(QuestionType type);
std::string question_kind_label(QuestionType type);
QuestionType parse_question_type(std::string_view raw);

// Parses GET /tasks and single-task responses (PATCH /tasks/<id>, PUT /tasks/<id>/answers).
bool parse_task_list_json(std::string_view json, TaskList& out, std::string* error_out = nullptr);
bool parse_task_json(std::string_view json, Task& out, std::string* error_out = nullptr);

// Groups tasks into the 4 canonical buckets preserving order.
std::map<TaskStatus, std::vector<Task>> group_tasks_by_status(const std::vector<Task>& tasks);

// Splits a note's markdown into interleaved Markdown prose chunks and AskBlock
// question-id lists, matching control/src/dashboard/overseer/notes.py and MarkdownView.tsx.
std::vector<NoteSegment> split_note_markdown(std::string_view markdown);

// Answer validation and plain-text summary (NoteReader.tsx parity).
bool is_answered(const NoteQuestion& q, const AnswerValue* value);
std::vector<std::string> missing_required_ids(const NoteDoc& doc,
                                              const std::map<std::string, AnswerValue>& values);
int count_answered(const NoteDoc& doc, const std::map<std::string, AnswerValue>& values);
std::string render_answer_text(const NoteQuestion& q, const AnswerValue* value);
std::string format_answers_summary(const NoteDoc& doc,
                                   const std::map<std::string, AnswerValue>& values);

// Request JSON builders matching control/src/dashboard/api/ & tasks.py.
std::string build_patch_task_payload(std::optional<TaskStatus> status,
                                     const std::string& note,
                                     std::optional<bool> read);
std::string build_answers_payload(const NoteDoc& doc,
                                  const std::map<std::string, AnswerValue>& values,
                                  bool submit);

}  // namespace rp::dashboard::tasks
