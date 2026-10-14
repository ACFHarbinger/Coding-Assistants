#pragma once

#include "rules_core/rules_state.hpp"

#include <cstdint>
#include <filesystem>
#include <string>
#include <string_view>
#include <vector>

namespace rp {

/// Ordered list of encounter files that make up one run.
struct RunDef {
	std::string id;
	std::vector<std::string> encounter_paths;
};

struct RunLoadResult {
	bool ok = false;
	std::string error;
	RunDef def;
};

/// Live run. `fight_index` is 0-based. `encounters` is filled by the caller
/// (bridge or native test) after reading the files named in `def`.
struct RunSession {
	RunDef def;
	std::uint64_t run_seed = 0;
	int fight_index = 0;
	bool finished = false;
	bool won = false;
	std::vector<EncounterDef> encounters;

	int fight_count() const { return static_cast<int>(def.encounter_paths.size()); }
};

struct NextFightResult {
	bool ok = false;
	std::string error;
	RunSession run;
	RulesState state;
};

/// Parses a run JSON object. `encounters` is a non-empty array of path strings.
RunLoadResult load_run_json(std::string_view json);

/// Fight 0 is `run_seed`. Later fights advance a SplitMix64 stream that
/// starts at `run_seed` once per index, so one run seed replays the run.
std::uint64_t fight_seed(std::uint64_t run_seed, int fight_index);

/// True when the player is alive and every enemy HP is 0.
bool fight_won(const RulesState &state);

/// True when player HP is 0.
bool fight_lost(const RulesState &state);

/// Builds the fight at `run.fight_index` from the catalog and that fight's
/// encounter. Piles, Allure, stance, block and energy come from `make_encounter`.
RulesState make_run_fight(const RunSession &run, const CardCatalog &catalog);

/// Advances after a won fight. Rejected mid-fight, after a loss, or after
/// the last fight. Player HP carries; block, energy, Allure, stance and piles
/// reset with the new encounter. No rewards and no healing.
NextFightResult next_fight(const RunSession &run, const RulesState &current,
		const CardCatalog &catalog);

/// Loads a run JSON file from disk and parses each encounter file listed.
RunSession load_run_file(const std::filesystem::path &path, std::string &error);

} // namespace rp
