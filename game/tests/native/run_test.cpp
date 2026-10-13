#include "rules_core/catalog.hpp"
#include "rules_core/encounter.hpp"
#include "rules_core/run.hpp"

#include <algorithm>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#ifndef RP_GAME_DIR
#define RP_GAME_DIR "."
#endif

namespace {

int g_failures = 0;

void check(bool condition, const char *expression, int line) {
	if (!condition) {
		std::fprintf(stderr, "FAIL run_test.cpp:%d %s\n", line, expression);
		g_failures += 1;
	}
}

#define CHECK(condition) check((condition), #condition, __LINE__)

std::string read_path(const std::string &path) {
	std::ifstream in(path, std::ios::binary);
	CHECK(in.good());
	std::ostringstream buffer;
	buffer << in.rdbuf();
	return buffer.str();
}

std::string game_path(const char *rel) {
	return std::string(RP_GAME_DIR) + "/" + rel;
}

rp::CardCatalog load_p_a_catalog() {
	rp::CardCatalog catalog;
	std::vector<std::filesystem::path> files;
	const std::filesystem::path dir = game_path("data/cards/p_a");
	for (const auto &entry : std::filesystem::directory_iterator(dir)) {
		if (entry.path().extension() == ".json") {
			files.push_back(entry.path());
		}
	}
	std::sort(files.begin(), files.end());
	for (const auto &file : files) {
		const rp::CardLoadResult loaded = rp::load_card(read_path(file.string()));
		CHECK(loaded.ok);
		catalog.cards.push_back(loaded.card);
	}
	std::string error;
	CHECK(rp::apply_deck_json(read_path(game_path("data/decks/p_a_full.json")), catalog, error));
	return catalog;
}

rp::RunSession load_p_a_run(std::uint64_t seed) {
	const rp::RunLoadResult parsed = rp::load_run_json(read_path(game_path("data/runs/p_a_run.json")));
	CHECK(parsed.ok);
	CHECK(parsed.def.encounter_paths.size() == 3);
	rp::RunSession run;
	run.def = parsed.def;
	run.run_seed = seed;
	for (const std::string &rel : parsed.def.encounter_paths) {
		const rp::EncounterLoadResult loaded = rp::load_encounter(read_path(game_path(rel.c_str())));
		CHECK(loaded.ok);
		run.encounters.push_back(loaded.encounter);
	}
	return run;
}

bool playable(const rp::RulesState &state, int hand_index) {
	rp::ReplayLog probe_log;
	rp::Action play;
	play.kind = rp::ActionKind::PlayCard;
	play.hand_index = hand_index;
	play.target_index = 0;
	const rp::RulesState probe = rp::step(state, play, probe_log);
	for (const rp::ReplayEvent &event : probe_log.events) {
		if (event.kind == rp::EventKind::CardPlayed) {
			(void)probe;
			return true;
		}
	}
	return false;
}

rp::RulesState play_policy(rp::RulesState state, rp::ReplayLog &log, int cap) {
	rp::Action start;
	start.kind = rp::ActionKind::StartTurn;
	state = rp::step(state, start, log);
	int steps = 0;
	while (!rp::fight_won(state) && !rp::fight_lost(state) && steps < cap) {
		++steps;
		bool played = false;
		for (int i = 0; i < static_cast<int>(state.hand.size()); ++i) {
			if (playable(state, i)) {
				rp::Action play;
				play.kind = rp::ActionKind::PlayCard;
				play.hand_index = i;
				play.target_index = 0;
				state = rp::step(state, play, log);
				played = true;
				break;
			}
		}
		if (!played) {
			rp::Action end;
			end.kind = rp::ActionKind::EndTurn;
			state = rp::step(state, end, log);
			if (!rp::fight_won(state) && !rp::fight_lost(state)) {
				rp::Action again;
				again.kind = rp::ActionKind::StartTurn;
				state = rp::step(state, again, log);
			}
		}
	}
	return state;
}

std::string run_hash(std::uint64_t seed) {
	const rp::CardCatalog catalog = load_p_a_catalog();
	rp::RunSession run = load_p_a_run(seed);
	rp::ReplayLog log;
	log.reserve(1024);
	rp::RulesState state = rp::make_run_fight(run, catalog);
	for (int fight = 0; fight < run.fight_count(); ++fight) {
		state = play_policy(state, log, 80);
		CHECK(rp::fight_won(state));
		if (fight + 1 < run.fight_count()) {
			const rp::NextFightResult nxt = rp::next_fight(run, state, catalog);
			CHECK(nxt.ok);
			run = nxt.run;
			state = nxt.state;
		}
	}
	return rp::serialize_replay(log);
}

void test_fight_seeds_stable() {
	const std::uint64_t seed = 11;
	CHECK(rp::fight_seed(seed, 0) == seed);
	CHECK(rp::fight_seed(seed, 1) != rp::fight_seed(seed, 0));
	CHECK(rp::fight_seed(seed, 2) != rp::fight_seed(seed, 1));
	CHECK(rp::fight_seed(seed, 1) == rp::fight_seed(seed, 1));
	CHECK(rp::fight_seed(seed, 2) == rp::fight_seed(seed, 2));
}

void test_same_seed_same_hash() {
	const std::string a = run_hash(7);
	const std::string b = run_hash(7);
	CHECK(!a.empty());
	CHECK(a == b);
}

void test_hp_carries_and_pools_reset() {
	const rp::CardCatalog catalog = load_p_a_catalog();
	rp::RunSession run = load_p_a_run(3);
	rp::RulesState won = rp::make_run_fight(run, catalog);
	for (rp::EnemyState &enemy : won.enemies) {
		enemy.hp = 0;
	}
	won.player_hp = 17;
	won.block = 9;
	won.energy = 2;
	won.allure = 6;
	won.stance = rp::Stance::Abandon;
	const rp::NextFightResult nxt = rp::next_fight(run, won, catalog);
	CHECK(nxt.ok);
	CHECK(nxt.state.player_hp == 17);
	CHECK(nxt.state.block == 0);
	CHECK(nxt.state.energy == 0);
	CHECK(nxt.state.allure == 0);
	CHECK(nxt.state.stance == rp::Stance::Composure);
	CHECK(nxt.run.fight_index == 1);
	CHECK(nxt.state.draw_pile.size() + nxt.state.hand.size() + nxt.state.discard_pile.size() ==
			24);
}

void test_next_fight_rejected_mid_fight() {
	const rp::CardCatalog catalog = load_p_a_catalog();
	const rp::RunSession run = load_p_a_run(5);
	const rp::RulesState live = rp::make_run_fight(run, catalog);
	CHECK(!rp::fight_won(live));
	const rp::NextFightResult nxt = rp::next_fight(run, live, catalog);
	CHECK(!nxt.ok);
}

void test_load_run_json_rejects_empty() {
	const rp::RunLoadResult loaded = rp::load_run_json(R"json({"encounters": []})json");
	CHECK(!loaded.ok);
}

} // namespace

int main() {
	test_fight_seeds_stable();
	test_same_seed_same_hash();
	test_hp_carries_and_pools_reset();
	test_next_fight_rejected_mid_fight();
	test_load_run_json_rejects_empty();
	if (g_failures != 0) {
		std::fprintf(stderr, "run_tests: %d failure(s)\n", g_failures);
		return 1;
	}
	std::printf("run_tests: PASS\n");
	return 0;
}
