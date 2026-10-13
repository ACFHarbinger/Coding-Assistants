#pragma once

#include <filesystem>
#include <string>
#include <vector>

namespace rp {

/// One manifest failure. `format()` is `file:id: message` (RP-7B).
struct AssetIssue {
	std::string file;
	std::string id;
	std::string message;

	std::string format() const { return file + ":" + id + ": " + message; }
};

struct AssetReport {
	bool ok = true;
	std::vector<AssetIssue> issues;
};

/// Validates one assets manifest. `res://` paths are checked under the game
/// directory (`RP_GAME_DIR` at build time). Does not load Godot.
AssetReport validate_assets_file(const std::filesystem::path &path);

} // namespace rp
