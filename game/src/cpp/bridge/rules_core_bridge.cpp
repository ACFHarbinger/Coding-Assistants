#include "bridge/rules_core_bridge.hpp"

#include <godot_cpp/classes/file_access.hpp>
#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/variant/array.hpp>

#include <climits>
#include <cstdint>
#include <cstring>
#include <string_view>

namespace godot {
namespace {

std::uint64_t bits_from_variant(const Variant &value) {
	if (value.get_type() != Variant::INT) {
		return 0;
	}
	const std::int64_t bits = value;
	std::uint64_t out = 0;
	static_assert(sizeof(bits) == sizeof(out), "int64 and uint64 must match");
	std::memcpy(&out, &bits, sizeof(out));
	return out;
}

std::int64_t bits_to_int64(std::uint64_t value) {
	std::int64_t out = 0;
	std::memcpy(&out, &value, sizeof(out));
	return out;
}

/// Documented integer ranges for an incoming combat snapshot. Values outside
/// these ranges are an error dictionary; `step` is not called.
/// - turn, energy, block, retained_block, player_hp, enemy hp / block: [0, INT_MAX]
/// - allure: [kAllureMin, kAllureMax] (0..10)
/// - combat_rng, reward_rng: any int64 bit pattern (SplitMix64 counter)
/// - hand, draw_pile, discard_pile def indices: [0, catalog.cards.size())
/// - damage_mod and tick amounts: any int32 (status mods may be negative)
/// - enemy intent: None..Block; intent_amount: [0, INT_MAX]
/// - stance: Composure or Abandon
bool take_int(const Dictionary &dict, const char *key, std::int64_t min_value, std::int64_t max_value,
		int fallback, int &out) {
	if (!dict.has(key)) {
		out = fallback;
		return fallback >= min_value && static_cast<std::int64_t>(fallback) <= max_value;
	}
	const Variant value = dict[key];
	if (value.get_type() != Variant::INT) {
		return false;
	}
	const std::int64_t number = static_cast<std::int64_t>(value);
	if (number < min_value || number > max_value) {
		return false;
	}
	out = static_cast<int>(number);
	return true;
}

bool take_rng(const Dictionary &dict, const char *key, std::uint64_t &out) {
	if (!dict.has(key)) {
		out = 0;
		return true;
	}
	const Variant value = dict[key];
	if (value.get_type() != Variant::INT) {
		return false;
	}
	out = bits_from_variant(value);
	return true;
}

bool take_bool(const Dictionary &dict, const char *key, bool fallback, bool &out) {
	if (!dict.has(key)) {
		out = fallback;
		return true;
	}
	const Variant value = dict[key];
	if (value.get_type() != Variant::BOOL) {
		return false;
	}
	out = static_cast<bool>(value);
	return true;
}

bool read_pile(const Dictionary &state, const char *key, std::vector<rp::CardInstance> &pile,
		const rp::CardCatalog &catalog, const char *&error, const char *index_error) {
	if (!state.has(key)) {
		return true;
	}
	const Variant value = state[key];
	if (value.get_type() != Variant::ARRAY) {
		error = index_error;
		return false;
	}
	const Array rows = value;
	if (rows.size() < 0 || rows.size() > static_cast<int64_t>(INT_MAX)) {
		error = index_error;
		return false;
	}
	const std::int64_t def_max = static_cast<std::int64_t>(catalog.cards.size()) - 1;
	pile.reserve(static_cast<std::size_t>(rows.size()));
	for (int64_t i = 0; i < rows.size(); ++i) {
		const Variant item = rows[i];
		rp::CardInstance instance;
		if (item.get_type() == Variant::INT) {
			const std::int64_t def = static_cast<std::int64_t>(item);
			if (def < 0 || def > def_max) {
				error = index_error;
				return false;
			}
			instance.def = static_cast<int>(def);
			instance.retain = catalog.cards[static_cast<std::size_t>(instance.def)].retain;
		} else if (item.get_type() == Variant::DICTIONARY) {
			const Dictionary row = item;
			int def = 0;
			if (!take_int(row, "def", 0, def_max, 0, def)) {
				error = index_error;
				return false;
			}
			instance.def = def;
			const bool catalog_retain = catalog.cards[static_cast<std::size_t>(instance.def)].retain;
			if (!take_bool(row, "retain", catalog_retain, instance.retain)) {
				error = index_error;
				return false;
			}
		} else {
			error = index_error;
			return false;
		}
		pile.push_back(instance);
	}
	return true;
}

Array write_pile(const std::vector<rp::CardInstance> &pile) {
	Array rows;
	rows.resize(static_cast<int64_t>(pile.size()));
	for (int i = 0; i < static_cast<int>(pile.size()); ++i) {
		const rp::CardInstance &card = pile[static_cast<std::size_t>(i)];
		Dictionary row;
		row["def"] = card.def;
		row["retain"] = card.retain;
		rows[i] = row;
	}
	return rows;
}

bool read_enemies(const Dictionary &state, std::vector<rp::EnemyState> &enemies, const char *&error) {
	if (!state.has("enemies")) {
		return true;
	}
	const Variant value = state["enemies"];
	if (value.get_type() != Variant::ARRAY) {
		error = "enemies is out of range";
		return false;
	}
	const Array rows = value;
	if (rows.size() < 0 || rows.size() > static_cast<int64_t>(INT_MAX)) {
		error = "enemies is out of range";
		return false;
	}
	enemies.reserve(static_cast<std::size_t>(rows.size()));
	for (int64_t i = 0; i < rows.size(); ++i) {
		if (rows[i].get_type() != Variant::DICTIONARY) {
			error = "enemies is out of range";
			return false;
		}
		const Dictionary row = rows[i];
		rp::EnemyState enemy;
		int intent = 0;
		if (!take_int(row, "hp", 0, INT_MAX, 0, enemy.hp) ||
				!take_int(row, "intent", static_cast<int>(rp::IntentKind::None),
						static_cast<int>(rp::IntentKind::Block), 0, intent) ||
				!take_int(row, "intent_amount", 0, INT_MAX, 0, enemy.intent_amount) ||
				!take_int(row, "block", 0, INT_MAX, 0, enemy.block) ||
				!take_int(row, "retained_block", 0, INT_MAX, 0, enemy.retained_block) ||
				!take_int(row, "tick", INT_MIN, INT_MAX, 0, enemy.tick) ||
				!take_int(row, "damage_mod", INT_MIN, INT_MAX, 0, enemy.damage_mod)) {
			error = "enemy integer is out of range";
			return false;
		}
		enemy.intent = static_cast<rp::IntentKind>(intent);
		enemies.push_back(enemy);
	}
	return true;
}

bool read_rules_state(const Dictionary &state, const rp::CardCatalog &catalog, rp::RulesState &out,
		const char *&error) {
	if (!take_int(state, "turn", 0, INT_MAX, 0, out.turn)) {
		error = "turn is out of range";
		return false;
	}
	if (!take_rng(state, "combat_rng", out.combat_rng)) {
		error = "combat_rng is out of range";
		return false;
	}
	if (!take_rng(state, "reward_rng", out.reward_rng)) {
		error = "reward_rng is out of range";
		return false;
	}
	if (!take_int(state, "energy", 0, INT_MAX, 0, out.energy)) {
		error = "energy is out of range";
		return false;
	}
	if (!take_int(state, "block", 0, INT_MAX, 0, out.block)) {
		error = "block is out of range";
		return false;
	}
	if (!take_int(state, "retained_block", 0, INT_MAX, 0, out.retained_block)) {
		error = "retained_block is out of range";
		return false;
	}
	if (!take_int(state, "player_hp", 0, INT_MAX, 0, out.player_hp)) {
		error = "player_hp is out of range";
		return false;
	}
	if (!take_int(state, "allure", rp::kAllureMin, rp::kAllureMax, 0, out.allure)) {
		error = "allure is out of range";
		return false;
	}
	if (!take_int(state, "damage_mod", INT_MIN, INT_MAX, 0, out.damage_mod)) {
		error = "damage_mod is out of range";
		return false;
	}
	if (!take_int(state, "tick_amount", INT_MIN, INT_MAX, 0, out.tick_amount)) {
		error = "tick_amount is out of range";
		return false;
	}
	if (!take_bool(state, "player_phase", false, out.player_phase)) {
		error = "player_phase is out of range";
		return false;
	}
	int stance = 0;
	if (!take_int(state, "stance", static_cast<int>(rp::Stance::Composure),
				static_cast<int>(rp::Stance::Abandon), 0, stance)) {
		error = "stance is out of range";
		return false;
	}
	out.stance = static_cast<rp::Stance>(stance);
	if (!read_pile(state, "hand", out.hand, catalog, error, "hand index is out of range") ||
			!read_pile(state, "draw_pile", out.draw_pile, catalog, error, "draw_pile index is out of range") ||
			!read_pile(state, "discard_pile", out.discard_pile, catalog, error,
					"discard_pile index is out of range") ||
			!read_enemies(state, out.enemies, error)) {
		return false;
	}
	return true;
}

bool read_action(const Dictionary &action, rp::Action &out, const char *&error) {
	const String kind = action.get("kind", "none");
	if (kind == String("end_turn")) {
		out.kind = rp::ActionKind::EndTurn;
	} else if (kind == String("start_turn")) {
		out.kind = rp::ActionKind::StartTurn;
	} else if (kind == String("play_card")) {
		out.kind = rp::ActionKind::PlayCard;
	}
	if (!take_int(action, "hand_index", INT_MIN, INT_MAX, 0, out.hand_index)) {
		error = "hand_index is out of range";
		return false;
	}
	if (!take_int(action, "target_index", INT_MIN, INT_MAX, 0, out.target_index)) {
		error = "target_index is out of range";
		return false;
	}
	return true;
}

Dictionary error_dictionary(const char *error) {
	Dictionary out;
	out["ok"] = false;
	out["error"] = String(error != nullptr ? error : "state is out of range");
	return out;
}

Array write_enemies(const std::vector<rp::EnemyState> &enemies) {
	Array rows;
	rows.resize(static_cast<int64_t>(enemies.size()));
	for (int i = 0; i < static_cast<int>(enemies.size()); ++i) {
		const rp::EnemyState &enemy = enemies[static_cast<std::size_t>(i)];
		Dictionary row;
		row["hp"] = enemy.hp;
		row["intent"] = static_cast<int>(enemy.intent);
		row["intent_amount"] = enemy.intent_amount;
		row["block"] = enemy.block;
		row["retained_block"] = enemy.retained_block;
		row["tick"] = enemy.tick;
		row["damage_mod"] = enemy.damage_mod;
		rows[i] = row;
	}
	return rows;
}

Array write_events(const rp::ReplayLog &log) {
	Array rows;
	rows.resize(static_cast<int64_t>(log.events.size()));
	for (int i = 0; i < static_cast<int>(log.events.size()); ++i) {
		const rp::ReplayEvent &event = log.events[static_cast<std::size_t>(i)];
		Dictionary row;
		row["kind"] = static_cast<int>(event.kind);
		row["a"] = event.a;
		row["b"] = event.b;
		row["c"] = event.c;
		rows[i] = row;
	}
	return rows;
}

const char *combat_outcome(const rp::RulesState &state) {
	if (state.player_hp <= 0) {
		return "loss";
	}
	for (const rp::EnemyState &enemy : state.enemies) {
		if (enemy.hp > 0) {
			return "ongoing";
		}
	}
	return "win";
}

Dictionary write_state(const rp::RulesState &state, const rp::ReplayLog &log) {
	Dictionary out;
	out["turn"] = state.turn;
	out["combat_rng"] = bits_to_int64(state.combat_rng);
	out["reward_rng"] = bits_to_int64(state.reward_rng);
	out["energy"] = state.energy;
	out["block"] = state.block;
	out["retained_block"] = state.retained_block;
	out["player_hp"] = state.player_hp;
	out["allure"] = state.allure;
	out["allure_band"] = static_cast<int>(rp::allure_band(state.catalog, state.allure));
	out["damage_mod"] = state.damage_mod;
	out["tick_amount"] = state.tick_amount;
	out["player_phase"] = state.player_phase;
	out["stance"] = static_cast<int>(state.stance);
	out["hand"] = write_pile(state.hand);
	out["draw_pile"] = write_pile(state.draw_pile);
	out["discard_pile"] = write_pile(state.discard_pile);
	out["enemies"] = write_enemies(state.enemies);
	out["events"] = write_events(log);
	out["outcome"] = String(combat_outcome(state));
	return out;
}

} // namespace

void RulesCore::_bind_methods() {
	ClassDB::bind_method(D_METHOD("version"), &RulesCore::version);
	ClassDB::bind_method(D_METHOD("load_catalog", "path"), &RulesCore::load_catalog);
	ClassDB::bind_method(D_METHOD("load_encounter", "path", "seed"), &RulesCore::load_encounter);
	ClassDB::bind_method(D_METHOD("step", "state", "action"), &RulesCore::step);
}

String RulesCore::version() const {
	return String(rp::kVersion.data());
}

bool RulesCore::load_catalog(const String &path) {
	Ref<FileAccess> file = FileAccess::open(path, FileAccess::READ);
	if (file.is_null() || !file->is_open()) {
		return false;
	}
	const String text = file->get_as_text();
	const CharString utf8 = text.utf8();
	const rp::CatalogLoadResult loaded =
			rp::load_catalog(std::string_view(utf8.get_data(), static_cast<std::size_t>(utf8.length())));
	if (!loaded.ok) {
		return false;
	}
	catalog_ = std::move(loaded.catalog);
	catalog_loaded_ = true;
	return true;
}

Dictionary RulesCore::load_encounter(const String &path, int64_t seed) const {
	if (!catalog_loaded_) {
		return error_dictionary("catalog is not loaded");
	}
	Ref<FileAccess> file = FileAccess::open(path, FileAccess::READ);
	if (file.is_null() || !file->is_open()) {
		return error_dictionary("encounter file did not open");
	}
	const String text = file->get_as_text();
	const CharString utf8 = text.utf8();
	const rp::EncounterLoadResult loaded =
			rp::load_encounter(std::string_view(utf8.get_data(), static_cast<std::size_t>(utf8.length())));
	if (!loaded.ok) {
		Dictionary out;
		out["ok"] = false;
		out["error"] = String(loaded.error.c_str());
		return out;
	}
	std::uint64_t seed_bits = 0;
	static_assert(sizeof(seed_bits) == sizeof(seed), "int64 and uint64 must match");
	std::memcpy(&seed_bits, &seed, sizeof(seed_bits));
	const rp::RulesState state = rp::make_encounter(seed_bits, catalog_, loaded.encounter);
	rp::ReplayLog log;
	return write_state(state, log);
}

Dictionary RulesCore::step(const Dictionary &state, const Dictionary &action) const {
	rp::RulesState rules_state;
	rules_state.catalog = catalog_;
	const char *error = nullptr;
	if (!read_rules_state(state, catalog_, rules_state, error)) {
		return error_dictionary(error);
	}
	rp::Action rules_action;
	if (!read_action(action, rules_action, error)) {
		return error_dictionary(error);
	}

	rp::ReplayLog log;
	log.reserve(32);
	const rp::RulesState next = rp::step(rules_state, rules_action, log);
	return write_state(next, log);
}

} // namespace godot
