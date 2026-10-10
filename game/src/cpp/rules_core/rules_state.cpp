#include "rules_core/rules_state.hpp"

namespace rp {
namespace {

class SplitMix64 {
public:
	explicit SplitMix64(std::uint64_t seed) : state_(seed) {}

	std::uint64_t next() {
		state_ += 0x9E3779B97F4A7C15ULL;
		std::uint64_t z = state_;
		z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
		z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
		return z ^ (z >> 31);
	}

	std::uint64_t state() const { return state_; }

private:
	std::uint64_t state_;
};

} // namespace

RulesState make_state(std::uint64_t seed) {
	SplitMix64 master(seed);
	RulesState state;
	state.combat_rng = master.next();
	state.reward_rng = master.next();
	return state;
}

RulesState step(const RulesState &state, const Action &action) {
	RulesState next = state;
	if (action.kind != ActionKind::EndTurn) {
		return next;
	}
	next.turn += 1;
	SplitMix64 combat(next.combat_rng);
	(void)combat.next();
	next.combat_rng = combat.state();
	return next;
}

} // namespace rp
