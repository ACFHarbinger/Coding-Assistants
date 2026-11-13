#include "rp_sim/hook.hpp"

#include "rules_core/json.hpp"

namespace rp {
namespace {

HookRules preset_rate_default() {
	HookRules rules;
	rules.scale_allure = true;
	rules.rounding = HookRound::TowardZero;
	rules.composure_gain = HookRatio{1, 2};
	rules.composure_loss = HookRatio{2, 1};
	rules.abandon_gain = HookRatio{2, 1};
	rules.abandon_loss = HookRatio{1, 1};
	return rules;
}

bool read_ratio(const JsonValue &root, const char *key, HookRatio &out, std::string &error) {
	const JsonValue *field = json_field(root, key);
	if (field == nullptr) {
		return true;
	}
	if (field->type != JsonValue::Type::Array || field->array.size() != 2 ||
			field->array[0].type != JsonValue::Type::Number ||
			field->array[1].type != JsonValue::Type::Number) {
		error = std::string(key) + " must be [numerator, denominator]";
		return false;
	}
	if (field->array[1].number <= 0 || field->array[0].number < 0) {
		error = std::string(key) + " needs a non-negative numerator and a positive denominator";
		return false;
	}
	out.num = static_cast<int>(field->array[0].number);
	out.den = static_cast<int>(field->array[1].number);
	return true;
}

bool overlay_scale(HookRules &rules, const JsonValue &root, std::string &error) {
	if (!read_ratio(root, "composure_gain", rules.composure_gain, error) ||
			!read_ratio(root, "composure_loss", rules.composure_loss, error) ||
			!read_ratio(root, "abandon_gain", rules.abandon_gain, error) ||
			!read_ratio(root, "abandon_loss", rules.abandon_loss, error)) {
		return false;
	}
	const JsonValue *rounding = json_field(root, "rounding");
	if (rounding == nullptr) {
		return true;
	}
	if (rounding->type != JsonValue::Type::String) {
		error = "rounding must be a string";
		return false;
	}
	if (rounding->string == "toward_zero") {
		rules.rounding = HookRound::TowardZero;
	} else if (rounding->string == "nearest_away") {
		rules.rounding = HookRound::NearestAway;
	} else {
		error = "rounding must be toward_zero or nearest_away";
		return false;
	}
	return true;
}

bool overlay_flip(HookRules &rules, const JsonValue &root, std::string &error) {
	const JsonValue *cost = json_field(root, "flip_cost");
	if (cost != nullptr) {
		if (cost->type != JsonValue::Type::Number || cost->number < 0) {
			error = "flip_cost must be a non-negative integer";
			return false;
		}
		rules.flip_cost = static_cast<int>(cost->number);
	}
	const JsonValue *free = json_field(root, "first_flip_free");
	if (free != nullptr) {
		if (free->type != JsonValue::Type::Bool) {
			error = "first_flip_free must be a bool";
			return false;
		}
		rules.first_flip_free = free->boolean;
	}
	return true;
}

bool overlay_align(HookRules &rules, const JsonValue &root, std::string &error) {
	const JsonValue *bonus = json_field(root, "align_bonus");
	if (bonus == nullptr) {
		return true;
	}
	if (bonus->type != JsonValue::Type::Number || bonus->number < 0) {
		error = "align_bonus must be a non-negative integer";
		return false;
	}
	rules.align_bonus = static_cast<int>(bonus->number);
	return true;
}

bool overlay_match(HookRules &rules, const JsonValue &root, std::string &error) {
	const JsonValue *bonus = json_field(root, "match_bonus");
	if (bonus == nullptr) {
		return true;
	}
	if (bonus->type != JsonValue::Type::Number || bonus->number < 0) {
		error = "match_bonus must be a non-negative integer";
		return false;
	}
	rules.match_bonus = static_cast<int>(bonus->number);
	return true;
}

bool safe_id(const std::string &id) {
	if (id.empty()) {
		return false;
	}
	for (char ch : id) {
		const bool ok = (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') ||
				(ch >= '0' && ch <= '9') || ch == '_';
		if (!ok) {
			return false;
		}
	}
	return true;
}

void clear_feeds(HookRules &rules) {
	rules.scale_allure = false;
	rules.match_bonus = 0;
	rules.align_bonus = 0;
	rules.lock_faces = false;
	rules.flip_cost = 0;
	rules.first_flip_free = false;
}

} // namespace

const char *hook_model_token(HookModel model) {
	switch (model) {
	case HookModel::Control:
		return "1";
	case HookModel::Rate:
		return "2";
	case HookModel::Band:
		return "3b";
	case HookModel::Lock:
		return "3a";
	case HookModel::Spend:
		return "4";
	case HookModel::Mutual:
		return "5";
	case HookModel::Off:
		break;
	}
	return "";
}

bool parse_hook_model(std::string_view text, HookModel &out) {
	if (text == "1") {
		out = HookModel::Control;
	} else if (text == "2") {
		out = HookModel::Rate;
	} else if (text == "3b") {
		out = HookModel::Band;
	} else if (text == "3a") {
		out = HookModel::Lock;
	} else if (text == "4") {
		out = HookModel::Spend;
	} else if (text == "5") {
		out = HookModel::Mutual;
	} else {
		return false;
	}
	return true;
}

bool apply_hook_params(HookModel model, std::string_view params_json, CardCatalog &catalog,
		std::string &params_id, std::string &error) {
	JsonParseResult parsed;
	const JsonValue *root = nullptr;
	if (!params_json.empty()) {
		parsed = parse_json(params_json);
		if (!parsed.ok) {
			error = parsed.error;
			return false;
		}
		if (parsed.value.type != JsonValue::Type::Object) {
			error = "hook params must be an object";
			return false;
		}
		root = &parsed.value;
		if (const JsonValue *id = json_field(*root, "id")) {
			if (id->type != JsonValue::Type::String || !safe_id(id->string)) {
				error = "hook params id must be letters, digits, or underscore";
				return false;
			}
			params_id = id->string;
		}
	}

	HookRules rules;
	switch (model) {
	case HookModel::Off:
		catalog.hook = HookRules{};
		params_id.clear();
		return true;
	case HookModel::Control:
		if (params_id.empty()) {
			params_id = "m1";
		}
		catalog.hook = HookRules{};
		return true;
	case HookModel::Rate:
		rules = preset_rate_default();
		if (params_id.empty()) {
			params_id = "m2_default";
		}
		if (root != nullptr && !overlay_scale(rules, *root, error)) {
			return false;
		}
		rules.scale_allure = true;
		rules.match_bonus = 0;
		rules.align_bonus = 0;
		rules.lock_faces = false;
		rules.flip_cost = 0;
		rules.first_flip_free = false;
		break;
	case HookModel::Band:
		rules.match_bonus = 3;
		if (params_id.empty()) {
			params_id = "m3b_default";
		}
		if (root != nullptr && !overlay_match(rules, *root, error)) {
			return false;
		}
		clear_feeds(rules);
		if (root != nullptr && !overlay_match(rules, *root, error)) {
			return false;
		}
		if (rules.match_bonus == 0) {
			rules.match_bonus = 3;
		}
		break;
	case HookModel::Lock:
		if (params_id.empty()) {
			params_id = "m3a_lock";
		}
		rules.lock_faces = true;
		break;
	case HookModel::Spend:
		rules.flip_cost = 2;
		if (params_id.empty()) {
			params_id = "m4_default";
		}
		if (root != nullptr && !overlay_flip(rules, *root, error)) {
			return false;
		}
		rules.scale_allure = false;
		rules.match_bonus = 0;
		rules.lock_faces = false;
		break;
	case HookModel::Mutual:
		// Code default stays Abandon gain 2/1, id m5_default. That is the
		// EXP-005 cell. The adopted baseline is params_m5_g5.json (Abandon
		// gain 5/1). Owner decision 2026-11-13.
		rules = preset_rate_default();
		rules.match_bonus = 3;
		if (params_id.empty()) {
			params_id = "m5_default";
		}
		if (root != nullptr &&
				(!overlay_scale(rules, *root, error) || !overlay_match(rules, *root, error) ||
						!overlay_flip(rules, *root, error) || !overlay_align(rules, *root, error))) {
			return false;
		}
		rules.scale_allure = true;
		rules.lock_faces = false;
		break;
	}
	catalog.hook = rules;
	return true;
}

} // namespace rp
