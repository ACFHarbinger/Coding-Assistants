#include "rules_core/rules_state.hpp"

#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>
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

} // namespace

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
	CHECK(combat.hand[0] == find_card_index(catalog, "nudge"));
	CHECK(combat.hand[3] == find_card_index(catalog, "strike"));

	ReplayLog play_log;
	play_log.reserve(16);
	Action play_strike;
	play_strike.kind = ActionKind::PlayCard;
	play_strike.hand_index = 3;
	combat = step(combat, play_strike, play_log);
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
	CHECK(climax_state.allure == 10);
	CHECK(count_kind(climax_log, EventKind::MeterChanged) == 1);
	CHECK(has_event(climax_log, EventKind::MeterChanged, 0, 10));
	CHECK(count_kind(climax_log, EventKind::AllureThresholdCrossed) == 2);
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

	if (g_failures != 0) {
		std::fprintf(stderr, "rules_core_tests: %d failed\n", g_failures);
		return 1;
	}
	std::puts("rules_core_tests: PASS");
	return 0;
}
