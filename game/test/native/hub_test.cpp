// Hub content validators: rp-capped-power@1, rp-ascension@1 (#175),
// rp-annex-wings@1 (#181) and rp-payouts@1 (#189).
#include "validate_hub.hpp"

#include "rules_core/hub.hpp"

#include <cstdio>
#include <filesystem>
#include <fstream>
#include <string>
#include <sys/wait.h>
#include <utility>

#ifndef RP_GAME_DIR
#define RP_GAME_DIR "."
#endif

#ifndef RP_VALIDATE_HUB_BIN
#define RP_VALIDATE_HUB_BIN "build/rp_validate_hub"
#endif

namespace {

int g_failures = 0;

void check(bool condition, const char *expression, int line) {
	if (!condition) {
		std::fprintf(stderr, "FAIL hub_test.cpp:%d %s\n", line, expression);
		g_failures += 1;
	}
}

#define CHECK(condition) check((condition), #condition, __LINE__)

std::string write_temp(const std::string &name, const std::string &body) {
	const std::string path = "/tmp/" + name;
	std::ofstream out(path);
	out << body;
	return path;
}

std::string make_temp_dir(const std::string &name) {
	const std::string path = "/tmp/" + name;
	std::filesystem::remove_all(path);
	std::filesystem::create_directories(path);
	return path;
}

bool has_message(const rp::HubReport &report, const std::string &needle) {
	for (const rp::HubIssue &issue : report.issues) {
		if (issue.message.find(needle) != std::string::npos) {
			return true;
		}
	}
	return false;
}

std::pair<int, std::string> run_binary(const std::string &args) {
	const std::string cmd = std::string(RP_VALIDATE_HUB_BIN) + " " + args + " 2>&1";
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

const std::string kCappedPower =
		"{\"schema\":\"rp-capped-power@1\",\"schema_version\":1,\"ceiling_pct\":25,"
		"\"sources\":{\"rooms\":{\"mode\":\"sum\",\"values\":{\"room:parlour:l3\":4}},"
		"\"comfort\":{\"mode\":\"max\",\"values\":{\"comfort:t1\":2,\"comfort:t3\":6}}},"
		"\"enforcement\":\"clamped sum\",\"placeholder\":true,\"notes\":\"placeholder\"}";

const std::string kWings =
		"{\"schema\":\"rp-annex-wings@1\",\"schema_version\":1,"
		"\"currencies\":{\"points\":\"Annex Scrip\",\"wins\":\"Exam Seals\"},"
		"\"wings\":[{\"id\":\"parlour\",\"name\":\"Parlour\",\"category\":\"core\",\"unlock_prereq\":\"\","
		"\"levels\":[{\"level\":3,\"room_id\":\"room:parlour:l3\",\"cost_points\":400,\"cost_wins\":0,"
		"\"bg_manifest_id\":\"annex.bg.parlour_l3\",\"bg_tier\":\"T0\",\"residents_added\":[],"
		"\"services_added\":[],\"scene_venues\":[],\"profile_unlock_key\":\"room:parlour:l3\"}]}],"
		"\"comfort_tiers\":[{\"id\":\"T1\",\"min_comfort\":35,\"profile_unlock_key\":\"comfort:t1\"},"
		"{\"id\":\"T3\",\"min_comfort\":140,\"profile_unlock_key\":\"comfort:t3\"}],"
		"\"residents\":[],\"decor_props\":[],\"scene_slots\":[],\"placeholder\":true,\"notes\":\"x\"}";

const std::string kAscension =
		"{\"schema\":\"rp-ascension@1\",\"schema_version\":1,"
		"\"ladder\":[{\"wins\":0,\"id\":\"ascension.0\",\"difficulty_step\":0},"
		"{\"wins\":1,\"id\":\"ascension.1\",\"difficulty_step\":1}],"
		"\"placeholder\":true,\"notes\":\"placeholder\"}";

void test_real_hub_dir_passes() {
	// The shipped game/data/hub files must validate clean.
	const std::filesystem::path hub = std::filesystem::path(RP_GAME_DIR) / "data" / "hub";
	const rp::HubReport report = rp::validate_hub_dir(hub);
	for (const rp::HubIssue &issue : report.issues) {
		std::fprintf(stderr, "  issue: %s\n", issue.format().c_str());
	}
	CHECK(report.ok);
	const auto [exit_code, output] = run_binary("\"" + hub.string() + "\"");
	CHECK(exit_code == 0);
	CHECK(output.empty());
}

void test_capped_power_valid_and_invalid() {
	const std::string good = write_temp("hub_cp_good.json", kCappedPower);
	CHECK(rp::validate_hub_file(good).ok);

	// Wrong schema string.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_cp_schema.json",
			"{\"schema\":\"rp-capped-power@2\"}")), "unknown schema"));
	// ceiling_pct out of range.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_cp_ceiling.json",
			"{\"schema\":\"rp-capped-power@1\",\"schema_version\":1,\"ceiling_pct\":101,"
			"\"sources\":{},\"enforcement\":\"x\"}")), "ceiling_pct"));
	// Unknown top-level field.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_cp_unknown.json",
			"{\"schema\":\"rp-capped-power@1\",\"schema_version\":1,\"ceiling_pct\":25,"
			"\"sources\":{},\"enforcement\":\"x\",\"mystery\":1}")), "unknown field 'mystery'"));
	// Bad source mode.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_cp_mode.json",
			"{\"schema\":\"rp-capped-power@1\",\"schema_version\":1,\"ceiling_pct\":25,"
			"\"sources\":{\"rooms\":{\"mode\":\"avg\",\"values\":{\"a\":1}}},\"enforcement\":\"x\"}")),
			"mode must be"));
	// Negative contribution.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_cp_neg.json",
			"{\"schema\":\"rp-capped-power@1\",\"schema_version\":1,\"ceiling_pct\":25,"
			"\"sources\":{\"rooms\":{\"mode\":\"sum\",\"values\":{\"a\":-1}}},\"enforcement\":\"x\"}")),
			"integer percent"));
	// Float is rejected by the parser itself (integer-only JSON).
	CHECK(!rp::validate_hub_file(write_temp("hub_cp_float.json",
			"{\"schema\":\"rp-capped-power@1\",\"schema_version\":1,\"ceiling_pct\":25.5,"
			"\"sources\":{},\"enforcement\":\"x\"}")).ok);
	// placeholder must be a boolean when present.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_cp_ph.json",
			"{\"schema\":\"rp-capped-power@1\",\"schema_version\":1,\"ceiling_pct\":25,"
			"\"sources\":{},\"enforcement\":\"x\",\"placeholder\":\"yes\"}")), "placeholder must be a boolean"));
}

void test_ascension_valid_and_invalid() {
	const std::string good = write_temp("hub_asc_good.json", kAscension);
	CHECK(rp::validate_hub_file(good).ok);

	// Non-increasing wins.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_asc_order.json",
			"{\"schema\":\"rp-ascension@1\",\"schema_version\":1,\"ladder\":["
			"{\"wins\":0,\"id\":\"ascension.0\",\"difficulty_step\":0},"
			"{\"wins\":0,\"id\":\"ascension.dup\",\"difficulty_step\":1}]}")),
			"strictly increasing"));
	// First entry must be the wins = 0 baseline.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_asc_base.json",
			"{\"schema\":\"rp-ascension@1\",\"schema_version\":1,\"ladder\":["
			"{\"wins\":2,\"id\":\"ascension.2\",\"difficulty_step\":0}]}")),
			"wins = 0 baseline"));
	// Duplicate id.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_asc_dupid.json",
			"{\"schema\":\"rp-ascension@1\",\"schema_version\":1,\"ladder\":["
			"{\"wins\":0,\"id\":\"ascension.0\",\"difficulty_step\":0},"
			"{\"wins\":1,\"id\":\"ascension.0\",\"difficulty_step\":1}]}")),
			"duplicate ladder id"));
	// Missing difficulty_step.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_asc_step.json",
			"{\"schema\":\"rp-ascension@1\",\"schema_version\":1,\"ladder\":["
			"{\"wins\":0,\"id\":\"ascension.0\"}]}")),
			"missing difficulty_step"));
	// Empty ladder.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_asc_empty.json",
			"{\"schema\":\"rp-ascension@1\",\"schema_version\":1,\"ladder\":[]}")),
			"must not be empty"));
}

void test_hub_dir_and_binary() {
	const std::string dir = make_temp_dir("hub_dir_good");
	std::ofstream(dir + "/capped_power.json") << kCappedPower;
	std::ofstream(dir + "/ascension.json") << kAscension;
	CHECK(rp::validate_hub_dir(dir).ok);
	const auto [exit_good, out_good] = run_binary("\"" + dir + "\"");
	CHECK(exit_good == 0);

	const std::string bad_dir = make_temp_dir("hub_dir_bad");
	std::ofstream(bad_dir + "/capped_power.json") << kCappedPower;
	std::ofstream(bad_dir + "/broken.json") << "{\"schema\":\"rp-ascension@1\",\"ladder\":[]}";
	const rp::HubReport report = rp::validate_hub_dir(bad_dir);
	CHECK(!report.ok);
	CHECK(has_message(report, "must not be empty"));
	const auto [exit_bad, out_bad] = run_binary("\"" + bad_dir + "\"");
	CHECK(exit_bad == 1);
	CHECK(out_bad.find("broken.json") != std::string::npos);

	// Empty directory is an issue; a missing path is an issue.
	const std::string empty_dir = make_temp_dir("hub_dir_empty");
	CHECK(!rp::validate_hub_dir(empty_dir).ok);
	CHECK(!rp::validate_hub_dir("/tmp/hub_dir_does_not_exist").ok);
	const auto [exit_missing, _out] = run_binary("/tmp/hub_dir_does_not_exist");
	CHECK(exit_missing == 1);
}

void test_annex_wings_schema_and_cross_check() {
	// File level: the wings schema validates.
	CHECK(rp::validate_hub_file(write_temp("hub_wings_good.json", kWings)).ok);
	// Bad bg tier.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_wings_tier.json",
			std::string("{\"schema\":\"rp-annex-wings@1\",\"schema_version\":1,\"currencies\":{\"points\":\"p\",\"wins\":\"w\"},"
			"\"wings\":[{\"id\":\"a\",\"name\":\"A\",\"levels\":[{\"level\":1,\"room_id\":\"room:a:l1\","
			"\"cost_points\":0,\"cost_wins\":0,\"bg_manifest_id\":\"m\",\"bg_tier\":\"T9\","
			"\"profile_unlock_key\":\"room:a:l1\"}]}],\"comfort_tiers\":[]}"))), 
			"bg_tier"));
	// Duplicate room id across wings.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_wings_dup.json",
			std::string("{\"schema\":\"rp-annex-wings@1\",\"schema_version\":1,\"currencies\":{\"points\":\"p\",\"wins\":\"w\"},"
			"\"wings\":[{\"id\":\"a\",\"name\":\"A\",\"levels\":[{\"level\":1,\"room_id\":\"room:a:l1\","
			"\"cost_points\":0,\"cost_wins\":0,\"bg_manifest_id\":\"m\",\"bg_tier\":\"T0\","
			"\"profile_unlock_key\":\"room:a:l1\"}]},"
			"{\"id\":\"b\",\"name\":\"B\",\"levels\":[{\"level\":1,\"room_id\":\"room:a:l1\","
			"\"cost_points\":0,\"cost_wins\":0,\"bg_manifest_id\":\"m\",\"bg_tier\":\"T0\","
			"\"profile_unlock_key\":\"room:a:l1\"}]}],\"comfort_tiers\":[{\"id\":\"T1\",\"min_comfort\":0,\"profile_unlock_key\":\"comfort:t1\"}]}"))), 
			"duplicate room_id"));

	// Dir level cross-check (#181): every capped_power source key must resolve
	// to a wings profile_unlock_key.
	const std::string good_dir = make_temp_dir("hub_x_good");
	std::ofstream(good_dir + "/capped_power.json") << kCappedPower;
	std::ofstream(good_dir + "/annex_wings.json") << kWings;
	CHECK(rp::validate_hub_dir(good_dir).ok);

	const std::string bad_cp =
			"{\"schema\":\"rp-capped-power@1\",\"schema_version\":1,\"ceiling_pct\":25,"
			"\"sources\":{\"rooms\":{\"mode\":\"sum\",\"values\":{\"room:ghost:l3\":4}}},"
			"\"enforcement\":\"clamped sum\"}";
	const std::string bad_dir = make_temp_dir("hub_x_bad");
	std::ofstream(bad_dir + "/capped_power.json") << bad_cp;
	std::ofstream(bad_dir + "/annex_wings.json") << kWings;
	const rp::HubReport report = rp::validate_hub_dir(bad_dir);
	CHECK(!report.ok);
	CHECK(has_message(report, "does not resolve to any annex_wings.json profile_unlock_key"));
}

void test_payouts_schema() {
	// #189: rp-payouts@1 validates clean when in range.
	const std::string good =
			"{\"schema\":\"rp-payouts@1\",\"schema_version\":1,\"scrip_win\":100,"
			"\"scrip_loss_pct\":33,\"seals_win\":1,\"placeholder\":true,\"notes\":\"[model] placeholder\"}";
	CHECK(rp::validate_hub_file(write_temp("hub_payouts_good.json", good)).ok);
	// Loss percent above 100 is rejected.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_payouts_loss.json",
			std::string("{\"schema\":\"rp-payouts@1\",\"schema_version\":1,\"scrip_win\":100,"
			"\"scrip_loss_pct\":101,\"seals_win\":1}"))),
			"scrip_loss_pct"));
	// Negative scrip is rejected.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_payouts_neg.json",
			std::string("{\"schema\":\"rp-payouts@1\",\"schema_version\":1,\"scrip_win\":-5,"
			"\"scrip_loss_pct\":33,\"seals_win\":1}"))),
			"scrip_win"));
	// Missing seals_win is rejected.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_payouts_missing.json",
			std::string("{\"schema\":\"rp-payouts@1\",\"schema_version\":1,\"scrip_win\":100,"
			"\"scrip_loss_pct\":33}"))),
			"seals_win"));
	// Wrong schema is rejected.
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_payouts_schema.json",
			std::string("{\"schema\":\"rp-payouts@2\",\"schema_version\":1,\"scrip_win\":100,"
			"\"scrip_loss_pct\":33,\"seals_win\":1}"))),
			"unknown schema"));
	// The core parser agrees with the validator on the shipped file.
	const std::filesystem::path hub = std::filesystem::path(RP_GAME_DIR) / "data" / "hub";
	const rp::HubLoadResult loaded = rp::load_hub_dir(hub);
	CHECK(loaded.ok);
	CHECK(loaded.has_payouts);
	CHECK(loaded.payouts.scrip_win == 100);
	CHECK(loaded.payouts.scrip_loss_pct == 33);
	CHECK(loaded.payouts.seals_win == 1);
	CHECK(loaded.payouts.placeholder);
	// And rejects an out-of-range file.
	const rp::PayoutParseResult bad = rp::parse_payouts(
			"{\"schema\":\"rp-payouts@1\",\"schema_version\":1,\"scrip_win\":100,\"scrip_loss_pct\":140,\"seals_win\":1}");
	CHECK(!bad.ok);
	// #194: the dial choice clamps to the levels unlocked by profile wins.
	const rp::AscensionEntry *c0 = rp::ascension_entry_for_choice(3, 0, loaded.ascension);
	CHECK(c0 != nullptr && c0->id == "ascension.0"); // wins-0 profile clamps 3 down
	const rp::AscensionEntry *c3 = rp::ascension_entry_for_choice(3, 40, loaded.ascension);
	CHECK(c3 != nullptr && c3->id == "ascension.3" && c3->enemy_stat_pct == 120);
	const rp::AscensionEntry *cmax = rp::ascension_entry_for_choice(-1, 40, loaded.ascension);
	CHECK(cmax != nullptr && cmax->id == "ascension.40"); // -1 = highest unlocked
	const rp::AscensionEntry *cover = rp::ascension_entry_for_choice(99, 40, loaded.ascension);
	CHECK(cover != nullptr && cover->id == "ascension.40"); // above wins clamps down
}

void test_scene_slots_schema_and_cross_check() {
	// #197: rp-scene-slots@1 validates clean and enforces T1 fallback, non-gating T2,
	// adult_only, platonic parity, and annex_wings.json venue/room/resident cross-checks.
	const std::string good_slot =
			"{\"schema\":\"rp-scene-slots@1\",\"schema_version\":1,\"slots\":[{"
			"\"id\":\"scene:charlotte_scarlett:t4_duet\",\"kind\":\"pair\","
			"\"participants\":[\"charlotte\",\"scarlett\"],\"adult_only\":true,"
			"\"venue\":\"private_suite\","
			"\"unlock\":{\"wing_id\":\"parlour\",\"min_wing_level\":3,"
			"\"pair_meters\":[{\"pair_id\":\"charlotte_scarlett\",\"min_level\":4}],"
			"\"required_unlocks\":[\"room:parlour:l3\"]},"
			"\"t1_fallback\":{\"manifest_id\":\"annex.scene.c_s_t4_t1\",\"tier\":\"T1\"},"
			"\"t2_optional\":{\"available\":true,\"gates_unlock\":false,"
			"\"manifest_id\":\"annex.scene.c_s_t4_t2\",\"depot\":\"dlc_t2\"},"
			"\"variants\":{\"comrades\":\"variant:c_s_t4:comrades\","
			"\"romance\":\"variant:c_s_t4:romance\",\"gameplay_parity\":true}}],"
			"\"placeholder\":true,\"notes\":\"placeholder\"}";
	CHECK(rp::validate_hub_file(write_temp("hub_slots_good.json", good_slot)).ok);

	// T2 must never gate an unlock.
	std::string bad_t2 = good_slot;
	bad_t2.replace(bad_t2.find("\"gates_unlock\":false"), 20, "\"gates_unlock\":true");
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_slots_t2_gate.json", bad_t2)),
			"gates_unlock must be false"));

	// Missing T1 fallback manifest_id is rejected.
	std::string bad_t1 = good_slot;
	bad_t1.replace(bad_t1.find("annex.scene.c_s_t4_t1"), 21, "");
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_slots_no_t1.json", bad_t1)),
			"t1_fallback.manifest_id"));

	// gameplay_parity must be true.
	std::string bad_parity = good_slot;
	bad_parity.replace(bad_parity.find("\"gameplay_parity\":true"), 22, "\"gameplay_parity\":false");
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_slots_parity.json", bad_parity)),
			"gameplay_parity must be true"));

	// adult_only must be true.
	std::string bad_adult = good_slot;
	bad_adult.replace(bad_adult.find("\"adult_only\":true"), 17, "\"adult_only\":false");
	CHECK(has_message(rp::validate_hub_file(write_temp("hub_slots_adult.json", bad_adult)),
			"adult_only must be true"));

	// Dir-level cross-check against annex_wings.json: unknown venue fails.
	const std::string bad_dir = make_temp_dir("hub_slots_x_bad");
	std::ofstream(bad_dir + "/annex_wings.json") << kWings;
	std::string ghost_venue = good_slot;
	ghost_venue.replace(ghost_venue.find("private_suite"), 13, "ghost_venue");
	std::ofstream(bad_dir + "/scene_slots.json") << ghost_venue;
	const rp::HubReport report = rp::validate_hub_dir(bad_dir);
	CHECK(!report.ok);
	CHECK(has_message(report, "does not resolve to any annex_wings.json scene_venues entry"));
}

} // namespace

int main() {
	test_real_hub_dir_passes();
	test_capped_power_valid_and_invalid();
	test_ascension_valid_and_invalid();
	test_hub_dir_and_binary();
	test_annex_wings_schema_and_cross_check();
	test_payouts_schema();
	test_scene_slots_schema_and_cross_check();

	if (g_failures != 0) {
		std::fprintf(stderr, "hub_tests: %d failed\n", g_failures);
		return 1;
	}
	std::puts("hub_tests: PASS");
	return 0;
}
