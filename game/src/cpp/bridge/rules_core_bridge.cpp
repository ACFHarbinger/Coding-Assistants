#include "bridge/rules_core_bridge.hpp"

#include "rules_core/hub.hpp"
#include "rules_core/payout.hpp"
#include "rules_core/profile.hpp"

#include <godot_cpp/classes/dir_access.hpp>
#include <godot_cpp/classes/file_access.hpp>
#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/variant/array.hpp>

#include <algorithm>
#include <climits>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <string_view>
#include <vector>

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

std::string to_utf8(const String &value) {
	const CharString utf8 = value.utf8();
	return std::string(utf8.get_data(), static_cast<std::size_t>(utf8.length()));
}

bool collect_res_json_dir(const String &dir_path, bool required, std::vector<rp::CatalogText> &out) {
	Ref<DirAccess> dir = DirAccess::open(dir_path);
	if (dir.is_null()) {
		return !required;
	}
	if (dir->list_dir_begin() != OK) {
		return !required;
	}
	PackedStringArray names;
	while (true) {
		const String name = dir->get_next();
		if (name.is_empty()) {
			break;
		}
		if (dir->current_is_dir() || !name.ends_with(".json")) {
			continue;
		}
		names.push_back(name);
	}
	dir->list_dir_end();
	names.sort();
	for (int i = 0; i < names.size(); ++i) {
		const String name = names[i];
		Ref<FileAccess> file = FileAccess::open(dir_path.path_join(name), FileAccess::READ);
		if (file.is_null() || !file->is_open()) {
			return false;
		}
		const std::string bytes = to_utf8(file->get_as_text());
		out.push_back(rp::CatalogText{to_utf8(name), bytes});
	}
	return true;
}

/// Documented integer ranges for an incoming combat snapshot. Values outside
/// these ranges are an error dictionary; `step` is not called.
/// - turn, energy, block, retained_block, player_hp, enemy hp / block: [0, INT_MAX]
/// - allure: [kAllureMin, kAllureMax] (0..10)
/// - combat_rng, reward_rng: any int64 bit pattern (SplitMix64 counter)
/// - hand, draw_pile, discard_pile def indices: [0, catalog.cards.size())
/// - damage_mod, damage_percent, and tick amounts: any int32 (status mods may be negative)
/// - enemy intent: None..Charge; intent_amount and intent times: [0, INT_MAX] and times >= 1
/// - player_hp_max, pending_energy, focus_next_attack, damage_percent_turns: [0, INT_MAX]
/// - stance: Composure or Abandon
/// - climax_fired defaults false; no_hit_last_enemy_phase defaults true
/// - intent_cycle, when present, is a list of steps (each a list of {intent, amount, times})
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

Array write_effects(const std::vector<rp::Effect> &effects) {
	Array rows;
	rows.resize(static_cast<int64_t>(effects.size()));
	for (int i = 0; i < static_cast<int>(effects.size()); ++i) {
		const rp::Effect &e = effects[static_cast<std::size_t>(i)];
		Dictionary row;
		const char *type_name = "damage";
		switch (e.type) {
		case rp::EffectType::Damage: type_name = "damage"; break;
		case rp::EffectType::Block: type_name = "block"; break;
		case rp::EffectType::DrawCards: type_name = "draw"; break;
		case rp::EffectType::GainEnergy: type_name = "energy"; break;
		case rp::EffectType::Allure: type_name = "allure"; break;
		case rp::EffectType::FlipStance: type_name = "flip_stance"; break;
		case rp::EffectType::StatusDamageMod: type_name = "status_damage_mod"; break;
		case rp::EffectType::StatusTick: type_name = "status_tick"; break;
		case rp::EffectType::Heal: type_name = "heal"; break;
		case rp::EffectType::Discard: type_name = "discard"; break;
		case rp::EffectType::Exhaust: type_name = "exhaust"; break;
		case rp::EffectType::FocusNextAttack: type_name = "focus_next_attack"; break;
		case rp::EffectType::RemoveBlock: type_name = "remove_block"; break;
		case rp::EffectType::GainEnergyNextTurn: type_name = "gain_energy_next_turn"; break;
		}
		row["type"] = String(type_name);
		const char *target_name = "self";
		switch (e.target) {
		case rp::TargetMode::Self: target_name = "self"; break;
		case rp::TargetMode::SingleEnemy: target_name = "single_enemy"; break;
		case rp::TargetMode::AllEnemies: target_name = "all_enemies"; break;
		case rp::TargetMode::RandomEnemy: target_name = "random_enemy"; break;
		case rp::TargetMode::FrontEnemy: target_name = "front_enemy"; break;
		}
		row["target"] = String(target_name);
		row["amount"] = e.amount.base;
		if (e.turns > 0) {
			row["turns"] = e.turns;
		}
		rows[i] = row;
	}
	return rows;
}

Array write_pile(const std::vector<rp::CardInstance> &pile, const rp::CardCatalog &catalog,
		rp::Stance stance = rp::Stance::Composure, bool is_hand = false) {
	Array rows;
	rows.resize(static_cast<int64_t>(pile.size()));
	for (int i = 0; i < static_cast<int>(pile.size()); ++i) {
		const rp::CardInstance &card = pile[static_cast<std::size_t>(i)];
		Dictionary row;
		row["def"] = card.def;
		row["retain"] = card.retain;
		if (card.def >= 0 && card.def < static_cast<int>(catalog.cards.size())) {
			const rp::CardDef &def = catalog.cards[static_cast<std::size_t>(card.def)];
			row["id"] = String(def.id.c_str());
			row["cost"] = rp::effective_card_cost(def, stance);
			if (is_hand && def.has_faces) {
				row["active_face"] = (stance == rp::Stance::Abandon) ? String("abandon") : String("composure");
				Dictionary faces;
				Dictionary comp_dict;
				comp_dict["id"] = String(def.id.c_str());
				comp_dict["name"] = String(def.composure_face.name.c_str());
				comp_dict["cost"] = def.composure_face.has_cost ? def.composure_face.cost : def.cost;
				comp_dict["retain"] = def.composure_face.retain;
				comp_dict["text"] = String(def.composure_face.text.c_str());
				comp_dict["effects"] = write_effects(def.composure_face.effects);
				faces["composure"] = comp_dict;

				Dictionary aban_dict;
				aban_dict["id"] = String(def.id.c_str());
				aban_dict["name"] = String(def.abandon_face.name.c_str());
				aban_dict["cost"] = def.abandon_face.has_cost ? def.abandon_face.cost : def.cost;
				aban_dict["retain"] = def.abandon_face.retain;
				aban_dict["text"] = String(def.abandon_face.text.c_str());
				aban_dict["effects"] = write_effects(def.abandon_face.effects);
				faces["abandon"] = aban_dict;

				row["faces"] = faces;
			}
		}
		rows[i] = row;
	}
	return rows;
}

bool read_intent_action(const Dictionary &row, rp::IntentAction &out, const char *&error) {
	int kind = 0;
	if (!take_int(row, "intent", static_cast<int>(rp::IntentKind::None),
				static_cast<int>(rp::IntentKind::Charge), 0, kind) ||
			!take_int(row, "amount", 0, INT_MAX, 0, out.amount) ||
			!take_int(row, "times", 1, INT_MAX, 1, out.times)) {
		error = "enemy integer is out of range";
		return false;
	}
	out.kind = static_cast<rp::IntentKind>(kind);
	return true;
}

bool read_intent_cycle(const Dictionary &row, rp::EnemyState &enemy, const char *&error) {
	if (!row.has("intent_cycle")) {
		return true;
	}
	const Variant value = row["intent_cycle"];
	if (value.get_type() != Variant::ARRAY) {
		error = "enemies is out of range";
		return false;
	}
	const Array steps = value;
	enemy.intent_cycle.reserve(static_cast<std::size_t>(steps.size()));
	for (int64_t s = 0; s < steps.size(); ++s) {
		std::vector<rp::IntentAction> step;
		if (steps[s].get_type() == Variant::DICTIONARY) {
			rp::IntentAction action;
			const Dictionary action_row = steps[s];
			if (!read_intent_action(action_row, action, error)) {
				return false;
			}
			step.push_back(action);
		} else if (steps[s].get_type() == Variant::ARRAY) {
			const Array actions = steps[s];
			if (actions.is_empty()) {
				error = "enemies is out of range";
				return false;
			}
			step.reserve(static_cast<std::size_t>(actions.size()));
			for (int64_t a = 0; a < actions.size(); ++a) {
				if (actions[a].get_type() != Variant::DICTIONARY) {
					error = "enemies is out of range";
					return false;
				}
				rp::IntentAction action;
				const Dictionary action_row = actions[a];
				if (!read_intent_action(action_row, action, error)) {
					return false;
				}
				step.push_back(action);
			}
		} else {
			error = "enemies is out of range";
			return false;
		}
		enemy.intent_cycle.push_back(std::move(step));
	}
	if (!enemy.intent_cycle.empty() && enemy.intent_index >= static_cast<int>(enemy.intent_cycle.size())) {
		error = "enemy integer is out of range";
		return false;
	}
	return true;
}

Array write_intent_cycle(const std::vector<std::vector<rp::IntentAction>> &cycle) {
	Array steps;
	steps.resize(static_cast<int64_t>(cycle.size()));
	for (int s = 0; s < static_cast<int>(cycle.size()); ++s) {
		const std::vector<rp::IntentAction> &actions = cycle[static_cast<std::size_t>(s)];
		Array rows;
		rows.resize(static_cast<int64_t>(actions.size()));
		for (int a = 0; a < static_cast<int>(actions.size()); ++a) {
			const rp::IntentAction &action = actions[static_cast<std::size_t>(a)];
			Dictionary row;
			row["intent"] = static_cast<int>(action.kind);
			row["amount"] = action.amount;
			row["times"] = action.times;
			rows[a] = row;
		}
		steps[s] = rows;
	}
	return steps;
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
						static_cast<int>(rp::IntentKind::Charge), 0, intent) ||
				!take_int(row, "intent_amount", 0, INT_MAX, 0, enemy.intent_amount) ||
				!take_int(row, "intent_times", 1, INT_MAX, 1, enemy.intent_times) ||
				!take_int(row, "intent_index", 0, INT_MAX, 0, enemy.intent_index) ||
				!take_int(row, "block", 0, INT_MAX, 0, enemy.block) ||
				!take_int(row, "retained_block", 0, INT_MAX, 0, enemy.retained_block) ||
				!take_int(row, "tick", INT_MIN, INT_MAX, 0, enemy.tick) ||
				!take_int(row, "damage_mod", INT_MIN, INT_MAX, 0, enemy.damage_mod) ||
				!take_int(row, "damage_percent", INT_MIN, INT_MAX, 0, enemy.damage_percent) ||
				!take_int(row, "damage_percent_turns", 0, INT_MAX, 0, enemy.damage_percent_turns) ||
				!take_bool(row, "skip_next_intent", false, enemy.skip_next_intent)) {
			error = "enemy integer is out of range";
			return false;
		}
		enemy.intent = static_cast<rp::IntentKind>(intent);
		if (!read_intent_cycle(row, enemy, error)) {
			return false;
		}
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
	if (state.has("player_hp_max")) {
		if (!take_int(state, "player_hp_max", 0, INT_MAX, 0, out.player_hp_max)) {
			error = "player_hp_max is out of range";
			return false;
		}
	} else {
		out.player_hp_max = out.player_hp;
	}
	if (!take_int(state, "allure", rp::kAllureMin, rp::kAllureMax, 0, out.allure)) {
		error = "allure is out of range";
		return false;
	}
	if (!take_int(state, "damage_mod", INT_MIN, INT_MAX, 0, out.damage_mod)) {
		error = "damage_mod is out of range";
		return false;
	}
	if (!take_int(state, "damage_percent", INT_MIN, INT_MAX, 0, out.damage_percent)) {
		error = "damage_percent is out of range";
		return false;
	}
	if (!take_int(state, "damage_percent_turns", 0, INT_MAX, 0, out.damage_percent_turns)) {
		error = "damage_percent_turns is out of range";
		return false;
	}
	if (!take_int(state, "pending_energy", 0, INT_MAX, 0, out.pending_energy)) {
		error = "pending_energy is out of range";
		return false;
	}
	if (!take_int(state, "focus_next_attack", 0, INT_MAX, 0, out.focus_next_attack)) {
		error = "focus_next_attack is out of range";
		return false;
	}
	if (!take_bool(state, "climax_fired", false, out.climax_fired)) {
		error = "climax_fired is out of range";
		return false;
	}
	if (!take_bool(state, "no_hit_last_enemy_phase", true, out.no_hit_last_enemy_phase)) {
		error = "no_hit_last_enemy_phase is out of range";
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
		row["intent_times"] = enemy.intent_times;
		row["intent_index"] = enemy.intent_index;
		row["skip_next_intent"] = enemy.skip_next_intent;
		row["damage_percent"] = enemy.damage_percent;
		row["damage_percent_turns"] = enemy.damage_percent_turns;
		row["intent_cycle"] = write_intent_cycle(enemy.intent_cycle);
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
	out["player_hp_max"] = state.player_hp_max;
	out["allure"] = state.allure;
	out["allure_band"] = static_cast<int>(rp::allure_band(state.catalog, state.allure));
	out["damage_mod"] = state.damage_mod;
	out["damage_percent"] = state.damage_percent;
	out["damage_percent_turns"] = state.damage_percent_turns;
	out["pending_energy"] = state.pending_energy;
	out["focus_next_attack"] = state.focus_next_attack;
	out["climax_fired"] = state.climax_fired;
	out["no_hit_last_enemy_phase"] = state.no_hit_last_enemy_phase;
	out["tick_amount"] = state.tick_amount;
	out["player_phase"] = state.player_phase;
	out["stance"] = static_cast<int>(state.stance);
	out["hand"] = write_pile(state.hand, state.catalog, state.stance, true);
	out["draw_pile"] = write_pile(state.draw_pile, state.catalog, state.stance, false);
	out["discard_pile"] = write_pile(state.discard_pile, state.catalog, state.stance, false);
	out["enemies"] = write_enemies(state.enemies);
	out["events"] = write_events(log);
	out["outcome"] = String(combat_outcome(state));
	return out;
}

} // namespace

void RulesCore::_bind_methods() {
	ClassDB::bind_method(D_METHOD("version"), &RulesCore::version);
	ClassDB::bind_method(D_METHOD("load_catalog", "path"), &RulesCore::load_catalog);
	ClassDB::bind_method(D_METHOD("load_catalog_dir", "cards_dir", "deck_path"), &RulesCore::load_catalog_dir);
	ClassDB::bind_method(D_METHOD("load_encounter", "path", "seed"), &RulesCore::load_encounter);
	ClassDB::bind_method(D_METHOD("load_run", "path", "seed"), &RulesCore::load_run);
	ClassDB::bind_method(D_METHOD("run_state"), &RulesCore::run_state);
	ClassDB::bind_method(D_METHOD("next_fight"), &RulesCore::next_fight);
	ClassDB::bind_method(D_METHOD("preview_step", "state", "action"), &RulesCore::preview_step);
	ClassDB::bind_method(D_METHOD("step", "state", "action"), &RulesCore::step);
	ClassDB::bind_method(D_METHOD("apply_profile", "profile_json", "hub_dir"), &RulesCore::apply_profile);
	ClassDB::bind_method(D_METHOD("run_payout"), &RulesCore::run_payout);
	ClassDB::bind_method(D_METHOD("apply_run_payout", "profile_json"), &RulesCore::apply_run_payout);
	ClassDB::bind_method(D_METHOD("set_ascension_wins", "wins"), &RulesCore::set_ascension_wins);
	ClassDB::bind_method(D_METHOD("replay_header", "seed"), &RulesCore::replay_header);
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
	const std::string bytes(utf8.get_data(), static_cast<std::size_t>(utf8.length()));
	const rp::CatalogLoadResult loaded = rp::load_catalog(bytes);
	if (!loaded.ok) {
		return false;
	}
	append_content(to_utf8(path.get_file()), bytes);
	catalog_ = std::move(loaded.catalog);
	catalog_loaded_ = true;
	return true;
}

bool RulesCore::load_catalog_dir(const String &cards_dir, const String &deck_path) {
	std::vector<rp::CatalogText> cards;
	if (!collect_res_json_dir(cards_dir, true, cards)) {
		return false;
	}
	std::vector<rp::CatalogText> sibling;
	const String shared_dir = cards_dir.get_base_dir().path_join("p_a");
	if (shared_dir != cards_dir) {
		if (!collect_res_json_dir(shared_dir, false, sibling)) {
			return false;
		}
	}
	Ref<FileAccess> deck_file = FileAccess::open(deck_path, FileAccess::READ);
	if (deck_file.is_null() || !deck_file->is_open()) {
		return false;
	}
	const std::string deck_bytes = to_utf8(deck_file->get_as_text());
	const rp::CatalogLoadResult loaded =
			rp::assemble_catalog(std::move(cards), std::move(sibling), deck_bytes);
	if (!loaded.ok) {
		return false;
	}
	append_content(to_utf8(deck_path.get_file()), deck_bytes);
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
	const std::string bytes(utf8.get_data(), static_cast<std::size_t>(utf8.length()));
	const rp::EncounterLoadResult loaded =
			rp::load_encounter(bytes);
	if (!loaded.ok) {
		Dictionary out;
		out["ok"] = false;
		out["error"] = String(loaded.error.c_str());
		return out;
	}
	append_content(to_utf8(path.get_file()), bytes);
	std::uint64_t seed_bits = 0;
	static_assert(sizeof(seed_bits) == sizeof(seed), "int64 and uint64 must match");
	std::memcpy(&seed_bits, &seed, sizeof(seed_bits));
	rp::EncounterDef encounter = loaded.encounter;
	apply_hub_to_encounter(encounter); // #184: no-op without an attached profile+hub
	const rp::RulesState state = rp::make_encounter(seed_bits, catalog_, encounter);
	rp::ReplayLog log;
	Dictionary snapshot = write_state(state, log);
	snapshot["replay_header"] = replay_header(seed);
	return snapshot;
}

Dictionary RulesCore::attach_run_fields(Dictionary snapshot) const {
	if (!run_loaded_) {
		return snapshot;
	}
	snapshot["fight_seed"] = String(std::to_string(rp::fight_seed(run_.run_seed, run_.fight_index)).c_str());
	if (run_.fight_index >= 0 && run_.fight_index < run_.fight_count()) {
		snapshot["encounter_id"] = String(run_.def.encounter_paths[run_.fight_index].c_str()).get_file().get_basename();
	}
	snapshot["fight_index"] = run_.fight_index;
	snapshot["fight_count"] = run_.fight_count();
	snapshot["run_finished"] = run_.finished;
	snapshot["run_won"] = run_.won;
	// #189/#194: when the replay log says the run is finished and payouts.json
	// was attached, the snapshot carries the payout so the result panel can
	// show it (the payout itself is computed from run_, never client input).
	if (run_.finished && has_payouts_) {
		const rp::Payout payout = rp::compute_run_payout(run_.won, payouts_);
		snapshot["payout_scrip"] = payout.scrip;
		snapshot["payout_seals"] = payout.seals;
	}
	return snapshot;
}

Dictionary RulesCore::load_run(const String &path, int64_t seed) {
	if (!catalog_loaded_) {
		return error_dictionary("catalog is not loaded");
	}
	Ref<FileAccess> file = FileAccess::open(path, FileAccess::READ);
	if (file.is_null() || !file->is_open()) {
		return error_dictionary("run file did not open");
	}
	const String text = file->get_as_text();
	const CharString utf8 = text.utf8();
	const std::string run_bytes(utf8.get_data(), static_cast<std::size_t>(utf8.length()));
	const rp::RunLoadResult loaded =
			rp::load_run_json(run_bytes);
	if (!loaded.ok) {
		Dictionary out;
		out["ok"] = false;
		out["error"] = String(loaded.error.c_str());
		return out;
	}
	append_content(to_utf8(path.get_file()), run_bytes);
	rp::RunSession session;
	session.def = loaded.def;
	std::uint64_t seed_bits = 0;
	static_assert(sizeof(seed_bits) == sizeof(seed), "int64 and uint64 must match");
	std::memcpy(&seed_bits, &seed, sizeof(seed_bits));
	session.run_seed = seed_bits;
	for (const std::string &rel : loaded.def.encounter_paths) {
		String encounter_path = String(rel.c_str());
		if (!encounter_path.begins_with("res://")) {
			encounter_path = String("res://") + encounter_path;
		}
		Ref<FileAccess> encounter_file = FileAccess::open(encounter_path, FileAccess::READ);
		if (encounter_file.is_null() || !encounter_file->is_open()) {
			return error_dictionary("encounter file did not open");
		}
		const String encounter_text = encounter_file->get_as_text();
		const CharString encounter_utf8 = encounter_text.utf8();
		const std::string encounter_bytes(encounter_utf8.get_data(), static_cast<std::size_t>(encounter_utf8.length()));
		const rp::EncounterLoadResult encounter = rp::load_encounter(encounter_bytes);
		if (!encounter.ok) {
			Dictionary out;
			out["ok"] = false;
			out["error"] = String(encounter.error.c_str());
			return out;
		}
		append_content(to_utf8(encounter_path), encounter_bytes);
		rp::EncounterDef encounter_def = encounter.encounter;
		apply_hub_to_encounter(encounter_def); // #184: capped power + ascension ladder
		session.encounters.push_back(std::move(encounter_def));
	}
	run_ = std::move(session);
	run_loaded_ = true;
	fight_ = rp::make_run_fight(run_, catalog_);
	fight_loaded_ = true;
	rp::ReplayLog log;
	Dictionary snapshot = attach_run_fields(write_state(fight_, log));
	snapshot["replay_header"] = replay_header(seed);
	return snapshot;
}

void RulesCore::append_content(const std::string &name, const std::string &bytes) const {
	content_material_ += name;
	content_material_.push_back('\0');
	content_material_ += bytes;
}

std::string RulesCore::content_version_hex() const {
	char hex[17];
	std::snprintf(hex, sizeof(hex), "%016llx",
			static_cast<unsigned long long>(rp::fnv1a64(content_material_)));
	return hex;
}

void RulesCore::apply_hub_to_encounter(rp::EncounterDef &encounter) const {
	// #184: the clamped percent ceiling on player HP (percent of the starting
	// loadout) and the wins-keyed ascension enemy_stat_pct on enemy HP.
	// No-op when no profile+hub was attached. All numbers are placeholders.
	if (!has_hub_ || !has_profile_) {
		return;
	}
	const int bonus_pct = rp::effective_power_bonus_pct(profile_, capped_power_);
	// #194: the Command Table dial can lower the ascension level below the
	// highest one unlocked by career wins (never raise it).
	const std::int64_t wins = ascension_wins_override_ >= 0 ? ascension_wins_override_ : profile_.wins;
	const rp::AscensionEntry *ascension = rp::ascension_entry_for_wins(wins, ascension_);
	const int enemy_pct = ascension != nullptr ? ascension->enemy_stat_pct : 100;
	const std::int64_t hp = static_cast<std::int64_t>(encounter.player_hp) +
			static_cast<std::int64_t>(encounter.player_hp) * bonus_pct / 100;
	encounter.player_hp = static_cast<int>(std::min<std::int64_t>(hp, INT_MAX));
	for (rp::EncounterEnemy &enemy : encounter.enemies) {
		enemy.hp = static_cast<int>(std::min<std::int64_t>(
				static_cast<std::int64_t>(enemy.hp) * enemy_pct / 100, INT_MAX));
	}
}

Dictionary RulesCore::apply_profile(const String &profile_json, const String &hub_dir) {
	const rp::ProfileParseResult profile = rp::parse_profile(to_utf8(profile_json));
	if (!profile.ok) {
		return error_dictionary(profile.error.c_str());
	}
	// Hub files are read through Godot FileAccess (res:// paths), then parsed
	// with the shared rules_core parsers.
	auto read_hub_file = [&](const String &name, std::string &bytes, bool required) -> const char * {
		Ref<FileAccess> file = FileAccess::open(hub_dir.path_join(name), FileAccess::READ);
		if (file.is_null() || !file->is_open()) {
			return required ? "hub file did not open" : nullptr;
		}
		bytes = to_utf8(file->get_as_text());
		append_content(to_utf8(hub_dir.path_join(name)), bytes);
		return nullptr;
	};
	std::string capped_text;
	if (const char *err = read_hub_file("capped_power.json", capped_text, true)) {
		return error_dictionary(err);
	}
	const rp::CappedPowerParseResult capped = rp::parse_capped_power(capped_text);
	if (!capped.ok) {
		return error_dictionary(capped.error.c_str());
	}
	std::string ascension_text;
	if (const char *err = read_hub_file("ascension.json", ascension_text, true)) {
		return error_dictionary(err);
	}
	const rp::AscensionParseResult ascension = rp::parse_ascension(ascension_text);
	if (!ascension.ok) {
		return error_dictionary(ascension.error.c_str());
	}
	std::string wings_text;
	if (const char *err = read_hub_file("annex_wings.json", wings_text, false)) {
		return error_dictionary(err);
	}
	if (!wings_text.empty()) {
		const rp::AnnexWingsParseResult wings = rp::parse_annex_wings(wings_text);
		if (!wings.ok) {
			return error_dictionary(wings.error.c_str());
		}
	}
	// #189: payouts.json is optional; when present the run-end payout constants
	// are available to run_payout/apply_run_payout.
	std::string payouts_text;
	if (const char *err = read_hub_file("payouts.json", payouts_text, false)) {
		return error_dictionary(err);
	}
	rp::PayoutConfig payouts;
	bool has_payouts = false;
	if (!payouts_text.empty()) {
		const rp::PayoutParseResult parsed = rp::parse_payouts(payouts_text);
		if (!parsed.ok) {
			return error_dictionary(parsed.error.c_str());
		}
		payouts = parsed.config;
		has_payouts = true;
	}

	profile_ = profile.profile;
	has_profile_ = true;
	capped_power_ = capped.config;
	ascension_ = ascension.config;
	has_hub_ = true;
	payouts_ = payouts;
	has_payouts_ = has_payouts;
	ascension_wins_override_ = -1; // #194: re-read the dial on every attach

	const int raw_pct = rp::raw_power_bonus_pct(profile_, capped_power_);
	const int bonus_pct = rp::effective_power_bonus_pct(profile_, capped_power_);
	const rp::AscensionEntry *entry = rp::ascension_entry_for_wins(profile_.wins, ascension_);
	char hash_hex[17];
	std::snprintf(hash_hex, sizeof(hash_hex), "%016llx",
			static_cast<unsigned long long>(rp::profile_snapshot_hash(profile_)));
	Dictionary out;
	out["ok"] = true;
	out["ceiling_pct"] = capped_power_.ceiling_pct;
	out["raw_power_pct"] = raw_pct;
	out["power_bonus_pct"] = bonus_pct;
	out["ascension_id"] = String(entry != nullptr ? entry->id.c_str() : "");
	out["ascension_wins"] = static_cast<int64_t>(entry != nullptr ? entry->wins : 0);
	out["difficulty_step"] = entry != nullptr ? entry->difficulty_step : 0;
	out["enemy_stat_pct"] = entry != nullptr ? entry->enemy_stat_pct : 100;
	out["snapshot_hash"] = String(hash_hex);
	out["profile_json"] = String(rp::serialize_profile(profile_).c_str());
	out["has_payouts"] = has_payouts;
	return out;
}

Dictionary RulesCore::run_payout() const {
	Dictionary out;
	if (!run_loaded_) {
		out["ok"] = false;
		out["error"] = "run is not loaded";
		return out;
	}
	if (!has_payouts_) {
		out["ok"] = false;
		out["error"] = "payouts.json was not attached";
		return out;
	}
	const rp::Payout payout = run_.finished ? rp::compute_run_payout(run_.won, payouts_)
											 : rp::Payout{};
	out["ok"] = true;
	out["finished"] = run_.finished;
	out["won"] = run_.won;
	out["scrip"] = payout.scrip;
	out["seals"] = payout.seals;
	return out;
}

Dictionary RulesCore::apply_run_payout(const String &profile_json) const {
	Dictionary out;
	if (!run_loaded_) {
		out["ok"] = false;
		out["error"] = "run is not loaded";
		return out;
	}
	if (!run_.finished) {
		out["ok"] = false;
		out["error"] = "run is not finished";
		return out;
	}
	if (!has_payouts_) {
		out["ok"] = false;
		out["error"] = "payouts.json was not attached";
		return out;
	}
	const rp::ProfileParseResult parsed = rp::parse_profile(to_utf8(profile_json));
	if (!parsed.ok) {
		out["ok"] = false;
		out["error"] = String(parsed.error.c_str());
		return out;
	}
	// #189: payout comes from the replay log state (run_), never from a client
	// report; the result is a pure function of replay + frozen profile snapshot.
	const rp::Payout payout = rp::compute_run_payout(run_.won, payouts_);
	rp::ProfileState updated = parsed.profile;
	rp::apply_payout(updated, payout);
	out["ok"] = true;
	out["finished"] = run_.finished;
	out["won"] = run_.won;
	out["scrip"] = payout.scrip;
	out["seals"] = payout.seals;
	out["profile_json"] = String(rp::serialize_profile(updated).c_str());
	return out;
}

String RulesCore::replay_header(int64_t seed) const {
	std::uint64_t seed_bits = 0;
	static_assert(sizeof(seed_bits) == sizeof(seed), "int64 and uint64 must match");
	std::memcpy(&seed_bits, &seed, sizeof(seed_bits));
	std::string line = rp::make_replay_header_line(seed_bits, rp::kVersion, content_version_hex(), profile_);
	if (!line.empty() && line.back() == '\n') {
		line.pop_back();
	}
	return String(line.c_str());
}

Dictionary RulesCore::set_ascension_wins(int64_t wins) {
	Dictionary out;
	if (!has_hub_ || !has_profile_) {
		out["ok"] = false;
		out["error"] = "profile+hub not attached";
		return out;
	}
	// #194: clamp the dial choice to the highest level unlocked by the frozen
	// profile's career wins; a negative choice means "highest unlocked".
	const std::int64_t effective = wins < 0 ? profile_.wins : std::min<std::int64_t>(wins, profile_.wins);
	ascension_wins_override_ = effective;
	const rp::AscensionEntry *entry = rp::ascension_entry_for_choice(wins, profile_.wins, ascension_);
	out["ok"] = true;
	out["wins"] = static_cast<int64_t>(effective);
	out["ascension_id"] = String(entry != nullptr ? entry->id.c_str() : "");
	out["difficulty_step"] = entry != nullptr ? entry->difficulty_step : 0;
	out["enemy_stat_pct"] = entry != nullptr ? entry->enemy_stat_pct : 100;
	return out;
}

Dictionary RulesCore::run_state() const {
	Dictionary out;
	if (!run_loaded_) {
		out["ok"] = false;
		out["error"] = "run is not loaded";
		return out;
	}
	out["fight_index"] = run_.fight_index;
	out["fight_count"] = run_.fight_count();
	out["finished"] = run_.finished;
	out["won"] = run_.won;
	return out;
}

Dictionary RulesCore::next_fight() {
	if (!run_loaded_ || !fight_loaded_) {
		return error_dictionary("run is not loaded");
	}
	const rp::NextFightResult nxt = rp::next_fight(run_, fight_, catalog_);
	if (!nxt.ok) {
		Dictionary out;
		out["ok"] = false;
		out["error"] = String(nxt.error.c_str());
		return out;
	}
	run_ = nxt.run;
	fight_ = nxt.state;
	rp::ReplayLog log;
	return attach_run_fields(write_state(fight_, log));
}

Dictionary RulesCore::step(const Dictionary &state, const Dictionary &action) {
	return evaluate_step(state, action, true);
}

Dictionary RulesCore::preview_step(const Dictionary &state, const Dictionary &action) {
	return evaluate_step(state, action, false);
}

Dictionary RulesCore::evaluate_step(const Dictionary &state, const Dictionary &action, bool commit) {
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
	if (run_loaded_ && commit) {
		fight_ = next;
		fight_loaded_ = true;
		if (rp::fight_lost(next)) {
			run_.finished = true;
			run_.won = false;
		} else if (rp::fight_won(next) && run_.fight_index + 1 >= run_.fight_count()) {
			run_.finished = true;
			run_.won = true;
		}
	}
	return attach_run_fields(write_state(next, log));
}

} // namespace godot
