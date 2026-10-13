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
/// `intent` is `none`, `attack`, `block`, `weak`, or `charge`.
/// `intent_cycle`, when present, replaces the single intent: a non-empty list of
/// steps indexed by the fight turn and looping. A step is one action object or a
/// non-empty list of them. `times` defaults to 1 and must be >= 1.
/// `enemies` must be a non-empty array.
EncounterLoadResult load_encounter(std::string_view json);

} // namespace rp
