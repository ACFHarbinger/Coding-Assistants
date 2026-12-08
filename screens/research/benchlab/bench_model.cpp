#include "bench_model.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <set>
#include <locale>
#include <sstream>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::research::bench {

namespace jl = rp::dashboard::json_lite;

namespace {

bool fail(std::string* error, const std::string& msg) {
  if (error) *error = msg;
  return false;
}

ScoreMap parse_scores(const jl::Value* v) {
  ScoreMap out;
  if (!v || !v->is_object()) return out;
  for (const auto& [key, metrics] : v->obj_val) {
    if (!metrics.is_object()) continue;
    for (const auto& [metric, value] : metrics.obj_val) {
      if (value.is_number()) out[key][metric] = value.double_val;
    }
  }
  return out;
}

std::string seed_text(const std::optional<int64_t>& seed) {
  return seed ? "s" + std::to_string(*seed) : std::string("s?");
}

std::string json_string(std::string_view s) {
  std::ostringstream os;
  jl::write_escaped_string(os, s);
  return os.str();
}

std::string fmt_double(double v) {  // locale-independent, see bench_annotate_model.cpp
  std::ostringstream os;
  os.imbue(std::locale::classic());
  os.precision(6);
  os << v;
  return os.str();
}

}  // namespace

bool parse_compare(std::string_view json, BenchCompare& out, std::string* error) {
  jl::Value root;
  if (!jl::parse(json, root) || !root.is_object()) return fail(error, "compare: not a JSON object");
  out = BenchCompare{};
  out.name = root.string_or("name");
  out.kind = root.string_or("kind", "style_lab");
  out.base = root.string_or("base");
  out.ref_split = root.string_or("ref_split");
  out.tier = root.string_or("tier");
  out.has_sheet = root.bool_or("has_sheet");
  out.scores = parse_scores(root.find("scores"));
  if (const auto* seeds = root.find("seeds"); seeds && seeds->is_array()) {
    for (const auto& s : seeds->arr_val) {
      if (s.is_int()) out.seeds.push_back(s.int_val);
    }
  }
  const auto* shots = root.find("shots");
  if (!shots || !shots->is_array()) return fail(error, "compare: missing shots");
  for (const auto& s : shots->arr_val) {
    if (!s.is_object()) continue;
    BenchShot shot;
    shot.shot = s.string_or("shot");
    shot.og = s.string_or("og");
    shot.og_annotations = static_cast<int>(s.int_or("og_annotations"));
    if (const auto* vars = s.find("variants"); vars && vars->is_array()) {
      for (const auto& v : vars->arr_val) {
        if (!v.is_object()) continue;
        BenchVariant var;
        var.seed = v.opt_int("seed");
        var.file = v.string_or("file");
        var.exists = v.bool_or("exists");
        var.scores = parse_scores(v.find("scores"));
        var.annotations = static_cast<int>(v.int_or("annotations"));
        shot.variants.push_back(std::move(var));
      }
    }
    out.shots.push_back(std::move(shot));
  }
  if (out.name.empty()) return fail(error, "compare: missing name");
  return true;
}

std::vector<std::vector<Tile>> grid_rows(const BenchCompare& run) {
  std::vector<std::vector<Tile>> rows;
  for (const auto& shot : run.shots) {
    std::vector<Tile> row;
    Tile og;
    og.kind = Tile::Kind::Og;
    og.shot = shot.shot;
    og.available = !shot.og.empty();
    og.label = "OG " + shot.shot + (og.available ? "" : " (no OG frame)");
    row.push_back(og);
    for (const auto& v : shot.variants) {
      Tile t;
      t.shot = shot.shot;
      t.seed = v.seed;
      t.file = v.file;
      t.available = v.exists && !v.file.empty();
      t.label = shot.shot + " " + seed_text(v.seed) + (t.available ? "" : " (missing)");
      row.push_back(std::move(t));
    }
    rows.push_back(std::move(row));
  }
  return rows;
}

std::string ABPair::label() const { return shot + " " + seed_text(seed); }

std::vector<ABPair> ab_pairs(const BenchCompare& a, const BenchCompare& b) {
  std::vector<ABPair> out;
  auto key = [](const std::string& shot, const std::optional<int64_t>& seed) {
    return shot + "#" + (seed ? std::to_string(*seed) : std::string("?"));
  };
  std::map<std::string, size_t> index;
  for (const auto& shot : a.shots) {
    for (const auto& v : shot.variants) {
      ABPair p;
      p.shot = shot.shot;
      p.seed = v.seed;
      p.a_file = v.file;
      p.a_exists = v.exists;
      p.a_has_og = !shot.og.empty();
      p.og = shot.og;
      index[key(p.shot, p.seed)] = out.size();
      out.push_back(std::move(p));
    }
  }
  for (const auto& shot : b.shots) {
    for (const auto& v : shot.variants) {
      const auto it = index.find(key(shot.shot, v.seed));
      if (it != index.end()) {
        auto& p = out[it->second];
        p.b_file = v.file;
        p.b_exists = v.exists;
        if (p.og.empty()) p.og = shot.og;
        continue;
      }
      ABPair p;
      p.shot = shot.shot;
      p.seed = v.seed;
      p.b_file = v.file;
      p.b_exists = v.exists;
      p.og = shot.og;
      index[key(p.shot, p.seed)] = out.size();
      out.push_back(std::move(p));
    }
  }
  return out;
}

std::string url_encode(std::string_view s) {
  static const char* hex = "0123456789ABCDEF";
  std::string out;
  for (unsigned char c : s) {
    if (std::isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') {
      out.push_back(static_cast<char>(c));
    } else {
      out.push_back('%');
      out.push_back(hex[c >> 4]);
      out.push_back(hex[c & 15]);
    }
  }
  return out;
}

std::string compare_route(const std::string& run) { return "/research/bench/runs/" + url_encode(run); }

std::string gen_image_route(const std::string& run, const std::string& file) {
  return compare_route(run) + "/image?kind=gen&file=" + url_encode(file);
}

std::string og_image_route(const std::string& run, const std::string& shot) {
  return compare_route(run) + "/image?kind=og&shot=" + url_encode(shot);
}

std::string sheet_route(const std::string& run) { return compare_route(run) + "/image?kind=sheet"; }

std::optional<double> headline_composite(const ScoreMap& scores, std::string* key) {
  for (const char* preferred : {"dev_t1", "dev_t2", "eval_t1"}) {
    const auto it = scores.find(preferred);
    if (it != scores.end()) {
      const auto m = it->second.find("composite_score");
      if (m != it->second.end()) {
        if (key) *key = preferred;
        return m->second;
      }
    }
  }
  for (const auto& [k, metrics] : scores) {
    const auto m = metrics.find("composite_score");
    if (m != metrics.end()) {
      if (key) *key = k;
      return m->second;
    }
  }
  return std::nullopt;
}

DiffStats abs_diff(const RgbaView& a, const RgbaView& b, int amplify, std::vector<uint8_t>* out,
                   bool include_alpha) {
  DiffStats st;
  st.width = std::min(a.width, b.width);
  st.height = std::min(a.height, b.height);
  if (!a.data || !b.data || st.width <= 0 || st.height <= 0) {
    st.width = st.height = 0;
    if (out) out->clear();
    return st;
  }
  amplify = std::max(1, amplify);
  const int channels = include_alpha ? 4 : 3;
  if (out) out->assign(static_cast<size_t>(st.width) * st.height * 4, 0);
  std::array<uint64_t, 256> hist{};
  uint64_t sum = 0;
  uint64_t over2 = 0, over10 = 0;
  for (int y = 0; y < st.height; ++y) {
    const uint8_t* ra = a.data + static_cast<size_t>(y) * a.stride;
    const uint8_t* rb = b.data + static_cast<size_t>(y) * b.stride;
    for (int x = 0; x < st.width; ++x) {
      int pix_max = 0;
      for (int c = 0; c < channels; ++c) {
        const int d = std::abs(int(ra[x * 4 + c]) - int(rb[x * 4 + c]));
        sum += static_cast<uint64_t>(d);
        pix_max = std::max(pix_max, d);
        if (out && c < 3) {
          (*out)[(static_cast<size_t>(y) * st.width + x) * 4 + c] = static_cast<uint8_t>(std::min(255, d * amplify));
        }
      }
      if (out) (*out)[(static_cast<size_t>(y) * st.width + x) * 4 + 3] = 255;
      st.max = std::max(st.max, pix_max);
      ++hist[static_cast<size_t>(pix_max)];
      if (pix_max > 2) ++over2;
      if (pix_max > 10) ++over10;
    }
  }
  const double n = double(st.width) * st.height;
  st.mean = double(sum) / (n * channels);
  st.pct_over_2 = 100.0 * double(over2) / n;
  st.pct_over_10 = 100.0 * double(over10) / n;
  const auto target = static_cast<uint64_t>(std::ceil(0.99 * n));
  uint64_t acc = 0;
  for (int v = 0; v < 256; ++v) {
    acc += hist[static_cast<size_t>(v)];
    if (acc >= target) {
      st.p99 = v;
      break;
    }
  }
  return st;
}

std::vector<BenchRunRow> parse_run_rows(std::string_view json, std::string* error) {
  std::vector<BenchRunRow> out;
  jl::Value root;
  if (!jl::parse(json, root) || !root.is_object()) {
    fail(error, "runs: not a JSON object");
    return out;
  }
  const auto* runs = root.find("runs");
  if (!runs || !runs->is_array()) {
    fail(error, "runs: missing runs");
    return out;
  }
  for (const auto& r : runs->arr_val) {
    if (!r.is_object()) continue;
    BenchRunRow row;
    row.name = r.string_or("name");
    row.kind = r.string_or("kind", "style_lab");
    row.base = r.string_or("base");
    row.n_images = static_cast<int>(r.int_or("n_images"));
    if (const auto* dev = r.find("dev"); dev && dev->is_object()) {
      if (const auto* v = dev->find("value"); v && v->is_number()) row.dev = v->double_val;
    }
    if (!row.name.empty()) out.push_back(std::move(row));
  }
  return out;
}

bool parse_configs(std::string_view json, BenchConfigs& out, std::string* error) {
  jl::Value root;
  if (!jl::parse(json, root) || !root.is_object()) return fail(error, "configs: not a JSON object");
  out = BenchConfigs{};
  auto strings = [](const jl::Value* v) {
    std::vector<std::string> s;
    if (v && v->is_array()) {
      for (const auto& x : v->arr_val) {
        if (x.is_string()) s.push_back(x.str_val);
      }
    }
    return s;
  };
  if (const auto* cfgs = root.find("configs"); cfgs && cfgs->is_array()) {
    for (const auto& c : cfgs->arr_val) {
      if (!c.is_object()) continue;
      out.configs.push_back({c.string_or("name"), strings(c.find("shots"))});
    }
  }
  out.suites = strings(root.find("suites"));
  out.splits = strings(root.find("splits"));
  out.tiers = strings(root.find("tiers"));
  return true;
}

std::vector<int64_t> parse_seed_list(const std::string& text, bool* ok) {
  std::vector<int64_t> seeds;
  bool good = true;
  std::stringstream ss(text);
  std::string part;
  while (std::getline(ss, part, ',')) {
    part.erase(std::remove_if(part.begin(), part.end(), [](unsigned char c) { return std::isspace(c); }), part.end());
    if (part.empty()) continue;
    if (!std::all_of(part.begin(), part.end(), [](unsigned char c) { return std::isdigit(c); }) || part.size() > 9) {
      good = false;
      continue;
    }
    seeds.push_back(std::stoll(part));
  }
  if (ok) *ok = good;
  return seeds;
}

std::string BenchLaunchForm::validate() const {
  auto name_ok = [](const std::string& s) {
    if (s.empty() || s.size() > 80 || !std::isalnum(static_cast<unsigned char>(s[0]))) return false;
    return std::all_of(s.begin(), s.end(), [](unsigned char c) { return std::isalnum(c) || c == '_' || c == '.' || c == '-'; });
  };
  if (!name_ok(name)) return "Name: letters, digits, _ . - (up to 80), starting with a letter or digit.";
  if (config.empty()) return "Pick a config.";
  bool ok = true;
  const auto seed_list = parse_seed_list(seeds, &ok);
  std::set<int64_t> unique(seed_list.begin(), seed_list.end());
  if (!ok || seed_list.size() < 2 || seed_list.size() > 8 || unique.size() != seed_list.size()) {
    return "Seeds: 2 to 8 distinct whole numbers, comma separated (default 101,202).";
  }
  if (cfg && (!std::isfinite(*cfg) || *cfg <= 0 || *cfg > 30)) return "CFG must be in (0, 30].";
  if (steps && (*steps < 1 || *steps > 150)) return "Steps must be 1..150.";
  if (agent.empty() || !std::all_of(agent.begin(), agent.end(), [](unsigned char c) {
        return (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_';
      })) {
    return "Agent must be lowercase letters, digits or _.";
  }
  return {};
}

std::string BenchLaunchForm::to_json() const {
  std::ostringstream os;
  os.imbue(std::locale::classic());
  os << "{\"kind\":\"benchmark\",\"name\":" << json_string(name) << ",\"agent\":" << json_string(agent)
     << ",\"config\":" << json_string(config) << ",\"shots\":" << json_string(shots.empty() ? "all" : shots)
     << ",\"split\":" << json_string(split) << ",\"tier\":" << json_string(tier)
     << ",\"score_device\":" << json_string(score_device) << ",\"seeds\":[";
  const auto seed_list = parse_seed_list(seeds);
  for (size_t i = 0; i < seed_list.size(); ++i) os << (i ? "," : "") << seed_list[i];
  os << "]";
  if (!base.empty()) os << ",\"base\":" << json_string(base);
  if (!suite.empty()) os << ",\"suite\":" << json_string(suite);
  std::vector<std::string> ov;
  if (cfg) ov.push_back("\"cfg\":" + fmt_double(*cfg));
  if (steps) ov.push_back("\"steps\":" + std::to_string(*steps));
  if (sampler) ov.push_back("\"sampler\":" + json_string(*sampler));
  if (scheduler) ov.push_back("\"scheduler\":" + json_string(*scheduler));
  if (!ov.empty()) {
    os << ",\"overrides\":{";
    for (size_t i = 0; i < ov.size(); ++i) os << (i ? "," : "") << ov[i];
    os << "}";
  }
  os << "}";
  return os.str();
}

}  // namespace rp::dashboard::research::bench
