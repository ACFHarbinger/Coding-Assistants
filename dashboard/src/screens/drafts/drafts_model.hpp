// Qt-free core for the native dashboard Drafts screen (#229).
// Ports the data handling of dashboard/src/screens/Drafts.tsx: listing,
// filtering, creating, assisting and accepting prompt drafts.
#pragma once

#include <random>
#include <string>
#include <vector>

namespace rp::dashboard::drafts {

struct Draft {
  std::string id;
  std::string title;
  std::string workflow;
  std::string asset_id;
  std::string prompt;
  long long seed = 0;
  std::string status;
  std::string created;
  std::string job_id;
};

// Parses {"drafts": [...]} (GET /drafts).
bool parse_drafts_json(const std::string& body, std::vector<Draft>& out);
// Parses a single draft object (POST /drafts response).
bool parse_draft_json(const std::string& body, Draft& out);

// Web filter: case-insensitive substring over title, asset_id, workflow,
// status. A blank query returns every draft.
std::vector<Draft> filter_drafts(const std::vector<Draft>& drafts, const std::string& query);

std::string build_create_draft_payload(const std::string& title, const std::string& workflow,
                                       const std::string& asset_id, const std::string& prompt,
                                       long long seed);
std::string build_assist_payload(int port, const std::string& prompt);

struct AssistResult {
  bool available = false;
  std::string text;
  std::string error;
};
bool parse_assist_json(const std::string& body, AssistResult& out);

struct AcceptResult {
  std::string job_id;
  std::string draft_status;
};
bool parse_accept_json(const std::string& body, AcceptResult& out);

// Web seed randomizer range: [100000000, 999999999].
long long random_seed(std::mt19937& rng);

}  // namespace rp::dashboard::drafts
