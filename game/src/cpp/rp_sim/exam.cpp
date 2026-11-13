#include "rp_sim/sim.hpp"

#include "rules_core/json.hpp"
#include "rules_core/rng.hpp"

#include <climits>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace rp {
namespace {

constexpr int kExamMaxPlays = 8;
/// `publish_reflection`: ending in Abandon arms Attack 9 twice. Composure arms
/// Block 10 and Weak, which deals no damage.
constexpr int kAsterAbandonReflect = 9 * 2;

struct ExamSnap {
	std::string id;
	bool generated = false;
	std::string pair_name;
	int player_hp = 25;
	int energy = 3;
	int allure = 0;
	Stance stance = Stance::Composure;
	bool climax_fired = false;
	std::vector<int> hand;
	std::vector<int> draw;
	int aster_hp = 40;
	std::string aster_intent;
	Stance aster_last = Stance::Composure;
	int thalassa_hp = 50;
	std::string thalassa_intent;
	bool thalassa_braced = false;
	bool thalassa_brace_spent = false;
};

struct ExamScore {
	bool have = false;
	int player_hp = 0;
	int enemy_hp = 0;
	int cards = 0;
	bool climax = false;
	Stance stance = Stance::Composure;
	std::vector<int> path;
	std::vector<std::string> seq;
};

bool better_exam(const ExamScore &left, const ExamScore &right) {
	if (left.player_hp != right.player_hp) {
		return left.player_hp > right.player_hp;
	}
	if (left.enemy_hp != right.enemy_hp) {
		return left.enemy_hp < right.enemy_hp;
	}
	if (left.cards != right.cards) {
		return left.cards < right.cards;
	}
	return left.path < right.path;
}

int enemy_hp_sum(const RulesState &state) {
	int sum = 0;
	for (const EnemyState &enemy : state.enemies) {
		sum += enemy.hp;
	}
	return sum;
}

std::string card_id_at(const RulesState &state, int hand_index) {
	if (hand_index < 0 || hand_index >= static_cast<int>(state.hand.size())) {
		return "card";
	}
	const int def = state.hand[static_cast<std::size_t>(hand_index)].def;
	if (def < 0 || def >= static_cast<int>(state.catalog.cards.size())) {
		return "card";
	}
	return state.catalog.cards[static_cast<std::size_t>(def)].id;
}

bool played_card(const ReplayLog &log) {
	for (const ReplayEvent &event : log.events) {
		if (event.kind == EventKind::CardPlayed) {
			return true;
		}
	}
	return false;
}

void consider_end(ExamScore &best, const RulesState &state, const std::vector<int> &path,
		const std::vector<std::string> &plays) {
	ReplayLog log;
	log.reserve(32);
	const RulesState after = step(state, Action{ActionKind::EndTurn, 0, 0}, log);
	ExamScore cand;
	cand.have = true;
	cand.player_hp = after.player_hp;
	cand.enemy_hp = enemy_hp_sum(after);
	cand.cards = static_cast<int>(plays.size());
	cand.climax = after.climax_fired;
	cand.stance = after.stance;
	cand.path = path;
	cand.seq = plays;
	cand.seq.emplace_back("end_turn");
	if (!best.have || better_exam(cand, best)) {
		best = std::move(cand);
	}
}

void search_turn(const RulesState &state, std::vector<int> &path, std::vector<std::string> &plays, ExamScore &best) {
	consider_end(best, state, path, plays);
	if (static_cast<int>(plays.size()) >= kExamMaxPlays) {
		return;
	}
	std::vector<Action> legal;
	collect_sim_legal(state, legal);
	for (int index = 0; index < static_cast<int>(legal.size()); ++index) {
		const Action &action = legal[static_cast<std::size_t>(index)];
		if (action.kind != ActionKind::PlayCard) {
			continue;
		}
		ReplayLog log;
		log.reserve(32);
		const RulesState next = step(state, action, log);
		if (!played_card(log)) {
			continue;
		}
		path.push_back(index);
		plays.push_back(card_id_at(state, action.hand_index));
		search_turn(next, path, plays, best);
		plays.pop_back();
		path.pop_back();
	}
}

ExamScore optimal_turn(const RulesState &state) {
	ExamScore best;
	std::vector<int> path;
	std::vector<std::string> plays;
	search_turn(state, path, plays, best);
	return best;
}

std::int64_t damage_block_points(const ReplayLog &log) {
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

std::int64_t allure_points(const ReplayLog &log) {
	std::int64_t score = 0;
	for (const ReplayEvent &event : log.events) {
		if (event.kind == EventKind::MeterChanged) {
			score += static_cast<std::int64_t>(event.b) - event.a;
		}
	}
	return score;
}

bool log_flipped(const ReplayLog &log) {
	for (const ReplayEvent &event : log.events) {
		if (event.kind == EventKind::StanceFlipped) {
			return true;
		}
	}
	return false;
}

struct TerminalView {
	int player_hp = 0;
	int enemy_hp = 0;
	Stance stance = Stance::Composure;
	bool climax = false;
};

TerminalView view_end(const RulesState &state) {
	ReplayLog log;
	log.reserve(32);
	const RulesState after = step(state, Action{ActionKind::EndTurn, 0, 0}, log);
	TerminalView view;
	view.player_hp = after.player_hp;
	view.enemy_hp = enemy_hp_sum(after);
	view.stance = after.stance;
	view.climax = after.climax_fired;
	return view;
}

/// Exam rollout value. The two skills price different public facts, which is
/// what makes a transfer check identified on the control.
///
/// Meter (and the public greedy baseline) price the shown intent: player HP
/// after that intent, with enemy HP as a tie-break. A Climax skip is already
/// in that HP, so the flat +8 stand-in is not added again. Allure is one HP
/// per point, the same [H] weight as the run.
///
/// Stance prices the myopic damage/block line, the [H] flip and Abandon-end
/// bonuses, and — only against Aster — the reflection the stance just
/// published. Abandon's next row is Attack 9 twice (18). That hit is not in
/// this turn's HP. The meter skill does not price it. Composure's next row
/// deals no damage.
///
/// `greedy_both` prices both facts.
std::int64_t seen_action_value(SimPolicy policy, const ReplayLog *card_log, const RulesState *after_card,
		const TerminalView &ended, bool aster) {
	const bool stance_skill = policy == SimPolicy::GreedyStance || policy == SimPolicy::GreedyBoth;
	const bool meter_skill = policy == SimPolicy::GreedyMeter || policy == SimPolicy::GreedyBoth ||
			policy == SimPolicy::Greedy || policy == SimPolicy::GreedyBlind;
	if (meter_skill && !stance_skill) {
		std::int64_t score = static_cast<std::int64_t>(ended.player_hp) * 100 - ended.enemy_hp;
		if (card_log != nullptr && policy != SimPolicy::Greedy && policy != SimPolicy::GreedyBlind) {
			score += allure_points(*card_log) * 100;
		}
		return score;
	}
	std::int64_t score = 0;
	if (card_log != nullptr) {
		score += damage_block_points(*card_log) * 100;
		if (log_flipped(*card_log)) {
			score += 2 * 100;
		}
		if (after_card != nullptr && after_card->stance == Stance::Abandon) {
			score += 2 * 100;
		}
	}
	if (aster && ended.stance == Stance::Abandon) {
		score -= static_cast<std::int64_t>(kAsterAbandonReflect) * 100;
	}
	if (policy == SimPolicy::GreedyBoth) {
		score += static_cast<std::int64_t>(ended.player_hp) * 100 - ended.enemy_hp;
		if (card_log != nullptr) {
			score += allure_points(*card_log) * 100;
		}
	}
	return score;
}

ExamScore policy_turn(SimPolicy policy, RulesState state, bool aster) {
	ExamScore score;
	score.have = true;
	for (int n = 0; n < kExamMaxPlays; ++n) {
		std::vector<Action> legal;
		collect_sim_legal(state, legal);
		const TerminalView end_here = view_end(state);
		std::int64_t best_score = seen_action_value(policy, nullptr, nullptr, end_here, aster);
		Action best{ActionKind::EndTurn, 0, 0};
		for (const Action &action : legal) {
			if (action.kind != ActionKind::PlayCard) {
				continue;
			}
			ReplayLog log;
			log.reserve(32);
			const RulesState next = step(state, action, log);
			if (!played_card(log)) {
				continue;
			}
			const TerminalView ended = view_end(next);
			const std::int64_t value = seen_action_value(policy, &log, &next, ended, aster);
			if (value > best_score) {
				best_score = value;
				best = action;
			}
		}
		if (best.kind != ActionKind::PlayCard) {
			break;
		}
		score.seq.push_back(card_id_at(state, best.hand_index));
		ReplayLog log;
		log.reserve(32);
		const RulesState next = step(state, best, log);
		if (!played_card(log)) {
			score.seq.pop_back();
			break;
		}
		state = next;
	}
	score.cards = static_cast<int>(score.seq.size());
	const TerminalView ended = view_end(state);
	score.player_hp = ended.player_hp;
	score.enemy_hp = ended.enemy_hp;
	score.climax = ended.climax;
	score.stance = ended.stance;
	score.seq.emplace_back("end_turn");
	return score;
}

CardInstance exam_instance(const CardCatalog &catalog, int def) {
	CardInstance card;
	card.def = def;
	if (def >= 0 && def < static_cast<int>(catalog.cards.size())) {
		card.retain = catalog.cards[static_cast<std::size_t>(def)].retain;
	}
	return card;
}

bool set_published_intent(EnemyState &enemy, std::string_view name, std::string &error) {
	std::vector<IntentAction> step;
	if (name == "attack9x2") {
		step.push_back(IntentAction{IntentKind::Attack, 9, 2});
	} else if (name == "block10_weak") {
		step.push_back(IntentAction{IntentKind::Block, 10, 1});
		step.push_back(IntentAction{IntentKind::Weak, 0, 1});
	} else if (name == "charge") {
		step.push_back(IntentAction{IntentKind::Charge, 0, 1});
	} else if (name == "attack16") {
		step.push_back(IntentAction{IntentKind::Attack, 16, 1});
	} else if (name == "attack8x2") {
		step.push_back(IntentAction{IntentKind::Attack, 8, 2});
	} else if (name == "block8") {
		step.push_back(IntentAction{IntentKind::Block, 8, 1});
	} else {
		error = "unknown exam intent '" + std::string(name) + "'";
		return false;
	}
	enemy.intent_cycle.clear();
	enemy.intent_cycle.push_back(std::move(step));
	enemy.intent_index = 0;
	const IntentAction &shown = enemy.intent_cycle.front().front();
	enemy.intent = shown.kind;
	enemy.intent_amount = shown.amount;
	enemy.intent_times = shown.times < 1 ? 1 : shown.times;
	return true;
}

RulesState make_exam_state(const CardCatalog &catalog, std::uint64_t seed, const ExamSnap &snap, bool aster,
		std::string &error) {
	RulesState state = make_state(seed, catalog);
	state.draw_pile.clear();
	state.hand.clear();
	state.discard_pile.clear();
	state.player_phase = true;
	state.turn = 0;
	state.energy = snap.energy;
	state.player_hp = snap.player_hp;
	state.player_hp_max = snap.player_hp;
	state.block = 0;
	state.retained_block = 0;
	state.allure = snap.allure;
	state.stance = snap.stance;
	state.climax_fired = snap.climax_fired;
	state.hook_flip_used = false;
	for (int def : snap.hand) {
		state.hand.push_back(exam_instance(catalog, def));
	}
	for (int def : snap.draw) {
		state.draw_pile.push_back(exam_instance(catalog, def));
	}
	EnemyState enemy;
	enemy.hp = aster ? snap.aster_hp : snap.thalassa_hp;
	enemy.reflect_stance = aster;
	if (!aster) {
		enemy.brace = snap.thalassa_braced && !snap.thalassa_brace_spent;
		enemy.brace_spent = snap.thalassa_brace_spent;
	}
	const std::string &intent = aster ? snap.aster_intent : snap.thalassa_intent;
	if (!set_published_intent(enemy, intent, error)) {
		return state;
	}
	state.enemies.push_back(std::move(enemy));
	return state;
}

void write_seq(std::ostream &out, const std::vector<std::string> &seq) {
	out << "[";
	for (std::size_t i = 0; i < seq.size(); ++i) {
		if (i > 0) {
			out << ",";
		}
		out << "\"" << seq[i] << "\"";
	}
	out << "]";
}

const char *first_of(const std::vector<std::string> &seq) {
	if (seq.empty()) {
		return "";
	}
	return seq.front().c_str();
}

const char *stance_token(Stance stance) {
	return stance == Stance::Abandon ? "abandon" : "composure";
}

/// Damage on the intent `publish_reflection` arms when the turn ended in
/// Abandon: Attack 9, twice. Composure's row is Block 10 and Weak. Thalassa
/// does not reflect, so the penalty is 0 there.
int published_reflect(const char *boss, Stance stance) {
	if (boss != nullptr && std::string_view(boss) == "aster" && stance == Stance::Abandon) {
		return kAsterAbandonReflect;
	}
	return 0;
}

void write_exam_row(std::ostream &out, const SimConfig &cfg, const ExamSnap &snap, const char *boss,
		const char *intent, const ExamScore &optimal, const ExamScore &policy, SimPolicy which,
		bool optima_agree) {
	const std::string model = cfg.hook_model_label.empty() ? "off" : cfg.hook_model_label;
	const std::string params = cfg.hook_params_id.empty() ? "none" : cfg.hook_params_id;
	out << "{\"row\":\"exam\",\"fixture_id\":\"" << snap.id << "\",\"generated\":"
		<< (snap.generated ? "true" : "false") << ",\"pair\":\"" << snap.pair_name << "\",\"boss\":\"" << boss
		<< "\",\"template\":\"" << intent << "\",\"hook_model\":\"" << model << "\",\"hook_params_id\":\""
		<< params << "\",\"policy\":\"" << sim_policy_name(which) << "\",\"optimal_seq\":";
	write_seq(out, optimal.seq);
	out << ",\"policy_seq\":";
	write_seq(out, policy.seq);
	out << ",\"agree_optimal\":" << (optima_agree ? "true" : "false") << ",\"optimal_first\":\""
		<< first_of(optimal.seq) << "\",\"policy_first\":\"" << first_of(policy.seq)
		<< "\",\"optimal_hp\":" << optimal.player_hp << ",\"optimal_enemy_hp\":" << optimal.enemy_hp
		<< ",\"policy_hp\":" << policy.player_hp << ",\"policy_enemy_hp\":" << policy.enemy_hp
		<< ",\"optimal_stance\":\"" << stance_token(optimal.stance) << "\",\"policy_stance\":\""
		<< stance_token(policy.stance) << "\",\"optimal_climax\":" << (optimal.climax ? "true" : "false")
		<< ",\"policy_climax\":" << (policy.climax ? "true" : "false") << ",\"optimal_reflect\":"
		<< published_reflect(boss, optimal.stance) << ",\"policy_reflect\":" << published_reflect(boss, policy.stance)
		<< "}\n";
}

void emit_snap(const SimConfig &cfg, const ExamSnap &snap, std::uint64_t seed, std::ostream &out, std::string &error) {
	const RulesState aster = make_exam_state(cfg.catalog, seed, snap, true, error);
	if (!error.empty()) {
		return;
	}
	const RulesState thalassa = make_exam_state(cfg.catalog, seed, snap, false, error);
	if (!error.empty()) {
		return;
	}
	const ExamScore aster_best = optimal_turn(aster);
	const ExamScore thalassa_best = optimal_turn(thalassa);
	const bool agree = aster_best.seq == thalassa_best.seq;
	const SimPolicy policies[] = {
			SimPolicy::Greedy, SimPolicy::GreedyMeter, SimPolicy::GreedyStance, SimPolicy::GreedyBoth};
	for (SimPolicy policy : policies) {
		const ExamScore aster_line = policy_turn(policy, aster, true);
		const ExamScore thalassa_line = policy_turn(policy, thalassa, false);
		write_exam_row(out, cfg, snap, "aster", snap.aster_intent.c_str(), aster_best, aster_line, policy, agree);
		write_exam_row(out, cfg, snap, "thalassa", snap.thalassa_intent.c_str(), thalassa_best, thalassa_line, policy,
				agree);
	}
}

bool parse_stance_name(const std::string &text, Stance &out) {
	if (text == "composure") {
		out = Stance::Composure;
		return true;
	}
	if (text == "abandon") {
		out = Stance::Abandon;
		return true;
	}
	return false;
}

int json_int_or(const JsonValue &object, const char *key, int fallback, bool &ok, std::string &error) {
	const JsonValue *field = json_field(object, key);
	if (field == nullptr) {
		return fallback;
	}
	if (field->type != JsonValue::Type::Number) {
		error = std::string(key) + " must be an integer";
		ok = false;
		return fallback;
	}
	return static_cast<int>(field->number);
}

bool load_hand(const CardCatalog &catalog, const JsonValue &array, std::vector<int> &out, std::string &error) {
	if (array.type != JsonValue::Type::Array) {
		error = "hand must be an array of card ids";
		return false;
	}
	for (const JsonValue &entry : array.array) {
		if (entry.type != JsonValue::Type::String) {
			error = "hand entry must be a card id";
			return false;
		}
		const int index = find_card_index(catalog, entry.string);
		if (index < 0) {
			error = "hand card not in catalog: " + entry.string;
			return false;
		}
		out.push_back(index);
	}
	return true;
}

bool load_bank(const CardCatalog &catalog, const std::filesystem::path &path, std::vector<ExamSnap> &out,
		std::string &error) {
	std::ifstream in(path, std::ios::binary);
	if (!in) {
		error = "cannot open exam bank " + path.string();
		return false;
	}
	std::ostringstream buffer;
	buffer << in.rdbuf();
	const JsonParseResult parsed = parse_json(buffer.str());
	if (!parsed.ok) {
		error = parsed.error;
		return false;
	}
	const JsonValue *fixtures = json_field(parsed.value, "fixtures");
	if (fixtures == nullptr || fixtures->type != JsonValue::Type::Array) {
		error = "exam bank needs a fixtures array";
		return false;
	}
	for (const JsonValue &row : fixtures->array) {
		if (row.type != JsonValue::Type::Object) {
			error = "fixture must be an object";
			return false;
		}
		ExamSnap snap;
		const JsonValue *id = json_field(row, "id");
		if (id == nullptr || id->type != JsonValue::Type::String || id->string.empty()) {
			error = "fixture id is required";
			return false;
		}
		snap.id = id->string;
		snap.pair_name = "authored";
		bool ok = true;
		snap.player_hp = json_int_or(row, "player_hp", 25, ok, error);
		snap.energy = json_int_or(row, "energy", 3, ok, error);
		snap.allure = json_int_or(row, "allure", 0, ok, error);
		snap.aster_hp = json_int_or(row, "aster_hp", 40, ok, error);
		snap.thalassa_hp = json_int_or(row, "thalassa_hp", 50, ok, error);
		if (!ok) {
			return false;
		}
		if (const JsonValue *stance = json_field(row, "stance")) {
			if (stance->type != JsonValue::Type::String || !parse_stance_name(stance->string, snap.stance)) {
				error = snap.id + ": stance must be composure or abandon";
				return false;
			}
		}
		if (const JsonValue *last = json_field(row, "aster_last_stance")) {
			if (last->type != JsonValue::Type::String || !parse_stance_name(last->string, snap.aster_last)) {
				error = snap.id + ": aster_last_stance must be composure or abandon";
				return false;
			}
		}
		if (const JsonValue *fired = json_field(row, "climax_fired")) {
			if (fired->type != JsonValue::Type::Bool) {
				error = snap.id + ": climax_fired must be a bool";
				return false;
			}
			snap.climax_fired = fired->boolean;
		}
		if (const JsonValue *braced = json_field(row, "thalassa_braced")) {
			if (braced->type != JsonValue::Type::Bool) {
				error = snap.id + ": thalassa_braced must be a bool";
				return false;
			}
			snap.thalassa_braced = braced->boolean;
		}
		if (const JsonValue *spent = json_field(row, "thalassa_brace_spent")) {
			if (spent->type != JsonValue::Type::Bool) {
				error = snap.id + ": thalassa_brace_spent must be a bool";
				return false;
			}
			snap.thalassa_brace_spent = spent->boolean;
		}
		const JsonValue *aster_intent = json_field(row, "aster_intent");
		const JsonValue *thalassa_intent = json_field(row, "thalassa_intent");
		const JsonValue *hand = json_field(row, "hand");
		if (aster_intent == nullptr || aster_intent->type != JsonValue::Type::String ||
				thalassa_intent == nullptr || thalassa_intent->type != JsonValue::Type::String || hand == nullptr) {
			error = snap.id + ": hand, aster_intent, and thalassa_intent are required";
			return false;
		}
		snap.aster_intent = aster_intent->string;
		snap.thalassa_intent = thalassa_intent->string;
		if (!load_hand(catalog, *hand, snap.hand, error)) {
			error = snap.id + ": " + error;
			return false;
		}
		out.push_back(std::move(snap));
	}
	return true;
}

void generate_snaps(const CardCatalog &catalog, int count, std::uint64_t seed_base, std::vector<ExamSnap> &out) {
	const int allure_set[] = {0, 2, 4, 6, 8, 9};
	const char *aster_intents[] = {"block10_weak", "attack9x2", "block10_weak", "attack9x2"};
	const char *thalassa_intents[] = {"charge", "attack16", "attack8x2", "charge"};
	const bool braced[] = {false, false, true, false};
	const char *names[] = {"aster_block_thalassa_charge", "aster_attack_thalassa_16", "aster_block_thalassa_brace",
			"aster_attack_thalassa_charge"};
	for (int i = 0; i < count; ++i) {
		SplitMix64 rng(seed_base + static_cast<std::uint64_t>(i));
		std::vector<int> deck = catalog.starting_deck;
		for (int n = static_cast<int>(deck.size()) - 1; n > 0; --n) {
			const int swap_at = static_cast<int>(rng.next() % static_cast<std::uint64_t>(n + 1));
			std::swap(deck[static_cast<std::size_t>(n)], deck[static_cast<std::size_t>(swap_at)]);
		}
		ExamSnap snap;
		char id[16];
		std::snprintf(id, sizeof(id), "G%04d", i + 1);
		snap.id = id;
		snap.generated = true;
		const int pair = static_cast<int>(rng.next() % 4ULL);
		snap.pair_name = names[pair];
		snap.aster_intent = aster_intents[pair];
		snap.thalassa_intent = thalassa_intents[pair];
		snap.thalassa_braced = braced[pair];
		snap.player_hp = 25;
		snap.energy = 3;
		snap.allure = allure_set[rng.next() % 6ULL];
		snap.stance = (rng.next() % 2ULL) == 0 ? Stance::Composure : Stance::Abandon;
		snap.aster_last = (rng.next() % 2ULL) == 0 ? Stance::Composure : Stance::Abandon;
		snap.aster_hp = 40;
		snap.thalassa_hp = 50;
		const int take = deck.size() < 5 ? static_cast<int>(deck.size()) : 5;
		for (int c = 0; c < take; ++c) {
			snap.hand.push_back(deck[static_cast<std::size_t>(c)]);
		}
		out.push_back(std::move(snap));
	}
}

} // namespace

int run_exams(const SimConfig &cfg, const std::filesystem::path &bank_path, int generate_n, std::ostream &out,
		std::ostream &err) {
	if (cfg.catalog.cards.empty()) {
		err << "rp_sim: exam catalog has no cards\n";
		return 1;
	}
	if (bank_path.empty() && generate_n <= 0) {
		err << "rp_sim: --exam-bank or --exam-generate is required\n";
		return 1;
	}
	std::vector<ExamSnap> snaps;
	std::string error;
	if (!bank_path.empty()) {
		if (!load_bank(cfg.catalog, bank_path, snaps, error)) {
			err << "rp_sim: " << error << "\n";
			return 1;
		}
	}
	if (generate_n > 0) {
		generate_snaps(cfg.catalog, generate_n, cfg.seed, snaps);
	}
	for (std::size_t i = 0; i < snaps.size(); ++i) {
		const std::uint64_t seed = cfg.seed + static_cast<std::uint64_t>(i);
		error.clear();
		emit_snap(cfg, snaps[i], seed, out, error);
		if (!error.empty()) {
			err << "rp_sim: exam " << snaps[i].id << ": " << error << "\n";
			return 1;
		}
	}
	return 0;
}

} // namespace rp
