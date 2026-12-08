#pragma once

// Qt-free C++17 model for the native Dashboard Library screen (#222).
// Ports dashboard/src/screens/Library.tsx against control/src/dashboard/{catalog,ledger}.py.

#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace rp::dashboard::library {

struct WorkflowEntry {
  std::string name;
  std::string format;
  std::vector<std::string> pipeline;
  std::vector<std::string> issues;
};

struct PromptEntry {
  std::string asset_id;
  std::string workflow;
  std::optional<int64_t> seed;
  std::string target;
  std::vector<std::string> issues;
};

struct StyleInfo {
  std::string positive_prefix;
  std::string negative_block;
  std::string lora_name;
};

struct CustomNodeEntry {
  std::string id;
  std::string commit;
  std::string license;

  std::string short_commit() const { return commit.size() > 12 ? commit.substr(0, 12) : commit; }
};

struct CatalogData {
  std::vector<WorkflowEntry> workflows;
  std::vector<PromptEntry> prompts;
  StyleInfo style;
  std::vector<CustomNodeEntry> nodes;
};

struct LedgerRow {
  std::string key;
  std::string license;
  int64_t size = 0;
  std::string sha256;
  bool present = false;
  bool size_matches = false;
};

struct LedgerData {
  std::string models_root;
  std::vector<LedgerRow> rows;
};

struct HashResult {
  std::string key;
  std::string sha256;
  bool matches = false;
  bool present = false;
};

bool parse_catalog_json(std::string_view json, CatalogData& out, std::string* error_out = nullptr);
bool parse_ledger_json(std::string_view json, LedgerData& out, std::string* error_out = nullptr);
bool parse_hash_result_json(std::string_view json, HashResult& out, std::string* error_out = nullptr);

std::vector<WorkflowEntry> filter_workflows(const std::vector<WorkflowEntry>& items,
                                            std::string_view query,
                                            bool issues_only);
std::vector<PromptEntry> filter_prompts(const std::vector<PromptEntry>& items,
                                        std::string_view query,
                                        bool issues_only);

int count_clean_workflows(const std::vector<WorkflowEntry>& items);
int count_verified_models(const std::vector<LedgerRow>& rows);
std::string ledger_row_status_label(const LedgerRow& row);
std::string format_bytes(int64_t bytes);
std::string build_hash_request_payload(const std::string& key);

}  // namespace rp::dashboard::library
