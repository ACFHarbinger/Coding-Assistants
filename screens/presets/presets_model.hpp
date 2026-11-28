// Qt-free core for the native dashboard Presets screen (#229).
// Ports the data handling of dashboard/src/screens/Presets.tsx: parsing
// GET /presets and GET /bible responses. The Qt layer renders and fetches.
#pragma once

#include <string>
#include <vector>

namespace rp::dashboard::presets {

struct Preset {
  std::string name;
  std::string role;
  bool files_present = false;
  std::string ctx_size;
  std::string tensor_split;
};

struct Bible {
  std::string tier;
  std::vector<std::string> rules;
};

// Parses {"presets": [...]} into out. Returns false on malformed JSON or a
// non-array "presets" member; entries with a missing name are skipped.
bool parse_presets_json(const std::string& body, std::vector<Preset>& out);

// Parses {"tier"?, "rules": [...]} into out. Returns false on malformed JSON.
bool parse_bible_json(const std::string& body, Bible& out);

}  // namespace rp::dashboard::presets
