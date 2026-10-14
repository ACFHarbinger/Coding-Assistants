#include "validate_assets.hpp"

#include "rules_core/json.hpp"

#include <fstream>
#include <initializer_list>
#include <sstream>
#include <string>
#include <string_view>

#ifndef RP_GAME_DIR
#define RP_GAME_DIR "."
#endif

namespace rp {
namespace {

void add_issue(AssetReport &report, const std::filesystem::path &file, const std::string &id,
		const std::string &message) {
	report.ok = false;
	report.issues.push_back(AssetIssue{file.generic_string(), id, message});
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

bool is_enum(const std::string &value, std::initializer_list<const char *> allowed) {
	for (const char *item : allowed) {
		if (value == item) {
			return true;
		}
	}
	return false;
}

bool require_string(const JsonValue &object, const char *key, std::string &out) {
	const JsonValue *field = json_field(object, key);
	if (field == nullptr || field->type != JsonValue::Type::String) {
		return false;
	}
	out = field->string;
	return true;
}

/// Dotted id: at least two segments of letters, digits, or underscores.
bool dotted_id(const std::string &id) {
	if (id.empty() || id.front() == '.' || id.back() == '.') {
		return false;
	}
	int dots = 0;
	bool segment = false;
	for (const char ch : id) {
		if (ch == '.') {
			if (!segment) {
				return false;
			}
			segment = false;
			++dots;
			continue;
		}
		const bool ok = (ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z') ||
				(ch >= '0' && ch <= '9') || ch == '_';
		if (!ok) {
			return false;
		}
		segment = true;
	}
	return segment && dots >= 1;
}

bool iso_date(const std::string &text) {
	if (text.size() != 10 || text[4] != '-' || text[7] != '-') {
		return false;
	}
	for (int i = 0; i < 10; ++i) {
		if (i == 4 || i == 7) {
			continue;
		}
		if (text[static_cast<std::size_t>(i)] < '0' || text[static_cast<std::size_t>(i)] > '9') {
			return false;
		}
	}
	const int month = (text[5] - '0') * 10 + (text[6] - '0');
	const int day = (text[8] - '0') * 10 + (text[9] - '0');
	return month >= 1 && month <= 12 && day >= 1 && day <= 31;
}

/// `res://` path under the game directory. Empty when the path is not allowed.
std::filesystem::path resolve_asset_path(const std::string &res_path, std::string &error) {
	constexpr std::string_view kPrefix = "res://";
	if (!res_path.starts_with(kPrefix) || res_path.size() == kPrefix.size()) {
		error = "path must be a res:// path";
		return {};
	}
	const std::string relative = res_path.substr(kPrefix.size());
	if (relative.front() == '/' || relative.find('\\') != std::string::npos ||
			relative.find("..") != std::string::npos) {
		error = "path must stay inside the game directory";
		return {};
	}
	std::error_code ec;
	const auto root = std::filesystem::weakly_canonical(RP_GAME_DIR, ec);
	if (ec) {
		error = "cannot resolve game directory";
		return {};
	}
	const auto resolved = std::filesystem::weakly_canonical(root / relative, ec);
	if (ec) {
		error = "cannot resolve asset path";
		return {};
	}
	const auto within = resolved.lexically_relative(root);
	if (within.empty() || *within.begin() == "..") {
		error = "path must stay inside the game directory";
		return {};
	}
	return resolved;
}

bool known_key(const std::string &key) {
	return key == "id" || key == "path" || key == "kind" || key == "status" || key == "origin" ||
			key == "author" || key == "created" || key == "tier" || key == "notes" || key == "tool" ||
			key == "model" || key == "model_licence" || key == "model_source" ||
			key == "seed_or_prompt_ref" || key == "depot" || key == "production_blocker" ||
			key == "lora" || key == "lora_licence" || key == "lora_source";
}

void validate_entry(const JsonValue &entry, int index, const std::filesystem::path &file,
		std::vector<std::string> &seen_ids, AssetReport &report) {
	std::string id = "assets[" + std::to_string(index) + "]";
	if (entry.type != JsonValue::Type::Object) {
		add_issue(report, file, id, "asset must be an object");
		return;
	}
	for (const auto &field : entry.object) {
		if (!known_key(field.first)) {
			add_issue(report, file, id, "unknown field '" + field.first + "'");
		}
	}
	std::string parsed_id;
	if (!require_string(entry, "id", parsed_id) || !dotted_id(parsed_id)) {
		add_issue(report, file, id, "id must be a dotted id");
	} else {
		id = parsed_id;
		for (const std::string &seen : seen_ids) {
			if (seen == id) {
				add_issue(report, file, id, "duplicate id '" + id + "'");
			}
		}
		seen_ids.push_back(id);
	}

	std::string path;
	if (!require_string(entry, "path", path)) {
		add_issue(report, file, id, "missing path");
	} else {
		std::string path_error;
		const std::filesystem::path resolved = resolve_asset_path(path, path_error);
		std::error_code file_error;
		if (!path_error.empty()) {
			add_issue(report, file, id, path_error);
		} else if (!std::filesystem::is_regular_file(resolved, file_error)) {
			add_issue(report, file, id, "path does not exist: " + path);
		}
	}

	std::string kind;
	if (!require_string(entry, "kind", kind) ||
			!is_enum(kind, {"card_art", "enemy_art", "background", "ui", "icon", "tile"})) {
		add_issue(report, file, id, "unknown kind '" + kind + "'");
	}
	std::string status;
	if (!require_string(entry, "status", status) ||
			!is_enum(status, {"placeholder", "production_ready"})) {
		add_issue(report, file, id, "unknown status '" + status + "'");
	}
	std::string origin;
	if (!require_string(entry, "origin", origin) ||
			!is_enum(origin, {"human", "ai_generated", "human_ai_assisted"})) {
		add_issue(report, file, id, "unknown origin '" + origin + "'");
	}
	std::string author;
	if (!require_string(entry, "author", author) || author.empty()) {
		add_issue(report, file, id, "missing author");
	}
	std::string created;
	if (!require_string(entry, "created", created) || !iso_date(created)) {
		add_issue(report, file, id, "created must be YYYY-MM-DD");
	}
	std::string tier;
	if (!require_string(entry, "tier", tier) || !is_enum(tier, {"T0", "T1", "T2"})) {
		add_issue(report, file, id, "unknown tier '" + tier + "'");
	}
	std::string notes;
	if (!require_string(entry, "notes", notes)) {
		add_issue(report, file, id, "missing notes");
	}

	const bool ai = origin == "ai_generated" || origin == "human_ai_assisted";
	if (ai) {
		const char *required[] = {"tool", "model", "model_licence", "model_source", "seed_or_prompt_ref"};
		for (const char *key : required) {
			std::string value;
			if (!require_string(entry, key, value) || value.empty()) {
				add_issue(report, file, id, std::string("missing ") + key);
			}
		}
	}

	// A production blocker marks an asset that must not ship (unknown licence, unlicensed
	// LoRA). It keeps the asset a placeholder; an AI asset with an unknown licence needs one.
	std::string blocker;
	const bool blocked = json_field(entry, "production_blocker") != nullptr;
	if (blocked && (!require_string(entry, "production_blocker", blocker) || blocker.empty())) {
		add_issue(report, file, id, "production_blocker must be a non-empty string");
	}
	if (blocked && status == "production_ready") {
		add_issue(report, file, id, "production_ready asset has a production_blocker");
	}
	if (ai && !blocked) {
		for (const char *key : {"model_licence", "lora_licence"}) {
			std::string value;
			if (require_string(entry, key, value) && value == "unknown") {
				add_issue(report, file, id, std::string(key) + " is unknown without a production_blocker");
			}
		}
	}
	if (json_field(entry, "lora") != nullptr) {
		for (const char *key : {"lora_licence", "lora_source"}) {
			std::string value;
			if (!require_string(entry, key, value) || value.empty()) {
				add_issue(report, file, id, std::string("missing ") + key);
			}
		}
	}

	if (tier == "T2") {
		std::string depot;
		const bool has_depot = require_string(entry, "depot", depot);
		if (!has_depot || depot != "dlc") {
			add_issue(report, file, id, "T2 asset in the base set");
		}
	}
}

} // namespace

AssetReport validate_assets_file(const std::filesystem::path &path) {
	AssetReport report;
	bool opened = false;
	const std::string text = read_text(path, opened);
	if (!opened) {
		add_issue(report, path, "-", "manifest file did not open");
		return report;
	}
	const JsonParseResult parsed = parse_json(text);
	if (!parsed.ok) {
		add_issue(report, path, "-", parsed.error.empty() ? "invalid JSON" : parsed.error);
		return report;
	}
	if (parsed.value.type != JsonValue::Type::Object) {
		add_issue(report, path, "-", "manifest JSON must be an object");
		return report;
	}
	for (const auto &field : parsed.value.object) {
		if (field.first != "schema_version" && field.first != "assets") {
			add_issue(report, path, "-", "unknown field '" + field.first + "'");
		}
	}
	const JsonValue *version = json_field(parsed.value, "schema_version");
	if (version == nullptr || version->type != JsonValue::Type::Number || version->number != 1) {
		add_issue(report, path, "-", "schema_version must be 1");
	}
	const JsonValue *assets = json_field(parsed.value, "assets");
	if (assets == nullptr || assets->type != JsonValue::Type::Array) {
		add_issue(report, path, "-", "assets must be an array");
		return report;
	}
	std::vector<std::string> seen_ids;
	seen_ids.reserve(assets->array.size());
	for (int i = 0; i < static_cast<int>(assets->array.size()); ++i) {
		validate_entry(assets->array[static_cast<std::size_t>(i)], i, path, seen_ids, report);
	}
	return report;
}

} // namespace rp
