#pragma once

// Qt-free model for the Research screen (round 11l): research journals
// (docs/design/journals/*.md as parsed by the control server), experiment
// runs under the research runs root, and the launch / append forms.
// The JSON shapes follow the shared research API contract (GET/POST
// /research/journals..., /research/runs...). Everything here is pure C++17 so
// ctest can cover parsing, filtering, sorting, colouring and validation
// without Qt.

#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace rp::dashboard::research {

// ---------------------------------------------------------------------------
// Journals
// ---------------------------------------------------------------------------

// The verdicts the journal format allows, in display order. `locked` is the
// overseer's call; the add-result form shows it only with that note.
const std::vector<std::string>& allowed_verdicts();
bool is_allowed_verdict(std::string_view verdict);

struct JournalSummary {
  std::string id;
  std::string title;
  std::string pipeline;
  std::string status;  // active | paused | closed (free text from front matter)
  std::string baseline;
  std::string candidate;  // empty when null
  std::string updated;
  std::string path;
  int rows = 0;
  int errors = 0;
};

struct JournalSection {
  std::string heading;
  std::string anchor;
  int level = 2;
  std::string markdown;
};

// One DEV or EVAL cell. `present` is false when the cell is "—" (JSON null).
struct ScoreCell {
  bool present = false;
  std::optional<double> value;
  std::optional<double> delta;
  std::string text;  // raw cell text (may carry ** and backticks)
};

struct ExperimentRow {
  std::string id;
  std::string base;
  std::string shots;
  std::string change;
  ScoreCell dev;
  ScoreCell eval;
  std::string verdict;       // first allowed word, or empty
  std::string verdict_text;  // whole cell
  std::string run;
  // Filled from the owning session when flattened.
  std::string session_date;
  std::string session_title;
  std::string session_anchor;
};

struct JournalSession {
  std::string date;
  std::string title;
  std::string anchor;
  std::string narrative;
  std::vector<ExperimentRow> rows;
};

struct JournalError {
  int line = 0;
  std::string message;
};

struct JournalDetail {
  std::string id;
  std::string path;
  std::vector<std::pair<std::string, std::string>> front_matter;
  std::vector<JournalSection> sections;
  std::vector<JournalSession> sessions;
  std::vector<JournalError> errors;

  std::string front(std::string_view key) const;
  // Every row of every session, newest session first, with session fields set.
  std::vector<ExperimentRow> all_rows() const;
};

bool parse_journals_json(std::string_view json, std::vector<JournalSummary>& out,
                         std::string* error = nullptr);
bool parse_journal_detail_json(std::string_view json, JournalDetail& out,
                               std::string* error = nullptr);

// Removes markdown emphasis (** and __ and single *), and backticks.
std::string strip_markdown_inline(std::string_view text);
// True when the cell text is wrapped in ** … ** (bold in the journal).
bool is_bold_cell(std::string_view text);

// --- table filter / sort -----------------------------------------------------

struct RowFilter {
  std::string verdict;  // empty = any
  std::string shots;    // empty = any; "all" = exactly all; else substring (case-insensitive)
  std::string base;     // empty = any; exact (case-insensitive)
  std::string text;     // empty = any; substring over id/change/run/verdict/session
};

bool row_matches(const ExperimentRow& row, const RowFilter& filter);
std::vector<ExperimentRow> filter_rows(const std::vector<ExperimentRow>& rows,
                                       const RowFilter& filter);

enum class RowColumn {
  Session = 0,
  Id,
  Base,
  Shots,
  Change,
  Dev,
  Eval,
  Verdict,
  Run,
  Count
};
const char* row_column_label(RowColumn column);

// Stable sort. Numeric columns sort by value; missing scores sort last in both
// directions. Session sorts by date then by original order.
void sort_rows(std::vector<ExperimentRow>& rows, RowColumn column, bool ascending);

// Distinct non-empty bases in first-seen order.
std::vector<std::string> distinct_bases(const std::vector<ExperimentRow>& rows);

// --- colouring decisions -----------------------------------------------------

enum class DeltaTone { None, Neutral, Positive, Negative };
DeltaTone delta_tone(std::optional<double> delta);
DeltaTone delta_tone(const ScoreCell& cell);

enum class RowHighlight { None, Keep, Candidate, Locked };
RowHighlight row_highlight(std::string_view verdict);

// Status chip tone for a journal status.
enum class StatusTone { Active, Paused, Closed, Other };
StatusTone journal_status_tone(std::string_view status);

// Signed delta text with a Unicode minus, e.g. "+0.0200" / "−0.0003".
std::string format_delta(double delta, int decimals = 4);
std::string format_score(double value, int decimals = 4);

// --- append forms ------------------------------------------------------------

struct AddRowForm {
  std::string session_anchor;  // empty = newest session
  std::string id;
  std::string base;
  std::string shots;
  std::string change;
  std::string dev;   // empty -> "—"
  std::string eval;  // empty -> "—"
  std::string verdict;
  std::string run;
};

// Returns an empty string when valid, otherwise a plain-language error.
// `existing_ids` lets the form catch a duplicate before the server's 409.
std::string validate_add_row(const AddRowForm& form,
                             const std::vector<std::string>& existing_ids = {});
std::string add_row_body_json(const AddRowForm& form);

struct NewSessionForm {
  std::string date;  // YYYY-MM-DD
  std::string title;
  std::string narrative;
};

std::string validate_new_session(const NewSessionForm& form);
std::string new_session_body_json(const NewSessionForm& form);

// Extracts {"error": "..."} from a server error body, or empty.
std::string server_error_message(std::string_view body);

// ---------------------------------------------------------------------------
// Runs
// ---------------------------------------------------------------------------

// The eight dev shots in sorted-frame order (contract: shot i -> dev/sfw[i]).
const std::vector<std::string>& dev_shots();
const std::vector<int>& run_seeds();  // {101, 202}

struct ScoreTriple {
  bool present = false;
  std::optional<double> base;
  std::optional<double> value;
  std::optional<double> delta;
};

struct RunSummary {
  std::string name;
  std::string agent;
  std::string change;
  std::string shots;
  std::string base;
  int64_t mtime = 0;
  ScoreTriple dev;
  ScoreTriple eval;
  int n_images = 0;
  int sfw_checked = 0;
  int sfw_total = 0;
  bool has_sfw_note = false;
};

bool parse_runs_json(std::string_view json, std::vector<RunSummary>& out,
                     std::string* root = nullptr, std::string* error = nullptr);

// Warning badge: unchecked images or an SFW note.
bool run_needs_attention(const RunSummary& run);

// Agent filter values: distinct agents (from the `agent` field, or the
// `_agent_<x>_` name prefix), sorted. Runs without an agent are "(other)".
std::vector<std::string> run_agents(const std::vector<RunSummary>& runs);
std::string run_agent_of(const RunSummary& run);

struct RunFilter {
  std::string agent;  // empty = any; "(other)" = runs without an agent
  std::string text;   // substring over name / change / base (case-insensitive)
};
std::vector<RunSummary> filter_runs(const std::vector<RunSummary>& runs, const RunFilter& filter);
// Newest first by mtime, name as tiebreak.
void sort_runs_newest_first(std::vector<RunSummary>& runs);

struct MetricPair {
  std::optional<double> base;
  std::optional<double> value;
};

struct RunDetail {
  std::string name;
  std::string change;
  std::string base;
  std::string shots;        // "all" or a comma list (empty when unknown)
  std::string config_json;  // pretty-ish dump of the config object
  // split ("dev"/"eval") -> metric -> pair, metrics in server order.
  std::map<std::string, std::vector<std::pair<std::string, MetricPair>>> scores;
  std::map<std::string, std::map<std::string, double>> shot_deltas;  // split -> file -> delta
  std::vector<std::string> images;
  std::vector<std::string> full16;
  std::vector<std::string> base_images;
  std::vector<std::pair<std::string, std::string>> og;  // shot -> relpath
  std::map<std::string, bool> sfw;
  std::vector<std::string> notes;
  std::vector<std::string> graphs;  // graphs/<shot>_s<seed>.json written by the runner

  std::optional<MetricPair> metric(std::string_view split, std::string_view name) const;
  std::optional<double> shot_delta(std::string_view split, std::string_view file) const;
};

bool parse_run_detail_json(std::string_view json, RunDetail& out, std::string* error = nullptr);

// Metric display order: composite first, then the four components, then any
// extra metric the scorer reports.
std::vector<std::string> metric_order(const RunDetail& detail);
// cel_low_zdist enters the composite with a minus sign, so a drop is good.
bool metric_higher_is_better(std::string_view metric);
// Delta tone for a metric change, inverted for lower-is-better metrics.
DeltaTone metric_delta_tone(std::string_view metric, std::optional<double> delta);

// Where an image for the run comes from.
enum class ImageSet { None, Run, Full16, Base, Og };
const char* image_set_param(ImageSet set);

struct ImageRef {
  ImageSet set = ImageSet::None;
  std::string file;  // file name (or shot name for Og)
};

// The run's own image for shot+seed: newly rendered (`images`) first, then the
// scored full16 overlay (base image reused for an untouched shot).
ImageRef run_image_for(const RunDetail& run, std::string_view shot, int seed);
ImageRef base_image_for(const RunDetail& run, std::string_view shot, int seed);
ImageRef og_image_for(const RunDetail& run, std::string_view shot);
std::string shot_file(std::string_view shot, int seed);

// Shots to show: dev shots that appear in og or any image list, in canonical
// order, then any other shot found in the og map.
std::vector<std::string> shots_for(const RunDetail& run);

// Image route path for a run: /research/runs/<name>/image?file=…&set=…
std::string image_route(std::string_view run_name, const ImageRef& ref);
std::string url_encode_component(std::string_view text);

std::string sfw_put_body_json(const std::map<std::string, bool>& checks);

// --- launch -----------------------------------------------------------------

struct LaunchForm {
  std::string name;   // short experiment name, e.g. g_cfg30b
  std::string agent;  // e.g. claude
  std::string base;   // base run directory
  std::string shots;  // "all" or comma list of dev shots
  std::string edit;   // python edit expression for the helper
};

// The run directory the helper will create: _agent_<agent>_<name>.
std::string launch_run_dir(const LaunchForm& form);
std::string normalize_shots(std::string_view shots);
std::string validate_launch(const LaunchForm& form,
                            const std::vector<std::string>& existing_runs = {});
std::string launch_body_json(const LaunchForm& form);

struct LaunchJob {
  std::string id;
  std::string status;
  std::string name;
  std::vector<std::string> log_tail;
  std::optional<int64_t> started;
  std::optional<int64_t> ended;
  ScoreTriple result_dev;
  ScoreTriple result_eval;
  bool has_result = false;
};

// Accepts {"job": {...}} or the bare job object.
bool parse_job_json(std::string_view json, LaunchJob& out, std::string* error = nullptr);
// Accepts {"jobs": [...]} or a bare array.
bool parse_jobs_json(std::string_view json, std::vector<LaunchJob>& out,
                     std::string* error = nullptr);
bool job_is_terminal(std::string_view status);
// Plain-language launch error: 503 says ComfyUI is down.
std::string launch_error_text(int http_status, std::string_view body);

}  // namespace rp::dashboard::research
