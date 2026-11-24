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
					field.first != "notes") {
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
	return report;
}

} // namespace rp
