#include "rules_core/hub.hpp"

#include "rules_core/json.hpp"

#include <algorithm>
#include <cstdint>
#include <fstream>
#include <sstream>

namespace rp {
namespace {

bool read_int(const JsonValue &value, std::int64_t min, std::int64_t max, std::int64_t &out) {
	if (value.type != JsonValue::Type::Number) {
		return false;
	}
	if (value.number < static_cast<double>(min) || value.number > static_cast<double>(max)) {
		return false;
	}
	out = static_cast<std::int64_t>(value.number);
	return true;
}

bool require_int(const JsonValue &object, const char *key, std::int64_t min, std::int64_t max,
		std::int64_t &out, std::string &error) {
	const JsonValue *field = json_field(object, key);
	if (field == nullptr) {
		error = std::string("missing ") + key;
		return false;
	}
	if (!read_int(*field, min, max, out)) {
		error = std::string(key) + " must be an integer in [" + std::to_string(min) + ", " +
				std::to_string(max) + "]";
		return false;
	}
	return true;
}

bool require_string(const JsonValue &object, const char *key, std::string &out) {
	const JsonValue *field = json_field(object, key);
	if (field == nullptr || field->type != JsonValue::Type::String) {
		return false;
	}
	out = field->string;
	return true;
}

/// Content id: letters, digits, underscore, dot or colon (matches the
/// validator's content_id in game/tools/validate_hub.cpp).
bool content_id(const std::string &id) {
	if (id.empty() || id.front() == '.' || id.back() == '.') {
		return false;
	}
	for (const char ch : id) {
		const bool ok = (ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z') ||
				(ch >= '0' && ch <= '9') || ch == '_' || ch == '.' || ch == ':';
		if (!ok) {
			return false;
		}
	}
	return true;
}

bool require_schema(const JsonValue &root, std::string_view expected, std::string &error) {
	std::string schema;
	if (!require_string(root, "schema", schema) || schema != expected) {
		error = "schema must be " + std::string(expected);
		return false;
	}
	std::int64_t version = 0;
	if (!require_int(root, "schema_version", 1, 1, version, error)) {
		return false;
	}
	return true;
}

bool read_placeholder_notes(const JsonValue &root, bool &placeholder, std::string &error) {
	const JsonValue *ph = json_field(root, "placeholder");
	if (ph != nullptr) {
		if (ph->type != JsonValue::Type::Bool) {
			error = "placeholder must be a boolean";
			return false;
		}
		placeholder = ph->boolean;
	}
	const JsonValue *notes = json_field(root, "notes");
	if (notes != nullptr && (notes->type != JsonValue::Type::String || notes->string.empty())) {
		error = "notes must be a non-empty string";
		return false;
	}
	return true;
}

std::string read_file_text(const std::filesystem::path &path, bool &opened) {
	std::ifstream in(path, std::ios::binary);
	opened = static_cast<bool>(in);
	if (!opened) {
		return {};
	}
	std::ostringstream buffer;
	buffer << in.rdbuf();
	return buffer.str();
}

} // namespace

CappedPowerParseResult parse_capped_power(std::string_view text) {
	CappedPowerParseResult result;
	const JsonParseResult parsed = parse_json(text);
	if (!parsed.ok) {
		result.error = parsed.error;
		return result;
	}
	if (parsed.value.type != JsonValue::Type::Object) {
		result.error = "capped power JSON must be an object";
		return result;
	}
	if (!require_schema(parsed.value, kCappedPowerSchema, result.error)) {
		return result;
	}
	CappedPowerConfig config;
	if (!read_placeholder_notes(parsed.value, config.placeholder, result.error)) {
		return result;
	}
	std::int64_t ceiling = 0;
	if (!require_int(parsed.value, "ceiling_pct", 0, 100, ceiling, result.error)) {
		return result;
	}
	config.ceiling_pct = static_cast<int>(ceiling);
	std::string enforcement;
	if (!require_string(parsed.value, "enforcement", enforcement) || enforcement.empty()) {
		result.error = "enforcement must be a non-empty string";
		return result;
	}
	const JsonValue *sources = json_field(parsed.value, "sources");
	if (sources == nullptr || sources->type != JsonValue::Type::Object || sources->object.empty()) {
		result.error = "sources must be a non-empty object of source groups";
		return result;
	}
	for (const auto &group : sources->object) {
		if (group.second.type != JsonValue::Type::Object) {
			result.error = "source group '" + group.first + "' must be an object";
			return result;
		}
		CappedPowerSourceGroup source_group;
		if (!require_string(group.second, "mode", source_group.mode) ||
				(source_group.mode != "sum" && source_group.mode != "max")) {
			result.error = "source group '" + group.first + "' mode must be \"sum\" or \"max\"";
			return result;
		}
		const JsonValue *values = json_field(group.second, "values");
		if (values == nullptr || values->type != JsonValue::Type::Object || values->object.empty()) {
			result.error = "source group '" + group.first + "' values must be a non-empty object";
			return result;
		}
		for (const auto &entry : values->object) {
			if (!content_id(entry.first)) {
				result.error = "source id '" + entry.first + "' is not a content id";
				return result;
			}
			std::int64_t pct = 0;
			if (!read_int(entry.second, 0, 100, pct)) {
				result.error = "contribution for '" + entry.first + "' must be an integer percent in [0, 100]";
				return result;
			}
			source_group.values[entry.first] = static_cast<int>(pct);
		}
		config.sources[group.first] = std::move(source_group);
	}
	result.ok = true;
	result.config = std::move(config);
	return result;
}

AscensionParseResult parse_ascension(std::string_view text) {
	AscensionParseResult result;
	const JsonParseResult parsed = parse_json(text);
	if (!parsed.ok) {
		result.error = parsed.error;
		return result;
	}
	if (parsed.value.type != JsonValue::Type::Object) {
		result.error = "ascension JSON must be an object";
		return result;
	}
	if (!require_schema(parsed.value, kAscensionSchema, result.error)) {
		return result;
	}
	AscensionConfig config;
	if (!read_placeholder_notes(parsed.value, config.placeholder, result.error)) {
		return result;
	}
	const JsonValue *ladder = json_field(parsed.value, "ladder");
	if (ladder == nullptr || ladder->type != JsonValue::Type::Array || ladder->array.empty()) {
		result.error = "ladder must be a non-empty array";
		return result;
	}
	std::int64_t previous_wins = -1;
	for (int i = 0; i < static_cast<int>(ladder->array.size()); ++i) {
		const JsonValue &entry = ladder->array[static_cast<std::size_t>(i)];
		if (entry.type != JsonValue::Type::Object) {
			result.error = "ladder[" + std::to_string(i) + "] must be an object";
			return result;
		}
		AscensionEntry row;
		if (!require_int(entry, "wins", 0, INT64_MAX, row.wins, result.error)) {
			return result;
		}
		if (i == 0 && row.wins != 0) {
			result.error = "the first ladder entry must be the wins = 0 baseline";
			return result;
		}
		if (row.wins <= previous_wins) {
			result.error = "wins thresholds must be strictly increasing";
			return result;
		}
		previous_wins = row.wins;
		if (!require_string(entry, "id", row.id) || !content_id(row.id)) {
			result.error = "ladder[" + std::to_string(i) + "] id must be a content id";
			return result;
		}
		for (const AscensionEntry &seen : config.ladder) {
			if (seen.id == row.id) {
				result.error = "duplicate ladder id '" + row.id + "'";
				return result;
			}
		}
		std::int64_t step = 0;
		if (!require_int(entry, "difficulty_step", 0, 100, step, result.error)) {
			return result;
		}
		row.difficulty_step = static_cast<int>(step);
		const JsonValue *pct = json_field(entry, "enemy_stat_pct");
		if (pct != nullptr) {
			std::int64_t value = 0;
			if (!read_int(*pct, 50, 300, value)) {
				result.error = "ladder[" + std::to_string(i) + "] enemy_stat_pct must be an integer in [50, 300]";
				return result;
			}
			row.enemy_stat_pct = static_cast<int>(value);
		} else {
			row.enemy_stat_pct = 100 + 10 * row.difficulty_step; // placeholder formula
		}
		config.ladder.push_back(std::move(row));
	}
	result.ok = true;
	result.config = std::move(config);
	return result;
}

AnnexWingsParseResult parse_annex_wings(std::string_view text) {
	AnnexWingsParseResult result;
	const JsonParseResult parsed = parse_json(text);
	if (!parsed.ok) {
		result.error = parsed.error;
		return result;
	}
	if (parsed.value.type != JsonValue::Type::Object) {
		result.error = "annex wings JSON must be an object";
		return result;
	}
	if (!require_schema(parsed.value, kAnnexWingsSchema, result.error)) {
		return result;
	}
	AnnexWingsIds wings;
	const JsonValue *wings_field = json_field(parsed.value, "wings");
	if (wings_field != nullptr && wings_field->type == JsonValue::Type::Array) {
		for (const JsonValue &wing : wings_field->array) {
			const JsonValue *levels = wing.type == JsonValue::Type::Object ? json_field(wing, "levels") : nullptr;
			if (levels == nullptr || levels->type != JsonValue::Type::Array) {
				continue;
			}
			for (const JsonValue &level : levels->array) {
				std::string key;
				if (level.type == JsonValue::Type::Object && require_string(level, "profile_unlock_key", key)) {
					wings.profile_unlock_keys.push_back(key);
				}
			}
		}
	}
	const JsonValue *comfort = json_field(parsed.value, "comfort_tiers");
	if (comfort != nullptr && comfort->type == JsonValue::Type::Array) {
		for (const JsonValue &tier : comfort->array) {
			std::string key;
			if (tier.type == JsonValue::Type::Object && require_string(tier, "profile_unlock_key", key)) {
				wings.profile_unlock_keys.push_back(key);
			}
		}
	}
	result.ok = true;
	result.wings = std::move(wings);
	return result;
}

PayoutParseResult parse_payouts(std::string_view text) {
	PayoutParseResult result;
	const JsonParseResult parsed = parse_json(text);
	if (!parsed.ok) {
		result.error = parsed.error;
		return result;
	}
	if (parsed.value.type != JsonValue::Type::Object) {
		result.error = "payouts JSON must be an object";
		return result;
	}
	if (!require_schema(parsed.value, kPayoutsSchema, result.error)) {
		return result;
	}
	PayoutConfig config;
	if (!read_placeholder_notes(parsed.value, config.placeholder, result.error)) {
		return result;
	}
	std::int64_t scrip_win = 0;
	if (!require_int(parsed.value, "scrip_win", 0, 1000000000, scrip_win, result.error)) {
		return result;
	}
	config.scrip_win = scrip_win;
	std::int64_t loss_pct = 0;
	if (!require_int(parsed.value, "scrip_loss_pct", 0, 100, loss_pct, result.error)) {
		return result;
	}
	config.scrip_loss_pct = static_cast<int>(loss_pct);
	std::int64_t seals_win = 0;
	if (!require_int(parsed.value, "seals_win", 0, 1000000000, seals_win, result.error)) {
		return result;
	}
	config.seals_win = seals_win;
	result.ok = true;
	result.config = std::move(config);
	return result;
}

int raw_power_bonus_pct(const ProfileState &profile, const CappedPowerConfig &config) {
	int total = 0;
	for (const auto &[group_name, group] : config.sources) {
		(void)group_name;
		if (group.mode == "max") {
			int best = 0;
			for (const auto &[key, pct] : group.values) {
				if (std::find(profile.meta_unlocks.begin(), profile.meta_unlocks.end(), key) !=
						profile.meta_unlocks.end()) {
					best = std::max(best, pct);
				}
			}
			total += best;
		} else {
			for (const auto &[key, pct] : group.values) {
				if (std::find(profile.meta_unlocks.begin(), profile.meta_unlocks.end(), key) !=
						profile.meta_unlocks.end()) {
					total += pct;
				}
			}
		}
	}
	return total;
}

int effective_power_bonus_pct(const ProfileState &profile, const CappedPowerConfig &config) {
	return std::min(raw_power_bonus_pct(profile, config), config.ceiling_pct);
}

const AscensionEntry *ascension_entry_for_wins(std::int64_t wins, const AscensionConfig &config) {
	const AscensionEntry *best = nullptr;
	for (const AscensionEntry &entry : config.ladder) {
		if (entry.wins <= wins) {
			best = &entry;
		}
	}
	return best;
}

const AscensionEntry *ascension_entry_for_choice(std::int64_t chosen_wins, std::int64_t profile_wins,
		const AscensionConfig &config) {
	const std::int64_t clamped = chosen_wins < 0 ? profile_wins : std::min(chosen_wins, profile_wins);
	return ascension_entry_for_wins(clamped, config);
}

HubLoadResult load_hub_dir(const std::filesystem::path &dir) {
	HubLoadResult result;
	bool opened = false;
	const std::string capped_text = read_file_text(dir / "capped_power.json", opened);
	if (!opened) {
		result.error = "cannot open " + (dir / "capped_power.json").string();
		return result;
	}
	const CappedPowerParseResult capped = parse_capped_power(capped_text);
	if (!capped.ok) {
		result.error = "capped_power.json: " + capped.error;
		return result;
	}
	result.capped_power = capped.config;
	const std::string ascension_text = read_file_text(dir / "ascension.json", opened);
	if (!opened) {
		result.error = "cannot open " + (dir / "ascension.json").string();
		return result;
	}
	const AscensionParseResult ascension = parse_ascension(ascension_text);
	if (!ascension.ok) {
		result.error = "ascension.json: " + ascension.error;
		return result;
	}
	result.ascension = ascension.config;
	const std::filesystem::path wings_path = dir / "annex_wings.json";
	std::error_code ec;
	if (std::filesystem::is_regular_file(wings_path, ec)) {
		const std::string wings_text = read_file_text(wings_path, opened);
		if (!opened) {
			result.error = "cannot open " + wings_path.string();
			return result;
		}
		const AnnexWingsParseResult wings = parse_annex_wings(wings_text);
		if (!wings.ok) {
			result.error = "annex_wings.json: " + wings.error;
			return result;
		}
		result.wings = wings.wings;
		result.has_wings = true;
	}
	// #189: payouts.json is optional; when present the run-end payout
	// constants are available to rp_sim --hub and the game bridge.
	const std::filesystem::path payouts_path = dir / "payouts.json";
	if (std::filesystem::is_regular_file(payouts_path, ec)) {
		const std::string payouts_text = read_file_text(payouts_path, opened);
		if (!opened) {
			result.error = "cannot open " + payouts_path.string();
			return result;
		}
		const PayoutParseResult payouts = parse_payouts(payouts_text);
		if (!payouts.ok) {
			result.error = "payouts.json: " + payouts.error;
			return result;
		}
		result.payouts = payouts.config;
		result.has_payouts = true;
	}
	result.ok = true;
	return result;
}

} // namespace rp
