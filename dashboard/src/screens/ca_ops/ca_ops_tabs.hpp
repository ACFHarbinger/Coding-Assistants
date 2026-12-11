#pragma once

// The five tabs of the ca-ops screen. Each tab sends through the screen's CaTransport and
// shows a failure in its own notice line, so one overseer-only tab (System, quotas,
// Scorecard) refusing a partner does not blank the others.

#include <QCheckBox>
#include <QComboBox>
#include <QDoubleSpinBox>
#include <QLabel>
#include <QLineEdit>
#include <QPlainTextEdit>
#include <QProgressBar>
#include <QPushButton>
#include <QTableWidget>
#include <QTimer>
#include <QWidget>

#include <optional>
#include <string>
#include <vector>

#include "screens/ca_ops/ca_ops_core.hpp"

namespace rp::dashboard::ca_overview_ops {

// Sizes a table to its header and rows (at most `max_rows`, at least one), so a short list
// leaves no empty pane under it. Call after filling it.
void fit_table_rows(QTableWidget* table, int max_rows);

// The notice line every tab has: muted text, or an error in the theme's error colour.
class OpsTabBase : public QWidget {
  Q_OBJECT

 public:
  OpsTabBase(CaTransport* transport, QWidget* parent);
  virtual void refresh() = 0;
  QLabel* notice() const { return notice_; }
  // The tone of the notice shown now; kNormal while it is hidden.
  Tone notice_tone() const { return notice_tone_; }

 protected:
  void set_notice(const std::string& text, Tone tone = Tone::kMuted);
  CaTransport* transport_;
  QLabel* notice_ = nullptr;
  Tone notice_tone_ = Tone::kNormal;
};

// ---- System --------------------------------------------------------------------------------

class OpsSystemTab : public OpsTabBase {
  Q_OBJECT

 public:
  OpsSystemTab(CaTransport* transport, QWidget* parent);
  void refresh() override;
  // Polls every `interval_ms` while on; a tick is skipped while a request is in flight or
  // the tab is hidden.
  void set_polling(bool on, int interval_ms = 3000);
  void show_snapshot(const SystemSnapshot& snapshot);

  QLabel* cpu_value() const { return cpu_value_; }
  QLabel* memory_value() const { return mem_value_; }
  QProgressBar* memory_bar() const { return mem_bar_; }
  QTableWidget* cores_table() const { return cores_table_; }
  QTableWidget* disks_table() const { return disks_table_; }
  QTableWidget* gpus_table() const { return gpus_table_; }
  QWidget* gpus_card() const { return gpus_card_; }
  QLabel* gpu_label() const { return gpu_label_; }
  QTableWidget* processes_table() const { return procs_table_; }
  QTimer* poll_timer() const { return timer_; }

 private:
  bool in_flight_ = false;
  std::optional<SystemSnapshot> previous_;
  QTimer* timer_ = nullptr;
  QLabel* cpu_value_ = nullptr;
  QLabel* cpu_sub_ = nullptr;
  QLabel* mem_value_ = nullptr;
  QProgressBar* mem_bar_ = nullptr;
  QLabel* mem_sub_ = nullptr;
  QLabel* swap_sub_ = nullptr;
  QLabel* swap_value_ = nullptr;
  QProgressBar* swap_bar_ = nullptr;
  QLabel* gpu_value_ = nullptr;
  QLabel* gpu_label_ = nullptr;
  QTableWidget* cores_table_ = nullptr;
  QTableWidget* disks_table_ = nullptr;
  QTableWidget* gpus_table_ = nullptr;
  QWidget* gpus_card_ = nullptr;  // hidden without GPUs: the GPU card above says why
  QTableWidget* procs_table_ = nullptr;
};

// ---- Usage ---------------------------------------------------------------------------------

class OpsUsageTab : public OpsTabBase {
  Q_OBJECT

 public:
  OpsUsageTab(CaTransport* transport, QWidget* parent);
  void refresh() override;   // agents + budgets, health, and quotas
  void refresh_budgets();
  void refresh_quotas();     // GET /ca/providers/quotas (runs provider probes)
  void refresh_health();
  void refresh_selected_quota();
  void set_budget();
  void record_usage();
  void resume_selected();

  QComboBox* agent_box() const { return agent_box_; }
  QDoubleSpinBox* limit_spin() const { return limit_spin_; }
  QDoubleSpinBox* amount_spin() const { return amount_spin_; }
  const std::vector<QLabel*>& kpi_values() const { return kpi_values_; }
  QTableWidget* budgets_table() const { return budgets_table_; }
  QTableWidget* quotas_table() const { return quotas_table_; }
  QTableWidget* health_table() const { return health_table_; }
  QLabel* quota_notice() const { return quota_notice_; }
  QLabel* health_notice() const { return health_notice_; }

 private:
  void show_budgets();
  void show_quotas();
  void show_kpis();
  void post_budget(const std::string& path, const std::string& body, const std::string& done);
  std::string selected_budget_agent() const;

  std::vector<std::string> agent_ids_;
  std::vector<BudgetRow> budgets_;
  std::vector<QuotaRow> quotas_;
  int budget_generation_ = 0;
  QComboBox* agent_box_ = nullptr;
  QDoubleSpinBox* limit_spin_ = nullptr;
  QDoubleSpinBox* amount_spin_ = nullptr;
  std::vector<QLabel*> kpi_values_;
  std::vector<QLabel*> kpi_subs_;
  QTableWidget* budgets_table_ = nullptr;
  QTableWidget* quotas_table_ = nullptr;
  QTableWidget* health_table_ = nullptr;
  QLabel* quota_notice_ = nullptr;
  QLabel* health_notice_ = nullptr;
};

// ---- Tools ---------------------------------------------------------------------------------

class OpsToolsTab : public OpsTabBase {
  Q_OBJECT

 public:
  OpsToolsTab(CaTransport* transport, QWidget* parent);
  void refresh() override;  // fills the workspace from /ca/workspaces when blank, then loads
  void load();              // creative tools, external MCP, client servers
  void load_tools();        // tools of the selected client server
  void run_tool();

  QLineEdit* workspace_edit() const { return workspace_edit_; }
  QTableWidget* creative_table() const { return creative_table_; }
  QLabel* creative_notice() const { return creative_notice_; }
  QTableWidget* external_table() const { return external_table_; }
  QLabel* external_notice() const { return external_notice_; }
  QComboBox* server_box() const { return server_box_; }
  QComboBox* tool_box() const { return tool_box_; }
  QLabel* client_notice() const { return client_notice_; }
  QPlainTextEdit* arguments_edit() const { return args_edit_; }
  QPlainTextEdit* result_view() const { return result_view_; }
  QPushButton* run_button() const { return run_btn_; }

 private:
  void select_tool(int index);
  // Empties every section (tables, servers, tools, arguments, result) and turns Run off, so
  // nothing from an earlier workspace stays on screen or can be run.
  void clear_sections();

  std::vector<McpServer> servers_;
  std::vector<McpTool> tools_;
  // Bumped by every load() and load_tools(): a reply for an older workspace or server is
  // dropped, so a slow reply never overwrites a newer one.
  int load_generation_ = 0;
  int tools_generation_ = 0;
  QLineEdit* workspace_edit_ = nullptr;
  QTableWidget* creative_table_ = nullptr;
  QLabel* creative_notice_ = nullptr;
  QTableWidget* external_table_ = nullptr;
  QLabel* external_notice_ = nullptr;
  QComboBox* server_box_ = nullptr;
  QComboBox* tool_box_ = nullptr;
  QLabel* tool_description_ = nullptr;
  QLabel* client_notice_ = nullptr;
  QPlainTextEdit* args_edit_ = nullptr;
  QPlainTextEdit* result_view_ = nullptr;
  QPushButton* run_btn_ = nullptr;
};

// ---- Wakes ---------------------------------------------------------------------------------

class OpsWakesTab : public OpsTabBase {
  Q_OBJECT

 public:
  OpsWakesTab(CaTransport* transport, QWidget* parent);
  void refresh() override;  // agents, wakes, policy
  void request_wake();
  void resolve_selected(const std::string& status);  // delivered or cancelled
  void save_policy();

  QComboBox* target_box() const { return target_box_; }
  QLineEdit* reason_edit() const { return reason_edit_; }
  QCheckBox* pending_only_box() const { return pending_only_; }
  QCheckBox* gate_box() const { return gate_box_; }
  QCheckBox* auto_wake_box() const { return auto_box_; }
  QTableWidget* wakes_table() const { return wakes_table_; }

 private:
  void load_wakes();
  void show_wakes();

  std::vector<WakeRow> wakes_;
  int wakes_generation_ = 0;
  QComboBox* target_box_ = nullptr;
  QLineEdit* reason_edit_ = nullptr;
  QCheckBox* pending_only_ = nullptr;
  QCheckBox* gate_box_ = nullptr;
  QCheckBox* auto_box_ = nullptr;
  QTableWidget* wakes_table_ = nullptr;
};

// ---- Scorecard -----------------------------------------------------------------------------

class OpsScorecardTab : public OpsTabBase {
  Q_OBJECT

 public:
  OpsScorecardTab(CaTransport* transport, QWidget* parent);
  void refresh() override;
  void show_scorecard(const Scorecard& card);

  QLabel* summary_label() const { return summary_; }
  QTableWidget* agents_table() const { return agents_table_; }
  QTableWidget* probes_table() const { return probes_table_; }
  QTableWidget* harnesses_table() const { return harness_table_; }
  QTableWidget* providers_table() const { return providers_table_; }
  QLabel* providers_empty() const { return providers_empty_; }
  QTableWidget* reviewers_table() const { return reviewers_table_; }
  QLabel* reviewers_empty() const { return reviewers_empty_; }

 private:
  int generation_ = 0;
  QLabel* summary_ = nullptr;
  QTableWidget* agents_table_ = nullptr;
  QTableWidget* probes_table_ = nullptr;
  QTableWidget* harness_table_ = nullptr;
  QTableWidget* providers_table_ = nullptr;
  QLabel* providers_empty_ = nullptr;  // shown instead of the table when there are none
  QTableWidget* reviewers_table_ = nullptr;
  QLabel* reviewers_empty_ = nullptr;
};

}  // namespace rp::dashboard::ca_overview_ops
