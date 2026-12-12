#include "screens/hpo/hpo_model.hpp"

#include <cstdlib>
#include <iostream>
#include <string>

using namespace rp::dashboard::hpo;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main() {
  std::vector<StudyRow> rows;
  const std::string list = R"json({
    "studies": [
      {"name": "demo", "strategy": "nsga2", "evaluator": "benchmark",
       "updated_at": "2026-12-02T00:00:00Z", "n_trials": 2, "n_failed": 1,
       "best_objective": 0.8, "pareto_n": 1}
    ]
  })json";
  expect(parse_study_list(list, rows) && rows.size() == 1 && rows[0].name == "demo" && rows[0].has_best &&
             rows[0].best_objective == 0.8 && rows[0].pareto_n == 1,
         "parse study list");

  const std::string detail = R"json({
    "name": "demo", "strategy": "nsga2", "evaluator": "benchmark", "budget": 4,
    "n_trials": 2, "n_failed": 1, "pareto": [0], "pareto_representative": 0,
    "importance": [{"name": "cfg", "eta2": 0.4, "share": 1.0, "p": 0.02}],
    "trials": [
      {"index": 0, "status": "ok", "objective": 0.8, "fidelity": 0,
       "values": [0.8, 0.2], "params": {"cfg": 3.5}, "on_pareto": true, "run_dir": "/tmp/demo"},
      {"index": 1, "status": "error", "objective": null, "params": {}, "on_pareto": false}
    ]
  })json";
  StudyDetail study;
  expect(parse_study(detail, study), "parse study");
  expect(study.pareto.size() == 1 && study.representative == 0, "pareto");
  expect(study.importance.size() == 1 && study.importance[0].name == "cfg" && study.importance[0].eta2 == 0.4,
         "importance");
  expect(study.trials.size() == 2 && study.trials[0].on_pareto && study.trials[0].representative &&
             study.trials[0].values.size() == 2 && study.trials[0].params == "cfg=3.5" &&
             !study.trials[1].has_objective,
         "trials");
  expect(!parse_study_list("{", rows), "reject broken json");
  return 0;
}
