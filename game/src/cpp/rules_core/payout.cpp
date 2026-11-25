#include "rules_core/payout.hpp"

#include <limits>

namespace rp {

Payout compute_run_payout(bool won, const PayoutConfig &config) {
	Payout payout;
	if (won) {
		payout.scrip = config.scrip_win;
		payout.seals = config.seals_win;
	} else {
		payout.scrip = config.scrip_win * config.scrip_loss_pct / 100;
		payout.seals = 0;
	}
	return payout;
}

void apply_payout(ProfileState &profile, const Payout &payout) {
	const auto add_clamped = [](std::int64_t &field, std::int64_t amount) {
		if (amount <= 0) {
			return;
		}
		if (field > std::numeric_limits<std::int64_t>::max() - amount) {
			field = std::numeric_limits<std::int64_t>::max();
		} else {
			field += amount;
		}
	};
	add_clamped(profile.points, payout.scrip);
	add_clamped(profile.wins, payout.seals);
}

} // namespace rp
