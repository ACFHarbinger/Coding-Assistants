#pragma once

// Test helpers for the lane S2 screens: a scripted CaTransport and a golden-fixture reader.
// Qt-free.

#include <deque>
#include <fstream>
#include <functional>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <vector>

#include "core/json/json_util.hpp"
#include "screens/ca_overview/ca_common.hpp"

namespace rp::dashboard::ca_overview_ops::test {

// Answers each request from a table keyed "VERB path" (exact), then "VERB path-without-query".
// Anything else is answered as CA control's handler would for a route table declared with
// route(): a declared row without a scripted reply is a 501 "not ported yet" (a seam another
// lane has not installed), a path declared only for other verbs is a 405 "method not
// allowed", and an undeclared path is a 404 `{"error": "not found"}`.
// Replies are synchronous unless `deferred` is set; then flush() delivers them in order and
// flush_newest_first() in reverse order (a stale reply arriving last).
class FakeTransport : public CaTransport {
 public:
  struct Sent {
    std::string verb;
    std::string path;
    std::string body;
  };

  void reply(const std::string& verb, const std::string& path, int status, const std::string& body) {
    replies_[verb + " " + path] = CaReply{status, body, {}};
  }
  void unreachable(const std::string& verb, const std::string& path) {
    replies_[verb + " " + path] = CaReply{0, {}, "Connection refused"};
  }
  // Declares a row of control's route table (path without query).
  void route(const std::string& verb, const std::string& path) { routes_.insert({verb, path}); }
  std::string not_ported_text = "not ported yet: servers_dir";

  void send(const std::string& verb, const std::string& path, const std::string& json_body,
            CaReplyFn done) override {
    sent.push_back({verb, path, json_body});
    CaReply out{404, R"({"error": "not found"})", {}};
    auto it = replies_.find(verb + " " + path);
    if (it == replies_.end()) {
      const auto q = path.find('?');
      if (q != std::string::npos) it = replies_.find(verb + " " + path.substr(0, q));
    }
    if (it != replies_.end()) {
      out = it->second;
    } else {
      const std::string bare = path.substr(0, path.find('?'));
      bool other_verb = false;
      for (const auto& [v, p] : routes_) {
        if (p != bare) continue;
        if (v == verb) {
          other_verb = false;
          out = CaReply{501, json_util::json_stringify(json_util::JsonValue(
                                 json_util::JsonObject{{"error", not_ported_text}})),
                        {}};
          break;
        }
        other_verb = true;
      }
      if (other_verb) out = CaReply{405, R"({"error": "method not allowed"})", {}};
    }
    if (deferred) {
      queue_.push_back([done, out] { done(out); });
    } else {
      done(out);
    }
  }

  void flush() {
    while (!queue_.empty()) {
      auto next = queue_.front();
      queue_.pop_front();
      next();
    }
  }

  // Delivers the queued replies newest first; replies they cause are then delivered in order.
  void flush_newest_first() {
    std::deque<std::function<void()>> batch;
    batch.swap(queue_);
    while (!batch.empty()) {
      auto next = batch.back();
      batch.pop_back();
      next();
    }
    flush();
  }

  size_t count(const std::string& verb, const std::string& path_prefix) const {
    size_t n = 0;
    for (const auto& s : sent) {
      if (s.verb == verb && s.path.rfind(path_prefix, 0) == 0) ++n;
    }
    return n;
  }

  const Sent* last(const std::string& verb, const std::string& path_prefix) const {
    for (auto it = sent.rbegin(); it != sent.rend(); ++it) {
      if (it->verb == verb && it->path.rfind(path_prefix, 0) == 0) return &*it;
    }
    return nullptr;
  }

  bool deferred = false;
  std::vector<Sent> sent;

 private:
  std::map<std::string, CaReply> replies_;
  std::set<std::pair<std::string, std::string>> routes_;
  std::deque<std::function<void()>> queue_;
};

// The recorded outputs of one golden fixture file (fixtures/golden/<area>/<command>.json),
// re-serialised, in file order. Both layouts are read: {"cases": [...]} and a bare list.
// Cases without "output" (recorded errors) are skipped. Empty when the file is missing.
inline std::vector<std::string> golden_outputs(const std::string& relative) {
  std::vector<std::string> out;
#ifdef CA_GOLDEN_DIR
  std::ifstream in(std::string(CA_GOLDEN_DIR) + "/" + relative);
  if (!in) return out;
  std::stringstream buffer;
  buffer << in.rdbuf();
  json_util::JsonValue root;
  if (!json_util::json_parse(buffer.str(), root)) return out;
  const json_util::JsonArray* cases = root.as_array();
  if (!cases) {
    const auto* inner = root.find("cases");
    cases = inner ? inner->as_array() : nullptr;
  }
  if (!cases) return out;
  for (const auto& c : *cases) {
    if (const auto* output = c.find("output")) out.push_back(json_util::json_stringify(*output));
  }
#else
  (void)relative;
#endif
  return out;
}

}  // namespace rp::dashboard::ca_overview_ops::test
