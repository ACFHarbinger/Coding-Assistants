#pragma once

#include "rules_core/catalog.hpp"
#include "rules_core/encounter.hpp"
#include "rules_core/hub.hpp"
#include "rules_core/profile.hpp"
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
enum class SimPolicy {
	Random,
	Greedy,
	GreedyBlind,
	GreedyMeter,
	GreedyBlindStrict,
	/// HOOK-001. Greedy plus a flip and an Abandon-end bonus. New policy name.
	GreedyStance,
	/// HOOK-001. Greedy plus the meter terms and the stance terms. New policy name.
	GreedyBoth,
};

/// HOOK-001 sim flag. `Off` is the legacy P-A/P-B path: no extra JSONL fields
/// and no feed rule. The other values are experiment labels. Rules live on
/// `CardCatalog::hook` and stay at identity until `apply_hook_params`.
enum class HookModel : int {
	Off = 0,
	Control = 1,
	Rate = 2,
	Band = 3,
	Lock = 4,
	Spend = 5,
	Mutual = 6,
};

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
	/// 16-hex FNV-1a over the exact content files loaded (cards, deck, encounter/run).
	/// Written into the replay header so a replay pins its content version (#163).
	std::string content_version;
	/// Frozen meta snapshot written into the replay header (#163, loaded from
	/// --profile in #170) and, when `has_hub` is set, read for the capped-power
	/// ceiling and the ascension ladder (#181).
	ProfileState profile = default_profile();
	/// Hub content loaded from --hub (#175 pins it in content_version, #181
	/// applies it). Off by default: without --hub the sim is byte-identical.
	bool has_hub = false;
	CappedPowerConfig capped_power;
	AscensionConfig ascension;
	/// #189: optional payouts.json from --hub. When present, run-mode rows
	/// carry a "payout" field computed from the replay outcome.
	bool has_payouts = false;
	PayoutConfig payouts;
	HookModel hook_model = HookModel::Off;
	/// Recorded on hook JSONL rows. Empty when `hook_model` is `Off`.
	std::string hook_model_label;
	std::string hook_params_id;
};

/// Runs `cfg.games` fights (or runs when `cfg.is_run` is true).
/// One JSON object per game on `out` (JSONL).
/// Diagnostics only on `err`. Returns 0 on success.
int run_sim(const SimConfig &cfg, std::ostream &out, std::ostream &err);

const char *sim_policy_name(SimPolicy policy);

/// EXP-001 test hook (RP-12A): the greedy_blind_strict choice at an arbitrary
/// state, for the fixed-neutral invariant regression. Not used by the CLI.
Action strict_choice_for_test(const RulesState &state);

/// Legal actions in simulator order: EndTurn, then each playable card.
/// Same probe and tie order the policies use.
void collect_sim_legal(const RulesState &state, std::vector<Action> &legal);

/// Deterministic argmax for one of the greedy policies. `flipped` reports
/// whether the chosen play's probe emits `StanceFlipped`.
Action choose_policy_action(SimPolicy policy, const RulesState &state, bool *flipped);

/// Authored exam bank plus optional generated fixtures. One JSONL row per
/// fixture, boss, and policy. Does not run the 3-fight loop.
int run_exams(const SimConfig &cfg, const std::filesystem::path &bank_path, int generate_n,
		std::ostream &out, std::ostream &err);

} // namespace rp
