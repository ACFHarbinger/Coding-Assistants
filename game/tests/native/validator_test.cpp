#include "validate_cards.hpp"
#include "rules_core/encounter.hpp"

#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <string>
#include <sys/wait.h>
#include <utility>

#ifndef RP_DATA_CARDS_DIR
#define RP_DATA_CARDS_DIR "data/cards"
#endif

#ifndef RP_VALIDATE_CARDS_BIN
#define RP_VALIDATE_CARDS_BIN "build/rp_validate_cards"
#endif

namespace {

int g_failures = 0;

void check(bool condition, const char *expression, int line) {
	if (!condition) {
		std::fprintf(stderr, "FAIL validator_test.cpp:%d %s\n", line, expression);
		g_failures += 1;
	}
}

#define CHECK(condition) check((condition), #condition, __LINE__)

std::pair<int, std::string> run_validator_process(const std::string &arg) {
	const std::string cmd = "\"" + std::string(RP_VALIDATE_CARDS_BIN) + "\" \"" + arg + "\" 2>&1";
	FILE *fp = popen(cmd.c_str(), "r");
	if (fp == nullptr) {
		return {-1, ""};
	}
	char buffer[256];
	std::string output;
	while (std::fgets(buffer, sizeof(buffer), fp) != nullptr) {
		output += buffer;
	}
	const int status = pclose(fp);
	const int exit_code = WIFEXITED(status) ? WEXITSTATUS(status) : status;
	return {exit_code, output};
}

void test_valid_directory_exits_zero() {
	const std::string valid_dir = std::string(RP_DATA_CARDS_DIR) + "/valid";
	const rp::ValidationReport report = rp::validate_card_path(valid_dir);
	CHECK(report.ok);
	CHECK(report.issues.empty());

	const auto [exit_code, output] = run_validator_process(valid_dir);
	CHECK(exit_code == 0);
	CHECK(output.empty());
}

void test_unknown_effect_directory_exits_nonzero() {
	const std::string invalid_dir = std::string(RP_DATA_CARDS_DIR) + "/invalid";
	const rp::ValidationReport report = rp::validate_card_path(invalid_dir);
	CHECK(!report.ok);
	CHECK(!report.issues.empty());

	bool found_unknown_effect = false;
	for (const auto &issue : report.issues) {
		if (issue.file.find("sample_unknown_effect.json") != std::string::npos &&
				issue.field == "effect.type" &&
				issue.message.find("unknown effect type") != std::string::npos) {
			found_unknown_effect = true;
			const std::string formatted = issue.format();
			CHECK(formatted.find("sample_unknown_effect.json:effect.type:") != std::string::npos);
		}
	}
	CHECK(found_unknown_effect);

	const auto [exit_code, output] = run_validator_process(invalid_dir);
	CHECK(exit_code != 0);
	CHECK(output.find("sample_unknown_effect.json") != std::string::npos);
	CHECK(output.find("effect.type") != std::string::npos);
	CHECK(output.find("unknown effect type") != std::string::npos);
}

void test_valid_file_exits_zero() {
	const std::string valid_file = std::string(RP_DATA_CARDS_DIR) + "/sample_valid.json";
	const rp::ValidationReport report = rp::validate_card_file(valid_file);
	CHECK(report.ok);
	CHECK(report.issues.empty());

	const auto [exit_code, output] = run_validator_process(valid_file);
	CHECK(exit_code == 0);
	CHECK(output.empty());
}

void test_unknown_effect_file_exits_nonzero() {
	const std::string invalid_file = std::string(RP_DATA_CARDS_DIR) + "/sample_unknown_effect.json";
	const rp::ValidationReport report = rp::validate_card_file(invalid_file);
	CHECK(!report.ok);
	CHECK(!report.issues.empty());

	const auto &issue = report.issues[0];
	CHECK(issue.file.find("sample_unknown_effect.json") != std::string::npos);
	CHECK(issue.field == "effect.type");
	CHECK(issue.message.find("unknown effect type") != std::string::npos);
	CHECK(issue.format().find("sample_unknown_effect.json:effect.type:") != std::string::npos);

	const auto [exit_code, output] = run_validator_process(invalid_file);
	CHECK(exit_code != 0);
	CHECK(output.find("sample_unknown_effect.json") != std::string::npos);
	CHECK(output.find("effect.type") != std::string::npos);
}

void test_out_of_range_amount_fails() {
	const std::string temp_file = "/tmp/rp_test_amount_overflow.json";
	std::ofstream out(temp_file);
	out << "{\"draw_per_turn\":5,\"energy_per_turn\":3,\"allure_composure_max\":3,\"allure_neutral_max\":6,"
	       "\"cards\":[{\"id\":\"over\",\"cost\":1,\"effects\":[{\"type\":\"damage\",\"amount\":{\"base\":2000000000,\"allure_scale\":1000000000}}]}]}";
	out.close();

	const rp::ValidationReport report = rp::validate_card_file(temp_file);
	CHECK(!report.ok);
	CHECK(!report.issues.empty());
	CHECK(report.issues[0].field == "amount");
	CHECK(report.issues[0].message.find("overflow") != std::string::npos);
	std::remove(temp_file.c_str());
}

void test_unknown_target_fails() {
	const std::string temp_file = "/tmp/rp_test_unknown_target.json";
	std::ofstream out(temp_file);
	out << "{\"draw_per_turn\":5,\"energy_per_turn\":3,\"allure_composure_max\":3,\"allure_neutral_max\":6,"
	       "\"cards\":[{\"id\":\"bad_target\",\"cost\":1,\"effects\":[{\"type\":\"damage\",\"target\":\"orbit\",\"amount\":1}]}]}";
	out.close();

	const rp::ValidationReport report = rp::validate_card_file(temp_file);
	CHECK(!report.ok);
	CHECK(!report.issues.empty());
	CHECK(report.issues[0].field == "effect.target");
	CHECK(report.issues[0].message.find("unknown target mode") != std::string::npos);
	std::remove(temp_file.c_str());
}

void test_unknown_condition_fails() {
	const std::string temp_file = "/tmp/rp_test_unknown_condition.json";
	std::ofstream out(temp_file);
	out << "{\"draw_per_turn\":5,\"energy_per_turn\":3,\"allure_composure_max\":3,\"allure_neutral_max\":6,"
	       "\"cards\":[{\"id\":\"bad_cond\",\"cost\":1,\"effects\":[{\"type\":\"damage\",\"amount\":1,\"condition\":{\"stance\":\"frenzy\"}}]}]}";
	out.close();

	const rp::ValidationReport report = rp::validate_card_file(temp_file);
	CHECK(!report.ok);
	CHECK(!report.issues.empty());
	CHECK(report.issues[0].field == "condition.stance");
	CHECK(report.issues[0].message.find("unknown stance") != std::string::npos);
	std::remove(temp_file.c_str());
}

void test_wrong_type_fails() {
	const std::string temp_file = "/tmp/rp_test_wrong_type.json";
	std::ofstream out(temp_file);
	out << "{\"draw_per_turn\":5,\"energy_per_turn\":3,\"allure_composure_max\":3,\"allure_neutral_max\":6,"
	       "\"cards\":[{\"id\":\"bad_cost\",\"cost\":\"one\",\"effects\":[]}]}";
	out.close();

	const rp::ValidationReport report = rp::validate_card_file(temp_file);
	CHECK(!report.ok);
	CHECK(!report.issues.empty());
	CHECK(report.issues[0].field == "card.cost");
	CHECK(report.issues[0].message.find("must be an integer") != std::string::npos);
	std::remove(temp_file.c_str());
}

void test_malformed_json_fails() {
	const std::string temp_file = "/tmp/rp_test_malformed.json";
	std::ofstream out(temp_file);
	out << "{\"cards\": [";
	out.close();

	const rp::ValidationReport report = rp::validate_card_file(temp_file);
	CHECK(!report.ok);
	CHECK(!report.issues.empty());
	CHECK(report.issues[0].field == "json");
	std::remove(temp_file.c_str());
}

void test_review_regressions() {
	const std::string temp_file = "/tmp/rp_test_review_regressions.json";
	const std::pair<std::string, std::string> cases[] = {
		{R"({"id":"generic","effects":[{"type":"damage","condition":{"any":[{"bogus":true}]}}]})", "condition.bogus"},
		{R"({"cards":[],"energy_per_turn":"wrong"})", "energy_per_turn"},
		{R"({"cards":[],"allure_composure_max":"wrong"})", "allure_composure_max"},
		{R"({"cards":[],"allure_neutral_max":11})", "allure_bands"}
	};
	for (const auto &[json, field] : cases) {
		std::ofstream out(temp_file);
		out << json;
		out.close();
		const auto [code, output] = run_validator_process(temp_file);
		CHECK(code != 0);
		CHECK(output.find(field) != std::string::npos);
	}
	std::ofstream out(temp_file);
	out << R"({"cards":[],"energy_per_turn":4})";
	out.close();
	CHECK(rp::validate_card_file(temp_file).ok);
	std::remove(temp_file.c_str());
}

void test_deck_combat_settings() {
	const std::string path = "/tmp/rp_review_deck.json";
	for (const std::string fields : {
		R"("energy_per_turn":"bad")",
		R"("draw_per_turn":-1)",
		R"("allure_composure_max":8,"allure_neutral_max":6)"
	}) {
		std::ofstream out(path);
		out << "{\"deck\":[]," << fields << "}";
		out.close();
		const auto [code, output] = run_validator_process(path);
		CHECK(code != 0);
		CHECK(!output.empty());
	}
	std::remove(path.c_str());
}

void test_missing_path_fails() {
	const rp::ValidationReport report = rp::validate_card_path("/nonexistent/cards/path");
	CHECK(!report.ok);
	CHECK(!report.issues.empty());
	CHECK(report.issues[0].field == "file");
}

void test_valid_decks_pass() {
	const std::string decks_dir = std::string(RP_DATA_CARDS_DIR) + "/../decks";
	const rp::ValidationReport report = rp::validate_card_path(decks_dir);
	CHECK(report.ok);
	CHECK(report.issues.empty());

	const auto [exit_code, output] = run_validator_process(decks_dir);
	CHECK(exit_code == 0);
	CHECK(output.empty());
}

void test_deck_with_unknown_card_fails() {
	const std::string temp_file = "/tmp/rp_test_unknown_card_deck.json";
	std::ofstream out(temp_file);
	out << R"({"deck":["strike","nonexistent_card_xyz"]})";
	out.close();

	const rp::ValidationReport report = rp::validate_card_file(temp_file);
	CHECK(!report.ok);
	CHECK(!report.issues.empty());
	CHECK(report.issues[0].field == "deck");
	CHECK(report.issues[0].message.find("deck names unknown card") != std::string::npos);
	std::remove(temp_file.c_str());
}

void test_full_deck_with_wrong_entry_count_fails() {
	const std::string temp_file = "/tmp/rp_test_full_wrong_count.json";
	std::ofstream out(temp_file);
	out << R"({"deck":["strike","block"]})";
	out.close();

	const rp::ValidationReport report = rp::validate_card_file(temp_file);
	CHECK(!report.ok);
	CHECK(!report.issues.empty());
	CHECK(report.issues[0].field == "deck");
	CHECK(report.issues[0].message.find("full deck must have exactly 24 entries") != std::string::npos);
	std::remove(temp_file.c_str());
}

void test_p_a_encounters_load() {
	const std::string dir = std::string(RP_DATA_CARDS_DIR) + "/../encounters/p_a";
	const char *files[] = {
		"e1_sparring_partner.json",
		"e2_street_duelist.json",
		"e3_twin_blades.json",
		"elite_rival_adept.json"
	};
	for (const char *file : files) {
		const std::string full_path = dir + "/" + file;
		std::ifstream in(full_path, std::ios::binary);
		CHECK(in.good());
		std::ostringstream buffer;
		buffer << in.rdbuf();
		const rp::EncounterLoadResult result = rp::load_encounter(buffer.str());
		CHECK(result.ok);
		CHECK(result.error.empty());
		CHECK(result.encounter.player_hp == 40);
		CHECK(!result.encounter.enemies.empty());
	}
}

void test_stage_1_encounters_load() {
	const std::string dir = std::string(RP_DATA_CARDS_DIR) + "/../encounters/stage_1";
	const char *files[] = {
		"sparring_mannequin.json",
		"chime_heart_bell.json",
		"verdigris_sabreur.json",
		"scissor_glaive_dancer.json",
		"cord_bound_bailiff.json",
		"ember_retort_still.json"
	};
	const int expected_hp[][2] = {{22, 0}, {26, 0}, {28, 20}, {30, 0}, {32, 0}, {34, 0}};
	const int expected_enemies[] = {1, 1, 2, 1, 1, 1};
	for (int i = 0; i < 6; ++i) {
		const std::string full_path = dir + "/" + files[i];
		std::ifstream in(full_path, std::ios::binary);
		CHECK(in.good());
		std::ostringstream buffer;
		buffer << in.rdbuf();
		const rp::EncounterLoadResult result = rp::load_encounter(buffer.str());
		CHECK(result.ok);
		CHECK(result.error.empty());
		CHECK(result.encounter.player_hp == 40);
		CHECK(static_cast<int>(result.encounter.enemies.size()) == expected_enemies[i]);
		CHECK(result.encounter.enemies[0].hp == expected_hp[i][0]);
		if (expected_enemies[i] == 2) {
			CHECK(result.encounter.enemies[1].hp == expected_hp[i][1]);
		}
		CHECK(!result.encounter.enemies[0].intent_cycle.empty());
	}
}

} // namespace

int main() {
	test_valid_directory_exits_zero();
	test_unknown_effect_directory_exits_nonzero();
	test_valid_file_exits_zero();
	test_unknown_effect_file_exits_nonzero();
	test_out_of_range_amount_fails();
	test_unknown_target_fails();
	test_unknown_condition_fails();
	test_wrong_type_fails();
	test_malformed_json_fails();
	test_missing_path_fails();
	test_deck_combat_settings();
	test_review_regressions();
	test_valid_decks_pass();
	test_deck_with_unknown_card_fails();
	test_full_deck_with_wrong_entry_count_fails();
	test_p_a_encounters_load();
	test_stage_1_encounters_load();

	if (g_failures != 0) {
		std::fprintf(stderr, "rp_validate_cards_tests: %d failed\n", g_failures);
		return 1;
	}
	std::puts("rp_validate_cards_tests: PASS");
	return 0;
}
