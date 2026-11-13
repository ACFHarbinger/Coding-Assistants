#pragma once

#include "rp_sim/sim.hpp"

#include <string>
#include <string_view>

namespace rp {

const char *hook_model_token(HookModel model);

/// `1`, `2`, `3b`, `3a`, `4`, or `5`.
bool parse_hook_model(std::string_view text, HookModel &out);

/// Writes `catalog.hook` for `model`. Empty `params_json` uses that model's
/// default. Model 1 ignores feed fields. A params file cannot turn on a feed
/// the model does not own, except Model 5, which may add a mild flip cost
/// and an Abandon align bonus.
bool apply_hook_params(HookModel model, std::string_view params_json, CardCatalog &catalog,
		std::string &params_id, std::string &error);

} // namespace rp
