#include "rp_sim/balance.hpp"

#include "rules_core/hub.hpp"
#include "rules_core/json.hpp"
#include "rules_core/profile.hpp"

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

namespace rp {
namespace {

std::string read_file_text(const std::filesystem::path &path, bool &opened) {
	std::ifstream in(path, std::ios::binary);
	opened = static_cast<bool>(in);
	if (!opened) {
		return {};
	}
	std::ostringstream buffer;
	buffer << in.rdbuf();
	return buffer.str();
}

void append_json_string(std::string &out, const std::string &value) {
	out.push_back('"');
	for (char ch : value) {
		switch (ch) {
			case '"': out += "\\\""; break;
			case '\\': out += "\\\\"; break;
			case '\n': out += "\\n"; break;
			case '\r': out += "\\r"; break;
			case '\t': out += "\\t"; break;
			default: out.push_back(ch);
		}
	}
	out.push_back('"');
}

void append_hex64(std::string &out, std::uint64_t value) {
	char buf[17];
	std::snprintf(buf, sizeof(buf), "%016llx", static_cast<unsigned long long>(value));
	out += buf;
}

/// Outcome/turn tallies from one run's stdout (header line first, then one
/// game row per line with "outcome" and "turns" fields).
struct RunTally {
	int wins = 0;
	int losses = 0;
	int timeouts = 0;
	std::int64_t turns_total = 0;
	int rows = 0;
};

RunTally tally_run(const std::string &stdout_text) {
	RunTally tally;
	std::istringstream in(stdout_text);
	std::string line;
	bool first = true;
	while (std::getline(in, line)) {
		if (line.empty()) {
			continue;
		}
		if (first) {
			first = false; // replay header
			continue;
		}
		const JsonParseResult parsed = parse_json(line);
		if (!parsed.ok || parsed.value.type != JsonValue::Type::Object) {
			continue;
		}
		++tally.rows;
		const JsonValue *outcome = json_field(parsed.value, "outcome");
		const JsonValue *turns = json_field(parsed.value, "turns");
		if (turns != nullptr && turns->type == JsonValue::Type::Number) {
			tally.turns_total += static_cast<std::int64_t>(turns->number);
		}
		if (outcome != nullptr && outcome->type == JsonValue::Type::String) {
			if (outcome->string == "win") {
				++tally.wins;
			} else if (outcome->string == "loss") {
				++tally.losses;
			} else {
				++tally.timeouts;
			}
		}
	}
	return tally;
}

} // namespace

int run_balance_report(const SimConfig &base, const std::filesystem::path &profiles_dir,
		std::ostream &out, std::ostream &err) {
	if (!base.has_hub) {
		err << "rp_sim: --balance-report requires --hub\n";
		return 1;
	}
	std::error_code ec;
	if (!std::filesystem::is_directory(profiles_dir, ec)) {
		err << "rp_sim: profiles path not found: " << profiles_dir.string() << "\n";
		return 1;
	}
	std::vector<std::filesystem::path> presets;
	for (const auto &entry : std::filesystem::directory_iterator(profiles_dir, ec)) {
		if (entry.is_regular_file() && entry.path().extension() == ".json") {
			presets.push_back(entry.path());
		}
	}
	if (ec || presets.empty()) {
		err << "rp_sim: no preset .json files in " << profiles_dir.string() << "\n";
		return 1;
	}
	std::sort(presets.begin(), presets.end());

	const int base_player_hp = base.is_run ? base.run_session.encounters.front().player_hp
										   : base.encounter.player_hp;

	for (const std::filesystem::path &preset_path : presets) {
		bool opened = false;
		const std::string text = read_file_text(preset_path, opened);
		if (!opened) {
			err << "rp_sim: cannot open preset " << preset_path.string() << "\n";
			return 1;
		}
		const ProfileParseResult profile = parse_profile(text);
		if (!profile.ok) {
			err << "rp_sim: preset " << preset_path.string() << ": " << profile.error << "\n";
			return 1;
		}

		const int raw_pct = raw_power_bonus_pct(profile.profile, base.capped_power);
		const int bonus_pct = effective_power_bonus_pct(profile.profile, base.capped_power);
		const AscensionEntry *ascension = ascension_entry_for_wins(profile.profile.wins, base.ascension);
		const int effective_player_hp = base_player_hp + base_player_hp * bonus_pct / 100;

		SimConfig cfg = base;
		cfg.profile = profile.profile;
		std::ostringstream sim_out;
		std::ostringstream sim_err;
		const int rc = run_sim(cfg, sim_out, sim_err);
		if (rc != 0) {
			err << "rp_sim: balance sim failed for " << preset_path.filename().string() << ": "
				<< sim_err.str();
			return 1;
		}
		const RunTally tally = tally_run(sim_out.str());

		std::string line;
		line += "{\"schema\":\"rp-balance-report@1\",\"preset\":";
		append_json_string(line, preset_path.filename().string());
		line += ",\"snapshot_hash\":\"";
		append_hex64(line, profile_snapshot_hash(profile.profile));
		line += "\",\"wins\":" + std::to_string(profile.profile.wins);
		line += ",\"ascension_id\":";
		append_json_string(line, ascension != nullptr ? ascension->id : std::string(""));
		line += ",\"enemy_stat_pct\":" + std::to_string(ascension != nullptr ? ascension->enemy_stat_pct : 100);
		line += ",\"ceiling_pct\":" + std::to_string(base.capped_power.ceiling_pct);
		line += ",\"raw_power_pct\":" + std::to_string(raw_pct);
		line += ",\"power_bonus_pct\":" + std::to_string(bonus_pct);
		line += ",\"base_player_hp\":" + std::to_string(base_player_hp);
		line += ",\"effective_player_hp\":" + std::to_string(effective_player_hp);
		line += ",\"games\":" + std::to_string(tally.rows);
		line += ",\"wins_outcome\":" + std::to_string(tally.wins);
		line += ",\"losses\":" + std::to_string(tally.losses);
		line += ",\"timeouts\":" + std::to_string(tally.timeouts);
		line += ",\"avg_turns_milli\":" +
				std::to_string(tally.rows > 0 ? tally.turns_total * 1000 / tally.rows : 0);
		line += ",\"placeholder\":true";
		line += ",\"notes\":\"placeholder numbers [H] pending owner balance review; sim applies the clamped percent ceiling to player HP and the ascension enemy_stat_pct to enemy HP (#181)\"}";
		out << line << "\n";
	}
	return 0;
}

} // namespace rp
