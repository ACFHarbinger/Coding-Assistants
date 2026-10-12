#include "rules_core/rules_state.hpp"

#include "rules_core/rng.hpp"

#include <algorithm>
#include <cstddef>
#include <utility>

namespace rp {
namespace {

void append_le32(std::string &out, std::int32_t value) {
	const auto bits = static_cast<std::uint32_t>(value);
	out.push_back(static_cast<char>(bits & 0xFFu));
	out.push_back(static_cast<char>((bits >> 8) & 0xFFu));
	out.push_back(static_cast<char>((bits >> 16) & 0xFFu));
	out.push_back(static_cast<char>((bits >> 24) & 0xFFu));
}

bool condition_holds(const Condition &condition, const RulesState &state) {
	if (!condition.children.empty()) {
		if (condition.use_or) {
			for (const Condition &child : condition.children) {
				if (condition_holds(child, state)) {
					return true;
				}
			}
			return false;
		}
		for (const Condition &child : condition.children) {
			if (!condition_holds(child, state)) {
				return false;
			}
		}
		return true;
	}
	if (condition.has_stance && state.stance != condition.stance) {
		return false;
	}
	if (condition.has_allure_min && state.allure < condition.allure_min) {
		return false;
	}
	if (condition.has_allure_max && state.allure > condition.allure_max) {
		return false;
	}
	if (condition.has_band && allure_band(state.catalog, state.allure) != condition.band) {
		return false;
	}
	return true;
}

int eval_amount(const AmountExpr &amount, const RulesState &state) {
	int value = amount.base + amount.allure_scale * state.allure;
	if (state.stance == Stance::Abandon) {
		value += amount.stance_abandon_bonus;
	}
	return value;
}

int stance_damage_bonus(const RulesState &state) {
	return state.stance == Stance::Abandon ? state.catalog.abandon_damage_bonus
										   : state.catalog.composure_damage_bonus;
}

int stance_block_bonus(const RulesState &state) {
	return state.stance == Stance::Abandon ? state.catalog.abandon_block_bonus
										   : state.catalog.composure_block_bonus;
}

void shuffle_pile(std::vector<int> &pile, SplitMix64 &rng) {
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
	const int card = state.draw_pile.back();
	state.draw_pile.pop_back();
	state.hand.push_back(card);
	log.append(EventKind::CardDrawn, card);
	return true;
}

void draw_cards(RulesState &state, int count, SplitMix64 &combat, ReplayLog &log) {
	for (int i = 0; i < count; ++i) {
		if (!draw_one(state, combat, log)) {
			break;
		}
	}
}

void apply_zone_triggers(RulesState &state, Trigger trigger, SplitMix64 &combat, ReplayLog &log);

void apply_allure_delta(RulesState &state, int delta, SplitMix64 &combat, ReplayLog &log) {
	if (delta == 0) {
		return;
	}
	const int old_value = state.allure;
	int next = old_value + delta;
	if (next < 0) {
		next = 0;
	}
	if (next > 10) {
		next = 10;
	}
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
		apply_zone_triggers(state, Trigger::OnThresholdCrossed, combat, log);
	};
	if (next > old_value) {
		for (int value = old_value + 1; value <= next; ++value) {
			cross(value - 1, value);
		}
	} else {
		for (int value = old_value - 1; value >= next; --value) {
			cross(value + 1, value);
		}
	}
	if (next == 10 && old_value < 10) {
		log.append(EventKind::Climax);
	}
}

void deal_damage(RulesState &state, int target_index, int amount, ReplayLog &log) {
	if (amount < 0) {
		amount = 0;
	}
	log.append(EventKind::DamageDealt, target_index, amount);
	if (target_index < 0 || target_index >= static_cast<int>(state.enemies.size())) {
		return;
	}
	int &hp = state.enemies[static_cast<std::size_t>(target_index)].hp;
	hp -= amount;
	if (hp < 0) {
		hp = 0;
	}
}

void apply_effect_body(RulesState &state, const Effect &effect, int target_index, SplitMix64 &combat,
		ReplayLog &log) {
	const int amount = eval_amount(effect.amount, state);
	switch (effect.type) {
	case EffectType::Damage: {
		const int damage = amount + state.damage_mod + stance_damage_bonus(state);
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
		} else {
			deal_damage(state, target_index, damage, log);
		}
		break;
	}
	case EffectType::Block: {
		const int gained = amount + stance_block_bonus(state);
		state.block += gained;
		log.append(EventKind::BlockGained, gained, state.block);
		break;
	}
	case EffectType::DrawCards:
		draw_cards(state, amount, combat, log);
		break;
	case EffectType::GainEnergy:
		state.energy += amount;
		log.append(EventKind::EnergyReset, state.energy);
		break;
	case EffectType::Allure:
		apply_allure_delta(state, amount, combat, log);
		break;
	case EffectType::FlipStance: {
		const Stance from = state.stance;
		state.stance = from == Stance::Composure ? Stance::Abandon : Stance::Composure;
		log.append(EventKind::StanceFlipped, static_cast<int>(from), static_cast<int>(state.stance));
		break;
	}
	case EffectType::StatusDamageMod:
		state.damage_mod += amount;
		log.append(EventKind::StatusApplied, 0, amount);
		break;
	case EffectType::StatusTick:
		state.tick_amount += amount;
		log.append(EventKind::StatusApplied, 1, amount);
		break;
	}
}

void apply_effects(RulesState &state, const CardDef &card, Trigger trigger, int target_index,
		SplitMix64 &combat, ReplayLog &log) {
	for (const Effect &effect : card.effects) {
		if (effect.trigger != trigger) {
			continue;
		}
		if (effect.has_condition && !condition_holds(effect.condition, state)) {
			continue;
		}
		apply_effect_body(state, effect, target_index, combat, log);
	}
}

void apply_zone_triggers(RulesState &state, Trigger trigger, SplitMix64 &combat, ReplayLog &log) {
	const std::vector<int> snapshot = state.hand;
	for (int index : snapshot) {
		if (index < 0 || index >= static_cast<int>(state.catalog.cards.size())) {
			continue;
		}
		apply_effects(state, state.catalog.cards[static_cast<std::size_t>(index)], trigger, 0, combat,
				log);
	}
}

void start_turn(RulesState &state, SplitMix64 &combat, ReplayLog &log) {
	if (state.player_phase) {
		return;
	}
	state.player_phase = true;
	log.append(EventKind::TurnStarted, state.turn);
	if (state.block > 0) {
		log.append(EventKind::BlockExpired, state.block);
		state.block = 0;
	}
	if (state.energy != state.catalog.energy_per_turn) {
		state.energy = state.catalog.energy_per_turn;
		log.append(EventKind::EnergyReset, state.energy);
	} else {
		state.energy = state.catalog.energy_per_turn;
	}
	if (state.tick_amount != 0) {
		log.append(EventKind::TickFired, state.tick_amount);
	}
	draw_cards(state, state.catalog.draw_per_turn, combat, log);
	apply_zone_triggers(state, Trigger::OnTurnStart, combat, log);
}

void play_card(RulesState &state, const Action &action, SplitMix64 &combat, ReplayLog &log) {
	if (!state.player_phase) {
		return;
	}
	if (action.hand_index < 0 || action.hand_index >= static_cast<int>(state.hand.size())) {
		return;
	}
	const int def_index = state.hand[static_cast<std::size_t>(action.hand_index)];
	if (def_index < 0 || def_index >= static_cast<int>(state.catalog.cards.size())) {
		return;
	}
	const CardDef &card = state.catalog.cards[static_cast<std::size_t>(def_index)];
	if (state.energy < card.cost) {
		return;
	}
	state.energy -= card.cost;
	log.append(EventKind::EnergySpent, card.cost, state.energy);
	state.hand.erase(state.hand.begin() + action.hand_index);
	log.append(EventKind::CardPlayed, def_index, action.target_index);
	apply_effects(state, card, Trigger::OnPlay, action.target_index, combat, log);
	state.discard_pile.push_back(def_index);
}

void end_turn(RulesState &state, SplitMix64 &combat, ReplayLog &log) {
	if (state.player_phase) {
		apply_zone_triggers(state, Trigger::OnTurnEnd, combat, log);
		std::size_t write = 0;
		for (std::size_t read = 0; read < state.hand.size(); ++read) {
			const int def_index = state.hand[read];
			bool retain = false;
			if (def_index >= 0 && def_index < static_cast<int>(state.catalog.cards.size())) {
				retain = state.catalog.cards[static_cast<std::size_t>(def_index)].retain;
			}
			if (retain) {
				state.hand[write] = def_index;
				++write;
			} else {
				state.discard_pile.push_back(def_index);
				log.append(EventKind::CardDiscarded, def_index);
			}
		}
		state.hand.resize(write);
		for (int i = 0; i < static_cast<int>(state.enemies.size()); ++i) {
			log.append(EventKind::EnemyResolved, i, state.enemies[static_cast<std::size_t>(i)].intent);
		}
		state.player_phase = false;
	}
	state.turn += 1;
	(void)combat.next();
	log.append(EventKind::TurnEnded, state.turn);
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

RulesState make_state(std::uint64_t seed, CardCatalog catalog) {
	RulesState state = make_state(seed);
	state.catalog = std::move(catalog);
	state.draw_pile.assign(state.catalog.starting_deck.rbegin(), state.catalog.starting_deck.rend());
	state.hand.reserve(static_cast<std::size_t>(std::max(state.catalog.draw_per_turn, 0) + 8));
	state.discard_pile.reserve(state.catalog.starting_deck.size());
	return state;
}

RulesState step(const RulesState &state, const Action &action, ReplayLog &log) {
	RulesState next = state;
	SplitMix64 combat(next.combat_rng);
	switch (action.kind) {
	case ActionKind::StartTurn:
		start_turn(next, combat, log);
		break;
	case ActionKind::PlayCard:
		play_card(next, action, combat, log);
		break;
	case ActionKind::EndTurn:
		end_turn(next, combat, log);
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
