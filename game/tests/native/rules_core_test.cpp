#include "rules_core/rules_state.hpp"

#include <cstdio>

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

int main() {
	using namespace rp;

	CHECK(!kVersion.empty());

	const RulesState first = make_state(42);
	const RulesState second = make_state(42);
	CHECK(first.turn == 0);
	CHECK(first.combat_rng == second.combat_rng);
	CHECK(first.reward_rng == second.reward_rng);
	CHECK(first.combat_rng != first.reward_rng);

	const RulesState other_seed = make_state(7);
	CHECK(other_seed.combat_rng != first.combat_rng);

	const Action hold;
	const RulesState held = step(first, hold);
	CHECK(held.turn == first.turn);
	CHECK(held.combat_rng == first.combat_rng);
	CHECK(held.reward_rng == first.reward_rng);

	const Action end_turn{ActionKind::EndTurn};
	const RulesState once = step(first, end_turn);
	const RulesState twice = step(once, end_turn);
	const RulesState replay = step(step(first, end_turn), end_turn);
	CHECK(once.turn == 1);
	CHECK(twice.turn == 2);
	CHECK(once.combat_rng != first.combat_rng);
	CHECK(once.reward_rng == first.reward_rng);
	CHECK(twice.combat_rng == replay.combat_rng);
	CHECK(twice.reward_rng == replay.reward_rng);
	CHECK(twice.turn == replay.turn);

	if (g_failures != 0) {
		std::fprintf(stderr, "rules_core_tests: %d failed\n", g_failures);
		return 1;
	}
	std::puts("rules_core_tests: PASS");
	return 0;
}
