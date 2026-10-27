#pragma once

#include "rules_core/catalog.hpp"
#include "rules_core/encounter.hpp"
#include "rules_core/rules_state.hpp"
#include "rules_core/run.hpp"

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
enum class SimPolicy { Random, Greedy, GreedyBlind, GreedyMeter, GreedyBlindStrict };

/// Not a policy. `None` is the five-policy path. `Beam` is EXP-002 search.
enum class SimSearch { None, Beam };

inline constexpr std::uint64_t kPolicyTag = 0xA0761D6478BD642FULL;
inline constexpr int kDefaultMaxTurns = 200;

/// EXP-002 proposals, not locked rules and not card or enemy numbers.
/// `kBeamWidth` is how many partial trajectories survive each ranking.
/// `kBeamDepth` is the cap on player decisions. `StartTurn` and `next_fight`
/// are not branches and do not spend depth.
inline constexpr int kBeamWidth = 4;
inline constexpr int kBeamDepth = 8;

struct SimConfig {
	std::uint64_t seed = 0;
	int games = 0;
	SimPolicy policy = SimPolicy::Random;
	SimSearch search = SimSearch::None;
	int max_turns = kDefaultMaxTurns;
	int max_actions = 10000;
	CardCatalog catalog;
	EncounterDef encounter;
	bool is_run = false;
	RunSession run_session;
	std::ostream *decisions_stream = nullptr;
};

/// Runs `cfg.games` fights (or runs when `cfg.is_run` is true).
/// One JSON object per game on `out` (JSONL).
/// Diagnostics only on `err`. Returns 0 on success.
int run_sim(const SimConfig &cfg, std::ostream &out, std::ostream &err);

const char *sim_policy_name(SimPolicy policy);

/// EXP-001 test hook (RP-12A): the greedy_blind_strict choice at an arbitrary
/// state, for the fixed-neutral invariant regression. Not used by the CLI.
Action strict_choice_for_test(const RulesState &state);

} // namespace rp
