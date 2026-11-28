// Qt-free core for the native dashboard Training screen (#229).
// Ports the data handling of dashboard/src/screens/Training.tsx: the pinned
// plan (GET /training), network plans (GET /training/networks) and the
// one-level dataset browser (GET /browse?path=).
#pragma once

#include <string>
#include <vector>

namespace rp::dashboard::training {

struct TrainingPlan {
  std::string output_name;
  int resolution = 0;
  int epochs = 0;
  int repeats = 0;
  std::string checkpoint_key;
  bool checkpoint_present = false;
  std::string sd_scripts_commit;
  bool trainer_present = false;
  std::string dataset_dir;
  bool dataset_present = false;
  std::string command;
  std::vector<std::string> notes;
};

struct NetworkVariant {
  std::string id;
  std::string module;
  bool available = false;
  int dim = 0;
  int alpha = 0;
  std::string command;
  std::string reason;
  std::string note;
};

struct BrowseResult {
  std::string path;
  std::vector<std::string> directories;
  std::vector<std::string> images;
};

bool parse_training_plan_json(const std::string& body, TrainingPlan& out);
bool parse_networks_json(const std::string& body, std::vector<NetworkVariant>& out);
bool parse_browse_json(const std::string& body, BrowseResult& out);

// "/browse?path=<url-encoded>"; an empty path lists the home directory.
std::string browse_url(const std::string& path);

// Web path join: strip one trailing slash from base, then append "/name".
std::string join_browse_path(const std::string& base, const std::string& name);

}  // namespace rp::dashboard::training
