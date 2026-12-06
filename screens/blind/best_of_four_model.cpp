#include "best_of_four_model.hpp"

namespace rp::dashboard::blind {

bool parse_four_sheet(const json_lite::Value& root, FourSheet& out) {
  if (!root.is_object()) return false;
  out = FourSheet{};
  out.sheet_id = root.string_or("sheet_id");
  out.set_id = root.string_or("set_id");
  const auto* order = root.find("order");
  if (out.sheet_id.empty() || out.set_id.empty() || !order || !order->is_array() ||
      order->arr_val.size() != 4) {
    return false;
  }
  for (size_t i = 0; i < 4; ++i) {
    const auto& value = order->arr_val[i];
    if (!value.is_number()) return false;
    out.order[i] = static_cast<int>(value.type == json_lite::Value::Type::Int
                                        ? value.int_val
                                        : static_cast<int64_t>(value.double_val));
    if (out.order[i] != static_cast<int>(i) + 1) return false;
  }
  if (const auto* reasons = root.find("reject_reasons"); reasons && reasons->is_array()) {
    for (const auto& reason : reasons->arr_val) {
      if (reason.is_string()) out.reject_reasons.push_back(reason.str_val);
    }
  }
  return true;
}

json_lite::Value build_four_sheet_payload(const std::string& set_id,
                                          const std::array<FourCandidate, 4>& candidates) {
  std::vector<json_lite::Value> rows;
  for (const auto& candidate : candidates) {
    rows.push_back(json_lite::Value::object({
        {"run", json_lite::Value::string(candidate.run)},
        {"file", json_lite::Value::string(candidate.file)},
        {"recipe", json_lite::Value::string(candidate.recipe)},
        {"seed", json_lite::Value::integer(candidate.seed)},
        {"scores", json_lite::Value::object({
                       {"composite", json_lite::Value::number(candidate.score)},
                   })},
    }));
  }
  return json_lite::Value::object({
      {"set_id", json_lite::Value::string(set_id)},
      {"candidates", json_lite::Value::array(std::move(rows))},
  });
}

json_lite::Value build_four_pick_payload(const std::string& sheet_id,
                                         const std::string& reviewer,
                                         int selected_slot,
                                         const std::string& reject_reason) {
  return json_lite::Value::object({
      {"sheet_id", json_lite::Value::string(sheet_id)},
      {"reviewer", json_lite::Value::string(reviewer)},
      {"selected_slot", json_lite::Value::integer(selected_slot)},
      {"reject_reason", json_lite::Value::string(reject_reason)},
  });
}

}  // namespace rp::dashboard::blind
