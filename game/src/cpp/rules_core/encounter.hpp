#pragma once

#include "rules_core/rules_state.hpp"

#include <string>
#include <string_view>

namespace rp {

struct EncounterLoadResult {
	bool ok = false;
	std::string error;
	EncounterDef encounter;
};

/// Parses an encounter definition. Uses `parse_json`. Does not load cards.
/// `player_hp` and each enemy `hp` / `intent_amount` must be in [0, INT_MAX].
/// `intent` is `none`, `attack`, or `block`. `enemies` must be a non-empty array.
EncounterLoadResult load_encounter(std::string_view json);

} // namespace rp
