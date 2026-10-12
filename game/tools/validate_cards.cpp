#include "validate_cards.hpp"

#include "rules_core/catalog.hpp"
#include "rules_core/json.hpp"

#include <algorithm>
#include <fstream>
#include <sstream>

namespace rp {

std::pair<std::string, std::string> extract_field_and_message(const std::string &error) {
	if (error.rfind("unknown effect type", 0) == 0 || error == "effect is missing type") {
		return {"effect.type", error};
	}
	if (error.rfind("unknown target mode", 0) == 0) {
		return {"effect.target", error};
	}
	if (error.rfind("unknown trigger", 0) == 0) {
		return {"effect.trigger", error};
	}
	if (error.rfind("unknown stance", 0) == 0) {
		return {"condition.stance", error};
	}
	if (error.rfind("unknown allure band", 0) == 0) {
		return {"condition.band", error};
	}
	if (error.rfind("card is missing id", 0) == 0 || error.rfind("card id is empty", 0) == 0 ||
			error.rfind("duplicate card id", 0) == 0) {
		return {"card.id", error};
	}
	if (error.rfind("card must be an object", 0) == 0) {
		return {"card", error};
	}
	if (error.rfind("effect must be an object", 0) == 0) {
		return {"effect", error};
	}
	if (error.rfind("condition must be an object", 0) == 0) {
		return {"condition", error};
	}
	if (error.rfind("amount must be an integer or object", 0) == 0 ||
			error.rfind("amount overflows", 0) == 0) {
		return {"amount", error};
	}
	if (error.rfind("missing cards array", 0) == 0) {
		return {"cards", error};
	}
	if (error.rfind("allure bands are out of range", 0) == 0) {
		return {"allure_bands", error};
	}
	if (error.rfind("deck names unknown card", 0) == 0 || error.rfind("deck must be an array", 0) == 0) {
		return {"deck", error};
	}

	const auto space_pos = error.find(' ');
	if (space_pos != std::string::npos) {
		const std::string first_token = error.substr(0, space_pos);
		if (first_token.find('.') != std::string::npos ||
				first_token == "card" || first_token == "effect" || first_token == "condition" ||
				first_token == "amount" || first_token == "deck" || first_token == "cards" ||
				first_token == "draw_per_turn" || first_token == "energy_per_turn" ||
				first_token == "allure_composure_max" || first_token == "allure_neutral_max" ||
				first_token == "stance_passives") {
			return {first_token, error};
		}
	}

	return {"cards", error};
}

ValidationReport validate_card_file(const std::filesystem::path &path) {
	ValidationReport report;
	std::ifstream in(path, std::ios::binary);
	if (!in.is_open()) {
		report.ok = false;
		report.issues.push_back({path.string(), "file", "cannot open file"});
		return report;
	}

	std::ostringstream sstr;
	sstr << in.rdbuf();
	const std::string content = sstr.str();

	const JsonParseResult parsed = parse_json(content);
	if (!parsed.ok) {
		report.ok = false;
		report.issues.push_back({path.string(), "json", parsed.error});
		return report;
	}

	std::string catalog_json;
	if (parsed.value.type == JsonValue::Type::Object) {
		if (json_field(parsed.value, "draw_per_turn") != nullptr) {
			catalog_json = content;
		} else if (json_field(parsed.value, "cards") != nullptr) {
			const auto brace = content.find_first_of('{');
			// Supply only missing fields; duplicate defaults hide caller errors.
			catalog_json = "{";
			const std::pair<const char *, int> defaults[] = {
				{"draw_per_turn", 5}, {"energy_per_turn", 3},
				{"allure_composure_max", 3}, {"allure_neutral_max", 6}
			};
			for (const auto &[key, value] : defaults) {
				if (json_field(parsed.value, key) == nullptr) {
					catalog_json += "\"" + std::string(key) + "\":" + std::to_string(value) + ",";
				}
			}
			catalog_json += content.substr(brace + 1);
		} else if (json_field(parsed.value, "id") != nullptr) {
			catalog_json = "{\"draw_per_turn\":5,\"energy_per_turn\":3,"
			               "\"allure_composure_max\":3,\"allure_neutral_max\":6,"
			               "\"cards\":[" + content + "]}";
		} else {
			catalog_json = content;
		}
	} else if (parsed.value.type == JsonValue::Type::Array) {
		catalog_json = "{\"draw_per_turn\":5,\"energy_per_turn\":3,"
		               "\"allure_composure_max\":3,\"allure_neutral_max\":6,"
		               "\"cards\":" + content + "}";
	} else {
		report.ok = false;
		report.issues.push_back({path.string(), "cards", "card JSON must be an object or array"});
		return report;
	}

	const CatalogLoadResult result = load_catalog(catalog_json);
	if (!result.ok) {
		report.ok = false;
		auto [field, msg] = extract_field_and_message(result.error);
		report.issues.push_back({path.string(), field, msg});
		return report;
	}

	return report;
}

ValidationReport validate_card_path(const std::filesystem::path &path) {
	ValidationReport report;
	std::error_code ec;
	if (!std::filesystem::exists(path, ec)) {
		report.ok = false;
		report.issues.push_back({path.string(), "file", "path does not exist"});
		return report;
	}

	if (std::filesystem::is_directory(path, ec)) {
		std::vector<std::filesystem::path> json_files;
		for (const auto &entry : std::filesystem::directory_iterator(path, ec)) {
			if (entry.is_regular_file(ec) && entry.path().extension() == ".json") {
				json_files.push_back(entry.path());
			}
		}
		std::sort(json_files.begin(), json_files.end());

		for (const auto &file_path : json_files) {
			const ValidationReport file_report = validate_card_file(file_path);
			if (!file_report.ok) {
				report.ok = false;
				report.issues.insert(report.issues.end(), file_report.issues.begin(), file_report.issues.end());
			}
		}
		return report;
	}

	if (std::filesystem::is_regular_file(path, ec)) {
		return validate_card_file(path);
	}

	report.ok = false;
	report.issues.push_back({path.string(), "file", "unsupported filesystem entity"});
	return report;
}

} // namespace rp
