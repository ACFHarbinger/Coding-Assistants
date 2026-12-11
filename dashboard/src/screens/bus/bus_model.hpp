#pragma once

// Qt-free core for the native Agent Bus screen: parses the control API
// projections (/bus/claims, /bus/board, /bus/questions, /bus/feed) and formats
// summaries for the 4-tab dashboard screen (Board, Waiting on Cross, Claims &
// GPU, Raw Feed).

#include <cstdint>
#include <string>
#include <vector>

#include "core/json/json_lite.hpp"

namespace rp::dashboard::bus {

struct Claim {
  std::string id;
  int64_t line = 0;
  std::string ts;        // ISO "YYYY-MM-DDTHH:MM", empty when unknown
  std::string agent;     // canonical handle, e.g. "claude"
  std::string agent_label;
  std::string title;
  std::string task;
  std::vector<std::string> files;
  std::vector<int> gpu_slot_ids;
  int64_t age_minutes = -1;  // -1 = unknown
  bool time_known = true;
  bool stale = false;
};

struct GpuSlot {
  int slot = 0;
  bool held = false;
  std::string holder;
  std::string since;
  std::string title;
  int64_t age_minutes = -1;
  bool stale = false;
};

struct Report {
  std::string bus_path_name;
  int64_t posts = 0;
  int64_t stale_after_minutes = 120;
  std::vector<Claim> open_claims;
  std::vector<GpuSlot> gpu_slots;
  std::vector<Claim> stale;
};

struct BoardItem {
  std::string task;
  std::string title;
  std::string status;  // open | in_progress | blocked | review | done
  std::string assignee;
  std::string from;
  std::string updated_at;
  std::string branch;
  std::string last_event_id;
};

struct BoardReport {
  std::string bus_path_name;
  int64_t posts = 0;
  std::vector<BoardItem> items;
};

struct QuestionOption {
  std::string key;
  std::string label;
};

struct QuestionAnswer {
  std::string id;
  std::string ts;
  std::string from;
  std::string body;
};

struct Question {
  std::string id;
  std::string ts;
  std::string from;
  std::string task;
  std::string title;
  std::string body;
  std::vector<QuestionOption> options;
  bool answered = false;
  std::vector<QuestionAnswer> answers;
};

struct QuestionsReport {
  std::string bus_path_name;
  int64_t posts = 0;
  int64_t all_count = 0;
  int64_t waiting_count = 0;
  std::vector<Question> questions;
};

struct FeedEvent {
  std::string id;
  int64_t line = 0;
  std::string when;
  std::string agent;
  std::string kind;
  std::string task;
  std::string status;
  std::string title;
  std::string body;
  bool time_known = true;
};

struct FeedReport {
  std::string bus_path_name;
  int64_t posts = 0;
  std::vector<FeedEvent> events;
};

bool parse_report(const json_lite::Value& root, Report& out);
bool parse_board_report(const json_lite::Value& root, BoardReport& out);
bool parse_questions_report(const json_lite::Value& root, QuestionsReport& out);
bool parse_feed_report(const json_lite::Value& root, FeedReport& out);

// "2h05", "45m", "?" for unknown (< 0).
std::string format_age(int64_t minutes);

// "slot 0: free" / "slot 1: held by claude since 2026-12-02 02:45 (0h15) - title"
std::string slot_line(const GpuSlot& slot);

// "3 open claims, 1 stale; GPU: 1 held, 1 free"
std::string summary_line(const Report& report);

// "slot 0, 1" or "".
std::string slots_text(const std::vector<int>& ids);

// "3 tasks (1 open, 1 in_progress, 1 review)"
std::string board_summary_line(const BoardReport& board);

// "2 waiting on Cross (5 total)"
std::string questions_summary_line(const QuestionsReport& report);

// "12 events"
std::string feed_summary_line(const FeedReport& feed);

}  // namespace rp::dashboard::bus
