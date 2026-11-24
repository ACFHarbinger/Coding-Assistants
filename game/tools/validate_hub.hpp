#pragma once

#include <filesystem>
#include <string>
#include <vector>

namespace rp {

/// One hub-content failure. `format()` is `file:id: message` (RP-7B).
struct HubIssue {
	std::string file;
	std::string id;
	std::string message;

	std::string format() const { return file + ":" + id + ": " + message; }
};

struct HubReport {
	bool ok = true;
	std::vector<HubIssue> issues;
};

/// Validates one hub content file, dispatching on its `schema` field
/// (rp-capped-power@1, rp-ascension@1). Integer-only JSON; the repo parser
/// rejects floats. Does not load Godot.
HubReport validate_hub_file(const std::filesystem::path &path);

/// Validates every `*.json` file under `dir` (recursive, sorted) with
/// validate_hub_file. A directory with no JSON files is an issue.
HubReport validate_hub_dir(const std::filesystem::path &dir);

} // namespace rp
