#pragma once

#include <filesystem>
#include <string>
#include <utility>
#include <vector>

namespace rp {

struct ValidationIssue {
	std::string file;
	std::string field;
	std::string message;

	std::string format() const {
		return file + ":" + field + ": " + message;
	}
};

struct ValidationReport {
	bool ok = true;
	std::vector<ValidationIssue> issues;
};

/// Validates a single JSON card or catalog file, or deck file.
ValidationReport validate_card_file(const std::filesystem::path &path);

/// Validates a standalone deck file.
ValidationReport validate_deck_file(const std::filesystem::path &path);

/// Validates a single file or all .json files in a directory.
ValidationReport validate_card_path(const std::filesystem::path &path);

/// Extracts field and message components from rules_core error strings.
std::pair<std::string, std::string> extract_field_and_message(const std::string &error);

} // namespace rp
