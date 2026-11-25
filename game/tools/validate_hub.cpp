#include "validate_hub.hpp"

#include "rules_core/json.hpp"

#include <algorithm>
#include <cstdint>
#include <fstream>
#include <initializer_list>
#include <sstream>
#include <string>
#include <string_view>

namespace rp {
namespace {

constexpr std::string_view kCappedPowerSchema = "rp-capped-power@1";
constexpr std::string_view kAscensionSchema = "rp-ascension@1";
constexpr std::string_view kAnnexWingsSchema = "rp-annex-wings@1";
constexpr std::string_view kPayoutsSchema = "rp-payouts@1";

void add_issue(HubReport &report, const std::filesystem::path &file, const std::string &id,
		const std::string &message) {
	report.ok = false;
	report.issues.push_back(HubIssue{file.generic_string(), id, message});
}

std::string read_text(const std::filesystem::path &path, bool &opened) {
	std::ifstream in(path, std::ios::binary);
	opened = static_cast<bool>(in);
	if (!opened) {
		return {};
	}
	std::ostringstream buffer;
	buffer << in.rdbuf();
	return buffer.str();
}

bool require_string(const JsonValue &object, const char *key, std::string &out) {
	const JsonValue *field = json_field(object, key);
	if (field == nullptr || field->type != JsonValue::Type::String) {
		return false;
	}
	out = field->string;
	return true;
}

/// Integer in [min, max]; the repo JSON parser already rejects floats.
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

/// Source key / ladder id: letters, digits, underscore, dot or colon.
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

/// Top-level field check: schema, schema_version and the schema-specific
/// fields are known; `placeholder` (bool) and `notes` (non-empty string) are
/// the shared optional meta; anything else is an issue.
void check_top_level_fields(const JsonValue &object, const std::filesystem::path &file,
		std::initializer_list<const char *> schema_fields, HubReport &report) {
	for (const auto &field : object.object) {
		bool known = field.first == "schema" || field.first == "schema_version" ||
				field.first == "placeholder" || field.first == "notes";
		for (const char *name : schema_fields) {
			if (field.first == name) {
				known = true;
				break;
			}
		}
		if (known) {
			continue;
		}
		add_issue(report, file, "-", "unknown field '" + field.first + "'");
	}
	const JsonValue *placeholder = json_field(object, "placeholder");
	if (placeholder != nullptr && placeholder->type != JsonValue::Type::Bool) {
		add_issue(report, file, "-", "placeholder must be a boolean");
	}
	const JsonValue *notes = json_field(object, "notes");
	if (notes != nullptr && (notes->type != JsonValue::Type::String || notes->string.empty())) {
		add_issue(report, file, "-", "notes must be a non-empty string");
	}
}

/// One `sources` group: { "mode": "sum"|"max", "values": { id: pct } }.
void validate_source_group(const JsonValue &group, const std::string &group_name,
		const std::filesystem::path &file, HubReport &report) {
	const std::string label = "sources." + group_name;
	if (group.type != JsonValue::Type::Object) {
		add_issue(report, file, label, "source group must be an object");
		return;
	}
	for (const auto &field : group.object) {
		if (field.first != "mode" && field.first != "values") {
			add_issue(report, file, label, "unknown field '" + field.first + "'");
		}
	}
	std::string mode;
	if (!require_string(group, "mode", mode) || (mode != "sum" && mode != "max")) {
		add_issue(report, file, label, "mode must be \"sum\" or \"max\"");
	}
	const JsonValue *values = json_field(group, "values");
	if (values == nullptr || values->type != JsonValue::Type::Object) {
		add_issue(report, file, label, "values must be an object of id -> pct");
		return;
	}
	std::vector<std::string> seen;
	for (const auto &entry : values->object) {
		const std::string value_id = label + "." + entry.first;
		if (!content_id(entry.first)) {
			add_issue(report, file, value_id, "source id must be letters/digits/_/./: and not start or end with a dot");
		} else {
			for (const std::string &other : seen) {
				if (other == entry.first) {
					add_issue(report, file, value_id, "duplicate source id '" + entry.first + "'");
				}
			}
			seen.push_back(entry.first);
		}
		std::int64_t pct = 0;
		if (!read_int(entry.second, 0, 100, pct)) {
			add_issue(report, file, value_id, "contribution must be an integer percent in [0, 100]");
		}
	}
}

/// rp-capped-power@1: percent ceiling over the starting loadout, clamped sum
/// of source contributions. #175; numbers are placeholders flagged in-file.
void validate_capped_power(const JsonValue &root, const std::filesystem::path &file, HubReport &report) {
	check_top_level_fields(root, file, {"ceiling_pct", "sources", "enforcement"}, report);
	{
		const JsonValue *field = json_field(root, "schema_version");
		std::int64_t v = 0;
		if (field == nullptr || !read_int(*field, 1, 1, v)) {
			add_issue(report, file, "-", "schema_version must be 1");
		}
	}
	std::int64_t ceiling = 0;
	std::string ceiling_error;
	if (!require_int(root, "ceiling_pct", 0, 100, ceiling, ceiling_error)) {
		add_issue(report, file, "-", ceiling_error);
	}
	std::string enforcement;
	if (!require_string(root, "enforcement", enforcement) || enforcement.empty()) {
		add_issue(report, file, "-", "enforcement must be a non-empty string");
	}
	const JsonValue *sources = json_field(root, "sources");
	if (sources == nullptr || sources->type != JsonValue::Type::Object) {
		add_issue(report, file, "sources", "sources must be an object of source groups");
		return;
	}
	if (sources->object.empty()) {
		add_issue(report, file, "sources", "sources must not be empty");
	}
	for (const auto &group : sources->object) {
		validate_source_group(group.second, group.first, file, report);
	}
}

/// rp-ascension@1: ladder keyed on career wins (Exam Seals, ProfileState.wins).
void validate_ascension(const JsonValue &root, const std::filesystem::path &file, HubReport &report) {
	check_top_level_fields(root, file, {"ladder"}, report);
	{
		const JsonValue *field = json_field(root, "schema_version");
		std::int64_t v = 0;
		if (field == nullptr || !read_int(*field, 1, 1, v)) {
			add_issue(report, file, "-", "schema_version must be 1");
		}
	}
	const JsonValue *ladder = json_field(root, "ladder");
	if (ladder == nullptr || ladder->type != JsonValue::Type::Array) {
		add_issue(report, file, "ladder", "ladder must be an array");
		return;
	}
	if (ladder->array.empty()) {
		add_issue(report, file, "ladder", "ladder must not be empty");
		return;
	}
	std::int64_t previous_wins = -1;
	std::vector<std::string> seen_ids;
	for (int i = 0; i < static_cast<int>(ladder->array.size()); ++i) {
		const JsonValue &entry = ladder->array[static_cast<std::size_t>(i)];
		const std::string label = "ladder[" + std::to_string(i) + "]";
		if (entry.type != JsonValue::Type::Object) {
			add_issue(report, file, label, "ladder entry must be an object");
			continue;
		}
		for (const auto &field : entry.object) {
			if (field.first != "wins" && field.first != "id" && field.first != "difficulty_step" &&
					field.first != "enemy_stat_pct" && field.first != "notes") {
				add_issue(report, file, label, "unknown field '" + field.first + "'");
			}
		}
		if (json_field(entry, "notes") != nullptr &&
				(json_field(entry, "notes")->type != JsonValue::Type::String ||
						json_field(entry, "notes")->string.empty())) {
			add_issue(report, file, label, "notes must be a non-empty string");
		}
		std::int64_t wins = 0;
		std::string wins_error;
		if (!require_int(entry, "wins", 0, INT64_MAX, wins, wins_error)) {
			add_issue(report, file, label, wins_error);
			continue;
		}
		if (i == 0 && wins != 0) {
			add_issue(report, file, label, "the first ladder entry must be the wins = 0 baseline");
		}
		if (wins <= previous_wins) {
			add_issue(report, file, label, "wins thresholds must be strictly increasing");
		}
		previous_wins = wins;
		std::string id;
		if (!require_string(entry, "id", id) || !content_id(id)) {
			add_issue(report, file, label, "id must be a content id");
		} else {
			for (const std::string &seen : seen_ids) {
				if (seen == id) {
					add_issue(report, file, label, "duplicate ladder id '" + id + "'");
				}
			}
			seen_ids.push_back(id);
		}
		std::int64_t step = 0;
		std::string step_error;
		if (!require_int(entry, "difficulty_step", 0, 100, step, step_error)) {
			add_issue(report, file, label, step_error);
		}
		// Optional explicit enemy HP scale (#181); defaults to 100 + 10 per step.
		const JsonValue *pct = json_field(entry, "enemy_stat_pct");
		if (pct != nullptr) {
			std::int64_t value = 0;
			if (!read_int(*pct, 50, 300, value)) {
				add_issue(report, file, label, "enemy_stat_pct must be an integer in [50, 300]");
			}
		}
	}
}

bool is_enum_str(const std::string &value, std::initializer_list<const char *> allowed) {
	for (const char *item : allowed) {
		if (value == item) {
			return true;
		}
	}
	return false;
}

void require_string_array(const JsonValue &object, const char *key, const std::filesystem::path &file,
		const std::string &label, HubReport &report) {
	const JsonValue *field = json_field(object, key);
	if (field == nullptr) {
		return; // optional array
	}
	if (field->type != JsonValue::Type::Array) {
		add_issue(report, file, label, std::string(key) + " must be an array");
		return;
	}
	for (const JsonValue &item : field->array) {
		if (item.type != JsonValue::Type::String || item.string.empty()) {
			add_issue(report, file, label, std::string(key) + " entries must be non-empty strings");
		}
	}
}

/// rp-annex-wings@1 (#179, owns the canonical room ids): structural check of
/// wings/levels/comfort_tiers plus light id checks on residents, decor_props
/// and scene_slots. Also collects every profile_unlock_key for the dir-level
/// cross-check against capped_power.json source keys.
void validate_annex_wings(const JsonValue &root, const std::filesystem::path &file, HubReport &report,
		std::vector<std::string> *unlock_keys) {
	check_top_level_fields(root, file,
			{"currencies", "wings", "residents", "comfort_tiers", "decor_props", "scene_slots"}, report);
	{
		const JsonValue *field = json_field(root, "schema_version");
		std::int64_t v = 0;
		if (field == nullptr || !read_int(*field, 1, 1, v)) {
			add_issue(report, file, "-", "schema_version must be 1");
		}
	}
	const JsonValue *currencies = json_field(root, "currencies");
	if (currencies == nullptr || currencies->type != JsonValue::Type::Object) {
		add_issue(report, file, "currencies", "currencies must be an object");
	} else {
		std::string points, wins;
		if (!require_string(*currencies, "points", points) || points.empty() ||
				!require_string(*currencies, "wins", wins) || wins.empty()) {
			add_issue(report, file, "currencies", "currencies needs non-empty points and wins names");
		}
	}
	const JsonValue *wings = json_field(root, "wings");
	if (wings == nullptr || wings->type != JsonValue::Type::Array || wings->array.empty()) {
		add_issue(report, file, "wings", "wings must be a non-empty array");
		return;
	}
	std::vector<std::string> wing_ids;
	std::vector<std::string> room_ids;
	for (int i = 0; i < static_cast<int>(wings->array.size()); ++i) {
		const JsonValue &wing = wings->array[static_cast<std::size_t>(i)];
		const std::string label = "wings[" + std::to_string(i) + "]";
		if (wing.type != JsonValue::Type::Object) {
			add_issue(report, file, label, "wing must be an object");
			continue;
		}
		for (const auto &field : wing.object) {
			if (field.first != "id" && field.first != "name" && field.first != "category" &&
					field.first != "unlock_prereq" && field.first != "levels") {
				add_issue(report, file, label, "unknown field '" + field.first + "'");
			}
		}
		std::string id;
		if (!require_string(wing, "id", id) || !content_id(id)) {
			add_issue(report, file, label, "wing id must be a content id");
		} else {
			for (const std::string &seen : wing_ids) {
				if (seen == id) {
					add_issue(report, file, label, "duplicate wing id '" + id + "'");
				}
			}
			wing_ids.push_back(id);
		}
		std::string name;
		if (!require_string(wing, "name", name) || name.empty()) {
			add_issue(report, file, label, "missing name");
		}
		const JsonValue *levels = json_field(wing, "levels");
		if (levels == nullptr || levels->type != JsonValue::Type::Array || levels->array.empty()) {
			add_issue(report, file, label, "levels must be a non-empty array");
			continue;
		}
		for (int j = 0; j < static_cast<int>(levels->array.size()); ++j) {
			const JsonValue &level = levels->array[static_cast<std::size_t>(j)];
			const std::string llabel = label + ".levels[" + std::to_string(j) + "]";
			if (level.type != JsonValue::Type::Object) {
				add_issue(report, file, llabel, "level must be an object");
				continue;
			}
			for (const auto &field : level.object) {
				if (field.first != "level" && field.first != "room_id" && field.first != "cost_points" &&
						field.first != "cost_wins" && field.first != "bg_manifest_id" && field.first != "bg_tier" &&
						field.first != "residents_added" && field.first != "services_added" &&
						field.first != "scene_venues" && field.first != "profile_unlock_key") {
					add_issue(report, file, llabel, "unknown field '" + field.first + "'");
				}
			}
			std::int64_t lv = 0;
			std::string err;
			if (!require_int(level, "level", 1, 3, lv, err)) {
				add_issue(report, file, llabel, err);
			}
			std::string room_id;
			if (!require_string(level, "room_id", room_id) || !content_id(room_id)) {
				add_issue(report, file, llabel, "room_id must be a content id");
			} else {
				for (const std::string &seen : room_ids) {
					if (seen == room_id) {
						add_issue(report, file, llabel, "duplicate room_id '" + room_id + "'");
					}
				}
				room_ids.push_back(room_id);
			}
			std::string unlock_key;
			if (!require_string(level, "profile_unlock_key", unlock_key) || unlock_key.empty()) {
				add_issue(report, file, llabel, "profile_unlock_key must be a non-empty string");
			} else if (unlock_keys != nullptr) {
				unlock_keys->push_back(unlock_key);
			}
			std::int64_t cost = 0;
			if (!require_int(level, "cost_points", 0, INT64_MAX, cost, err)) {
				add_issue(report, file, llabel, err);
			}
			if (!require_int(level, "cost_wins", 0, INT64_MAX, cost, err)) {
				add_issue(report, file, llabel, err);
			}
			std::string tier;
			if (!require_string(level, "bg_tier", tier) || !is_enum_str(tier, {"T0", "T1", "T2"})) {
				add_issue(report, file, llabel, "bg_tier must be T0, T1 or T2");
			}
			require_string_array(level, "residents_added", file, llabel, report);
			require_string_array(level, "services_added", file, llabel, report);
			require_string_array(level, "scene_venues", file, llabel, report);
		}
	}
	const JsonValue *comfort = json_field(root, "comfort_tiers");
	if (comfort == nullptr || comfort->type != JsonValue::Type::Array || comfort->array.empty()) {
		add_issue(report, file, "comfort_tiers", "comfort_tiers must be a non-empty array");
	} else {
		std::vector<std::string> tier_ids;
		for (int i = 0; i < static_cast<int>(comfort->array.size()); ++i) {
			const JsonValue &tier = comfort->array[static_cast<std::size_t>(i)];
			const std::string label = "comfort_tiers[" + std::to_string(i) + "]";
			if (tier.type != JsonValue::Type::Object) {
				add_issue(report, file, label, "comfort tier must be an object");
				continue;
			}
			std::string id;
			if (!require_string(tier, "id", id) || !content_id(id)) {
				add_issue(report, file, label, "tier id must be a content id");
			} else {
				for (const std::string &seen : tier_ids) {
					if (seen == id) {
						add_issue(report, file, label, "duplicate comfort tier id '" + id + "'");
					}
				}
				tier_ids.push_back(id);
			}
			std::int64_t min_comfort = 0;
			std::string err;
			if (!require_int(tier, "min_comfort", 0, INT64_MAX, min_comfort, err)) {
				add_issue(report, file, label, err);
			}
			std::string unlock_key;
			if (!require_string(tier, "profile_unlock_key", unlock_key) || unlock_key.empty()) {
				add_issue(report, file, label, "profile_unlock_key must be a non-empty string");
			} else if (unlock_keys != nullptr) {
				unlock_keys->push_back(unlock_key);
			}
		}
	}
	// Light checks on the remaining arrays: unique content ids.
	for (const char *key : {"residents", "decor_props", "scene_slots"}) {
		const JsonValue *array = json_field(root, key);
		if (array == nullptr) {
			continue;
		}
		if (array->type != JsonValue::Type::Array) {
			add_issue(report, file, key, std::string(key) + " must be an array");
			continue;
		}
		std::vector<std::string> ids;
		for (int i = 0; i < static_cast<int>(array->array.size()); ++i) {
			const JsonValue &entry = array->array[static_cast<std::size_t>(i)];
			const std::string label = std::string(key) + "[" + std::to_string(i) + "]";
			if (entry.type != JsonValue::Type::Object) {
				add_issue(report, file, label, "entry must be an object");
				continue;
			}
			std::string id;
			if (!require_string(entry, "id", id) || !content_id(id)) {
				add_issue(report, file, label, "id must be a content id");
			} else {
				for (const std::string &seen : ids) {
					if (seen == id) {
						add_issue(report, file, label, "duplicate id '" + id + "'");
					}
				}
				ids.push_back(id);
			}
		}
	}
}

/// Every source key in capped_power.json must resolve to a profile_unlock_key
/// owned by annex_wings.json (#181, owner 2026-11-24: room ids are owned by
/// annex_wings.json).
void cross_check_room_ids(const std::filesystem::path &dir, HubReport &report) {
	bool opened = false;
	const std::string capped_text = read_text(dir / "capped_power.json", opened);
	const std::string wings_text = read_text(dir / "annex_wings.json", opened);
	if (!opened || capped_text.empty() || wings_text.empty()) {
		return; // missing files are already issues from the per-file validation
	}
	const JsonParseResult capped = parse_json(capped_text);
	const JsonParseResult wings = parse_json(wings_text);
	if (!capped.ok || !wings.ok) {
		return; // invalid JSON is already an issue
	}
	std::vector<std::string> unlock_keys;
	const JsonValue *wings_field = json_field(wings.value, "wings");
	if (wings_field != nullptr && wings_field->type == JsonValue::Type::Array) {
		for (const JsonValue &wing : wings_field->array) {
			const JsonValue *levels = wing.type == JsonValue::Type::Object ? json_field(wing, "levels") : nullptr;
			if (levels == nullptr || levels->type != JsonValue::Type::Array) {
				continue;
			}
			for (const JsonValue &level : levels->array) {
				std::string key;
				if (level.type == JsonValue::Type::Object && require_string(level, "profile_unlock_key", key)) {
					unlock_keys.push_back(key);
				}
			}
		}
	}
	const JsonValue *comfort = json_field(wings.value, "comfort_tiers");
	if (comfort != nullptr && comfort->type == JsonValue::Type::Array) {
		for (const JsonValue &tier : comfort->array) {
			std::string key;
			if (tier.type == JsonValue::Type::Object && require_string(tier, "profile_unlock_key", key)) {
				unlock_keys.push_back(key);
			}
		}
	}
	const JsonValue *sources = json_field(capped.value, "sources");
	if (sources == nullptr || sources->type != JsonValue::Type::Object) {
		return;
	}
	for (const auto &group : sources->object) {
		const JsonValue *values = group.second.type == JsonValue::Type::Object ? json_field(group.second, "values") : nullptr;
		if (values == nullptr || values->type != JsonValue::Type::Object) {
			continue;
		}
		for (const auto &entry : values->object) {
			const bool known = std::find(unlock_keys.begin(), unlock_keys.end(), entry.first) != unlock_keys.end();
			if (!known) {
				add_issue(report, dir / "capped_power.json", "sources." + group.first + "." + entry.first,
						"source key '" + entry.first + "' does not resolve to any annex_wings.json profile_unlock_key");
			}
		}
	}
}

/// rp-payouts@1: run-end payout constants (#189). A won run pays scrip_win
/// Annex Scrip plus seals_win Exam Seals; a lost run pays
/// scrip_win * scrip_loss_pct / 100 Annex Scrip and no seals. Placeholder
/// numbers, flagged in-file.
void validate_payouts(const JsonValue &root, const std::filesystem::path &file, HubReport &report) {
	check_top_level_fields(root, file, {"scrip_win", "scrip_loss_pct", "seals_win"}, report);
	{
		const JsonValue *field = json_field(root, "schema_version");
		std::int64_t v = 0;
		if (field == nullptr || !read_int(*field, 1, 1, v)) {
			add_issue(report, file, "-", "schema_version must be 1");
		}
	}
	std::int64_t scrip_win = 0;
	std::string scrip_error;
	if (!require_int(root, "scrip_win", 0, 1000000000, scrip_win, scrip_error)) {
		add_issue(report, file, "scrip_win", scrip_error);
	}
	std::int64_t loss_pct = 0;
	std::string loss_error;
	if (!require_int(root, "scrip_loss_pct", 0, 100, loss_pct, loss_error)) {
		add_issue(report, file, "scrip_loss_pct", loss_error);
	}
	std::int64_t seals_win = 0;
	std::string seals_error;
	if (!require_int(root, "seals_win", 0, 1000000000, seals_win, seals_error)) {
		add_issue(report, file, "seals_win", seals_error);
	}
}

} // namespace

HubReport validate_hub_file(const std::filesystem::path &path) {
	HubReport report;
	bool opened = false;
	const std::string text = read_text(path, opened);
	if (!opened) {
		add_issue(report, path, "-", "hub file did not open");
		return report;
	}
	const JsonParseResult parsed = parse_json(text);
	if (!parsed.ok) {
		add_issue(report, path, "-", parsed.error.empty() ? "invalid JSON" : parsed.error);
		return report;
	}
	if (parsed.value.type != JsonValue::Type::Object) {
		add_issue(report, path, "-", "hub JSON must be an object");
		return report;
	}
	std::string schema;
	if (!require_string(parsed.value, "schema", schema)) {
		add_issue(report, path, "-", "missing schema");
		return report;
	}
	if (schema == kCappedPowerSchema) {
		validate_capped_power(parsed.value, path, report);
	} else if (schema == kAscensionSchema) {
		validate_ascension(parsed.value, path, report);
	} else if (schema == kAnnexWingsSchema) {
		validate_annex_wings(parsed.value, path, report, nullptr);
	} else if (schema == kPayoutsSchema) {
		validate_payouts(parsed.value, path, report);
	} else {
		add_issue(report, path, "-", "unknown schema '" + schema + "'");
	}
	return report;
}

HubReport validate_hub_dir(const std::filesystem::path &dir) {
	HubReport report;
	std::error_code ec;
	if (!std::filesystem::is_directory(dir, ec)) {
		add_issue(report, dir, "-", "hub path is not a directory");
		return report;
	}
	std::vector<std::filesystem::path> files;
	for (const auto &entry : std::filesystem::recursive_directory_iterator(dir, ec)) {
		if (entry.is_regular_file() && entry.path().extension() == ".json") {
			files.push_back(entry.path());
		}
	}
	if (ec) {
		add_issue(report, dir, "-", "cannot list hub directory: " + ec.message());
		return report;
	}
	std::sort(files.begin(), files.end());
	if (files.empty()) {
		add_issue(report, dir, "-", "hub directory has no .json files");
		return report;
	}
	for (const std::filesystem::path &file : files) {
		const HubReport file_report = validate_hub_file(file);
		report.issues.insert(report.issues.end(), file_report.issues.begin(), file_report.issues.end());
		if (!file_report.ok) {
			report.ok = false;
		}
	}
	// #181: room ids are owned by annex_wings.json; capped_power.json source
	// keys must resolve against its profile_unlock_keys.
	cross_check_room_ids(dir, report);
	return report;
}

} // namespace rp
