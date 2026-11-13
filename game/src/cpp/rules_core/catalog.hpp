#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace rp {

/// Thematic duelist stances (rules-v0 §7 Q16). Stance A is Composure.
enum class Stance : int {
	Composure = 0,
	Abandon = 1,
};

/// Allure bands (rules-v0 §7 Q12). Edges come from the catalog JSON.
enum class AllureBand : int {
	Composure = 0,
	Neutral = 1,
	Abandon = 2,
};

/// Inclusive Allure meter (rules-v0 §3). Combat snapshots and band edges use this.
inline constexpr int kAllureMin = 0;
inline constexpr int kAllureMax = 10;

enum class EffectType : int {
	Damage,
	Block,
	DrawCards,
	GainEnergy,
	Allure,
	FlipStance,
	StatusDamageMod,
	StatusTick,
	/// Restore player HP, capped at the encounter's starting HP (rules-v0 §8).
	Heal,
	/// Discard the last n cards in hand (rules-v0 §8). The paper rule lets the
	/// player choose; the prototype does not.
	Discard,
	/// Remove the card that owns this effect from the fight (rules-v0 §8).
	Exhaust,
	/// Add n to the next Damage effect this turn, then spend it (rules-v0 §8).
	FocusNextAttack,
	/// Reduce one enemy's block (rules-v0 §8).
	RemoveBlock,
	/// Add n energy on the next turn start, after the usual reset (rules-v0 §8).
	GainEnergyNextTurn,
};

enum class TargetMode : int {
	Self,
	SingleEnemy,
	AllEnemies,
	RandomEnemy,
	FrontEnemy,
};

enum class Trigger : int {
	OnPlay,
	OnTurnStart,
	OnTurnEnd,
	OnThresholdCrossed,
};

/// Amount as a flat integer plus optional state scaling (rules-v0 §7 Q7).
struct AmountExpr {
	int base = 0;
	int allure_scale = 0;
	int stance_abandon_bonus = 0;
};

/// Simple checks and AND/OR combinations (rules-v0 §7 Q8).
struct Condition {
	bool use_or = false;
	bool has_stance = false;
	Stance stance = Stance::Composure;
	bool has_allure_min = false;
	int allure_min = 0;
	bool has_allure_max = false;
	int allure_max = 10;
	bool has_band = false;
	AllureBand band = AllureBand::Composure;
	/// Fight already reached Allure 10 (rules-v0 §8).
	bool has_climax_fired = false;
	bool climax_fired = false;
	/// Player HP did not fall during the previous enemy phase (rules-v0 §8).
	bool has_no_hit_last_enemy_phase = false;
	bool no_hit_last_enemy_phase = false;
	std::vector<Condition> children;
};

struct Effect {
	EffectType type = EffectType::Damage;
	TargetMode target = TargetMode::Self;
	Trigger trigger = Trigger::OnPlay;
	AmountExpr amount;
	Condition condition;
	bool has_condition = false;
	/// `status_damage_mod` only. 0 keeps the flat permanent modifier.
	/// Above 0, `amount` is a percent (Weak is -25) for this many of that
	/// actor's turns (rules-v0 §8).
	int turns = 0;
	/// FlipStance only: when set, flips explicitly to this stance.
	bool has_target_stance = false;
	Stance target_stance = Stance::Composure;
};

/// Extra hand slots reserved beyond the per-turn draw. A loaded `draw_per_turn`
/// must stay in [0, INT_MAX - kHandReserveSlack] so the reserve sum fits in int.
inline constexpr int kHandReserveSlack = 8;

/// HOOK-001 experiment ratios. Defaults are identity: `step` is unchanged
/// until a sim flag turns a field on. Not a card number and not design canon.
struct HookRatio {
	int num = 1;
	int den = 1;
};

/// How a Model 2 rational is turned into an integer Allure delta.
enum class HookRound : int {
	/// Truncate toward 0. `+1 * 1/2` is 0, `-1 * 3/2` is -1.
	TowardZero = 0,
	/// Nearest integer, halves away from 0. `+1 * 3/4` is +1, `-1 * 3/2` is -2.
	NearestAway = 1,
};

/// Feed rules for the HOOK-001 sim. Every field off is the legacy P-A/P-B path.
struct HookRules {
	bool scale_allure = false;
	HookRound rounding = HookRound::TowardZero;
	HookRatio composure_gain{};
	HookRatio composure_loss{};
	HookRatio abandon_gain{};
	HookRatio abandon_loss{};
	/// Model 3b. Added to Damage and Block on a two-faced card when the
	/// active stance matches the current Allure band. 0 is off.
	int match_bonus = 0;
	/// Model 3a. Two-faced cards are illegal when the active face is off-band.
	/// Neutral leaves both faces legal. No match bonus.
	bool lock_faces = false;
	/// Model 5. Raw Allure added after the stance ratio, on a positive change
	/// that is still positive, and only in Abandon (the band that owns Climax).
	/// 0 is off. Composure and losses do not receive it.
	int align_bonus = 0;
	/// Model 4. Allure spent on an actual stance change, clamped at 0. 0 is off.
	/// The cost is raw: Model 2 does not scale it.
	int flip_cost = 0;
	/// The first successful flip each player turn is free. Later flips pay
	/// `flip_cost`. Cleared on StartTurn.
	bool first_flip_free = false;
};

/// Model 2: scale `delta` by the stance table. Identity when scaling is off.
inline int scale_hook_delta(int delta, const HookRules &hook, Stance stance) {
	if (!hook.scale_allure || delta == 0) {
		return delta;
	}
	const HookRatio ratio = delta > 0
			? (stance == Stance::Abandon ? hook.abandon_gain : hook.composure_gain)
			: (stance == Stance::Abandon ? hook.abandon_loss : hook.composure_loss);
	if (ratio.den <= 0) {
		return delta;
	}
	const std::int64_t prod = static_cast<std::int64_t>(delta) * static_cast<std::int64_t>(ratio.num);
	int scaled = 0;
	if (hook.rounding == HookRound::TowardZero) {
		scaled = static_cast<int>(prod / static_cast<std::int64_t>(ratio.den));
	} else {
		const std::int64_t sign = prod < 0 ? -1 : 1;
		const std::int64_t abs_prod = prod < 0 ? -prod : prod;
		const std::int64_t den = static_cast<std::int64_t>(ratio.den);
		const std::int64_t quot = abs_prod / den;
		const std::int64_t rem = abs_prod % den;
		const std::int64_t mag = quot + (rem * 2 >= den ? 1 : 0);
		scaled = static_cast<int>(sign * mag);
	}
	// The bonus rides a gain that survived the ratio. A composure +1 that
	// rounds to 0 does not become a gain.
	if (delta > 0 && stance == Stance::Abandon && hook.align_bonus > 0 && scaled > 0) {
		const std::int64_t sum = static_cast<std::int64_t>(scaled) + static_cast<std::int64_t>(hook.align_bonus);
		scaled = sum > 1000 ? 1000 : static_cast<int>(sum);
	}
	return scaled;
}

/// One face definition of a two-faced card (rules-v0 §7 Q18).
struct CardFaceDef {
	std::string name;
	int cost = 0;
	bool has_cost = false;
	bool retain = false;
	std::string text;
	std::vector<Effect> effects;
};

/// One card definition parsed from JSON. Player-facing names live in i18n, not here.
struct CardDef {
	std::string id;
	/// Energy price. Loaded catalogs accept [0, INT_MAX]. INT_MIN is rejected:
	/// negating it is undefined, and step subtracts the cost in a wider type.
	int cost = 0;
	bool retain = false;
	std::vector<Effect> effects;
	bool has_faces = false;
	CardFaceDef composure_face;
	CardFaceDef abandon_face;
};

inline int effective_card_cost(const CardDef &card, Stance stance) {
	if (card.has_faces) {
		const CardFaceDef &face = (stance == Stance::Abandon) ? card.abandon_face : card.composure_face;
		if (face.has_cost) {
			return face.cost;
		}
	}
	return card.cost;
}

/// Cards and combat numbers loaded once at startup. Parse never runs inside `step`.
struct CardCatalog {
	/// Cards drawn at turn start (rules-v0 §7 Q1). Loaded range is
	/// [0, INT_MAX - kHandReserveSlack].
	int draw_per_turn = 0;
	/// Energy granted at turn start. Loaded range is [0, INT_MAX], the same
	/// ceiling as the energy pool. Resets each turn until a Q2 banking item exists.
	int energy_per_turn = 0;
	/// Band edges on the 0..10 meter. Composure is [0, composure_max], Neutral is
	/// [composure_max + 1, neutral_max], Abandon is [neutral_max + 1, 10].
	/// Loaded values must satisfy 0 <= composure_max < neutral_max < 10.
	int allure_composure_max = 3;
	int allure_neutral_max = 6;
	int composure_damage_bonus = 0;
	int composure_block_bonus = 0;
	int abandon_damage_bonus = 0;
	int abandon_block_bonus = 0;
	/// HOOK-001 sim flags. Default-off. Copied with the catalog into each fight.
	HookRules hook;
	std::vector<CardDef> cards;
	std::vector<int> starting_deck;
};

struct CatalogLoadResult {
	bool ok = false;
	std::string error;
	CardCatalog catalog;
};

struct CardLoadResult {
	bool ok = false;
	std::string error;
	CardDef card;
};

/// One card file for `assemble_catalog`. `name` is the basename (`strike.json`);
/// it is used for sort order and error text. No I/O.
struct CatalogText {
	std::string name;
	std::string json;
};

/// Parses a card catalog from JSON text. Unknown effect types fail with an error.
CatalogLoadResult load_catalog(std::string_view json);

/// Builds a catalog from in-memory card JSON (sorted by `name`), optional sibling
/// shared primitives (sorted by `name`, duplicates and parse failures skipped),
/// then the standalone deck JSON. No filesystem access.
CatalogLoadResult assemble_catalog(std::vector<CatalogText> cards,
		std::vector<CatalogText> sibling_primitives, std::string_view deck_json);

/// Parses one card definition from a single-card JSON file (id/cost/retain/effects).
CardLoadResult load_card(std::string_view json);

/// Applies a standalone deck file to a catalog that already holds its cards.
/// The file is an object with a `deck` id array (required, ids must exist) and
/// the combat numbers `draw_per_turn`, `energy_per_turn`, `allure_composure_max`,
/// `allure_neutral_max` (all required on this path; the prototype decks carry
/// their own numbers). Returns false with `error` on failure; `catalog` may be
/// partially mutated on failure, so callers discard it.
bool apply_deck_json(std::string_view json, CardCatalog &catalog, std::string &error);

int find_card_index(const CardCatalog &catalog, std::string_view id);

AllureBand allure_band(const CardCatalog &catalog, int allure);

/// True when `stance` is the face that Model 3b pays a match bonus for.
/// Neutral matches neither stance.
inline bool hook_on_band(const CardCatalog &catalog, int allure, Stance stance) {
	const AllureBand band = allure_band(catalog, allure);
	if (band == AllureBand::Composure) {
		return stance == Stance::Composure;
	}
	if (band == AllureBand::Abandon) {
		return stance == Stance::Abandon;
	}
	return false;
}

/// Model 3b bonus for this effect, or 0. Single-face cards never match.
inline int hook_match_bonus(const CardCatalog &catalog, int allure, Stance stance, bool has_faces) {
	if (!has_faces || catalog.hook.match_bonus <= 0) {
		return 0;
	}
	if (!hook_on_band(catalog, allure, stance)) {
		return 0;
	}
	return catalog.hook.match_bonus;
}

/// Model 3a: the active face is off-band, so the play is illegal.
/// Neutral and single-face cards stay legal.
inline bool hook_face_locked(const CardCatalog &catalog, int allure, Stance stance, bool has_faces) {
	if (!catalog.hook.lock_faces || !has_faces) {
		return false;
	}
	const AllureBand band = allure_band(catalog, allure);
	if (band == AllureBand::Neutral) {
		return false;
	}
	if (band == AllureBand::Composure) {
		return stance != Stance::Composure;
	}
	return stance != Stance::Abandon;
}

} // namespace rp
