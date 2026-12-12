#include "studio_model.hpp"

#include <algorithm>
#include <cctype>

namespace rp::dashboard::studio {

namespace {

std::string to_lower(std::string s) {
    for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}

std::string trim(const std::string& s) {
    size_t b = 0;
    while (b < s.size() && std::isspace(static_cast<unsigned char>(s[b]))) ++b;
    size_t e = s.size();
    while (e > b && std::isspace(static_cast<unsigned char>(s[e - 1]))) --e;
    return s.substr(b, e - b);
}

}  // namespace

StudioVariant StudioVariant::from_json(const JsonValue& v) {
    StudioVariant out;
    if (const auto* f = v.find("id")) out.id = f->as_string();
    if (const auto* f = v.find("source")) out.source = f->as_string("human");
    if (const auto* f = v.find("prompt")) out.prompt = f->as_string();
    if (const auto* f = v.find("accepted")) out.accepted = f->as_bool(false);
    return out;
}

JsonValue StudioVariant::to_json() const {
    JsonObject obj;
    obj["id"] = id;
    obj["source"] = source;
    obj["prompt"] = prompt;
    obj["accepted"] = accepted;
    return JsonValue(std::move(obj));
}

StudioBoard StudioBoard::from_json(const JsonValue& v) {
    StudioBoard b;
    if (const auto* f = v.find("id")) b.id = f->as_string();
    if (const auto* f = v.find("asset_id")) b.asset_id = f->as_string();
    if (const auto* f = v.find("workflow")) b.workflow = f->as_string();
    if (const auto* f = v.find("brief")) b.brief = f->as_string();
    if (const auto* f = v.find("prompt")) b.prompt = f->as_string();
    if (const auto* f = v.find("seed")) b.seed = f->as_int(0);
    if (const auto* f = v.find("status")) b.status = f->as_string("brief");
    if (const auto* f = v.find("job_id")) b.job_id = f->as_string();
    if (const auto* f = v.find("created")) b.created = f->as_string();
    if (const auto* vars = v.find("variants"); vars && vars->is_array()) {
        for (const auto& elem : *vars->as_array()) {
            if (elem.is_object()) b.variants.push_back(StudioVariant::from_json(elem));
        }
    }
    return b;
}

JsonValue StudioBoard::to_json() const {
    JsonObject obj;
    obj["id"] = id;
    obj["asset_id"] = asset_id;
    obj["workflow"] = workflow;
    obj["brief"] = brief;
    obj["prompt"] = prompt;
    obj["seed"] = seed;
    obj["status"] = status;
    obj["job_id"] = job_id;
    obj["created"] = created;
    JsonArray arr;
    for (const auto& var : variants) arr.push_back(var.to_json());
    obj["variants"] = JsonValue(std::move(arr));
    return JsonValue(std::move(obj));
}

AssistSuggestion AssistSuggestion::from_json(const JsonValue& v) {
    AssistSuggestion s;
    if (const auto* f = v.find("available")) s.available = f->as_bool(false);
    if (const auto* f = v.find("text")) s.text = f->as_string();
    if (const auto* f = v.find("error")) s.error = f->as_string();
    return s;
}

AssistReply AssistReply::from_json(const JsonValue& v) {
    AssistReply r;
    if (const auto* f = v.find("board"); f && f->is_object()) r.board = StudioBoard::from_json(*f);
    if (const auto* f = v.find("suggestion"); f && f->is_object()) r.suggestion = AssistSuggestion::from_json(*f);
    return r;
}

AcceptReply AcceptReply::from_json(const JsonValue& v) {
    AcceptReply r;
    if (const auto* f = v.find("board"); f && f->is_object()) r.board = StudioBoard::from_json(*f);
    if (const auto* job = v.find("job"); job && job->is_object()) {
        if (const auto* id = job->find("id")) r.job_id = id->as_string();
    }
    return r;
}

bool is_valid_asset_id(const std::string& asset_id) {
    if (asset_id.empty() || asset_id.size() > 81) return false;
    if (!std::isalnum(static_cast<unsigned char>(asset_id[0]))) return false;
    for (size_t i = 1; i < asset_id.size(); ++i) {
        unsigned char c = static_cast<unsigned char>(asset_id[i]);
        if (!(std::isalnum(c) || c == '_' || c == '.' || c == '-')) return false;
    }
    return true;
}

std::string validate_prompt_text(const std::string& prompt) {
    if (trim(prompt).empty()) return "prompt is empty";
    if (prompt.size() > kMaxPromptLen) return "prompt is too long";
    return "";
}

std::string validate_board_draft(const BoardDraft& draft) {
    if (!is_valid_asset_id(draft.asset_id)) {
        return "asset id must be a short token starting with a letter or digit";
    }
    if (trim(draft.workflow).empty()) {
        return "workflow is required";
    }
    if (draft.brief.size() > kMaxBriefLen) {
        return "brief is too long";
    }
    const std::string p_err = validate_prompt_text(draft.prompt);
    if (!p_err.empty()) return p_err;
    if (draft.seed < 0 || draft.seed > kMaxSeed) {
        return "seed must be an integer from 0 to 2147483647";
    }
    return "";
}

std::string boards_list_path() { return "/studio/boards"; }
std::string workflows_list_path() { return "/workflows"; }
std::string create_board_path() { return "/studio/boards"; }

std::string add_variant_path(const std::string& board_id) {
    return "/studio/boards/" + rp::dashboard::json_util::url_encode(board_id) + "/variant";
}

std::string assist_board_path(const std::string& board_id) {
    return "/studio/boards/" + rp::dashboard::json_util::url_encode(board_id) + "/assist";
}

std::string accept_variant_path(const std::string& board_id) {
    return "/studio/boards/" + rp::dashboard::json_util::url_encode(board_id) + "/accept";
}

JsonValue build_create_board_payload(const BoardDraft& draft) {
    JsonObject obj;
    obj["asset_id"] = draft.asset_id;
    obj["brief"] = draft.brief;
    obj["prompt"] = draft.prompt;
    obj["workflow"] = draft.workflow;
    obj["seed"] = draft.seed;
    return JsonValue(std::move(obj));
}

JsonValue build_add_variant_payload(const std::string& prompt) {
    JsonObject obj;
    obj["prompt"] = prompt;
    return JsonValue(std::move(obj));
}

JsonValue build_assist_payload() {
    return JsonValue(JsonObject{});
}

JsonValue build_accept_payload(const std::string& variant_id, bool queue) {
    JsonObject obj;
    obj["variant_id"] = variant_id;
    obj["queue"] = queue;
    return JsonValue(std::move(obj));
}

std::vector<std::string> parse_workflows_response(const JsonValue& v) {
    std::vector<std::string> out;
    const auto* arr = v.find("workflows");
    if (!arr || !arr->is_array()) return out;
    for (const auto& elem : *arr->as_array()) {
        if (elem.is_string() && !elem.as_string().empty()) out.push_back(elem.as_string());
    }
    return out;
}

std::vector<StudioBoard> parse_boards_response(const JsonValue& v) {
    std::vector<StudioBoard> out;
    const auto* arr = v.find("boards");
    if (!arr || !arr->is_array()) return out;
    for (const auto& elem : *arr->as_array()) {
        if (elem.is_object()) out.push_back(StudioBoard::from_json(elem));
    }
    return out;
}

std::vector<std::string> effective_workflow_choices(const std::vector<std::string>& workflows,
                                                    const std::string& current_workflow) {
    std::vector<std::string> out;
    if (!current_workflow.empty() &&
        std::find(workflows.begin(), workflows.end(), current_workflow) == workflows.end()) {
        out.push_back(current_workflow);
    }
    out.insert(out.end(), workflows.begin(), workflows.end());
    return out;
}

std::vector<StudioBoard> filter_boards(const std::vector<StudioBoard>& boards,
                                       const std::string& query) {
    const std::string q = to_lower(trim(query));
    if (q.empty()) return boards;
    std::vector<StudioBoard> out;
    for (const auto& b : boards) {
        if (to_lower(b.asset_id).find(q) != std::string::npos ||
            to_lower(b.workflow).find(q) != std::string::npos ||
            to_lower(b.status).find(q) != std::string::npos ||
            to_lower(b.brief).find(q) != std::string::npos) {
            out.push_back(b);
        }
    }
    return out;
}

std::optional<StudioBoard> find_board(const std::vector<StudioBoard>& boards,
                                      const std::string& board_id) {
    for (const auto& b : boards) {
        if (b.id == board_id) return b;
    }
    return std::nullopt;
}

}  // namespace rp::dashboard::studio
