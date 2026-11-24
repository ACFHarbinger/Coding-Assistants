// Unit tests for the catalog parts API behind the bridge's directory loading:
// one card per file (`load_card`) and standalone deck files with their own
// combat numbers (`apply_deck_json`). Grey-box fight wiring (RP-6D, #38).

#include "rules_core/catalog.hpp"
#include "rules_core/rules_state.hpp"

#include <cstdio>
#include <string>
#include <vector>

namespace {

int g_failures = 0;

void check(bool condition, const char *expression, int line) {
	if (!condition) {
		std::fprintf(stderr, "FAIL catalog_parts_test.cpp:%d %s\n", line, expression);
		g_failures += 1;
	}
}

} // namespace

#define CHECK(condition) check((condition), #condition, __LINE__)

namespace {

rp::CardCatalog make_two_card_catalog() {
	rp::CardCatalog catalog;
	catalog.draw_per_turn = 5;
	catalog.energy_per_turn = 3;
	catalog.allure_composure_max = 3;
	catalog.allure_neutral_max = 6;

	rp::CardDef strike;
	strike.id = "strike";
	strike.cost = 1;
	catalog.cards.push_back(strike);

	rp::CardDef block;
	block.id = "block";
	block.cost = 1;
	catalog.cards.push_back(block);

	return catalog;
}

void test_load_card_parses_single_card() {
	const rp::CardLoadResult loaded = rp::load_card(R"json(
		{
			"id": "strike",
			"cost": 1,
			"effects": [{"type": "damage", "target": "single_enemy", "amount": 6}]
		}
	)json");
	CHECK(loaded.ok);
	CHECK(loaded.card.id == "strike");
	CHECK(loaded.card.cost == 1);
	CHECK(loaded.card.effects.size() == 1);
	CHECK(loaded.card.effects[0].type == rp::EffectType::Damage);
}

void test_load_card_rejects_missing_id() {
	const rp::CardLoadResult loaded = rp::load_card(R"json({"cost": 1})json");
	CHECK(!loaded.ok);
}

void test_load_card_rejects_unknown_effect() {
	const rp::CardLoadResult loaded = rp::load_card(R"json(
		{"id": "x", "effects": [{"type": "explode"}]}
	)json");
	CHECK(!loaded.ok);
}

void test_apply_deck_json_applies_numbers_and_deck() {
	rp::CardCatalog catalog = make_two_card_catalog();
	std::string error;
	const bool ok = rp::apply_deck_json(R"json(
		{
			"draw_per_turn": 4,
			"energy_per_turn": 3,
			"allure_composure_max": 2,
			"allure_neutral_max": 5,
			"deck": ["strike", "block", "strike"]
		}
	)json", catalog, error);
	CHECK(ok);
	CHECK(error.empty());
	CHECK(catalog.draw_per_turn == 4);
	CHECK(catalog.energy_per_turn == 3);
	CHECK(catalog.allure_composure_max == 2);
	CHECK(catalog.allure_neutral_max == 5);
	CHECK(catalog.starting_deck.size() == 3);
	const int strike = rp::find_card_index(catalog, "strike");
	const int block = rp::find_card_index(catalog, "block");
	CHECK(catalog.starting_deck[0] == strike);
	CHECK(catalog.starting_deck[1] == block);
	CHECK(catalog.starting_deck[2] == strike);
}

void test_apply_deck_json_rejects_unknown_card() {
	rp::CardCatalog catalog = make_two_card_catalog();
	std::string error;
	const bool ok = rp::apply_deck_json(R"json(
		{
			"draw_per_turn": 5,
			"energy_per_turn": 3,
			"allure_composure_max": 3,
			"allure_neutral_max": 6,
			"deck": ["strike", "ghost"]
		}
	)json", catalog, error);
	CHECK(!ok);
}

void test_apply_deck_json_requires_combat_numbers() {
	rp::CardCatalog catalog = make_two_card_catalog();
	std::string error;
	const bool ok = rp::apply_deck_json(R"json({"deck": ["strike"]})json", catalog, error);
	CHECK(!ok);
}

void test_apply_deck_json_requires_deck_array() {
	rp::CardCatalog catalog = make_two_card_catalog();
	std::string error;
	const bool ok = rp::apply_deck_json(R"json(
		{
			"draw_per_turn": 5,
			"energy_per_turn": 3,
			"allure_composure_max": 3,
			"allure_neutral_max": 6
		}
	)json", catalog, error);
	CHECK(!ok);
}

void test_apply_deck_json_rejects_bad_bands() {
	rp::CardCatalog catalog = make_two_card_catalog();
	std::string error;
	const bool ok = rp::apply_deck_json(R"json(
		{
			"draw_per_turn": 5,
			"energy_per_turn": 3,
			"allure_composure_max": 6,
			"allure_neutral_max": 3,
			"deck": ["strike"]
		}
	)json", catalog, error);
	CHECK(!ok);
}

void test_load_card_parses_two_faced_card() {
	const rp::CardLoadResult loaded = rp::load_card(R"json(
		{
			"id": "weave_strike",
			"cost": 1,
			"faces": {
				"composure": {
					"name": "Weave Strike",
					"cost": 1,
					"text": "Deal 5. Flip",
					"effects": [
						{"type": "damage", "target": "single_enemy", "amount": 5},
						{"type": "flip_stance"}
					]
				},
				"abandon": {
					"name": "Weave Strike",
					"cost": 1,
					"text": "Deal 8",
					"effects": [
						{"type": "damage", "target": "single_enemy", "amount": 8}
					]
				}
			}
		}
	)json");
	CHECK(loaded.ok);
	CHECK(loaded.card.id == "weave_strike");
	CHECK(loaded.card.cost == 1);
	CHECK(loaded.card.has_faces);
	CHECK(loaded.card.composure_face.effects.size() == 2);
	CHECK(loaded.card.composure_face.effects[0].type == rp::EffectType::Damage);
	CHECK(loaded.card.composure_face.effects[0].amount.base == 5);
	CHECK(loaded.card.composure_face.effects[1].type == rp::EffectType::FlipStance);
	CHECK(loaded.card.abandon_face.effects.size() == 1);
	CHECK(loaded.card.abandon_face.effects[0].type == rp::EffectType::Damage);
	CHECK(loaded.card.abandon_face.effects[0].amount.base == 8);
}

void test_load_card_rejects_missing_face() {
	const rp::CardLoadResult loaded = rp::load_card(R"json(
		{
			"id": "broken",
			"cost": 1,
			"faces": {
				"composure": {"effects": []}
			}
		}
	)json");
	CHECK(!loaded.ok);
}

void test_load_card_rejects_unknown_effect_in_face() {
	const rp::CardLoadResult loaded = rp::load_card(R"json(
		{
			"id": "broken",
			"cost": 1,
			"faces": {
				"composure": {"effects": [{"type": "nonexistent"}]},
				"abandon": {"effects": []}
			}
		}
	)json");
	CHECK(!loaded.ok);
}

void test_apply_deck_json_parses_stance_passives() {
	rp::CardCatalog catalog = make_two_card_catalog();
	std::string error;
	const bool ok = rp::apply_deck_json(R"json(
		{
			"draw_per_turn": 5,
			"energy_per_turn": 3,
			"allure_composure_max": 3,
			"allure_neutral_max": 6,
			"stance_passives": {
				"composure": {"block_bonus": 2},
				"abandon": {"damage_bonus": 2}
			},
			"deck": ["strike", "block"]
		}
	)json", catalog, error);
	CHECK(ok);
	CHECK(error.empty());
	CHECK(catalog.composure_block_bonus == 2);
	CHECK(catalog.abandon_damage_bonus == 2);
}

void test_two_faced_card_step_and_stance_flip() {
	rp::CardCatalog catalog;
	catalog.draw_per_turn = 5;
	catalog.energy_per_turn = 3;
	catalog.allure_composure_max = 3;
	catalog.allure_neutral_max = 6;
	catalog.composure_block_bonus = 2;
	catalog.abandon_damage_bonus = 2;

	rp::CardDef weave_strike;
	weave_strike.id = "weave_strike";
	weave_strike.cost = 1;
	weave_strike.has_faces = true;
	weave_strike.composure_face.effects.push_back(
			rp::Effect{rp::EffectType::Damage, rp::TargetMode::SingleEnemy, rp::Trigger::OnPlay, rp::AmountExpr{5, 0, 0}, {}});
	weave_strike.composure_face.effects.push_back(
			rp::Effect{rp::EffectType::FlipStance, rp::TargetMode::Self, rp::Trigger::OnPlay, rp::AmountExpr{0, 0, 0}, {}});
	weave_strike.abandon_face.effects.push_back(
			rp::Effect{rp::EffectType::Damage, rp::TargetMode::SingleEnemy, rp::Trigger::OnPlay, rp::AmountExpr{8, 0, 0}, {}});
	catalog.cards.push_back(weave_strike);

	rp::EncounterDef encounter;
	encounter.player_hp = 30;
	encounter.enemies.push_back(rp::EncounterEnemy{30, rp::IntentKind::None, 0, 1, {}});

	rp::RulesState state = rp::make_encounter(12345ULL, catalog, encounter);
	state.energy = 3;
	state.player_phase = true;
	state.stance = rp::Stance::Composure;
	state.hand.clear();
	state.hand.push_back(rp::CardInstance{0, false});
	state.hand.push_back(rp::CardInstance{0, false});

	rp::ReplayLog log;
	// Play 1st Weave Strike from Composure: deals 5 damage, flips stance to Abandon
	rp::Action act;
	act.kind = rp::ActionKind::PlayCard;
	act.hand_index = 0;
	act.target_index = 0;
	state = rp::step(state, act, log);

	CHECK(state.enemies[0].hp == 25);
	CHECK(state.stance == rp::Stance::Abandon);
	CHECK(state.energy == 2);

	// Play 2nd Weave Strike from Abandon: deals 8 damage + 2 Abandon bonus = 10 damage!
	act.hand_index = 0;
	act.target_index = 0;
	state = rp::step(state, act, log);

	CHECK(state.enemies[0].hp == 15);
	CHECK(state.stance == rp::Stance::Abandon);
	CHECK(state.energy == 1);
}

void test_assemble_catalog_sorts_and_skips_sibling_duplicates() {
	std::vector<rp::CatalogText> cards;
	cards.push_back({"strike.json",
			R"json({"id":"strike","cost":1,"effects":[{"type":"damage","amount":1}]})json"});
	cards.push_back({"block.json", R"json({"id":"block","cost":1,"effects":[]})json"});
	std::vector<rp::CatalogText> sibling;
	sibling.push_back({"zz_bad.json", R"json({"id":)json"});
	sibling.push_back({"draw.json",
			R"json({"id":"draw","cost":0,"effects":[{"type":"draw","amount":1}]})json"});
	sibling.push_back({"strike.json", R"json({"id":"strike","cost":9,"effects":[]})json"});
	const rp::CatalogLoadResult loaded = rp::assemble_catalog(cards, sibling, R"json({
		"draw_per_turn": 5,
		"energy_per_turn": 3,
		"allure_composure_max": 3,
		"allure_neutral_max": 6,
		"deck": ["strike", "block", "draw"]
	})json");
	CHECK(loaded.ok);
	CHECK(loaded.catalog.cards.size() == 3);
	CHECK(loaded.catalog.cards[0].id == "block");
	CHECK(loaded.catalog.cards[1].id == "strike");
	CHECK(loaded.catalog.cards[1].cost == 1);
	CHECK(loaded.catalog.cards[2].id == "draw");
	CHECK(loaded.catalog.starting_deck.size() == 3);
}

void test_anchor_retention_in_composure_vs_abandon() {
	rp::CardCatalog catalog;
	catalog.draw_per_turn = 5;
	catalog.energy_per_turn = 3;
	catalog.allure_composure_max = 3;
	catalog.allure_neutral_max = 6;

	rp::CardDef anchor;
	anchor.id = "anchor";
	anchor.cost = 1;
	anchor.has_faces = true;
	anchor.composure_face.retain = true;
	anchor.composure_face.effects.push_back(
			rp::Effect{rp::EffectType::Block, rp::TargetMode::Self, rp::Trigger::OnPlay, rp::AmountExpr{5, 0, 0}, {}});
	anchor.abandon_face.retain = false;
	anchor.abandon_face.effects.push_back(
			rp::Effect{rp::EffectType::Damage, rp::TargetMode::SingleEnemy, rp::Trigger::OnPlay, rp::AmountExpr{5, 0, 0}, {}});
	anchor.abandon_face.effects.push_back(
			rp::Effect{rp::EffectType::FlipStance, rp::TargetMode::Self, rp::Trigger::OnPlay, rp::AmountExpr{0, 0, 0}, rp::Condition{}, false, 0, true, rp::Stance::Composure});
	catalog.cards.push_back(anchor);

	rp::EncounterDef encounter;
	encounter.player_hp = 30;
	encounter.enemies.push_back(rp::EncounterEnemy{30, rp::IntentKind::None, 0, 1, {}});

	rp::RulesState state = rp::make_encounter(12345ULL, catalog, encounter);
	state.player_phase = true;
	state.stance = rp::Stance::Composure;
	state.hand.clear();
	state.hand.push_back(rp::CardInstance{0, false});

	rp::ReplayLog log;
	// In Composure, ending turn retains Anchor
	rp::Action end_act;
	end_act.kind = rp::ActionKind::EndTurn;
	state = rp::step(state, end_act, log);

	CHECK(state.hand.size() == 1);
	CHECK(state.discard_pile.empty());

	// Set stance to Abandon, now ending turn discards Anchor
	state.player_phase = true;
	state.stance = rp::Stance::Abandon;
	state = rp::step(state, end_act, log);

	CHECK(state.hand.empty());
	CHECK(state.discard_pile.size() == 1);
}

void test_queued_face_survives_stance_flip() {
	const auto loaded = rp::load_catalog(R"({"draw_per_turn":3,"energy_per_turn":3,
		"allure_composure_max":3,"allure_neutral_max":6,"deck":[],"cards":[
		{"id":"raise","cost":0,"effects":[{"type":"allure","amount":4}]},
		{"id":"flip","cost":0,"faces":{
		"composure":{"effects":[{"type":"flip_stance","trigger":"on_threshold_crossed"}]},
		"abandon":{"effects":[]}}},
		{"id":"hit","cost":0,"faces":{
		"composure":{"effects":[{"type":"damage","amount":3,"target":"single_enemy","trigger":"on_threshold_crossed"}]},
		"abandon":{"effects":[{"type":"damage","amount":99,"target":"single_enemy","trigger":"on_threshold_crossed"}]}}}]})");
	CHECK(loaded.ok);
	rp::EncounterDef encounter;
	encounter.player_hp = 30;
	encounter.enemies.push_back(rp::EncounterEnemy{100, rp::IntentKind::None, 0, 1, {}});
	auto state = rp::make_encounter(1, loaded.catalog, encounter);
	state.player_phase = true;
	state.energy = 3;
	state.hand = {{0, false}, {1, false}, {2, false}};
	rp::ReplayLog log;
	state = rp::step(state, {rp::ActionKind::PlayCard, 0, 0}, log);
	CHECK(state.stance == rp::Stance::Abandon);
	CHECK(state.enemies[0].hp == 97);
}

} // namespace

int main() {
	test_queued_face_survives_stance_flip();
	test_load_card_parses_single_card();
	test_load_card_rejects_missing_id();
	test_load_card_rejects_unknown_effect();
	test_load_card_parses_two_faced_card();
	test_load_card_rejects_missing_face();
	test_load_card_rejects_unknown_effect_in_face();
	test_apply_deck_json_applies_numbers_and_deck();
	test_apply_deck_json_rejects_unknown_card();
	test_apply_deck_json_requires_combat_numbers();
	test_apply_deck_json_requires_deck_array();
	test_apply_deck_json_rejects_bad_bands();
	test_apply_deck_json_parses_stance_passives();
	test_two_faced_card_step_and_stance_flip();
	test_assemble_catalog_sorts_and_skips_sibling_duplicates();
	test_anchor_retention_in_composure_vs_abandon();

	if (g_failures != 0) {
		std::fprintf(stderr, "catalog_parts_tests: %d failed\n", g_failures);
		return 1;
	}
	std::puts("catalog_parts_tests: PASS");
	return 0;
}
