#pragma once

#include "rules_core/encounter.hpp"
#include "rules_core/rules_state.hpp"

#include <cstdint>
#include <filesystem>
#include <iosfwd>
#include <string>

namespace rp {

/// Headless combat simulator (roadmap week 2 / GitHub #34).
///
/// Outcome rules live here, not in `rules_core`:
/// - win: every enemy has HP <= 0
/// - loss: player HP <= 0
/// - timeout: action budget exhausted (bounds zero-cost card cycles), or
///   `state.turn` has reached `--max-turns` (each EndTurn increments turn)
///
/// Game `g` (0-based) uses encounter seed `seed + g`. Policy randomness is a
/// SplitMix64 stream mixed with `kPolicyTag`, independent of combat and reward.
enum class SimPolicy { Random, Greedy };

inline constexpr std::uint64_t kPolicyTag = 0xA0761D6478BD642FULL;
inline constexpr int kDefaultMaxTurns = 200;

struct SimConfig {
	std::uint64_t seed = 0;
	int games = 0;
	SimPolicy policy = SimPolicy::Random;
	int max_turns = kDefaultMaxTurns;
	int max_actions = 10000;
	CardCatalog catalog;
	EncounterDef encounter;
};

/// Runs `cfg.games` fights. One JSON object per game on `out` (JSONL).
/// Diagnostics only on `err`. Returns 0 on success.
int run_sim(const SimConfig &cfg, std::ostream &out, std::ostream &err);

const char *sim_policy_name(SimPolicy policy);

/// Loads a catalog from a card directory plus a standalone deck file, the
/// same way the RulesCore.load_catalog_dir bridge path does: sorted *.json in
/// `cards_dir` through load_card, missing shared primitives from a sibling
/// p_a directory, then combat numbers and the deck list through
/// apply_deck_json.
CatalogLoadResult load_catalog_dir(const std::filesystem::path &cards_dir,
		const std::filesystem::path &deck_path);

} // namespace rp
