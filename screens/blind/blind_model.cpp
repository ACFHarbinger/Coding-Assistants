#include "blind_model.hpp"

#include <cstdio>

namespace rp::dashboard::blind {

const std::vector<Choice> kChoices = {Choice::Left, Choice::Right, Choice::Neither,
                                      Choice::CannotTell};

Choice parse_choice(const std::string& s) {
  if (s == "left") return Choice::Left;
  if (s == "right") return Choice::Right;
  if (s == "neither") return Choice::Neither;
  return Choice::CannotTell;
}

std::string choice_label(Choice c) {
  switch (c) {
    case Choice::Left: return "Left";
    case Choice::Right: return "Right";
    case Choice::Neither: return "Neither";
    case Choice::CannotTell: return "Cannot tell";
  }
  return "Cannot tell";
}

std::string choice_value(Choice c) {
  switch (c) {
    case Choice::Left: return "left";
    case Choice::Right: return "right";
    case Choice::Neither: return "neither";
    case Choice::CannotTell: return "cannot_tell";
  }
  return "cannot_tell";
}

bool parse_pack_list(const json_lite::Value& root, std::vector<std::string>& packs_out) {
  const auto* packs = root.find("packs");
  if (!packs || !packs->is_array()) return false;
  packs_out.clear();
  for (const auto& p : packs->arr_val) {
    if (p.is_string()) packs_out.push_back(p.str_val);
  }
  return true;
}

bool parse_pack_info(const json_lite::Value& root, PackInfo& out) {
  if (!root.is_object()) return false;
  out = PackInfo{};
  out.pack = root.string_or("pack");
  auto read_strs = [](const json_lite::Value* a, std::vector<std::string>& dst) {
    if (a && a->is_array()) {
      for (const auto& s : a->arr_val) {
        if (s.is_string()) dst.push_back(s.str_val);
      }
    }
  };
  read_strs(root.find("pairs"), out.pairs);
  read_strs(root.find("choices"), out.choices);
  if (const auto* rev = root.find("reviewers")) {
    if (rev->is_array()) {
      for (const auto& r : rev->arr_val) {
        out.reviewers.push_back({r.string_or("name"), r.bool_or("submitted")});
      }
    }
  }
  out.revealed = root.bool_or("revealed");
  return true;
}

bool parse_review(const json_lite::Value& root, ReviewDraft& out) {
  if (!root.is_object()) return false;
  out = ReviewDraft{};
  out.exists = root.bool_or("exists");
  out.submitted = root.bool_or("submitted");
  if (const auto* c = root.find("criteria")) {
    if (c->is_array()) {
      for (const auto& s : c->arr_val) {
        if (s.is_string()) out.criteria.push_back(s.str_val);
      }
    }
  }
  if (const auto* picks = root.find("picks")) {
    if (picks->is_object()) {
      for (const auto& kv : picks->obj_val) {
        Pick p;
        p.choice = parse_choice(kv.second.string_or("choice"));
        p.note = kv.second.string_or("note");
        if (const auto* crit = kv.second.find("criteria")) {
          if (crit->is_object()) {
            for (const auto& ck : crit->obj_val) {
              if (ck.second.is_string()) p.criteria[ck.first] = parse_choice(ck.second.str_val);
            }
          }
        }
        out.picks[kv.first] = std::move(p);
      }
    }
  }
  return true;
}

bool parse_reveal(const json_lite::Value& root, Reveal& out) {
  if (!root.is_object()) return false;
  out = Reveal{};
  if (const auto* pairs = root.find("pairs")) {
    if (pairs->is_array()) {
      for (const auto& p : pairs->arr_val) {
        out.pairs.push_back({p.string_or("pair"), p.string_or("left_is"), p.string_or("variant"),
                             p.string_or("seed")});
      }
    }
  }
  auto read_counts = [](const json_lite::Value* v,
                        std::map<std::string, std::map<std::string, int64_t>>& dst) {
    if (!v || !v->is_object()) return;
    for (const auto& choice_kv : v->obj_val) {
      if (!choice_kv.second.is_object()) continue;
      for (const auto& pair_kv : choice_kv.second.obj_val) {
        if (pair_kv.second.is_number()) dst[choice_kv.first][pair_kv.first] = pair_kv.second.int_val;
      }
    }
  };
  read_counts(root.find("counts"), out.counts);
  if (const auto* rev = root.find("reviewers")) {
    if (rev->is_array()) {
      for (const auto& r : rev->arr_val) {
        if (r.is_string()) out.reviewers.push_back(r.str_val);
      }
    }
  }
  out.csv = root.string_or("csv");
  out.note = root.string_or("note");
  return true;
}

json_lite::Value build_review_payload(const std::string& reviewer,
                                      const std::vector<std::string>& criteria,
                                      const std::map<std::string, Pick>& picks,
                                      bool submit) {
  std::vector<json_lite::Value> crit;
  for (const auto& c : criteria) crit.push_back(json_lite::Value::string(c));
  std::vector<std::pair<std::string, json_lite::Value>> pick_fields;
  for (const auto& [pair, pick] : picks) {
    std::vector<std::pair<std::string, json_lite::Value>> crit_fields;
    for (const auto& [k, v] : pick.criteria) {
      crit_fields.emplace_back(k, json_lite::Value::string(choice_value(v)));
    }
    pick_fields.emplace_back(
        pair, json_lite::Value::object({
                  {"choice", json_lite::Value::string(choice_value(pick.choice))},
                  {"note", json_lite::Value::string(pick.note)},
                  {"criteria", json_lite::Value::object(std::move(crit_fields))},
              }));
  }
  return json_lite::Value::object({
      {"reviewer", json_lite::Value::string(reviewer)},
      {"criteria", json_lite::Value::array(std::move(crit))},
      {"picks", json_lite::Value::object(std::move(pick_fields))},
      {"submit", json_lite::Value::boolean(submit)},
  });
}

std::string url_encode(const std::string& raw) {
  std::string out;
  for (unsigned char c : raw) {
    if ((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') ||
        c == '-' || c == '_' || c == '.' || c == '~') {
      out.push_back(static_cast<char>(c));
    } else {
      char buf[4];
      std::snprintf(buf, sizeof(buf), "%%%02X", c);
      out += buf;
    }
  }
  return out;
}

}  // namespace rp::dashboard::blind
