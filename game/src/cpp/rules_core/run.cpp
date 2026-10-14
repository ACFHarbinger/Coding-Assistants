#include "rules_core/run.hpp"

#include "rules_core/encounter.hpp"
#include "rules_core/json.hpp"
#include "rules_core/rng.hpp"

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <sstream>

namespace rp {
namespace {

bool is_path_string(const JsonValue &value) {
	return value.type == JsonValue::Type::String && !value.string.empty();
}

} // namespace

RunLoadResult load_run_json(std::string_view json) {
	RunLoadResult out;
	const JsonParseResult parsed = parse_json(json);
	if (!parsed.ok) {
		out.error = parsed.error;
		return out;
	}
	if (parsed.value.type != JsonValue::Type::Object) {
		out.error = "run root is not an object";
		return out;
	}
	if (const JsonValue *id = json_field(parsed.value, "id")) {
		if (id->type == JsonValue::Type::String) {
			out.def.id = id->string;
		}
	}
	const JsonValue *encounters = json_field(parsed.value, "encounters");
	if (encounters == nullptr || encounters->type != JsonValue::Type::Array ||
			encounters->array.empty()) {
		out.error = "encounters must be a non-empty array";
		return out;
	}
	for (const JsonValue &entry : encounters->array) {
		if (!is_path_string(entry)) {
			out.error = "encounter path must be a non-empty string";
			return out;
		}
		out.def.encounter_paths.push_back(entry.string);
	}
	out.ok = true;
	return out;
}

std::uint64_t fight_seed(std::uint64_t run_seed, int fight_index) {
	SplitMix64 rng(run_seed);
	for (int i = 0; i < fight_index; ++i) {
		(void)rng.next();
	}
	return rng.state();
}

bool fight_won(const RulesState &state) {
	if (state.player_hp <= 0 || state.enemies.empty()) {
		return false;
	}
	for (const EnemyState &enemy : state.enemies) {
		if (enemy.hp > 0) {
			return false;
		}
	}
	return true;
}

bool fight_lost(const RulesState &state) {
	return state.player_hp <= 0;
}

RulesState make_run_fight(const RunSession &run, const CardCatalog &catalog) {
	if (run.fight_index < 0 || run.fight_index >= static_cast<int>(run.encounters.size())) {
		return make_state(run.run_seed, catalog);
	}
	return make_encounter(fight_seed(run.run_seed, run.fight_index), catalog,
			run.encounters[static_cast<std::size_t>(run.fight_index)]);
}

NextFightResult next_fight(const RunSession &run, const RulesState &current,
		const CardCatalog &catalog) {
	NextFightResult out;
	out.run = run;
	if (run.finished) {
		out.error = "run is already finished";
		return out;
	}
	if (!fight_won(current)) {
		out.error = "next_fight requires a won fight";
		return out;
	}
	if (run.fight_index + 1 >= run.fight_count()) {
		out.error = "no further fights in this run";
		return out;
	}
	if (run.fight_index + 1 >= static_cast<int>(run.encounters.size())) {
		out.error = "encounter list is shorter than the run";
		return out;
	}
	out.run.fight_index += 1;
	out.state = make_run_fight(out.run, catalog);
	out.state.player_hp = current.player_hp;
	out.state.player_hp_max = std::max(out.state.player_hp_max, current.player_hp);
	out.ok = true;
	return out;
}

namespace {

std::string read_file_contents(const std::filesystem::path &path, std::string &error) {
	std::ifstream in(path, std::ios::binary);
	if (!in) {
		error = "cannot open " + path.string();
		return {};
	}
	std::ostringstream buffer;
	buffer << in.rdbuf();
	return buffer.str();
}

std::filesystem::path find_encounter_path(const std::filesystem::path &run_file_path, const std::string &rel) {
	std::filesystem::path p(rel);
	if (std::filesystem::is_regular_file(p)) {
		return p;
	}
	if (std::filesystem::is_regular_file(run_file_path.parent_path() / rel)) {
		return run_file_path.parent_path() / rel;
	}
	if (std::filesystem::is_regular_file(run_file_path.parent_path().parent_path() / rel)) {
		return run_file_path.parent_path().parent_path() / rel;
	}
	if (std::filesystem::is_regular_file(run_file_path.parent_path().parent_path().parent_path() / rel)) {
		return run_file_path.parent_path().parent_path().parent_path() / rel;
	}
	if (std::filesystem::is_regular_file(std::filesystem::path("game") / rel)) {
		return std::filesystem::path("game") / rel;
	}
	return run_file_path.parent_path() / rel;
}

} // namespace

RunSession load_run_file(const std::filesystem::path &path, std::string &error) {
	std::string read_err;
	const std::string text = read_file_contents(path, read_err);
	if (text.empty()) {
		error = "cannot read run file: " + read_err;
		return {};
	}
	const RunLoadResult parsed = load_run_json(text);
	if (!parsed.ok) {
		error = parsed.error;
		return {};
	}
	RunSession session;
	session.def = parsed.def;
	for (const std::string &rel : parsed.def.encounter_paths) {
		const std::filesystem::path enc_path = find_encounter_path(path, rel);
		std::string enc_read_err;
		const std::string enc_text = read_file_contents(enc_path, enc_read_err);
		if (enc_text.empty()) {
			error = "cannot read encounter file " + enc_path.string() + ": " + enc_read_err;
			return {};
		}
		const EncounterLoadResult loaded = load_encounter(enc_text);
		if (!loaded.ok) {
			error = enc_path.filename().string() + ": " + loaded.error;
			return {};
		}
		session.encounters.push_back(std::move(loaded.encounter));
	}
	return session;
}

} // namespace rp
