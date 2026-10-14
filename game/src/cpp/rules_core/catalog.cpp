#include "rules_core/catalog.hpp"

#include "rules_core/json.hpp"

#include <algorithm>
#include <climits>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <vector>

namespace rp {
namespace {

bool as_int(const JsonValue &value, int &out, std::string &error, const char *field) {
	if (value.type != JsonValue::Type::Number) {
		error = std::string(field) + " must be an integer";
		return false;
	}
	if (value.number < static_cast<std::int64_t>(INT_MIN) ||
			value.number > static_cast<std::int64_t>(INT_MAX)) {
		error = std::string(field) + " is out of range";
		return false;
	}
	out = static_cast<int>(value.number);
	return true;
}

bool as_bool(const JsonValue &value, bool &out, std::string &error, const char *field) {
	if (value.type != JsonValue::Type::Bool) {
		error = std::string(field) + " must be a boolean";
		return false;
	}
	out = value.boolean;
	return true;
}

bool as_string(const JsonValue &value, std::string &out, std::string &error, const char *field) {
	if (value.type != JsonValue::Type::String) {
		error = std::string(field) + " must be a string";
		return false;
	}
	out = value.string;
	return true;
}

bool parse_stance(const std::string &text, Stance &out, std::string &error) {
	if (text == "composure") {
		out = Stance::Composure;
		return true;
	}
	if (text == "abandon") {
		out = Stance::Abandon;
		return true;
	}
	error = "unknown stance '" + text + "'";
	return false;
}

bool parse_band(const std::string &text, AllureBand &out, std::string &error) {
	if (text == "composure") {
		out = AllureBand::Composure;
		return true;
	}
	if (text == "neutral") {
		out = AllureBand::Neutral;
		return true;
	}
	if (text == "abandon") {
		out = AllureBand::Abandon;
		return true;
	}
	error = "unknown allure band '" + text + "'";
	return false;
}

bool parse_effect_type(const std::string &text, EffectType &out, std::string &error) {
	if (text == "damage") {
		out = EffectType::Damage;
		return true;
	}
	if (text == "block") {
		out = EffectType::Block;
		return true;
	}
	if (text == "draw") {
		out = EffectType::DrawCards;
		return true;
	}
	if (text == "energy") {
		out = EffectType::GainEnergy;
		return true;
	}
	if (text == "allure") {
		out = EffectType::Allure;
		return true;
	}
	if (text == "flip_stance") {
		out = EffectType::FlipStance;
		return true;
	}
	if (text == "status_damage_mod") {
		out = EffectType::StatusDamageMod;
		return true;
	}
	if (text == "status_tick") {
		out = EffectType::StatusTick;
		return true;
	}
	if (text == "heal") {
		out = EffectType::Heal;
		return true;
	}
	if (text == "discard") {
		out = EffectType::Discard;
		return true;
	}
	if (text == "exhaust") {
		out = EffectType::Exhaust;
		return true;
	}
	if (text == "focus_next_attack") {
		out = EffectType::FocusNextAttack;
		return true;
	}
	if (text == "remove_block") {
		out = EffectType::RemoveBlock;
		return true;
	}
	if (text == "gain_energy_next_turn") {
		out = EffectType::GainEnergyNextTurn;
		return true;
	}
	error = "unknown effect type '" + text + "'";
	return false;
}

bool parse_target(const std::string &text, TargetMode &out, std::string &error) {
	if (text == "self") {
		out = TargetMode::Self;
		return true;
	}
	if (text == "single_enemy") {
		out = TargetMode::SingleEnemy;
		return true;
	}
	if (text == "all_enemies") {
		out = TargetMode::AllEnemies;
		return true;
	}
	if (text == "random_enemy") {
		out = TargetMode::RandomEnemy;
		return true;
	}
	if (text == "front_enemy") {
		out = TargetMode::FrontEnemy;
		return true;
	}
	error = "unknown target mode '" + text + "'";
	return false;
}

bool parse_trigger(const std::string &text, Trigger &out, std::string &error) {
	if (text == "on_play") {
		out = Trigger::OnPlay;
		return true;
	}
	if (text == "on_turn_start") {
		out = Trigger::OnTurnStart;
		return true;
	}
	if (text == "on_turn_end") {
		out = Trigger::OnTurnEnd;
		return true;
	}
	if (text == "on_threshold_crossed") {
		out = Trigger::OnThresholdCrossed;
		return true;
	}
	error = "unknown trigger '" + text + "'";
	return false;
}

bool parse_amount(const JsonValue &value, AmountExpr &out, std::string &error) {
	if (value.type == JsonValue::Type::Number) {
		return as_int(value, out.base, error, "amount");
	}
	if (value.type != JsonValue::Type::Object) {
		error = "amount must be an integer or object";
		return false;
	}
	if (const JsonValue *base = json_field(value, "base")) {
		if (!as_int(*base, out.base, error, "amount.base")) {
			return false;
		}
	}
	if (const JsonValue *scale = json_field(value, "allure_scale")) {
		if (!as_int(*scale, out.allure_scale, error, "amount.allure_scale")) {
			return false;
		}
	}
	if (const JsonValue *bonus = json_field(value, "stance_abandon_bonus")) {
		if (!as_int(*bonus, out.stance_abandon_bonus, error, "amount.stance_abandon_bonus")) {
			return false;
		}
	}
	// Allure is 0..10 (rules-v0 §4). Reject scales whose product does not fit
	// in int so step never has to evaluate an out-of-range catalog amount.
	for (int allure = 0; allure <= 10; ++allure) {
		const std::int64_t scaled = static_cast<std::int64_t>(out.base) +
				static_cast<std::int64_t>(out.allure_scale) * static_cast<std::int64_t>(allure);
		const std::int64_t with_bonus = scaled + static_cast<std::int64_t>(out.stance_abandon_bonus);
		if (scaled < static_cast<std::int64_t>(INT_MIN) || scaled > static_cast<std::int64_t>(INT_MAX) ||
				with_bonus < static_cast<std::int64_t>(INT_MIN) ||
				with_bonus > static_cast<std::int64_t>(INT_MAX)) {
			error = "amount overflows when scaled by allure";
			return false;
		}
	}
	return true;
}

bool parse_condition(const JsonValue &value, Condition &out, std::string &error);

bool parse_condition_fields(const JsonValue &value, Condition &out, std::string &error) {
	if (const JsonValue *stance = json_field(value, "stance")) {
		std::string text;
		if (!as_string(*stance, text, error, "condition.stance")) {
			return false;
		}
		if (!parse_stance(text, out.stance, error)) {
			return false;
		}
		out.has_stance = true;
	}
	if (const JsonValue *min = json_field(value, "allure_min")) {
		if (!as_int(*min, out.allure_min, error, "condition.allure_min")) {
			return false;
		}
		out.has_allure_min = true;
	}
	if (const JsonValue *max = json_field(value, "allure_max")) {
		if (!as_int(*max, out.allure_max, error, "condition.allure_max")) {
			return false;
		}
		out.has_allure_max = true;
	}
	if (const JsonValue *band = json_field(value, "band")) {
		std::string text;
		if (!as_string(*band, text, error, "condition.band")) {
			return false;
		}
		if (!parse_band(text, out.band, error)) {
			return false;
		}
		out.has_band = true;
	}
	if (const JsonValue *climax = json_field(value, "climax_fired")) {
		if (!as_bool(*climax, out.climax_fired, error, "condition.climax_fired")) {
			return false;
		}
		out.has_climax_fired = true;
	}
	if (const JsonValue *no_hit = json_field(value, "no_hit_last_enemy_phase")) {
		if (!as_bool(*no_hit, out.no_hit_last_enemy_phase, error, "condition.no_hit_last_enemy_phase")) {
			return false;
		}
		out.has_no_hit_last_enemy_phase = true;
	}
	return true;
}

bool parse_condition(const JsonValue &value, Condition &out, std::string &error) {
	if (value.type != JsonValue::Type::Object) {
		error = "condition must be an object";
		return false;
	}
	// Unknown predicates must fail in the shared loader, not become unconditional.
	for (const auto &field : value.object) {
		const std::string &key = field.first;
		if (key != "any" && key != "all" && key != "stance" &&
				key != "allure_min" && key != "allure_max" && key != "band" &&
				key != "climax_fired" && key != "no_hit_last_enemy_phase") {
			error = "condition." + key + " is unknown";
			return false;
		}
	}
	if (const JsonValue *any = json_field(value, "any")) {
		if (any->type != JsonValue::Type::Array) {
			error = "condition.any must be an array";
			return false;
		}
		out.use_or = true;
		for (const JsonValue &child : any->array) {
			Condition parsed;
			if (!parse_condition(child, parsed, error)) {
				return false;
			}
			out.children.push_back(std::move(parsed));
		}
		return true;
	}
	if (const JsonValue *all = json_field(value, "all")) {
		if (all->type != JsonValue::Type::Array) {
			error = "condition.all must be an array";
			return false;
		}
		out.use_or = false;
		for (const JsonValue &child : all->array) {
			Condition parsed;
			if (!parse_condition(child, parsed, error)) {
				return false;
			}
			out.children.push_back(std::move(parsed));
		}
		return true;
	}
	return parse_condition_fields(value, out, error);
}

TargetMode default_target(EffectType type) {
	if (type == EffectType::Damage || type == EffectType::StatusTick ||
			type == EffectType::RemoveBlock) {
		return TargetMode::SingleEnemy;
	}
	return TargetMode::Self;
}

bool parse_effect(const JsonValue &value, Effect &out, std::string &error) {
	if (value.type != JsonValue::Type::Object) {
		error = "effect must be an object";
		return false;
	}
	const JsonValue *type_field = json_field(value, "type");
	if (type_field == nullptr) {
		error = "effect is missing type";
		return false;
	}
	std::string type_text;
	if (!as_string(*type_field, type_text, error, "effect.type")) {
		return false;
	}
	if (!parse_effect_type(type_text, out.type, error)) {
		return false;
	}
	out.target = default_target(out.type);
	if (const JsonValue *target = json_field(value, "target")) {
		std::string text;
		if (!as_string(*target, text, error, "effect.target")) {
			return false;
		}
		if (!parse_target(text, out.target, error)) {
			return false;
		}
	}
	if (const JsonValue *trigger = json_field(value, "trigger")) {
		std::string text;
		if (!as_string(*trigger, text, error, "effect.trigger")) {
			return false;
		}
		if (!parse_trigger(text, out.trigger, error)) {
			return false;
		}
	}
	if (const JsonValue *amount = json_field(value, "amount")) {
		if (!parse_amount(*amount, out.amount, error)) {
			return false;
		}
	}
	if (const JsonValue *condition = json_field(value, "condition")) {
		if (!parse_condition(*condition, out.condition, error)) {
			return false;
		}
		out.has_condition = true;
	}
	if (const JsonValue *turns = json_field(value, "turns")) {
		if (!as_int(*turns, out.turns, error, "effect.turns")) {
			return false;
		}
		if (out.turns < 0) {
			error = "effect.turns is out of range";
			return false;
		}
	}
	if (out.type == EffectType::FlipStance) {
		if (const JsonValue *stance = json_field(value, "stance")) {
			std::string text;
			if (!as_string(*stance, text, error, "effect.stance")) {
				return false;
			}
			if (!parse_stance(text, out.target_stance, error)) {
				return false;
			}
			out.has_target_stance = true;
		}
	}
	return true;
}

bool parse_face(const JsonValue &value, CardFaceDef &out, std::string &error, const char *face_name) {
	if (value.type != JsonValue::Type::Object) {
		error = std::string("card.faces.") + face_name + " must be an object";
		return false;
	}
	if (const JsonValue *name = json_field(value, "name")) {
		if (!as_string(*name, out.name, error, "face.name")) {
			return false;
		}
	}
	if (const JsonValue *text = json_field(value, "text")) {
		if (!as_string(*text, out.text, error, "face.text")) {
			return false;
		}
	}
	if (const JsonValue *cost = json_field(value, "cost")) {
		if (!as_int(*cost, out.cost, error, "face.cost")) {
			return false;
		}
		if (out.cost < 0) {
			error = "face.cost is out of range";
			return false;
		}
		out.has_cost = true;
	}
	if (const JsonValue *retain = json_field(value, "retain")) {
		if (!as_bool(*retain, out.retain, error, "face.retain")) {
			return false;
		}
	}
	if (const JsonValue *effects = json_field(value, "effects")) {
		if (effects->type != JsonValue::Type::Array) {
			error = "face.effects must be an array";
			return false;
		}
		for (const JsonValue &effect : effects->array) {
			Effect parsed;
			if (!parse_effect(effect, parsed, error)) {
				return false;
			}
			out.effects.push_back(std::move(parsed));
		}
	}
	return true;
}

bool parse_card(const JsonValue &value, CardDef &out, std::string &error) {
	if (value.type != JsonValue::Type::Object) {
		error = "card must be an object";
		return false;
	}
	const JsonValue *id = json_field(value, "id");
	if (id == nullptr) {
		error = "card is missing id";
		return false;
	}
	if (!as_string(*id, out.id, error, "card.id")) {
		return false;
	}
	if (out.id.empty()) {
		error = "card id is empty";
		return false;
	}
	if (const JsonValue *cost = json_field(value, "cost")) {
		if (!as_int(*cost, out.cost, error, "card.cost")) {
			return false;
		}
		// Legal card cost is [0, INT_MAX] (energy spent to play; rules-v0 §2).
		// INT_MIN is outside that range. Step never negates the cost.
		if (out.cost < 0) {
			error = "card.cost is out of range";
			return false;
		}
	}
	if (const JsonValue *retain = json_field(value, "retain")) {
		if (!as_bool(*retain, out.retain, error, "card.retain")) {
			return false;
		}
	}
	if (const JsonValue *effects = json_field(value, "effects")) {
		if (effects->type != JsonValue::Type::Array) {
			error = "card.effects must be an array";
			return false;
		}
		for (const JsonValue &effect : effects->array) {
			Effect parsed;
			if (!parse_effect(effect, parsed, error)) {
				return false;
			}
			out.effects.push_back(std::move(parsed));
		}
	}
	if (const JsonValue *faces = json_field(value, "faces")) {
		if (faces->type != JsonValue::Type::Object) {
			error = "card.faces must be an object";
			return false;
		}
		const JsonValue *composure = json_field(*faces, "composure");
		if (composure == nullptr) {
			error = "card.faces missing composure";
			return false;
		}
		if (!parse_face(*composure, out.composure_face, error, "composure")) {
			return false;
		}
		const JsonValue *abandon = json_field(*faces, "abandon");
		if (abandon == nullptr) {
			error = "card.faces missing abandon";
			return false;
		}
		if (!parse_face(*abandon, out.abandon_face, error, "abandon")) {
			return false;
		}
		out.has_faces = true;
	}
	return true;
}

} // namespace

int find_card_index(const CardCatalog &catalog, std::string_view id) {
	for (int i = 0; i < static_cast<int>(catalog.cards.size()); ++i) {
		if (catalog.cards[static_cast<std::size_t>(i)].id == id) {
			return i;
		}
	}
	return -1;
}

AllureBand allure_band(const CardCatalog &catalog, int allure) {
	if (allure <= catalog.allure_composure_max) {
		return AllureBand::Composure;
	}
	if (allure <= catalog.allure_neutral_max) {
		return AllureBand::Neutral;
	}
	return AllureBand::Abandon;
}

/// Parses the four combat numbers (draw_per_turn, energy_per_turn, and the two
/// Allure band edges) from an object. All four are required. Shared by
/// `load_catalog` (catalog files) and `apply_deck_json` (standalone deck files).
bool parse_combat_numbers(const JsonValue &object, CardCatalog &catalog, std::string &error) {
	const JsonValue *draw = json_field(object, "draw_per_turn");
	if (draw == nullptr || !as_int(*draw, catalog.draw_per_turn, error, "draw_per_turn")) {
		if (error.empty()) {
			error = "missing draw_per_turn";
		}
		return false;
	}
	// [0, INT_MAX - kHandReserveSlack]. INT_MAX would overflow draw + slack in int.
	if (catalog.draw_per_turn < 0 || catalog.draw_per_turn > INT_MAX - kHandReserveSlack) {
		error = "draw_per_turn is out of range";
		return false;
	}
	const JsonValue *energy = json_field(object, "energy_per_turn");
	if (energy == nullptr || !as_int(*energy, catalog.energy_per_turn, error, "energy_per_turn")) {
		if (error.empty()) {
			error = "missing energy_per_turn";
		}
		return false;
	}
	// Documented range is [0, INT_MAX] (the energy pool ceiling). as_int already
	// rejected values above INT_MAX.
	if (catalog.energy_per_turn < 0) {
		error = "energy_per_turn is out of range";
		return false;
	}
	const JsonValue *cmax = json_field(object, "allure_composure_max");
	if (cmax == nullptr || !as_int(*cmax, catalog.allure_composure_max, error, "allure_composure_max")) {
		if (error.empty()) {
			error = "missing allure_composure_max";
		}
		return false;
	}
	const JsonValue *nmax = json_field(object, "allure_neutral_max");
	if (nmax == nullptr || !as_int(*nmax, catalog.allure_neutral_max, error, "allure_neutral_max")) {
		if (error.empty()) {
			error = "missing allure_neutral_max";
		}
		return false;
	}
	// Strictly rising edges inside 0..10 so Composure, Neutral, and Abandon are
	// each reachable (Abandon's max is the meter max, 10).
	const int composure_max = catalog.allure_composure_max;
	const int neutral_max = catalog.allure_neutral_max;
	if (composure_max < kAllureMin || neutral_max > kAllureMax ||
			!(composure_max < neutral_max && neutral_max < kAllureMax)) {
		error = "allure bands are out of range";
		return false;
	}
	return true;
}

/// Parses a `deck` id array into `starting_deck`. Shared by `load_catalog`
/// (optional there) and `apply_deck_json` (required there).
bool parse_deck_ids(const JsonValue &deck, CardCatalog &catalog, std::string &error) {
	if (deck.type != JsonValue::Type::Array) {
		error = "deck must be an array";
		return false;
	}
	for (const JsonValue &entry : deck.array) {
		std::string id;
		if (!as_string(entry, id, error, "deck entry")) {
			return false;
		}
		const int index = find_card_index(catalog, id);
		if (index < 0) {
			error = "deck names unknown card '" + id + "'";
			return false;
		}
		catalog.starting_deck.push_back(index);
	}
	return true;
}

bool parse_stance_passives(const JsonValue &object, CardCatalog &catalog, std::string &error) {
	const JsonValue *passives = json_field(object, "stance_passives");
	if (passives == nullptr) {
		return true;
	}
	if (passives->type != JsonValue::Type::Object) {
		error = "stance_passives must be an object";
		return false;
	}
	if (const JsonValue *composure = json_field(*passives, "composure")) {
		if (composure->type != JsonValue::Type::Object) {
			error = "stance_passives.composure must be an object";
			return false;
		}
		if (const JsonValue *d = json_field(*composure, "damage_bonus")) {
			if (!as_int(*d, catalog.composure_damage_bonus, error,
						"stance_passives.composure.damage_bonus")) {
				return false;
			}
		}
		if (const JsonValue *b = json_field(*composure, "block_bonus")) {
			if (!as_int(*b, catalog.composure_block_bonus, error,
						"stance_passives.composure.block_bonus")) {
				return false;
			}
		}
	}
	if (const JsonValue *abandon = json_field(*passives, "abandon")) {
		if (abandon->type != JsonValue::Type::Object) {
			error = "stance_passives.abandon must be an object";
			return false;
		}
		if (const JsonValue *d = json_field(*abandon, "damage_bonus")) {
			if (!as_int(*d, catalog.abandon_damage_bonus, error,
						"stance_passives.abandon.damage_bonus")) {
				return false;
			}
		}
		if (const JsonValue *b = json_field(*abandon, "block_bonus")) {
			if (!as_int(*b, catalog.abandon_block_bonus, error,
						"stance_passives.abandon.block_bonus")) {
				return false;
			}
		}
	}
	return true;
}

CatalogLoadResult load_catalog(std::string_view json) {
	CatalogLoadResult result;
	const JsonParseResult parsed = parse_json(json);
	if (!parsed.ok) {
		result.error = parsed.error;
		return result;
	}
	if (parsed.value.type != JsonValue::Type::Object) {
		result.error = "catalog JSON must be an object";
		return result;
	}

	if (!parse_combat_numbers(parsed.value, result.catalog, result.error)) {
		return result;
	}

	if (!parse_stance_passives(parsed.value, result.catalog, result.error)) {
		return result;
	}

	const JsonValue *cards = json_field(parsed.value, "cards");
	if (cards == nullptr || cards->type != JsonValue::Type::Array) {
		result.error = "missing cards array";
		return result;
	}
	for (const JsonValue &card_json : cards->array) {
		CardDef card;
		if (!parse_card(card_json, card, result.error)) {
			return result;
		}
		if (find_card_index(result.catalog, card.id) >= 0) {
			result.error = "duplicate card id '" + card.id + "'";
			return result;
		}
		result.catalog.cards.push_back(std::move(card));
	}

	if (const JsonValue *deck = json_field(parsed.value, "deck")) {
		if (!parse_deck_ids(*deck, result.catalog, result.error)) {
			return result;
		}
	}

	result.ok = true;
	return result;
}

CardLoadResult load_card(std::string_view json) {
	CardLoadResult result;
	const JsonParseResult parsed = parse_json(json);
	if (!parsed.ok) {
		result.error = parsed.error;
		return result;
	}
	if (!parse_card(parsed.value, result.card, result.error)) {
		return result;
	}
	result.ok = true;
	return result;
}

bool apply_deck_json(std::string_view json, CardCatalog &catalog, std::string &error) {
	const JsonParseResult parsed = parse_json(json);
	if (!parsed.ok) {
		error = parsed.error;
		return false;
	}
	if (parsed.value.type != JsonValue::Type::Object) {
		error = "deck JSON must be an object";
		return false;
	}
	if (!parse_combat_numbers(parsed.value, catalog, error)) {
		return false;
	}
	if (!parse_stance_passives(parsed.value, catalog, error)) {
		return false;
	}
	const JsonValue *deck = json_field(parsed.value, "deck");
	if (deck == nullptr) {
		error = "missing deck array";
		return false;
	}
	return parse_deck_ids(*deck, catalog, error);
}

namespace {

std::string read_text_file(const std::filesystem::path &path, std::string &error) {
	std::ifstream in(path, std::ios::binary);
	if (!in) {
		error = "cannot open " + path.string();
		return {};
	}
	std::ostringstream buffer;
	buffer << in.rdbuf();
	return buffer.str();
}

bool load_cards_from_dir(const std::filesystem::path &dir, bool lenient, CardCatalog &built,
		std::string &error) {
	std::vector<std::filesystem::path> names;
	std::error_code ec;
	for (const auto &entry : std::filesystem::directory_iterator(dir, ec)) {
		if (entry.is_regular_file(ec) && entry.path().extension() == ".json") {
			names.push_back(entry.path());
		}
	}
	if (ec) {
		error = "cannot list " + dir.string();
		return false;
	}
	std::sort(names.begin(), names.end());
	for (const std::filesystem::path &name : names) {
		const std::string text = read_text_file(name, error);
		if (text.empty()) {
			return false;
		}
		const CardLoadResult loaded = load_card(text);
		if (!loaded.ok) {
			if (lenient) {
				continue;
			}
			error = name.filename().string() + ": " + loaded.error;
			return false;
		}
		if (find_card_index(built, loaded.card.id) >= 0) {
			if (lenient) {
				continue;
			}
			error = "duplicate card id '" + loaded.card.id + "' in " + dir.string();
			return false;
		}
		built.cards.push_back(std::move(loaded.card));
	}
	return true;
}

} // namespace

CatalogLoadResult load_catalog_dir(const std::filesystem::path &cards_dir,
		const std::filesystem::path &deck_path) {
	CatalogLoadResult result;
	std::string error;
	if (!std::filesystem::is_directory(cards_dir)) {
		result.error = "cards path is not a directory: " + cards_dir.string();
		return result;
	}

	CardCatalog built;
	if (!load_cards_from_dir(cards_dir, false, built, error)) {
		result.error = error;
		return result;
	}

	// Shared primitives: a deck may reference cards from a sibling p_a
	// directory (the P-B deck does) without duplicating their JSON.
	const std::filesystem::path shared_dir = cards_dir.parent_path() / "p_a";
	if (shared_dir != cards_dir && std::filesystem::is_directory(shared_dir)) {
		if (!load_cards_from_dir(shared_dir, true, built, error)) {
			result.error = error;
			return result;
		}
	}

	const std::string deck_json = read_text_file(deck_path, error);
	if (deck_json.empty()) {
		result.error = "deck: " + error;
		return result;
	}
	if (!apply_deck_json(deck_json, built, error)) {
		result.error = "deck " + deck_path.filename().string() + ": " + error;
		return result;
	}

	result.catalog = std::move(built);
	result.ok = true;
	return result;
}

} // namespace rp
