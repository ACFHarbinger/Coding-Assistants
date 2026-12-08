#include "hpo_model.hpp"

#include <cmath>
#include <sstream>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::hpo {
namespace {

using rp::dashboard::json_lite::Value;

double number_or(const Value& obj, const char* key, double fallback, bool* present) {
  const Value* v = obj.find(key);
  if (!v || !v->is_number()) {
    if (present) *present = false;
    return fallback;
  }
  if (present) *present = true;
  return v->type == Value::Type::Int ? static_cast<double>(v->int_val) : v->double_val;
}

std::string params_text(const Value* params) {
  if (!params || !params->is_object()) return "";
  std::ostringstream out;
  bool first = true;
  for (const auto& kv : params->obj_val) {
    if (!first) out << ", ";
    first = false;
    out << kv.first << "=";
    if (kv.second.is_string()) out << kv.second.str_val;
    else if (kv.second.is_int()) out << kv.second.int_val;
    else if (kv.second.type == Value::Type::Double) out << kv.second.double_val;
    else if (kv.second.is_bool()) out << (kv.second.bool_val ? "true" : "false");
    else out << "?";
  }
  return out.str();
}

}  // namespace

bool parse_study_list(const std::string& json, std::vector<StudyRow>& out) {
  Value root;
  if (!json_lite::parse(json, root) || !root.is_object()) return false;
  const Value* studies = root.find("studies");
  if (!studies || !studies->is_array()) return false;
  out.clear();
  for (const Value& row : studies->arr_val) {
    if (!row.is_object()) continue;
    StudyRow item;
    item.name = row.string_or("name");
    item.strategy = row.string_or("strategy");
    item.evaluator = row.string_or("evaluator");
    item.updated_at = row.string_or("updated_at");
    item.error = row.string_or("error");
    item.n_trials = static_cast<int>(row.int_or("n_trials"));
    item.n_failed = static_cast<int>(row.int_or("n_failed"));
    item.pareto_n = static_cast<int>(row.int_or("pareto_n"));
    bool present = false;
    item.best_objective = number_or(row, "best_objective", 0, &present);
    item.has_best = present;
    out.push_back(std::move(item));
  }
  return true;
}

bool parse_study(const std::string& json, StudyDetail& out) {
  Value root;
  if (!json_lite::parse(json, root) || !root.is_object()) return false;
  StudyDetail detail;
  detail.name = root.string_or("name");
  detail.strategy = root.string_or("strategy");
  detail.evaluator = root.string_or("evaluator");
  detail.budget = static_cast<int>(root.int_or("budget"));
  detail.n_trials = static_cast<int>(root.int_or("n_trials"));
  detail.n_failed = static_cast<int>(root.int_or("n_failed"));
  if (const Value* rep = root.find("pareto_representative"); rep && rep->is_number()) {
    detail.representative = static_cast<int>(rep->type == Value::Type::Int ? rep->int_val
                                                                           : std::llround(rep->double_val));
  }
  if (const Value* pareto = root.find("pareto"); pareto && pareto->is_array()) {
    for (const Value& item : pareto->arr_val) {
      if (item.is_number()) {
        detail.pareto.push_back(static_cast<int>(item.type == Value::Type::Int ? item.int_val
                                                                               : std::llround(item.double_val)));
      }
    }
  }
  if (const Value* importance = root.find("importance"); importance && importance->is_array()) {
    for (const Value& row : importance->arr_val) {
      if (!row.is_object()) continue;
      ImportanceRow item;
      item.name = row.string_or("name");
      item.eta2 = number_or(row, "eta2", 0, nullptr);
      item.share = number_or(row, "share", 0, nullptr);
      item.p = number_or(row, "p", 1, nullptr);
      detail.importance.push_back(std::move(item));
    }
  }
  if (const Value* trials = root.find("trials"); trials && trials->is_array()) {
    for (const Value& row : trials->arr_val) {
      if (!row.is_object()) continue;
      TrialRow item;
      item.index = static_cast<int>(row.int_or("index"));
      item.status = row.string_or("status");
      item.params = params_text(row.find("params"));
      item.run_dir = row.string_or("run_dir");
      item.error = row.string_or("error");
      item.on_pareto = row.bool_or("on_pareto");
      item.representative = item.index == detail.representative;
      if (const Value* fidelity = row.find("fidelity"); fidelity && fidelity->is_number()) {
        item.has_fidelity = true;
        item.fidelity = static_cast<int>(fidelity->type == Value::Type::Int ? fidelity->int_val
                                                                            : std::llround(fidelity->double_val));
      }
      bool present = false;
      item.objective = number_or(row, "objective", 0, &present);
      item.has_objective = present;
      if (const Value* values = row.find("values"); values && values->is_array()) {
        for (const Value& v : values->arr_val) {
          if (v.is_number()) item.values.push_back(v.type == Value::Type::Int ? static_cast<double>(v.int_val)
                                                                              : v.double_val);
        }
      }
      detail.trials.push_back(std::move(item));
    }
  }
  out = std::move(detail);
  return true;
}

}  // namespace rp::dashboard::hpo
