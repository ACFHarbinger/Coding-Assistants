#pragma once

// Qt-free parse of the read-only HPO study API (GET /hpo/studies).

#include <cstdint>
#include <string>
#include <vector>

namespace rp::dashboard::hpo {

struct StudyRow {
  std::string name;
  std::string strategy;
  std::string evaluator;
  std::string updated_at;
  std::string error;
  int n_trials = 0;
  int n_failed = 0;
  int pareto_n = 0;
  double best_objective = 0;
  bool has_best = false;
};

struct TrialRow {
  int index = 0;
  std::string status;
  std::string params;
  std::string run_dir;
  std::string error;
  int fidelity = 0;
  bool has_fidelity = false;
  double objective = 0;
  bool has_objective = false;
  std::vector<double> values;
  bool on_pareto = false;
  bool representative = false;
};

struct ImportanceRow {
  std::string name;
  double eta2 = 0;
  double share = 0;
  double p = 1;
};

struct StudyDetail {
  std::string name;
  std::string strategy;
  std::string evaluator;
  int budget = 0;
  int n_trials = 0;
  int n_failed = 0;
  int representative = -1;
  std::vector<int> pareto;
  std::vector<ImportanceRow> importance;
  std::vector<TrialRow> trials;
};

bool parse_study_list(const std::string& json, std::vector<StudyRow>& out);
bool parse_study(const std::string& json, StudyDetail& out);

}  // namespace rp::dashboard::hpo
