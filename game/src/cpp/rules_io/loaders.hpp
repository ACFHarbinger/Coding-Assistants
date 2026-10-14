#pragma once

#include "rules_core/catalog.hpp"
#include "rules_core/run.hpp"
#include <filesystem>

namespace rp {

/// Loads a catalog from a card directory plus a standalone deck file:
/// sorted *.json in `cards_dir` through load_card, missing shared primitives
/// from a sibling p_a directory, then combat numbers and the deck list through
/// apply_deck_json.
CatalogLoadResult load_catalog_dir(const std::filesystem::path &cards_dir,
		const std::filesystem::path &deck_path);

/// Loads a run JSON file from disk and parses each encounter file listed.
RunSession load_run_file(const std::filesystem::path &path, std::string &error);

} // namespace rp
