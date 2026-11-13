#include "rules_io/loaders.hpp"
#include "rules_core/encounter.hpp"
#include "rules_core/json.hpp"

#include <algorithm>
#include <fstream>
#include <sstream>
#include <vector>

namespace rp {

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

bool collect_json_dir(const std::filesystem::path &dir, bool required, std::vector<CatalogText> &out,
		std::string &error) {
	std::vector<std::filesystem::path> names;
	std::error_code ec;
	for (const auto &entry : std::filesystem::directory_iterator(dir, ec)) {
		if (entry.is_regular_file(ec) && entry.path().extension() == ".json") {
			names.push_back(entry.path());
		}
	}
	if (ec) {
		if (!required) {
			return true;
		}
		error = "cannot list " + dir.string();
		return false;
	}
	std::sort(names.begin(), names.end());
	for (const std::filesystem::path &name : names) {
		const std::string text = read_text_file(name, error);
		if (text.empty()) {
			return false;
		}
		out.push_back(CatalogText{name.filename().string(), text});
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

	std::vector<CatalogText> cards;
	if (!collect_json_dir(cards_dir, true, cards, error)) {
		result.error = error;
		return result;
	}

	std::vector<CatalogText> sibling;
	const std::filesystem::path shared_dir = cards_dir.parent_path() / "p_a";
	if (shared_dir != cards_dir && std::filesystem::is_directory(shared_dir)) {
		if (!collect_json_dir(shared_dir, false, sibling, error)) {
			result.error = error;
			return result;
		}
	}

	const std::string deck_json = read_text_file(deck_path, error);
	if (deck_json.empty()) {
		result.error = "deck: " + error;
		return result;
	}
	return assemble_catalog(std::move(cards), std::move(sibling), deck_json);
}

CatalogLoadResult load_hook001_catalog(const std::filesystem::path &cards_dir,
		const std::filesystem::path &deck_path) {
	CatalogLoadResult result;
	std::string error;
	if (!std::filesystem::is_directory(cards_dir)) {
		result.error = "cards path is not a directory: " + cards_dir.string();
		return result;
	}
	const std::string deck_json = read_text_file(deck_path, error);
	if (deck_json.empty()) {
		result.error = "deck: " + error;
		return result;
	}
	const JsonParseResult parsed = parse_json(deck_json);
	if (!parsed.ok) {
		result.error = "deck: " + parsed.error;
		return result;
	}
	const JsonValue *deck = json_field(parsed.value, "deck");
	if (deck == nullptr || deck->type != JsonValue::Type::Array || deck->array.empty()) {
		result.error = "deck: missing deck array";
		return result;
	}

	std::vector<std::string> ids;
	for (const JsonValue &entry : deck->array) {
		if (entry.type != JsonValue::Type::String || entry.string.empty()) {
			result.error = "deck: deck entry must be a card id";
			return result;
		}
		bool seen = false;
		for (const std::string &id : ids) {
			if (id == entry.string) {
				seen = true;
				break;
			}
		}
		if (!seen) {
			ids.push_back(entry.string);
		}
	}

	const std::filesystem::path parent = cards_dir.parent_path();
	std::vector<CatalogText> cards;
	cards.reserve(ids.size());
	for (const std::string &id : ids) {
		const std::filesystem::path candidates[] = {
				cards_dir / (id + ".json"),
				parent / "p_b" / (id + ".json"),
				parent / "p_a" / (id + ".json"),
		};
		bool found = false;
		for (const std::filesystem::path &file : candidates) {
			std::error_code ec;
			if (!std::filesystem::is_regular_file(file, ec)) {
				continue;
			}
			const std::string text = read_text_file(file, error);
			if (text.empty()) {
				result.error = id + ": " + error;
				return result;
			}
			cards.push_back(CatalogText{file.filename().string(), text});
			found = true;
			break;
		}
		if (!found) {
			result.error = "hook001 missing card '" + id + "'";
			return result;
		}
	}
	return assemble_catalog(std::move(cards), {}, deck_json);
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
	// Resolve relative to the selected run, never an unrelated process cwd.
	const bool resource_path = rel.starts_with("res://");
	const std::filesystem::path relative(resource_path ? rel.substr(6) : rel);
	if (relative.is_absolute()) {
		return relative;
	}
	if (!resource_path) {
		for (auto base = run_file_path.parent_path(); !base.empty();) {
			std::error_code ec;
			if (std::filesystem::is_regular_file(base / relative, ec)) {
				return base / relative;
			}
			const auto parent = base.parent_path();
			if (parent == base) break;
			base = parent;
		}
	}
	// Standard project layout is game/data/runs/<run>.json.
	return run_file_path.parent_path().parent_path().parent_path() / relative;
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
