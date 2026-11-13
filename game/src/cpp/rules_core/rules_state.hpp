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
	/// `a` is the amount. Player block leaves `b` and `c` at 0. Enemy block sets
	/// `b` to the enemy index and `c` to 1 (rules-v0 §7 item 21).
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
	/// Play rejected before energy or the card was spent. `a` hand index, `b` target.
	ActionRejected = 18,
	/// Threshold cascade hit the per-step cap. `a` is the cap, `b` is the dropped count.
	ResolutionLimited = 19,
	/// Step refused before any mutation. `a` is a `kReject*` reason.
	StateRejected = 20,
	/// Selected enemy died during this play. The effect does nothing.
	/// `a` is the target index. The play is not rolled back.
	TargetDefeated = 21,
	/// `a` is HP restored, `b` is HP after. Heal never goes above the encounter start.
	Healed = 22,
	/// Card removed from the fight. `a` is the card def.
	CardExhausted = 23,
	/// Block removed. `a` amount, `b` target (enemy index, or -1 for the player),
	/// `c` remaining total block.
	BlockRemoved = 24,
	/// Energy kept for the next turn start. `a` amount added, `b` pending total.
	EnergyReserved = 25,
	/// Living enemy skipped the intent Climax armed. `a` enemy index, `b` intent kind.
	IntentSkipped = 26,
};

/// Meter value after Climax/Break (rules-v0 §8). Reaching 10 still emits `Climax`.
inline constexpr int kClimaxAllure = 5;
/// Weak: outgoing damage percent and how many of that actor's turns it lasts.
inline constexpr int kWeakPercent = -25;
inline constexpr int kWeakTurns = 2;

/// `StateRejected` payloads. The snapshot is returned unchanged.
inline constexpr int kRejectTurn = 1;
inline constexpr int kRejectAllure = 2;
inline constexpr int kRejectPool = 3;
inline constexpr int kRejectField = 4;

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

/// Telegraphed enemy action (rules-v0 §7 Q5). Amount is the effect magnitude.
enum class IntentKind : int {
	None = 0,
	Attack = 1,
	Block = 2,
	/// Apply Weak to the player (rules-v0 §8).
	Weak = 3,
	/// Telegraph only. No damage and no block (rules-v0 §8).
	Charge = 4,
};

/// One action inside an intent step. `times` repeats it (Attack 5×2 is times 2).
struct IntentAction {
	IntentKind kind = IntentKind::None;
	int amount = 0;
	int times = 1;
};

struct EnemyState {
	int hp = 0;
	IntentKind intent = IntentKind::None;
	int intent_amount = 0;
	/// Block that expires at the start of this enemy's next turn (rules-v0 §7 item 21).
	int block = 0;
	/// Block kept because the source had retain.
	int retained_block = 0;
	int tick = 0;
	int damage_mod = 0;
	/// Repeats of the displayed action. A cycle step may contain more than this.
	int intent_times = 1;
	/// Steps indexed by the fight turn, looping. Empty means the single intent repeats.
	std::vector<std::vector<IntentAction>> intent_cycle;
	/// Index of the intent the player is shown. After a phase it matches the next turn.
	int intent_index = 0;
	/// Climax/Break: skip the next intent once (rules-v0 §8).
	bool skip_next_intent = false;
	/// HOOK-001 exam only. While set and not yet spent, a Climax skip does not
	/// cancel this enemy's step. The skip still fires and the meter still drops.
	/// Default false leaves the legacy skip path unchanged.
	bool brace = false;
	bool brace_spent = false;
	/// HOOK-001 exam only. After this enemy resolves, publish the next step from
	/// the stance the player ended the turn in. Default false leaves the cycle.
	bool reflect_stance = false;
	/// Timed percent modifier. 0 turns means it is not applied. Weak is -25 for 2.
	int damage_percent = 0;
	int damage_percent_turns = 0;
};

/// A card in a pile. `retain` starts as the catalog flag and can be added
/// later (rules-v0 §7 Q3: innate or added).
struct CardInstance {
	int def = 0;
	bool retain = false;
};

/// Pure rules snapshot. RNG fields are SplitMix64 counters, not drawn values.
struct RulesState {
	std::uint64_t combat_rng = 0;
	std::uint64_t reward_rng = 0;
	int turn = 0;
	int energy = 0;
	/// Block that expires at round start. `retained_block` follows retain (Q4).
	int block = 0;
	int retained_block = 0;
	int player_hp = 0;
	/// Heal cap. `make_encounter` sets this to the encounter's starting HP.
	int player_hp_max = 0;
	int allure = 0;
	int damage_mod = 0;
	int tick_amount = 0;
	/// Outgoing damage percent and remaining player turns (rules-v0 §8).
	int damage_percent = 0;
	int damage_percent_turns = 0;
	bool player_phase = false;
	/// Set when Allure has reached 10 this fight. Stays set (rules-v0 §8).
	bool climax_fired = false;
	/// True until an enemy phase lowers player HP (rules-v0 §8).
	bool no_hit_last_enemy_phase = true;
	/// Added to energy_per_turn on the next StartTurn, then cleared.
	int pending_energy = 0;
	/// Added to the next Damage effect this turn, then cleared. EndTurn clears a leftover.
	int focus_next_attack = 0;
	Stance stance = Stance::Composure;
	/// Model 4: a flip already changed stance during this player turn.
	/// StartTurn clears it. Unused when the flip cost is off.
	bool hook_flip_used = false;
	CardCatalog catalog;
	std::vector<CardInstance> draw_pile;
	std::vector<CardInstance> hand;
	std::vector<CardInstance> discard_pile;
	std::vector<EnemyState> enemies;
};

/// Derives the subsystem counters from `seed`. The same seed always returns
/// the same state. Allure starts at 0; stance is A (Composure) until a loadout
/// exists (rules-v0 §7 item 17). Caller sets `player_hp` for the encounter.
RulesState make_state(std::uint64_t seed);
RulesState make_state(std::uint64_t seed, CardCatalog catalog);

/// One enemy row in an encounter definition. No card data.
struct EncounterEnemy {
	int hp = 0;
	IntentKind intent = IntentKind::None;
	int intent_amount = 0;
	int intent_times = 1;
	/// Empty when the enemy repeats the single `intent` every turn.
	std::vector<std::vector<IntentAction>> intent_cycle;
};

/// Fight setup. The starting deck stays on the catalog; this only names HP and enemies.
struct EncounterDef {
	int player_hp = 0;
	std::vector<EncounterEnemy> enemies;
};

/// Ready fight: catalog deck shuffled with the combat stream, player HP and
/// enemies copied from `encounter`, RNG counters seeded from `seed`. The
/// combat counter is the stream position after that shuffle. The same seed
/// and catalog deck always produce the same piles.
RulesState make_encounter(std::uint64_t seed, const CardCatalog &catalog, const EncounterDef &encounter);

/// Pure transition. Returns the next state and appends one replay entry per
/// state change. A snapshot outside the documented ranges is rejected before
/// any mutation (`StateRejected`, state unchanged):
/// - turn, energy, block, retained_block, and hp pools: [0, INT_MAX]
/// - Allure: [0, 10]
/// - card def indices in hand, draw, and discard: [0, catalog size)
/// - stance is Composure or Abandon; enemy intent is None, Attack, Block, Weak, or Charge
/// `EndTurn` at turn == INT_MAX emits `StateRejected` and does not increment.
/// `StartTurn` draws a fixed count, expires the player's non-retained block,
/// and applies ticks. Enemy expiring block is left in place until the enemy
/// phase (rules-v0 §7 item 21). `PlayCard` checks the selected enemy once,
/// before energy, the hand, or RNG change. The check is a dry run on a copy, including threshold
/// cascades and the same RNG stream. An invalid index, an enemy that is
/// already dead, or no enemy where one is required emits `ActionRejected`
/// and leaves the caller state unchanged. The dry run is committed otherwise.
/// A target that dies during that resolution does not reject the play: each
/// later effect that still selects it fizzles (`TargetDefeated`) and the
/// rest of the play stands. `EndTurn` discards unplayed cards that
/// do not retain, then starts the enemy phase: expiring enemy block is
/// cleared, then living enemies resolve in encounter order. Block granted
/// during that phase, and retained block, lasts through the next player turn.
RulesState step(const RulesState &state, const Action &action, ReplayLog &log);

/// Canonical little-endian encoding of the log for byte-identical comparisons.
std::string serialize_replay(const ReplayLog &log);

} // namespace rp
