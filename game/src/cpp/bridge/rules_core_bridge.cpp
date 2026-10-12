#include "bridge/rules_core_bridge.hpp"

#include "rules_core/rules_state.hpp"

#include <godot_cpp/core/class_db.hpp>

#include <cstring>
#include <cstdint>

namespace godot {
namespace {

std::uint64_t bits_from_variant(const Variant &value) {
	const std::int64_t bits = value;
	std::uint64_t out = 0;
	static_assert(sizeof(bits) == sizeof(out), "int64 and uint64 must match");
	std::memcpy(&out, &bits, sizeof(out));
	return out;
}

std::int64_t bits_to_int64(std::uint64_t value) {
	std::int64_t out = 0;
	std::memcpy(&out, &value, sizeof(out));
	return out;
}

} // namespace

void RulesCore::_bind_methods() {
	ClassDB::bind_method(D_METHOD("version"), &RulesCore::version);
	ClassDB::bind_method(D_METHOD("step", "state", "action"), &RulesCore::step);
}

String RulesCore::version() const {
	return String(rp::kVersion.data());
}

Dictionary RulesCore::step(const Dictionary &state, const Dictionary &action) const {
	rp::RulesState rules_state;
	rules_state.turn = static_cast<int>(static_cast<std::int64_t>(state.get("turn", 0)));
	rules_state.combat_rng = bits_from_variant(state.get("combat_rng", 0));
	rules_state.reward_rng = bits_from_variant(state.get("reward_rng", 0));

	rp::Action rules_action;
	const String kind = action.get("kind", "none");
	if (kind == String("end_turn")) {
		rules_action.kind = rp::ActionKind::EndTurn;
	} else if (kind == String("start_turn")) {
		rules_action.kind = rp::ActionKind::StartTurn;
	} else if (kind == String("play_card")) {
		rules_action.kind = rp::ActionKind::PlayCard;
		rules_action.hand_index =
				static_cast<int>(static_cast<std::int64_t>(action.get("hand_index", 0)));
		rules_action.target_index =
				static_cast<int>(static_cast<std::int64_t>(action.get("target_index", 0)));
	}

	rp::ReplayLog log;
	log.reserve(32);
	const rp::RulesState next = rp::step(rules_state, rules_action, log);
	Dictionary out;
	out["turn"] = next.turn;
	out["combat_rng"] = bits_to_int64(next.combat_rng);
	out["reward_rng"] = bits_to_int64(next.reward_rng);
	return out;
}

} // namespace godot
