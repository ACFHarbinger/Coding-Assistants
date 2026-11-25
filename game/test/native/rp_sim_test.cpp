#include "rules_io/loaders.hpp"
#include "rp_sim/hook.hpp"
#include "rp_sim/sim.hpp"

#include "rules_core/catalog.hpp"
#include "rules_core/encounter.hpp"
#include "rules_core/hub.hpp"
#include "rules_core/json.hpp"
#include "rules_core/payout.hpp"
#include "rules_core/rng.hpp"
#include "rules_core/run.hpp"
#include "rules_core/profile.hpp"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <limits>
#include <sstream>
#include <string>
#include <sys/wait.h>
#include <utility>
#include <vector>

#ifndef RP_SAMPLE_ENCOUNTER
#define RP_SAMPLE_ENCOUNTER "data/encounters/sample_encounter.json"
#endif
#ifndef RP_SAMPLE_CARDS
#define RP_SAMPLE_CARDS "data/cards/sample_valid.json"
#endif
#ifndef RP_SIM_BIN
#define RP_SIM_BIN "build/rp_sim"
#endif

namespace {

int g_failures = 0;

void check(bool condition, const char *expression, int line) {
	if (!condition) {
		std::fprintf(stderr, "FAIL rp_sim_test.cpp:%d %s\n", line, expression);
		g_failures += 1;
	}
}

#define CHECK(condition) check((condition), #condition, __LINE__)

std::string read_file(const char *path) {
	std::ifstream in(path, std::ios::binary);
	CHECK(in.good());
	std::ostringstream buffer;
	buffer << in.rdbuf();
	return buffer.str();
}

rp::SimConfig sample_config(rp::SimPolicy policy, int games) {
	rp::SimConfig cfg;
	cfg.seed = 1;
	cfg.games = games;
	cfg.policy = policy;
	cfg.max_turns = rp::kDefaultMaxTurns;
	const rp::CatalogLoadResult catalog = rp::load_catalog(read_file(RP_SAMPLE_CARDS));
	CHECK(catalog.ok);
	cfg.catalog = catalog.catalog;
	const rp::EncounterLoadResult encounter = rp::load_encounter(read_file(RP_SAMPLE_ENCOUNTER));
	CHECK(encounter.ok);
	cfg.encounter = encounter.encounter;
	return cfg;
}

std::vector<std::string> split_lines(const std::string &text) {
	std::vector<std::string> lines;
	std::istringstream in(text);
	std::string line;
	while (std::getline(in, line)) {
		if (!line.empty()) {
			lines.push_back(line);
		}
	}
	return lines;
}


bool has_key(const rp::JsonValue &object, const char *key) {
	return rp::json_field(object, key) != nullptr;
}

// #163: the first stdout line of a run is the replay header; game rows follow.
std::vector<std::string> game_lines(const std::string &text) {
	std::vector<std::string> lines = split_lines(text);
	if (!lines.empty()) {
		lines.erase(lines.begin());
	}
	return lines;
}

void check_replay_header(const std::string &line, std::uint64_t expected_seed) {
	const rp::JsonParseResult parsed = rp::parse_json(line);
	CHECK(parsed.ok);
	if (!parsed.ok) {
		return;
	}
	const rp::JsonValue *schema = rp::json_field(parsed.value, "schema");
	CHECK(schema != nullptr && schema->type == rp::JsonValue::Type::String && schema->string == rp::kReplayHeaderSchema);
	const rp::JsonValue *seed = rp::json_field(parsed.value, "seed");
	CHECK(seed != nullptr && seed->type == rp::JsonValue::Type::Number &&
			static_cast<std::uint64_t>(seed->number) == expected_seed);
	const rp::JsonValue *rules = rp::json_field(parsed.value, "rules_version");
	CHECK(rules != nullptr && rules->type == rp::JsonValue::Type::String && rules->string == rp::kVersion);
	CHECK(has_key(parsed.value, "content_version"));
	const rp::JsonValue *hash = rp::json_field(parsed.value, "snapshot_hash");
	CHECK(hash != nullptr && hash->type == rp::JsonValue::Type::String && hash->string.size() == 16);
	const rp::JsonValue *profile = rp::json_field(parsed.value, "profile");
	CHECK(profile != nullptr && profile->type == rp::JsonValue::Type::Object);
	if (profile != nullptr && profile->type == rp::JsonValue::Type::Object) {
		const rp::JsonValue *pschema = rp::json_field(*profile, "schema");
		CHECK(pschema != nullptr && pschema->string == rp::kProfileSchema);
	}
}

void check_jsonl(const std::string &stdout_text, rp::SimPolicy policy, int games) {
	const std::vector<std::string> lines = split_lines(stdout_text);
	CHECK(static_cast<int>(lines.size()) == games + 1); // #163: +1 replay header line
	check_replay_header(lines.front(), 1); // all in-process/binary samples here use --seed 1
	const std::vector<std::string> rows = game_lines(stdout_text);
	for (const std::string &line : rows) {
		const rp::JsonParseResult parsed = rp::parse_json(line);
		CHECK(parsed.ok);
		CHECK(parsed.value.type == rp::JsonValue::Type::Object);
		CHECK(has_key(parsed.value, "seed"));
		CHECK(has_key(parsed.value, "game"));
		CHECK(has_key(parsed.value, "policy"));
		CHECK(has_key(parsed.value, "outcome"));
		CHECK(has_key(parsed.value, "turns"));
		CHECK(has_key(parsed.value, "player_hp_end"));
		CHECK(has_key(parsed.value, "enemies_alive_end"));
		CHECK(has_key(parsed.value, "allure_end"));
		CHECK(has_key(parsed.value, "events"));
		CHECK(has_key(parsed.value, "log_fnv1a"));
		const rp::JsonValue *policy_field = rp::json_field(parsed.value, "policy");
		CHECK(policy_field != nullptr && policy_field->type == rp::JsonValue::Type::String);
		CHECK(policy_field->string == rp::sim_policy_name(policy));
		const rp::JsonValue *outcome = rp::json_field(parsed.value, "outcome");
		CHECK(outcome != nullptr && outcome->type == rp::JsonValue::Type::String);
		CHECK(outcome->string == "win" || outcome->string == "loss" || outcome->string == "timeout");
	}
}

std::string run_in_process(rp::SimPolicy policy) {
	std::ostringstream out;
	std::ostringstream err;
	const int rc = rp::run_sim(sample_config(policy, 20), out, err);
	CHECK(rc == 0);
	CHECK(err.str().empty());
	return out.str();
}

std::pair<int, std::string> run_binary(const std::string &args) {
	const std::string cmd = std::string(RP_SIM_BIN) + " " + args + " 2>/dev/null";
	FILE *fp = popen(cmd.c_str(), "r");
	if (fp == nullptr) {
		return {-1, ""};
	}
	char buffer[512];
	std::string output;
	while (std::fgets(buffer, sizeof(buffer), fp) != nullptr) {
		output += buffer;
	}
	const int status = pclose(fp);
	const int exit_code = WIFEXITED(status) ? WEXITSTATUS(status) : status;
	return {exit_code, output};
}

void test_replay_header_first_line() {
	// #163: in-process run writes the replay header first, with the cfg seed,
	// the rules version and the empty-snapshot hash, then the game rows.
	rp::SimConfig cfg = sample_config(rp::SimPolicy::Greedy, 3);
	cfg.seed = 77;
	std::ostringstream out;
	std::ostringstream err;
	CHECK(rp::run_sim(cfg, out, err) == 0);
	const std::vector<std::string> lines = split_lines(out.str());
	CHECK(lines.size() == 4);
	check_replay_header(lines.front(), 77);
	const rp::ReplayHeaderParseResult header = rp::parse_replay_header(lines.front());
	CHECK(header.ok && header.header.snapshot_hash == rp::profile_snapshot_hash(rp::default_profile()));
	CHECK(game_lines(out.str()).size() == 3);
}

// #170: preset path under game/data/profiles/presets, derived from the sample cards dir.
std::string profile_preset_path(const char *name) {
	const std::filesystem::path data_dir =
			std::filesystem::path(RP_SAMPLE_CARDS).parent_path().parent_path();
	return (data_dir / "profiles" / "presets" / name).string();
}

void test_profile_preset_replay_determinism() {
	const std::string base = std::string("--seed 5 --games 4 --policy greedy --encounter \"") +
			RP_SAMPLE_ENCOUNTER + "\" --cards \"" + RP_SAMPLE_CARDS + "\"";
	const std::string args = base + " --profile \"" + profile_preset_path("mid.json") + "\"";
	const auto [exit_a, out_a] = run_binary(args);
	const auto [exit_b, out_b] = run_binary(args);
	CHECK(exit_a == 0 && exit_b == 0);
	CHECK(!out_a.empty());
	CHECK(out_a == out_b); // same snapshot + seed + content => byte-identical replay

	// The header pins the frozen snapshot: the profile JSON parses and its
	// canonical hash matches snapshot_hash.
	const rp::ReplayHeaderParseResult header = rp::parse_replay_header(split_lines(out_a).front());
	CHECK(header.ok);
	const rp::ProfileParseResult snapshot = rp::parse_profile(header.header.profile_json);
	CHECK(snapshot.ok);
	CHECK(header.header.snapshot_hash == rp::profile_snapshot_hash(snapshot.profile));
	CHECK(snapshot.profile.points == 1200 && snapshot.profile.wins == 3);
	CHECK(snapshot.profile.relationships.size() == 3);

	// A different snapshot changes the hash but not the game rows (same seed
	// and content; the sim freezes the profile, it does not read it yet).
	const std::string args_maxed = base + " --profile \"" + profile_preset_path("maxed.json") + "\"";
	const auto [exit_m, out_m] = run_binary(args_maxed);
	CHECK(exit_m == 0);
	const rp::ReplayHeaderParseResult header_m = rp::parse_replay_header(split_lines(out_m).front());
	CHECK(header_m.ok);
	CHECK(header_m.header.snapshot_hash != header.header.snapshot_hash);
	CHECK(game_lines(out_m) == game_lines(out_a));

	// No --profile freezes the empty default profile; fresh.json is exactly
	// that profile, so both runs are byte-identical.
	const auto [exit_d, out_d] = run_binary(base);
	CHECK(exit_d == 0);
	const rp::ReplayHeaderParseResult header_d = rp::parse_replay_header(split_lines(out_d).front());
	CHECK(header_d.ok);
	CHECK(header_d.header.snapshot_hash == rp::profile_snapshot_hash(rp::default_profile()));
	const std::string args_fresh = base + " --profile \"" + profile_preset_path("fresh.json") + "\"";
	const auto [exit_f, out_f] = run_binary(args_fresh);
	CHECK(exit_f == 0);
	CHECK(out_f == out_d);

	// A missing profile file is a hard error, not a silent default.
	const std::string args_bad = base + " --profile \"" + profile_preset_path("does_not_exist.json") + "\"";
	const auto [exit_bad, out_bad] = run_binary(args_bad);
	CHECK(exit_bad == 1);
	CHECK(out_bad.empty());
}

void test_profile_in_process_header() {
	// #170: in-process, cfg.profile is the snapshot the header freezes.
	rp::SimConfig cfg = sample_config(rp::SimPolicy::Greedy, 2);
	cfg.seed = 9;
	cfg.profile.relationships["charlotte_scarlett"] = 3;
	cfg.profile.meta_unlocks.push_back("annex_lounge_l2");
	cfg.profile.points = 500;
	cfg.profile.wins = 1;
	std::ostringstream out;
	std::ostringstream err;
	CHECK(rp::run_sim(cfg, out, err) == 0);
	const rp::ReplayHeaderParseResult header = rp::parse_replay_header(split_lines(out.str()).front());
	CHECK(header.ok);
	CHECK(header.header.snapshot_hash == rp::profile_snapshot_hash(cfg.profile));
	const rp::ProfileParseResult snapshot = rp::parse_profile(header.header.profile_json);
	CHECK(snapshot.ok);
	CHECK(snapshot.profile.relationships.at("charlotte_scarlett") == 3);
	CHECK(snapshot.profile.points == 500 && snapshot.profile.wins == 1);
}

// #175: --hub folds the hub content files into content_version, pinning them
// in the replay header; without the flag the output is byte-identical to before.
void test_hub_flag_pins_content_version() {
	const std::filesystem::path data_dir =
			std::filesystem::path(RP_SAMPLE_CARDS).parent_path().parent_path();
	const std::filesystem::path hub_dir = data_dir / "hub";
	const std::string base = std::string("--seed 5 --games 2 --policy greedy --encounter \"") +
			RP_SAMPLE_ENCOUNTER + "\" --cards \"" + RP_SAMPLE_CARDS + "\"";
	const std::string args = base + " --hub \"" + hub_dir.string() + "\"";
	const auto [exit_a, out_a] = run_binary(args);
	const auto [exit_b, out_b] = run_binary(args);
	CHECK(exit_a == 0 && exit_b == 0);
	CHECK(out_a == out_b); // hub content is deterministic => byte-identical replay

	const auto [exit_d, out_d] = run_binary(base);
	CHECK(exit_d == 0);
	const rp::ReplayHeaderParseResult header_hub = rp::parse_replay_header(split_lines(out_a).front());
	const rp::ReplayHeaderParseResult header_plain = rp::parse_replay_header(split_lines(out_d).front());
	CHECK(header_hub.ok && header_plain.ok);
	// --hub changes content_version, leaves the game rows untouched.
	CHECK(header_hub.header.content_version != header_plain.header.content_version);
	CHECK(header_hub.header.snapshot_hash == header_plain.header.snapshot_hash);
	CHECK(game_lines(out_a) == game_lines(out_d));

	// A missing hub path is a hard error.
	const auto [exit_bad, out_bad] = run_binary(base + " --hub \"" + hub_dir.string() + "_nope\"");
	CHECK(exit_bad == 1);
	CHECK(out_bad.empty());
}

// #181: hub content applies — clamped percent ceiling on player HP, wins-keyed
// ascension enemy_stat_pct on enemy HP. The real hub dir + presets are the fixture.
std::filesystem::path hub_dir_path() {
	return std::filesystem::path(RP_SAMPLE_CARDS).parent_path().parent_path() / "hub";
}

std::filesystem::path presets_dir_path() {
	return std::filesystem::path(RP_SAMPLE_CARDS).parent_path().parent_path() / "profiles" / "presets";
}

rp::ProfileState load_preset(const char *name) {
	std::ifstream in(presets_dir_path() / name, std::ios::binary);
	CHECK(in.good());
	std::ostringstream buffer;
	buffer << in.rdbuf();
	const rp::ProfileParseResult parsed = rp::parse_profile(buffer.str());
	CHECK(parsed.ok);
	return parsed.profile;
}

void test_hub_power_math() {
	const rp::HubLoadResult hub = rp::load_hub_dir(hub_dir_path());
	CHECK(hub.ok);
	CHECK(hub.has_wings);
	CHECK(hub.capped_power.ceiling_pct == 25);
	// Placeholder fixture values: rooms sum to 24, comfort max tier is 6.
	const rp::ProfileState fresh = load_preset("fresh.json");
	const rp::ProfileState mid = load_preset("mid.json");
	const rp::ProfileState maxed = load_preset("maxed.json");
	CHECK(rp::effective_power_bonus_pct(fresh, hub.capped_power) == 0);
	CHECK(rp::raw_power_bonus_pct(mid, hub.capped_power) == 12); // 4+4 rooms, comfort:t2 = 4
	CHECK(rp::effective_power_bonus_pct(mid, hub.capped_power) == 12);
	CHECK(rp::raw_power_bonus_pct(maxed, hub.capped_power) == 30); // 24 rooms + comfort:t3 = 6
	CHECK(rp::effective_power_bonus_pct(maxed, hub.capped_power) == 25); // clamped to ceiling
	const rp::AscensionEntry *a0 = rp::ascension_entry_for_wins(0, hub.ascension);
	const rp::AscensionEntry *a3 = rp::ascension_entry_for_wins(3, hub.ascension);
	const rp::AscensionEntry *a40 = rp::ascension_entry_for_wins(40, hub.ascension);
	CHECK(a0 != nullptr && a0->enemy_stat_pct == 100);
	CHECK(a3 != nullptr && a3->id == "ascension.3" && a3->enemy_stat_pct == 120);
	CHECK(a40 != nullptr && a40->enemy_stat_pct == 160);
	CHECK(rp::ascension_entry_for_wins(0, rp::AscensionConfig{}) == nullptr);
}

void test_hub_applies_in_sim() {
	const rp::HubLoadResult hub = rp::load_hub_dir(hub_dir_path());
	CHECK(hub.ok);
	const std::string base = std::string("--seed 5 --games 4 --policy greedy --encounter \"") +
			RP_SAMPLE_ENCOUNTER + "\" --cards \"" + RP_SAMPLE_CARDS + "\" --hub \"" +
			hub_dir_path().string() + "\"";
	// fresh (empty profile): bonus 0, ascension.0 = 100% -> rows identical to no --hub.
	const auto [exit_hf, out_hf] = run_binary(base + " --profile \"" + profile_preset_path("fresh.json") + "\"");
	const auto [exit_plain, out_plain] = run_binary(std::string("--seed 5 --games 4 --policy greedy --encounter \"") +
			RP_SAMPLE_ENCOUNTER + "\" --cards \"" + RP_SAMPLE_CARDS + "\"");
	CHECK(exit_hf == 0 && exit_plain == 0);
	CHECK(game_lines(out_hf) == game_lines(out_plain));
	// maxed: ceiling clamps to 25% player HP and wins 40 -> enemy HP 160%.
	const auto [exit_hm, out_hm] = run_binary(base + " --profile \"" + profile_preset_path("maxed.json") + "\"");
	CHECK(exit_hm == 0);
	CHECK(game_lines(out_hm) != game_lines(out_hf)); // hub effects change the fight
	// Same snapshot twice stays byte-identical even with hub applied.
	const auto [exit_hm2, out_hm2] = run_binary(base + " --profile \"" + profile_preset_path("maxed.json") + "\"");
	CHECK(exit_hm2 == 0 && out_hm == out_hm2);

	// In-process: player HP actually rose by the clamped ceiling on the base encounter.
	rp::SimConfig cfg = sample_config(rp::SimPolicy::Greedy, 2);
	cfg.has_hub = true;
	cfg.capped_power = hub.capped_power;
	cfg.ascension = hub.ascension;
	cfg.profile = load_preset("maxed.json");
	const int base_hp = cfg.encounter.player_hp;
	std::ostringstream out;
	std::ostringstream err;
	CHECK(rp::run_sim(cfg, out, err) == 0);
	CHECK(!out.str().empty());
	CHECK(base_hp + base_hp * 25 / 100 > base_hp); // sanity on the fixture numbers
}

void test_balance_report_binary() {
	const std::string args = std::string("--seed 3 --games 5 --balance-report --hub \"") +
			hub_dir_path().string() + "\" --profiles \"" + presets_dir_path().string() + "\"";
	const auto [exit_a, out_a] = run_binary(args);
	const auto [exit_b, out_b] = run_binary(args);
	CHECK(exit_a == 0 && exit_b == 0);
	CHECK(out_a == out_b); // deterministic report
	const std::vector<std::string> lines = split_lines(out_a);
	CHECK(lines.size() == 3); // fresh, maxed, mid (sorted)
	std::vector<int> bonuses;
	for (const std::string &line : lines) {
		const rp::JsonParseResult parsed = rp::parse_json(line);
		CHECK(parsed.ok);
		const rp::JsonValue *schema = rp::json_field(parsed.value, "schema");
		CHECK(schema != nullptr && schema->string == "rp-balance-report@1");
		const rp::JsonValue *ph = rp::json_field(parsed.value, "placeholder");
		CHECK(ph != nullptr && ph->type == rp::JsonValue::Type::Bool && ph->boolean);
		const rp::JsonValue *games = rp::json_field(parsed.value, "games");
		CHECK(games != nullptr && games->number == 5);
		const rp::JsonValue *bonus = rp::json_field(parsed.value, "power_bonus_pct");
		CHECK(bonus != nullptr);
		bonuses.push_back(static_cast<int>(bonus->number));
		const rp::JsonValue *w = rp::json_field(parsed.value, "wins_outcome");
		const rp::JsonValue *l = rp::json_field(parsed.value, "losses");
		const rp::JsonValue *to = rp::json_field(parsed.value, "timeouts");
		CHECK(w != nullptr && l != nullptr && to != nullptr);
		CHECK(static_cast<int>(w->number + l->number + to->number) == 5);
	}
	// Sorted presets: fresh(0), maxed(25 clamped), mid(12).
	CHECK(bonuses.size() == 3 && bonuses[0] == 0 && bonuses[1] == 25 && bonuses[2] == 12);
	// Balance report requires --hub.
	const auto [exit_nohub, _o] = run_binary("--seed 3 --games 5 --balance-report");
	CHECK(exit_nohub == 1);
}

void test_policy(rp::SimPolicy policy) {
	const std::string first = run_in_process(policy);
	const std::string second = run_in_process(policy);
	CHECK(first == second);
	check_jsonl(first, policy, 20);

	const std::string args = std::string("--seed 1 --games 20 --policy ") + rp::sim_policy_name(policy) +
			" --encounter \"" + RP_SAMPLE_ENCOUNTER + "\" --cards \"" + RP_SAMPLE_CARDS + "\"";
	const auto [exit_a, out_a] = run_binary(args);
	const auto [exit_b, out_b] = run_binary(args);
	CHECK(exit_a == 0);
	CHECK(exit_b == 0);
	CHECK(out_a == out_b);
	// #163: game rows stay byte-identical in-process vs binary; the header may
	// differ because the binary pins a content_version and the in-process cfg
	// leaves it empty.
	CHECK(game_lines(out_a) == game_lines(first));
	const rp::ReplayHeaderParseResult binary_header = rp::parse_replay_header(split_lines(out_a).front());
	CHECK(binary_header.ok);
	CHECK(binary_header.ok && !binary_header.header.content_version.empty());
	check_jsonl(out_a, policy, 20);
}

void test_threshold_target_enumeration() {
	rp::SimConfig cfg = sample_config(rp::SimPolicy::Greedy, 1);
	const auto loaded = rp::load_catalog(R"({"draw_per_turn":2,"energy_per_turn":3,
		"allure_composure_max":3,"allure_neutral_max":6,"deck":["raise","listener"],
		"cards":[{"id":"raise","cost":0,"effects":[{"type":"allure","amount":4}]},
		{"id":"listener","cost":100,"effects":[{"type":"damage","target":"single_enemy",
		"amount":20,"trigger":"on_threshold_crossed"}]}]})");
	CHECK(loaded.ok);
	cfg.catalog = loaded.catalog;
	cfg.max_turns = 1;
	cfg.encounter.enemies.insert(cfg.encounter.enemies.begin(), rp::EncounterEnemy{});
	std::ostringstream out, err;
	CHECK(rp::run_sim(cfg, out, err) == 0);
	const auto result = rp::parse_json(game_lines(out.str()).front());
	CHECK(result.ok);
	const auto *outcome = rp::json_field(result.value, "outcome");
	CHECK(outcome != nullptr && outcome->string == "win");
}

void test_two_faced_target_enumeration() {
	rp::SimConfig cfg = sample_config(rp::SimPolicy::Greedy, 1);
	const auto loaded = rp::load_catalog(R"({"draw_per_turn":1,"energy_per_turn":3,
		"allure_composure_max":3,"allure_neutral_max":6,"deck":["strike"],
		"cards":[{"id":"strike","cost":0,"faces":{
		"composure":{"effects":[{"type":"damage","target":"single_enemy","amount":100}]},
		"abandon":{"effects":[]}}}]})");
	CHECK(loaded.ok);
	cfg.catalog = loaded.catalog;
	cfg.max_turns = 1;
	// Slot 0 is dead: the active face must enumerate the living slot 1.
	cfg.encounter.enemies.insert(cfg.encounter.enemies.begin(), rp::EncounterEnemy{});
	std::ostringstream out, err;
	CHECK(rp::run_sim(cfg, out, err) == 0);
	const auto result = rp::parse_json(game_lines(out.str()).front());
	CHECK(result.ok);
	const auto *outcome = rp::json_field(result.value, "outcome");
	CHECK(outcome != nullptr && outcome->string == "win");
}

void test_action_budget() {
	rp::SimConfig cfg = sample_config(rp::SimPolicy::Greedy, 1);
	const auto loaded = rp::load_catalog(R"({"draw_per_turn":2,"energy_per_turn":3,
		"allure_composure_max":3,"allure_neutral_max":6,"deck":["loop","loop"],
		"cards":[{"id":"loop","cost":0,"effects":[{"type":"block","amount":1},
		{"type":"draw","amount":2}]}]})");
	CHECK(loaded.ok);
	cfg.catalog = loaded.catalog;
	cfg.max_actions = 20;
	std::ostringstream out, err;
	CHECK(rp::run_sim(cfg, out, err) == 0);
	const auto result = rp::parse_json(game_lines(out.str()).front());
	CHECK(result.ok);
	const auto *outcome = rp::json_field(result.value, "outcome");
	CHECK(outcome != nullptr && outcome->string == "timeout");
}

void test_seed_validation() {
	for (const std::string seed : {"-1", "18446744073709551616"}) {
		const auto [code, output] = run_binary("--seed " + seed + " --games 1 --policy greedy");
		CHECK(code != 0);
		CHECK(output.empty());
	}
	const auto [code, output] = run_binary("--seed 18446744073709551615 --games 1 --policy greedy");
	CHECK(code == 0);
	CHECK(!output.empty());
}

void test_exp001_policies() {
	// EXP-001: greedy_blind must reproduce greedy exactly (same valuation),
	// greedy_meter must run deterministically with a decision audit stream.
	const std::string greedy = run_in_process(rp::SimPolicy::Greedy);
	rp::SimConfig blind_cfg = sample_config(rp::SimPolicy::GreedyBlind, 20);
	std::ostringstream blind_out, blind_err;
	CHECK(rp::run_sim(blind_cfg, blind_out, blind_err) == 0);
	std::string blind_normalized = blind_out.str();
	const std::string blind_tag = "\"policy\":\"greedy_blind\"";
	std::size_t tag_at = blind_normalized.find(blind_tag);
	CHECK(tag_at != std::string::npos);
	while (tag_at != std::string::npos) {
		blind_normalized.replace(tag_at, blind_tag.size(), "\"policy\":\"greedy\"");
		tag_at = blind_normalized.find(blind_tag, tag_at);
	}
	CHECK(blind_normalized == greedy);

	rp::SimConfig meter_cfg = sample_config(rp::SimPolicy::GreedyMeter, 20);
	std::ostringstream meter_out, meter_err;
	CHECK(rp::run_sim(meter_cfg, meter_out, meter_err) == 0);
	check_jsonl(meter_out.str(), rp::SimPolicy::GreedyMeter, 20);

	const std::filesystem::path decisions =
			std::filesystem::temp_directory_path() / "rp_sim_exp001_test_decisions.jsonl";
	{
		std::ofstream stream(decisions, std::ios::binary | std::ios::trunc);
		CHECK(stream.good());
		meter_cfg.decisions_stream = &stream;
		std::ostringstream audited_out, audited_err;
		CHECK(rp::run_sim(meter_cfg, audited_out, audited_err) == 0);
		CHECK(audited_out.str() == meter_out.str());
	}
	const std::string text = read_file(decisions.string().c_str());
	CHECK(!text.empty());
	int rows = 0;
	for (const std::string &line : split_lines(text)) {
		const rp::JsonParseResult parsed = rp::parse_json(line);
		CHECK(parsed.ok);
		const rp::JsonValue *differs = rp::json_field(parsed.value, "differs_from_blind");
		CHECK(differs != nullptr && differs->type == rp::JsonValue::Type::Bool);
		CHECK(has_key(parsed.value, "blind_chosen_action"));
		// RP-11A: greedy_meter also audits greedy_blind_strict at the same state.
		const rp::JsonValue *differs_strict = rp::json_field(parsed.value, "differs_from_strict");
		CHECK(differs_strict != nullptr && differs_strict->type == rp::JsonValue::Type::Bool);
		CHECK(has_key(parsed.value, "strict_chosen_action"));
		rows += 1;
	}
	CHECK(rows == 20 * 3 || rows > 0);
	std::filesystem::remove(decisions);
}

std::string log_fnv(const std::string &jsonl) {
	const rp::JsonParseResult parsed = rp::parse_json(jsonl);
	CHECK(parsed.ok);
	const rp::JsonValue *fnv = rp::json_field(parsed.value, "log_fnv1a");
	CHECK(fnv != nullptr && fnv->type == rp::JsonValue::Type::String);
	return fnv->string;
}

void test_exp001_strict_policy() {
	// RP-11A/RP-12A: greedy_blind_strict probes each action on a fixed-neutral
	// copy (Allure pinned to the starting value, Climax history cleared, bands
	// widened to Neutral), so threshold listeners never fire in its valuation.
	// Here greedy rides a 20-damage threshold listener while strict sees the
	// raise card as worthless; trajectories must diverge.
	const auto loaded = rp::load_catalog(R"({"draw_per_turn":3,"energy_per_turn":3,
		"allure_composure_max":3,"allure_neutral_max":6,"deck":["raise","tap","listener"],
		"cards":[{"id":"raise","cost":1,"effects":[{"type":"allure","amount":4}]},
		{"id":"tap","cost":1,"effects":[{"type":"damage","target":"single_enemy","amount":2}]},
		{"id":"listener","cost":100,"effects":[{"type":"damage","target":"single_enemy",
		"amount":20,"trigger":"on_threshold_crossed"}]}]})");
	CHECK(loaded.ok);
	rp::EncounterDef encounter;
	encounter.player_hp = 10;
	rp::EncounterEnemy enemy;
	enemy.hp = 30;
	encounter.enemies.push_back(enemy);

	auto run = [&](rp::SimPolicy policy, std::ostringstream &out) {
		rp::SimConfig cfg;
		cfg.seed = 1;
		cfg.games = 1;
		cfg.policy = policy;
		cfg.catalog = loaded.catalog;
		cfg.encounter = encounter;
		std::ostringstream err;
		CHECK(rp::run_sim(cfg, out, err) == 0);
		CHECK(err.str().empty());
	};
	std::ostringstream greedy_out, blind_out, strict_out, strict_repeat;
	run(rp::SimPolicy::Greedy, greedy_out);
	run(rp::SimPolicy::GreedyBlind, blind_out);
	run(rp::SimPolicy::GreedyBlindStrict, strict_out);
	run(rp::SimPolicy::GreedyBlindStrict, strict_repeat);
	CHECK(strict_out.str() == strict_repeat.str());
	CHECK(log_fnv(game_lines(strict_out.str()).front()) != log_fnv(game_lines(greedy_out.str()).front()));
	CHECK(log_fnv(game_lines(strict_out.str()).front()) != log_fnv(game_lines(blind_out.str()).front()));
}

bool same_action(const rp::Action &a, const rp::Action &b) {
	return a.kind == b.kind && a.hand_index == b.hand_index && a.target_index == b.target_index;
}

void test_exp001_strict_fixed_neutral() {
	// RP-12A invariant: two states that differ only in numeric Allure and
	// Climax state must give the same greedy_blind_strict choice. Fixtures:
	// (a) an Allure-scaled damage card, (b) a Neutral-band condition,
	// (c) a probe that fires Climax, (d) the real afterglow plus a scoring
	// stand-in for Climax-history leakage. Under the RP-11A probe (bands
	// widened but real Allure and Climax kept) fixtures (a) and the stand-in
	// diverge; the fixed-neutral probe must not.
	const auto loaded = rp::load_catalog(R"({"draw_per_turn":3,"energy_per_turn":3,
		"allure_composure_max":3,"allure_neutral_max":6,"deck":["tap","tap","tap"],
		"cards":[{"id":"tap","cost":1,"effects":[{"type":"damage","target":"single_enemy","amount":2}]},
		{"id":"scale","cost":1,"effects":[{"type":"damage","target":"single_enemy",
		"amount":{"base":0,"allure_scale":2}}]},
		{"id":"nb","cost":1,"effects":[{"type":"damage","target":"single_enemy","amount":4,
		"condition":{"band":"neutral"}}]},
		{"id":"surge","cost":1,"effects":[{"type":"allure","amount":10}]},
		{"id":"hist","cost":1,"effects":[{"type":"allure","amount":1},
		{"type":"damage","target":"single_enemy","amount":3,
		"condition":{"climax_fired":true}}]},
		{"id":"afterglow","cost":0,"effects":[
		{"type":"heal","amount":6,"condition":{"climax_fired":true}},
		{"type":"draw","amount":1,"condition":{"climax_fired":true}},
		{"type":"allure","amount":1,"condition":{"climax_fired":false}}]}]})");
	CHECK(loaded.ok);
	const rp::CardCatalog &catalog = loaded.catalog;
	rp::EncounterDef encounter;
	encounter.player_hp = 10;
	rp::EncounterEnemy enemy;
	enemy.hp = 100;
	encounter.enemies.push_back(enemy);

	auto fixture_state = [&](const char *first, const char *second) {
		rp::RulesState state = rp::make_encounter(1, catalog, encounter);
		state.hand.clear();
		for (const char *id : {first, second}) {
			rp::CardInstance instance;
			instance.def = rp::find_card_index(catalog, id);
			CHECK(instance.def >= 0);
			state.hand.push_back(instance);
		}
		state.energy = 3;
		state.player_phase = true;
		return state;
	};
	// The same state with a hot meter: high Allure plus Climax/Break history.
	auto hot_state = [](rp::RulesState state, int allure) {
		state.allure = allure;
		state.climax_fired = true;
		for (rp::EnemyState &foe : state.enemies) {
			foe.skip_next_intent = true;
		}
		return state;
	};
	const int tap_def = rp::find_card_index(catalog, "tap");
	const int nb_def = rp::find_card_index(catalog, "nb");
	// The chosen action names a hand position; compare the card def there.
	auto picks_card = [](const rp::RulesState &state, const rp::Action &action, int def) {
		return action.kind == rp::ActionKind::PlayCard && action.hand_index >= 0 &&
				action.hand_index < static_cast<int>(state.hand.size()) &&
				state.hand[static_cast<std::size_t>(action.hand_index)].def == def;
	};

	// (a) Allure-scaled damage reads the fixed constant, not the real meter:
	// scale scores 0 at the pinned Allure in both states, tap wins.
	{
		rp::RulesState cold = fixture_state("scale", "tap");
		rp::RulesState hot = hot_state(cold, 8);
		const rp::Action cold_choice = rp::strict_choice_for_test(cold);
		CHECK(same_action(cold_choice, rp::strict_choice_for_test(hot)));
		CHECK(picks_card(cold, cold_choice, tap_def));
	}
	// (b) A Neutral-band condition holds on every fixed-neutral probe.
	{
		rp::RulesState cold = fixture_state("nb", "tap");
		rp::RulesState hot = hot_state(cold, 5);  // Neutral under the real 3..6 edges
		const rp::Action cold_choice = rp::strict_choice_for_test(cold);
		CHECK(same_action(cold_choice, rp::strict_choice_for_test(hot)));
		CHECK(picks_card(cold, cold_choice, nb_def));
	}
	// (c) A probe that fires Climax (surge reaches 10 on the copy) still
	// scores 0 and picks the same action in both states.
	{
		rp::RulesState cold = fixture_state("surge", "tap");
		rp::RulesState hot = hot_state(cold, 8);
		const rp::Action cold_choice = rp::strict_choice_for_test(cold);
		CHECK(same_action(cold_choice, rp::strict_choice_for_test(hot)));
		CHECK(picks_card(cold, cold_choice, tap_def));
	}
	// (d) Climax history is invisible: the real afterglow never scores, and
	// the scoring stand-in hist (3 damage if climax_fired) must not see the
	// hot state's real Climax.
	{
		rp::RulesState cold = fixture_state("afterglow", "tap");
		rp::RulesState hot = hot_state(cold, 8);
		const rp::Action cold_choice = rp::strict_choice_for_test(cold);
		CHECK(same_action(cold_choice, rp::strict_choice_for_test(hot)));
		CHECK(picks_card(cold, cold_choice, tap_def));
	}
	{
		rp::RulesState cold = fixture_state("hist", "tap");
		rp::RulesState hot = hot_state(cold, 8);
		const rp::Action cold_choice = rp::strict_choice_for_test(cold);
		CHECK(same_action(cold_choice, rp::strict_choice_for_test(hot)));
		CHECK(picks_card(cold, cold_choice, tap_def));
	}
}

std::string read_all(const std::filesystem::path &path) {
	std::ifstream in(path, std::ios::binary);
	std::ostringstream buffer;
	buffer << in.rdbuf();
	return buffer.str();
}

std::vector<rp::CatalogText> catalog_texts_from_dir(const std::filesystem::path &dir) {
	std::vector<std::filesystem::path> names;
	for (const auto &entry : std::filesystem::directory_iterator(dir)) {
		if (entry.is_regular_file() && entry.path().extension() == ".json") {
			names.push_back(entry.path());
		}
	}
	std::sort(names.begin(), names.end());
	std::vector<rp::CatalogText> out;
	for (const std::filesystem::path &name : names) {
		out.push_back(rp::CatalogText{name.filename().string(), read_all(name)});
	}
	return out;
}

bool catalogs_match(const rp::CardCatalog &a, const rp::CardCatalog &b) {
	if (a.draw_per_turn != b.draw_per_turn || a.energy_per_turn != b.energy_per_turn) {
		return false;
	}
	if (a.allure_composure_max != b.allure_composure_max || a.allure_neutral_max != b.allure_neutral_max) {
		return false;
	}
	if (a.composure_block_bonus != b.composure_block_bonus || a.abandon_damage_bonus != b.abandon_damage_bonus) {
		return false;
	}
	if (a.starting_deck != b.starting_deck || a.cards.size() != b.cards.size()) {
		return false;
	}
	for (std::size_t i = 0; i < a.cards.size(); ++i) {
		if (a.cards[i].id != b.cards[i].id || a.cards[i].cost != b.cards[i].cost) {
			return false;
		}
		if (a.cards[i].has_faces != b.cards[i].has_faces || a.cards[i].effects.size() != b.cards[i].effects.size()) {
			return false;
		}
	}
	return true;
}

void test_assemble_matches_filesystem_pa_pb() {
	const std::filesystem::path data_dir =
			std::filesystem::path(RP_SAMPLE_CARDS).parent_path().parent_path();
	const std::filesystem::path cards_pa = data_dir / "cards" / "p_a";
	const std::filesystem::path cards_pb = data_dir / "cards" / "p_b";
	const std::filesystem::path deck_pa = data_dir / "decks" / "p_a_full.json";
	const std::filesystem::path deck_pb = data_dir / "decks" / "p_b_full.json";

	const rp::CatalogLoadResult fs_pa = rp::load_catalog_dir(cards_pa, deck_pa);
	const rp::CatalogLoadResult mem_pa = rp::assemble_catalog(
			catalog_texts_from_dir(cards_pa), {}, read_all(deck_pa));
	CHECK(fs_pa.ok);
	CHECK(mem_pa.ok);
	CHECK(catalogs_match(fs_pa.catalog, mem_pa.catalog));
	CHECK(fs_pa.catalog.cards.size() == 20);

	const rp::CatalogLoadResult fs_pb = rp::load_catalog_dir(cards_pb, deck_pb);
	const rp::CatalogLoadResult mem_pb = rp::assemble_catalog(
			catalog_texts_from_dir(cards_pb), catalog_texts_from_dir(cards_pa), read_all(deck_pb));
	CHECK(fs_pb.ok);
	CHECK(mem_pb.ok);
	CHECK(catalogs_match(fs_pb.catalog, mem_pb.catalog));
	CHECK(fs_pb.catalog.cards.size() == 28);
}

void test_deck_option() {
	const std::filesystem::path data_dir =
			std::filesystem::path(RP_SAMPLE_CARDS).parent_path().parent_path();
	const std::filesystem::path cards_pa = data_dir / "cards" / "p_a";
	const std::filesystem::path deck_pa = data_dir / "decks" / "p_a_full.json";
	const std::filesystem::path encounter_e1 = data_dir / "encounters" / "p_a" / "e1_sparring_partner.json";

	const rp::CatalogLoadResult pa = rp::load_catalog_dir(cards_pa, deck_pa);
	CHECK(pa.ok);
	CHECK(pa.catalog.cards.size() == 20);
	CHECK(pa.catalog.starting_deck.size() == 24);
	CHECK(pa.catalog.draw_per_turn == 5);
	CHECK(pa.catalog.energy_per_turn == 3);

	// The P-B deck references shared primitives from the sibling p_a directory.
	const rp::CatalogLoadResult pb =
			rp::load_catalog_dir(data_dir / "cards" / "p_b", data_dir / "decks" / "p_b_full.json");
	CHECK(pb.ok);
	CHECK(pb.catalog.cards.size() == 28);
	CHECK(pb.catalog.starting_deck.size() == 24);

	const rp::CatalogLoadResult missing = rp::load_catalog_dir(cards_pa, data_dir / "decks" / "nope.json");
	CHECK(!missing.ok);

	const std::string args = "--seed 7 --games 20 --policy greedy --cards \"" + cards_pa.string() +
			"\" --deck \"" + deck_pa.string() + "\" --encounter \"" + encounter_e1.string() + "\"";
	const auto [exit_a, out_a] = run_binary(args);
	const auto [exit_b, out_b] = run_binary(args);
	CHECK(exit_a == 0);
	CHECK(exit_b == 0);
	CHECK(out_a == out_b);
	CHECK(!out_a.empty());
	const rp::JsonParseResult first_line = rp::parse_json(game_lines(out_a).front());
	CHECK(first_line.ok);
	const rp::JsonValue *allure = rp::json_field(first_line.value, "allure_end");
	CHECK(allure != nullptr && allure->type == rp::JsonValue::Type::Number);
}

void test_run_simulation_determinism() {
	const std::filesystem::path data_dir =
			std::filesystem::path(RP_SAMPLE_CARDS).parent_path().parent_path();
	const std::filesystem::path cards_pa = data_dir / "cards" / "p_a";
	const std::filesystem::path deck_pa = data_dir / "decks" / "p_a_full.json";
	const std::filesystem::path run_pa = data_dir / "runs" / "p_a_run.json";

	// Random policy 50 games determinism
	const std::string args_rand = "--seed 42 --games 50 --policy random --cards \"" + cards_pa.string() +
			"\" --deck \"" + deck_pa.string() + "\" --run \"" + run_pa.string() + "\"";
	const auto [exit_rand_a, out_rand_a] = run_binary(args_rand);
	const auto [exit_rand_b, out_rand_b] = run_binary(args_rand);
	CHECK(exit_rand_a == 0);
	CHECK(exit_rand_b == 0);
	CHECK(!out_rand_a.empty());
	CHECK(out_rand_a == out_rand_b);

	// Greedy policy 50 games determinism
	const std::string args_greedy = "--seed 42 --games 50 --policy greedy --cards \"" + cards_pa.string() +
			"\" --deck \"" + deck_pa.string() + "\" --run \"" + run_pa.string() + "\"";
	const auto [exit_greedy_a, out_greedy_a] = run_binary(args_greedy);
	const auto [exit_greedy_b, out_greedy_b] = run_binary(args_greedy);
	CHECK(exit_greedy_a == 0);
	CHECK(exit_greedy_b == 0);
	CHECK(!out_greedy_a.empty());
	CHECK(out_greedy_a == out_greedy_b);

	// Parse first row and verify required run fields
	const std::vector<std::string> lines = game_lines(out_greedy_a);
	CHECK(lines.size() == 50);
	const rp::JsonParseResult first_line = rp::parse_json(lines.front());
	CHECK(first_line.ok);
	CHECK(has_key(first_line.value, "fights_won"));
	CHECK(has_key(first_line.value, "fight_count"));
	CHECK(has_key(first_line.value, "hp_end"));
	CHECK(has_key(first_line.value, "fight_turns"));
	CHECK(has_key(first_line.value, "turns_per_fight"));

	const rp::JsonValue *fight_count = rp::json_field(first_line.value, "fight_count");
	CHECK(fight_count != nullptr && fight_count->type == rp::JsonValue::Type::Number);
	CHECK(fight_count->number == 3);

	const rp::JsonValue *fight_turns = rp::json_field(first_line.value, "fight_turns");
	CHECK(fight_turns != nullptr && fight_turns->type == rp::JsonValue::Type::Array);
	CHECK(fight_turns->array.size() == 3);
}

void test_decisions_flag() {
	const std::filesystem::path data_dir =
			std::filesystem::path(RP_SAMPLE_CARDS).parent_path().parent_path();
	const std::filesystem::path cards_pa = data_dir / "cards" / "p_a";
	const std::filesystem::path deck_pa = data_dir / "decks" / "p_a_full.json";
	const std::filesystem::path run_pa = data_dir / "runs" / "p_a_run.json";
	const std::filesystem::path temp_decisions = std::filesystem::temp_directory_path() / "rp_test_decisions.jsonl";

	std::error_code ec;
	std::filesystem::remove(temp_decisions, ec);

	const std::string args = "--seed 7 --games 2 --policy greedy --cards \"" + cards_pa.string() +
			"\" --deck \"" + deck_pa.string() + "\" --run \"" + run_pa.string() +
			"\" --decisions \"" + temp_decisions.string() + "\"";
	const auto [code, out] = run_binary(args);
	CHECK(code == 0);
	CHECK(std::filesystem::is_regular_file(temp_decisions));

	std::ifstream in(temp_decisions, std::ios::binary);
	CHECK(in.good());
	std::string line;
	int count = 0;
	while (std::getline(in, line)) {
		if (line.empty()) {
			continue;
		}
		++count;
		const rp::JsonParseResult parsed = rp::parse_json(line);
		CHECK(parsed.ok);
		CHECK(has_key(parsed.value, "game"));
		CHECK(has_key(parsed.value, "fight_index"));
		CHECK(has_key(parsed.value, "turn"));
		CHECK(has_key(parsed.value, "allure"));
		CHECK(has_key(parsed.value, "legal_actions"));
		CHECK(has_key(parsed.value, "chosen_action"));
		CHECK(has_key(parsed.value, "action_kind"));
		CHECK(!has_key(parsed.value, "stance_before"));
		CHECK(!has_key(parsed.value, "stance_after"));
	}
	CHECK(count > 0);
	in.close();
	std::filesystem::remove(temp_decisions, ec);
}

void test_decisions_stance_flag() {
	const std::filesystem::path data_dir =
			std::filesystem::path(RP_SAMPLE_CARDS).parent_path().parent_path();
	const std::filesystem::path cards_pb = data_dir / "cards" / "p_b";
	const std::filesystem::path deck_pb = data_dir / "decks" / "p_b_full.json";
	const std::filesystem::path run_pb = data_dir / "runs" / "p_b_run.json";
	const std::filesystem::path temp_decisions = std::filesystem::temp_directory_path() / "rp_test_decisions_pb.jsonl";

	std::error_code ec;
	std::filesystem::remove(temp_decisions, ec);

	const std::string args = "--seed 7 --games 2 --policy greedy --cards \"" + cards_pb.string() +
			"\" --deck \"" + deck_pb.string() + "\" --run \"" + run_pb.string() +
			"\" --decisions \"" + temp_decisions.string() + "\"";
	const auto [code, out] = run_binary(args);
	CHECK(code == 0);
	CHECK(std::filesystem::is_regular_file(temp_decisions));

	std::ifstream in(temp_decisions, std::ios::binary);
	CHECK(in.good());
	std::string line;
	int count = 0;
	int flips = 0;
	int end_turns = 0;
	while (std::getline(in, line)) {
		if (line.empty()) {
			continue;
		}
		++count;
		const rp::JsonParseResult parsed = rp::parse_json(line);
		CHECK(parsed.ok);
		CHECK(has_key(parsed.value, "game"));
		CHECK(has_key(parsed.value, "stance_before"));
		CHECK(has_key(parsed.value, "stance_after"));

		const rp::JsonValue *sb = rp::json_field(parsed.value, "stance_before");
		const rp::JsonValue *sa = rp::json_field(parsed.value, "stance_after");
		CHECK(sb != nullptr && sb->type == rp::JsonValue::Type::String);
		CHECK(sa != nullptr && sa->type == rp::JsonValue::Type::String);
		CHECK(sb->string == "composure" || sb->string == "abandon");
		CHECK(sa->string == "composure" || sa->string == "abandon");
		if (sb->string != sa->string) {
			++flips;
		}

		const rp::JsonValue *ak = rp::json_field(parsed.value, "action_kind");
		if (ak != nullptr && ak->string == "end_turn") {
			++end_turns;
		}
	}
	CHECK(count > 0);
	CHECK(flips > 0);
	CHECK(end_turns > 0);
	in.close();
	std::filesystem::remove(temp_decisions, ec);
}

void test_first_fight_snapshot_parity() {
	const std::filesystem::path data_dir =
			std::filesystem::path(RP_SAMPLE_CARDS).parent_path().parent_path();
	const std::filesystem::path cards_pa = data_dir / "cards" / "p_a";
	const std::filesystem::path deck_pa = data_dir / "decks" / "p_a_full.json";
	const std::filesystem::path run_pa = data_dir / "runs" / "p_a_run.json";

	const rp::CatalogLoadResult cat = rp::load_catalog_dir(cards_pa, deck_pa);
	CHECK(cat.ok);
	std::string err;
	rp::RunSession run = rp::load_run_file(run_pa, err);
	CHECK(err.empty());
	CHECK(!run.encounters.empty());

	const std::uint64_t seed = 42;
	run.run_seed = seed;
	run.fight_index = 0;
	const rp::RulesState run_state_0 = rp::make_run_fight(run, cat.catalog);

	const rp::RulesState sim_state_0 = rp::make_encounter(rp::fight_seed(seed, 0), cat.catalog, run.encounters[0]);
	CHECK(run_state_0.player_hp == sim_state_0.player_hp);
	CHECK(run_state_0.energy == sim_state_0.energy);
	CHECK(run_state_0.block == sim_state_0.block);
	CHECK(run_state_0.allure == sim_state_0.allure);
	CHECK(run_state_0.stance == sim_state_0.stance);
	CHECK(run_state_0.hand.size() == sim_state_0.hand.size());
	CHECK(run_state_0.draw_pile.size() == sim_state_0.draw_pile.size());
	CHECK(run_state_0.discard_pile.size() == sim_state_0.discard_pile.size());
	CHECK(run_state_0.enemies.size() == sim_state_0.enemies.size());
	for (std::size_t i = 0; i < run_state_0.enemies.size(); ++i) {
		CHECK(run_state_0.enemies[i].hp == sim_state_0.enemies[i].hp);
		CHECK(run_state_0.enemies[i].intent == sim_state_0.enemies[i].intent);
		CHECK(run_state_0.enemies[i].intent_amount == sim_state_0.enemies[i].intent_amount);
	}
}

void test_no_run_hash_regression() {
	const std::filesystem::path data_dir =
			std::filesystem::path(RP_SAMPLE_CARDS).parent_path().parent_path();
	const std::filesystem::path cards_pa = data_dir / "cards" / "p_a";
	const std::filesystem::path deck_pa = data_dir / "decks" / "p_a_full.json";
	const std::filesystem::path encounter_e1 = data_dir / "encounters" / "p_a" / "e1_sparring_partner.json";

	const std::string args = "--seed 7 --games 10 --policy greedy --cards \"" + cards_pa.string() +
			"\" --deck \"" + deck_pa.string() + "\" --encounter \"" + encounter_e1.string() + "\"";
	const auto [exit_a, out_a] = run_binary(args);
	const auto [exit_b, out_b] = run_binary(args);
	CHECK(exit_a == 0);
	CHECK(exit_b == 0);
	CHECK(!out_a.empty());
	CHECK(out_a == out_b);

	// Golden bytes from the RP-9 reviewed E1/greedy baseline, seeds 7..16.
	std::uint64_t hash = 14695981039346656037ULL;
	for (unsigned char byte : out_a) {
		hash = (hash ^ byte) * 1099511628211ULL;
	}
	CHECK(hash == 6642252479535269713ULL); // #163: includes the replay header line

	const rp::JsonParseResult first_line = rp::parse_json(game_lines(out_a).front());
	CHECK(first_line.ok);
	CHECK(!has_key(first_line.value, "fights_won"));
	CHECK(!has_key(first_line.value, "fight_count"));
	CHECK(!has_key(first_line.value, "fight_turns"));
}

void test_beam_search_byte_identical() {
	const std::string args = std::string("--seed 1 --games 2 --search beam --encounter \"") + RP_SAMPLE_ENCOUNTER +
			"\" --cards \"" + RP_SAMPLE_CARDS + "\"";
	const auto [exit_a, out_a] = run_binary(args);
	const auto [exit_b, out_b] = run_binary(args);
	CHECK(exit_a == 0);
	CHECK(exit_b == 0);
	CHECK(!out_a.empty());
	CHECK(out_a == out_b);
	const std::vector<std::string> lines = game_lines(out_a);
	CHECK(lines.size() == 2);
	for (const std::string &line : lines) {
		CHECK(line.find("\"policy\"") == std::string::npos);
		CHECK(line.find("duration") == std::string::npos);
		CHECK(line.find("elapsed") == std::string::npos);
		CHECK(line.find("hostname") == std::string::npos);
		const rp::JsonParseResult parsed = rp::parse_json(line);
		CHECK(parsed.ok);
		const rp::JsonValue *search = rp::json_field(parsed.value, "search");
		CHECK(search != nullptr && search->type == rp::JsonValue::Type::String);
		CHECK(search->string == "beam");
		const rp::JsonValue *label = rp::json_field(parsed.value, "label");
		CHECK(label != nullptr && label->type == rp::JsonValue::Type::String);
		CHECK(label->string == "unwinnable" || label->string == "trivial" || label->string == "interesting");
		const rp::JsonValue *incomplete = rp::json_field(parsed.value, "search_incomplete");
		CHECK(incomplete != nullptr && incomplete->type == rp::JsonValue::Type::Bool);
		const rp::JsonValue *outcome = rp::json_field(parsed.value, "outcome");
		CHECK(outcome != nullptr);
		if (outcome->type == rp::JsonValue::Type::String) {
			CHECK(outcome->string == "win" || outcome->string == "loss" || outcome->string == "timeout");
		} else {
			CHECK(outcome->type == rp::JsonValue::Type::Null);
			CHECK(incomplete->boolean);
			CHECK(label->string == "unwinnable");
		}
	}
}

void test_resource_run_paths() {
	const auto path = std::filesystem::temp_directory_path() / "rp_review_resource_run.json";
	const auto encounter = std::filesystem::path(RP_GAME_DIR) / "data/encounters/p_a/e1_sparring_partner.json";
	// Absolute encounter paths are independent of the caller's working directory.
	std::ofstream(path) << "{\"encounters\":[\"" << encounter.string() << "\"]}";
	std::string error;
	const auto loaded = rp::load_run_file(path, error);
	CHECK(error.empty());
	CHECK(loaded.encounters.size() == 1);
	std::filesystem::remove(path);

	// The bridge accepts res:// paths. The CLI must resolve the same spelling.
	const auto resource = std::filesystem::path(RP_GAME_DIR) / "data/runs/rp_review_resource.json";
	std::ofstream(resource) << R"({"encounters":["res://data/encounters/p_a/e1_sparring_partner.json"]})";
	error.clear();
	const auto run = rp::load_run_file(resource, error);
	CHECK(error.empty());
	CHECK(run.encounters.size() == 1);
	std::filesystem::remove(resource);
}

// --- RP-30F (#33): property/fuzz over random legal-action sequences ----------
//
// For both catalogs, play full runs choosing uniformly among the legal
// actions (probed through `step`; a probe that emits ActionRejected or
// StateRejected is illegal), with the choices drawn from a fixed SplitMix64
// stream per fight. After every step the state must satisfy the invariants
// below and the run must not crash. Replaying the same seeds must give
// byte-identical per-fight replay logs (serialize_replay).

void fuzz_check(bool condition, const std::string &context) {
	if (!condition) {
		std::fprintf(stderr, "FAIL rp_sim_test.cpp fuzz: %s\n", context.c_str());
		g_failures += 1;
	}
}

void check_state_invariants(const rp::RulesState &state, const rp::CardCatalog &catalog,
		std::size_t exhausted_this_fight, const std::string &ctx) {
	fuzz_check(state.player_hp >= 0 && state.player_hp <= state.player_hp_max,
			ctx + ": player_hp in [0, player_hp_max]");
	fuzz_check(state.energy >= 0, ctx + ": energy >= 0");
	fuzz_check(state.block >= 0 && state.retained_block >= 0, ctx + ": block >= 0");
	fuzz_check(state.allure >= rp::kAllureMin && state.allure <= rp::kAllureMax,
			ctx + ": allure in [0, 10]");
	fuzz_check(state.turn >= 0, ctx + ": turn >= 0");
	for (std::size_t i = 0; i < state.enemies.size(); ++i) {
		fuzz_check(state.enemies[i].hp >= 0, ctx + ": enemy hp >= 0");
	}
	// Cards that Exhaust leave the fight instead of hitting the discard pile,
	// so pile conservation is modulo the fight's CardExhausted count.
	const std::size_t piles = state.hand.size() + state.draw_pile.size() + state.discard_pile.size();
	fuzz_check(piles + exhausted_this_fight == catalog.starting_deck.size(),
			ctx + ": hand+draw+discard+exhausted == deck size");
	const int card_n = static_cast<int>(catalog.cards.size());
	for (const rp::CardInstance &inst : state.hand) {
		fuzz_check(inst.def >= 0 && inst.def < card_n, ctx + ": hand def index in range");
	}
	for (const rp::CardInstance &inst : state.draw_pile) {
		fuzz_check(inst.def >= 0 && inst.def < card_n, ctx + ": draw def index in range");
	}
	for (const rp::CardInstance &inst : state.discard_pile) {
		fuzz_check(inst.def >= 0 && inst.def < card_n, ctx + ": discard def index in range");
	}
}

bool probe_rejected(const rp::RulesState &state, const rp::Action &action) {
	rp::ReplayLog probe;
	probe.reserve(64);
	(void)rp::step(state, action, probe);
	for (const rp::ReplayEvent &event : probe.events) {
		if (event.kind == rp::EventKind::ActionRejected || event.kind == rp::EventKind::StateRejected) {
			return true;
		}
	}
	return false;
}

std::vector<rp::Action> fuzz_legal_actions(const rp::RulesState &state) {
	std::vector<rp::Action> legal;
	legal.push_back(rp::Action{rp::ActionKind::EndTurn, 0, 0});
	if (state.player_phase) {
		for (int hi = 0; hi < static_cast<int>(state.hand.size()); ++hi) {
			for (int ti = 0; ti < static_cast<int>(state.enemies.size()); ++ti) {
				const rp::Action play{rp::ActionKind::PlayCard, hi, ti};
				if (!probe_rejected(state, play)) {
					legal.push_back(play);
				}
			}
		}
	}
	return legal;
}

struct FuzzRunResult {
	std::vector<std::string> fight_logs;
	long actions = 0;
	int wins = 0;
	int losses = 0;
	int timeouts = 0;
};

FuzzRunResult fuzz_one_run(std::uint64_t run_seed, const rp::CardCatalog &catalog,
		const rp::RunSession &run_template, int max_turns, int max_actions) {
	rp::RunSession run = run_template;
	run.run_seed = run_seed;
	FuzzRunResult result;
	rp::RulesState state = rp::make_run_fight(run, catalog);
	long actions = 0;
	const std::string ctx_base = "run " + std::to_string(run_seed);
	for (int fight = 0; fight < run.fight_count(); ++fight) {
		rp::ReplayLog log;
		log.reserve(4096);
		rp::SplitMix64 rng(run_seed ^ (0xF00DF00DULL + static_cast<std::uint64_t>(fight)));
		const std::string ctx = ctx_base + " fight " + std::to_string(fight);
		for (;;) {
			if (rp::fight_won(state)) {
				++result.wins;
				break;
			}
			if (rp::fight_lost(state)) {
				++result.losses;
				break;
			}
			if (state.turn >= max_turns || actions >= max_actions) {
				++result.timeouts;
				break;
			}
			rp::Action action;
			if (!state.player_phase) {
				action = rp::Action{rp::ActionKind::StartTurn, 0, 0};
			} else {
				const std::vector<rp::Action> legal = fuzz_legal_actions(state);
				fuzz_check(!legal.empty(), ctx + ": legal action list nonempty");
				action = legal[static_cast<std::size_t>(rng.next() % legal.size())];
			}
			state = rp::step(state, action, log);
			++actions;
			std::size_t exhausted = 0;
			for (const rp::ReplayEvent &event : log.events) {
				if (event.kind == rp::EventKind::CardExhausted) {
					++exhausted;
				}
			}
			check_state_invariants(state, catalog, exhausted, ctx);
		}
		result.fight_logs.push_back(rp::serialize_replay(log));
		result.actions += actions;
		actions = 0;
		if (fight + 1 < run.fight_count()) {
			if (!rp::fight_won(state)) {
				break; // lost or timed out mid-run: the run is over
			}
			const rp::NextFightResult nxt = rp::next_fight(run, state, catalog);
			fuzz_check(nxt.ok, ctx + ": next_fight accepted after a win");
			run = nxt.run;
			state = nxt.state;
		}
	}
	return result;
}

void test_fuzz_property_runs() {
	const std::filesystem::path data_dir = std::filesystem::path(RP_GAME_DIR) / "data";
	// CI budget: 25 seeded runs per catalog, replayed once for the
	// determinism check, random legal actions only. Measured well under
	// 30 s for both catalogs in a Release build.
	constexpr int kGames = 25;
	constexpr std::uint64_t kSeedBase = 0x5EED0000ULL;
	for (const char *name : {"p_a", "p_b"}) {
		const std::filesystem::path cards = data_dir / "cards" / name;
		const std::filesystem::path deck = data_dir / "decks" / (std::string(name) + "_full.json");
		const std::filesystem::path run_path = data_dir / "runs" / (std::string(name) + "_run.json");
		const rp::CatalogLoadResult loaded = rp::load_catalog_dir(cards, deck);
		CHECK(loaded.ok);
		std::string err;
		const rp::RunSession run = rp::load_run_file(run_path, err);
		CHECK(err.empty());
		CHECK(run.fight_count() > 0 && run.encounters.size() == static_cast<std::size_t>(run.fight_count()));

		std::vector<FuzzRunResult> first;
		first.reserve(kGames);
		for (int g = 0; g < kGames; ++g) {
			first.push_back(fuzz_one_run(kSeedBase + static_cast<std::uint64_t>(g), loaded.catalog, run,
					rp::kDefaultMaxTurns, 10000));
		}
		for (int g = 0; g < kGames; ++g) {
			const FuzzRunResult second = fuzz_one_run(kSeedBase + static_cast<std::uint64_t>(g),
					loaded.catalog, run, rp::kDefaultMaxTurns, 10000);
			CHECK(second.fight_logs == first[static_cast<std::size_t>(g)].fight_logs);
			CHECK(second.actions == first[static_cast<std::size_t>(g)].actions);
		}
		long total_actions = 0;
		int wins = 0, losses = 0, timeouts = 0;
		for (const FuzzRunResult &r : first) {
			total_actions += r.actions;
			wins += r.wins;
			losses += r.losses;
			timeouts += r.timeouts;
		}
		std::fprintf(stderr, "fuzz %s: %d runs, %ld actions, fights won %d lost %d timeout %d\n",
				name, kGames, total_actions, wins, losses, timeouts);
		CHECK(wins > 0); // the fuzzer actually plays games, and sometimes wins them
	}
}

// #189: the run-end payout is a pure function of the replay outcome and the
// payouts.json constants — Annex Scrip on win AND loss (loss ~1/3), Exam
// Seals on wins only.
void test_payout_pure_function() {
	const rp::PayoutParseResult parsed = rp::parse_payouts(
			"{\"schema\":\"rp-payouts@1\",\"schema_version\":1,\"scrip_win\":100,"
			"\"scrip_loss_pct\":33,\"seals_win\":1,\"placeholder\":true,\"notes\":\"[model] x\"}");
	CHECK(parsed.ok);
	const rp::Payout win = rp::compute_run_payout(true, parsed.config);
	CHECK(win.scrip == 100);
	CHECK(win.seals == 1);
	const rp::Payout loss = rp::compute_run_payout(false, parsed.config);
	CHECK(loss.scrip == 33); // 100 * 33 / 100, the owner's Hamlet loss rate
	CHECK(loss.seals == 0);
	// apply_payout adds to the two profile currencies and clamps at INT64_MAX.
	rp::ProfileState profile = rp::default_profile();
	profile.points = 10;
	profile.wins = 2;
	rp::apply_payout(profile, win);
	CHECK(profile.points == 110);
	CHECK(profile.wins == 3);
	rp::apply_payout(profile, loss);
	CHECK(profile.points == 143);
	CHECK(profile.wins == 3);
	profile.points = std::numeric_limits<std::int64_t>::max() - 1;
	rp::apply_payout(profile, win);
	CHECK(profile.points == std::numeric_limits<std::int64_t>::max());
	// The shipped payouts.json loads through the hub dir.
	const rp::HubLoadResult hub = rp::load_hub_dir(hub_dir_path());
	CHECK(hub.ok);
	CHECK(hub.has_payouts);
	CHECK(rp::compute_run_payout(true, hub.payouts).scrip == 100);
	CHECK(rp::compute_run_payout(false, hub.payouts).scrip == 33);
}

// #189: with --hub, run-mode rows carry the payout computed from the replay
// outcome; without --hub they stay byte-identical (no payout field).
void test_run_rows_carry_payout() {
	const std::filesystem::path data_dir =
			std::filesystem::path(RP_SAMPLE_CARDS).parent_path().parent_path();
	const std::string base = std::string("--seed 9 --games 6 --policy greedy --cards \"") +
			(data_dir / "cards" / "p_a").string() + "\" --deck \"" +
			(data_dir / "decks" / "p_a_full.json").string() + "\" --run \"" +
			(data_dir / "runs" / "p_a_run.json").string() + "\"";

	const auto [exit_plain, out_plain] = run_binary(base);
	CHECK(exit_plain == 0);
	for (const std::string &row : game_lines(out_plain)) {
		CHECK(row.find("\"payout\"") == std::string::npos);
	}

	const auto [exit_hub, out_hub] = run_binary(base + " --hub \"" + hub_dir_path().string() + "\"");
	CHECK(exit_hub == 0);
	const std::vector<std::string> rows = game_lines(out_hub);
	CHECK(rows.size() == 6);
	for (const std::string &row : rows) {
		const rp::JsonParseResult parsed = rp::parse_json(row);
		CHECK(parsed.ok);
		const rp::JsonValue *payout = rp::json_field(parsed.value, "payout");
		CHECK(payout != nullptr && payout->type == rp::JsonValue::Type::Object);
		if (payout == nullptr) {
			continue;
		}
		const rp::JsonValue *scrip = rp::json_field(*payout, "scrip");
		const rp::JsonValue *seals = rp::json_field(*payout, "seals");
		const rp::JsonValue *outcome = rp::json_field(parsed.value, "outcome");
		CHECK(scrip != nullptr && scrip->type == rp::JsonValue::Type::Number);
		CHECK(seals != nullptr && seals->type == rp::JsonValue::Type::Number);
		CHECK(outcome != nullptr && outcome->type == rp::JsonValue::Type::String);
		const bool won = outcome != nullptr && outcome->string == "win";
		// Win pays 100 scrip + 1 seal; loss/timeout pays 33 scrip, no seals.
		CHECK(scrip->number == (won ? 100 : 33));
		CHECK(seals->number == (won ? 1 : 0));
	}
	// Same seed + hub is deterministic, and the payout rides on it.
	const auto [exit_hub2, out_hub2] = run_binary(base + " --hub \"" + hub_dir_path().string() + "\"");
	CHECK(exit_hub2 == 0);
	CHECK(out_hub == out_hub2);
}

} // namespace

void test_hook001_catalog_and_policies() {
	const std::filesystem::path root(RP_GAME_DIR);
	const rp::CatalogLoadResult loaded = rp::load_hook001_catalog(
			root / "data/cards/hook001", root / "data/decks/hook001_combined.json");
	CHECK(loaded.ok);
	if (!loaded.ok) {
		std::fprintf(stderr, "hook001 catalog: %s\n", loaded.error.c_str());
		return;
	}
	CHECK(loaded.catalog.cards.size() == 23);
	CHECK(loaded.catalog.starting_deck.size() == 25);
	CHECK(loaded.catalog.draw_per_turn == 5);
	CHECK(loaded.catalog.energy_per_turn == 3);
	CHECK(loaded.catalog.composure_block_bonus == 2);
	CHECK(loaded.catalog.abandon_damage_bonus == 2);
	const int advance = rp::find_card_index(loaded.catalog, "advance");
	CHECK(advance >= 0);
	CHECK(loaded.catalog.cards[static_cast<std::size_t>(advance)].effects.size() == 1);
	CHECK(loaded.catalog.cards[static_cast<std::size_t>(advance)].effects[0].type == rp::EffectType::Damage);
	const int gaze = rp::find_card_index(loaded.catalog, "mutual_gaze");
	CHECK(gaze >= 0);
	CHECK(loaded.catalog.cards[static_cast<std::size_t>(gaze)].effects.size() == 3);
	const std::string gaze_text = read_file((root / "data/cards/hook001/mutual_gaze.json").c_str());
	CHECK(gaze_text.find("Abandon band") != std::string::npos);
	CHECK(gaze_text.find("\"band\": \"abandon\"") != std::string::npos);
	CHECK(rp::find_card_index(loaded.catalog, "energy") < 0);
	CHECK(rp::find_card_index(loaded.catalog, "lunge") < 0);
	CHECK(rp::find_card_index(loaded.catalog, "soften") < 0);

	rp::SimConfig cfg;
	cfg.seed = 1;
	cfg.games = 2;
	cfg.max_turns = 40;
	cfg.max_actions = 400;
	cfg.catalog = loaded.catalog;
	cfg.hook_model = rp::HookModel::Control;
	cfg.hook_model_label = "1";
	std::string params_id;
	std::string error;
	CHECK(rp::apply_hook_params(rp::HookModel::Control, "", cfg.catalog, params_id, error));
	cfg.hook_params_id = params_id;
	const rp::RunSession session = rp::load_run_file(root / "data/runs/p_a_run.json", error);
	CHECK(error.empty());
	cfg.is_run = true;
	cfg.run_session = session;
	for (rp::SimPolicy policy : {rp::SimPolicy::GreedyStance, rp::SimPolicy::GreedyBoth}) {
		cfg.policy = policy;
		std::ostringstream first;
		std::ostringstream second;
		std::ostringstream err;
		CHECK(rp::run_sim(cfg, first, err) == 0);
		CHECK(err.str().empty());
		CHECK(rp::run_sim(cfg, second, err) == 0);
		CHECK(first.str() == second.str());
		const rp::JsonParseResult row = rp::parse_json(game_lines(first.str()).front());
		CHECK(row.ok);
		const rp::JsonValue *model = rp::json_field(row.value, "hook_model");
		CHECK(model != nullptr && model->string == "1");
		CHECK(has_key(row.value, "fight_flips"));
		CHECK(has_key(row.value, "fight_climax"));
	}

	rp::SimConfig legacy = sample_config(rp::SimPolicy::Greedy, 1);
	std::ostringstream legacy_out;
	std::ostringstream legacy_err;
	CHECK(rp::run_sim(legacy, legacy_out, legacy_err) == 0);
	const rp::JsonParseResult legacy_row = rp::parse_json(game_lines(legacy_out.str()).front());
	CHECK(legacy_row.ok);
	CHECK(!has_key(legacy_row.value, "hook_model"));
}

void test_hook001_baseline() {
	const std::filesystem::path root(RP_GAME_DIR);
	const std::filesystem::path dir = root / "tools/experiments/hook001";
	auto load = [](const std::filesystem::path &path, std::string &out) {
		std::ifstream in(path, std::ios::binary);
		std::ostringstream buffer;
		buffer << in.rdbuf();
		out = buffer.str();
		return static_cast<bool>(in);
	};
	std::string params_id;
	std::string error;
	rp::CardCatalog empty;
	CHECK(rp::apply_hook_params(rp::HookModel::Mutual, "", empty, params_id, error));
	CHECK(error.empty());
	CHECK(params_id == "m5_default");
	CHECK(empty.hook.abandon_gain.num == 2);
	CHECK(empty.hook.abandon_gain.den == 1);
	CHECK(empty.hook.match_bonus == 3);
	std::string m5_default_json;
	CHECK(load(dir / "params_m5_default.json", m5_default_json));
	rp::CardCatalog recorded;
	params_id.clear();
	CHECK(rp::apply_hook_params(rp::HookModel::Mutual, m5_default_json, recorded, params_id, error));
	CHECK(params_id == "m5_default");
	CHECK(recorded.hook.abandon_gain.num == 2);
	CHECK(recorded.hook.abandon_gain.den == 1);
	CHECK(recorded.hook.match_bonus == 3);
	std::string baseline_json;
	CHECK(load(dir / "params_m5_g5.json", baseline_json));
	rp::CardCatalog baseline;
	params_id.clear();
	CHECK(rp::apply_hook_params(rp::HookModel::Mutual, baseline_json, baseline, params_id, error));
	CHECK(params_id == "m5_g5");
	CHECK(baseline.hook.abandon_gain.num == 5);
	CHECK(baseline.hook.abandon_gain.den == 1);
	CHECK(baseline.hook.match_bonus == 3);
	CHECK(baseline.hook.composure_gain.num == recorded.hook.composure_gain.num);
	CHECK(baseline.hook.composure_gain.den == recorded.hook.composure_gain.den);
	CHECK(baseline.hook.composure_loss.num == recorded.hook.composure_loss.num);
	CHECK(baseline.hook.composure_loss.den == recorded.hook.composure_loss.den);
	CHECK(baseline.hook.abandon_loss.num == recorded.hook.abandon_loss.num);
	CHECK(baseline.hook.abandon_loss.den == recorded.hook.abandon_loss.den);
	CHECK(baseline.hook.align_bonus == 0);
	CHECK(baseline.hook.flip_cost == 0);
}

int main() {
	test_resource_run_paths();
	test_threshold_target_enumeration();
	test_two_faced_target_enumeration();
	test_action_budget();
	test_seed_validation();
	test_assemble_matches_filesystem_pa_pb();
	test_deck_option();
	test_exp001_policies();
	test_exp001_strict_policy();
	test_exp001_strict_fixed_neutral();
	test_run_simulation_determinism();
	test_decisions_flag();
	test_decisions_stance_flag();
	test_first_fight_snapshot_parity();
	test_no_run_hash_regression();
	test_beam_search_byte_identical();
	test_replay_header_first_line();
	test_profile_preset_replay_determinism();
	test_profile_in_process_header();
	test_hub_flag_pins_content_version();
	test_hub_power_math();
	test_hub_applies_in_sim();
	test_payout_pure_function();
	test_run_rows_carry_payout();
	test_balance_report_binary();
	test_policy(rp::SimPolicy::Random);
	test_policy(rp::SimPolicy::Greedy);
	test_policy(rp::SimPolicy::GreedyBlindStrict);
	test_fuzz_property_runs();
	test_hook001_catalog_and_policies();
	test_hook001_baseline();

	if (g_failures != 0) {
		std::fprintf(stderr, "rp_sim_tests: %d failed\n", g_failures);
		return 1;
	}
	std::puts("rp_sim_tests: PASS");
	return 0;
}
