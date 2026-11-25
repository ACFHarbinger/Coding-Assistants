#include "rp_sim/sim.hpp"

#include "rules_core/payout.hpp"
#include "rules_core/profile.hpp"
#include "rules_core/rng.hpp"

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <ostream>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

namespace rp {
namespace {

struct Buffers {
	std::vector<Action> legal;
	ReplayLog probe;
	ReplayLog game_log;
	/// EXP-001 audit: what greedy_blind would pick at greedy_meter's state.
	Action audit_blind = Action{ActionKind::EndTurn, 0, 0};
	bool audit_valid = false;
	/// EXP-001 audit: what greedy_blind_strict would pick at greedy_meter's state.
	Action audit_strict = Action{ActionKind::EndTurn, 0, 0};
	bool audit_strict_valid = false;
	/// HOOK-001 counterfactuals on greedy_both (and greedy_stance) states.
	Action audit_greedy = Action{ActionKind::EndTurn, 0, 0};
	Action audit_meter = Action{ActionKind::EndTurn, 0, 0};
	Action audit_stance = Action{ActionKind::EndTurn, 0, 0};
	bool audit_hook_valid = false;
	bool chosen_flips = false;
	bool stance_choice_flips = false;
};

/// EXP-001 valuation (policies only; card and enemy numbers untouched).
/// A meter-aware point of Allure is worth one point of damage or block, and a
/// Climax trigger (living enemies skip their next intent, rules-v0 §8) is
/// worth the mid-range incoming hit it cancels.
inline constexpr std::int64_t kMeterPointWeight = 1;
inline constexpr std::int64_t kClimaxSkipValue = 8;
/// HOOK-001 stance valuation [H]. Not applied to greedy_meter.
inline constexpr std::int64_t kFlipValue = 2;
inline constexpr std::int64_t kAbandonEndWeight = 2;

std::uint64_t fnv1a64(std::string_view bytes) {
	std::uint64_t hash = 14695981039346656037ULL;
	for (char ch : bytes) {
		hash ^= static_cast<std::uint64_t>(static_cast<unsigned char>(ch));
		hash *= 1099511628211ULL;
	}
	return hash;
}

const char *outcome_name(int player_hp, int enemies_alive, int turn, int max_turns) {
	if (player_hp <= 0) {
		return "loss";
	}
	if (enemies_alive <= 0) {
		return "win";
	}
	if (turn >= max_turns) {
		return "timeout";
	}
	return nullptr;
}

int enemies_alive(const RulesState &state) {
	int live = 0;
	for (const EnemyState &enemy : state.enemies) {
		if (enemy.hp > 0) {
			++live;
		}
	}
	return live;
}

const std::vector<Effect> &face_effects(const CardDef &card, Stance stance) {
	if (!card.has_faces) {
		return card.effects;
	}
	return stance == Stance::Abandon ? card.abandon_face.effects : card.composure_face.effects;
}

bool needs_enemy_target(const RulesState &state, const CardDef &card) {
	for (const Effect &effect : face_effects(card, state.stance)) {
		if (effect.trigger == Trigger::OnPlay && effect.target == TargetMode::SingleEnemy) {
			return true;
		}
	}
	// A play can select an enemy indirectly through a threshold listener in
	// hand; the core probe remains authoritative about whether it resolves.
	for (const CardInstance &instance : state.hand) {
		const CardDef &listener = state.catalog.cards[static_cast<std::size_t>(instance.def)];
		for (const Effect &effect : face_effects(listener, state.stance)) {
			if (effect.trigger == Trigger::OnThresholdCrossed && effect.target == TargetMode::SingleEnemy) {
				return true;
			}
		}
	}
	return false;
}

bool has_card_played(const ReplayLog &log) {
	for (const ReplayEvent &event : log.events) {
		if (event.kind == EventKind::CardPlayed) {
			return true;
		}
	}
	return false;
}

std::int64_t play_score(const ReplayLog &log) {
	std::int64_t score = 0;
	for (const ReplayEvent &event : log.events) {
		if (event.kind == EventKind::DamageDealt) {
			score += event.b;
		} else if (event.kind == EventKind::BlockGained) {
			score += event.a;
		}
	}
	return score;
}

bool playable(const RulesState &state, const Action &action, ReplayLog &probe) {
	probe.events.clear();
	(void)step(state, action, probe);
	return has_card_played(probe);
}

void collect_legal(const RulesState &state, Buffers &buffers) {
	buffers.legal.clear();
	buffers.legal.push_back(Action{ActionKind::EndTurn, 0, 0});
	if (!state.player_phase) {
		return;
	}
	const int hand_n = static_cast<int>(state.hand.size());
	const int enemy_n = static_cast<int>(state.enemies.size());
	for (int hand_index = 0; hand_index < hand_n; ++hand_index) {
		const CardInstance &instance = state.hand[static_cast<std::size_t>(hand_index)];
		if (instance.def < 0 || instance.def >= static_cast<int>(state.catalog.cards.size())) {
			continue;
		}
		const CardDef &card = state.catalog.cards[static_cast<std::size_t>(instance.def)];
		if (needs_enemy_target(state, card)) {
			for (int target = 0; target < enemy_n; ++target) {
				if (state.enemies[static_cast<std::size_t>(target)].hp <= 0) {
					continue;
				}
				const Action play{ActionKind::PlayCard, hand_index, target};
				if (playable(state, play, buffers.probe)) {
					buffers.legal.push_back(play);
				}
			}
		} else {
			const Action play{ActionKind::PlayCard, hand_index, 0};
			if (playable(state, play, buffers.probe)) {
				buffers.legal.push_back(play);
			}
		}
	}
}

Action choose_random(const RulesState &state, SplitMix64 &policy_rng, Buffers &buffers) {
	collect_legal(state, buffers);
	const std::size_t n = buffers.legal.size();
	const std::size_t pick = static_cast<std::size_t>(policy_rng.next() % static_cast<std::uint64_t>(n));
	return buffers.legal[pick];
}

Action choose_greedy(const RulesState &state, Buffers &buffers) {
	collect_legal(state, buffers);
	std::int64_t best_score = 0;
	Action best{ActionKind::EndTurn, 0, 0};
	for (const Action &action : buffers.legal) {
		if (action.kind != ActionKind::PlayCard) {
			continue;
		}
		buffers.probe.events.clear();
		(void)step(state, action, buffers.probe);
		const std::int64_t score = play_score(buffers.probe);
		if (score > best_score) {
			best_score = score;
			best = action;
		}
	}
	return best;
}

/// EXP-001: damage and block only, exactly like `greedy`; the meter and its
/// band and threshold effects are not part of the valuation.
Action choose_greedy_blind(const RulesState &state, Buffers &buffers) {
	return choose_greedy(state, buffers);
}

/// EXP-001 strict blind (RP-12A): the fixed numeric Allure every strict
/// probe is scored at — the deck's starting Allure (`make_state` starts
/// fights at 0; no deck file overrides it).
inline constexpr int kStrictProbeAllure = 0;

/// The probe copy the strict bot scores every action on. Numeric Allure is
/// pinned to kStrictProbeAllure, the fight's Climax/Break history is cleared
/// (no climax-conditioned effect can see a real Climax), and the band edges
/// are widened so the whole 0..10 meter reads as the Neutral band: no probe
/// can cross a threshold, and band conditions evaluate identically for every
/// real state. Effects the card itself applies during the probe (including
/// its own Allure changes and a Climax they may reach) still resolve on the
/// copy; they are the same for every real state, so the score of an action
/// cannot depend on the real meter. The real game resolves the chosen
/// action normally.
RulesState strict_probe_copy(const RulesState &state) {
	RulesState copy = state;
	copy.allure = kStrictProbeAllure;
	copy.climax_fired = false;
	for (EnemyState &enemy : copy.enemies) {
		enemy.skip_next_intent = false;
	}
	copy.catalog.allure_composure_max = -1;
	copy.catalog.allure_neutral_max = kAllureMax;
	return copy;
}

Action choose_greedy_blind_strict(const RulesState &state, Buffers &buffers) {
	collect_legal(state, buffers);
	const RulesState neutral = strict_probe_copy(state);
	std::int64_t best_score = 0;
	Action best{ActionKind::EndTurn, 0, 0};
	for (const Action &action : buffers.legal) {
		if (action.kind != ActionKind::PlayCard) {
			continue;
		}
		buffers.probe.events.clear();
		(void)step(neutral, action, buffers.probe);
		const std::int64_t score = play_score(buffers.probe);
		if (score > best_score) {
			best_score = score;
			best = action;
		}
	}
	return best;
}

/// EXP-001: damage and block plus the meter itself. Allure gained or lost by
/// the probe is worth kMeterPointWeight per point; a probe that fires Climax
/// adds kClimaxSkipValue for the skipped enemy intent. Band-amplified damage
/// and threshold cards already show up as real damage inside the probe.
std::int64_t meter_score(const ReplayLog &log) {
	std::int64_t score = play_score(log);
	for (const ReplayEvent &event : log.events) {
		if (event.kind == EventKind::MeterChanged) {
			score += kMeterPointWeight * (static_cast<std::int64_t>(event.b) - event.a);
		} else if (event.kind == EventKind::Climax) {
			score += kClimaxSkipValue;
		}
	}
	return score;
}

bool probe_flipped(const ReplayLog &log) {
	for (const ReplayEvent &event : log.events) {
		if (event.kind == EventKind::StanceFlipped) {
			return true;
		}
	}
	return false;
}

/// Greedy plus a flip bonus and an Abandon-end bonus. No meter term.
std::int64_t stance_score(const ReplayLog &log, const RulesState &after) {
	std::int64_t score = play_score(log);
	if (probe_flipped(log)) {
		score += kFlipValue;
	}
	if (after.stance == Stance::Abandon) {
		score += kAbandonEndWeight;
	}
	return score;
}

void remember_hook_audits(Buffers &buffers, const Action &greedy, const Action &meter, const Action &stance,
		bool chosen_flips, bool stance_flips) {
	buffers.audit_greedy = greedy;
	buffers.audit_meter = meter;
	buffers.audit_stance = stance;
	buffers.audit_hook_valid = true;
	buffers.chosen_flips = chosen_flips;
	buffers.stance_choice_flips = stance_flips;
}

Action choose_greedy_meter(const RulesState &state, Buffers &buffers) {
	collect_legal(state, buffers);
	const RulesState neutral = strict_probe_copy(state);
	std::int64_t best_score = 0;
	std::int64_t best_blind_score = 0;
	std::int64_t best_strict_score = 0;
	Action best{ActionKind::EndTurn, 0, 0};
	Action best_blind{ActionKind::EndTurn, 0, 0};
	Action best_strict{ActionKind::EndTurn, 0, 0};
	for (const Action &action : buffers.legal) {
		if (action.kind != ActionKind::PlayCard) {
			continue;
		}
		buffers.probe.events.clear();
		(void)step(state, action, buffers.probe);
		const std::int64_t blind = play_score(buffers.probe);
		if (blind > best_blind_score) {
			best_blind_score = blind;
			best_blind = action;
		}
		const std::int64_t score = meter_score(buffers.probe);
		if (score > best_score) {
			best_score = score;
			best = action;
		}
		buffers.probe.events.clear();
		(void)step(neutral, action, buffers.probe);
		const std::int64_t strict = play_score(buffers.probe);
		if (strict > best_strict_score) {
			best_strict_score = strict;
			best_strict = action;
		}
	}
	buffers.audit_blind = best_blind;
	buffers.audit_valid = true;
	buffers.audit_strict = best_strict;
	buffers.audit_strict_valid = true;
	return best;
}

/// One probe per play. Scores greedy, meter, and stance from that probe.
/// `which` 0 picks greedy, 1 picks meter, 2 picks stance, 3 picks both.
Action choose_scored(const RulesState &state, Buffers &buffers, int which) {
	collect_legal(state, buffers);
	std::int64_t best_g = 0;
	std::int64_t best_m = 0;
	std::int64_t best_s = 0;
	std::int64_t best_both = 0;
	Action pick_g{ActionKind::EndTurn, 0, 0};
	Action pick_m{ActionKind::EndTurn, 0, 0};
	Action pick_s{ActionKind::EndTurn, 0, 0};
	Action pick_both{ActionKind::EndTurn, 0, 0};
	bool both_flips = false;
	bool stance_flips = false;
	for (const Action &action : buffers.legal) {
		if (action.kind != ActionKind::PlayCard) {
			continue;
		}
		buffers.probe.events.clear();
		const RulesState after = step(state, action, buffers.probe);
		const std::int64_t greedy = play_score(buffers.probe);
		const std::int64_t meter = meter_score(buffers.probe);
		const std::int64_t stance = stance_score(buffers.probe, after);
		const std::int64_t both = meter + (stance - greedy);
		const bool flipped = probe_flipped(buffers.probe);
		if (greedy > best_g) {
			best_g = greedy;
			pick_g = action;
		}
		if (meter > best_m) {
			best_m = meter;
			pick_m = action;
		}
		if (stance > best_s) {
			best_s = stance;
			pick_s = action;
			stance_flips = flipped;
		}
		if (both > best_both) {
			best_both = both;
			pick_both = action;
			both_flips = flipped;
		}
	}
	Action chosen = pick_g;
	bool chosen_flips = false;
	if (which == 1) {
		chosen = pick_m;
	} else if (which == 2) {
		chosen = pick_s;
	} else if (which == 3) {
		chosen = pick_both;
	}
	if (chosen.kind == ActionKind::PlayCard) {
		if (which == 3) {
			chosen_flips = both_flips;
		} else if (which == 2) {
			chosen_flips = stance_flips;
		} else {
			buffers.probe.events.clear();
			(void)step(state, chosen, buffers.probe);
			chosen_flips = probe_flipped(buffers.probe);
		}
	}
	remember_hook_audits(buffers, pick_g, pick_m, pick_s, chosen_flips, stance_flips);
	buffers.audit_blind = pick_g;
	buffers.audit_valid = true;
	return chosen;
}

Action choose_greedy_stance(const RulesState &state, Buffers &buffers) {
	return choose_scored(state, buffers, 2);
}

Action choose_greedy_both(const RulesState &state, Buffers &buffers) {
	return choose_scored(state, buffers, 3);
}

Action choose(const SimConfig &cfg, const RulesState &state, SplitMix64 &policy_rng, Buffers &buffers) {
	switch (cfg.policy) {
	case SimPolicy::Greedy:
		return choose_greedy(state, buffers);
	case SimPolicy::GreedyBlind:
		return choose_greedy_blind(state, buffers);
	case SimPolicy::GreedyMeter:
		return choose_greedy_meter(state, buffers);
	case SimPolicy::GreedyBlindStrict:
		return choose_greedy_blind_strict(state, buffers);
	case SimPolicy::GreedyStance:
		return choose_greedy_stance(state, buffers);
	case SimPolicy::GreedyBoth:
		return choose_greedy_both(state, buffers);
	case SimPolicy::Random:
		break;
	}
	return choose_random(state, policy_rng, buffers);
}

std::string action_label(const RulesState &state, const Action &action) {
	if (action.kind == ActionKind::PlayCard && action.hand_index >= 0 &&
			action.hand_index < static_cast<int>(state.hand.size())) {
		const CardInstance &inst = state.hand[static_cast<std::size_t>(action.hand_index)];
		if (inst.def >= 0 && inst.def < static_cast<int>(state.catalog.cards.size())) {
			return state.catalog.cards[static_cast<std::size_t>(inst.def)].id;
		}
	}
	return "end_turn";
}

bool catalog_has_two_faced(const CardCatalog &catalog) {
	for (const auto &card : catalog.cards) {
		if (card.has_faces) {
			return true;
		}
	}
	return false;
}

const char *stance_name(Stance stance) {
	return (stance == Stance::Abandon) ? "abandon" : "composure";
}

bool same_action(const Action &left, const Action &right) {
	return left.kind == right.kind && left.hand_index == right.hand_index &&
			left.target_index == right.target_index;
}

void log_decision(const SimConfig &cfg, int game, int fight_index, const RulesState &state,
		int legal_count, const Action &action, const Action &blind_action, bool audit_valid,
		const Action &strict_action, bool audit_strict_valid,
		bool emit_stance, Stance stance_before, Stance stance_after, const Buffers &buffers) {
	if (cfg.decisions_stream == nullptr) {
		return;
	}
	const std::string card_id =
			action.kind == ActionKind::PlayCard ? action_label(state, action) : "";
	const char *action_kind_str = (action.kind == ActionKind::PlayCard) ? "play_card" : "end_turn";
	const std::string chosen_str = (action.kind == ActionKind::PlayCard) ? card_id : "end_turn";
	const std::string blind_str = action_label(state, blind_action);
	const bool differs = audit_valid && !same_action(action, blind_action);
	const bool differs_strict = audit_strict_valid && !same_action(action, strict_action);

	*cfg.decisions_stream << "{\"game\":" << game << ",\"fight_index\":" << fight_index
			<< ",\"fight\":" << fight_index
			<< ",\"turn\":" << state.turn << ",\"allure\":" << state.allure
			<< ",\"legal_actions\":" << legal_count
			<< ",\"legal_action_count\":" << legal_count
			<< ",\"action_kind\":\"" << action_kind_str << "\""
			<< ",\"card_id\":\"" << card_id << "\""
			<< ",\"hand_index\":" << action.hand_index
			<< ",\"target_index\":" << action.target_index
			<< ",\"chosen_action\":\"" << chosen_str << "\""
			<< ",\"blind_chosen_action\":\"" << blind_str << "\""
			<< ",\"differs_from_blind\":" << (differs ? "true" : "false");
	if (audit_strict_valid) {
		*cfg.decisions_stream << ",\"strict_chosen_action\":\"" << action_label(state, strict_action)
				<< "\",\"differs_from_strict\":" << (differs_strict ? "true" : "false");
	}
	if (emit_stance) {
		*cfg.decisions_stream << ",\"stance_before\":\"" << stance_name(stance_before) << "\""
				<< ",\"stance_after\":\"" << stance_name(stance_after) << "\"";
	}
	if (buffers.audit_hook_valid) {
		*cfg.decisions_stream << ",\"greedy_chosen\":\"" << action_label(state, buffers.audit_greedy) << "\""
				<< ",\"meter_chosen\":\"" << action_label(state, buffers.audit_meter) << "\""
				<< ",\"stance_chosen\":\"" << action_label(state, buffers.audit_stance) << "\""
				<< ",\"differs_from_greedy\":" << (same_action(action, buffers.audit_greedy) ? "false" : "true")
				<< ",\"differs_from_meter\":" << (same_action(action, buffers.audit_meter) ? "false" : "true")
				<< ",\"differs_from_stance\":" << (same_action(action, buffers.audit_stance) ? "false" : "true")
				<< ",\"chosen_flips\":" << (buffers.chosen_flips ? "true" : "false")
				<< ",\"stance_choice_flips\":" << (buffers.stance_choice_flips ? "true" : "false");
	}
	*cfg.decisions_stream << "}\n";
}

struct FightTrack {
	int flips = 0;
	int hook_plays = 0;
	int hook_offband = 0;
	int gain_plays = 0;
	int gain_abandon = 0;
	bool climax = false;
	int climax_turn = 0;
	bool entered_abandon = false;
	int player_turns = 0;
	int turns_end_abandon = 0;
};

struct FightReport {
	bool enabled = false;
	std::string model;
	std::string params_id;
	std::vector<int> climax;
	std::vector<int> climax_turn;
	std::vector<int> flips;
	std::vector<int> hook_plays;
	std::vector<int> hook_offband;
	std::vector<int> gain_plays;
	std::vector<int> gain_abandon;
	std::vector<int> entered_abandon;
	std::vector<int> player_turns;
	std::vector<int> turns_end_abandon;
	std::vector<int> allure_end;
	std::vector<int> stance_end;
};

void begin_fight_track(FightTrack &track, const RulesState &state) {
	track = FightTrack{};
	track.entered_abandon = state.stance == Stance::Abandon;
}

void observe_fight(FightTrack &track, const CardCatalog &catalog, Stance stance_before, int allure_before,
		int turn_before, const Action &action, const ReplayLog &log, std::size_t mark) {
	Stance cursor = stance_before;
	int allure = allure_before;
	if (stance_before == Stance::Abandon) {
		track.entered_abandon = true;
	}
	for (std::size_t i = mark; i < log.events.size(); ++i) {
		const ReplayEvent &event = log.events[i];
		if (event.kind == EventKind::CardPlayed) {
			const int def = event.a;
			if (def >= 0 && def < static_cast<int>(catalog.cards.size()) &&
					catalog.cards[static_cast<std::size_t>(def)].has_faces) {
				++track.hook_plays;
				if (!hook_on_band(catalog, allure, cursor)) {
					++track.hook_offband;
				}
			}
		} else if (event.kind == EventKind::StanceFlipped) {
			++track.flips;
			cursor = static_cast<Stance>(event.b);
			if (cursor == Stance::Abandon) {
				track.entered_abandon = true;
			}
		} else if (event.kind == EventKind::MeterChanged) {
			if (event.b > event.a) {
				++track.gain_plays;
				if (cursor == Stance::Abandon) {
					++track.gain_abandon;
				}
			}
			allure = event.b;
		} else if (event.kind == EventKind::Climax) {
			if (!track.climax) {
				track.climax = true;
				track.climax_turn = turn_before + 1;
			}
		}
	}
	if (action.kind == ActionKind::EndTurn) {
		++track.player_turns;
		if (stance_before == Stance::Abandon) {
			++track.turns_end_abandon;
		}
	}
}

void push_fight(FightReport &report, const FightTrack &track, const RulesState &state) {
	report.climax.push_back(track.climax ? 1 : 0);
	report.climax_turn.push_back(track.climax ? track.climax_turn : 0);
	report.flips.push_back(track.flips);
	report.hook_plays.push_back(track.hook_plays);
	report.hook_offband.push_back(track.hook_offband);
	report.gain_plays.push_back(track.gain_plays);
	report.gain_abandon.push_back(track.gain_abandon);
	report.entered_abandon.push_back(track.entered_abandon ? 1 : 0);
	report.player_turns.push_back(track.player_turns);
	report.turns_end_abandon.push_back(track.turns_end_abandon);
	report.allure_end.push_back(state.allure);
	report.stance_end.push_back(state.stance == Stance::Abandon ? 1 : 0);
}

void write_int_array(std::ostream &out, const std::vector<int> &values) {
	out << "[";
	for (std::size_t i = 0; i < values.size(); ++i) {
		if (i > 0) {
			out << ",";
		}
		out << values[i];
	}
	out << "]";
}

void write_bool_array(std::ostream &out, const std::vector<int> &values) {
	out << "[";
	for (std::size_t i = 0; i < values.size(); ++i) {
		if (i > 0) {
			out << ",";
		}
		out << (values[i] != 0 ? "true" : "false");
	}
	out << "]";
}

void write_hook_suffix(std::ostream &out, const FightReport *hook) {
	if (hook == nullptr || !hook->enabled) {
		return;
	}
	out << ",\"hook_model\":\"" << hook->model << "\",\"hook_params_id\":\"" << hook->params_id << "\""
		<< ",\"fight_climax\":";
	write_bool_array(out, hook->climax);
	out << ",\"fight_climax_turn\":";
	write_int_array(out, hook->climax_turn);
	out << ",\"fight_flips\":";
	write_int_array(out, hook->flips);
	out << ",\"fight_hook_plays\":";
	write_int_array(out, hook->hook_plays);
	out << ",\"fight_hook_offband\":";
	write_int_array(out, hook->hook_offband);
	out << ",\"fight_gain_plays\":";
	write_int_array(out, hook->gain_plays);
	out << ",\"fight_gain_abandon\":";
	write_int_array(out, hook->gain_abandon);
	out << ",\"fight_entered_abandon\":";
	write_bool_array(out, hook->entered_abandon);
	out << ",\"fight_player_turns\":";
	write_int_array(out, hook->player_turns);
	out << ",\"fight_turns_end_abandon\":";
	write_int_array(out, hook->turns_end_abandon);
	out << ",\"fight_allure_end\":";
	write_int_array(out, hook->allure_end);
	out << ",\"fight_stance_end\":[";
	for (std::size_t i = 0; i < hook->stance_end.size(); ++i) {
		if (i > 0) {
			out << ",";
		}
		out << (hook->stance_end[i] != 0 ? "\"abandon\"" : "\"composure\"");
	}
	out << "]";
}

void write_run_game_line(std::ostream &out, std::uint64_t game_seed, int game, SimPolicy policy,
		const char *outcome, int fights_won, int fight_count, const std::vector<int> &fight_turns,
		int total_turns, const RulesState &final_state, const ReplayLog &log, const FightReport *hook,
		const PayoutConfig *payouts) {
	char fnv_hex[17];
	std::snprintf(fnv_hex, sizeof(fnv_hex), "%016llx",
			static_cast<unsigned long long>(fnv1a64(serialize_replay(log))));
	out << "{\"seed\":" << game_seed << ",\"game\":" << game << ",\"policy\":\"" << sim_policy_name(policy)
		<< "\",\"outcome\":\"" << outcome << "\",\"turns\":" << total_turns
		<< ",\"player_hp_end\":" << final_state.player_hp << ",\"enemies_alive_end\":" << enemies_alive(final_state)
		<< ",\"allure_end\":" << final_state.allure
		<< ",\"events\":" << log.events.size() << ",\"log_fnv1a\":\"" << fnv_hex << "\""
		<< ",\"fights_won\":" << fights_won << ",\"fight_count\":" << fight_count
		<< ",\"hp_end\":" << final_state.player_hp
		<< ",\"fight_turns\":[";
	for (std::size_t i = 0; i < fight_turns.size(); ++i) {
		if (i > 0) {
			out << ",";
		}
		out << fight_turns[i];
	}
	out << "],\"turns_per_fight\":[";
	for (std::size_t i = 0; i < fight_turns.size(); ++i) {
		if (i > 0) {
			out << ",";
		}
		out << fight_turns[i];
	}
	out << "]";
	// #189: with --hub + payouts.json the run-end payout is computed from the
	// replay outcome (win/loss in this row's replay log) and pinned on the row.
	if (payouts != nullptr) {
		const Payout payout = compute_run_payout(std::string_view(outcome) == "win", *payouts);
		out << ",\"payout\":{\"scrip\":" << payout.scrip << ",\"seals\":" << payout.seals << "}";
	}
	write_hook_suffix(out, hook);
	out << "}\n";
}

void write_game_line(std::ostream &out, std::uint64_t game_seed, int game, SimPolicy policy,
		const char *outcome, const RulesState &state, const ReplayLog &log, const FightReport *hook) {
	char fnv_hex[17];
	std::snprintf(fnv_hex, sizeof(fnv_hex), "%016llx",
			static_cast<unsigned long long>(fnv1a64(serialize_replay(log))));
	out << "{\"seed\":" << game_seed << ",\"game\":" << game << ",\"policy\":\"" << sim_policy_name(policy)
		<< "\",\"outcome\":\"" << outcome << "\",\"turns\":" << state.turn
		<< ",\"player_hp_end\":" << state.player_hp << ",\"enemies_alive_end\":" << enemies_alive(state)
		<< ",\"allure_end\":" << state.allure
		<< ",\"events\":" << log.events.size() << ",\"log_fnv1a\":\"" << fnv_hex << "\"";
	write_hook_suffix(out, hook);
	out << "}\n";
}

int enemies_down(const RulesState &state) {
	return static_cast<int>(state.enemies.size()) - enemies_alive(state);
}

/// One partial or finished trajectory. Copies are the search state; `step`
/// stays pure. `path` is the `collect_legal` index of each player decision.
struct BeamNode {
	RulesState state;
	ReplayLog log;
	RunSession run;
	int actions = 0;
	int fights_won = 0;
	std::vector<int> fight_turns;
	int depth = 0;
	int last_legal_index = -1;
	std::vector<int> path;
	bool terminal = false;
	const char *outcome = nullptr;
};

/// Automatic steps are not branches: `StartTurn` while the enemy phase just
/// ended, and `next_fight` after a win when another encounter remains.
void settle_beam_node(const SimConfig &cfg, BeamNode &node) {
	if (node.terminal) {
		return;
	}
	for (;;) {
		const int live = enemies_alive(node.state);
		const char *outcome = outcome_name(node.state.player_hp, live, node.state.turn, cfg.max_turns);
		if (outcome != nullptr) {
			if (cfg.is_run && std::string_view(outcome) == "win") {
				++node.fights_won;
				node.fight_turns.push_back(node.state.turn);
				if (node.fights_won < node.run.fight_count()) {
					NextFightResult nxt = next_fight(node.run, node.state, cfg.catalog);
					if (nxt.ok) {
						node.run = std::move(nxt.run);
						node.state = std::move(nxt.state);
						continue;
					}
				}
			} else if (cfg.is_run) {
				node.fight_turns.push_back(node.state.turn);
			}
			node.terminal = true;
			node.outcome = outcome;
			return;
		}
		if (node.actions >= cfg.max_actions) {
			if (cfg.is_run) {
				node.fight_turns.push_back(node.state.turn);
			}
			node.terminal = true;
			node.outcome = "timeout";
			return;
		}
		if (node.state.player_phase) {
			return;
		}
		++node.actions;
		Action action;
		action.kind = ActionKind::StartTurn;
		node.state = step(node.state, action, node.log);
	}
}

/// Proposal: more dead enemies, then higher player HP, then lower turn, then
/// the earlier action in `collect_legal`. The index path breaks remaining
/// ties so the same seed cannot depend on sort instability.
bool beam_better(const BeamNode &a, const BeamNode &b) {
	const int dead_a = enemies_down(a.state);
	const int dead_b = enemies_down(b.state);
	if (dead_a != dead_b) {
		return dead_a > dead_b;
	}
	if (a.state.player_hp != b.state.player_hp) {
		return a.state.player_hp > b.state.player_hp;
	}
	if (a.state.turn != b.state.turn) {
		return a.state.turn < b.state.turn;
	}
	if (a.last_legal_index != b.last_legal_index) {
		return a.last_legal_index < b.last_legal_index;
	}
	return a.path < b.path;
}

int public_turns(const SimConfig &cfg, const BeamNode &node) {
	if (!cfg.is_run) {
		return node.state.turn;
	}
	int total = 0;
	for (int turn : node.fight_turns) {
		total += turn;
	}
	if (!node.terminal) {
		total += node.state.turn;
	}
	return total;
}

bool is_win(const BeamNode &node) {
	return node.terminal && node.outcome != nullptr && std::string_view(node.outcome) == "win";
}

bool trivial_win(const SimConfig &cfg, const BeamNode &node, int start_hp) {
	if (!is_win(node)) {
		return false;
	}
	return node.state.player_hp >= start_hp / 2 && public_turns(cfg, node) <= cfg.max_turns / 2;
}

bool better_kept_win(const SimConfig &cfg, const BeamNode &a, const BeamNode &b, int start_hp) {
	const bool trivial_a = trivial_win(cfg, a, start_hp);
	const bool trivial_b = trivial_win(cfg, b, start_hp);
	if (trivial_a != trivial_b) {
		return trivial_a;
	}
	if (a.state.player_hp != b.state.player_hp) {
		return a.state.player_hp > b.state.player_hp;
	}
	const int turns_a = public_turns(cfg, a);
	const int turns_b = public_turns(cfg, b);
	if (turns_a != turns_b) {
		return turns_a < turns_b;
	}
	if (a.last_legal_index != b.last_legal_index) {
		return a.last_legal_index < b.last_legal_index;
	}
	return a.path < b.path;
}

void write_search_line(std::ostream &out, const SimConfig &cfg, std::uint64_t game_seed, int game,
		const BeamNode &node, const char *label, bool search_incomplete) {
	char fnv_hex[17];
	std::snprintf(fnv_hex, sizeof(fnv_hex), "%016llx",
			static_cast<unsigned long long>(fnv1a64(serialize_replay(node.log))));
	const int turns = public_turns(cfg, node);
	out << "{\"seed\":" << game_seed << ",\"game\":" << game << ",\"outcome\":";
	if (node.outcome != nullptr) {
		out << "\"" << node.outcome << "\"";
	} else {
		out << "null";
	}
	out << ",\"turns\":" << turns << ",\"player_hp_end\":" << node.state.player_hp
		<< ",\"enemies_alive_end\":" << enemies_alive(node.state) << ",\"allure_end\":" << node.state.allure
		<< ",\"events\":" << node.log.events.size() << ",\"log_fnv1a\":\"" << fnv_hex << "\"";
	if (cfg.is_run) {
		std::vector<int> fight_turns = node.fight_turns;
		if (!node.terminal) {
			fight_turns.push_back(node.state.turn);
		}
		out << ",\"fights_won\":" << node.fights_won << ",\"fight_count\":" << node.run.fight_count()
			<< ",\"hp_end\":" << node.state.player_hp << ",\"fight_turns\":[";
		for (std::size_t i = 0; i < fight_turns.size(); ++i) {
			if (i > 0) {
				out << ",";
			}
			out << fight_turns[i];
		}
		out << "],\"turns_per_fight\":[";
		for (std::size_t i = 0; i < fight_turns.size(); ++i) {
			if (i > 0) {
				out << ",";
			}
			out << fight_turns[i];
		}
		out << "]";
	}
	out << ",\"search\":\"beam\",\"label\":\"" << label << "\",\"search_incomplete\":"
		<< (search_incomplete ? "true" : "false") << "}\n";
}

const BeamNode &selected_beam_row(const SimConfig &cfg, const std::vector<BeamNode> &terminals,
		const BeamNode &best_partial, int start_hp, bool &search_incomplete, const char *&label) {
	const BeamNode *best_win = nullptr;
	bool any_trivial = false;
	for (const BeamNode &node : terminals) {
		if (!is_win(node)) {
			continue;
		}
		if (trivial_win(cfg, node, start_hp)) {
			any_trivial = true;
		}
		if (best_win == nullptr || better_kept_win(cfg, node, *best_win, start_hp)) {
			best_win = &node;
		}
	}
	search_incomplete = terminals.empty();
	if (best_win == nullptr) {
		label = "unwinnable";
	} else if (any_trivial) {
		label = "trivial";
	} else {
		label = "interesting";
	}
	if (best_win != nullptr) {
		return *best_win;
	}
	const BeamNode *best_terminal = nullptr;
	for (const BeamNode &node : terminals) {
		if (best_terminal == nullptr || beam_better(node, *best_terminal)) {
			best_terminal = &node;
		}
	}
	if (best_terminal != nullptr) {
		return *best_terminal;
	}
	return best_partial;
}

int run_beam(const SimConfig &cfg, std::ostream &out, std::ostream &err) {
	(void)err;
	const int start_hp = cfg.is_run ? cfg.run_session.encounters.front().player_hp : cfg.encounter.player_hp;
	Buffers buffers;
	buffers.legal.reserve(32);
	buffers.probe.reserve(64);

	for (int game = 0; game < cfg.games; ++game) {
		const std::uint64_t game_seed = cfg.seed + static_cast<std::uint64_t>(game);
		BeamNode root;
		root.log.reserve(256);
		if (cfg.is_run) {
			root.run = cfg.run_session;
			root.run.run_seed = game_seed;
			root.run.fight_index = 0;
			root.run.finished = false;
			root.run.won = false;
			root.state = make_run_fight(root.run, cfg.catalog);
		} else {
			root.state = make_encounter(game_seed, cfg.catalog, cfg.encounter);
		}

		std::vector<BeamNode> frontier;
		frontier.push_back(std::move(root));
		std::vector<BeamNode> terminals;
		BeamNode best_partial;
		bool have_partial = false;

		while (!frontier.empty()) {
			std::vector<BeamNode> pool;
			for (BeamNode &node : frontier) {
				settle_beam_node(cfg, node);
				if (node.terminal) {
					terminals.push_back(std::move(node));
					continue;
				}
				if (node.depth >= kBeamDepth) {
					if (!have_partial || beam_better(node, best_partial)) {
						best_partial = node;
						have_partial = true;
					}
					continue;
				}
				collect_legal(node.state, buffers);
				const std::vector<Action> legal = buffers.legal;
				for (int index = 0; index < static_cast<int>(legal.size()); ++index) {
					BeamNode candidate = node;
					++candidate.actions;
					candidate.state = step(candidate.state, legal[static_cast<std::size_t>(index)], candidate.log);
					++candidate.depth;
					candidate.last_legal_index = index;
					candidate.path.push_back(index);
					pool.push_back(std::move(candidate));
				}
			}

			std::vector<BeamNode> continuing;
			for (BeamNode &candidate : pool) {
				settle_beam_node(cfg, candidate);
				if (candidate.terminal) {
					terminals.push_back(std::move(candidate));
					continue;
				}
				if (candidate.depth >= kBeamDepth) {
					if (!have_partial || beam_better(candidate, best_partial)) {
						best_partial = candidate;
						have_partial = true;
					}
					continue;
				}
				continuing.push_back(std::move(candidate));
			}
			if (continuing.empty()) {
				break;
			}
			std::stable_sort(continuing.begin(), continuing.end(),
					[](const BeamNode &a, const BeamNode &b) { return beam_better(a, b); });
			if (static_cast<int>(continuing.size()) > kBeamWidth) {
				continuing.resize(static_cast<std::size_t>(kBeamWidth));
			}
			frontier = std::move(continuing);
		}

		bool search_incomplete = false;
		const char *label = "unwinnable";
		const BeamNode &kept =
				selected_beam_row(cfg, terminals, best_partial, start_hp, search_incomplete, label);
		write_search_line(out, cfg, game_seed, game, kept, label, search_incomplete);
	}
	return 0;
}

} // namespace

Action strict_choice_for_test(const RulesState &state) {
	Buffers buffers;
	return choose_greedy_blind_strict(state, buffers);
}

const char *sim_policy_name(SimPolicy policy) {
	switch (policy) {
	case SimPolicy::Greedy:
		return "greedy";
	case SimPolicy::GreedyBlind:
		return "greedy_blind";
	case SimPolicy::GreedyMeter:
		return "greedy_meter";
	case SimPolicy::GreedyBlindStrict:
		return "greedy_blind_strict";
	case SimPolicy::GreedyStance:
		return "greedy_stance";
	case SimPolicy::GreedyBoth:
		return "greedy_both";
	case SimPolicy::Random:
		break;
	}
	return "random";
}

int run_sim(const SimConfig &cfg_in, std::ostream &out, std::ostream &err) {
	// #181: local copy so hub effects (capped-power ceiling on player HP,
	// ascension enemy_stat_pct on enemy HP) apply in place. Without --hub the
	// copy is untouched and output stays byte-identical.
	SimConfig cfg = cfg_in;
	if (cfg.has_hub) {
		const int bonus_pct = effective_power_bonus_pct(cfg.profile, cfg.capped_power);
		const AscensionEntry *ascension = ascension_entry_for_wins(cfg.profile.wins, cfg.ascension);
		const int enemy_pct = ascension != nullptr ? ascension->enemy_stat_pct : 100;
		if (!cfg.is_run) {
			cfg.encounter.player_hp += cfg.encounter.player_hp * bonus_pct / 100;
			for (EncounterEnemy &enemy : cfg.encounter.enemies) {
				enemy.hp = enemy.hp * enemy_pct / 100;
			}
		} else {
			for (EncounterDef &encounter : cfg.run_session.encounters) {
				encounter.player_hp += encounter.player_hp * bonus_pct / 100;
				for (EncounterEnemy &enemy : encounter.enemies) {
					enemy.hp = enemy.hp * enemy_pct / 100;
				}
			}
		}
	}
	if (cfg.games <= 0) {
		err << "rp_sim: --games must be positive\n";
		return 1;
	}
	if (cfg.max_actions <= 0) {
		err << "rp_sim: --max-actions must be positive\n";
		return 1;
	}
	if (cfg.max_turns <= 0) {
		err << "rp_sim: --max-turns must be positive\n";
		return 1;
	}
	if (cfg.catalog.cards.empty()) {
		err << "rp_sim: catalog has no cards\n";
		return 1;
	}
	if (!cfg.is_run && cfg.encounter.enemies.empty()) {
		err << "rp_sim: encounter has no enemies\n";
		return 1;
	}
	if (cfg.is_run && cfg.run_session.encounters.empty()) {
		err << "rp_sim: run has no encounters\n";
		return 1;
	}
	// Replay header first (#163, profile from #170): seed, rules version,
	// content version and the frozen meta snapshot hash pin this replay's
	// inputs. cfg.profile defaults to the empty profile when --profile is absent.
	out << make_replay_header_line(cfg.seed, kVersion, cfg.content_version, cfg.profile);

	if (cfg.search == SimSearch::Beam) {
		return run_beam(cfg, out, err);
	}

	Buffers buffers;
	buffers.legal.reserve(32);
	buffers.probe.reserve(64);
	buffers.game_log.reserve(4096);
	const bool emit_stance = catalog_has_two_faced(cfg.catalog);

	FightReport hook_report;
	if (cfg.hook_model != HookModel::Off) {
		hook_report.enabled = true;
		hook_report.model = cfg.hook_model_label;
		hook_report.params_id = cfg.hook_params_id;
	}
	const FightReport *hook_out = hook_report.enabled ? &hook_report : nullptr;

	if (!cfg.is_run) {
		for (int game = 0; game < cfg.games; ++game) {
			const std::uint64_t game_seed = cfg.seed + static_cast<std::uint64_t>(game);
			RulesState state = make_encounter(game_seed, cfg.catalog, cfg.encounter);
			SplitMix64 policy_rng(game_seed ^ kPolicyTag);
			buffers.game_log.events.clear();
			FightTrack track;
			if (hook_report.enabled) {
				hook_report = FightReport{};
				hook_report.enabled = true;
				hook_report.model = cfg.hook_model_label;
				hook_report.params_id = cfg.hook_params_id;
				begin_fight_track(track, state);
			}

			const char *outcome = nullptr;
			int actions = 0;
			for (;;) {
				const int live = enemies_alive(state);
				outcome = outcome_name(state.player_hp, live, state.turn, cfg.max_turns);
				if (outcome != nullptr) {
					break;
				}
				if (actions >= cfg.max_actions) {
					outcome = "timeout";
					break;
				}
				++actions;
				Action action;
				const Stance stance_before = state.stance;
				const int allure_before = state.allure;
				const int turn_before = state.turn;
				const std::size_t mark = buffers.game_log.events.size();
				if (!state.player_phase) {
					action.kind = ActionKind::StartTurn;
					state = step(state, action, buffers.game_log);
				} else {
					action = choose(cfg, state, policy_rng, buffers);
					RulesState next_state = step(state, action, buffers.game_log);
					const Stance stance_after = next_state.stance;
					log_decision(cfg, game, 0, state, static_cast<int>(buffers.legal.size()), action,
							buffers.audit_blind, buffers.audit_valid,
							buffers.audit_strict, buffers.audit_strict_valid,
							emit_stance, stance_before, stance_after, buffers);
					state = std::move(next_state);
				}
				if (hook_report.enabled) {
					observe_fight(track, state.catalog, stance_before, allure_before, turn_before, action,
							buffers.game_log, mark);
				}
			}
			if (hook_report.enabled) {
				push_fight(hook_report, track, state);
			}
			write_game_line(out, game_seed, game, cfg.policy, outcome, state, buffers.game_log, hook_out);
		}
		return 0;
	}

	for (int game = 0; game < cfg.games; ++game) {
		const std::uint64_t game_seed = cfg.seed + static_cast<std::uint64_t>(game);
		RunSession run = cfg.run_session;
		run.run_seed = game_seed;
		run.fight_index = 0;
		run.finished = false;
		run.won = false;

		SplitMix64 policy_rng(game_seed ^ kPolicyTag);
		buffers.game_log.events.clear();

		RulesState state = make_run_fight(run, cfg.catalog);
		int fights_won = 0;
		const int fight_count = run.fight_count();
		std::vector<int> fight_turns;
		fight_turns.reserve(static_cast<std::size_t>(fight_count));
		const char *outcome = nullptr;
		int actions = 0;
		FightTrack track;
		if (hook_report.enabled) {
			hook_report = FightReport{};
			hook_report.enabled = true;
			hook_report.model = cfg.hook_model_label;
			hook_report.params_id = cfg.hook_params_id;
			begin_fight_track(track, state);
		}

		for (;;) {
			const int live = enemies_alive(state);
			outcome = outcome_name(state.player_hp, live, state.turn, cfg.max_turns);
			if (outcome != nullptr) {
				if (std::string_view(outcome) == "win") {
					++fights_won;
					fight_turns.push_back(state.turn);
					if (hook_report.enabled) {
						push_fight(hook_report, track, state);
					}
					if (fights_won < fight_count) {
						NextFightResult nxt = next_fight(run, state, cfg.catalog);
						if (nxt.ok) {
							run = std::move(nxt.run);
							state = std::move(nxt.state);
							if (hook_report.enabled) {
								begin_fight_track(track, state);
							}
							outcome = nullptr;
							continue;
						}
					}
				} else {
					fight_turns.push_back(state.turn);
					if (hook_report.enabled) {
						push_fight(hook_report, track, state);
					}
				}
				break;
			}
			if (actions >= cfg.max_actions) {
				outcome = "timeout";
				fight_turns.push_back(state.turn);
				if (hook_report.enabled) {
					push_fight(hook_report, track, state);
				}
				break;
			}
			++actions;
			Action action;
			const Stance stance_before = state.stance;
			const int allure_before = state.allure;
			const int turn_before = state.turn;
			const std::size_t mark = buffers.game_log.events.size();
			if (!state.player_phase) {
				action.kind = ActionKind::StartTurn;
				state = step(state, action, buffers.game_log);
			} else {
				action = choose(cfg, state, policy_rng, buffers);
				RulesState next_state = step(state, action, buffers.game_log);
				const Stance stance_after = next_state.stance;
				log_decision(cfg, game, run.fight_index, state, static_cast<int>(buffers.legal.size()), action,
						buffers.audit_blind, buffers.audit_valid,
						buffers.audit_strict, buffers.audit_strict_valid,
						emit_stance, stance_before, stance_after, buffers);
				state = std::move(next_state);
			}
			if (hook_report.enabled) {
				observe_fight(track, state.catalog, stance_before, allure_before, turn_before, action,
						buffers.game_log, mark);
			}
		}
		int total_turns = 0;
		for (int t : fight_turns) {
			total_turns += t;
		}
		write_run_game_line(out, game_seed, game, cfg.policy, outcome, fights_won,
				fight_count, fight_turns, total_turns, state, buffers.game_log, hook_out,
				cfg.has_payouts ? &cfg.payouts : nullptr);
	}
	return 0;
}

void collect_sim_legal(const RulesState &state, std::vector<Action> &legal) {
	Buffers buffers;
	collect_legal(state, buffers);
	legal = std::move(buffers.legal);
}

Action choose_policy_action(SimPolicy policy, const RulesState &state, bool *flipped) {
	Buffers buffers;
	Action action{ActionKind::EndTurn, 0, 0};
	switch (policy) {
	case SimPolicy::Greedy:
	case SimPolicy::GreedyBlind:
		action = choose_greedy(state, buffers);
		break;
	case SimPolicy::GreedyMeter:
		action = choose_scored(state, buffers, 1);
		break;
	case SimPolicy::GreedyStance:
		action = choose_scored(state, buffers, 2);
		break;
	case SimPolicy::GreedyBoth:
		action = choose_scored(state, buffers, 3);
		break;
	case SimPolicy::GreedyBlindStrict:
		action = choose_greedy_blind_strict(state, buffers);
		break;
	case SimPolicy::Random:
		break;
	}
	if (flipped != nullptr) {
		if (buffers.audit_hook_valid) {
			*flipped = buffers.chosen_flips;
		} else if (action.kind == ActionKind::PlayCard) {
			buffers.probe.events.clear();
			(void)step(state, action, buffers.probe);
			*flipped = probe_flipped(buffers.probe);
		} else {
			*flipped = false;
		}
	}
	return action;
}

} // namespace rp
