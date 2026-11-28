#include "crawl_model.hpp"

#include <sstream>

namespace rp::dashboard::crawl {

TagQueryDraft empty_query_draft() { return TagQueryDraft{}; }

json_lite::Value query_to_json(const TagQueryDraft& q) {
  auto str_list = [](const std::vector<std::string>& in) {
    std::vector<json_lite::Value> out;
    for (const auto& s : in) out.push_back(json_lite::Value::string(s));
    return json_lite::Value::array(std::move(out));
  };
  std::vector<json_lite::Value> or_list;
  for (const auto& group : q.include_or) or_list.push_back(str_list(group));
  std::vector<std::pair<std::string, json_lite::Value>> fields = {
      {"include", str_list(q.include)},
      {"include_or", json_lite::Value::array(std::move(or_list))},
      {"exclude", str_list(q.exclude)},
      {"min_site_score",
       q.min_site_score ? json_lite::Value::number(*q.min_site_score) : json_lite::Value::null()},
      {"rating", q.rating ? json_lite::Value::string(*q.rating) : json_lite::Value::null()},
      {"source", q.source ? json_lite::Value::string(*q.source) : json_lite::Value::null()},
      {"artist", q.artist ? json_lite::Value::string(*q.artist) : json_lite::Value::null()},
  };
  return json_lite::Value::object(std::move(fields));
}

bool query_from_json(const json_lite::Value& v, TagQueryDraft& out) {
  if (!v.is_object()) return false;
  out = TagQueryDraft{};
  auto read_list = [](const json_lite::Value* a, std::vector<std::string>& dst) {
    if (a && a->is_array()) {
      for (const auto& item : a->arr_val) {
        if (item.is_string()) dst.push_back(item.str_val);
      }
    }
  };
  read_list(v.find("include"), out.include);
  read_list(v.find("exclude"), out.exclude);
  if (const auto* ors = v.find("include_or")) {
    if (ors->is_array()) {
      for (const auto& group : ors->arr_val) {
        std::vector<std::string> g;
        read_list(&group, g);
        out.include_or.push_back(std::move(g));
      }
    }
  }
  if (const auto* m = v.find("min_site_score")) {
    if (m->is_number()) {
      out.min_site_score = m->type == json_lite::Value::Type::Int
                               ? static_cast<double>(m->int_val)
                               : m->double_val;
    }
  }
  out.rating = v.opt_string("rating");
  out.source = v.opt_string("source");
  out.artist = v.opt_string("artist");
  return true;
}

std::vector<std::string> split_tags(const std::string& raw) {
  std::vector<std::string> out;
  std::string cur;
  for (char c : raw) {
    if (c == ',' || c == ' ' || c == '\t' || c == '\n') {
      if (!cur.empty()) {
        out.push_back(cur);
        cur.clear();
      }
    } else {
      cur.push_back(c);
    }
  }
  if (!cur.empty()) out.push_back(cur);
  return out;
}

DashboardRole parse_session_role(const json_lite::Value& root, DashboardRole fallback) {
  if (root.is_object() && root.string_or("role") == "partner") return DashboardRole::Partner;
  return fallback;
}

json_lite::Value build_enqueue_payload(const std::string& source,
                                       const TagQueryDraft& query,
                                       bool dry_run) {
  return json_lite::Value::object({
      {"kind", json_lite::Value::string("crawl")},
      {"payload",
       json_lite::Value::object({
           {"source", json_lite::Value::string(source)},
           {"query", query_to_json(query)},
           {"dry_run", json_lite::Value::boolean(dry_run)},
       })},
      {"confirm", json_lite::Value::boolean(!dry_run)},
  });
}

}  // namespace rp::dashboard::crawl
