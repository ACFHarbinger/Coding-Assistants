// Unit tests for the catalog parts API behind the bridge's directory loading:
// one card per file (`load_card`) and standalone deck files with their own
// combat numbers (`apply_deck_json`). Grey-box fight wiring (RP-6D, #38).

#include "rules_core/catalog.hpp"

#include <cstdio>
#include <string>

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

} // namespace

int main() {
	test_load_card_parses_single_card();
	test_load_card_rejects_missing_id();
	test_load_card_rejects_unknown_effect();
	test_apply_deck_json_applies_numbers_and_deck();
	test_apply_deck_json_rejects_unknown_card();
	test_apply_deck_json_requires_combat_numbers();
	test_apply_deck_json_requires_deck_array();
	test_apply_deck_json_rejects_bad_bands();

	if (g_failures != 0) {
		std::fprintf(stderr, "catalog_parts_tests: %d failed\n", g_failures);
		return 1;
	}
	std::puts("catalog_parts_tests: PASS");
	return 0;
}
