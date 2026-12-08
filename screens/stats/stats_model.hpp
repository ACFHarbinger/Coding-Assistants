#pragma once

// Qt-free core for the native Stats screen (#230), ported from
// dashboard/src/screens/Stats.tsx: GET /stats report parsing, win-rate
// formatting, and POST /stats/ingest payload building.

#include <cstdint>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::stats {

struct CardCount {
  std::string id;
  int64_t count = 0;
};

struct BandCount {
  int64_t band = 0;
  int64_t count = 0;
};

struct EncounterRow {
  std::string id;
  int64_t wins = 0;
  int64_t losses = 0;
};

struct BenchmarkRow {
  std::string name;
  double games_per_min = 0.0;
  int64_t lines = 0;
  std::string verdict;
  std::string source;
};

struct StatsReport {
  int64_t events = 0;
  int64_t runs = 0;
  int64_t wins = 0;
  int64_t losses = 0;
  int64_t fights = 0;
  std::optional<double> win_rate;
  std::vector<CardCount> cards;
  std::vector<BandCount> bands;
  std::vector<EncounterRow> encounters;
  int64_t rejected_lines = 0;
  std::string source;
  std::vector<BenchmarkRow> benchmarks;
  std::string disclaimer;
};

// Parses the GET /stats JSON body. Returns false when the body is not an object.
bool parse_stats_report(const json_lite::Value& root, StatsReport& out);

// "83.3%" for 0.833…, "no finished runs" for null.
std::string format_win_rate(const std::optional<double>& rate);

// "42%" for an encounter with wins+losses > 0, "—" otherwise.
std::string format_encounter_rate(int64_t wins, int64_t losses);

// POST /stats/ingest payload: {"text": ...} or {"path": ...}; empty when both blank.
json_lite::Value build_ingest_payload(const std::string& text, const std::string& path);

}  // namespace rp::dashboard::stats
