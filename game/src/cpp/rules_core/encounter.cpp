#include "rules_core/encounter.hpp"

#include "rules_core/json.hpp"

#include <climits>
#include <cstdint>

namespace rp {
namespace {

bool as_int(const JsonValue &value, int &out, std::string &error, const char *field) {
	if (value.type != JsonValue::Type::Number) {
		error = std::string(field) + " must be an integer";
		return false;
	}
	if (value.number < 0 || value.number > static_cast<std::int64_t>(INT_MAX)) {
		error = std::string(field) + " is out of range";
		return false;
	}
	out = static_cast<int>(value.number);
	return true;
}

bool parse_intent(const std::string &text, IntentKind &out, std::string &error) {
	if (text == "none") {
		out = IntentKind::None;
		return true;
	}
	if (text == "attack") {
		out = IntentKind::Attack;
		return true;
	}
	if (text == "block") {
		out = IntentKind::Block;
		return true;
	}
	error = "unknown intent '" + text + "'";
	return false;
}

bool parse_enemy(const JsonValue &value, EncounterEnemy &out, std::string &error) {
	if (value.type != JsonValue::Type::Object) {
		error = "enemy must be an object";
		return false;
	}
	const JsonValue *hp = json_field(value, "hp");
	if (hp == nullptr || !as_int(*hp, out.hp, error, "enemy.hp")) {
		if (error.empty()) {
			error = "enemy is missing hp";
		}
		return false;
	}
	const JsonValue *intent = json_field(value, "intent");
	if (intent == nullptr) {
		error = "enemy is missing intent";
		return false;
	}
	if (intent->type != JsonValue::Type::String) {
		error = "enemy.intent must be a string";
		return false;
	}
	if (!parse_intent(intent->string, out.intent, error)) {
		return false;
	}
	if (const JsonValue *amount = json_field(value, "intent_amount")) {
		if (!as_int(*amount, out.intent_amount, error, "enemy.intent_amount")) {
			return false;
		}
	}
	return true;
}

} // namespace

EncounterLoadResult load_encounter(std::string_view json) {
	EncounterLoadResult result;
	const JsonParseResult parsed = parse_json(json);
	if (!parsed.ok) {
		result.error = parsed.error;
		return result;
	}
	if (parsed.value.type != JsonValue::Type::Object) {
		result.error = "encounter JSON must be an object";
		return result;
	}
	const JsonValue *hp = json_field(parsed.value, "player_hp");
	if (hp == nullptr || !as_int(*hp, result.encounter.player_hp, result.error, "player_hp")) {
		if (result.error.empty()) {
			result.error = "missing player_hp";
		}
		return result;
	}
	const JsonValue *enemies = json_field(parsed.value, "enemies");
	if (enemies == nullptr) {
		result.error = "missing enemies";
		return result;
	}
	if (enemies->type != JsonValue::Type::Array) {
		result.error = "enemies must be an array";
		return result;
	}
	if (enemies->array.empty()) {
		result.error = "enemies must not be empty";
		return result;
	}
	result.encounter.enemies.reserve(enemies->array.size());
	for (const JsonValue &row : enemies->array) {
		EncounterEnemy enemy;
		if (!parse_enemy(row, enemy, result.error)) {
			return result;
		}
		result.encounter.enemies.push_back(enemy);
	}
	result.ok = true;
	return result;
}

} // namespace rp
