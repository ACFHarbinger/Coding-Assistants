#pragma once

#include "rules_core/profile.hpp"

#include <cstdint>
#include <filesystem>
#include <map>
#include <string>
#include <string_view>
#include <vector>

namespace rp {

/// Hub content schemas (#175 data files, #181 sim consumption). Integer-only
/// JSON; the repo parser rejects floats.
inline constexpr std::string_view kCappedPowerSchema = "rp-capped-power@1";
inline constexpr std::string_view kAscensionSchema = "rp-ascension@1";
inline constexpr std::string_view kAnnexWingsSchema = "rp-annex-wings@1";

/// One source group of the capped-power file: `mode` is "sum" (every owned
/// source adds) or "max" (only the highest owned source counts, e.g. comfort
/// tiers). `values` maps an rp-profile@1 meta_unlock key to a percent.
struct CappedPowerSourceGroup {
	std::string mode;
	std::map<std::string, int> values;
};

/// rp-capped-power@1: percent ceiling over the starting loadout; the effective
/// bonus is the clamped sum of owned source contributions.
struct CappedPowerConfig {
	int ceiling_pct = 0;
	std::map<std::string, CappedPowerSourceGroup> sources;
	bool placeholder = false;
};

struct AscensionEntry {
	std::int64_t wins = 0;
	std::string id;
	int difficulty_step = 0;
	/// Percent scale applied to enemy HP in rp_sim. Placeholder formula:
	/// 100 + 10 per difficulty_step when the file omits it.
	int enemy_stat_pct = 100;
};

/// rp-ascension@1: ladder keyed on career wins (Exam Seals).
struct AscensionConfig {
	std::vector<AscensionEntry> ladder;
	bool placeholder = false;
};

/// rp-annex-wings@1: only the profile unlock keys are read here (the full
/// structural validation lives in rp_validate_hub).
struct AnnexWingsIds {
	std::vector<std::string> profile_unlock_keys;
};

struct CappedPowerParseResult {
	bool ok = false;
	std::string error;
	CappedPowerConfig config;
};

struct AscensionParseResult {
	bool ok = false;
	std::string error;
	AscensionConfig config;
};

struct AnnexWingsParseResult {
	bool ok = false;
	std::string error;
	AnnexWingsIds wings;
};

CappedPowerParseResult parse_capped_power(std::string_view text);
AscensionParseResult parse_ascension(std::string_view text);
AnnexWingsParseResult parse_annex_wings(std::string_view text);

/// Raw (unclamped) contribution in percent: sum-mode groups add per owned
/// source, max-mode groups add the highest owned one. Owned = the key is in
/// profile.meta_unlocks.
int raw_power_bonus_pct(const ProfileState &profile, const CappedPowerConfig &config);

/// Effective permanent-power bonus: raw contribution clamped to ceiling_pct.
int effective_power_bonus_pct(const ProfileState &profile, const CappedPowerConfig &config);

/// Highest ladder entry with wins threshold <= `wins`; nullptr when the ladder
/// is empty. Entries are sorted by strictly increasing wins.
const AscensionEntry *ascension_entry_for_wins(std::int64_t wins, const AscensionConfig &config);

/// Loads capped_power.json and ascension.json (required) plus annex_wings.json
/// (optional) from a hub directory. Used by rp_sim --hub.
struct HubLoadResult {
	bool ok = false;
	std::string error;
	CappedPowerConfig capped_power;
	AscensionConfig ascension;
	AnnexWingsIds wings;
	bool has_wings = false;
};

HubLoadResult load_hub_dir(const std::filesystem::path &dir);

} // namespace rp
