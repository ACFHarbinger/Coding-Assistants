#pragma once

#include "rules_core/encounter.hpp"
#include "rules_core/hub.hpp"
#include "rules_core/profile.hpp"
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

	/// Attaches a frozen `rp-profile@1` snapshot plus the hub content directory
	/// (#184). Parses both, stores them, and returns
	/// `{ok, ceiling_pct, raw_power_pct, power_bonus_pct, ascension_id,
	///   ascension_wins, difficulty_step, enemy_stat_pct, snapshot_hash,
	///   profile_json}` — the capped starting-loadout bonus, the wins-keyed
	/// ascension entry and the snapshot hash for the replay header. On failure
	/// returns `{ok: false, error}` and changes nothing. All numbers are
	/// placeholders from the hub files.
	Dictionary apply_profile(const String &profile_json, const String &hub_dir);

	/// The `rp-replay-header@1` line (no trailing newline) for `seed`, pinning
	/// the loaded content version, the attached profile snapshot hash and the
	/// canonical profile JSON. Uses the empty profile when none was attached.
	String replay_header(int64_t seed) const;

	/// #189: the run-end payout derived from the replay log (`run_`, never a
	/// client report) plus payouts.json. `{ok, finished, won, scrip, seals}`;
	/// `scrip`/`seals` are zero until the run is finished. Fails when no run
	/// is loaded or no payouts.json was attached via apply_profile.
	Dictionary run_payout() const;

	/// #189: pure function of the replay (the live run's finished/won) plus the
	/// frozen profile snapshot `profile_json` plus payouts.json: computes the
	/// run-end payout and applies it to the profile currencies. Returns
	/// `{ok, finished, won, scrip, seals, profile_json}` with the updated
	/// canonical profile JSON; `{ok: false, error}` when the run is not
	/// finished, no run is loaded, or payouts.json was not attached.
	Dictionary apply_run_payout(const String &profile_json) const;

	/// #194: the Annex Command Table ascension dial. `wins` is the chosen
	/// ladder threshold (a ladder entry's `wins`); clamped to the highest level
	/// unlocked by the attached profile's career wins, `wins < 0` = highest
	/// unlocked. Returns `{ok, wins, ascension_id, difficulty_step,
	/// enemy_stat_pct}`; `{ok: false, error}` when no profile+hub is attached.
	Dictionary set_ascension_wins(int64_t wins);

private:
	Dictionary evaluate_step(const Dictionary &state, const Dictionary &action, bool commit);
	Dictionary attach_run_fields(Dictionary snapshot) const;
	void apply_hub_to_encounter(rp::EncounterDef &encounter) const;
	void append_content(const std::string &name, const std::string &bytes) const;
	std::string content_version_hex() const;

	rp::CardCatalog catalog_;
	bool catalog_loaded_ = false;
	bool run_loaded_ = false;
	rp::RunSession run_;
	rp::RulesState fight_;
	bool fight_loaded_ = false;
	/// #184: attached profile + hub content; empty/off by default so smokes
	/// that never call apply_profile behave exactly as before.
	bool has_profile_ = false;
	rp::ProfileState profile_;
	bool has_hub_ = false;
	rp::CappedPowerConfig capped_power_;
	rp::AscensionConfig ascension_;
	/// #189: optional payouts.json from the hub dir attached with the profile.
	bool has_payouts_ = false;
	rp::PayoutConfig payouts_;
	/// #194: Command Table dial choice in wins; -1 = highest unlocked by the
	/// attached profile. Reset on every apply_profile.
	std::int64_t ascension_wins_override_ = -1;
	/// Bytes of every content file read so far (cards, deck, hub, run,
	/// encounters); hashed into the replay header's content_version.
	mutable std::string content_material_;
};

} // namespace godot
