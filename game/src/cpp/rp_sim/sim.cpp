#include "rp_sim/sim.hpp"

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
};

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

Action choose(const SimConfig &cfg, const RulesState &state, SplitMix64 &policy_rng, Buffers &buffers) {
	if (cfg.policy == SimPolicy::Greedy) {
		return choose_greedy(state, buffers);
	}
	return choose_random(state, policy_rng, buffers);
}

void write_game_line(std::ostream &out, std::uint64_t game_seed, int game, SimPolicy policy,
		const char *outcome, const RulesState &state, const ReplayLog &log) {
	char fnv_hex[17];
	std::snprintf(fnv_hex, sizeof(fnv_hex), "%016llx",
			static_cast<unsigned long long>(fnv1a64(serialize_replay(log))));
	out << "{\"seed\":" << game_seed << ",\"game\":" << game << ",\"policy\":\"" << sim_policy_name(policy)
		<< "\",\"outcome\":\"" << outcome << "\",\"turns\":" << state.turn
		<< ",\"player_hp_end\":" << state.player_hp << ",\"enemies_alive_end\":" << enemies_alive(state)
		<< ",\"allure_end\":" << state.allure
		<< ",\"events\":" << log.events.size() << ",\"log_fnv1a\":\"" << fnv_hex << "\"}\n";
}

} // namespace

const char *sim_policy_name(SimPolicy policy) {
	return policy == SimPolicy::Greedy ? "greedy" : "random";
}

int run_sim(const SimConfig &cfg, std::ostream &out, std::ostream &err) {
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
	if (cfg.encounter.enemies.empty()) {
		err << "rp_sim: encounter has no enemies\n";
		return 1;
	}

	Buffers buffers;
	buffers.legal.reserve(32);
	buffers.probe.reserve(64);
	buffers.game_log.reserve(4096);

	for (int game = 0; game < cfg.games; ++game) {
		const std::uint64_t game_seed = cfg.seed + static_cast<std::uint64_t>(game);
		RulesState state = make_encounter(game_seed, cfg.catalog, cfg.encounter);
		SplitMix64 policy_rng(game_seed ^ kPolicyTag);
		buffers.game_log.events.clear();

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
			if (!state.player_phase) {
				action.kind = ActionKind::StartTurn;
			} else {
				action = choose(cfg, state, policy_rng, buffers);
			}
			state = step(state, action, buffers.game_log);
		}
		write_game_line(out, game_seed, game, cfg.policy, outcome, state, buffers.game_log);
	}
	return 0;
}

namespace {

std::string read_text_file(const std::filesystem::path &path, std::string &error) {
	std::ifstream in(path, std::ios::binary);
	if (!in) {
		error = "cannot open " + path.string();
		return {};
	}
	std::ostringstream buffer;
	buffer << in.rdbuf();
	return buffer.str();
}

/// Loads every sorted *.json in `dir` through load_card. Hard failures set
/// `error`; the sibling pass for shared primitives passes `lenient` so a bad
/// file there is skipped instead of failing the whole load.
bool load_cards_from_dir(const std::filesystem::path &dir, bool lenient, CardCatalog &built,
		std::string &error) {
	std::vector<std::filesystem::path> names;
	std::error_code ec;
	for (const auto &entry : std::filesystem::directory_iterator(dir, ec)) {
		if (entry.is_regular_file(ec) && entry.path().extension() == ".json") {
			names.push_back(entry.path());
		}
	}
	if (ec) {
		error = "cannot list " + dir.string();
		return false;
	}
	std::sort(names.begin(), names.end());
	for (const std::filesystem::path &name : names) {
		const std::string text = read_text_file(name, error);
		if (text.empty()) {
			return false;
		}
		const CardLoadResult loaded = load_card(text);
		if (!loaded.ok) {
			if (lenient) {
				continue;
			}
			error = name.filename().string() + ": " + loaded.error;
			return false;
		}
		if (find_card_index(built, loaded.card.id) >= 0) {
			if (lenient) {
				continue;
			}
			error = "duplicate card id '" + loaded.card.id + "' in " + dir.string();
			return false;
		}
		built.cards.push_back(std::move(loaded.card));
	}
	return true;
}

} // namespace

CatalogLoadResult load_catalog_dir(const std::filesystem::path &cards_dir,
		const std::filesystem::path &deck_path) {
	CatalogLoadResult result;
	std::string error;
	if (!std::filesystem::is_directory(cards_dir)) {
		result.error = "cards path is not a directory: " + cards_dir.string();
		return result;
	}

	CardCatalog built;
	if (!load_cards_from_dir(cards_dir, false, built, error)) {
		result.error = error;
		return result;
	}

	// Shared primitives: a deck may reference cards from a sibling p_a
	// directory (the P-B deck does) without duplicating their JSON.
	const std::filesystem::path shared_dir = cards_dir.parent_path() / "p_a";
	if (shared_dir != cards_dir && std::filesystem::is_directory(shared_dir)) {
		if (!load_cards_from_dir(shared_dir, true, built, error)) {
			result.error = error;
			return result;
		}
	}

	const std::string deck_json = read_text_file(deck_path, error);
	if (deck_json.empty()) {
		result.error = "deck: " + error;
		return result;
	}
	if (!apply_deck_json(deck_json, built, error)) {
		result.error = "deck " + deck_path.filename().string() + ": " + error;
		return result;
	}

	result.catalog = std::move(built);
	result.ok = true;
	return result;
}

} // namespace rp
