// Live POSIX loopback HTTP integration test for Tasks (#222) against a real
// local control server (control/src/dashboard/overseer/tasks.py + notes.py).
//
// Creates a real markdown note task with ```ask blocks via POST /tasks, fetches
// GET /tasks, saves draft answers via PUT /tasks/<id>/answers (submit=false),
// submits answers (submit=true -> verifies server marks task done & stores all
// 6 question types), and patches status/read via PATCH /tasks/<id>.

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cstdlib>
#include <cstring>
#include <iostream>
#include <sstream>
#include <string>

#include "core/json/json_lite.hpp"
#include "screens/tasks/tasks_model.hpp"

using namespace rp::dashboard::tasks;

namespace {

struct HttpResp {
  int status = 0;
  std::string body;
};

HttpResp http_request(const std::string& host,
                      int port,
                      const std::string& method,
                      const std::string& path,
                      const std::string& body = "") {
  int fd = ::socket(AF_INET, SOCK_STREAM, 0);
  if (fd < 0) {
    std::cerr << "socket() failed\n";
    std::exit(1);
  }
  sockaddr_in addr{};
  addr.sin_family = AF_INET;
  addr.sin_port = htons(static_cast<uint16_t>(port));
  if (::inet_pton(AF_INET, host.c_str(), &addr.sin_addr) != 1) {
    ::close(fd);
    std::cerr << "inet_pton failed\n";
    std::exit(1);
  }
  if (::connect(fd, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) != 0) {
    ::close(fd);
    std::cerr << "connect() failed to " << host << ":" << port << "\n";
    std::exit(1);
  }

  std::ostringstream req;
  req << method << " " << path << " HTTP/1.1\r\n"
      << "Host: " << host << ":" << port << "\r\n"
      << "Connection: close\r\n";
  if (!body.empty()) {
    req << "Content-Type: application/json\r\n"
        << "Content-Length: " << body.size() << "\r\n";
  }
  req << "\r\n" << body;
  const std::string raw_req = req.str();
  size_t sent = 0;
  while (sent < raw_req.size()) {
    ssize_t n = ::send(fd, raw_req.data() + sent, raw_req.size() - sent, 0);
    if (n <= 0) break;
    sent += static_cast<size_t>(n);
  }

  std::string raw_resp;
  char buf[4096];
  while (true) {
    ssize_t n = ::recv(fd, buf, sizeof(buf), 0);
    if (n <= 0) break;
    raw_resp.append(buf, static_cast<size_t>(n));
  }
  ::close(fd);

  HttpResp out;
  size_t hdr_end = raw_resp.find("\r\n\r\n");
  if (hdr_end == std::string::npos) return out;
  std::string status_line = raw_resp.substr(0, raw_resp.find("\r\n"));
  size_t sp1 = status_line.find(' ');
  if (sp1 != std::string::npos) {
    out.status = std::atoi(status_line.c_str() + sp1 + 1);
  }
  out.body = raw_resp.substr(hdr_end + 4);
  return out;
}

void expect(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main(int argc, char** argv) {
  std::string host = "127.0.0.1";
  int port = 18881;
  for (int i = 1; i + 1 < argc; ++i) {
    if (std::string(argv[i]) == "--host") host = argv[++i];
    else if (std::string(argv[i]) == "--port") port = std::atoi(argv[++i]);
  }

  // 1. Create a real note task with inline ```ask blocks covering all 6 question types.
  const std::string markdown =
      "# Native Dashboard Decision\n\n"
      "```ask\n"
      "[\n"
      "  {\"id\":\"q_single\",\"type\":\"single\",\"prompt\":\"Toolkit\",\"options\":[\"Qt 6\",\"GTK 4\"],\"other\":true},\n"
      "  {\"id\":\"q_multi\",\"type\":\"multi\",\"prompt\":\"Screens\",\"options\":[\"Tasks\",\"Overview\",\"Jobs\",\"Library\"],\"other\":true},\n"
      "  {\"id\":\"q_text\",\"type\":\"text\",\"prompt\":\"Details\",\"required\":false},\n"
      "  {\"id\":\"q_short\",\"type\":\"short\",\"prompt\":\"Tagline\"},\n"
      "  {\"id\":\"q_scale\",\"type\":\"scale\",\"prompt\":\"Confidence\",\"min\":1,\"max\":5,\"low_label\":\"Low\",\"high_label\":\"High\"},\n"
      "  {\"id\":\"q_yesno\",\"type\":\"yesno\",\"prompt\":\"Approve?\"}\n"
      "]\n"
      "```\n";

  rp::dashboard::json_lite::Value create_body = rp::dashboard::json_lite::Value::object({
      {"title", rp::dashboard::json_lite::Value::string("Round 2 Live Ask Test")},
      {"description", rp::dashboard::json_lite::Value::string("Verify all 6 ask block types live")},
      {"where", rp::dashboard::json_lite::Value::string("Tasks")},
      {"created_by", rp::dashboard::json_lite::Value::string("gemini-2")},
      {"markdown", rp::dashboard::json_lite::Value::string(markdown)},
  });

  auto created_resp = http_request(host, port, "POST", "/tasks", rp::dashboard::json_lite::dump(create_body));
  expect(created_resp.status == 201 || created_resp.status == 200,
         "POST /tasks failed: HTTP " + std::to_string(created_resp.status) + " " + created_resp.body);

  Task created;
  expect(parse_task_json(created_resp.body, created), "parse created task");
  expect(created.doc.has_value() && created.doc->questions.size() == 6, "created task has 6 questions");

  // 2. GET /tasks and confirm task is listed as pending + unread.
  auto list_resp = http_request(host, port, "GET", "/tasks");
  expect(list_resp.status == 200, "GET /tasks status 200");
  TaskList list;
  expect(parse_task_list_json(list_resp.body, list), "parse GET /tasks");
  expect(list.pending >= 1 && list.unread >= 1, "at least 1 pending & unread task");

  // 3. Autosave draft (submit=false) with partial answers.
  std::map<std::string, AnswerValue> vals;
  vals["q_single"] = AnswerValue::make_single(kOtherChoice, "Qt 6 Widgets + libmpv");
  vals["q_multi"] = AnswerValue::make_multi({"Tasks", "Overview"}, "extra");
  auto draft_resp = http_request(host, port, "PUT", "/tasks/" + created.id + "/answers",
                                 build_answers_payload(*created.doc, vals, false));
  expect(draft_resp.status == 200, "PUT draft answers HTTP 200: " + draft_resp.body);
  Task after_draft;
  expect(parse_task_json(draft_resp.body, after_draft), "parse draft response");
  expect(after_draft.status == TaskStatus::Pending, "still pending after draft save");
  expect(after_draft.answers && after_draft.answers->saved_at.has_value() &&
             !after_draft.answers->submitted_at.has_value(),
         "saved_at set, submitted_at still null");

  // 4. Fill remaining required answers and submit (submit=true).
  vals["q_text"] = AnswerValue::make_text("Looks great.", false);
  vals["q_short"] = AnswerValue::make_text("Ship native dashboard", true);
  vals["q_scale"] = AnswerValue::make_scale(5);
  vals["q_yesno"] = AnswerValue::make_yesno("yes");
  auto sub_resp = http_request(host, port, "PUT", "/tasks/" + created.id + "/answers",
                               build_answers_payload(*created.doc, vals, true));
  expect(sub_resp.status == 200, "PUT submit answers HTTP 200: " + sub_resp.body);
  Task after_sub;
  expect(parse_task_json(sub_resp.body, after_sub), "parse submitted response");
  expect(after_sub.status == TaskStatus::Done, "submit transitions open task to done");
  expect(after_sub.answers && after_sub.answers->submitted_at.has_value(), "submitted_at set");
  expect(after_sub.answers->values.size() == 6, "all 6 answers round-tripped");

  // 5. Reopen via PATCH /tasks/<id>.
  auto patch_resp = http_request(host, port, "PATCH", "/tasks/" + created.id,
                                 build_patch_task_payload(TaskStatus::Pending, "Reopened in live test", true));
  expect(patch_resp.status == 200, "PATCH reopen HTTP 200: " + patch_resp.body);
  Task reopened;
  expect(parse_task_json(patch_resp.body, reopened), "parse reopened task");
  expect(reopened.status == TaskStatus::Pending && !reopened.is_unread(), "reopened & read");

  std::cout << "tasks_live_test: ALL 5 LIVE CONTROL-SERVER CHECKS PASS\n";
  return 0;
}
