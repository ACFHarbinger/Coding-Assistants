#include "rules_io/loaders.hpp"
#include "rp_sim/balance.hpp"
#include "rp_sim/hook.hpp"
#include "rp_sim/sim.hpp"

#include "rules_core/catalog.hpp"
#include "rules_core/hub.hpp"
#include "rules_core/profile.hpp"
#include "rules_core/encounter.hpp"
#include "rules_core/run.hpp"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <charconv>
#include <string_view>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#ifndef RP_DEFAULT_ENCOUNTER
#define RP_DEFAULT_ENCOUNTER "game/data/encounters/sample_encounter.json"
#endif
#ifndef RP_DEFAULT_CARDS
#define RP_DEFAULT_CARDS "game/data/cards/sample_valid.json"
#endif
#ifndef RP_DEFAULT_PROFILES
#define RP_DEFAULT_PROFILES "game/data/profiles/presets"
#endif

namespace {

void usage(std::ostream &err) {
	err << "Usage: rp_sim --seed <u64> --games <n> "
		   "(--policy random|greedy|greedy_blind|greedy_meter|greedy_blind_strict|greedy_stance|greedy_both "
		   "| --search beam) "
		   "[--encounter <path>] [--run <path>] [--cards <file-or-dir>] [--deck <path>] "
		   "[--decisions <path>] [--max-turns 200] [--max-actions 10000]\n"
	   "[--profile <rp-profile@1.json>] [--hub <hub-dir>]\n"
	   "       rp_sim --seed <u64> --balance-report --hub <hub-dir> [--profiles <dir>]\n"
	   "           [--games 20] [--encounter <path>] [--cards <file-or-dir>]\n"
		   "       rp_sim --seed <u64> --cards <hook001-dir> --deck <path> "
		   "[--hook-model 1|2|3b|3a|4|5] [--hook-params <json>] "
		   "[--exam-bank <json>] [--exam-generate <n>]\n"
		   "--search beam is not a policy. It does not change policy JSONL.\n"
		   "Omit --hook-model for the legacy P-A/P-B path. Hook flags default off.\n"
		   "A directory named hook001 loads deck ids from that directory, then p_b, then p_a.\n"
		   "With --deck otherwise, --cards must be a card directory: one card JSON per file, "
		   "plus shared primitives from a sibling p_a directory when the deck "
		   "references them.\n"
		   "With --run, the simulator executes the full multi-fight run sequentially.\n"
	   "--profile freezes an rp-profile@1 meta snapshot into the replay header (#170);\n"
	   "without it the empty profile is frozen. The snapshot is pinned by snapshot_hash\n"
	   "and the profile JSON, not folded into content_version.\n"
	   "--hub folds every file under the hub dir (rp-capped-power@1, rp-ascension@1,\n"
	   "rp-annex-wings@1, rp-payouts@1) into content_version, pinning hub content in\n"
	   "the replay header (#175). Without --hub the content hash is unchanged.\n"
	   "With --hub the sim also applies hub content (#181): the clamped percent\n"
	   "ceiling to player HP and the wins-keyed ascension enemy_stat_pct to enemy HP.\n"
	   "--balance-report prints one rp-balance-report@1 line per preset profile;\n"
	   "all reported numbers are placeholders.\n";
}

std::string read_text(const std::filesystem::path &path, std::string &error) {
	std::ifstream in(path, std::ios::binary);
	if (!in) {
		error = "cannot open " + path.string();
		return {};
	}
	std::ostringstream buffer;
	buffer << in.rdbuf();
	return buffer.str();
}

std::filesystem::path resolve_cards_path(const std::filesystem::path &path, std::string &error) {
	if (std::filesystem::is_directory(path)) {
		const std::filesystem::path preferred = path / "sample_valid.json";
		if (std::filesystem::is_regular_file(preferred)) {
			return preferred;
		}
		error = "directory " + path.string() + " has no sample_valid.json catalog";
		return {};
	}
	if (!std::filesystem::is_regular_file(path)) {
		error = "cards path not found: " + path.string();
		return {};
	}
	return path;
}

bool parse_u64(const char *text, std::uint64_t &out) {
	if (text == nullptr || *text == '\0') {
		return false;
	}
	const std::string_view value(text);
	const auto result = std::from_chars(value.data(), value.data() + value.size(), out);
	return result.ec == std::errc{} && result.ptr == value.data() + value.size();
}

bool parse_positive_int(const char *text, int &out) {
	if (text == nullptr || *text == '\0') {
		return false;
	}
	char *end = nullptr;
	const long value = std::strtol(text, &end, 10);
	if (end == text || *end != '\0' || value <= 0 || value > 1000000L) {
		return false;
	}
	out = static_cast<int>(value);
	return true;
}

} // namespace

int main(int argc, char **argv) {
	bool have_seed = false;
	bool have_games = false;
	bool have_policy = false;
	bool have_search = false;
	bool have_deck = false;
	bool have_run = false;
	bool have_decisions = false;
	bool have_hook_model = false;
	bool exam_mode = false;
	bool balance_mode = false;
	int exam_generate = 0;
	rp::SimConfig cfg;
	cfg.max_turns = rp::kDefaultMaxTurns;
	std::filesystem::path encounter_path = RP_DEFAULT_ENCOUNTER;
	std::filesystem::path cards_path = RP_DEFAULT_CARDS;
	std::filesystem::path deck_path;
	std::filesystem::path run_path;
	std::filesystem::path decisions_path;
	std::filesystem::path hook_params_path;
	std::filesystem::path exam_bank_path;
	std::filesystem::path profile_path;
	std::filesystem::path hub_path;
	std::filesystem::path profiles_path = RP_DEFAULT_PROFILES;

	for (int i = 1; i < argc; ++i) {
		const std::string arg = argv[i];
		auto need_value = [&](const char *flag) -> const char * {
			if (i + 1 >= argc) {
				std::cerr << "rp_sim: " << flag << " needs a value\n";
				return nullptr;
			}
			return argv[++i];
		};
		if (arg == "--seed") {
			const char *value = need_value("--seed");
			if (value == nullptr || !parse_u64(value, cfg.seed)) {
				usage(std::cerr);
				return 1;
			}
			have_seed = true;
		} else if (arg == "--games") {
			const char *value = need_value("--games");
			if (value == nullptr || !parse_positive_int(value, cfg.games)) {
				usage(std::cerr);
				return 1;
			}
			have_games = true;
		} else if (arg == "--policy") {
			const char *value = need_value("--policy");
			if (value == nullptr) {
				return 1;
			}
			const std::string policy = value;
			if (policy == "random") {
				cfg.policy = rp::SimPolicy::Random;
			} else if (policy == "greedy") {
				cfg.policy = rp::SimPolicy::Greedy;
			} else if (policy == "greedy_blind") {
				cfg.policy = rp::SimPolicy::GreedyBlind;
			} else if (policy == "greedy_meter") {
				cfg.policy = rp::SimPolicy::GreedyMeter;
			} else if (policy == "greedy_blind_strict") {
				cfg.policy = rp::SimPolicy::GreedyBlindStrict;
			} else if (policy == "greedy_stance") {
				cfg.policy = rp::SimPolicy::GreedyStance;
			} else if (policy == "greedy_both") {
				cfg.policy = rp::SimPolicy::GreedyBoth;
			} else {
				std::cerr << "rp_sim: --policy must be random, greedy, greedy_blind, greedy_meter, "
							 "greedy_blind_strict, greedy_stance or greedy_both\n";
				usage(std::cerr);
				return 1;
			}
			have_policy = true;
		} else if (arg == "--search") {
			const char *value = need_value("--search");
			if (value == nullptr) {
				return 1;
			}
			const std::string search = value;
			if (search == "beam") {
				cfg.search = rp::SimSearch::Beam;
			} else if (search == "mcts") {
				std::cerr << "rp_sim: --search mcts is not implemented\n";
				return 1;
			} else {
				std::cerr << "rp_sim: --search must be beam\n";
				usage(std::cerr);
				return 1;
			}
			have_search = true;
		} else if (arg == "--encounter") {
			const char *value = need_value("--encounter");
			if (value == nullptr) {
				return 1;
			}
			encounter_path = value;
		} else if (arg == "--run") {
			const char *value = need_value("--run");
			if (value == nullptr) {
				return 1;
			}
			run_path = value;
			have_run = true;
		} else if (arg == "--decisions") {
			const char *value = need_value("--decisions");
			if (value == nullptr) {
				return 1;
			}
			decisions_path = value;
			have_decisions = true;
		} else if (arg == "--cards") {
			const char *value = need_value("--cards");
			if (value == nullptr) {
				return 1;
			}
			cards_path = value;
		} else if (arg == "--deck") {
			const char *value = need_value("--deck");
			if (value == nullptr) {
				return 1;
			}
			deck_path = value;
			have_deck = true;
		} else if (arg == "--max-actions") {
			const char *value = need_value("--max-actions");
			if (value == nullptr || !parse_positive_int(value, cfg.max_actions)) {
				usage(std::cerr);
				return 1;
			}
		} else if (arg == "--hook-model") {
			const char *value = need_value("--hook-model");
			if (value == nullptr || !rp::parse_hook_model(value, cfg.hook_model)) {
				std::cerr << "rp_sim: --hook-model must be 1, 2, 3b, 3a, 4, or 5\n";
				return 1;
			}
			cfg.hook_model_label = rp::hook_model_token(cfg.hook_model);
			have_hook_model = true;
		} else if (arg == "--hook-params") {
			const char *value = need_value("--hook-params");
			if (value == nullptr) {
				return 1;
			}
			hook_params_path = value;
		} else if (arg == "--exam-bank") {
			const char *value = need_value("--exam-bank");
			if (value == nullptr) {
				return 1;
			}
			exam_bank_path = value;
			exam_mode = true;
		} else if (arg == "--exam-generate") {
			const char *value = need_value("--exam-generate");
			if (value == nullptr || !parse_positive_int(value, exam_generate)) {
				usage(std::cerr);
				return 1;
			}
			exam_mode = true;
		} else if (arg == "--profile") {
		const char *value = need_value("--profile");
		if (value == nullptr) {
			return 1;
		}
		profile_path = value;
	} else if (arg == "--hub") {
		const char *value = need_value("--hub");
		if (value == nullptr) {
			return 1;
		}
		hub_path = value;
	} else if (arg == "--profiles") {
		const char *value = need_value("--profiles");
		if (value == nullptr) {
			return 1;
		}
		profiles_path = value;
	} else if (arg == "--balance-report") {
		balance_mode = true;
	} else if (arg == "--max-turns") {
			const char *value = need_value("--max-turns");
			if (value == nullptr || !parse_positive_int(value, cfg.max_turns)) {
				usage(std::cerr);
				return 1;
			}
		} else {
			std::cerr << "rp_sim: unknown argument " << arg << "\n";
			usage(std::cerr);
			return 1;
		}
	}

	if (balance_mode) {
		// Balance-report mode: --seed and --hub are required; --games defaults
		// to 20 and the policy to greedy.
		if (!have_seed || hub_path.empty()) {
			std::cerr << "rp_sim: --balance-report requires --seed and --hub\n";
			usage(std::cerr);
			return 1;
		}
		if (exam_mode) {
			std::cerr << "rp_sim: --balance-report does not take --exam-bank/--exam-generate\n";
			return 1;
		}
		if (!have_games) {
			cfg.games = 20;
		}
		if (!have_policy && !have_search) {
			cfg.policy = rp::SimPolicy::Greedy;
		}
	} else if (!have_seed || (!exam_mode && (!have_games || (!have_policy && !have_search)))) {
		usage(std::cerr);
		return 1;
	}
	if (exam_mode && (have_policy || have_search)) {
		std::cerr << "rp_sim: --exam-bank does not take --policy or --search\n";
		return 1;
	}
	if (!hook_params_path.empty() && !have_hook_model) {
		std::cerr << "rp_sim: --hook-params requires --hook-model\n";
		return 1;
	}

	// #170: --profile loads a frozen rp-profile@1 snapshot that the replay
	// header pins via snapshot_hash + profile JSON. It is meta state, not run
	// content, so it is deliberately not folded into content_version below.
	if (!profile_path.empty()) {
		std::string profile_error;
		std::string profile_json = read_text(profile_path, profile_error);
		if (profile_json.empty()) {
			std::cerr << "rp_sim: " << profile_error << "\n";
			return 1;
		}
		const rp::ProfileParseResult profile = rp::parse_profile(profile_json);
		if (!profile.ok) {
			std::cerr << "rp_sim: profile " << profile_path.string() << ": " << profile.error << "\n";
			return 1;
		}
		cfg.profile = profile.profile;
	}

	// #175/#181: --hub loads the hub content (capped_power.json, ascension.json,
	// optional annex_wings.json) so the sim can apply it; the content hash below
	// still pins the exact files.
	if (!hub_path.empty()) {
		const rp::HubLoadResult hub = rp::load_hub_dir(hub_path);
		if (!hub.ok) {
			std::cerr << "rp_sim: hub " << hub_path.string() << ": " << hub.error << "\n";
			return 1;
		}
		cfg.has_hub = true;
		cfg.capped_power = hub.capped_power;
		cfg.ascension = hub.ascension;
		// #189: optional payouts.json; run-mode rows then carry the run-end
		// payout computed from the replay outcome.
		cfg.has_payouts = hub.has_payouts;
		cfg.payouts = hub.payouts;
	}

	std::ofstream decisions_file;
	if (have_decisions) {
		decisions_file.open(decisions_path, std::ios::binary);
		if (!decisions_file) {
			std::cerr << "rp_sim: cannot open decisions file " << decisions_path.string() << "\n";
			return 1;
		}
		cfg.decisions_stream = &decisions_file;
	}

	std::string error;
	if (have_deck) {
		const bool hook_dir = cards_path.filename() == "hook001";
		const rp::CatalogLoadResult catalog = hook_dir ? rp::load_hook001_catalog(cards_path, deck_path)
													   : rp::load_catalog_dir(cards_path, deck_path);
		if (!catalog.ok) {
			std::cerr << "rp_sim: cards: " << catalog.error << "\n";
			return 1;
		}
		cfg.catalog = catalog.catalog;
	} else {
		const std::filesystem::path catalog_file = resolve_cards_path(cards_path, error);
		if (catalog_file.empty()) {
			std::cerr << "rp_sim: " << error << "\n";
			return 1;
		}
		const std::string catalog_json = read_text(catalog_file, error);
		if (catalog_json.empty()) {
			std::cerr << "rp_sim: " << error << "\n";
			return 1;
		}
		const rp::CatalogLoadResult catalog = rp::load_catalog(catalog_json);
		if (!catalog.ok) {
			std::cerr << "rp_sim: cards: " << catalog.error << "\n";
			return 1;
		}
		cfg.catalog = catalog.catalog;
	}

	if (have_hook_model) {
		std::string params_json;
		if (!hook_params_path.empty()) {
			params_json = read_text(hook_params_path, error);
			if (params_json.empty()) {
				std::cerr << "rp_sim: " << error << "\n";
				return 1;
			}
		}
		std::string params_error;
		if (!rp::apply_hook_params(cfg.hook_model, params_json, cfg.catalog, cfg.hook_params_id, params_error)) {
			std::cerr << "rp_sim: hook params: " << params_error << "\n";
			return 1;
		}
	}

	if (exam_mode) {
		return rp::run_exams(cfg, exam_bank_path, exam_generate, std::cout, std::cerr);
	}

	if (have_run) {
		std::string run_error;
		rp::RunSession run_session = rp::load_run_file(run_path, run_error);
		if (!run_error.empty() || run_session.encounters.empty()) {
			std::cerr << "rp_sim: run " << run_path.string() << ": " << run_error << "\n";
			return 1;
		}
		cfg.is_run = true;
		cfg.run_session = std::move(run_session);
	} else {
		const std::string encounter_json = read_text(encounter_path, error);
		if (encounter_json.empty()) {
			std::cerr << "rp_sim: " << error << "\n";
			return 1;
		}
		const rp::EncounterLoadResult encounter = rp::load_encounter(encounter_json);
		if (!encounter.ok) {
			std::cerr << "rp_sim: encounter: " << encounter.error << "\n";
			return 1;
		}
		cfg.encounter = encounter.encounter;
	}

	if (balance_mode) {
		return rp::run_balance_report(cfg, profiles_path, std::cout, std::cerr);
	}

	// #163: content version = FNV-1a over the exact bytes of every input file
	// (cards file or directory, deck, encounter/run, hook params), so the replay
	// header pins the content a replay ran against.
	{
		std::string content_material;
		std::function<void(const std::filesystem::path &)> hash_path = [&](const std::filesystem::path &path) {
			std::error_code ec;
			if (std::filesystem::is_directory(path, ec)) {
				std::vector<std::filesystem::path> files;
				for (const auto &entry : std::filesystem::recursive_directory_iterator(path, ec)) {
					if (entry.is_regular_file()) {
						files.push_back(entry.path());
					}
				}
				std::sort(files.begin(), files.end());
				for (const auto &file : files) {
					hash_path(file);
				}
				return;
			}
			std::string bytes = read_text(path, error);
			content_material += path.filename().string();
			content_material.push_back('\0');
			content_material += bytes;
		};
		hash_path(cards_path);
		if (have_deck) {
			hash_path(deck_path);
		}
		hash_path(have_run ? run_path : encounter_path);
		if (!hook_params_path.empty()) {
			hash_path(hook_params_path);
		}
		// #175: opt-in — fold the hub content files (rp-capped-power@1,
		// rp-ascension@1) into content_version so a replay pins them.
		// Without --hub the hash is byte-identical to before.
		if (!hub_path.empty()) {
			std::error_code hub_ec;
			if (!std::filesystem::exists(hub_path, hub_ec)) {
				std::cerr << "rp_sim: hub path not found: " << hub_path.string() << "\n";
				return 1;
			}
			hash_path(hub_path);
		}
		char content_hex[17];
		std::snprintf(content_hex, sizeof(content_hex), "%016llx",
				static_cast<unsigned long long>(rp::fnv1a64(content_material)));
		cfg.content_version = content_hex;
	}

	return rp::run_sim(cfg, std::cout, std::cerr);
}
