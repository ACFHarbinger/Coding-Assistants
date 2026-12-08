#pragma once

// Qt-free core for the native Blind A/B screen (#230), ported from
// dashboard/src/screens/Blind.tsx: pack list, pack info, review draft,
// reveal data, and the POST review payload.

#include <map>
#include <optional>
#include <string>
#include <vector>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::blind {

enum class Choice { Left, Right, Neither, CannotTell };

extern const std::vector<Choice> kChoices;
Choice parse_choice(const std::string& s);
std::string choice_label(Choice c);   // "Left" / "Right" / "Neither" / "Cannot tell"
std::string choice_value(Choice c);   // "left" / "right" / "neither" / "cannot_tell"

struct ReviewerInfo {
  std::string name;
  bool submitted = false;
};

struct PackInfo {
  std::string pack;
  std::vector<std::string> pairs;
  std::vector<ReviewerInfo> reviewers;
  bool revealed = false;
  std::vector<std::string> choices;
};

struct Pick {
  Choice choice = Choice::CannotTell;
  std::string note;
  std::map<std::string, Choice> criteria;  // empty-string criteria dropped on save
};

struct ReviewDraft {
  bool exists = false;
  bool submitted = false;
  std::vector<std::string> criteria;
  std::map<std::string, Pick> picks;
};

struct RevealPair {
  std::string pair;
  std::string left_is;
  std::string variant;
  std::string seed;
};

struct Reveal {
  std::vector<RevealPair> pairs;
  // counts[choice][pair] = n
  std::map<std::string, std::map<std::string, int64_t>> counts;
  std::vector<std::string> reviewers;
  std::string csv;
  std::string note;
};

bool parse_pack_list(const json_lite::Value& root, std::vector<std::string>& packs_out);
bool parse_pack_info(const json_lite::Value& root, PackInfo& out);
bool parse_review(const json_lite::Value& root, ReviewDraft& out);
bool parse_reveal(const json_lite::Value& root, Reveal& out);

// POST /blind/{pack}/review body; empty-string criteria are dropped per pick.
json_lite::Value build_review_payload(const std::string& reviewer,
                                      const std::vector<std::string>& criteria,
                                      const std::map<std::string, Pick>& picks,
                                      bool submit);

// URL-encodes a query component (reviewer name).
std::string url_encode(const std::string& raw);

}  // namespace rp::dashboard::blind
