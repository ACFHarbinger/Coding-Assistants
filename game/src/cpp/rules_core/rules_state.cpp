#include "rules_core/rules_state.hpp"

#include "rules_core/rng.hpp"

#include <array>
#include <climits>
#include <cstddef>
#include <cstdint>
#include <utility>

namespace rp {
namespace {

/// Per-step cap on threshold cascades (review P1-2). Past this, the step
/// emits ResolutionLimited and drops the rest. The queue is a fixed buffer so
/// the cascade does not allocate inside `step`.
constexpr int kMaxNestedResolutions = 16;
constexpr int kResolutionQueueCap = 64;

struct QueuedEffect {
	int def = 0;
	int effect_index = 0;
	bool retain = false;
	/// Selected enemy from the play that queued this threshold effect.
	int target_index = 0;
	/// Keep the face that supplied the queued effect, even if an earlier effect flips stance.
	Stance stance = Stance::Composure;
};

struct ResolutionBudget {
	std::array<QueuedEffect, kResolutionQueueCap> queue{};
	int head = 0;
	int tail = 0;
	int processed = 0;
	bool draining = false;
	bool stopped = false;
	/// PlayCard validates enemy selections. Other actions leave this false.
	bool check_targets = false;
	bool target_rejected = false;
	/// PlayCard's selected enemy. Copied onto each queued threshold effect.
	int selected_target = 0;
	/// True when `selected_target` named a living enemy before this play
	/// changed energy, the hand, or RNG. Meaningful only with `check_targets`.
	bool selected_alive_at_selection = false;
	/// True while resolving the card that just left the hand.
	bool in_play = false;
	/// Def of that played card. Exhaust skips the discard push when it matches.
	int played_def = -1;
	/// Def of the card whose effect is running.
	int resolving_def = -1;
	/// That card is two-faced. Model 3b reads this; it is unused when the bonus is 0.
	bool resolving_has_faces = false;
	/// Played card is removed from the fight instead of discarded.
	bool exhaust_source = false;

	int count() const {
		if (tail >= head) {
			return tail - head;
		}
		return kResolutionQueueCap - head + tail;
	}
};

void append_le32(std::string &out, std::int32_t value) {
	const auto bits = static_cast<std::uint32_t>(value);
	out.push_back(static_cast<char>(bits & 0xFFu));
	out.push_back(static_cast<char>((bits >> 8) & 0xFFu));
	out.push_back(static_cast<char>((bits >> 16) & 0xFFu));
	out.push_back(static_cast<char>((bits >> 24) & 0xFFu));
}

int clamp_int64(std::int64_t value) {
	if (value > static_cast<std::int64_t>(INT_MAX)) {
		return INT_MAX;
	}
	if (value < static_cast<std::int64_t>(INT_MIN)) {
		return INT_MIN;
	}
	return static_cast<int>(value);
}

int sat_add(int left, int right) {
	return clamp_int64(static_cast<std::int64_t>(left) + static_cast<std::int64_t>(right));
}

/// Block and HP pools stay in [0, INT_MAX].
int add_pool(int pool, int delta) {
	const std::int64_t next = static_cast<std::int64_t>(pool) + static_cast<std::int64_t>(delta);
	if (next < 0) {
		return 0;
	}
	if (next > static_cast<std::int64_t>(INT_MAX)) {
		return INT_MAX;
	}
	return static_cast<int>(next);
}

/// Difference of two pool values. Subtracting in int is undefined when `before`
/// is INT_MIN (the pool is outside [0, INT_MAX]).
int widened_sub(int after, int before) {
	const std::int64_t delta = static_cast<std::int64_t>(after) - static_cast<std::int64_t>(before);
	if (delta > static_cast<std::int64_t>(INT_MAX)) {
		return INT_MAX;
	}
	if (delta < static_cast<std::int64_t>(INT_MIN)) {
		return INT_MIN;
	}
	return static_cast<int>(delta);
}

bool condition_holds(const Condition &condition, const RulesState &state, Stance stance, int allure) {
	// Empty OR is false (rules-v0 §7 Q8). Empty AND stays true.
	if (condition.use_or) {
		for (const Condition &child : condition.children) {
			if (condition_holds(child, state, stance, allure)) {
				return true;
			}
		}
		return false;
	}
	if (!condition.children.empty()) {
		for (const Condition &child : condition.children) {
			if (!condition_holds(child, state, stance, allure)) {
				return false;
			}
		}
		return true;
	}
	if (condition.has_stance && stance != condition.stance) {
		return false;
	}
	if (condition.has_allure_min && allure < condition.allure_min) {
		return false;
	}
	if (condition.has_allure_max && allure > condition.allure_max) {
		return false;
	}
	if (condition.has_band && allure_band(state.catalog, allure) != condition.band) {
		return false;
	}
	if (condition.has_climax_fired && state.climax_fired != condition.climax_fired) {
		return false;
	}
	if (condition.has_no_hit_last_enemy_phase &&
			state.no_hit_last_enemy_phase != condition.no_hit_last_enemy_phase) {
		return false;
	}
	return true;
}

bool condition_holds(const Condition &condition, const RulesState &state) {
	return condition_holds(condition, state, state.stance, state.allure);
}

int eval_amount(const AmountExpr &amount, int allure, Stance stance) {
	std::int64_t value = static_cast<std::int64_t>(amount.base) +
			static_cast<std::int64_t>(amount.allure_scale) * static_cast<std::int64_t>(allure);
	if (stance == Stance::Abandon) {
		value += amount.stance_abandon_bonus;
	}
	return clamp_int64(value);
}

int eval_amount(const AmountExpr &amount, const RulesState &state) {
	return eval_amount(amount, state.allure, state.stance);
}

/// Next Allure after `delta`, clamped to [0, 10]. Does not draw RNG.
int allure_after(int old_value, int delta) {
	if (delta == 0) {
		return old_value;
	}
	std::int64_t next64 = static_cast<std::int64_t>(old_value) + static_cast<std::int64_t>(delta);
	if (next64 < kAllureMin) {
		next64 = kAllureMin;
	}
	if (next64 > kAllureMax) {
		next64 = kAllureMax;
	}
	return static_cast<int>(next64);
}

int stance_damage_bonus(const RulesState &state) {
	return state.stance == Stance::Abandon ? state.catalog.abandon_damage_bonus
										   : state.catalog.composure_damage_bonus;
}

int stance_block_bonus(const RulesState &state) {
	return state.stance == Stance::Abandon ? state.catalog.abandon_block_bonus
										   : state.catalog.composure_block_bonus;
}

int nonneg_sum3(int amount, int extra, int bonus) {
	const std::int64_t value = static_cast<std::int64_t>(amount) + static_cast<std::int64_t>(extra) +
			static_cast<std::int64_t>(bonus);
	if (value < 0) {
		return 0;
	}
	if (value > static_cast<std::int64_t>(INT_MAX)) {
		return INT_MAX;
	}
	return static_cast<int>(value);
}

/// Percent applies only while `turns` remains. -25 is 75% of `amount`.
int apply_percent(int amount, int percent, int turns) {
	if (turns <= 0 || amount <= 0) {
		return amount;
	}
	const std::int64_t factor = static_cast<std::int64_t>(100) + static_cast<std::int64_t>(percent);
	if (factor <= 0) {
		return 0;
	}
	if (factor > INT64_MAX / static_cast<std::int64_t>(amount)) {
		return INT_MAX;
	}
	const std::int64_t scaled = static_cast<std::int64_t>(amount) * factor / 100;
	if (scaled > static_cast<std::int64_t>(INT_MAX)) {
		return INT_MAX;
	}
	if (scaled < 0) {
		return 0;
	}
	return static_cast<int>(scaled);
}

void shuffle_pile(std::vector<CardInstance> &pile, SplitMix64 &rng) {
	for (std::size_t i = pile.size(); i > 1; --i) {
		const std::size_t j = static_cast<std::size_t>(rng.next() % i);
		std::swap(pile[i - 1], pile[j]);
	}
}

bool draw_one(RulesState &state, SplitMix64 &combat, ReplayLog &log) {
	if (state.draw_pile.empty()) {
		if (state.discard_pile.empty()) {
			return false;
		}
		state.draw_pile.swap(state.discard_pile);
		shuffle_pile(state.draw_pile, combat);
	}
	const CardInstance card = state.draw_pile.back();
	state.draw_pile.pop_back();
	state.hand.push_back(card);
	log.append(EventKind::CardDrawn, card.def);
	return true;
}

void draw_cards(RulesState &state, int count, SplitMix64 &combat, ReplayLog &log) {
	if (count < 0) {
		return;
	}
	for (int i = 0; i < count; ++i) {
		if (!draw_one(state, combat, log)) {
			break;
		}
	}
}

/// Damage left after expiring block, then retained block. Pools stay >= 0.
int absorb_block(int &expiring, int &retained, int amount) {
	if (amount < 0) {
		amount = 0;
	}
	int remaining = amount;
	auto take = [&](int &pool) {
		if (remaining <= 0 || pool <= 0) {
			return;
		}
		const int used = pool < remaining ? pool : remaining;
		pool -= used;
		remaining -= used;
	};
	take(expiring);
	take(retained);
	return remaining;
}

void wound_hp(int &hp, int hp_loss) {
	if (hp_loss <= 0) {
		return;
	}
	if (hp <= hp_loss) {
		hp = 0;
		return;
	}
	hp -= hp_loss;
}

void wound_player(RulesState &state, int amount) {
	const int hp_loss = absorb_block(state.block, state.retained_block, amount);
	wound_hp(state.player_hp, hp_loss);
}

void wound_enemy(RulesState &state, int target_index, int amount) {
	if (target_index < 0 || target_index >= static_cast<int>(state.enemies.size())) {
		return;
	}
	EnemyState &enemy = state.enemies[static_cast<std::size_t>(target_index)];
	const int hp_loss = absorb_block(enemy.block, enemy.retained_block, amount);
	wound_hp(enemy.hp, hp_loss);
}

void deal_damage(RulesState &state, int target_index, int amount, ReplayLog &log) {
	if (amount < 0) {
		amount = 0;
	}
	log.append(EventKind::DamageDealt, target_index, amount);
	wound_enemy(state, target_index, amount);
}

void deal_damage_player(RulesState &state, int amount, ReplayLog &log) {
	if (amount < 0) {
		amount = 0;
	}
	log.append(EventKind::DamageDealt, -1, amount);
	wound_player(state, amount);
}

int total_block(int expiring, int retained) {
	return clamp_int64(static_cast<std::int64_t>(expiring) + static_cast<std::int64_t>(retained));
}

void gain_block(int &expiring, int &retained, int amount, bool retain_block, int target, ReplayLog &log) {
	int &pool = retain_block ? retained : expiring;
	const int before = pool;
	pool = add_pool(pool, amount);
	const int applied = widened_sub(pool, before);
	log.append(EventKind::BlockGained, applied, total_block(expiring, retained), target);
}

bool effect_selects_enemy(const Effect &effect) {
	if (effect.target != TargetMode::SingleEnemy) {
		return false;
	}
	switch (effect.type) {
	case EffectType::Damage:
	case EffectType::Block:
	case EffectType::StatusDamageMod:
	case EffectType::StatusTick:
	case EffectType::RemoveBlock:
		return true;
	case EffectType::DrawCards:
	case EffectType::GainEnergy:
	case EffectType::Allure:
	case EffectType::FlipStance:
	case EffectType::Heal:
	case EffectType::Discard:
	case EffectType::Exhaust:
	case EffectType::FocusNextAttack:
	case EffectType::GainEnergyNextTurn:
		return false;
	}
	return false;
}

/// A selected enemy is usable only when the index names a living enemy.
bool living_selected_enemy(const RulesState &state, int target_index) {
	if (target_index < 0 || target_index >= static_cast<int>(state.enemies.size())) {
		return false;
	}
	return state.enemies[static_cast<std::size_t>(target_index)].hp > 0;
}

void apply_zone_triggers(RulesState &state, Trigger trigger, SplitMix64 &combat, ReplayLog &log,
		ResolutionBudget &budget);
void apply_effects(RulesState &state, const CardDef &card, Trigger trigger, int target_index,
		bool source_retain, SplitMix64 &combat, ReplayLog &log, ResolutionBudget &budget);
void apply_effect_body(RulesState &state, const Effect &effect, int target_index, bool source_retain,
		SplitMix64 &combat, ReplayLog &log, ResolutionBudget &budget);
void apply_allure_delta(RulesState &state, int delta, SplitMix64 &combat, ReplayLog &log,
		ResolutionBudget &budget, bool raw = false);

bool enqueue_effect(ResolutionBudget &budget, QueuedEffect effect) {
	if (budget.stopped) {
		return false;
	}
	const int next = (budget.tail + 1) % kResolutionQueueCap;
	if (next == budget.head) {
		return false;
	}
	budget.queue[static_cast<std::size_t>(budget.tail)] = effect;
	budget.tail = next;
	return true;
}

const std::vector<Effect>& active_card_effects(const CardDef &card, Stance stance) {
	if (card.has_faces) {
		return stance == Stance::Abandon ? card.abandon_face.effects : card.composure_face.effects;
	}
	return card.effects;
}

void enqueue_threshold_effects(RulesState &state, ReplayLog &log, ResolutionBudget &budget) {
	if (budget.stopped) {
		return;
	}
	for (const CardInstance &card : state.hand) {
		if (card.def < 0 || card.def >= static_cast<int>(state.catalog.cards.size())) {
			continue;
		}
		const CardDef &def = state.catalog.cards[static_cast<std::size_t>(card.def)];
		const std::vector<Effect> &effects = active_card_effects(def, state.stance);
		for (int index = 0; index < static_cast<int>(effects.size()); ++index) {
			const Effect &effect = effects[static_cast<std::size_t>(index)];
			if (effect.trigger != Trigger::OnThresholdCrossed) {
				continue;
			}
			if (effect.has_condition && !condition_holds(effect.condition, state)) {
				continue;
			}
			if (!enqueue_effect(budget, QueuedEffect{card.def, index, card.retain, budget.selected_target, state.stance})) {
				log.append(EventKind::ResolutionLimited, kMaxNestedResolutions, budget.count() + 1);
				budget.head = 0;
				budget.tail = 0;
				budget.stopped = true;
				return;
			}
		}
	}
}

void drain_resolutions(RulesState &state, SplitMix64 &combat, ReplayLog &log, ResolutionBudget &budget) {
	if (budget.draining || budget.stopped) {
		return;
	}
	budget.draining = true;
	while (budget.head != budget.tail) {
		if (budget.target_rejected) {
			break;
		}
		if (budget.processed >= kMaxNestedResolutions) {
			log.append(EventKind::ResolutionLimited, kMaxNestedResolutions, budget.count());
			budget.head = 0;
			budget.tail = 0;
			budget.stopped = true;
			break;
		}
		const QueuedEffect queued = budget.queue[static_cast<std::size_t>(budget.head)];
		budget.head = (budget.head + 1) % kResolutionQueueCap;
		budget.processed += 1;
		if (queued.def < 0 || queued.def >= static_cast<int>(state.catalog.cards.size())) {
			continue;
		}
		const CardDef &card = state.catalog.cards[static_cast<std::size_t>(queued.def)];
		const std::vector<Effect> &effects = active_card_effects(card, queued.stance);
		if (queued.effect_index < 0 ||
				queued.effect_index >= static_cast<int>(effects.size())) {
			continue;
		}
		budget.resolving_def = queued.def;
		budget.resolving_has_faces = card.has_faces;
		apply_effect_body(state, effects[static_cast<std::size_t>(queued.effect_index)],
				queued.target_index, queued.retain, combat, log, budget);
	}
	budget.draining = false;
}

void apply_status_mod(RulesState &state, TargetMode target, int target_index, int amount, int turns,
		SplitMix64 &combat, ReplayLog &log, bool tick) {
	auto apply_one = [&](int index) {
		if (!tick && turns > 0) {
			int *percent = nullptr;
			int *left = nullptr;
			if (index < 0) {
				percent = &state.damage_percent;
				left = &state.damage_percent_turns;
			} else if (index < static_cast<int>(state.enemies.size())) {
				EnemyState &enemy = state.enemies[static_cast<std::size_t>(index)];
				percent = &enemy.damage_percent;
				left = &enemy.damage_percent_turns;
			}
			if (percent != nullptr && left != nullptr) {
				*percent = sat_add(*percent, amount);
				if (turns > *left) {
					*left = turns;
				}
			}
			// a == 2 marks a timed percent (Weak). Flat mods stay a == 0.
			log.append(EventKind::StatusApplied, 2, amount, index);
			return;
		}
		int *slot = nullptr;
		if (index < 0) {
			slot = tick ? &state.tick_amount : &state.damage_mod;
		} else if (index < static_cast<int>(state.enemies.size())) {
			EnemyState &enemy = state.enemies[static_cast<std::size_t>(index)];
			slot = tick ? &enemy.tick : &enemy.damage_mod;
		}
		if (slot == nullptr) {
			log.append(EventKind::StatusApplied, tick ? 1 : 0, amount, index);
			return;
		}
		*slot = sat_add(*slot, amount);
		log.append(EventKind::StatusApplied, tick ? 1 : 0, amount, index);
	};
	switch (target) {
	case TargetMode::Self:
		apply_one(-1);
		break;
	case TargetMode::SingleEnemy:
		apply_one(target_index);
		break;
	case TargetMode::AllEnemies:
		for (int i = 0; i < static_cast<int>(state.enemies.size()); ++i) {
			apply_one(i);
		}
		break;
	case TargetMode::RandomEnemy:
		if (!state.enemies.empty()) {
			const int picked = static_cast<int>(combat.next() % state.enemies.size());
			apply_one(picked);
		}
		break;
	case TargetMode::FrontEnemy:
		if (!state.enemies.empty()) {
			apply_one(0);
		}
		break;
	}
}

void apply_block_effect(RulesState &state, TargetMode target, int target_index, int gained, bool source_retain,
		SplitMix64 &combat, ReplayLog &log) {
	auto apply_one = [&](int index) {
		if (index < 0) {
			gain_block(state.block, state.retained_block, gained, source_retain, -1, log);
			return;
		}
		if (index >= static_cast<int>(state.enemies.size())) {
			return;
		}
		EnemyState &enemy = state.enemies[static_cast<std::size_t>(index)];
		gain_block(enemy.block, enemy.retained_block, gained, source_retain, index, log);
	};
	switch (target) {
	case TargetMode::Self:
		apply_one(-1);
		break;
	case TargetMode::SingleEnemy:
		apply_one(target_index);
		break;
	case TargetMode::AllEnemies:
		for (int i = 0; i < static_cast<int>(state.enemies.size()); ++i) {
			apply_one(i);
		}
		break;
	case TargetMode::RandomEnemy:
		if (!state.enemies.empty()) {
			const int picked = static_cast<int>(combat.next() % state.enemies.size());
			apply_one(picked);
		}
		break;
	case TargetMode::FrontEnemy:
		if (!state.enemies.empty()) {
			apply_one(0);
		}
		break;
	}
}

void remove_block_pools(int &expiring, int &retained, int amount, int target, ReplayLog &log) {
	if (amount < 0) {
		amount = 0;
	}
	int removed = 0;
	auto take = [&](int &pool) {
		if (removed >= amount || pool <= 0) {
			return;
		}
		const int used = pool < (amount - removed) ? pool : (amount - removed);
		pool -= used;
		removed += used;
	};
	take(expiring);
	take(retained);
	log.append(EventKind::BlockRemoved, removed, target, total_block(expiring, retained));
}

void remove_block(RulesState &state, TargetMode target, int target_index, int amount, SplitMix64 &combat,
		ReplayLog &log) {
	auto apply_one = [&](int index) {
		if (index < 0) {
			remove_block_pools(state.block, state.retained_block, amount, -1, log);
			return;
		}
		if (index >= static_cast<int>(state.enemies.size())) {
			return;
		}
		EnemyState &enemy = state.enemies[static_cast<std::size_t>(index)];
		remove_block_pools(enemy.block, enemy.retained_block, amount, index, log);
	};
	switch (target) {
	case TargetMode::Self:
		apply_one(-1);
		break;
	case TargetMode::SingleEnemy:
		apply_one(target_index);
		break;
	case TargetMode::AllEnemies:
		for (int i = 0; i < static_cast<int>(state.enemies.size()); ++i) {
			apply_one(i);
		}
		break;
	case TargetMode::RandomEnemy:
		if (!state.enemies.empty()) {
			const int picked = static_cast<int>(combat.next() % state.enemies.size());
			apply_one(picked);
		}
		break;
	case TargetMode::FrontEnemy:
		if (!state.enemies.empty()) {
			apply_one(0);
		}
		break;
	}
}

void apply_effect_body(RulesState &state, const Effect &effect, int target_index, bool source_retain,
		SplitMix64 &combat, ReplayLog &log, ResolutionBudget &budget) {
	// Target validity is fixed at selection, before this play mutates state.
	// An enemy that was already missing or dead rejects the play. An enemy
	// that dies during resolution fizzles this effect and the play continues.
	if (budget.check_targets && effect_selects_enemy(effect)) {
		if (!budget.selected_alive_at_selection) {
			budget.target_rejected = true;
			return;
		}
		if (!living_selected_enemy(state, target_index)) {
			log.append(EventKind::TargetDefeated, target_index);
			return;
		}
	}
	const int amount = eval_amount(effect.amount, state);
	switch (effect.type) {
	case EffectType::Damage: {
		const int focus = state.focus_next_attack > 0 ? state.focus_next_attack : 0;
		state.focus_next_attack = 0;
		int passive = stance_damage_bonus(state);
		const int match = hook_match_bonus(state.catalog, state.allure, state.stance, budget.resolving_has_faces);
		if (match != 0) {
			passive = nonneg_sum3(passive, match, 0);
		}
		int damage = nonneg_sum3(amount, state.damage_mod, passive);
		damage = nonneg_sum3(damage, focus, 0);
		damage = apply_percent(damage, state.damage_percent, state.damage_percent_turns);
		if (effect.target == TargetMode::AllEnemies) {
			for (int i = 0; i < static_cast<int>(state.enemies.size()); ++i) {
				deal_damage(state, i, damage, log);
			}
			if (state.enemies.empty()) {
				deal_damage(state, 0, damage, log);
			}
		} else if (effect.target == TargetMode::RandomEnemy && !state.enemies.empty()) {
			const int picked = static_cast<int>(combat.next() % state.enemies.size());
			deal_damage(state, picked, damage, log);
		} else if (effect.target == TargetMode::FrontEnemy) {
			deal_damage(state, 0, damage, log);
		} else if (effect.target == TargetMode::Self) {
			deal_damage_player(state, damage, log);
		} else {
			deal_damage(state, target_index, damage, log);
		}
		break;
	}
	case EffectType::Block: {
		int passive = stance_block_bonus(state);
		const int match = hook_match_bonus(state.catalog, state.allure, state.stance, budget.resolving_has_faces);
		if (match != 0) {
			passive = nonneg_sum3(passive, match, 0);
		}
		const int gained = nonneg_sum3(amount, 0, passive);
		apply_block_effect(state, effect.target, target_index, gained, source_retain, combat, log);
		break;
	}
	case EffectType::DrawCards:
		draw_cards(state, amount, combat, log);
		break;
	case EffectType::GainEnergy:
		state.energy = add_pool(state.energy, amount);
		log.append(EventKind::EnergyReset, state.energy);
		break;
	case EffectType::Allure:
		apply_allure_delta(state, amount, combat, log, budget);
		break;
	case EffectType::FlipStance: {
		const Stance from = state.stance;
		const Stance to = effect.has_target_stance
				? effect.target_stance
				: (from == Stance::Composure ? Stance::Abandon : Stance::Composure);
		if (from != to) {
			const HookRules &hook = state.catalog.hook;
			if (hook.flip_cost > 0) {
				const bool free = hook.first_flip_free && !state.hook_flip_used;
				if (!free) {
					const int pay = state.allure < hook.flip_cost ? state.allure : hook.flip_cost;
					if (pay > 0) {
						// Raw: a Model 2 loss multiplier must not scale a flip cost.
						apply_allure_delta(state, -pay, combat, log, budget, true);
					}
				}
				state.hook_flip_used = true;
			}
			state.stance = to;
			log.append(EventKind::StanceFlipped, static_cast<int>(from), static_cast<int>(state.stance));
		}
		break;
	}
	case EffectType::StatusDamageMod:
		apply_status_mod(state, effect.target, target_index, amount, effect.turns, combat, log, false);
		break;
	case EffectType::StatusTick:
		apply_status_mod(state, effect.target, target_index, amount, 0, combat, log, true);
		break;
	case EffectType::Heal: {
		const int requested = amount > 0 ? amount : 0;
		int room = state.player_hp_max - state.player_hp;
		if (room < 0) {
			room = 0;
		}
		const int applied = requested < room ? requested : room;
		state.player_hp = add_pool(state.player_hp, applied);
		log.append(EventKind::Healed, applied, state.player_hp);
		break;
	}
	case EffectType::Discard: {
		int count = amount > 0 ? amount : 0;
		while (count > 0 && !state.hand.empty()) {
			const CardInstance discarded = state.hand.back();
			state.hand.pop_back();
			state.discard_pile.push_back(discarded);
			log.append(EventKind::CardDiscarded, discarded.def);
			--count;
		}
		break;
	}
	case EffectType::Exhaust: {
		log.append(EventKind::CardExhausted, budget.resolving_def);
		if (budget.in_play && budget.resolving_def == budget.played_def) {
			budget.exhaust_source = true;
			break;
		}
		for (int i = static_cast<int>(state.hand.size()) - 1; i >= 0; --i) {
			if (state.hand[static_cast<std::size_t>(i)].def != budget.resolving_def) {
				continue;
			}
			state.hand.erase(state.hand.begin() + i);
			break;
		}
		break;
	}
	case EffectType::FocusNextAttack: {
		const int bonus = amount > 0 ? amount : 0;
		state.focus_next_attack = sat_add(state.focus_next_attack, bonus);
		log.append(EventKind::StatusApplied, 4, bonus, state.focus_next_attack);
		break;
	}
	case EffectType::RemoveBlock:
		remove_block(state, effect.target, target_index, amount > 0 ? amount : 0, combat, log);
		break;
	case EffectType::GainEnergyNextTurn: {
		const int bonus = amount > 0 ? amount : 0;
		if (bonus > 0) {
			state.pending_energy = add_pool(state.pending_energy, bonus);
		}
		log.append(EventKind::EnergyReserved, bonus, state.pending_energy);
		break;
	}
	}
}

void apply_effects(RulesState &state, const CardDef &card, Trigger trigger, int target_index,
		bool source_retain, SplitMix64 &combat, ReplayLog &log, ResolutionBudget &budget) {
	const std::vector<Effect> &effects = active_card_effects(card, state.stance);
	for (const Effect &effect : effects) {
		if (budget.target_rejected) {
			return;
		}
		if (effect.trigger != trigger) {
			continue;
		}
		if (effect.has_condition && !condition_holds(effect.condition, state)) {
			continue;
		}
		// A nested threshold drain may resolve another card. Restore this card's flag.
		budget.resolving_has_faces = card.has_faces;
		apply_effect_body(state, effect, target_index, source_retain, combat, log, budget);
	}
}

void apply_zone_triggers(RulesState &state, Trigger trigger, SplitMix64 &combat, ReplayLog &log,
		ResolutionBudget &budget) {
	const std::vector<CardInstance> snapshot = state.hand;
	for (const CardInstance &card : snapshot) {
		if (card.def < 0 || card.def >= static_cast<int>(state.catalog.cards.size())) {
			continue;
		}
		budget.resolving_def = card.def;
		apply_effects(state, state.catalog.cards[static_cast<std::size_t>(card.def)], trigger, 0,
				card.retain, combat, log, budget);
	}
}

void apply_allure_delta(RulesState &state, int delta, SplitMix64 &combat, ReplayLog &log,
		ResolutionBudget &budget, bool raw) {
	if (!raw) {
		delta = scale_hook_delta(delta, state.catalog.hook, state.stance);
	}
	if (delta == 0) {
		return;
	}
	const int old_value = state.allure;
	// Allure outside 0..10 is rejected before step. Do not walk the meter from
	// INT_MIN: `old_value - 1` would overflow.
	if (old_value < kAllureMin || old_value > kAllureMax) {
		return;
	}
	const int next = allure_after(old_value, delta);
	if (next == old_value) {
		return;
	}
	state.allure = next;
	log.append(EventKind::MeterChanged, old_value, next);
	auto cross = [&](int from_value, int to_value) {
		const AllureBand from = allure_band(state.catalog, from_value);
		const AllureBand to = allure_band(state.catalog, to_value);
		if (from == to) {
			return;
		}
		log.append(EventKind::AllureThresholdCrossed, static_cast<int>(from), static_cast<int>(to));
		enqueue_threshold_effects(state, log, budget);
	};
	if (next > old_value) {
		for (int value = old_value; value < next; ++value) {
			cross(value, value + 1);
		}
	} else {
		for (int value = old_value; value > next; --value) {
			cross(value, value - 1);
		}
	}
	const bool reached_cap = next == kAllureMax && old_value < kAllureMax;
	if (reached_cap) {
		int armed = 0;
		for (EnemyState &enemy : state.enemies) {
			if (enemy.hp <= 0) {
				continue;
			}
			enemy.skip_next_intent = true;
			++armed;
		}
		state.climax_fired = true;
		// `a` is how many living enemies will skip. `b` is the meter after the drop.
		log.append(EventKind::Climax, armed, kClimaxAllure);
	}
	drain_resolutions(state, combat, log, budget);
	// Drop after cascades so a threshold effect still sees Allure 10. If a cascade
	// already moved the meter, leave that result.
	if (reached_cap && state.allure == kAllureMax) {
		// The drop from 10 to 5 is a system action. Model 2 does not scale it.
		apply_allure_delta(state, kClimaxAllure - kAllureMax, combat, log, budget, true);
	}
}

void fire_ticks(RulesState &state, ReplayLog &log) {
	if (state.tick_amount != 0) {
		const int applied = state.tick_amount > 0 ? state.tick_amount : 0;
		if (applied > 0) {
			wound_player(state, applied);
		}
		log.append(EventKind::TickFired, -1, state.tick_amount);
	}
	for (int i = 0; i < static_cast<int>(state.enemies.size()); ++i) {
		EnemyState &enemy = state.enemies[static_cast<std::size_t>(i)];
		if (enemy.tick == 0 || enemy.hp <= 0) {
			continue;
		}
		const int applied = enemy.tick > 0 ? enemy.tick : 0;
		if (applied > 0) {
			const int hp_loss = absorb_block(enemy.block, enemy.retained_block, applied);
			wound_hp(enemy.hp, hp_loss);
		}
		log.append(EventKind::TickFired, i, enemy.tick);
	}
}

void start_turn(RulesState &state, SplitMix64 &combat, ReplayLog &log, ResolutionBudget &budget) {
	if (state.player_phase) {
		return;
	}
	state.hook_flip_used = false;
	state.player_phase = true;
	log.append(EventKind::TurnStarted, state.turn);
	// Player expiring block only. Enemy expiring block clears at the start of
	// the enemy phase (rules-v0 §7 item 21). retained_block is kept.
	if (state.block > 0) {
		log.append(EventKind::BlockExpired, state.block);
		state.block = 0;
	}
	const int bonus = state.pending_energy;
	state.pending_energy = 0;
	const int granted = add_pool(state.catalog.energy_per_turn, bonus);
	if (state.energy != granted) {
		log.append(EventKind::EnergyReset, granted);
	}
	state.energy = granted;
	fire_ticks(state, log);
	draw_cards(state, state.catalog.draw_per_turn, combat, log);
	apply_zone_triggers(state, Trigger::OnTurnStart, combat, log, budget);
}

/// Subtract `cost` from the energy pool. Compares in a wide type and does not
/// negate `cost` (negating INT_MIN is undefined). The pool stays in [0, INT_MAX].
int energy_after_spend(int energy, int cost) {
	const std::int64_t next = static_cast<std::int64_t>(energy) - static_cast<std::int64_t>(cost);
	if (next < 0) {
		return 0;
	}
	if (next > static_cast<std::int64_t>(INT_MAX)) {
		return INT_MAX;
	}
	return static_cast<int>(next);
}

/// Plays `instance` on `state`. Returns false when a selected enemy is missing
/// or dead. The caller discards `state` in that case.
bool resolve_play(RulesState &state, const Action &action, const CardInstance &instance,
		SplitMix64 &combat, ReplayLog &log, ResolutionBudget &budget) {
	const CardDef &card = state.catalog.cards[static_cast<std::size_t>(instance.def)];
	const int cost = effective_card_cost(card, state.stance);
	state.energy = energy_after_spend(state.energy, cost);
	log.append(EventKind::EnergySpent, cost, state.energy);
	state.hand.erase(state.hand.begin() + action.hand_index);
	log.append(EventKind::CardPlayed, instance.def, action.target_index);
	budget.in_play = true;
	budget.played_def = instance.def;
	budget.resolving_def = instance.def;
	budget.exhaust_source = false;
	apply_effects(state, card, Trigger::OnPlay, action.target_index, instance.retain, combat, log, budget);
	if (budget.target_rejected) {
		return false;
	}
	if (!budget.exhaust_source) {
		state.discard_pile.push_back(instance);
	}
	return true;
}

void play_card(RulesState &state, const Action &action, SplitMix64 &combat, ReplayLog &log,
		ResolutionBudget &budget) {
	if (!state.player_phase) {
		return;
	}
	if (action.hand_index < 0 || action.hand_index >= static_cast<int>(state.hand.size())) {
		return;
	}
	const CardInstance instance = state.hand[static_cast<std::size_t>(action.hand_index)];
	if (instance.def < 0 || instance.def >= static_cast<int>(state.catalog.cards.size())) {
		return;
	}
	const CardDef &played = state.catalog.cards[static_cast<std::size_t>(instance.def)];
	if (hook_face_locked(state.catalog, state.allure, state.stance, played.has_faces)) {
		log.append(EventKind::ActionRejected, action.hand_index, action.target_index);
		return;
	}
	const int cost = effective_card_cost(played, state.stance);
	const bool can_pay = state.energy >= cost;

	// Dry run on a copy, including threshold cascades. It validates selection
	// and cascade targeting only: `selected_alive_at_selection` is the enemy
	// as chosen, before energy, the hand, or RNG change. A death during the
	// run fizzles later effects instead of rejecting the play. The copy uses
	// the same RNG counter. On success that copy becomes the step result, so
	// the replay records one run's draws. On a bad selection the copy is dropped.
	RulesState trial = state;
	SplitMix64 trial_combat = combat;
	budget = ResolutionBudget{};
	budget.check_targets = true;
	budget.selected_target = action.target_index;
	budget.selected_alive_at_selection = living_selected_enemy(state, action.target_index);
	const std::size_t log_mark = log.events.size();
	const bool accepted = resolve_play(trial, action, instance, trial_combat, log, budget);
	if (!accepted) {
		log.events.resize(log_mark);
		log.append(EventKind::ActionRejected, action.hand_index, action.target_index);
		return;
	}
	if (!can_pay) {
		log.events.resize(log_mark);
		return;
	}
	state = std::move(trial);
	combat = trial_combat;
}

void show_intent_at(EnemyState &enemy, int index) {
	if (enemy.intent_cycle.empty()) {
		return;
	}
	const int size = static_cast<int>(enemy.intent_cycle.size());
	if (size <= 0) {
		return;
	}
	int wrapped = index % size;
	if (wrapped < 0) {
		wrapped += size;
	}
	enemy.intent_index = wrapped;
	const std::vector<IntentAction> &step = enemy.intent_cycle[static_cast<std::size_t>(wrapped)];
	if (step.empty()) {
		return;
	}
	enemy.intent = step.front().kind;
	enemy.intent_amount = step.front().amount;
	enemy.intent_times = step.front().times < 1 ? 1 : step.front().times;
}

const std::vector<IntentAction> *cycle_step(const EnemyState &enemy, int turn) {
	if (enemy.intent_cycle.empty()) {
		return nullptr;
	}
	const int size = static_cast<int>(enemy.intent_cycle.size());
	int wrapped = turn % size;
	if (wrapped < 0) {
		wrapped += size;
	}
	return &enemy.intent_cycle[static_cast<std::size_t>(wrapped)];
}

int attack_amount(const IntentAction &action, const EnemyState &enemy) {
	int amount = action.amount > 0 ? action.amount : 0;
	const std::int64_t scaled = static_cast<std::int64_t>(amount) + static_cast<std::int64_t>(enemy.damage_mod);
	if (scaled < 0) {
		amount = 0;
	} else if (scaled > static_cast<std::int64_t>(INT_MAX)) {
		amount = INT_MAX;
	} else {
		amount = static_cast<int>(scaled);
	}
	return apply_percent(amount, enemy.damage_percent, enemy.damage_percent_turns);
}

void apply_weak_to_player(RulesState &state, ReplayLog &log) {
	state.damage_percent = sat_add(state.damage_percent, kWeakPercent);
	if (state.damage_percent_turns < kWeakTurns) {
		state.damage_percent_turns = kWeakTurns;
	}
	log.append(EventKind::StatusApplied, 2, kWeakPercent, -1);
}

void tick_percent(int &percent, int &turns) {
	if (turns <= 0) {
		return;
	}
	--turns;
	if (turns == 0) {
		percent = 0;
	}
}

void execute_intent_action(RulesState &state, EnemyState &enemy, int index, const IntentAction &action,
		ReplayLog &log) {
	const int times = action.times < 1 ? 1 : action.times;
	switch (action.kind) {
	case IntentKind::Attack:
		for (int hit = 0; hit < times; ++hit) {
			const int amount = attack_amount(action, enemy);
			wound_player(state, amount);
			log.append(EventKind::EnemyResolved, index, static_cast<int>(IntentKind::Attack), amount);
		}
		break;
	case IntentKind::Block:
		for (int hit = 0; hit < times; ++hit) {
			const int before = enemy.block;
			enemy.block = add_pool(enemy.block, action.amount);
			const int applied = widened_sub(enemy.block, before);
			log.append(EventKind::EnemyResolved, index, static_cast<int>(IntentKind::Block), applied);
		}
		break;
	case IntentKind::Weak:
		for (int hit = 0; hit < times; ++hit) {
			apply_weak_to_player(state, log);
		}
		log.append(EventKind::EnemyResolved, index, static_cast<int>(IntentKind::Weak), kWeakTurns);
		break;
	case IntentKind::Charge:
		log.append(EventKind::EnemyResolved, index, static_cast<int>(IntentKind::Charge), 0);
		break;
	case IntentKind::None:
		break;
	}
}

/// Aster's exam table. Composure ended last turn: Block 10 and Weak.
/// Abandon: Attack 9 twice. Replaces the cycle so the next enemy step is that row.
void publish_reflection(EnemyState &enemy, Stance ended) {
	enemy.intent_cycle.clear();
	if (ended == Stance::Abandon) {
		enemy.intent_cycle.push_back({IntentAction{IntentKind::Attack, 9, 2}});
	} else {
		enemy.intent_cycle.push_back({
				IntentAction{IntentKind::Block, 10, 1},
				IntentAction{IntentKind::Weak, 0, 1},
		});
	}
	enemy.intent_index = 0;
	const IntentAction &shown = enemy.intent_cycle.front().front();
	enemy.intent = shown.kind;
	enemy.intent_amount = shown.amount;
	enemy.intent_times = shown.times < 1 ? 1 : shown.times;
}

void resolve_enemies(RulesState &state, ReplayLog &log) {
	const int hp_before = state.player_hp;
	for (int i = 0; i < static_cast<int>(state.enemies.size()); ++i) {
		EnemyState &enemy = state.enemies[static_cast<std::size_t>(i)];
		// Start of this enemy's turn (rules-v0 §7 item 21): expiring block from
		// the previous enemy phase is removed. Block granted by the intent
		// below, and any retained_block, stays through the player's next turn.
		if (enemy.block > 0) {
			log.append(EventKind::BlockExpired, enemy.block, i, 1);
			enemy.block = 0;
		}
		if (enemy.hp <= 0) {
			show_intent_at(enemy, state.turn + 1);
			continue;
		}
		const std::vector<IntentAction> *step = cycle_step(enemy, state.turn);
		IntentAction single;
		if (step == nullptr) {
			single.kind = enemy.intent;
			single.amount = enemy.intent_amount > 0 ? enemy.intent_amount : 0;
			single.times = enemy.intent_times < 1 ? 1 : enemy.intent_times;
		}
		const bool absorb_skip = enemy.skip_next_intent && enemy.brace && !enemy.brace_spent;
		if (enemy.skip_next_intent && !absorb_skip) {
			enemy.skip_next_intent = false;
			const int kind = step == nullptr || step->empty()
					? static_cast<int>(single.kind)
					: static_cast<int>(step->front().kind);
			log.append(EventKind::IntentSkipped, i, kind);
		} else {
			if (absorb_skip) {
				enemy.skip_next_intent = false;
				enemy.brace_spent = true;
			}
			if (step == nullptr) {
				execute_intent_action(state, enemy, i, single, log);
			} else {
				for (const IntentAction &action : *step) {
					execute_intent_action(state, enemy, i, action, log);
				}
			}
		}
		tick_percent(enemy.damage_percent, enemy.damage_percent_turns);
		show_intent_at(enemy, state.turn + 1);
		if (enemy.reflect_stance) {
			publish_reflection(enemy, state.stance);
		}
	}
	state.no_hit_last_enemy_phase = state.player_hp == hp_before;
}

void end_turn(RulesState &state, SplitMix64 &combat, ReplayLog &log, ResolutionBudget &budget) {
	if (state.turn == INT_MAX) {
		log.append(EventKind::StateRejected, kRejectTurn);
		return;
	}
	if (state.player_phase) {
		apply_zone_triggers(state, Trigger::OnTurnEnd, combat, log, budget);
		std::size_t write = 0;
		for (std::size_t read = 0; read < state.hand.size(); ++read) {
			const CardInstance instance = state.hand[read];
			bool retain = instance.retain;
			if (!retain && instance.def >= 0 && instance.def < static_cast<int>(state.catalog.cards.size())) {
				const CardDef &card = state.catalog.cards[static_cast<std::size_t>(instance.def)];
				if (card.has_faces) {
					const CardFaceDef &face = (state.stance == Stance::Abandon) ? card.abandon_face : card.composure_face;
					if (face.retain) {
						retain = true;
					}
				}
			}
			if (retain) {
				state.hand[write] = instance;
				++write;
			} else {
				state.discard_pile.push_back(instance);
				log.append(EventKind::CardDiscarded, instance.def);
			}
		}
		state.hand.resize(write);
		if (state.focus_next_attack != 0) {
			log.append(EventKind::StatusApplied, 4, 0, -1);
			state.focus_next_attack = 0;
		}
		// The player turn is over, so a timed percent on the player counts it.
		// Enemy Weak applied below starts on the following player turn.
		tick_percent(state.damage_percent, state.damage_percent_turns);
		resolve_enemies(state, log);
		state.player_phase = false;
	}
	// Checked increment. turn == INT_MAX already returned with state unchanged.
	const std::int64_t advanced = static_cast<std::int64_t>(state.turn) + 1;
	state.turn = static_cast<int>(advanced);
	(void)combat.next();
	log.append(EventKind::TurnEnded, state.turn);
}

CardInstance instance_from_def(const CardCatalog &catalog, int def) {
	CardInstance instance;
	instance.def = def;
	if (def >= 0 && def < static_cast<int>(catalog.cards.size())) {
		instance.retain = catalog.cards[static_cast<std::size_t>(def)].retain;
	}
	return instance;
}

/// 0 when the snapshot is inside the documented ranges (see `step`).
int snapshot_reject_code(const RulesState &state) {
	if (state.turn < 0) {
		return kRejectTurn;
	}
	if (state.allure < kAllureMin || state.allure > kAllureMax) {
		return kRejectAllure;
	}
	auto bad_pool = [](int value) { return value < 0; };
	if (bad_pool(state.energy) || bad_pool(state.block) || bad_pool(state.retained_block) ||
			bad_pool(state.player_hp)) {
		return kRejectPool;
	}
	if (state.stance != Stance::Composure && state.stance != Stance::Abandon) {
		return kRejectField;
	}
	if (state.catalog.cards.size() > static_cast<std::size_t>(INT_MAX)) {
		return kRejectField;
	}
	const int card_count = static_cast<int>(state.catalog.cards.size());
	auto bad_pile = [&](const std::vector<CardInstance> &pile) {
		for (const CardInstance &card : pile) {
			if (card.def < 0 || card.def >= card_count) {
				return true;
			}
		}
		return false;
	};
	if (bad_pile(state.hand) || bad_pile(state.draw_pile) || bad_pile(state.discard_pile)) {
		return kRejectField;
	}
	for (const EnemyState &enemy : state.enemies) {
		if (bad_pool(enemy.hp) || bad_pool(enemy.block) || bad_pool(enemy.retained_block)) {
			return kRejectPool;
		}
		const int intent = static_cast<int>(enemy.intent);
		if (intent < static_cast<int>(IntentKind::None) ||
				intent > static_cast<int>(IntentKind::Charge)) {
			return kRejectField;
		}
		if (enemy.intent_times < 1 || enemy.intent_index < 0 || enemy.damage_percent_turns < 0) {
			return kRejectField;
		}
		if (!enemy.intent_cycle.empty() &&
				enemy.intent_index >= static_cast<int>(enemy.intent_cycle.size())) {
			return kRejectField;
		}
		for (const std::vector<IntentAction> &step : enemy.intent_cycle) {
			if (step.empty()) {
				return kRejectField;
			}
			for (const IntentAction &action : step) {
				const int kind = static_cast<int>(action.kind);
				if (kind < static_cast<int>(IntentKind::None) ||
						kind > static_cast<int>(IntentKind::Charge) || action.times < 1 ||
						action.amount < 0) {
					return kRejectField;
				}
			}
		}
	}
	if (state.player_hp_max < 0 || state.pending_energy < 0 || state.focus_next_attack < 0 ||
			state.damage_percent_turns < 0) {
		return kRejectField;
	}
	return 0;
}

} // namespace

RulesState make_state(std::uint64_t seed) {
	SplitMix64 master(seed);
	RulesState state;
	state.combat_rng = master.next();
	state.reward_rng = master.next();
	state.allure = 0;
	// TODO(rules-v0 §7 item 17): loadout may choose starting stance; until it
	// exists, stance A (Composure) is fixed at encounter start.
	state.stance = Stance::Composure;
	// TODO(rules-v0 §7 item 2): energy-banking artifact or relic list. Energy
	// resets each turn until those items exist.
	// TODO(rules-v0 §7 item 20): owner to name the remaining 7 shared primitives.
	return state;
}

RulesState make_encounter(std::uint64_t seed, const CardCatalog &catalog, const EncounterDef &encounter) {
	RulesState state = make_state(seed, catalog);
	state.player_hp = encounter.player_hp;
	state.player_hp_max = encounter.player_hp;
	SplitMix64 combat(state.combat_rng);
	shuffle_pile(state.draw_pile, combat);
	state.combat_rng = combat.state();
	state.enemies.reserve(encounter.enemies.size());
	for (const EncounterEnemy &enemy_def : encounter.enemies) {
		EnemyState enemy;
		enemy.hp = enemy_def.hp;
		enemy.intent = enemy_def.intent;
		enemy.intent_amount = enemy_def.intent_amount;
		enemy.intent_times = enemy_def.intent_times < 1 ? 1 : enemy_def.intent_times;
		enemy.intent_cycle = enemy_def.intent_cycle;
		enemy.intent_index = 0;
		state.enemies.push_back(enemy);
	}
	return state;
}

RulesState make_state(std::uint64_t seed, CardCatalog catalog) {
	RulesState state = make_state(seed);
	state.catalog = std::move(catalog);
	state.draw_pile.reserve(state.catalog.starting_deck.size());
	for (auto it = state.catalog.starting_deck.rbegin(); it != state.catalog.starting_deck.rend(); ++it) {
		state.draw_pile.push_back(instance_from_def(state.catalog, *it));
	}
	const std::int64_t draw_slots = state.catalog.draw_per_turn > 0
			? static_cast<std::int64_t>(state.catalog.draw_per_turn)
			: 0;
	state.hand.reserve(static_cast<std::size_t>(draw_slots + kHandReserveSlack));
	state.discard_pile.reserve(state.catalog.starting_deck.size());
	return state;
}

RulesState step(const RulesState &state, const Action &action, ReplayLog &log) {
	const int reject = snapshot_reject_code(state);
	if (reject != 0) {
		log.append(EventKind::StateRejected, reject);
		return state;
	}
	RulesState next = state;
	SplitMix64 combat(next.combat_rng);
	ResolutionBudget budget;
	switch (action.kind) {
	case ActionKind::StartTurn:
		start_turn(next, combat, log, budget);
		break;
	case ActionKind::PlayCard:
		play_card(next, action, combat, log, budget);
		break;
	case ActionKind::EndTurn:
		end_turn(next, combat, log, budget);
		break;
	case ActionKind::None:
		break;
	}
	next.combat_rng = combat.state();
	return next;
}

std::string serialize_replay(const ReplayLog &log) {
	std::string out;
	out.reserve(log.events.size() * 13);
	for (const ReplayEvent &event : log.events) {
		out.push_back(static_cast<char>(static_cast<std::uint8_t>(event.kind)));
		append_le32(out, event.a);
		append_le32(out, event.b);
		append_le32(out, event.c);
	}
	return out;
}

} // namespace rp
