#pragma once

// Qt-free readouts for the Crawl and Search desks (#59): rate budget,
// paid-tier status, filter pass rate, per-character hit counts and preview
// samples. No deny-list text and no real names belong here.

#include <cmath>
#include <cstdio>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::query_desk {

struct SourceStatus {
  std::string rate_line = "Rate budget: unknown";
  std::string paid_line = "Paid tier: unknown";
  std::string paid_notes;
  bool paid_known = false;
  bool paid_enabled = false;
  bool rate_known = false;
};

struct PreviewMetrics {
  std::string pass_line = "Pass rate: —";
  std::string character_line = "Character hits: none";
  std::string samples_line = "Preview samples: none";
  bool pass_known = false;
  double pass_rate = 0;
};

inline std::string format_interval_seconds(double seconds) {
  if (!(seconds > 0.0) || seconds > 86400.0 || !std::isfinite(seconds)) return {};
  const double tenths = std::round(seconds * 10.0) / 10.0;
  char buf[32];
  if (std::abs(tenths - std::round(tenths)) < 1e-9)
    std::snprintf(buf, sizeof(buf), "%.0f", tenths);
  else
    std::snprintf(buf, sizeof(buf), "%.1f", tenths);
  return buf;
}

inline const json_lite::Value* source_block(const json_lite::Value& root, const std::string& source) {
  if (const json_lite::Value* sources = root.find("sources"); sources && sources->is_object()) {
    if (const json_lite::Value* block = sources->find(source); block && block->is_object()) return block;
    return nullptr;
  }
  if (root.is_object() && (root.find("interval_s") || root.find("paid_tier") || root.find("rate")))
    return &root;
  return nullptr;
}

inline std::optional<double> number_at(const json_lite::Value& obj, const char* key) {
  const json_lite::Value* v = obj.find(key);
  if (!v || !v->is_number()) return std::nullopt;
  if (v->type == json_lite::Value::Type::Int) return static_cast<double>(v->int_val);
  return v->double_val;
}

inline SourceStatus source_status(const json_lite::Value& root, const std::string& source) {
  SourceStatus out;
  const json_lite::Value* block = source_block(root, source);
  if (!block) return out;
  if (const auto interval = number_at(*block, "interval_s")) {
    const std::string shown = format_interval_seconds(*interval);
    if (!shown.empty()) {
      out.rate_known = true;
      out.rate_line = "Rate budget: 1 request at a time, at least " + shown + " s apart";
    }
  }
  if (!out.rate_known) {
    const std::string note = block->string_or("rate");
    if (!note.empty()) {
      out.rate_known = true;
      out.rate_line = "Rate budget: " + note;
    }
  }
  if (const json_lite::Value* paid = block->find("paid_tier"); paid && paid->is_bool()) {
    out.paid_known = true;
    out.paid_enabled = paid->bool_val;
    out.paid_line = out.paid_enabled ? "Paid tier: on" : "Paid tier: off";
    out.paid_notes = block->string_or("paid_tier_notes");
  }
  return out;
}

inline SourceStatus source_status_from_json(const std::string& body, const std::string& source) {
  json_lite::Value root;
  if (!json_lite::parse(body, root)) return {};
  return source_status(root, source);
}

inline std::string pass_rate_line(double rate) {
  if (!std::isfinite(rate) || rate < 0.0 || rate > 1.0) return "Pass rate: —";
  const int pct = static_cast<int>(std::lround(rate * 100.0));
  return "Pass rate: " + std::to_string(pct) + "%";
}

struct CharacterHit {
  std::string tag;
  long long count = 0;
};

inline std::vector<CharacterHit> character_hits_from_value(const json_lite::Value& root) {
  std::vector<CharacterHit> out;
  const json_lite::Value* rows = root.find("character_hits");
  if (!rows || !rows->is_array()) return out;
  for (const json_lite::Value& row : rows->arr_val) {
    if (!row.is_object()) continue;
    const std::string tag = row.string_or("tag");
    const auto count = number_at(row, "count");
    if (tag.empty() || !count || *count < 0.0 || *count > 1.0e12) continue;
    out.push_back(CharacterHit{tag, static_cast<long long>(std::llround(*count))});
  }
  return out;
}

// One hit per image that carries the character tag, not one per repeated tag.
inline std::vector<CharacterHit> count_character_hits(
    const std::vector<std::string>& character_tags,
    const std::vector<std::vector<std::string>>& images) {
  std::vector<CharacterHit> out;
  for (const std::string& tag : character_tags) {
    if (tag.empty()) continue;
    long long n = 0;
    for (const std::vector<std::string>& tags : images) {
      for (const std::string& have : tags) {
        if (have == tag) {
          ++n;
          break;
        }
      }
    }
    out.push_back(CharacterHit{tag, n});
  }
  return out;
}

inline std::string format_character_hits(const std::vector<CharacterHit>& hits) {
  if (hits.empty()) return "Character hits: none";
  std::string line = "Character hits: ";
  for (size_t i = 0; i < hits.size(); ++i) {
    if (i) line += ", ";
    line += hits[i].tag;
    line += " ";
    line += std::to_string(hits[i].count);
  }
  return line;
}

struct PreviewSample {
  std::string image_id;
  std::string sha256_prefix;
};

inline std::vector<PreviewSample> preview_samples_from_value(const json_lite::Value& root) {
  std::vector<PreviewSample> out;
  const json_lite::Value* rows = root.find("samples");
  if (!rows || !rows->is_array()) return out;
  for (const json_lite::Value& row : rows->arr_val) {
    if (out.size() >= 8) break;
    if (!row.is_object()) continue;
    PreviewSample sample;
    sample.image_id = row.string_or("image_id");
    sample.sha256_prefix = row.string_or("sha256_prefix");
    if (sample.image_id.empty()) continue;
    out.push_back(std::move(sample));
  }
  return out;
}

inline std::string format_samples(const std::vector<PreviewSample>& samples) {
  if (samples.empty()) return "Preview samples: none";
  std::string line = "Preview samples: ";
  for (size_t i = 0; i < samples.size(); ++i) {
    if (i) line += ", ";
    line += samples[i].image_id;
    if (!samples[i].sha256_prefix.empty()) {
      line += " ";
      line += samples[i].sha256_prefix;
    }
  }
  return line;
}

inline PreviewMetrics preview_metrics_from_value(const json_lite::Value& root) {
  PreviewMetrics out;
  const json_lite::Value* stats = root.find("stats");
  const json_lite::Value& rate_obj = (stats && stats->is_object()) ? *stats : root;
  if (const auto rate = number_at(rate_obj, "filter_pass_rate")) {
    if (std::isfinite(*rate) && *rate >= 0.0 && *rate <= 1.0) {
      out.pass_known = true;
      out.pass_rate = *rate;
      out.pass_line = pass_rate_line(*rate);
    }
  }
  out.character_line = format_character_hits(character_hits_from_value(root));
  out.samples_line = format_samples(preview_samples_from_value(root));
  return out;
}

inline PreviewMetrics preview_metrics_from_json(const std::string& body) {
  json_lite::Value root;
  if (!json_lite::parse(body, root) || !root.is_object()) return {};
  return preview_metrics_from_value(root);
}

struct GraphEdge {
  std::string rel;
  std::string dst_type;
  std::string dst_id;
};

struct GraphNeighbourhood {
  bool ready = false;
  std::string root_id;
  std::vector<GraphEdge> edges;
  std::string line = "Graph neighbourhood: not ready";
};

// ready=false, or a body that does not parse, stays the stub line. An empty
// ready neighbourhood says "none" rather than pretending the index is down.
inline GraphNeighbourhood graph_neighbourhood_from_value(const json_lite::Value& root) {
  GraphNeighbourhood out;
  if (!root.is_object()) return out;
  const json_lite::Value* ready = root.find("ready");
  if (!ready || !ready->is_bool() || !ready->bool_val) return out;
  out.ready = true;
  out.root_id = root.string_or("root_id");
  if (const json_lite::Value* edges = root.find("edges"); edges && edges->is_array()) {
    for (const json_lite::Value& row : edges->arr_val) {
      if (out.edges.size() >= 12) break;
      if (!row.is_object()) continue;
      GraphEdge edge;
      edge.rel = row.string_or("rel");
      edge.dst_type = row.string_or("dst_type");
      edge.dst_id = row.string_or("dst_id");
      if (edge.rel.empty() || edge.dst_id.empty()) continue;
      if (edge.dst_type.empty()) edge.dst_type = "node";
      out.edges.push_back(std::move(edge));
    }
  }
  if (out.edges.empty()) {
    out.line = "Graph neighbourhood: none";
    return out;
  }
  out.line = "Graph neighbourhood: ";
  for (size_t i = 0; i < out.edges.size(); ++i) {
    if (i) out.line += ", ";
    out.line += out.edges[i].rel;
    out.line += " ";
    out.line += out.edges[i].dst_type;
    out.line += ":";
    out.line += out.edges[i].dst_id;
  }
  return out;
}

inline GraphNeighbourhood graph_neighbourhood_from_json(const std::string& body) {
  json_lite::Value root;
  if (!json_lite::parse(body, root)) return {};
  return graph_neighbourhood_from_value(root);
}

}  // namespace rp::dashboard::query_desk
