#include "rules_core/encounter.hpp"
#include "rules_core/rng.hpp"
#include "rules_core/rules_state.hpp"

#include <algorithm>
#include <climits>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#ifndef RP_TEST_FIXTURES
#define RP_TEST_FIXTURES "."
#endif

namespace {

int g_failures = 0;

void check(bool condition, const char *expression, int line) {
	if (!condition) {
		std::fprintf(stderr, "FAIL rules_core_test.cpp:%d %s\n", line, expression);
		g_failures += 1;
	}
}

} // namespace

#define CHECK(condition) check((condition), #condition, __LINE__)

namespace {

std::string read_file(const char *name) {
	const std::string path = std::string(RP_TEST_FIXTURES) + "/" + name;
	std::ifstream in(path, std::ios::binary);
	CHECK(in.good());
	std::ostringstream buffer;
	buffer << in.rdbuf();
	return buffer.str();
}

std::string read_file_path(const char *path) {
	std::ifstream in(path, std::ios::binary);
	CHECK(in.good());
	std::ostringstream buffer;
	buffer << in.rdbuf();
	return buffer.str();
}

int count_kind(const rp::ReplayLog &log, rp::EventKind kind) {
	int count = 0;
	for (const rp::ReplayEvent &event : log.events) {
		if (event.kind == kind) {
			++count;
		}
	}
	return count;
}

bool has_event(const rp::ReplayLog &log, rp::EventKind kind, std::int32_t a, std::int32_t b) {
	for (const rp::ReplayEvent &event : log.events) {
		if (event.kind == kind && event.a == a && event.b == b) {
			return true;
		}
	}
	return false;
}

rp::ReplayLog run_script(std::uint64_t seed, const rp::CardCatalog &catalog,
		const std::vector<rp::Action> &actions) {
	rp::RulesState state = rp::make_state(seed, catalog);
	rp::ReplayLog log;
	log.reserve(128);
	for (const rp::Action &action : actions) {
		state = rp::step(state, action, log);
	}
	return log;
}

std::string catalog_json(const std::string &cards, const std::string &deck, int draw, int energy) {
	std::ostringstream out;
	out << "{\"draw_per_turn\":" << draw << ",\"energy_per_turn\":" << energy
		<< ",\"allure_composure_max\":3,\"allure_neutral_max\":6"
		<< ",\"cards\":" << cards << ",\"deck\":" << deck << "}";
	return out.str();
}

rp::RulesState play_card(rp::RulesState state, int hand_index, int target_index, rp::ReplayLog &log) {
	rp::Action action;
	action.kind = rp::ActionKind::PlayCard;
	action.hand_index = hand_index;
	action.target_index = target_index;
	return rp::step(state, action, log);
}

rp::CardInstance inst(int def, bool retain) {
	rp::CardInstance card;
	card.def = def;
	card.retain = retain;
	return card;
}

void test_overflow_allure_scale_rejected() {
	using namespace rp;
	const std::string cards =
			"[{\"id\":\"big\",\"cost\":0,\"effects\":[{\"type\":\"damage\",\"amount\":"
			"{\"base\":0,\"allure_scale\":" +
			std::to_string(INT_MAX) + "}}]}]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 1, 1));
	CHECK(!loaded.ok);
	CHECK(loaded.error.find("overflow") != std::string::npos);
}

void test_overflow_allure_scale_clamps() {
	using namespace rp;
	CardCatalog catalog;
	catalog.energy_per_turn = 1;
	catalog.allure_composure_max = 3;
	catalog.allure_neutral_max = 6;
	CardDef card;
	card.id = "big";
	card.cost = 0;
	Effect effect;
	effect.type = EffectType::Damage;
	effect.target = TargetMode::SingleEnemy;
	effect.amount.allure_scale = INT_MAX;
	card.effects.push_back(effect);
	catalog.cards.push_back(card);

	RulesState state = make_state(1, catalog);
	state.player_phase = true;
	state.energy = 1;
	state.allure = 4;
	state.hand.push_back(inst(0, false));
	EnemyState enemy;
	enemy.hp = 50;
	state.enemies.push_back(enemy);

	ReplayLog log;
	log.reserve(8);
	state = play_card(state, 0, 0, log);
	CHECK(state.enemies[0].hp == 0);
	CHECK(has_event(log, EventKind::DamageDealt, 0, INT_MAX));
}

void test_threshold_cascade_terminates() {
	using namespace rp;
	CardCatalog catalog;
	catalog.energy_per_turn = 1;
	catalog.allure_composure_max = 3;
	catalog.allure_neutral_max = 6;

	auto allure_card = [](const char *id, Trigger trigger, int delta, bool band_on, AllureBand band) {
		CardDef card;
		card.id = id;
		card.cost = 0;
		Effect effect;
		effect.type = EffectType::Allure;
		effect.trigger = trigger;
		effect.amount.base = delta;
		if (band_on) {
			effect.has_condition = true;
			effect.condition.has_band = true;
			effect.condition.band = band;
		}
		card.effects.push_back(effect);
		return card;
	};
	catalog.cards.push_back(allure_card("spark", Trigger::OnPlay, 4, false, AllureBand::Composure));
	catalog.cards.push_back(
			allure_card("rise", Trigger::OnThresholdCrossed, 4, true, AllureBand::Composure));
	catalog.cards.push_back(
			allure_card("fall", Trigger::OnThresholdCrossed, -4, true, AllureBand::Neutral));

	auto run = [&]() {
		RulesState state = make_state(3, catalog);
		state.player_phase = true;
		state.energy = 1;
		state.hand.push_back(inst(0, false));
		state.hand.push_back(inst(1, true));
		state.hand.push_back(inst(2, true));
		ReplayLog log;
		log.reserve(128);
		state = play_card(state, 0, 0, log);
		return std::pair<RulesState, ReplayLog>{state, log};
	};
	const auto first = run();
	const auto second = run();
	CHECK(first.first.allure == 4);
	CHECK(count_kind(first.second, EventKind::ResolutionLimited) == 1);
	CHECK(has_event(first.second, EventKind::MeterChanged, 0, 4));
	CHECK(has_event(first.second, EventKind::MeterChanged, 4, 0));
	CHECK(serialize_replay(first.second) == serialize_replay(second.second));
	CHECK(first.first.allure == second.first.allure);
}

void test_enemy_intents_apply_in_order() {
	using namespace rp;
	RulesState state = make_state(1, load_catalog(read_file("valid_cards.json")).catalog);
	state.player_phase = true;
	state.player_hp = 40;
	EnemyState attacker;
	attacker.hp = 11;
	attacker.intent = IntentKind::Attack;
	attacker.intent_amount = 6;
	EnemyState blocker;
	blocker.hp = 8;
	blocker.intent = IntentKind::Block;
	blocker.intent_amount = 5;
	EnemyState dead;
	dead.hp = 0;
	dead.intent = IntentKind::Attack;
	dead.intent_amount = 100;
	state.enemies.push_back(attacker);
	state.enemies.push_back(blocker);
	state.enemies.push_back(dead);

	ReplayLog log;
	log.reserve(16);
	state = step(state, Action{ActionKind::EndTurn}, log);
	CHECK(state.player_hp == 34);
	CHECK(state.enemies[0].hp == 11);
	CHECK(state.enemies[1].block == 5);
	CHECK(state.enemies[2].hp == 0);

	int resolved = 0;
	for (const ReplayEvent &event : log.events) {
		if (event.kind != EventKind::EnemyResolved) {
			continue;
		}
		if (resolved == 0) {
			CHECK(event.a == 0);
			CHECK(event.b == static_cast<int>(IntentKind::Attack));
			CHECK(event.c == 6);
		}
		if (resolved == 1) {
			CHECK(event.a == 1);
			CHECK(event.b == static_cast<int>(IntentKind::Block));
			CHECK(event.c == 5);
		}
		resolved += 1;
	}
	CHECK(resolved == 2);
}

bool same_encounter(const rp::RulesState &left, const rp::RulesState &right) {
	if (left.combat_rng != right.combat_rng || left.reward_rng != right.reward_rng) {
		return false;
	}
	if (left.player_hp != right.player_hp || left.turn != right.turn) {
		return false;
	}
	if (left.hand.size() != right.hand.size() || left.discard_pile.size() != right.discard_pile.size()) {
		return false;
	}
	if (left.draw_pile.size() != right.draw_pile.size() || left.enemies.size() != right.enemies.size()) {
		return false;
	}
	for (std::size_t i = 0; i < left.draw_pile.size(); ++i) {
		if (left.draw_pile[i].def != right.draw_pile[i].def ||
				left.draw_pile[i].retain != right.draw_pile[i].retain) {
			return false;
		}
	}
	for (std::size_t i = 0; i < left.enemies.size(); ++i) {
		if (left.enemies[i].hp != right.enemies[i].hp || left.enemies[i].intent != right.enemies[i].intent ||
				left.enemies[i].intent_amount != right.enemies[i].intent_amount) {
			return false;
		}
	}
	return true;
}

void test_make_encounter_is_deterministic() {
	using namespace rp;
	const CardCatalog catalog = load_catalog(read_file("valid_cards.json")).catalog;
	const EncounterLoadResult loaded = load_encounter(
			"{\"player_hp\":40,\"enemies\":[{\"hp\":20,\"intent\":\"attack\",\"intent_amount\":6}]}");
	CHECK(loaded.ok);
	const RulesState first = make_encounter(1, catalog, loaded.encounter);
	const RulesState second = make_encounter(1, catalog, loaded.encounter);
	CHECK(same_encounter(first, second));
	CHECK(first.player_hp == 40);
	CHECK(first.enemies.size() == 1);
	CHECK(first.enemies[0].hp == 20);
	CHECK(first.enemies[0].intent == IntentKind::Attack);
	CHECK(first.enemies[0].intent_amount == 6);
	CHECK(first.draw_pile.size() == catalog.starting_deck.size());
	CHECK(first.hand.empty());
	CHECK(first.discard_pile.empty());
	std::vector<int> piled;
	piled.reserve(first.draw_pile.size());
	for (const CardInstance &card : first.draw_pile) {
		piled.push_back(card.def);
	}
	std::vector<int> deck = catalog.starting_deck;
	std::sort(piled.begin(), piled.end());
	std::sort(deck.begin(), deck.end());
	CHECK(piled == deck);
	const RulesState other = make_encounter(2, catalog, loaded.encounter);
	CHECK(other.combat_rng != first.combat_rng);

	const std::string sample = read_file_path(RP_SAMPLE_ENCOUNTER);
	const EncounterLoadResult from_file = load_encounter(sample);
	CHECK(from_file.ok);
	CHECK(from_file.encounter.player_hp == 40);
	CHECK(from_file.encounter.enemies.size() == 1);
	CHECK(from_file.encounter.enemies[0].intent == IntentKind::Attack);

	CHECK(!load_encounter("{").ok);
	CHECK(!load_encounter("{\"player_hp\":40}").ok);
	CHECK(!load_encounter("{\"player_hp\":-1,\"enemies\":[{\"hp\":1,\"intent\":\"none\"}]}").ok);
	CHECK(!load_encounter("{\"player_hp\":10,\"enemies\":[]}").ok);
	CHECK(!load_encounter(
				   "{\"player_hp\":10,\"enemies\":[{\"hp\":1,\"intent\":\"bite\"}]}")
					.ok);
}

void test_enemy_block_lasts_until_enemy_turn() {
	using namespace rp;
	const std::string cards =
			"["
			"{\"id\":\"hit\",\"cost\":0,\"effects\":[{\"type\":\"damage\",\"target\":\"single_enemy\","
			"\"amount\":3}]},"
			"{\"id\":\"guard\",\"cost\":0,\"retain\":true,\"effects\":[{\"type\":\"block\","
			"\"target\":\"single_enemy\",\"amount\":5}]}"
			"]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 3));
	CHECK(loaded.ok);
	RulesState state = make_state(1, loaded.catalog);
	state.player_phase = true;
	state.energy = 3;
	state.block = 4;
	state.hand.push_back(inst(0, false));
	EnemyState enemy;
	enemy.hp = 20;
	enemy.block = 5;
	enemy.intent = IntentKind::None;
	state.enemies.push_back(enemy);
	ReplayLog log;
	log.reserve(32);

	CHECK(state.enemies[0].block == 5);
	state = play_card(state, 0, 0, log);
	CHECK(state.enemies[0].hp == 20);
	CHECK(state.enemies[0].block == 2);

	state = step(state, Action{ActionKind::EndTurn}, log);
	CHECK(state.enemies[0].block == 0);
	CHECK(state.enemies[0].retained_block == 0);

	state.player_phase = true;
	state.enemies[0].intent = IntentKind::Block;
	state.enemies[0].intent_amount = 5;
	state = step(state, Action{ActionKind::EndTurn}, log);
	CHECK(state.enemies[0].block == 5);

	state = step(state, Action{ActionKind::StartTurn}, log);
	CHECK(state.block == 0);
	CHECK(state.enemies[0].block == 5);
	state.energy = 3;
	state.hand.push_back(inst(0, false));
	state = play_card(state, 0, 0, log);
	CHECK(state.enemies[0].hp == 20);
	CHECK(state.enemies[0].block == 2);

	state.enemies[0].intent = IntentKind::None;
	state = step(state, Action{ActionKind::EndTurn}, log);
	CHECK(state.enemies[0].block == 0);

	RulesState retained = make_state(1, loaded.catalog);
	retained.player_phase = true;
	retained.energy = 3;
	retained.hand.push_back(inst(1, true));
	EnemyState guarded;
	guarded.hp = 20;
	retained.enemies.push_back(guarded);
	ReplayLog retain_log;
	retain_log.reserve(16);
	retained = play_card(retained, 0, 0, retain_log);
	CHECK(retained.enemies[0].block == 0);
	CHECK(retained.enemies[0].retained_block == 5);
	retained = step(retained, Action{ActionKind::EndTurn}, retain_log);
	CHECK(retained.enemies[0].block == 0);
	CHECK(retained.enemies[0].retained_block == 5);
	retained = step(retained, Action{ActionKind::StartTurn}, retain_log);
	CHECK(retained.enemies[0].retained_block == 5);
}

void test_block_expires_by_default() {
	using namespace rp;
	const CardCatalog catalog = load_catalog(read_file("valid_cards.json")).catalog;
	RulesState state = make_state(1, catalog);
	state.player_phase = true;
	state.energy = 3;
	state.hand.push_back(inst(find_card_index(catalog, "block"), false));
	ReplayLog log;
	log.reserve(32);
	state = play_card(state, 0, 0, log);
	CHECK(state.block == 5);
	CHECK(state.retained_block == 0);
	state = step(state, Action{ActionKind::EndTurn}, log);
	state = step(state, Action{ActionKind::StartTurn}, log);
	CHECK(state.block == 0);
	CHECK(state.retained_block == 0);
}

void test_catalog_retain_keeps_block() {
	using namespace rp;
	const std::string cards =
			"[{\"id\":\"guard\",\"cost\":0,\"retain\":true,\"effects\":[{\"type\":\"block\","
			"\"amount\":5}]}]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[\"guard\"]", 1, 1));
	CHECK(loaded.ok);
	RulesState state = make_state(1, loaded.catalog);
	ReplayLog log;
	log.reserve(32);
	state = step(state, Action{ActionKind::StartTurn}, log);
	CHECK(state.hand.size() == 1);
	CHECK(state.hand[0].retain);
	state = play_card(state, 0, 0, log);
	CHECK(state.block == 0);
	CHECK(state.retained_block == 5);
	state = step(state, Action{ActionKind::EndTurn}, log);
	state = step(state, Action{ActionKind::StartTurn}, log);
	CHECK(state.block == 0);
	CHECK(state.retained_block == 5);
}

void test_instance_retain_keeps_block() {
	using namespace rp;
	const CardCatalog catalog = load_catalog(read_file("valid_cards.json")).catalog;
	RulesState state = make_state(1, catalog);
	state.player_phase = true;
	state.energy = 3;
	state.hand.push_back(inst(find_card_index(catalog, "block"), true));
	ReplayLog log;
	log.reserve(32);
	state = play_card(state, 0, 0, log);
	CHECK(state.block == 0);
	CHECK(state.retained_block == 5);
	state = step(state, Action{ActionKind::EndTurn}, log);
	state = step(state, Action{ActionKind::StartTurn}, log);
	CHECK(state.block == 0);
	CHECK(state.retained_block == 5);
}

void test_retained_hand() {
	using namespace rp;
	const CardCatalog catalog = load_catalog(read_file("valid_cards.json")).catalog;
	RulesState state = make_state(1, catalog);
	state.player_phase = true;
	const int cantrip = find_card_index(catalog, "cantrip");
	const int retained = find_card_index(catalog, "retain_cantrip");
	state.hand.push_back(inst(cantrip, false));
	state.hand.push_back(inst(retained, true));
	state.hand.push_back(inst(cantrip, true));
	ReplayLog log;
	log.reserve(16);
	state = step(state, Action{ActionKind::EndTurn}, log);
	CHECK(state.hand.size() == 2);
	CHECK(state.hand[0].def == retained);
	CHECK(state.hand[0].retain);
	CHECK(state.hand[1].def == cantrip);
	CHECK(state.hand[1].retain);
	CHECK(count_kind(log, EventKind::CardDiscarded) == 1);
}

void test_tick_damages_enemy() {
	using namespace rp;
	const std::string cards =
			"[{\"id\":\"bleed\",\"cost\":0,\"effects\":[{\"type\":\"status_tick\","
			"\"target\":\"single_enemy\",\"amount\":3}]}]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 1));
	CHECK(loaded.ok);
	RulesState state = make_state(1, loaded.catalog);
	state.player_phase = true;
	state.energy = 1;
	state.hand.push_back(inst(0, false));
	EnemyState enemy;
	enemy.hp = 20;
	state.enemies.push_back(enemy);
	ReplayLog log;
	log.reserve(32);
	state = play_card(state, 0, 0, log);
	CHECK(state.enemies[0].tick == 3);
	CHECK(state.enemies[0].hp == 20);
	CHECK(has_event(log, EventKind::StatusApplied, 1, 3));
	state = step(state, Action{ActionKind::EndTurn}, log);
	CHECK(state.enemies[0].hp == 20);
	state = step(state, Action{ActionKind::StartTurn}, log);
	CHECK(state.enemies[0].hp == 17);
	CHECK(has_event(log, EventKind::TickFired, 0, 3));
}

void test_targeting_self_enemy_and_empty_or() {
	using namespace rp;
	const std::string cards =
			"["
			"{\"id\":\"hit\",\"cost\":0,\"effects\":[{\"type\":\"damage\",\"target\":\"single_enemy\","
			"\"amount\":4}]},"
			"{\"id\":\"bite\",\"cost\":0,\"effects\":[{\"type\":\"damage\",\"target\":\"self\","
			"\"amount\":3}]},"
			"{\"id\":\"ward\",\"cost\":0,\"effects\":[{\"type\":\"block\",\"target\":\"self\","
			"\"amount\":2}]},"
			"{\"id\":\"shove\",\"cost\":0,\"effects\":[{\"type\":\"block\",\"target\":\"single_enemy\","
			"\"amount\":2}]},"
			"{\"id\":\"mark\",\"cost\":0,\"effects\":[{\"type\":\"status_damage_mod\","
			"\"target\":\"single_enemy\",\"amount\":2}]},"
			"{\"id\":\"focus\",\"cost\":0,\"effects\":[{\"type\":\"status_damage_mod\","
			"\"target\":\"self\",\"amount\":1}]},"
			"{\"id\":\"empty_or\",\"cost\":0,\"effects\":[{\"type\":\"damage\",\"target\":\"single_enemy\","
			"\"amount\":8,\"condition\":{\"any\":[]}}]}"
			"]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 3));
	CHECK(loaded.ok);
	RulesState state = make_state(1, loaded.catalog);
	state.player_phase = true;
	state.energy = 3;
	state.player_hp = 40;
	EnemyState left;
	left.hp = 30;
	EnemyState right;
	right.hp = 30;
	state.enemies.push_back(left);
	state.enemies.push_back(right);
	for (int i = 0; i < 7; ++i) {
		state.hand.push_back(inst(i, false));
	}
	ReplayLog log;
	log.reserve(32);
	state = play_card(state, 0, 1, log);
	CHECK(state.enemies[0].hp == 30);
	CHECK(state.enemies[1].hp == 26);
	state = play_card(state, 0, 5, log);
	CHECK(state.player_hp == 37);
	CHECK(state.enemies[0].hp == 30);
	CHECK(state.enemies[1].hp == 26);
	state = play_card(state, 0, 0, log);
	CHECK(state.block == 2);
	state = play_card(state, 0, 1, log);
	CHECK(state.block == 2);
	CHECK(state.enemies[1].block == 2);
	CHECK(state.enemies[0].block == 0);
	state = play_card(state, 0, 0, log);
	CHECK(state.enemies[0].damage_mod == 2);
	CHECK(state.damage_mod == 0);
	state = play_card(state, 0, 0, log);
	CHECK(state.damage_mod == 1);
	CHECK(state.enemies[0].damage_mod == 2);
	const int hp_before = state.enemies[0].hp;
	const int energy_before = state.energy;
	state = play_card(state, 0, 0, log);
	CHECK(state.enemies[0].hp == hp_before);
	CHECK(state.energy == energy_before);
	CHECK(count_kind(log, EventKind::CardPlayed) == 7);
}

void test_invalid_target_rejects_before_spend() {
	using namespace rp;
	const CardCatalog catalog = load_catalog(read_file("valid_cards.json")).catalog;
	RulesState state = make_state(1, catalog);
	state.player_phase = true;
	state.energy = 3;
	state.player_hp = 20;
	state.hand.push_back(inst(find_card_index(catalog, "strike"), false));
	EnemyState enemy;
	enemy.hp = 10;
	state.enemies.push_back(enemy);
	const std::uint64_t rng_before = state.combat_rng;
	ReplayLog log;
	log.reserve(8);
	const RulesState next = play_card(state, 0, 5, log);
	CHECK(next.energy == 3);
	CHECK(next.hand.size() == 1);
	CHECK(next.hand[0].def == state.hand[0].def);
	CHECK(next.enemies[0].hp == 10);
	CHECK(next.player_hp == 20);
	CHECK(next.combat_rng == rng_before);
	CHECK(count_kind(log, EventKind::ActionRejected) == 1);
	CHECK(has_event(log, EventKind::ActionRejected, 0, 5));
	CHECK(count_kind(log, EventKind::EnergySpent) == 0);
	CHECK(count_kind(log, EventKind::CardPlayed) == 0);
}

void test_cost_int_min_rejected_at_load() {
	using namespace rp;
	const std::string cards = "[{\"id\":\"void\",\"cost\":" + std::to_string(INT_MIN) +
			",\"effects\":[]}]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 1, 1));
	CHECK(!loaded.ok);
	CHECK(loaded.error.find("card.cost") != std::string::npos);
}

void test_draw_per_turn_int_max_rejected_at_load() {
	using namespace rp;
	const CatalogLoadResult loaded = load_catalog(catalog_json("[]", "[]", INT_MAX, 1));
	CHECK(!loaded.ok);
	CHECK(loaded.error.find("draw_per_turn") != std::string::npos);
}

void test_flip_then_enemy_target_rejected_before_spend() {
	using namespace rp;
	const std::string cards =
			"[{\"id\":\"lash\",\"cost\":1,\"effects\":["
			"{\"type\":\"flip_stance\"},"
			"{\"type\":\"damage\",\"target\":\"single_enemy\",\"amount\":4,"
			"\"condition\":{\"stance\":\"abandon\"}}]}]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 3));
	CHECK(loaded.ok);

	RulesState state = make_state(1, loaded.catalog);
	state.player_phase = true;
	state.energy = 3;
	state.stance = Stance::Composure;
	state.hand.push_back(inst(0, false));
	EnemyState enemy;
	enemy.hp = 10;
	state.enemies.push_back(enemy);

	ReplayLog log;
	log.reserve(8);
	const RulesState next = play_card(state, 0, 5, log);
	CHECK(count_kind(log, EventKind::ActionRejected) == 1);
	CHECK(has_event(log, EventKind::ActionRejected, 0, 5));
	CHECK(next.energy == state.energy);
	CHECK(next.hand.size() == 1);
	CHECK(next.hand[0].def == state.hand[0].def);
	CHECK(next.stance == Stance::Composure);
	CHECK(next.enemies[0].hp == 10);
	CHECK(count_kind(log, EventKind::EnergySpent) == 0);
	CHECK(count_kind(log, EventKind::CardPlayed) == 0);
	CHECK(count_kind(log, EventKind::StanceFlipped) == 0);

	ReplayLog played;
	played.reserve(8);
	const RulesState hit = play_card(state, 0, 0, played);
	CHECK(hit.energy == 2);
	CHECK(hit.hand.empty());
	CHECK(hit.stance == Stance::Abandon);
	CHECK(hit.enemies[0].hp == 6);
	CHECK(count_kind(played, EventKind::ActionRejected) == 0);
}

void test_malformed_json() {
	using namespace rp;
	const CatalogLoadResult truncated = load_catalog(read_file("malformed_cards.json"));
	CHECK(!truncated.ok);
	CHECK(!truncated.error.empty());

	const CatalogLoadResult trailing = load_catalog("{\"draw_per_turn\": 1,}");
	CHECK(!trailing.ok);
	CHECK(!trailing.error.empty());

	const CatalogLoadResult escaped = load_catalog("{\"id\": \"bad\\q\"}");
	CHECK(!escaped.ok);
	CHECK(!escaped.error.empty());

	const CatalogLoadResult invalid = load_catalog(read_file("invalid_cards.json"));
	CHECK(!invalid.ok);
	CHECK(invalid.error.find("explode") != std::string::npos);
}

void test_turn_int_max_end_turn_unchanged() {
	using namespace rp;
	RulesState state = make_state(1);
	state.turn = INT_MAX;
	state.player_phase = true;
	state.energy = 2;
	state.block = 4;
	const std::uint64_t rng_before = state.combat_rng;
	ReplayLog log;
	log.reserve(4);
	const RulesState next = step(state, Action{ActionKind::EndTurn}, log);
	CHECK(next.turn == INT_MAX);
	CHECK(next.player_phase);
	CHECK(next.energy == 2);
	CHECK(next.block == 4);
	CHECK(next.combat_rng == rng_before);
	CHECK(count_kind(log, EventKind::StateRejected) == 1);
	CHECK(has_event(log, EventKind::StateRejected, kRejectTurn, 0));
	CHECK(count_kind(log, EventKind::TurnEnded) == 0);
	CHECK(count_kind(log, EventKind::CardDiscarded) == 0);
}

void test_allure_int_min_rejected_before_step() {
	using namespace rp;
	RulesState state = make_state(1);
	state.allure = INT_MIN;
	state.turn = 4;
	state.energy = 3;
	state.player_phase = true;
	const std::uint64_t rng_before = state.combat_rng;
	ReplayLog log;
	log.reserve(4);
	const RulesState next = step(state, Action{ActionKind::EndTurn}, log);
	CHECK(next.allure == INT_MIN);
	CHECK(next.turn == 4);
	CHECK(next.energy == 3);
	CHECK(next.player_phase);
	CHECK(next.combat_rng == rng_before);
	CHECK(count_kind(log, EventKind::StateRejected) == 1);
	CHECK(has_event(log, EventKind::StateRejected, kRejectAllure, 0));
	CHECK(count_kind(log, EventKind::TurnEnded) == 0);
	CHECK(count_kind(log, EventKind::MeterChanged) == 0);
}

void test_negative_block_rejected_before_step() {
	using namespace rp;
	RulesState state = make_state(1);
	state.block = -1;
	state.turn = 2;
	state.energy = 3;
	EnemyState enemy;
	enemy.hp = 8;
	enemy.block = 1;
	state.enemies.push_back(enemy);
	const std::uint64_t rng_before = state.combat_rng;
	ReplayLog log;
	log.reserve(4);
	const RulesState next = step(state, Action{ActionKind::EndTurn}, log);
	CHECK(next.block == -1);
	CHECK(next.turn == 2);
	CHECK(next.energy == 3);
	CHECK(next.enemies.size() == 1);
	CHECK(next.enemies[0].hp == 8);
	CHECK(next.enemies[0].block == 1);
	CHECK(next.combat_rng == rng_before);
	CHECK(count_kind(log, EventKind::StateRejected) == 1);
	CHECK(has_event(log, EventKind::StateRejected, kRejectPool, 0));
	CHECK(count_kind(log, EventKind::TurnEnded) == 0);
	CHECK(count_kind(log, EventKind::BlockGained) == 0);
}

void test_allure_then_damage_invalid_target_rejected() {
	using namespace rp;
	const std::string cards =
			"[{\"id\":\"rise_hit\",\"cost\":1,\"effects\":["
			"{\"type\":\"allure\",\"amount\":4},"
			"{\"type\":\"damage\",\"target\":\"single_enemy\",\"amount\":3,"
			"\"condition\":{\"allure_min\":4}}]}]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 3));
	CHECK(loaded.ok);

	RulesState state = make_state(1, loaded.catalog);
	state.player_phase = true;
	state.energy = 3;
	state.allure = 0;
	state.hand.push_back(inst(0, false));
	EnemyState enemy;
	enemy.hp = 10;
	state.enemies.push_back(enemy);
	const std::uint64_t rng_before = state.combat_rng;

	ReplayLog log;
	log.reserve(8);
	const RulesState next = play_card(state, 0, 5, log);
	CHECK(count_kind(log, EventKind::ActionRejected) == 1);
	CHECK(has_event(log, EventKind::ActionRejected, 0, 5));
	CHECK(next.energy == 3);
	CHECK(next.hand.size() == 1);
	CHECK(next.hand[0].def == state.hand[0].def);
	CHECK(next.allure == 0);
	CHECK(next.enemies[0].hp == 10);
	CHECK(next.combat_rng == rng_before);
	CHECK(count_kind(log, EventKind::EnergySpent) == 0);
	CHECK(count_kind(log, EventKind::CardPlayed) == 0);
	CHECK(count_kind(log, EventKind::MeterChanged) == 0);
	CHECK(count_kind(log, EventKind::DamageDealt) == 0);

	ReplayLog played;
	played.reserve(8);
	const RulesState hit = play_card(state, 0, 0, played);
	CHECK(hit.energy == 2);
	CHECK(hit.hand.empty());
	CHECK(hit.allure == 4);
	CHECK(hit.enemies[0].hp == 7);
	CHECK(count_kind(played, EventKind::ActionRejected) == 0);
	CHECK(hit.combat_rng == rng_before);
}

void test_stance_passive_non_object_rejected() {
	using namespace rp;
	const char *json =
			"{\"draw_per_turn\":1,\"energy_per_turn\":1,\"allure_composure_max\":3,"
			"\"allure_neutral_max\":6,\"stance_passives\":{\"composure\":7},\"cards\":[]}";
	const CatalogLoadResult loaded = load_catalog(json);
	CHECK(!loaded.ok);
	CHECK(loaded.error.find("stance_passives") != std::string::npos);
}

void test_energy_per_turn_negative_rejected() {
	using namespace rp;
	const CatalogLoadResult loaded = load_catalog(catalog_json("[]", "[]", 1, -1));
	CHECK(!loaded.ok);
	CHECK(loaded.error.find("energy_per_turn") != std::string::npos);
}

void test_allure_bands_unordered_rejected() {
	using namespace rp;
	const char *json =
			"{\"draw_per_turn\":1,\"energy_per_turn\":1,\"allure_composure_max\":7,"
			"\"allure_neutral_max\":3,\"cards\":[]}";
	const CatalogLoadResult loaded = load_catalog(json);
	CHECK(!loaded.ok);
	CHECK(loaded.error.find("allure bands") != std::string::npos);
}

void test_energy_resets_exactly_after_spend() {
	using namespace rp;
	const std::string cards = "[{\"id\":\"spend\",\"cost\":2,\"effects\":[]}]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 3));
	CHECK(loaded.ok);
	RulesState state = make_state(1, loaded.catalog);
	ReplayLog log;
	log.reserve(8);
	state = step(state, Action{ActionKind::StartTurn}, log);
	CHECK(state.energy == 3);
	state.hand.push_back(inst(0, false));
	state = play_card(state, 0, 0, log);
	CHECK(state.energy == 1);
	state = step(state, Action{ActionKind::EndTurn}, log);
	state = step(state, Action{ActionKind::StartTurn}, log);
	CHECK(state.energy == 3);
}

void test_threshold_cascade_invalid_target_rejected() {
	using namespace rp;
	const std::string cards =
			"["
			"{\"id\":\"surge\",\"cost\":1,\"effects\":["
			"{\"type\":\"allure\",\"amount\":4},"
			"{\"type\":\"damage\",\"target\":\"single_enemy\",\"amount\":3,"
			"\"condition\":{\"stance\":\"abandon\"}}]},"
			"{\"id\":\"slip\",\"cost\":0,\"effects\":["
			"{\"type\":\"flip_stance\",\"trigger\":\"on_threshold_crossed\"}]}"
			"]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 3));
	CHECK(loaded.ok);

	RulesState state = make_state(1, loaded.catalog);
	state.player_phase = true;
	state.energy = 3;
	state.stance = Stance::Composure;
	state.allure = 0;
	state.hand.push_back(inst(0, false));
	state.hand.push_back(inst(1, false));
	EnemyState enemy;
	enemy.hp = 10;
	state.enemies.push_back(enemy);
	const std::uint64_t rng_before = state.combat_rng;

	ReplayLog log;
	log.reserve(16);
	const RulesState next = play_card(state, 0, 5, log);
	CHECK(count_kind(log, EventKind::ActionRejected) == 1);
	CHECK(has_event(log, EventKind::ActionRejected, 0, 5));
	CHECK(next.energy == 3);
	CHECK(next.hand.size() == 2);
	CHECK(next.hand[0].def == 0);
	CHECK(next.hand[1].def == 1);
	CHECK(next.stance == Stance::Composure);
	CHECK(next.allure == 0);
	CHECK(next.enemies[0].hp == 10);
	CHECK(next.combat_rng == rng_before);
	CHECK(count_kind(log, EventKind::EnergySpent) == 0);
	CHECK(count_kind(log, EventKind::CardPlayed) == 0);
	CHECK(count_kind(log, EventKind::MeterChanged) == 0);
	CHECK(count_kind(log, EventKind::StanceFlipped) == 0);
	CHECK(count_kind(log, EventKind::DamageDealt) == 0);

	ReplayLog played;
	played.reserve(16);
	const RulesState hit = play_card(state, 0, 0, played);
	CHECK(count_kind(played, EventKind::ActionRejected) == 0);
	CHECK(hit.energy == 2);
	CHECK(hit.hand.size() == 1);
	CHECK(hit.hand[0].def == 1);
	CHECK(hit.stance == Stance::Abandon);
	CHECK(hit.allure == 4);
	CHECK(hit.enemies[0].hp == 7);
	CHECK(hit.combat_rng == rng_before);
}

void test_dead_enemy_target_rejected() {
	using namespace rp;
	const std::string cards =
			"["
			"{\"id\":\"hit\",\"cost\":1,\"effects\":[{\"type\":\"damage\",\"target\":\"single_enemy\","
			"\"amount\":4}]},"
			"{\"id\":\"shove\",\"cost\":1,\"effects\":[{\"type\":\"block\",\"target\":\"single_enemy\","
			"\"amount\":2}]},"
			"{\"id\":\"mark\",\"cost\":1,\"effects\":[{\"type\":\"status_damage_mod\","
			"\"target\":\"single_enemy\",\"amount\":2}]},"
			"{\"id\":\"bleed\",\"cost\":1,\"effects\":[{\"type\":\"status_tick\","
			"\"target\":\"single_enemy\",\"amount\":3}]},"
			"{\"id\":\"lash\",\"cost\":1,\"effects\":[{\"type\":\"damage\",\"target\":\"single_enemy\","
			"\"amount\":4,\"condition\":{\"stance\":\"abandon\"}}]}"
			"]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 3));
	CHECK(loaded.ok);

	auto rejected = [&](int def, Stance stance) {
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 3;
		state.stance = stance;
		state.hand.push_back(inst(def, false));
		EnemyState enemy;
		enemy.hp = 0;
		enemy.block = 1;
		state.enemies.push_back(enemy);
		const std::uint64_t rng_before = state.combat_rng;
		ReplayLog log;
		log.reserve(8);
		const RulesState next = play_card(state, 0, 0, log);
		CHECK(count_kind(log, EventKind::ActionRejected) == 1);
		CHECK(has_event(log, EventKind::ActionRejected, 0, 0));
		CHECK(next.energy == 3);
		CHECK(next.hand.size() == 1);
		CHECK(next.hand[0].def == def);
		CHECK(next.enemies[0].hp == 0);
		CHECK(next.enemies[0].block == 1);
		CHECK(next.enemies[0].damage_mod == 0);
		CHECK(next.enemies[0].tick == 0);
		CHECK(next.combat_rng == rng_before);
		CHECK(count_kind(log, EventKind::EnergySpent) == 0);
		CHECK(count_kind(log, EventKind::CardPlayed) == 0);
	};
	rejected(0, Stance::Composure);
	rejected(1, Stance::Composure);
	rejected(2, Stance::Composure);
	rejected(3, Stance::Composure);
	rejected(4, Stance::Abandon);

	RulesState state = make_state(1, loaded.catalog);
	state.player_phase = true;
	state.energy = 3;
	state.stance = Stance::Composure;
	state.hand.push_back(inst(4, false));
	EnemyState enemy;
	enemy.hp = 0;
	state.enemies.push_back(enemy);
	ReplayLog skipped;
	skipped.reserve(8);
	state = play_card(state, 0, 0, skipped);
	CHECK(count_kind(skipped, EventKind::ActionRejected) == 0);
	CHECK(state.energy == 2);
	CHECK(state.hand.empty());
	CHECK(state.enemies[0].hp == 0);
	CHECK(count_kind(skipped, EventKind::DamageDealt) == 0);
}

void test_threshold_cascade_keeps_selected_target() {
	using namespace rp;
	const std::string cards =
			"["
			"{\"id\":\"lure\",\"cost\":1,\"effects\":[{\"type\":\"allure\",\"amount\":4}]},"
			"{\"id\":\"sting\",\"cost\":0,\"effects\":[{\"type\":\"damage\","
			"\"target\":\"single_enemy\",\"amount\":4,\"trigger\":\"on_threshold_crossed\"}]}"
			"]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 3));
	CHECK(loaded.ok);

	auto play = [&](int front_hp) {
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 3;
		state.allure = 0;
		state.hand.push_back(inst(0, false));
		state.hand.push_back(inst(1, false));
		EnemyState front;
		front.hp = front_hp;
		EnemyState selected;
		selected.hp = 10;
		state.enemies.push_back(front);
		state.enemies.push_back(selected);
		ReplayLog log;
		log.reserve(16);
		const RulesState next = play_card(state, 0, 1, log);
		return std::pair<RulesState, ReplayLog>{next, log};
	};

	const auto dead_front = play(0);
	CHECK(count_kind(dead_front.second, EventKind::ActionRejected) == 0);
	CHECK(count_kind(dead_front.second, EventKind::DamageDealt) == 1);
	CHECK(has_event(dead_front.second, EventKind::DamageDealt, 1, 4));
	CHECK(dead_front.first.energy == 2);
	CHECK(dead_front.first.hand.size() == 1);
	CHECK(dead_front.first.hand[0].def == 1);
	CHECK(dead_front.first.allure == 4);
	CHECK(dead_front.first.enemies[0].hp == 0);
	CHECK(dead_front.first.enemies[1].hp == 6);

	const auto both_alive = play(10);
	CHECK(count_kind(both_alive.second, EventKind::ActionRejected) == 0);
	CHECK(count_kind(both_alive.second, EventKind::DamageDealt) == 1);
	CHECK(has_event(both_alive.second, EventKind::DamageDealt, 1, 4));
	CHECK(both_alive.first.enemies[0].hp == 10);
	CHECK(both_alive.first.enemies[1].hp == 6);
	CHECK(both_alive.first.energy == 2);
}

void test_lethal_followup_fizzles() {
	using namespace rp;
	const std::string cards =
			"[{\"id\":\"double\",\"cost\":1,\"effects\":["
			"{\"type\":\"damage\",\"target\":\"single_enemy\",\"amount\":3},"
			"{\"type\":\"damage\",\"target\":\"single_enemy\",\"amount\":3}]}]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 3));
	CHECK(loaded.ok);

	RulesState state = make_state(1, loaded.catalog);
	state.player_phase = true;
	state.energy = 3;
	state.hand.push_back(inst(0, false));
	EnemyState enemy;
	enemy.hp = 3;
	state.enemies.push_back(enemy);

	ReplayLog log;
	log.reserve(8);
	state = play_card(state, 0, 0, log);
	CHECK(count_kind(log, EventKind::ActionRejected) == 0);
	CHECK(count_kind(log, EventKind::EnergySpent) == 1);
	CHECK(count_kind(log, EventKind::CardPlayed) == 1);
	CHECK(count_kind(log, EventKind::DamageDealt) == 1);
	CHECK(has_event(log, EventKind::DamageDealt, 0, 3));
	CHECK(count_kind(log, EventKind::TargetDefeated) == 1);
	CHECK(has_event(log, EventKind::TargetDefeated, 0, 0));
	CHECK(state.energy == 2);
	CHECK(state.hand.empty());
	CHECK(state.discard_pile.size() == 1);
	CHECK(state.discard_pile[0].def == 0);
	CHECK(state.enemies[0].hp == 0);

	bool damage_before_fizzle = false;
	bool saw_damage = false;
	for (const ReplayEvent &event : log.events) {
		if (event.kind == EventKind::DamageDealt) {
			saw_damage = true;
		}
		if (event.kind == EventKind::TargetDefeated) {
			damage_before_fizzle = saw_damage;
		}
	}
	CHECK(damage_before_fizzle);
}

void test_play_draw_consumes_rng_once() {
	using namespace rp;
	const std::string cards =
			"[{\"id\":\"skim\",\"cost\":0,\"effects\":[{\"type\":\"draw\",\"amount\":1}]}]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 1));
	CHECK(loaded.ok);
	RulesState state = make_state(11, loaded.catalog);
	state.player_phase = true;
	state.energy = 1;
	state.hand.push_back(inst(0, false));
	state.discard_pile.push_back(inst(0, false));
	state.discard_pile.push_back(inst(0, false));
	const std::uint64_t rng_before = state.combat_rng;
	SplitMix64 once(rng_before);
	(void)once.next();
	ReplayLog log;
	log.reserve(8);
	state = play_card(state, 0, 0, log);
	CHECK(state.combat_rng == once.state());
	CHECK(state.hand.size() == 1);
	CHECK(count_kind(log, EventKind::CardDrawn) == 1);
	CHECK(count_kind(log, EventKind::ActionRejected) == 0);
}

void test_stance_flip_through_card() {
	using namespace rp;
	const CardCatalog catalog = load_catalog(read_file("valid_cards.json")).catalog;
	RulesState state = make_state(1, catalog);
	state.player_phase = true;
	state.energy = 1;
	state.hand.push_back(inst(find_card_index(catalog, "flip"), false));
	ReplayLog log;
	log.reserve(8);
	state = play_card(state, 0, 0, log);
	CHECK(state.stance == Stance::Abandon);
	CHECK(has_event(log, EventKind::StanceFlipped, static_cast<int>(Stance::Composure),
			static_cast<int>(Stance::Abandon)));
}

} // namespace

rp::RulesState prototype_state(const std::string &effects, int energy) {
	using namespace rp;
	const std::string cards = "[{\"id\":\"c\",\"cost\":0,\"effects\":" + effects + "}]";
	const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[\"c\"]", 0, energy));
	CHECK(loaded.ok);
	RulesState state = make_state(1, loaded.catalog);
	state.player_phase = true;
	state.energy = energy;
	state.player_hp = 10;
	state.player_hp_max = 40;
	state.hand.push_back(inst(0, false));
	return state;
}

void end_player_turn(rp::RulesState &state, rp::ReplayLog &log) {
	state = rp::step(state, rp::Action{rp::ActionKind::EndTurn}, log);
	state = rp::step(state, rp::Action{rp::ActionKind::StartTurn}, log);
}

void test_prototype_grammar() {
	using namespace rp;
	{
		RulesState state = prototype_state("[{\"type\":\"heal\",\"amount\":100}]", 1);
		ReplayLog log;
		log.reserve(8);
		state = play_card(state, 0, 0, log);
		CHECK(state.player_hp == 40);
		CHECK(has_event(log, EventKind::Healed, 30, 40));
		state.hand.push_back(inst(0, false));
		state.energy = 1;
		state = play_card(state, 0, 0, log);
		CHECK(state.player_hp == 40);
		CHECK(has_event(log, EventKind::Healed, 0, 40));
	}
	{
		RulesState state = prototype_state("[{\"type\":\"discard\",\"amount\":1}]", 1);
		state.hand.push_back(inst(0, false));
		state.hand.push_back(inst(0, false));
		ReplayLog log;
		log.reserve(8);
		state = play_card(state, 0, 0, log);
		CHECK(state.hand.size() == 1);
		CHECK(state.discard_pile.size() == 2);
		CHECK(count_kind(log, EventKind::CardDiscarded) == 1);
	}
	{
		RulesState state = prototype_state("[{\"type\":\"exhaust\"}]", 1);
		ReplayLog log;
		log.reserve(8);
		state = play_card(state, 0, 0, log);
		CHECK(state.hand.empty());
		CHECK(state.discard_pile.empty());
		CHECK(count_kind(log, EventKind::CardExhausted) == 1);
	}
	{
		const std::string cards =
				"["
				"{\"id\":\"focus\",\"cost\":0,\"effects\":[{\"type\":\"focus_next_attack\",\"amount\":3}]},"
				"{\"id\":\"strike\",\"cost\":0,\"effects\":[{\"type\":\"damage\",\"amount\":6}]}"
				"]";
		const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 3));
		CHECK(loaded.ok);
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 3;
		state.player_hp = 40;
		state.player_hp_max = 40;
		state.hand.push_back(inst(0, false));
		state.hand.push_back(inst(1, false));
		state.hand.push_back(inst(1, false));
		EnemyState enemy;
		enemy.hp = 30;
		state.enemies.push_back(enemy);
		ReplayLog log;
		log.reserve(16);
		state = play_card(state, 0, 0, log);
		state = play_card(state, 0, 0, log);
		CHECK(state.enemies[0].hp == 21);
		state = play_card(state, 0, 0, log);
		CHECK(state.enemies[0].hp == 15);
		CHECK(state.focus_next_attack == 0);
	}
	{
		RulesState state = prototype_state(
				"[{\"type\":\"remove_block\",\"target\":\"single_enemy\",\"amount\":6}]", 1);
		EnemyState enemy;
		enemy.hp = 20;
		enemy.block = 5;
		enemy.retained_block = 2;
		state.enemies.push_back(enemy);
		ReplayLog log;
		log.reserve(8);
		state = play_card(state, 0, 0, log);
		CHECK(state.enemies[0].block == 0);
		CHECK(state.enemies[0].retained_block == 1);
		CHECK(has_event(log, EventKind::BlockRemoved, 6, 0));
	}
	{
		RulesState state = prototype_state("[{\"type\":\"gain_energy_next_turn\",\"amount\":2}]", 3);
		state.catalog.energy_per_turn = 3;
		ReplayLog log;
		log.reserve(16);
		state = play_card(state, 0, 0, log);
		CHECK(state.pending_energy == 2);
		CHECK(has_event(log, EventKind::EnergyReserved, 2, 2));
		end_player_turn(state, log);
		CHECK(state.energy == 5);
		CHECK(state.pending_energy == 0);
	}
	{
		const std::string cards =
				"[{\"id\":\"weak\",\"cost\":0,\"effects\":[{\"type\":\"status_damage_mod\","
				"\"target\":\"single_enemy\",\"amount\":-25,\"turns\":2}]}]";
		const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 1));
		CHECK(loaded.ok);
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 1;
		state.player_hp = 40;
		state.player_hp_max = 40;
		state.hand.push_back(inst(0, false));
		EnemyState enemy;
		enemy.hp = 40;
		enemy.intent = IntentKind::Attack;
		enemy.intent_amount = 8;
		state.enemies.push_back(enemy);
		ReplayLog log;
		log.reserve(32);
		state = play_card(state, 0, 0, log);
		CHECK(state.enemies[0].damage_percent == kWeakPercent);
		CHECK(state.enemies[0].damage_percent_turns == kWeakTurns);
		end_player_turn(state, log);
		CHECK(state.player_hp == 34);
		end_player_turn(state, log);
		CHECK(state.player_hp == 28);
		end_player_turn(state, log);
		CHECK(state.player_hp == 20);
		CHECK(state.enemies[0].damage_percent_turns == 0);
	}
	{
		const std::string cards =
				"[{\"id\":\"hit\",\"cost\":0,\"effects\":[{\"type\":\"damage\",\"amount\":8}]}]";
		const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 1));
		CHECK(loaded.ok);
		const EncounterLoadResult encounter = load_encounter(
				"{\"player_hp\":40,\"enemies\":[{\"hp\":30,\"intent_cycle\":["
				"{\"intent\":\"weak\"},{\"intent\":\"attack\",\"amount\":0}]}]}");
		CHECK(encounter.ok);
		RulesState state = make_encounter(1, loaded.catalog, encounter.encounter);
		state.player_phase = true;
		state.energy = 1;
		ReplayLog log;
		log.reserve(32);
		state = step(state, Action{ActionKind::EndTurn}, log);
		CHECK(state.damage_percent == kWeakPercent);
		CHECK(state.damage_percent_turns == kWeakTurns);
		state = step(state, Action{ActionKind::StartTurn}, log);
		state.hand.push_back(inst(0, false));
		state.energy = 1;
		const int enemy_hp = state.enemies[0].hp;
		state = play_card(state, 0, 0, log);
		CHECK(state.enemies[0].hp == enemy_hp - 6);
	}
	{
		const CatalogLoadResult loaded = load_catalog(catalog_json("[]", "[]", 0, 0));
		CHECK(loaded.ok);
		const EncounterLoadResult encounter = load_encounter(
				"{\"player_hp\":40,\"enemies\":[{\"hp\":22,\"intent_cycle\":["
				"{\"intent\":\"attack\",\"amount\":6},"
				"{\"intent\":\"attack\",\"amount\":8},"
				"{\"intent\":\"block\",\"amount\":5},"
				"{\"intent\":\"charge\"},"
				"[{\"intent\":\"block\",\"amount\":10},{\"intent\":\"attack\",\"amount\":6}],"
				"{\"intent\":\"attack\",\"amount\":5,\"times\":2}"
				"]}]}");
		CHECK(encounter.ok);
		CHECK(encounter.encounter.enemies[0].intent == IntentKind::Attack);
		CHECK(encounter.encounter.enemies[0].intent_amount == 6);
		RulesState state = make_encounter(1, loaded.catalog, encounter.encounter);
		CHECK(state.player_hp_max == 40);
		state.player_phase = true;
		ReplayLog log;
		log.reserve(32);
		state = step(state, Action{ActionKind::EndTurn}, log);
		CHECK(state.player_hp == 34);
		CHECK(state.no_hit_last_enemy_phase == false);
		CHECK(state.enemies[0].intent == IntentKind::Attack);
		CHECK(state.enemies[0].intent_amount == 8);
		state.player_phase = true;
		state.block = 8;
		state = step(state, Action{ActionKind::EndTurn}, log);
		CHECK(state.player_hp == 34);
		CHECK(state.no_hit_last_enemy_phase == true);
		CHECK(state.enemies[0].intent == IntentKind::Block);
		state.player_phase = true;
		state = step(state, Action{ActionKind::EndTurn}, log);
		CHECK(state.enemies[0].block == 5);
		CHECK(state.enemies[0].intent == IntentKind::Charge);
		state.player_phase = true;
		const int hp_before_charge = state.player_hp;
		state = step(state, Action{ActionKind::EndTurn}, log);
		CHECK(state.player_hp == hp_before_charge);
		CHECK(has_event(log, EventKind::EnemyResolved, 0, static_cast<int>(IntentKind::Charge)));
		state.player_phase = true;
		state = step(state, Action{ActionKind::EndTurn}, log);
		CHECK(state.enemies[0].block == 10);
		CHECK(state.player_hp == hp_before_charge - 6);
		state.player_phase = true;
		state.block = 6;
		const int hp_before_multi = state.player_hp;
		state = step(state, Action{ActionKind::EndTurn}, log);
		CHECK(state.player_hp == hp_before_multi - 4);
		CHECK(state.enemies[0].intent_amount == 6);

		const EncounterLoadResult bad_cycle = load_encounter(
				"{\"player_hp\":1,\"enemies\":[{\"hp\":1,\"intent_cycle\":[]}]}");
		CHECK(!bad_cycle.ok);
		const EncounterLoadResult bad_intent = load_encounter(
				"{\"player_hp\":1,\"enemies\":[{\"hp\":1,\"intent_cycle\":[{\"intent\":\"bite\"}]}]}");
		CHECK(!bad_intent.ok);
		const EncounterLoadResult bad_times = load_encounter(
				"{\"player_hp\":1,\"enemies\":[{\"hp\":1,\"intent_cycle\":[{\"intent\":\"attack\","
				"\"amount\":1,\"times\":0}]}]}");
		CHECK(!bad_times.ok);
	}
	{
		const std::string cards =
				"[{\"id\":\"up\",\"cost\":0,\"effects\":[{\"type\":\"allure\",\"amount\":10}]},"
				"{\"id\":\"guard\",\"cost\":0,\"effects\":[{\"type\":\"block\",\"amount\":2,"
				"\"condition\":{\"no_hit_last_enemy_phase\":true}}]},"
				"{\"id\":\"glow\",\"cost\":0,\"effects\":[{\"type\":\"heal\",\"amount\":6,"
				"\"condition\":{\"climax_fired\":true}}]}]";
		const CatalogLoadResult loaded = load_catalog(catalog_json(cards, "[]", 0, 3));
		CHECK(loaded.ok);
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 3;
		state.player_hp = 20;
		state.player_hp_max = 40;
		state.hand.push_back(inst(0, false));
		EnemyState enemy;
		enemy.hp = 20;
		enemy.intent = IntentKind::Attack;
		enemy.intent_amount = 6;
		state.enemies.push_back(enemy);
		ReplayLog log;
		log.reserve(32);
		state = play_card(state, 0, 0, log);
		CHECK(state.allure == kClimaxAllure);
		CHECK(state.climax_fired);
		CHECK(state.enemies[0].skip_next_intent);
		state = step(state, Action{ActionKind::EndTurn}, log);
		CHECK(state.player_hp == 20);
		CHECK(state.enemies[0].skip_next_intent == false);
		CHECK(count_kind(log, EventKind::IntentSkipped) == 1);
		state = step(state, Action{ActionKind::StartTurn}, log);
		state.no_hit_last_enemy_phase = false;
		state.hand.push_back(inst(1, false));
		state.energy = 1;
		state.player_phase = true;
		state = play_card(state, 0, 0, log);
		CHECK(state.block == 0);
		state.no_hit_last_enemy_phase = true;
		state.hand.push_back(inst(1, false));
		state.energy = 1;
		state = play_card(state, 0, 0, log);
		CHECK(state.block == 2);
		state.hand.push_back(inst(2, false));
		state.energy = 1;
		state.player_hp = 10;
		state = play_card(state, 0, 0, log);
		CHECK(state.player_hp == 16);
	}
	{
		const CatalogLoadResult unknown = load_catalog(
				catalog_json("[{\"id\":\"x\",\"cost\":0,\"effects\":[{\"type\":\"explode\"}]}]", "[]", 0, 0));
		CHECK(!unknown.ok);
		CHECK(unknown.error.find("unknown effect") != std::string::npos);
	}
}

rp::HookRules m2_default_rules() {
	rp::HookRules rules;
	rules.scale_allure = true;
	rules.rounding = rp::HookRound::TowardZero;
	rules.composure_gain = rp::HookRatio{1, 2};
	rules.composure_loss = rp::HookRatio{2, 1};
	rules.abandon_gain = rp::HookRatio{2, 1};
	rules.abandon_loss = rp::HookRatio{1, 1};
	return rules;
}

rp::HookRules m2_mild_rules() {
	rp::HookRules rules;
	rules.scale_allure = true;
	rules.rounding = rp::HookRound::NearestAway;
	rules.composure_gain = rp::HookRatio{3, 4};
	rules.composure_loss = rp::HookRatio{3, 2};
	rules.abandon_gain = rp::HookRatio{3, 2};
	rules.abandon_loss = rp::HookRatio{1, 1};
	return rules;
}

void test_hook001_scale_table() {
	using namespace rp;
	const HookRules sharp = m2_default_rules();
	const HookRules mild = m2_mild_rules();
	const int raw[] = {1, 2, 3, -1};
	const int sharp_composure[] = {0, 1, 1, -2};
	const int sharp_abandon[] = {2, 4, 6, -1};
	const int mild_composure[] = {1, 2, 2, -2};
	const int mild_abandon[] = {2, 3, 5, -1};
	for (int i = 0; i < 4; ++i) {
		CHECK(scale_hook_delta(raw[i], sharp, Stance::Composure) == sharp_composure[i]);
		CHECK(scale_hook_delta(raw[i], sharp, Stance::Abandon) == sharp_abandon[i]);
		CHECK(scale_hook_delta(raw[i], mild, Stance::Composure) == mild_composure[i]);
		CHECK(scale_hook_delta(raw[i], mild, Stance::Abandon) == mild_abandon[i]);
	}
	HookRules off;
	CHECK(scale_hook_delta(1, off, Stance::Composure) == 1);
	CHECK(scale_hook_delta(-2, off, Stance::Abandon) == -2);
	HookRules aligned = sharp;
	aligned.align_bonus = 2;
	// +1 in Abandon is 2, then the raw +2. Composure +1 still rounds to 0.
	CHECK(scale_hook_delta(1, aligned, Stance::Abandon) == 4);
	CHECK(scale_hook_delta(2, aligned, Stance::Abandon) == 6);
	CHECK(scale_hook_delta(1, aligned, Stance::Composure) == 0);
	CHECK(scale_hook_delta(-1, aligned, Stance::Abandon) == -1);
}

void test_hook001_models() {
	using namespace rp;
	test_hook001_scale_table();

	const std::string pump =
			"[{\"id\":\"pump\",\"cost\":0,\"effects\":[{\"type\":\"allure\",\"amount\":2}]}]";
	{
		CatalogLoadResult loaded = load_catalog(catalog_json(pump, "[\"pump\"]", 0, 1));
		CHECK(loaded.ok);
		loaded.catalog.hook = m2_default_rules();
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 1;
		state.allure = 9;
		state.stance = Stance::Composure;
		state.hand.push_back(inst(0, false));
		ReplayLog log;
		log.reserve(16);
		state = play_card(state, 0, 0, log);
		CHECK(state.allure == kClimaxAllure);
		CHECK(state.climax_fired);
		CHECK(has_event(log, EventKind::MeterChanged, 9, 10));
		CHECK(has_event(log, EventKind::MeterChanged, 10, kClimaxAllure));
		CHECK(count_kind(log, EventKind::Climax) == 1);
	}
	{
		CatalogLoadResult loaded = load_catalog(catalog_json(pump, "[\"pump\"]", 0, 1));
		CHECK(loaded.ok);
		loaded.catalog.hook = m2_default_rules();
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 1;
		state.allure = 9;
		state.stance = Stance::Abandon;
		state.hand.push_back(inst(0, false));
		ReplayLog log;
		log.reserve(16);
		state = play_card(state, 0, 0, log);
		CHECK(state.allure == kClimaxAllure);
		CHECK(state.climax_fired);
	}
	{
		const std::string tease =
				"[{\"id\":\"tease\",\"cost\":0,\"effects\":[{\"type\":\"allure\",\"amount\":1}]}]";
		CatalogLoadResult loaded = load_catalog(catalog_json(tease, "[\"tease\"]", 0, 1));
		CHECK(loaded.ok);
		loaded.catalog.hook = m2_default_rules();
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 1;
		state.allure = 4;
		state.stance = Stance::Composure;
		state.hand.push_back(inst(0, false));
		ReplayLog log;
		log.reserve(8);
		state = play_card(state, 0, 0, log);
		CHECK(state.allure == 4);
		CHECK(count_kind(log, EventKind::MeterChanged) == 0);
		CHECK(count_kind(log, EventKind::Climax) == 0);
	}

	const std::string faced =
			"[{\"id\":\"weave\",\"cost\":1,\"faces\":{\"composure\":{\"effects\":[{\"type\":\"damage\","
			"\"target\":\"single_enemy\",\"amount\":5},{\"type\":\"block\",\"target\":\"self\",\"amount\":7}]},"
			"\"abandon\":{\"effects\":[{\"type\":\"damage\",\"target\":\"single_enemy\",\"amount\":8},"
			"{\"type\":\"block\",\"target\":\"self\",\"amount\":4}]}}}]";
	{
		CatalogLoadResult loaded = load_catalog(catalog_json(faced, "[\"weave\"]", 0, 3));
		CHECK(loaded.ok);
		loaded.catalog.hook.match_bonus = 3;
		loaded.catalog.abandon_damage_bonus = 2;
		loaded.catalog.composure_block_bonus = 2;
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 3;
		state.allure = 8;
		state.stance = Stance::Abandon;
		state.player_hp = 40;
		EnemyState enemy;
		enemy.hp = 30;
		enemy.intent = IntentKind::Attack;
		enemy.intent_amount = 1;
		state.enemies.push_back(enemy);
		state.hand.push_back(inst(0, false));
		ReplayLog log;
		log.reserve(8);
		state = play_card(state, 0, 0, log);
		CHECK(has_event(log, EventKind::DamageDealt, 0, 13));
		CHECK(state.block == 7);
	}
	{
		CatalogLoadResult loaded = load_catalog(catalog_json(faced, "[\"weave\"]", 0, 3));
		CHECK(loaded.ok);
		loaded.catalog.hook.match_bonus = 3;
		loaded.catalog.composure_block_bonus = 2;
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 3;
		state.allure = 2;
		state.stance = Stance::Composure;
		state.player_hp = 40;
		EnemyState enemy;
		enemy.hp = 30;
		state.enemies.push_back(enemy);
		state.hand.push_back(inst(0, false));
		ReplayLog log;
		log.reserve(8);
		state = play_card(state, 0, 0, log);
		CHECK(has_event(log, EventKind::BlockGained, 12, 12));
		CHECK(has_event(log, EventKind::DamageDealt, 0, 8));
	}
	{
		const std::string strike =
				"[{\"id\":\"strike\",\"cost\":1,\"effects\":[{\"type\":\"damage\",\"target\":\"single_enemy\","
				"\"amount\":6}]}]";
		CatalogLoadResult loaded = load_catalog(catalog_json(strike, "[\"strike\"]", 0, 1));
		CHECK(loaded.ok);
		loaded.catalog.hook.match_bonus = 3;
		loaded.catalog.abandon_damage_bonus = 2;
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 1;
		state.allure = 8;
		state.stance = Stance::Abandon;
		EnemyState enemy;
		enemy.hp = 30;
		state.enemies.push_back(enemy);
		state.hand.push_back(inst(0, false));
		ReplayLog log;
		log.reserve(8);
		state = play_card(state, 0, 0, log);
		CHECK(has_event(log, EventKind::DamageDealt, 0, 8));
	}
	{
		CatalogLoadResult loaded = load_catalog(catalog_json(faced, "[\"weave\"]", 0, 1));
		CHECK(loaded.ok);
		loaded.catalog.hook.lock_faces = true;
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 1;
		state.allure = 8;
		state.stance = Stance::Composure;
		EnemyState enemy;
		enemy.hp = 20;
		state.enemies.push_back(enemy);
		state.hand.push_back(inst(0, false));
		ReplayLog log;
		log.reserve(4);
		state = play_card(state, 0, 0, log);
		CHECK(state.energy == 1);
		CHECK(state.hand.size() == 1);
		CHECK(count_kind(log, EventKind::ActionRejected) == 1);
		CHECK(count_kind(log, EventKind::CardPlayed) == 0);
	}
	{
		CatalogLoadResult loaded = load_catalog(catalog_json(faced, "[\"weave\"]", 0, 1));
		CHECK(loaded.ok);
		loaded.catalog.hook.lock_faces = true;
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 1;
		state.allure = 5;
		state.stance = Stance::Abandon;
		EnemyState enemy;
		enemy.hp = 20;
		state.enemies.push_back(enemy);
		state.hand.push_back(inst(0, false));
		ReplayLog log;
		log.reserve(8);
		state = play_card(state, 0, 0, log);
		CHECK(count_kind(log, EventKind::CardPlayed) == 1);
		CHECK(count_kind(log, EventKind::ActionRejected) == 0);
	}

	const std::string flip =
			"[{\"id\":\"flip\",\"cost\":0,\"effects\":[{\"type\":\"flip_stance\"}]}]";
	auto flip_from = [&](int allure, int cost, bool first_free, int expected_allure, bool expect_flip) {
		CatalogLoadResult loaded = load_catalog(catalog_json(flip, "[\"flip\"]", 0, 1));
		CHECK(loaded.ok);
		loaded.catalog.hook.flip_cost = cost;
		loaded.catalog.hook.first_flip_free = first_free;
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 1;
		state.allure = allure;
		state.hand.push_back(inst(0, false));
		ReplayLog log;
		log.reserve(8);
		state = play_card(state, 0, 0, log);
		CHECK(state.allure == expected_allure);
		CHECK(state.stance == Stance::Abandon);
		CHECK(count_kind(log, EventKind::Climax) == 0);
		CHECK((count_kind(log, EventKind::StanceFlipped) == 1) == expect_flip);
	};
	flip_from(0, 2, false, 0, true);
	flip_from(1, 2, false, 0, true);
	flip_from(2, 2, false, 0, true);
	flip_from(10, 2, false, 8, true);

	{
		CatalogLoadResult loaded = load_catalog(catalog_json(flip, "[\"flip\",\"flip\"]", 0, 1));
		CHECK(loaded.ok);
		loaded.catalog.hook.flip_cost = 2;
		loaded.catalog.hook.first_flip_free = true;
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 1;
		state.allure = 6;
		state.hand.push_back(inst(0, false));
		state.hand.push_back(inst(0, false));
		ReplayLog log;
		log.reserve(16);
		state = play_card(state, 0, 0, log);
		CHECK(state.stance == Stance::Abandon);
		CHECK(state.allure == 6);
		state.hand.push_back(inst(0, false));
		state = play_card(state, 0, 0, log);
		CHECK(state.stance == Stance::Composure);
		CHECK(state.allure == 4);
		CHECK(count_kind(log, EventKind::StanceFlipped) == 2);
	}
	{
		const std::string anchor =
				"[{\"id\":\"anchor\",\"cost\":0,\"effects\":[{\"type\":\"flip_stance\",\"stance\":\"composure\"}]}]";
		CatalogLoadResult loaded = load_catalog(catalog_json(anchor, "[\"anchor\"]", 0, 1));
		CHECK(loaded.ok);
		loaded.catalog.hook.flip_cost = 2;
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 1;
		state.allure = 5;
		state.stance = Stance::Composure;
		state.hand.push_back(inst(0, false));
		ReplayLog log;
		log.reserve(8);
		state = play_card(state, 0, 0, log);
		CHECK(state.allure == 5);
		CHECK(state.stance == Stance::Composure);
		CHECK(count_kind(log, EventKind::StanceFlipped) == 0);
		CHECK(count_kind(log, EventKind::MeterChanged) == 0);
	}
	{
		CatalogLoadResult loaded = load_catalog(catalog_json(flip, "[\"flip\"]", 0, 1));
		CHECK(loaded.ok);
		loaded.catalog.hook = m2_default_rules();
		loaded.catalog.hook.flip_cost = 1;
		RulesState state = make_state(1, loaded.catalog);
		state.player_phase = true;
		state.energy = 1;
		state.allure = 5;
		state.stance = Stance::Composure;
		state.hand.push_back(inst(0, false));
		ReplayLog log;
		log.reserve(8);
		state = play_card(state, 0, 0, log);
		CHECK(state.allure == 4);
		CHECK(state.stance == Stance::Abandon);
		CHECK(count_kind(log, EventKind::MeterChanged) == 1);
	}
	{
		RulesState state = make_state(1, load_catalog(read_file("valid_cards.json")).catalog);
		state.player_phase = true;
		state.player_hp = 40;
		EnemyState enemy;
		enemy.hp = 20;
		enemy.intent = IntentKind::Attack;
		enemy.intent_amount = 6;
		enemy.skip_next_intent = true;
		enemy.brace = true;
		state.enemies.push_back(enemy);
		ReplayLog log;
		log.reserve(8);
		state = step(state, Action{ActionKind::EndTurn}, log);
		CHECK(state.player_hp == 34);
		CHECK(state.enemies[0].brace_spent);
		CHECK(!state.enemies[0].skip_next_intent);
		CHECK(count_kind(log, EventKind::IntentSkipped) == 0);
		CHECK(count_kind(log, EventKind::EnemyResolved) == 1);
	}
	{
		RulesState state = make_state(1, load_catalog(read_file("valid_cards.json")).catalog);
		state.player_phase = true;
		state.player_hp = 40;
		state.stance = Stance::Abandon;
		EnemyState enemy;
		enemy.hp = 20;
		enemy.intent = IntentKind::Charge;
		enemy.reflect_stance = true;
		state.enemies.push_back(enemy);
		ReplayLog log;
		log.reserve(8);
		state = step(state, Action{ActionKind::EndTurn}, log);
		CHECK(state.enemies[0].intent == IntentKind::Attack);
		CHECK(state.enemies[0].intent_amount == 9);
		CHECK(state.enemies[0].intent_times == 2);
	}
}

int main() {
	using namespace rp;

	CHECK(!kVersion.empty());

	const RulesState first = make_state(42);
	const RulesState second = make_state(42);
	CHECK(first.turn == 0);
	CHECK(first.allure == 0);
	CHECK(first.stance == Stance::Composure);
	CHECK(first.combat_rng == second.combat_rng);
	CHECK(first.reward_rng == second.reward_rng);
	CHECK(first.combat_rng != first.reward_rng);

	const RulesState other_seed = make_state(7);
	CHECK(other_seed.combat_rng != first.combat_rng);

	ReplayLog unused;
	unused.reserve(8);
	const Action hold;
	const RulesState held = step(first, hold, unused);
	CHECK(held.turn == first.turn);
	CHECK(held.combat_rng == first.combat_rng);
	CHECK(held.reward_rng == first.reward_rng);

	const Action end_turn{ActionKind::EndTurn};
	ReplayLog once_log;
	once_log.reserve(8);
	const RulesState once = step(first, end_turn, once_log);
	ReplayLog twice_log;
	twice_log.reserve(8);
	const RulesState twice = step(once, end_turn, twice_log);
	ReplayLog replay_log;
	replay_log.reserve(16);
	const RulesState replay = step(step(first, end_turn, replay_log), end_turn, replay_log);
	CHECK(once.turn == 1);
	CHECK(twice.turn == 2);
	CHECK(once.combat_rng != first.combat_rng);
	CHECK(once.reward_rng == first.reward_rng);
	CHECK(twice.combat_rng == replay.combat_rng);
	CHECK(twice.reward_rng == replay.reward_rng);
	CHECK(twice.turn == replay.turn);

	const CatalogLoadResult valid = load_catalog(read_file("valid_cards.json"));
	CHECK(valid.ok);
	CHECK(valid.error.empty());
	CHECK(valid.catalog.draw_per_turn == 5);
	CHECK(valid.catalog.energy_per_turn == 3);
	CHECK(valid.catalog.cards.size() == 7);
	CHECK(valid.catalog.starting_deck.size() == 10);
	CHECK(valid.catalog.cards[0].id == "strike");
	CHECK(valid.catalog.cards[0].cost == 1);
	CHECK(find_card_index(valid.catalog, "nudge") == 4);
	CHECK(find_card_index(valid.catalog, "surge") == 5);

	const CatalogLoadResult invalid = load_catalog(read_file("invalid_cards.json"));
	CHECK(!invalid.ok);
	CHECK(!invalid.error.empty());
	CHECK(invalid.error.find("explode") != std::string::npos);

	const CardCatalog catalog = valid.catalog;
	RulesState combat = make_state(1, catalog);
	CHECK(combat.allure == 0);
	CHECK(combat.stance == Stance::Composure);
	CHECK(combat.energy == 0);
	CHECK(combat.hand.empty());

	ReplayLog start_log;
	start_log.reserve(32);
	combat = step(combat, Action{ActionKind::StartTurn}, start_log);
	CHECK(combat.hand.size() == 5);
	CHECK(combat.energy == 3);
	CHECK(combat.allure == 0);
	CHECK(count_kind(start_log, EventKind::CardDrawn) == 5);
	CHECK(combat.hand[0].def == find_card_index(catalog, "nudge"));
	CHECK(combat.hand[3].def == find_card_index(catalog, "strike"));

	combat.enemies.push_back(EnemyState{});
	combat.enemies.back().hp = 20;

	ReplayLog play_log;
	play_log.reserve(16);
	Action play_strike;
	play_strike.kind = ActionKind::PlayCard;
	play_strike.hand_index = 3;
	combat = step(combat, play_strike, play_log);
	CHECK(combat.enemies[0].hp == 14);
	CHECK(combat.energy == 2);
	CHECK(combat.hand.size() == 4);
	CHECK(count_kind(play_log, EventKind::EnergySpent) == 1);
	CHECK(has_event(play_log, EventKind::EnergySpent, 1, 2));
	CHECK(count_kind(play_log, EventKind::CardPlayed) == 1);

	ReplayLog end_log;
	end_log.reserve(16);
	combat = step(combat, Action{ActionKind::EndTurn}, end_log);
	CHECK(combat.hand.empty());
	CHECK(combat.turn == 1);
	CHECK(count_kind(end_log, EventKind::CardDiscarded) == 4);
	CHECK(!combat.player_phase);

	RulesState allure_band_state = make_state(1, catalog);
	ReplayLog band_log;
	band_log.reserve(32);
	allure_band_state = step(allure_band_state, Action{ActionKind::StartTurn}, band_log);
	CHECK(allure_band_state.allure == 0);
	Action play_nudge;
	play_nudge.kind = ActionKind::PlayCard;
	play_nudge.hand_index = 0;
	allure_band_state = step(allure_band_state, play_nudge, band_log);
	CHECK(allure_band_state.allure == 4);
	CHECK(allure_band_state.energy == 2);
	CHECK(count_kind(band_log, EventKind::MeterChanged) == 1);
	CHECK(has_event(band_log, EventKind::MeterChanged, 0, 4));
	CHECK(count_kind(band_log, EventKind::AllureThresholdCrossed) == 1);
	CHECK(has_event(band_log, EventKind::AllureThresholdCrossed,
			static_cast<int>(AllureBand::Composure), static_cast<int>(AllureBand::Neutral)));
	CHECK(count_kind(band_log, EventKind::Climax) == 0);

	RulesState climax_state = make_state(1, catalog);
	ReplayLog climax_log;
	climax_log.reserve(32);
	climax_state = step(climax_state, Action{ActionKind::StartTurn}, climax_log);
	Action play_surge;
	play_surge.kind = ActionKind::PlayCard;
	play_surge.hand_index = 2;
	climax_state = step(climax_state, play_surge, climax_log);
	CHECK(climax_state.allure == kClimaxAllure);
	CHECK(climax_state.climax_fired);
	CHECK(count_kind(climax_log, EventKind::MeterChanged) == 2);
	CHECK(has_event(climax_log, EventKind::MeterChanged, 0, 10));
	CHECK(has_event(climax_log, EventKind::MeterChanged, 10, kClimaxAllure));
	CHECK(has_event(climax_log, EventKind::Climax, 0, kClimaxAllure));
	CHECK(count_kind(climax_log, EventKind::AllureThresholdCrossed) == 3);
	CHECK(has_event(climax_log, EventKind::AllureThresholdCrossed,
			static_cast<int>(AllureBand::Composure), static_cast<int>(AllureBand::Neutral)));
	CHECK(has_event(climax_log, EventKind::AllureThresholdCrossed,
			static_cast<int>(AllureBand::Neutral), static_cast<int>(AllureBand::Abandon)));
	CHECK(count_kind(climax_log, EventKind::Climax) == 1);

	const std::vector<Action> script = {
			Action{ActionKind::StartTurn},
			Action{ActionKind::PlayCard, 0, 0},
			Action{ActionKind::EndTurn},
			Action{ActionKind::StartTurn},
			Action{ActionKind::EndTurn},
			Action{ActionKind::StartTurn},
	};
	const ReplayLog run_a = run_script(99, catalog, script);
	const ReplayLog run_b = run_script(99, catalog, script);
	const ReplayLog run_c = run_script(99, catalog, script);
	const std::string bytes_a = serialize_replay(run_a);
	const std::string bytes_b = serialize_replay(run_b);
	const std::string bytes_c = serialize_replay(run_c);
	CHECK(!bytes_a.empty());
	CHECK(bytes_a == bytes_b);
	CHECK(bytes_b == bytes_c);
	CHECK(run_a.events.size() == run_b.events.size());
	CHECK(run_a.events.size() == run_c.events.size());

	test_overflow_allure_scale_rejected();
	test_overflow_allure_scale_clamps();
	test_threshold_cascade_terminates();
	test_enemy_intents_apply_in_order();
	test_make_encounter_is_deterministic();
	test_enemy_block_lasts_until_enemy_turn();
	test_block_expires_by_default();
	test_catalog_retain_keeps_block();
	test_instance_retain_keeps_block();
	test_retained_hand();
	test_tick_damages_enemy();
	test_targeting_self_enemy_and_empty_or();
	test_invalid_target_rejects_before_spend();
	test_cost_int_min_rejected_at_load();
	test_draw_per_turn_int_max_rejected_at_load();
	test_flip_then_enemy_target_rejected_before_spend();
	test_turn_int_max_end_turn_unchanged();
	test_allure_int_min_rejected_before_step();
	test_negative_block_rejected_before_step();
	test_allure_then_damage_invalid_target_rejected();
	test_stance_passive_non_object_rejected();
	test_energy_per_turn_negative_rejected();
	test_allure_bands_unordered_rejected();
	test_energy_resets_exactly_after_spend();
	test_malformed_json();
	test_threshold_cascade_invalid_target_rejected();
	test_dead_enemy_target_rejected();
	test_threshold_cascade_keeps_selected_target();
	test_lethal_followup_fizzles();
	test_play_draw_consumes_rng_once();
	test_stance_flip_through_card();
	test_prototype_grammar();
	test_hook001_models();

	if (g_failures != 0) {
		std::fprintf(stderr, "rules_core_tests: %d failed\n", g_failures);
		return 1;
	}
	std::puts("rules_core_tests: PASS");
	return 0;
}
