// Qt-free core for the native dashboard Drafts screen (#229).
#include "drafts_model.hpp"

#include <algorithm>
#include <cctype>

#include "dashboard/core/json/json_util.hpp"

namespace rp::dashboard::drafts {

using rp::dashboard::json_util::JsonValue;
using rp::dashboard::json_util::json_parse;
using rp::dashboard::json_util::json_stringify;

namespace {

Draft draft_from(const JsonValue& entry) {
  Draft draft;
  draft.id = entry.find("id") ? entry.find("id")->as_string() : "";
  draft.title = entry.find("title") ? entry.find("title")->as_string() : "";
  draft.workflow = entry.find("workflow") ? entry.find("workflow")->as_string() : "";
  draft.asset_id = entry.find("asset_id") ? entry.find("asset_id")->as_string() : "";
  draft.prompt = entry.find("prompt") ? entry.find("prompt")->as_string() : "";
  draft.seed = entry.find("seed") ? entry.find("seed")->as_int() : 0;
  draft.status = entry.find("status") ? entry.find("status")->as_string() : "";
  draft.created = entry.find("created") ? entry.find("created")->as_string() : "";
  draft.job_id = entry.find("job_id") ? entry.find("job_id")->as_string() : "";
  return draft;
}

std::string lower(const std::string& raw) {
  std::string out = raw;
  std::transform(out.begin(), out.end(), out.begin(),
                 [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
  return out;
}

}  // namespace

bool parse_drafts_json(const std::string& body, std::vector<Draft>& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  const JsonValue* drafts = root.find("drafts");
  if (drafts == nullptr || !drafts->is_array()) return false;
  std::vector<Draft> parsed;
  for (const JsonValue& entry : *drafts->as_array()) {
    if (entry.is_object()) parsed.push_back(draft_from(entry));
  }
  out = std::move(parsed);
  return true;
}

bool parse_draft_json(const std::string& body, Draft& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  out = draft_from(root);
  return true;
}

std::vector<Draft> filter_drafts(const std::vector<Draft>& drafts, const std::string& query) {
  // Web parity: query.trim().toLowerCase(); a blank query keeps every draft.
  const auto not_space = [](unsigned char c) { return c != ' '; };
  std::string needle = lower(query);
  needle.erase(needle.begin(), std::find_if(needle.begin(), needle.end(), not_space));
  needle.erase(std::find_if(needle.rbegin(), needle.rend(), not_space).base(), needle.end());
  std::vector<Draft> kept;
  for (const Draft& draft : drafts) {
    if (needle.empty() || lower(draft.title).find(needle) != std::string::npos ||
        lower(draft.asset_id).find(needle) != std::string::npos ||
        lower(draft.workflow).find(needle) != std::string::npos ||
        lower(draft.status).find(needle) != std::string::npos) {
      kept.push_back(draft);
    }
  }
  return kept;
}

std::string build_create_draft_payload(const std::string& title, const std::string& workflow,
                                       const std::string& asset_id, const std::string& prompt,
                                       long long seed) {
  rp::dashboard::json_util::JsonObject obj;
  obj["title"] = JsonValue(title);
  obj["workflow"] = JsonValue(workflow);
  obj["asset_id"] = JsonValue(asset_id);
  obj["prompt"] = JsonValue(prompt);
  obj["seed"] = JsonValue(static_cast<int64_t>(seed));
  return json_stringify(JsonValue(std::move(obj)));
}

std::string build_assist_payload(int port, const std::string& prompt) {
  rp::dashboard::json_util::JsonObject obj;
  obj["port"] = JsonValue(static_cast<int64_t>(port));
  obj["prompt"] = JsonValue(prompt);
  return json_stringify(JsonValue(std::move(obj)));
}

bool parse_assist_json(const std::string& body, AssistResult& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  out.available = root.find("available") && root.find("available")->as_bool();
  out.text = root.find("text") ? root.find("text")->as_string() : "";
  out.error = root.find("error") ? root.find("error")->as_string() : "";
  return true;
}

bool parse_accept_json(const std::string& body, AcceptResult& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  if (const JsonValue* job = root.find("job"); job != nullptr && job->is_object()) {
    const JsonValue* id = job->find("id");
    if (id != nullptr && id->is_string()) out.job_id = id->as_string();
  }
  if (const JsonValue* draft = root.find("draft"); draft != nullptr && draft->is_object()) {
    const JsonValue* status = draft->find("status");
    if (status != nullptr && status->is_string()) out.draft_status = status->as_string();
  }
  return true;
}

long long random_seed(std::mt19937& rng) {
  std::uniform_int_distribution<long long> pick(100000000LL, 999999999LL);
  return pick(rng);
}

}  // namespace rp::dashboard::drafts
