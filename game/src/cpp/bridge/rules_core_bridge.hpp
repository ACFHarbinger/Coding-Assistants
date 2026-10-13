#pragma once

#include "rules_core/encounter.hpp"
#include "rules_core/rules_state.hpp"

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

	/// Builds the start snapshot from an encounter JSON file and `seed`.
	/// Requires a successful `load_catalog` first (the deck comes from it).
	/// Failure returns `{ok: false, error}` and does not change the catalog.
	Dictionary load_encounter(const String &path, int64_t seed) const;

	/// Thin dictionary face of `rp::step`. `state` carries the combat snapshot
	/// (turn, energy, block, piles, enemies, Allure, stance, phase, RNG) and
	/// the returned dictionary echoes that snapshot plus this step's `events`,
	/// `allure_band` (0 Composure / 1 Neutral / 2 Abandon), and `outcome`
	/// (`ongoing` / `win` if every enemy HP is 0 / `loss` if player HP is 0).
	/// An integer outside its documented range returns `{ok: false, error}`
	/// and does not step. Ranges: turn, energy, block, and hp pools are
	/// [0, INT_MAX]; Allure is [0, 10]; RNG counters are any int64 bit pattern;
	/// hand, draw, and discard def indices are [0, catalog size).
	Dictionary step(const Dictionary &state, const Dictionary &action) const;

private:
	rp::CardCatalog catalog_;
	bool catalog_loaded_ = false;
};

} // namespace godot
