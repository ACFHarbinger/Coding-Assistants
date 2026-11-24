#pragma once

#include "rp_sim/sim.hpp"

#include <filesystem>
#include <iosfwd>

namespace rp {

/// Balance report over the rp-profile@1 presets (#181): one JSON line per
/// preset with the applied capped-power bonus, the wins-keyed ascension entry
/// and the sim outcome counts for that snapshot. All numbers are placeholders
/// (`"placeholder": true` on every row). `base` carries seed/games/policy/
/// catalog/encounter or run plus the loaded hub config; `profiles_dir` is
/// scanned for *.json presets in sorted order.
int run_balance_report(const SimConfig &base, const std::filesystem::path &profiles_dir,
		std::ostream &out, std::ostream &err);

} // namespace rp
