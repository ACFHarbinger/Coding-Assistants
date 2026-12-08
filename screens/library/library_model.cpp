#include "library_model.hpp"

#include <cctype>
#include <cstdio>
#include <sstream>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::library {

namespace {

using json_lite::Value;

std::string to_lower(std::string_view sv) {
  std::string out(sv);
  for (char& c : out) {
    c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  }
  return out;
}

std::string trim(std::string_view sv) {
  while (!sv.empty() && std::isspace(static_cast<unsigned char>(sv.front()))) sv.remove_prefix(1);
  while (!sv.empty() && std::isspace(static_cast<unsigned char>(sv.back()))) sv.remove_suffix(1);
  return std::string(sv);
}

std::vector<std::string> string_array(const Value* v) {
  std::vector<std::string> out;
  if (!v || !v->is_array()) return out;
  for (const auto& item : v->arr_val) {
    if (item.is_string()) out.push_back(item.str_val);
  }
  return out;
}

}  // namespace

bool parse_catalog_json(std::string_view json, CatalogData& out, std::string* error_out) {
  Value root;
  if (!json_lite::parse(json, root) || !root.is_object()) {
    if (error_out) *error_out = "Invalid JSON for /catalog";
    return false;
  }

  out = CatalogData{};
  if (const auto* wfs = root.find("workflows"); wfs && wfs->is_array()) {
    for (const auto& w : wfs->arr_val) {
      if (!w.is_object()) continue;
      WorkflowEntry e;
      e.name = w.string_or("name");
      e.format = w.string_or("format");
      e.pipeline = string_array(w.find("pipeline"));
      e.issues = string_array(w.find("issues"));
      out.workflows.push_back(std::move(e));
    }
  }
  if (const auto* ps = root.find("prompts"); ps && ps->is_array()) {
    for (const auto& p : ps->arr_val) {
      if (!p.is_object()) continue;
      PromptEntry e;
      e.asset_id = p.string_or("asset_id");
      e.workflow = p.string_or("workflow");
      e.seed = p.opt_int("seed");
      e.target = p.string_or("target");
      e.issues = string_array(p.find("issues"));
      out.prompts.push_back(std::move(e));
    }
  }
  if (const auto* st = root.find("style"); st && st->is_object()) {
    out.style.positive_prefix = st->string_or("positive_prefix");
    out.style.negative_block = st->string_or("negative_block");
    out.style.lora_name = st->string_or("lora_name");
  }
  if (const auto* ns = root.find("nodes"); ns && ns->is_array()) {
    for (const auto& n : ns->arr_val) {
      if (!n.is_object()) continue;
      CustomNodeEntry e;
      e.id = n.string_or("id");
      e.commit = n.string_or("commit");
      e.license = n.string_or("license");
      out.nodes.push_back(std::move(e));
    }
  }
  return true;
}

bool parse_ledger_json(std::string_view json, LedgerData& out, std::string* error_out) {
  Value root;
  if (!json_lite::parse(json, root) || !root.is_object()) {
    if (error_out) *error_out = "Invalid JSON for /ledger";
    return false;
  }
  out = LedgerData{};
  out.models_root = root.string_or("models_root");
  if (const auto* rows = root.find("rows"); rows && rows->is_array()) {
    for (const auto& r : rows->arr_val) {
      if (!r.is_object()) continue;
      LedgerRow row;
      row.key = r.string_or("key");
      row.license = r.string_or("license");
      row.size = r.int_or("size", 0);
      row.sha256 = r.string_or("sha256");
      row.present = r.bool_or("present", false);
      row.size_matches = r.bool_or("size_matches", false);
      out.rows.push_back(std::move(row));
    }
  }
  return true;
}

bool parse_hash_result_json(std::string_view json, HashResult& out, std::string* error_out) {
  Value root;
  if (!json_lite::parse(json, root) || !root.is_object()) {
    if (error_out) *error_out = "Invalid JSON for /ledger/hash";
    return false;
  }
  out = HashResult{};
  out.key = root.string_or("key");
  out.sha256 = root.string_or("sha256");
  out.matches = root.bool_or("matches", false);
  out.present = root.bool_or("present", false);
  return true;
}

std::vector<WorkflowEntry> filter_workflows(const std::vector<WorkflowEntry>& items,
                                            std::string_view query,
                                            bool issues_only) {
  const std::string q = to_lower(trim(query));
  std::vector<WorkflowEntry> out;
  for (const auto& item : items) {
    if (issues_only && item.issues.empty()) continue;
    if (!q.empty()) {
      std::string joined;
      for (const auto& stage : item.pipeline) {
        if (!joined.empty()) joined.push_back(' ');
        joined += stage;
      }
      if (to_lower(item.name).find(q) == std::string::npos &&
          to_lower(joined).find(q) == std::string::npos) {
        continue;
      }
    }
    out.push_back(item);
  }
  return out;
}

std::vector<PromptEntry> filter_prompts(const std::vector<PromptEntry>& items,
                                        std::string_view query,
                                        bool issues_only) {
  const std::string q = to_lower(trim(query));
  std::vector<PromptEntry> out;
  for (const auto& item : items) {
    if (issues_only && item.issues.empty()) continue;
    if (!q.empty()) {
      if (to_lower(item.asset_id).find(q) == std::string::npos &&
          to_lower(item.workflow).find(q) == std::string::npos &&
          to_lower(item.target).find(q) == std::string::npos) {
        continue;
      }
    }
    out.push_back(item);
  }
  return out;
}

int count_clean_workflows(const std::vector<WorkflowEntry>& items) {
  int clean = 0;
  for (const auto& w : items) {
    if (w.issues.empty()) ++clean;
  }
  return clean;
}

int count_verified_models(const std::vector<LedgerRow>& rows) {
  int ok = 0;
  for (const auto& r : rows) {
    if (r.present && r.size_matches) ++ok;
  }
  return ok;
}

std::string ledger_row_status_label(const LedgerRow& row) {
  if (!row.present) return "missing";
  return row.size_matches ? "size matches" : "size differs";
}

std::string format_bytes(int64_t bytes) {
  if (bytes <= 0) return "0 B";
  static constexpr const char* kUnits[] = {"B", "KB", "MB", "GB", "TB"};
  double value = static_cast<double>(bytes);
  size_t idx = 0;
  while (value >= 1024.0 && idx < 4) {
    value /= 1024.0;
    ++idx;
  }
  char buf[64];
  if (idx >= 2) {
    std::snprintf(buf, sizeof(buf), "%.2f %s", value, kUnits[idx]);
  } else {
    std::snprintf(buf, sizeof(buf), "%.0f %s", value, kUnits[idx]);
  }
  return std::string(buf);
}

std::string build_hash_request_payload(const std::string& key) {
  return json_lite::dump(Value::object({{"key", Value::string(key)}}));
}

}  // namespace rp::dashboard::library
