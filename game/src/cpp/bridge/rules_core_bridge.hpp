#pragma once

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

	/// Thin dictionary face of `rp::step`. `state` carries the combat snapshot
	/// (turn, energy, block, piles, enemies, Allure, stance, phase, RNG) and
	/// the returned dictionary echoes that snapshot plus this step's `events`.
	/// An integer outside its documented range returns `{ok: false, error}`
	/// and does not step. Ranges: turn, energy, block, and hp pools are
	/// [0, INT_MAX]; Allure is [0, 10]; RNG counters are any int64 bit pattern;
	/// hand, draw, and discard def indices are [0, catalog size).
	Dictionary step(const Dictionary &state, const Dictionary &action) const;

private:
	rp::CardCatalog catalog_;
};

} // namespace godot
