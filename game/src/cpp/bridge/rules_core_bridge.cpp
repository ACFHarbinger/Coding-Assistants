#include "bridge/rules_core_bridge.hpp"

#include <godot_cpp/classes/file_access.hpp>
#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/variant/array.hpp>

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

int variant_int(const Variant &value, int fallback) {
	if (value.get_type() == Variant::INT) {
		return static_cast<int>(static_cast<std::int64_t>(value));
	}
	if (value.get_type() == Variant::FLOAT) {
		return static_cast<int>(static_cast<double>(value));
	}
	return fallback;
}

bool variant_bool(const Variant &value, bool fallback) {
	if (value.get_type() == Variant::BOOL) {
		return static_cast<bool>(value);
	}
	if (value.get_type() == Variant::INT) {
		return static_cast<std::int64_t>(value) != 0;
	}
	return fallback;
}

int dict_int(const Dictionary &dict, const char *key, int fallback) {
	if (!dict.has(key)) {
		return fallback;
	}
	return variant_int(dict[key], fallback);
}

bool dict_bool(const Dictionary &dict, const char *key, bool fallback) {
	if (!dict.has(key)) {
		return fallback;
	}
	return variant_bool(dict[key], fallback);
}

rp::CardInstance read_instance(const Variant &item, const rp::CardCatalog &catalog) {
	rp::CardInstance instance;
	if (item.get_type() == Variant::DICTIONARY) {
		const Dictionary row = item;
		instance.def = dict_int(row, "def", 0);
		const bool catalog_retain = instance.def >= 0 &&
				instance.def < static_cast<int>(catalog.cards.size()) &&
				catalog.cards[static_cast<std::size_t>(instance.def)].retain;
		instance.retain = dict_bool(row, "retain", catalog_retain);
		return instance;
	}
	instance.def = variant_int(item, 0);
	if (instance.def >= 0 && instance.def < static_cast<int>(catalog.cards.size())) {
		instance.retain = catalog.cards[static_cast<std::size_t>(instance.def)].retain;
	}
	return instance;
}

void read_pile(const Dictionary &state, const char *key, std::vector<rp::CardInstance> &pile,
		const rp::CardCatalog &catalog) {
	if (!state.has(key)) {
		return;
	}
	const Variant value = state[key];
	if (value.get_type() != Variant::ARRAY) {
		return;
	}
	const Array rows = value;
	pile.reserve(static_cast<std::size_t>(rows.size()));
	for (int i = 0; i < rows.size(); ++i) {
		pile.push_back(read_instance(rows[i], catalog));
	}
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

void read_enemies(const Dictionary &state, std::vector<rp::EnemyState> &enemies) {
	if (!state.has("enemies")) {
		return;
	}
	const Variant value = state["enemies"];
	if (value.get_type() != Variant::ARRAY) {
		return;
	}
	const Array rows = value;
	enemies.reserve(static_cast<std::size_t>(rows.size()));
	for (int i = 0; i < rows.size(); ++i) {
		if (rows[i].get_type() != Variant::DICTIONARY) {
			continue;
		}
		const Dictionary row = rows[i];
		rp::EnemyState enemy;
		enemy.hp = dict_int(row, "hp", 0);
		enemy.intent = static_cast<rp::IntentKind>(dict_int(row, "intent", 0));
		enemy.intent_amount = dict_int(row, "intent_amount", 0);
		enemy.block = dict_int(row, "block", 0);
		enemy.retained_block = dict_int(row, "retained_block", 0);
		enemy.tick = dict_int(row, "tick", 0);
		enemy.damage_mod = dict_int(row, "damage_mod", 0);
		enemies.push_back(enemy);
	}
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
	out["damage_mod"] = state.damage_mod;
	out["tick_amount"] = state.tick_amount;
	out["player_phase"] = state.player_phase;
	out["stance"] = static_cast<int>(state.stance);
	out["hand"] = write_pile(state.hand);
	out["draw_pile"] = write_pile(state.draw_pile);
	out["discard_pile"] = write_pile(state.discard_pile);
	out["enemies"] = write_enemies(state.enemies);
	out["events"] = write_events(log);
	return out;
}

} // namespace

void RulesCore::_bind_methods() {
	ClassDB::bind_method(D_METHOD("version"), &RulesCore::version);
	ClassDB::bind_method(D_METHOD("load_catalog", "path"), &RulesCore::load_catalog);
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
	return true;
}

Dictionary RulesCore::step(const Dictionary &state, const Dictionary &action) const {
	rp::RulesState rules_state;
	rules_state.catalog = catalog_;
	rules_state.turn = dict_int(state, "turn", 0);
	rules_state.combat_rng = bits_from_variant(state.get("combat_rng", 0));
	rules_state.reward_rng = bits_from_variant(state.get("reward_rng", 0));
	rules_state.energy = dict_int(state, "energy", 0);
	rules_state.block = dict_int(state, "block", 0);
	rules_state.retained_block = dict_int(state, "retained_block", 0);
	rules_state.player_hp = dict_int(state, "player_hp", 0);
	rules_state.allure = dict_int(state, "allure", 0);
	rules_state.damage_mod = dict_int(state, "damage_mod", 0);
	rules_state.tick_amount = dict_int(state, "tick_amount", 0);
	rules_state.player_phase = dict_bool(state, "player_phase", false);
	rules_state.stance = static_cast<rp::Stance>(dict_int(state, "stance", 0));
	read_pile(state, "hand", rules_state.hand, catalog_);
	read_pile(state, "draw_pile", rules_state.draw_pile, catalog_);
	read_pile(state, "discard_pile", rules_state.discard_pile, catalog_);
	read_enemies(state, rules_state.enemies);

	rp::Action rules_action;
	const String kind = action.get("kind", "none");
	if (kind == String("end_turn")) {
		rules_action.kind = rp::ActionKind::EndTurn;
	} else if (kind == String("start_turn")) {
		rules_action.kind = rp::ActionKind::StartTurn;
	} else if (kind == String("play_card")) {
		rules_action.kind = rp::ActionKind::PlayCard;
		rules_action.hand_index = dict_int(action, "hand_index", 0);
		rules_action.target_index = dict_int(action, "target_index", 0);
	}

	rp::ReplayLog log;
	log.reserve(32);
	const rp::RulesState next = rp::step(rules_state, rules_action, log);
	return write_state(next, log);
}

} // namespace godot
