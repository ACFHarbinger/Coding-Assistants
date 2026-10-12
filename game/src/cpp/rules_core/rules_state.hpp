#pragma once

#include "rules_core/catalog.hpp"

#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace rp {

/// rules_core v0 (roadmap week 2 / GitHub #33).
inline constexpr std::string_view kVersion = "0.2.0";

/// Independent RNG streams. Combat owns draw shuffles and combat rolls;
/// Reward stays unused until a reward subsystem exists. Do not share them.
enum class Subsystem { Combat, Reward };

enum class ActionKind { None, StartTurn, PlayCard, EndTurn };

struct Action {
	ActionKind kind = ActionKind::None;
	int hand_index = 0;
	int target_index = 0;
};

/// One replay-log row per state change. Payload integers are kind-specific.
enum class EventKind : std::uint8_t {
	TurnStarted = 1,
	BlockExpired = 2,
	EnergyReset = 3,
	CardDrawn = 4,
	CardPlayed = 5,
	EnergySpent = 6,
	CardDiscarded = 7,
	TurnEnded = 8,
	EnemyResolved = 9,
	MeterChanged = 10,
	AllureThresholdCrossed = 11,
	Climax = 12,
	StanceFlipped = 13,
	DamageDealt = 14,
	BlockGained = 15,
	StatusApplied = 16,
	TickFired = 17,
};

struct ReplayEvent {
	EventKind kind = EventKind::TurnStarted;
	std::int32_t a = 0;
	std::int32_t b = 0;
	std::int32_t c = 0;
};

/// Append-only replay buffer. Callers pre-reserve; `step` only pushes.
struct ReplayLog {
	std::vector<ReplayEvent> events;

	void reserve(std::size_t n) { events.reserve(n); }

	void append(EventKind kind, std::int32_t a = 0, std::int32_t b = 0, std::int32_t c = 0) {
		events.push_back(ReplayEvent{kind, a, b, c});
	}
};

struct EnemyState {
	int hp = 0;
	int intent = 0;
};

/// Pure rules snapshot. RNG fields are SplitMix64 counters, not drawn values.
struct RulesState {
	std::uint64_t combat_rng = 0;
	std::uint64_t reward_rng = 0;
	int turn = 0;
	int energy = 0;
	int block = 0;
	int allure = 0;
	int damage_mod = 0;
	int tick_amount = 0;
	bool player_phase = false;
	Stance stance = Stance::Composure;
	CardCatalog catalog;
	std::vector<int> draw_pile;
	std::vector<int> hand;
	std::vector<int> discard_pile;
	std::vector<EnemyState> enemies;
};

/// Derives the subsystem counters from `seed`. The same seed always returns
/// the same state. Allure starts at 0; stance is A (Composure) until a loadout
/// exists (rules-v0 §7 item 17).
RulesState make_state(std::uint64_t seed);
RulesState make_state(std::uint64_t seed, CardCatalog catalog);

/// Pure transition. Returns the next state and appends one replay entry per
/// state change. `StartTurn` draws a fixed count and resets energy; `PlayCard`
/// spends energy; `EndTurn` discards unplayed cards that do not retain.
RulesState step(const RulesState &state, const Action &action, ReplayLog &log);

/// Canonical little-endian encoding of the log for byte-identical comparisons.
std::string serialize_replay(const ReplayLog &log);

} // namespace rp
