// Qt-free core for the native dashboard Training screen (#229).
#include "training_model.hpp"

#include "../extract/options/json_util.hpp"

namespace rp::dashboard::training {

using rp::dashboard::extract::JsonValue;
using rp::dashboard::extract::json_parse;
using rp::dashboard::extract::url_encode;

bool parse_training_plan_json(const std::string& body, TrainingPlan& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  TrainingPlan plan;
  plan.output_name = root.find("output_name") ? root.find("output_name")->as_string() : "";
  plan.resolution = static_cast<int>(root.find("resolution") ? root.find("resolution")->as_int() : 0);
  plan.epochs = static_cast<int>(root.find("epochs") ? root.find("epochs")->as_int() : 0);
  plan.repeats = static_cast<int>(root.find("repeats") ? root.find("repeats")->as_int() : 0);
  plan.checkpoint_key = root.find("checkpoint_key") ? root.find("checkpoint_key")->as_string() : "";
  plan.checkpoint_present = root.find("checkpoint_present") && root.find("checkpoint_present")->as_bool();
  plan.sd_scripts_commit =
      root.find("sd_scripts_commit") ? root.find("sd_scripts_commit")->as_string() : "";
  plan.trainer_present = root.find("trainer_present") && root.find("trainer_present")->as_bool();
  plan.dataset_dir = root.find("dataset_dir") ? root.find("dataset_dir")->as_string() : "";
  plan.dataset_present = root.find("dataset_present") && root.find("dataset_present")->as_bool();
  plan.command = root.find("command") ? root.find("command")->as_string() : "";
  if (const JsonValue* notes = root.find("notes"); notes != nullptr && notes->is_array()) {
    for (const JsonValue& note : *notes->as_array()) {
      if (note.is_string()) plan.notes.push_back(note.as_string());
    }
  }
  out = std::move(plan);
  return true;
}

bool parse_networks_json(const std::string& body, std::vector<NetworkVariant>& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  const JsonValue* variants = root.find("variants");
  if (variants == nullptr || !variants->is_array()) return false;
  std::vector<NetworkVariant> parsed;
  for (const JsonValue& entry : *variants->as_array()) {
    if (!entry.is_object()) continue;
    NetworkVariant variant;
    variant.id = entry.find("id") ? entry.find("id")->as_string() : "";
    variant.module = entry.find("module") ? entry.find("module")->as_string() : "";
    variant.available = entry.find("available") && entry.find("available")->as_bool();
    variant.dim = static_cast<int>(entry.find("dim") ? entry.find("dim")->as_int() : 0);
    variant.alpha = static_cast<int>(entry.find("alpha") ? entry.find("alpha")->as_int() : 0);
    variant.command = entry.find("command") ? entry.find("command")->as_string() : "";
    variant.reason = entry.find("reason") ? entry.find("reason")->as_string() : "";
    variant.note = entry.find("note") ? entry.find("note")->as_string() : "";
    parsed.push_back(std::move(variant));
  }
  out = std::move(parsed);
  return true;
}

bool parse_browse_json(const std::string& body, BrowseResult& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  BrowseResult result;
  result.path = root.find("path") ? root.find("path")->as_string() : "";
  if (const JsonValue* dirs = root.find("directories"); dirs != nullptr && dirs->is_array()) {
    for (const JsonValue& dir : *dirs->as_array()) {
      if (dir.is_string()) result.directories.push_back(dir.as_string());
    }
  }
  if (const JsonValue* images = root.find("images"); images != nullptr && images->is_array()) {
    for (const JsonValue& image : *images->as_array()) {
      if (image.is_string()) result.images.push_back(image.as_string());
    }
  }
  out = std::move(result);
  return true;
}

std::string browse_url(const std::string& path) {
  return std::string("/browse?path=") + url_encode(path);
}

std::string join_browse_path(const std::string& base, const std::string& name) {
  std::string clean = base;
  while (!clean.empty() && clean.back() == '/') clean.pop_back();
  return clean + "/" + name;
}

}  // namespace rp::dashboard::training
