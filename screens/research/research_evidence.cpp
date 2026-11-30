#include "research_evidence.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <set>

namespace rp::dashboard::research {

namespace {

bool has(const std::vector<std::string>& v, const std::string& s) {
  return std::find(v.begin(), v.end(), s) != v.end();
}

std::string upper(std::string_view s) {
  std::string out(s);
  std::transform(out.begin(), out.end(), out.begin(),
                 [](unsigned char c) { return static_cast<char>(std::toupper(c)); });
  return out;
}

bool lower_is_better_metric(std::string_view metric) {
  return metric == "cel_low_z" || metric == "cel_low_zdist";
}

// Signed like format_delta, but an exact zero has no sign ("0.0000").
std::string signed_text(double v, int decimals) {
  const std::string d = format_delta(v, decimals);
  static const std::string pm = "±";
  if (d.compare(0, pm.size(), pm) == 0) return d.substr(pm.size());
  return d;
}

std::string plural(int n, const char* one, const char* many) {
  return std::to_string(n) + " " + (n == 1 ? one : many);
}

std::string join(const std::vector<std::string>& parts, const std::string& sep) {
  std::string out;
  for (size_t i = 0; i < parts.size(); ++i) {
    if (i) out += sep;
    out += parts[i];
  }
  return out;
}

const char* label_words(SigLabel label) {
  switch (label) {
    case SigLabel::Real: return "real";
    case SigLabel::Noise: return "within noise";
    default: break;
  }
  return "";
}

}  // namespace

// ---------------------------------------------------------------------------
// Noise floor: colouring and the chip
// ---------------------------------------------------------------------------

DeltaTone noise_aware_tone(std::optional<double> delta, SigLabel split_label) {
  if (!delta) return DeltaTone::None;
  if (split_label == SigLabel::Noise) return DeltaTone::Neutral;
  return delta_tone(delta);
}

DeltaTone noise_aware_metric_tone(std::string_view metric, std::optional<double> delta,
                                  SigLabel split_label) {
  if (!delta) return DeltaTone::None;
  if (split_label == SigLabel::Noise) return DeltaTone::Neutral;
  if (lower_is_better_metric(metric)) delta = -*delta;
  return delta_tone(delta);
}

std::string sig_chip_text(SigLabel label) {
  const char* key = sig_label_key(label);
  return *key ? std::string(key) : std::string("–");
}

const char* sig_chip_hex(SigLabel label) {
  switch (label) {
    case SigLabel::Real: return "#3d8fe0";
    case SigLabel::Noise: return "#8f9bb3";
    case SigLabel::Mixed: return "#f39c12";
    case SigLabel::None: break;
  }
  return "";
}

std::string sig_chip_tip(SigLabel sig, SigLabel dev, SigLabel eval) {
  switch (sig) {
    case SigLabel::Real:
      return "Real: the delta clears the noise floor on every split that was scored.";
    case SigLabel::Noise:
      return "Within noise: seeds alone move the score this much. The composite does not decide this run.";
    case SigLabel::Mixed: {
      std::string real;
      std::string noise;
      if (dev == SigLabel::Real) real = "DEV";
      if (eval == SigLabel::Real) real = real.empty() ? "EVAL" : real + " and EVAL";
      if (dev == SigLabel::Noise) noise = "DEV";
      if (eval == SigLabel::Noise) noise = noise.empty() ? "EVAL" : noise + " and EVAL";
      if (real.empty() || noise.empty()) return "Mixed: real on one split, within noise on the other.";
      return "Mixed: real on " + real + ", within noise on " + noise + ".";
    }
    case SigLabel::None: break;
  }
  return "Not analysed: the run has no significance.json, so its deltas were not checked against the noise floor.";
}

const std::vector<std::string>& sig_filter_choices() {
  static const std::vector<std::string> v = {"real", "mixed", "noise", "(none)"};
  return v;
}

// ---------------------------------------------------------------------------
// Significance in plain language
// ---------------------------------------------------------------------------

std::string short_shot(std::string_view shot) {
  const size_t us = shot.find('_');
  return std::string(us == std::string_view::npos || us == 0 ? shot : shot.substr(0, us));
}

std::string ci_text(const SigMetric& m, int decimals) {
  if (!m.ci_lo || !m.ci_hi) return {};
  return "[" + signed_text(*m.ci_lo, decimals) + ", " + signed_text(*m.ci_hi, decimals) + "]";
}

std::string carries_text(const SigMetric& m) {
  if (!m.one_shot_carries || m.top_shot.empty() || !m.delta || *m.delta == 0.0 || !m.top_shot_contrib) {
    return {};
  }
  const std::string who = "one shot (" + short_shot(m.top_shot) + ")";
  const double share = *m.top_shot_contrib / *m.delta;
  const int pct = static_cast<int>(std::lround(share * 100.0));
  if (pct > 0 && pct < 100) return who + " carries " + std::to_string(pct) + "% of this";
  std::string out = who + " carries all of this";
  if (m.delta_without_top_shot) out += " (without it: " + format_delta(*m.delta_without_top_shot) + ")";
  return out;
}

std::string significance_headline(const Significance& sig) {
  if (!sig.present) return {};
  std::vector<std::string> real;
  std::vector<std::string> noise;
  for (const char* name : {"dev", "eval"}) {
    const SigSplit& s = sig.split(name);
    if (!s.present) continue;
    if (s.label == SigLabel::Real) real.push_back(upper(name));
    else if (s.label == SigLabel::Noise) noise.push_back(upper(name));
  }
  if (real.empty() && noise.empty()) return "Not judged against the noise floor.";
  if (real.empty()) {
    return "Within noise on " + join(noise, " and ") + ": the composite does not decide this run.";
  }
  if (noise.empty()) return "Real on " + join(real, " and ") + ": the delta clears the noise floor.";
  return "Real on " + join(real, " and ") + ", within noise on " + join(noise, " and ") + ".";
}

std::string significance_split_line(const Significance& sig, std::string_view split) {
  const SigSplit& s = sig.split(split);
  if (!sig.present || !s.present) return {};
  const SigMetric* c = s.metric("composite");
  const std::string name = upper(split);
  if (!c || !c->present) return name + ": no paired composite";
  std::string out = name;
  if (*label_words(s.label)) out += std::string(" ") + label_words(s.label);
  out += ": " + format_delta(*c->delta);
  const std::string ci = ci_text(*c);
  if (!ci.empty()) out += " [95% CI " + ci.substr(1, ci.size() - 2) + "]";
  if (s.floor95) out += ", floor ±" + format_score(*s.floor95);
  if (s.n_changed == 0 && s.n_images > 0) {
    out += " · no image changed";
  } else if (c->n_shots > 0) {
    out += " · shots ↑" + std::to_string(c->shots_improved) + " ↓" + std::to_string(c->shots_worsened);
    if (c->shots_unchanged > 0) out += " =" + std::to_string(c->shots_unchanged);
  }
  const std::string carries = carries_text(*c);
  if (!carries.empty()) out += " · " + carries;
  return out;
}

std::vector<std::string> significance_lines(const Significance& sig) {
  std::vector<std::string> out;
  if (!sig.present) return out;
  out.push_back(significance_headline(sig));
  for (const char* name : {"dev", "eval"}) {
    const std::string line = significance_split_line(sig, name);
    if (!line.empty()) out.push_back(line);
  }
  return out;
}

std::string significance_footer(const Significance& sig) {
  if (!sig.present) return {};
  std::vector<std::string> floors;
  for (const char* name : {"dev", "eval"}) {
    const SigSplit& s = sig.split(name);
    if (s.present && s.floor95) floors.push_back(upper(name) + " ±" + format_score(*s.floor95));
  }
  std::vector<std::string> parts;
  if (!floors.empty()) parts.push_back("Minimum detectable Δ (95%): " + join(floors, " · "));
  const SigSplit& any = sig.dev.present ? sig.dev : sig.eval;
  if (any.present && any.n_images > 0) {
    parts.push_back(std::to_string(any.n_changed) + " of " + plural(any.n_images, "image", "images") + " changed");
  }
  if (!sig.base.empty()) parts.push_back("against " + sig.base);
  return join(parts, " · ");
}

std::vector<SigRow> significance_rows(const Significance& sig) {
  std::vector<SigRow> rows;
  if (!sig.present) return rows;
  std::vector<std::string> names;
  for (const SigSplit* s : {&sig.dev, &sig.eval}) {
    for (const auto& kv : s->metrics) {
      if (!has(names, kv.first)) names.push_back(kv.first);
    }
  }
  auto cell = [](const SigSplit& s, const std::string& name) {
    SigCell c;
    const SigMetric* m = s.present ? s.metric(name) : nullptr;
    if (!m || !m->present) return c;
    c.present = true;
    c.delta = format_delta(*m->delta);
    c.ci = ci_text(*m);
    c.tone = noise_aware_metric_tone(name, m->delta, s.label);
    return c;
  };
  for (const auto& name : names) {
    SigRow r;
    r.metric = name;
    r.dev = cell(sig.dev, name);
    r.eval = cell(sig.eval, name);
    rows.push_back(std::move(r));
  }
  return rows;
}

// ---------------------------------------------------------------------------
// Extra diagnostics
// ---------------------------------------------------------------------------

std::string extra_metric_label(std::string_view name) {
  static const std::vector<std::pair<std::string, std::string>> labels = {
      {"csd_cos", "CSD style"},
      {"csd_cos_pair", "CSD style (pair)"},
      {"dreamsim_set", "DreamSim (set)"},
      {"dreamsim_pair", "DreamSim (pair)"},
      {"gram_set", "Gram (set)"},
      {"gram_pair", "Gram (pair)"},
      {"face_dino_set", "Face-crop DINO (set)"},
      {"face_dino_pair", "Face-crop DINO (pair)"},
      {"edge_f1_pair", "Lineart edge F1"},
      {"edge_precision_pair", "Lineart edge precision"},
      {"edge_recall_pair", "Lineart edge recall"},
      {"edge_chamfer_pair", "Lineart edge chamfer"},
      {"ccip_set", "CCIP identity (set)"},
      {"aesthetic", "Aesthetic"},
      {"face_area", "Face area"},
  };
  for (const auto& kv : labels) {
    if (kv.first == name) return kv.second;
  }
  return std::string(name);
}

DeltaTone extra_delta_tone(std::optional<double> delta, bool lower_is_better) {
  if (!delta) return DeltaTone::None;
  return delta_tone(lower_is_better ? -*delta : *delta);
}

std::vector<ExtraRow> extra_rows(const ExtraDiagnostics& extra) {
  std::vector<ExtraRow> rows;
  if (!extra.present) return rows;
  static const std::vector<std::string> first = {
      "csd_cos",       "csd_cos_pair",   "dreamsim_set", "dreamsim_pair",       "gram_set",
      "gram_pair",     "face_dino_set",  "face_dino_pair", "edge_f1_pair",      "edge_precision_pair",
      "edge_recall_pair", "edge_chamfer_pair"};
  static const std::set<std::string> in_main_table = {
      "composite_v1", "journal_composite", "composite_score", "dino_style_cos",
      "dino_cos",     "siglip_cos",        "cel_low_z",       "cel_low_zdist"};
  std::set<std::string> present;
  for (const ExtraSplit* s : {&extra.dev, &extra.eval}) {
    for (const auto& m : s->metrics) {
      if (!in_main_table.count(m.name)) present.insert(m.name);
    }
  }
  std::vector<std::string> order;
  for (const auto& n : first) {
    if (present.count(n)) order.push_back(n);
  }
  for (const auto& n : present) {  // the rest by name
    if (!has(order, n)) order.push_back(n);
  }
  auto cell = [](const ExtraSplit& s, const std::string& name, bool lower) {
    ExtraCell c;
    const ExtraMetric* m = s.present ? s.find(name) : nullptr;
    if (!m) return c;
    c.base = m->base;
    c.value = m->value ? m->value : m->mean;
    if (m->base && m->value) c.delta = *m->value - *m->base;
    c.tone = extra_delta_tone(c.delta, lower);
    return c;
  };
  for (const auto& name : order) {
    ExtraRow r;
    r.name = name;
    r.label = extra_metric_label(name);
    for (const ExtraSplit* s : {&extra.dev, &extra.eval}) {
      const ExtraMetric* m = s->find(name);
      r.lower_is_better = r.lower_is_better || (m && m->lower_is_better);
    }
    r.dev = cell(extra.dev, name, r.lower_is_better);
    r.eval = cell(extra.eval, name, r.lower_is_better);
    rows.push_back(std::move(r));
  }
  return rows;
}

// ---------------------------------------------------------------------------
// Slots
// ---------------------------------------------------------------------------

std::string slot_badge(const SlotInfo& slot) {
  if (!slot.known) return {};
  return slot.index ? "slot " + std::to_string(*slot.index) : std::string("slot ?");
}

std::string slot_tip(const SlotInfo& slot) {
  if (!slot.known) return "slot not recorded";
  std::vector<std::string> parts = {slot_badge(slot)};
  if (!slot.url.empty()) parts.push_back(slot.url);
  if (!slot.cuda.empty()) parts.push_back("cuda " + slot.cuda);
  if (!slot.render_mode.empty()) parts.push_back(slot.render_mode);
  return join(parts, " · ");
}

bool same_slot(const SlotInfo& a, const SlotInfo& b) {
  if (!a.known || !b.known || a.url.empty() || b.url.empty()) return false;
  if (!a.render_mode.empty() && !b.render_mode.empty() && a.render_mode != b.render_mode) return false;
  auto strip = [](std::string u) {
    while (!u.empty() && u.back() == '/') u.pop_back();
    return u;
  };
  return strip(a.url) == strip(b.url);
}

SlotCompare slot_compare(const SlotInfo& slot, const SlotInfo& base_slot, std::string_view slot_warning,
                         std::string_view base_rebased) {
  if (!base_rebased.empty()) return SlotCompare::Rebased;
  if (!slot_warning.empty()) return SlotCompare::Mismatch;
  // Without a recorded warning, only two known slots can be told apart: a run whose base
  // has no slot record (it predates the record) is not flagged.
  if (!slot.known || !base_slot.known) return SlotCompare::Unknown;
  return same_slot(slot, base_slot) ? SlotCompare::Same : SlotCompare::Mismatch;
}

SlotCompare slot_compare(const RunSummary& run) {
  // A run without a base has nothing to be mismatched against.
  if (run.base.empty() && run.slot_warning.empty() && run.base_rebased.empty()) {
    return run.slot.known ? SlotCompare::Same : SlotCompare::Unknown;
  }
  return slot_compare(run.slot, run.base_slot, run.slot_warning, run.base_rebased);
}

SlotCompare slot_compare(const RunDetail& run) {
  if (run.base.empty() && run.slot_warning.empty() && run.base_rebased.empty()) {
    return run.slot.known ? SlotCompare::Same : SlotCompare::Unknown;
  }
  return slot_compare(run.slot, run.base_slot, run.slot_warning, run.base_rebased);
}

SlotCompare slot_compare(const LineageNode& node) {
  // Lineage nodes carry no base slot: only the recorded warning and rebase.
  if (!node.base_rebased.empty()) return SlotCompare::Rebased;
  if (!node.slot_warning.empty()) return SlotCompare::Mismatch;
  return node.slot.known ? SlotCompare::Same : SlotCompare::Unknown;
}

std::string slot_warning_text(const RunDetail& run) {
  if (slot_compare(run) != SlotCompare::Mismatch) return {};
  const std::string mine = run.slot.known ? slot_badge(run.slot) : std::string("an unknown slot");
  const std::string theirs = run.base_slot.known ? slot_badge(run.base_slot) : std::string("an unknown slot");
  return "Base from a different slot, not rebased: this run rendered on " + mine + ", its base on " +
         theirs + ". One prompt renders differently depending on a ComfyUI instance's load state, so "
         "a small delta here can be that offset and not the change. Launch it again with “Rebase” "
         "to compare on one slot.";
}

std::string slot_rebased_text(const RunDetail& run) {
  if (slot_compare(run) != SlotCompare::Rebased) return {};
  return "Rebased: compared against a re-render of the base on this run's slot (" + run.base_rebased + ").";
}

std::string base_text(const RunDetail& run) {
  if (run.base.empty()) return "Base: (none recorded)";
  std::string out = "Base: " + run.base;
  if (run.base_via == "journal") out += " (resolved through the journal)";
  return out;
}

namespace {

std::string slot_name(const SlotInfo& slot) {
  std::string out = slot_badge(slot);
  if (out.empty()) out = "GPU";
  if (!slot.cuda.empty()) out += " (cuda " + slot.cuda + ")";
  return out;
}

bool job_on_slot(const LaunchJob& job, const SlotInfo& slot) {
  if (!job.slot.known || job_is_terminal(job.status)) return false;
  if (job.slot.index && slot.index) return *job.slot.index == *slot.index;
  return !job.slot.url.empty() && job.slot.url == slot.url;
}

}  // namespace

std::vector<SlotStatus> slot_statuses(const GpuLockState& state, const std::vector<LaunchJob>& jobs) {
  std::vector<SlotStatus> out;
  std::vector<SlotLock> slots = state.pool;
  const bool single = slots.empty();
  if (single) {
    if (state.lock.empty()) return out;
    SlotLock only;
    only.lock = state.lock;
    slots.push_back(only);
  }
  for (const auto& sl : slots) {
    SlotStatus st;
    st.slot = sl.slot;
    st.lock = sl.lock;
    for (const auto& j : jobs) {
      const bool mine = single ? (!job_is_terminal(j.status) && j.status != "queued" && j.status != "waiting_gpu")
                               : job_on_slot(j, sl.slot);
      if (mine) {
        st.job = j.name.empty() ? j.id : j.name;
        st.job_status = j.status;
        break;
      }
    }
    const std::string name = single ? std::string("GPU lock") : slot_name(sl.slot);
    if (!st.job.empty()) {
      st.tone = SlotTone::Job;
      st.text = name + ": " + st.job_status + " " + run_short_id(st.job);
    } else if (sl.lock == "held") {
      st.tone = SlotTone::Held;
      st.text = name + ": held, not by a job of this launcher (another render or score)";
    } else if (sl.lock == "free") {
      st.tone = SlotTone::Free;
      st.text = name + ": free";
    } else {
      st.tone = SlotTone::Unknown;
      st.text = name + ": lock state unknown";
    }
    out.push_back(std::move(st));
  }
  return out;
}

int jobs_waiting(const std::vector<LaunchJob>& jobs) {
  int n = 0;
  for (const auto& j : jobs) n += (j.status == "queued" || j.status == "waiting_gpu") ? 1 : 0;
  return n;
}

std::string slot_summary_text(const std::vector<SlotStatus>& slots, const std::vector<LaunchJob>& jobs) {
  if (slots.empty()) return "lock state unknown";
  int busy = 0;
  int free = 0;
  for (const auto& s : slots) {
    if (s.tone == SlotTone::Free) ++free;
    else if (s.tone == SlotTone::Job || s.tone == SlotTone::Held) ++busy;
  }
  std::string out = plural(static_cast<int>(slots.size()), "slot", "slots") + ": " + std::to_string(busy) +
                    " busy, " + std::to_string(free) + " free";
  const int waiting = jobs_waiting(jobs);
  if (waiting > 0) out += " · " + plural(waiting, "job", "jobs") + " waiting for a slot";
  return out;
}

// ---------------------------------------------------------------------------
// Deleted images and score coverage
// ---------------------------------------------------------------------------

namespace {

// Image file names an SFW note mentions ("dev3_gym_s202.png removed from …").
std::vector<std::string> files_in_notes(const RunDetail& run) {
  std::vector<std::string> out;
  auto ok = [](unsigned char c) { return std::isalnum(c) || c == '_' || c == '-' || c == '.'; };
  for (const auto& note : run.notes) {
    size_t pos = 0;
    while ((pos = note.find(".png", pos)) != std::string::npos) {
      size_t start = pos;
      while (start > 0 && ok(static_cast<unsigned char>(note[start - 1]))) --start;
      const std::string file = note.substr(start, pos + 4 - start);
      pos += 4;
      // "x.png" needs a stem, and "full16/x.png" style paths keep only the file name.
      if (file.size() > 4 && file[0] != '.' && !has(out, file)) out.push_back(file);
    }
  }
  return out;
}

int folder_count(const RunDetail& run) {
  return static_cast<int>(run.full16.empty() ? run.images.size() : run.full16.size());
}

}  // namespace

std::vector<MissingImage> missing_images(const RunDetail& run) {
  std::vector<MissingImage> out;
  auto covered = [&run](const std::string& f) { return has(run.images, f) || has(run.full16, f); };
  const std::vector<std::string> noted = files_in_notes(run);
  auto add = [&out, &noted](const std::string& f) {
    for (const auto& m : out) {
      if (m.file == f) return;
    }
    out.push_back({f, has(noted, f)});
  };
  if (!run.full16.empty()) {
    // The scored overlay starts as a copy of the base: a base image on one of the run's
    // seeds with no copy is gone. (A run on other seeds holds none of the base's.)
    std::set<int> seeds;
    for (const auto* list : {&run.images, &run.full16}) {
      for (const auto& f : *list) {
        if (const auto ss = parse_shot_file(f)) seeds.insert(ss->seed);
      }
    }
    for (const auto& f : run.base_images) {
      const auto ss = parse_shot_file(f);
      if (ss && seeds.count(ss->seed) && !covered(f)) add(f);
    }
  } else {
    // Only new renders: a shot the run has on one seed should have the base's other seeds.
    std::set<std::string> shots;
    for (const auto& f : run.images) {
      if (const auto ss = parse_shot_file(f)) shots.insert(ss->shot);
    }
    for (const auto& f : run.base_images) {
      const auto ss = parse_shot_file(f);
      if (ss && shots.count(ss->shot) && !covered(f)) add(f);
    }
  }
  // Gaps in the run's own shot × seed grid. Only seeds that cover most of its shots count,
  // so a run that re-rendered one shot on extra seeds does not report the others as gone.
  {
    std::vector<std::string> shots;
    std::set<int> seeds;
    for (const auto* list : {&run.images, &run.full16}) {
      for (const auto& f : *list) {
        const auto ss = parse_shot_file(f);
        if (!ss) continue;
        if (!has(shots, ss->shot)) shots.push_back(ss->shot);
        seeds.insert(ss->seed);
      }
    }
    for (int seed : seeds) {
      std::vector<std::string> gaps;
      for (const auto& shot : shots) {
        const std::string f = shot_file(shot, seed);
        if (!covered(f)) gaps.push_back(f);
      }
      const size_t have = shots.size() - gaps.size();
      if (shots.size() >= 3 && have * 4 >= shots.size() * 3) {
        for (const auto& f : gaps) add(f);
      }
    }
  }
  for (const auto& f : noted) {
    // Only names that can be one of the run's images (a note may cite a contact sheet).
    if (!covered(f) && (parse_shot_file(f) || has(run.base_images, f))) add(f);
  }
  std::sort(out.begin(), out.end(), [](const MissingImage& a, const MissingImage& b) { return a.file < b.file; });
  return out;
}

bool is_missing(const std::vector<MissingImage>& missing, std::string_view file) {
  for (const auto& m : missing) {
    if (m.file == file) return true;
  }
  return false;
}

std::string missing_images_text(const RunDetail& run) {
  const auto missing = missing_images(run);
  if (missing.empty()) return {};
  std::vector<std::string> names;
  int noted = 0;
  for (const auto& m : missing) {
    names.push_back(m.in_note ? m.file + " (named in the SFW note)" : m.file);
    noted += m.in_note ? 1 : 0;
  }
  const int n = static_cast<int>(missing.size());
  std::string out = n == 1 ? "1 image is missing from this run: " : std::to_string(n) + " images are missing from this run: ";
  out += join(names, ", ");
  if (noted == 0) out += ". No SFW note names " + std::string(n == 1 ? "it" : "them") + ".";
  else out += ".";
  return out;
}

std::string coverage_text(const RunDetail& run) {
  enum class Kind { None, Fewer, Stale };
  struct Fact {
    Kind kind = Kind::None;
    int run = 0;
    int other = 0;  // the base's count (Fewer) or the folder's (Stale)
  };
  const bool gone = !missing_images(run).empty();
  const int in_folder = folder_count(run);
  auto fact = [&](const ScoreCoverage& c) {
    Fact f;
    if (!c.run) return f;
    // A rebased run was compared against a re-render of the base, not the base's stored score.
    if (c.base && *c.run < *c.base && run.base_rebased.empty()) f = {Kind::Fewer, *c.run, *c.base};
    else if (gone && *c.run > in_folder) f = {Kind::Stale, *c.run, in_folder};
    return f;
  };
  const Fact dev = fact(run.scored_dev);
  const Fact eval = fact(run.scored_eval);
  auto sentence = [](const std::string& who, bool both, const Fact& f) -> std::string {
    const std::string verb = both ? " scores cover " : " score covers ";
    if (f.kind == Kind::Fewer) {
      return who + verb + plural(f.run, "image", "images") + "; the base's " + (both ? "cover " : "covers ") +
             std::to_string(f.other) + ". The delta is not over the same images.";
    }
    return who + verb + plural(f.run, "image", "images") + " but the folder holds " + std::to_string(f.other) +
           ": scored before the deletion.";
  };
  if (dev.kind == Kind::None && eval.kind == Kind::None) return {};
  if (dev.kind == eval.kind && dev.run == eval.run && dev.other == eval.other) {
    return sentence("DEV and EVAL", true, dev);
  }
  std::vector<std::string> parts;
  if (dev.kind != Kind::None) parts.push_back(sentence("DEV", false, dev));
  if (eval.kind != Kind::None) parts.push_back(sentence("EVAL", false, eval));
  return join(parts, " ");
}

// ---------------------------------------------------------------------------
// Poll gate
// ---------------------------------------------------------------------------

int PollGate::begin(int requests, int max_skips) {
  if (pending > 0) {
    if (skipped < max_skips) {
      ++skipped;
      return -1;
    }
    ++abandoned;  // the open round lost a reply: stop waiting for it
  }
  pending = requests;
  skipped = 0;
  return ++generation;
}

bool PollGate::finish(int reply_generation) {
  if (reply_generation != generation || pending <= 0) return false;
  return --pending == 0;
}

}  // namespace rp::dashboard::research
