#pragma once

#include "dashboard/core/json/json_util.hpp"

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::studio {

using rp::dashboard::json_util::JsonArray;
using rp::dashboard::json_util::JsonObject;
using rp::dashboard::json_util::JsonValue;

constexpr int64_t kMaxSeed = 2147483647;
constexpr size_t kMaxBriefLen = 1000;
constexpr size_t kMaxPromptLen = 4000;

struct StudioVariant {
    std::string id;
    std::string source;  // "human" | "llm"
    std::string prompt;
    bool accepted{false};

    static StudioVariant from_json(const JsonValue& v);
    JsonValue to_json() const;
};

struct StudioBoard {
    std::string id;
    std::string asset_id;
    std::string workflow;
    std::string brief;
    std::string prompt;
    int64_t seed{1};
    std::string status{"brief"};  // "brief" | "draft" | "review" | "queued"
    std::vector<StudioVariant> variants;
    std::string job_id;
    std::string created;

    static StudioBoard from_json(const JsonValue& v);
    JsonValue to_json() const;
};

struct AssistSuggestion {
    bool available{false};
    std::string text;
    std::string error;

    static AssistSuggestion from_json(const JsonValue& v);
};

struct AssistReply {
    StudioBoard board;
    AssistSuggestion suggestion;

    static AssistReply from_json(const JsonValue& v);
};

struct AcceptReply {
    StudioBoard board;
    std::string job_id;

    static AcceptReply from_json(const JsonValue& v);
};

struct BoardDraft {
    std::string asset_id;
    std::string workflow;
    std::string brief;
    std::string prompt;
    int64_t seed{1};
};

// Validates a BoardDraft against control/src/dashboard/review/studio.py rules.
// Returns empty string when valid, else a human-readable error.
std::string validate_board_draft(const BoardDraft& draft);
std::string validate_prompt_text(const std::string& prompt);
bool is_valid_asset_id(const std::string& asset_id);

// Route + payload builders
std::string boards_list_path();
std::string workflows_list_path();
std::string create_board_path();
std::string add_variant_path(const std::string& board_id);
std::string assist_board_path(const std::string& board_id);
std::string accept_variant_path(const std::string& board_id);

JsonValue build_create_board_payload(const BoardDraft& draft);
JsonValue build_add_variant_payload(const std::string& prompt);
JsonValue build_assist_payload();
JsonValue build_accept_payload(const std::string& variant_id, bool queue);

// Response parsers
std::vector<std::string> parse_workflows_response(const JsonValue& v);
std::vector<StudioBoard> parse_boards_response(const JsonValue& v);

// UI logic helpers (parity with dashboard/src/screens/Studio.tsx)
std::vector<std::string> effective_workflow_choices(const std::vector<std::string>& workflows,
                                                    const std::string& current_workflow);
std::vector<StudioBoard> filter_boards(const std::vector<StudioBoard>& boards,
                                       const std::string& query);
std::optional<StudioBoard> find_board(const std::vector<StudioBoard>& boards,
                                      const std::string& board_id);

}  // namespace rp::dashboard::studio
