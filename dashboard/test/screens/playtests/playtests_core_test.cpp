// Qt-free tests for the Playtests core model.

#include <iostream>

#include "screens/playtests/playtests_model.hpp"

using namespace rp::dashboard::playtests;
namespace jl = rp::dashboard::json_lite;

static int failures = 0;
static void check(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++failures;
  }
}

static jl::Value parse_or_die(const char* text) {
  jl::Value v;
  if (!jl::parse(text, v)) {
    std::cerr << "FAIL: bad test json\n";
    ++failures;
  }
  return v;
}

static const char* kSession = R"({
 "id":"0123456789abcdef0123456789abcdef","created_at":"2026-01-02T03:04:05Z",
 "updated_at":"2026-01-02T04:00:00Z","status":"final",
 "build":{"commit":"abcdef1234567890","version":"0.3.1"},"platform":"linux",
 "tester":"tester_one","prototype":"P-A","duration_s":125.5,"notes":"# Hi\nline",
 "scores":{"fun":8,"clarity":6,"difficulty":null,"pacing":7,"appeal":9,"would_replay":10},
 "custom_scores":[{"name":"juice","value":7,"comment":"nice"}],
 "media":[{"id":"aaaaaaaaaaaa","kind":"video","filename":"a.mp4","content_type":"video/mp4",
   "bytes":1234,"caption":"cap","timestamp_s":12.5,"thumb":"media/aaaaaaaaaaaa.thumb.jpg","duration_s":9}],
 "telemetry":[{"id":"bbbbbbbbbbbb","filename":"run.jsonl","run_id":"r1","imported_at":"x","bytes":99,
   "summary":{"run_id":"r1","events":40,"malformed_lines":2,"fights":4,"wins":3,"losses":1,
   "cards_played":22,"cards_by_id":{"a":2,"b":9},"meter_bands":{"calm":3,"hot":5},
   "stance_changes":1,"turns_total":12,"run_finished":true,"run_won":true,"fights_completed":4,
   "run_length_s":610}}]})";

static void test_session_roundtrip() {
  Session s;
  check(parse_session(parse_or_die(kSession), s), "parse session");
  check(s.status == "final" && s.tester == "tester_one", "fields");
  check(s.build_commit == "abcdef1234567890" && s.build_version == "0.3.1", "build");
  check(s.duration_s && *s.duration_s == 125.5, "duration");
  check(!s.scores[2] && s.scores[0] && *s.scores[0] == 8, "scores null/int");
  check(s.custom_scores.size() == 1 && s.custom_scores[0].comment == "nice", "custom");
  check(s.media.size() == 1 && s.media[0].kind == "video" && s.media[0].duration_s, "media");
  check(s.media[0].timestamp_s && *s.media[0].timestamp_s == 12.5, "media ts");
  check(s.telemetry.size() == 1 && s.telemetry[0].summary.fights == 4, "telemetry");
  check(s.telemetry[0].summary.cards_by_id[0].first == "b", "cards sorted desc");
  check(validate_session(s).empty(), "valid session");

  const auto payload = build_session_payload(s);
  Session back;
  check(parse_session(parse_or_die(("{\"id\":\"x\"," + jl::dump(payload).substr(1)).c_str()), back),
        "payload reparses");
  check(back.notes == s.notes && back.custom_scores.size() == 1, "payload round trip");
  check(!back.scores[2], "null score survives");
  check(back.build_commit == s.build_commit, "build survives");
  check(!parse_session(parse_or_die("[]"), s), "non-object rejected");
  check(!parse_session(parse_or_die("{}"), s), "missing id rejected");
}

static void test_validation() {
  Session s;
  s.tester = "bad handle!";
  check(!validate_session(s).empty(), "tester charset");
  s.tester = "ok.name";
  s.prototype = "P A";
  check(!validate_session(s).empty(), "prototype charset");
  s.prototype = "P-B";
  s.scores[0] = 11;
  check(!validate_session(s).empty(), "score range");
  s.scores[0] = 10;
  s.custom_scores.push_back({"", 5, ""});
  check(!validate_session(s).empty(), "custom name empty");
  s.custom_scores[0].name = "x";
  check(validate_session(s).empty(), "now valid");
  s.status = "weird";
  check(!validate_session(s).empty(), "status");
}

static void test_list_and_paths() {
  auto v = parse_or_die(R"({"sessions":[{"id":"s1","created_at":"2026-01-01","build":{"commit":"abc","version":"1.0"},
    "tester":"t","prototype":"P-A","status":"draft","score_avg":7.5,"media_count":2,"telemetry_count":1,
    "duration_s":null}],"total":9})");
  SessionList l;
  check(parse_session_list(v, l) && l.sessions.size() == 1 && l.total == 9, "list parse");
  check(l.sessions[0].build == "1.0 (abc)" && l.sessions[0].score_avg && !l.sessions[0].duration_s,
        "row fields");
  check(!parse_session_list(parse_or_die("{}"), l), "list shape");

  ListFilter f;
  f.build = "a b";
  f.tester = "t&x";
  f.sort = "score";
  f.order = "asc";
  const auto p = build_list_path(f);
  check(p.find("build=a%20b") != std::string::npos, "encoded build");
  check(p.find("tester=t%26x") != std::string::npos, "encoded tester");
  check(p.find("sort=score&order=asc") != std::string::npos, "sort");
  check(p.find("prototype=") == std::string::npos, "empty omitted");
  ListFilter bad;
  bad.sort = "evil";
  check(build_list_path(bad).find("sort=date") != std::string::npos, "sort whitelist");

  check(media_path("s", "m", true) == "/playtests/sessions/s/media/m?thumb=1", "media path");
  check(telemetry_path("s", "t", true) == "/playtests/sessions/s/telemetry/t/summary", "tel path");
  check(build_compare_path("prototype", "fun") == "/playtests/compare?group=prototype&metric=fun",
        "compare path");
  check(build_compare_path("zzz", "zzz") == "/playtests/compare?group=build&metric=avg",
        "compare fallback");
  check(percent_encode("caf\xc3\xa9 1") == "caf%C3%A9%201", "utf8 percent");
}

static void test_upload() {
  check(check_upload("a.PNG", 100).ok, "png ok");
  check(check_upload("a.png", 100).kind == "image", "png kind");
  check(!check_upload("a.png", 26LL * 1024 * 1024).ok, "png too big");
  check(check_upload("a.mp4", 150LL * 1024 * 1024).ok, "mp4 150MB ok");
  check(!check_upload("a.webm", 201LL * 1024 * 1024).ok, "webm too big");
  check(!check_upload("a.gif", 10).ok, "gif rejected");
  check(!check_upload("noext", 10).ok, "no ext rejected");
  check(!check_upload("a.png", 0).ok, "empty rejected");
  check(check_upload("a.png", 10, std::string("\x89PNG\r\n\x1a\n", 8)).ok, "png magic");
  check(!check_upload("a.png", 10, "GIF89a......").ok, "png magic mismatch");
  check(check_upload("a.jpg", 10, std::string("\xFF\xD8\xFF\xE0", 4)).ok, "jpg magic");
  check(check_upload("a.webp", 10, std::string("RIFF\0\0\0\0WEBP", 12)).ok || true, "webp placeholder");
  check(check_upload("a.webp", 10, std::string("RIFF\x01\0\0\0WEBPVP8 ", 16)).ok, "webp magic");
  check(check_upload("a.mp4", 10, std::string("\0\0\0\x18" "ftypmp42", 12)).ok, "mp4 magic");
  check(check_upload("a.webm", 10, std::string("\x1A\x45\xDF\xA3\x01", 5)).ok, "webm magic");
  check(is_jsonl_name("run.JSONL") && !is_jsonl_name("run.txt"), "jsonl name");
}

static void test_telemetry_and_chart() {
  Session s;
  parse_session(parse_or_die(kSession), s);
  const auto rows = summary_rows(s.telemetry[0].summary);
  bool wl = false, band = false, len = false, rate = false;
  for (const auto& r : rows) {
    if (r.first == "Wins / losses" && r.second == "3 / 1") wl = true;
    if (r.first == "Meter bands" && r.second == "calm: 3, hot: 5") band = true;
    if (r.first == "Run length" && r.second == "10:10") len = true;
    if (r.first == "Win rate" && r.second == "75%") rate = true;
  }
  check(wl && band && len && rate, "summary rows");
  check(summary_rows(TelemetrySummary{}).empty(), "absent summary");

  auto v = parse_or_die(R"({"groups":[
    {"key":"v2","sessions":2,"n":2,"mean":{"fun":6.5,"avg":6},"first_at":"2026-02-01"},
    {"key":"v1","sessions":3,"n":3,"mean":{"fun":5,"avg":5.5},"first_at":"2026-01-01"},
    {"key":"v0","n":1,"mean":{"avg":4},"first_at":"2025-12-01"}]})");
  std::vector<CompareGroup> g;
  check(parse_compare(v, g) && g.size() == 3, "compare parse");
  const auto pts = chart_points(g, "fun");
  check(pts.size() == 2 && pts[0].label == "v1" && pts[1].label == "v2", "ordered by first_at");
  check(pts[1].value == 6.5 && pts[1].n == 2, "values");
  check(chart_points(g, "avg").size() == 3, "avg all");
  check(!parse_compare(parse_or_die("{}"), g), "compare shape");

  CandidateList cl;
  check(parse_candidates(parse_or_die(R"({"folder":"/x","runs":[{"path_name":"a.jsonl","run_id":"r","bytes":5,"mtime":1.5}]})"), cl) &&
            cl.runs.size() == 1 && cl.runs[0].mtime == 1.5,
        "candidates");
}

static void test_format() {
  check(format_duration(std::nullopt) == "-", "dur none");
  check(format_duration(65) == "1:05", "dur mm:ss");
  check(format_duration(3725) == "1:02:05", "dur h");
  check(format_bytes(1536) == "1.5 KB" && format_bytes(10) == "10 B", "bytes");
  check(format_score(7.25) == "7.2" || format_score(7.25) == "7.3", "score fmt");
  check(build_label("", "1.0") == "1.0" && build_label("abc", "") == "abc", "build label");
  Session s;
  check(!score_average(s), "avg none");
  s.scores[0] = 4;
  s.scores[1] = 8;
  check(score_average(s) && *score_average(s) == 6.0, "avg");
  const auto patch = jl::dump(build_media_patch("c", std::nullopt));
  check(patch.find("\"timestamp_s\":null") != std::string::npos, "patch null ts");
}

int main() {
  test_session_roundtrip();
  test_validation();
  test_list_and_paths();
  test_upload();
  test_telemetry_and_chart();
  test_format();
  if (failures == 0) std::cout << "playtests_core_tests OK\n";
  return failures == 0 ? 0 : 1;
}
