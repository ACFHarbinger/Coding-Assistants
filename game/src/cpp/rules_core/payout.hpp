#pragma once

#include "rules_core/hub.hpp"
#include "rules_core/profile.hpp"

#include <cstdint>

namespace rp {

/// One run-end payout (#189): Annex Scrip (profile points) and Exam Seals
/// (profile wins), computed from the replay log only.
struct Payout {
	std::int64_t scrip = 0;
	std::int64_t seals = 0;
};

/// Pure function of the replay outcome (`won` as recorded in the replay log,
/// never a client report) and the payout constants from payouts.json. A won
/// run pays scrip_win Annex Scrip plus seals_win Exam Seals; a lost run pays
/// scrip_win * scrip_loss_pct / 100 Annex Scrip and no seals (owner's Hamlet
/// defaults). All constants are placeholders.
Payout compute_run_payout(bool won, const PayoutConfig &config);

/// Adds the payout to the profile currencies, clamped at INT64_MAX.
void apply_payout(ProfileState &profile, const Payout &payout);

} // namespace rp
