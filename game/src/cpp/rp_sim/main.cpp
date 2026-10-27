#include "rules_io/loaders.hpp"
#include "rp_sim/sim.hpp"

#include "rules_core/catalog.hpp"
#include "rules_core/encounter.hpp"
#include "rules_core/run.hpp"

#include <cstdlib>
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

namespace {

void usage(std::ostream &err) {
	err << "Usage: rp_sim --seed <u64> --games <n> "
		   "(--policy random|greedy|greedy_blind|greedy_meter|greedy_blind_strict | --search beam) "
		   "[--encounter <path>] [--run <path>] [--cards <file-or-dir>] [--deck <path>] "
		   "[--decisions <path>] [--max-turns 200] [--max-actions 10000]\n"
		   "--search beam is not a policy. It does not change policy JSONL.\n"
		   "With --deck, --cards must be a card directory: one card JSON per file, "
		   "plus shared primitives from a sibling p_a directory when the deck "
		   "references them.\n"
		   "With --run, the simulator executes the full multi-fight run sequentially.\n";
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
	rp::SimConfig cfg;
	cfg.max_turns = rp::kDefaultMaxTurns;
	std::filesystem::path encounter_path = RP_DEFAULT_ENCOUNTER;
	std::filesystem::path cards_path = RP_DEFAULT_CARDS;
	std::filesystem::path deck_path;
	std::filesystem::path run_path;
	std::filesystem::path decisions_path;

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
			} else {
				std::cerr << "rp_sim: --policy must be random, greedy, greedy_blind, greedy_meter or greedy_blind_strict\n";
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

	if (!have_seed || !have_games || (!have_policy && !have_search)) {
		usage(std::cerr);
		return 1;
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
		const rp::CatalogLoadResult catalog = rp::load_catalog_dir(cards_path, deck_path);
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

	return rp::run_sim(cfg, std::cout, std::cerr);
}
