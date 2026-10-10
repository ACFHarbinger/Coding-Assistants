#pragma once

#include <cstdint>
#include <string_view>

namespace rp {

/// Stub rules-core version. Card data is intentionally absent (roadmap week 2).
inline constexpr std::string_view kVersion = "0.1.0-stub";

/// Independent RNG streams. Week 2 names one stream per subsystem; only these
/// two exist until card data lands.
enum class Subsystem { Combat, Reward };

enum class ActionKind { None, EndTurn };

struct Action {
	ActionKind kind = ActionKind::None;
};

/// Pure rules snapshot. `combat_rng` and `reward_rng` are SplitMix64 counters,
/// not drawn values. No cards, meters, or content tiers yet.
struct RulesState {
	std::uint64_t combat_rng = 0;
	std::uint64_t reward_rng = 0;
	int turn = 0;
};

/// Derives the subsystem counters from `seed`. The same seed always returns
/// the same state.
RulesState make_state(std::uint64_t seed);

/// Pure transition. `EndTurn` advances `turn` and the combat stream. Any other
/// action returns a copy of `state`.
RulesState step(const RulesState &state, const Action &action);

} // namespace rp
