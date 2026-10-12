#pragma once

#include <godot_cpp/classes/object.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/string.hpp>

namespace godot {

/// GDExtension face of the rules-core stub. Player-facing text does not live here.
class RulesCore : public Object {
	GDCLASS(RulesCore, Object)

protected:
	static void _bind_methods();

public:
	/// Non-empty rules-core version string (`rp::kVersion`).
	String version() const;

	/// Thin dictionary face of `rp::step`. `state` carries `turn`, `combat_rng`,
	/// and `reward_rng` (int64 bit patterns). `action["kind"]` is `start_turn`,
	/// `play_card`, or `end_turn`.
	Dictionary step(const Dictionary &state, const Dictionary &action) const;
};

} // namespace godot
