#pragma once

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

} // namespace rp
