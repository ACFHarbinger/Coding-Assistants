#include "validate_assets.hpp"

#include <cstdio>
#include <fstream>
#include <filesystem>
#include <iterator>
#include <string>
#include <sys/wait.h>
#include <utility>

#ifndef RP_ASSET_MANIFEST
#define RP_ASSET_MANIFEST "data/assets/manifest.json"
#endif

#ifndef RP_VALIDATE_ASSETS_BIN
#define RP_VALIDATE_ASSETS_BIN "build/rp_validate_assets"
#endif

namespace {

int g_failures = 0;

void check(bool condition, const char *expression, int line) {
	if (!condition) {
		std::fprintf(stderr, "FAIL assets_test.cpp:%d %s\n", line, expression);
		g_failures += 1;
	}
}

#define CHECK(condition) check((condition), #condition, __LINE__)

const char *kEntry =
		"{\"id\":\"card.sample.art\",\"path\":\"res://assets/placeholders/sample_card.svg\","
		"\"kind\":\"card_art\",\"status\":\"placeholder\",\"origin\":\"human\","
		"\"author\":\"prototype\",\"created\":\"2026-10-13\",\"tier\":\"T0\",\"notes\":\"sample\"}";

std::string manifest_with(const std::string &assets, int version = 1) {
	return "{\"schema_version\":" + std::to_string(version) + ",\"assets\":[" + assets + "]}";
}

std::string write_temp(const std::string &name, const std::string &body) {
	const std::string path = "/tmp/" + name;
	std::ofstream out(path);
	out << body;
	return path;
}

bool has_message(const rp::AssetReport &report, const std::string &id, const std::string &message) {
	for (const rp::AssetIssue &issue : report.issues) {
		if (issue.id == id && issue.message.find(message) != std::string::npos) {
			const std::string formatted = issue.format();
			if (formatted.find(":" + id + ": ") != std::string::npos &&
					formatted.find(message) != std::string::npos) {
				return true;
			}
		}
	}
	return false;
}

std::pair<int, std::string> run_binary(const std::string &arg) {
	const std::string cmd = "\"" + std::string(RP_VALIDATE_ASSETS_BIN) + "\" \"" + arg + "\" 2>&1";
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

std::string replace_once(std::string entry, const std::string &from, const std::string &to) {
	const std::size_t at = entry.find(from);
	if (at == std::string::npos) {
		return entry;
	}
	entry.replace(at, from.size(), to);
	return entry;
}

} // namespace

int main() {
	const std::string seeded = RP_ASSET_MANIFEST;
	{
		std::ifstream in(seeded);
		CHECK(static_cast<bool>(in));
		std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
		CHECK(text.find("card.sample.art") != std::string::npos);
		CHECK(text.find("placeholder") != std::string::npos);
		CHECK(text.find("human") != std::string::npos);
		CHECK(text.find("res://assets/placeholders/sample_card.svg") != std::string::npos);
	}
	const rp::AssetReport seeded_report = rp::validate_assets_file(seeded);
	CHECK(seeded_report.ok);
	CHECK(seeded_report.issues.empty());
	const auto [seed_exit, seed_output] = run_binary(seeded);
	CHECK(seed_exit == 0);
	CHECK(seed_output.empty());

	const std::string bad_kind = write_temp(
			"rp_assets_kind.json", manifest_with(replace_once(kEntry, "card_art", "poster")));
	const rp::AssetReport kind_report = rp::validate_assets_file(bad_kind);
	CHECK(!kind_report.ok);
	CHECK(has_message(kind_report, "card.sample.art", "unknown kind 'poster'"));

	const std::string bad_status = write_temp(
			"rp_assets_status.json", manifest_with(replace_once(kEntry, "\"status\":\"placeholder\"", "\"status\":\"draft\"")));
	CHECK(has_message(rp::validate_assets_file(bad_status), "card.sample.art", "unknown status 'draft'"));

	const std::string bad_origin = write_temp(
			"rp_assets_origin.json", manifest_with(replace_once(kEntry, "human", "stock")));
	CHECK(has_message(rp::validate_assets_file(bad_origin), "card.sample.art", "unknown origin 'stock'"));

	const std::string bad_tier = write_temp(
			"rp_assets_tier.json", manifest_with(replace_once(kEntry, "T0", "T3")));
	CHECK(has_message(rp::validate_assets_file(bad_tier), "card.sample.art", "unknown tier 'T3'"));

	const std::string ai_entry = replace_once(kEntry, "\"origin\":\"human\"",
			"\"origin\":\"ai_generated\",\"tool\":\"ComfyUI\",\"model\":\"Illustrious XL v2.0\","
			"\"model_licence\":\"CreativeML OpenRAIL-M\",\"model_source\":\"hf\",\"seed_or_prompt_ref\":\"1\","
			"\"lora\":\"style.safetensors\",\"lora_licence\":\"unknown\",\"lora_source\":\"owner\"");
	CHECK(has_message(rp::validate_assets_file(write_temp("rp_assets_lora_unknown.json", manifest_with(ai_entry))),
			"card.sample.art", "lora_licence is unknown without a production_blocker"));
	const std::string blocked_entry = replace_once(ai_entry, "\"notes\":\"sample\"",
			"\"notes\":\"sample\",\"production_blocker\":\"LoRA licence unknown\"");
	CHECK(rp::validate_assets_file(write_temp("rp_assets_blocked.json", manifest_with(blocked_entry))).ok);
	CHECK(has_message(rp::validate_assets_file(write_temp("rp_assets_blocked_ready.json",
							  manifest_with(replace_once(blocked_entry, "\"status\":\"placeholder\"",
									  "\"status\":\"production_ready\"")))),
			"card.sample.art", "production_ready asset has a production_blocker"));
	CHECK(has_message(rp::validate_assets_file(write_temp("rp_assets_blocked_empty.json",
							  manifest_with(replace_once(blocked_entry, "LoRA licence unknown", "")))),
			"card.sample.art", "production_blocker must be a non-empty string"));
	CHECK(has_message(rp::validate_assets_file(write_temp("rp_assets_lora_source.json",
							  manifest_with(replace_once(blocked_entry, ",\"lora_source\":\"owner\"", "")))),
			"card.sample.art", "missing lora_source"));

	const std::string duplicate = write_temp("rp_assets_dup.json", manifest_with(std::string(kEntry) + "," + kEntry));
	const rp::AssetReport dup_report = rp::validate_assets_file(duplicate);
	CHECK(!dup_report.ok);
	CHECK(has_message(dup_report, "card.sample.art", "duplicate id 'card.sample.art'"));

	const std::string missing_path = write_temp("rp_assets_missing.json",
			manifest_with(replace_once(kEntry, "res://assets/placeholders/sample_card.svg",
					"res://assets/placeholders/missing.svg")));
	CHECK(has_message(rp::validate_assets_file(missing_path), "card.sample.art",
			"path does not exist: res://assets/placeholders/missing.svg"));

	// A res:// spelling must not disguise a symlink outside the game root.
	const auto game_root = std::filesystem::path(seeded).parent_path().parent_path().parent_path();
	const auto link = game_root / "assets" / "rp_review_escape.tmp";
	const auto outside = write_temp("rp_assets_outside.tmp", "outside");
	std::error_code ec;
	std::filesystem::create_symlink(outside, link, ec);
	CHECK(!ec);
	if (!ec) {
		const auto escaped = write_temp("rp_assets_escape.json", manifest_with(replace_once(
				kEntry, "res://assets/placeholders/sample_card.svg", "res://assets/rp_review_escape.tmp")));
		CHECK(has_message(rp::validate_assets_file(escaped), "card.sample.art", "path must stay inside"));
		std::filesystem::remove(link);
	}

	const std::string ai_missing = write_temp("rp_assets_ai.json",
			manifest_with(replace_once(kEntry, "\"origin\":\"human\"", "\"origin\":\"ai_generated\"")));
	const rp::AssetReport ai_report = rp::validate_assets_file(ai_missing);
	CHECK(has_message(ai_report, "card.sample.art", "missing tool"));
	CHECK(has_message(ai_report, "card.sample.art", "missing model"));
	CHECK(has_message(ai_report, "card.sample.art", "missing model_licence"));
	CHECK(has_message(ai_report, "card.sample.art", "missing model_source"));
	CHECK(has_message(ai_report, "card.sample.art", "missing seed_or_prompt_ref"));

	const std::string assisted =
			replace_once(kEntry, "\"origin\":\"human\"",
					"\"origin\":\"human_ai_assisted\",\"tool\":\"local\",\"model\":\"SDXL base 1.0\","
					"\"model_licence\":\"OpenRAIL++\",\"model_source\":\"stabilityai/stable-diffusion-xl-base-1.0\"");
	const std::string assisted_path = write_temp("rp_assets_assisted.json", manifest_with(assisted));
	CHECK(has_message(rp::validate_assets_file(assisted_path), "card.sample.art", "missing seed_or_prompt_ref"));

	const std::string ai_ok = replace_once(kEntry, "\"origin\":\"human\"",
			"\"origin\":\"ai_generated\",\"tool\":\"local\",\"model\":\"SDXL base 1.0\","
			"\"model_licence\":\"OpenRAIL++\",\"model_source\":\"stabilityai/stable-diffusion-xl-base-1.0\","
			"\"seed_or_prompt_ref\":\"notes/sample\"");
	const rp::AssetReport ai_ok_report = rp::validate_assets_file(write_temp("rp_assets_ai_ok.json", manifest_with(ai_ok)));
	CHECK(ai_ok_report.ok);

	const std::string t2 = write_temp("rp_assets_t2.json", manifest_with(replace_once(kEntry, "T0", "T2")));
	CHECK(has_message(rp::validate_assets_file(t2), "card.sample.art", "T2 asset in the base set"));

	const std::string t2_dlc = replace_once(replace_once(kEntry, "T0", "T2"), "\"notes\":\"sample\"",
			"\"notes\":\"sample\",\"depot\":\"dlc\"");
	CHECK(rp::validate_assets_file(write_temp("rp_assets_t2_dlc.json", manifest_with(t2_dlc))).ok);

	const std::string bad_version = write_temp("rp_assets_version.json", manifest_with(kEntry, 2));
	const rp::AssetReport version_report = rp::validate_assets_file(bad_version);
	CHECK(has_message(version_report, "-", "schema_version must be 1"));

	const auto [cli_exit, cli_output] = run_binary(bad_kind);
	CHECK(cli_exit != 0);
	CHECK(cli_output.find("card.sample.art") != std::string::npos);
	CHECK(cli_output.find("unknown kind 'poster'") != std::string::npos);

	if (g_failures != 0) {
		std::fprintf(stderr, "rp_validate_assets_tests: %d failed\n", g_failures);
		return 1;
	}
	std::puts("rp_validate_assets_tests: PASS");
	return 0;
}
