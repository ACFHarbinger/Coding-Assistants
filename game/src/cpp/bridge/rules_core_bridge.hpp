#pragma once

#include "rules_core/encounter.hpp"
#include "rules_core/rules_state.hpp"
#include "rules_core/run.hpp"

#include <godot_cpp/classes/object.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/string.hpp>

namespace godot {

/// GDExtension face of rules_core. Marshalling only: no rules decisions.
/// `load_catalog` parses the card file once; `step` reuses that catalog.
class RulesCore : public Object {
	GDCLASS(RulesCore, Object)

protected:
	static void _bind_methods();

public:
	/// Non-empty rules-core version string (`rp::kVersion`).
	String version() const;

	/// Reads a catalog JSON file and keeps it for later `step` calls.
	/// A failed load leaves the previous catalog in place.
	bool load_catalog(const String &path);

	/// Builds a catalog from parts and keeps it for later `step` calls.
	/// Every `*.json` file directly inside `cards_dir` is one card definition
	/// (read in sorted name order, so def indices are stable); duplicate ids
	/// fail. `deck_path` is a standalone deck file: the combat numbers
	/// (`draw_per_turn`, `energy_per_turn`, `allure_composure_max`,
	/// `allure_neutral_max`) and the `deck` id array, which becomes the
	/// starting deck. A failed load leaves the previous catalog in place.
	bool load_catalog_dir(const String &cards_dir, const String &deck_path);

	/// Builds the start snapshot from an encounter JSON file and `seed`.
	/// Requires a successful `load_catalog` first (the deck comes from it).
	/// Failure returns `{ok: false, error}` and does not change the catalog.
	Dictionary load_encounter(const String &path, int64_t seed) const;

	/// Loads a run JSON (ordered encounter files) and starts fight 0. Fight 0
	/// uses `seed` as its encounter seed so a one-fight smoke still matches
	/// `load_encounter`. Later fights derive seeds through SplitMix64.
	Dictionary load_run(const String &path, int64_t seed);

	/// `fight_index` (0-based), `fight_count`, `finished`, `won`.
	Dictionary run_state() const;

	/// Starts the next encounter after a win. Rejected mid-fight or after the
	/// last fight. Player HP carries; other combat pools reset.
	Dictionary next_fight();

	/// Thin dictionary face of `rp::step`. `state` carries the combat snapshot
	/// (turn, energy, block, piles, enemies, Allure, stance, phase, RNG) and
	/// the returned dictionary echoes that snapshot plus this step's `events`,
	/// `allure_band` (0 Composure / 1 Neutral / 2 Abandon), and `outcome`
	/// (`ongoing` / `win` if every enemy HP is 0 / `loss` if player HP is 0).
	/// Pile rows (`hand`, `draw_pile`, `discard_pile`) carry `def` (catalog
	/// index), `retain`, and `id` (the card id from the catalog).
	/// An integer outside its documented range returns `{ok: false, error}`
	/// and does not step. Ranges: turn, energy, block, and hp pools are
	/// [0, INT_MAX]; Allure is [0, 10]; RNG counters are any int64 bit pattern;
	/// hand, draw, and discard def indices are [0, catalog size).
	Dictionary step(const Dictionary &state, const Dictionary &action);

	/// Evaluate a hypothetical action without changing the live run.
	Dictionary preview_step(const Dictionary &state, const Dictionary &action);

private:
	Dictionary evaluate_step(const Dictionary &state, const Dictionary &action, bool commit);
	Dictionary attach_run_fields(Dictionary snapshot) const;

	rp::CardCatalog catalog_;
	bool catalog_loaded_ = false;
	bool run_loaded_ = false;
	rp::RunSession run_;
	rp::RulesState fight_;
	bool fight_loaded_ = false;
};

} // namespace godot
