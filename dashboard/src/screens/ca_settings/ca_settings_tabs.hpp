#pragma once

// The eleven tabs of the ca-settings screen (SettingsApp.tsx). Each tab loads its own routes,
// shows a failure in its own notice line (a 403 also reaches the screen's banner through
// forbidden()), and reloads itself after a write that worked. Writes are the overseer's, so a
// partner sees the server's 403 text in place of each tab's data.

#include <QCheckBox>
#include <QComboBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QSpinBox>
#include <QTableWidget>
#include <QVBoxLayout>
#include <QWidget>

#include <functional>
#include <map>
#include <string>
#include <vector>

#include "screens/ca_ops/ca_ops_core.hpp"
#include "screens/ca_settings/ca_settings_core.hpp"

namespace rp::dashboard::ca_settings {

// Which workspace the screen is looking at, and whether writes target it or the global scope.
struct SettingsScope {
  std::string root;        // the selected workspace path; "" for none
  bool workspace = false;  // true: workspace scope (needs a root)
  std::string target() const { return workspace ? root : std::string(); }
};

class SettingsTabBase : public QWidget {
  Q_OBJECT

 public:
  SettingsTabBase(CaTransport* transport, QWidget* parent);
  void set_scope(const SettingsScope& scope) { scope_ = scope; }
  const SettingsScope& scope() const { return scope_; }
  virtual void refresh() = 0;

  QLabel* notice() const { return notice_; }
  Tone notice_tone() const { return notice_tone_; }
  std::string notice_text() const;

 signals:
  void forbidden(const QString& text);  // a 403 arrived: the screen shows the server's text
  void changed();                       // a write worked: the audit drawer reloads

 protected:
  using OkFn = std::function<void(const std::string& body)>;
  // A load: dropped when refresh() ran again before the reply (generation_ moved on).
  void load(const std::string& path, const std::string& what, OkFn ok);
  // A write: on success `ok` runs and changed() is emitted; a failure goes to the notice.
  void write(const Request& request, const std::string& what, OkFn ok);
  void set_notice(const std::string& text, Tone tone = Tone::kMuted);
  // Shows a failed reply in the notice; true when it was a 403.
  bool fail(const CaReply& reply, const std::string& what);

  // The page inside the tab's scroll area; the notice is its first row.
  QVBoxLayout* page() const { return page_; }
  QWidget* page_widget() const { return page_widget_; }

  CaTransport* transport_;
  SettingsScope scope_;
  int generation_ = 0;

 private:
  QLabel* notice_ = nullptr;
  Tone notice_tone_ = Tone::kNormal;
  QVBoxLayout* page_ = nullptr;
  QWidget* page_widget_ = nullptr;
};

// ---- General ------------------------------------------------------------------------------

class GeneralTab : public SettingsTabBase {
  Q_OBJECT
 public:
  GeneralTab(CaTransport* transport, QWidget* parent);
  void refresh() override;
  void save();
  void clear();
  QLineEdit* default_workspace_edit() const { return edit_; }
  QPushButton* use_current_button() const { return use_current_; }

 private:
  QLineEdit* edit_ = nullptr;
  QPushButton* use_current_ = nullptr;
  QPushButton* clear_ = nullptr;
};

// ---- Workspace & sessions ----------------------------------------------------------------

class WorkspaceTab : public SettingsTabBase {
  Q_OBJECT
 public:
  WorkspaceTab(CaTransport* transport, QWidget* parent);
  void refresh() override;
  void save();
  QLineEdit* session_edit() const { return edit_; }
  QPushButton* pill() const { return pill_; }
  QPushButton* reset_button() const { return reset_; }

 private:
  void show(const EffectiveSettings& effective);
  QLineEdit* edit_ = nullptr;
  QPushButton* pill_ = nullptr;
  QPushButton* clear_ = nullptr;
  QPushButton* reset_ = nullptr;
  QLabel* scope_label_ = nullptr;
};

// ---- Agents & harnesses ------------------------------------------------------------------

class AgentsTab : public SettingsTabBase {
  Q_OBJECT
 public:
  AgentsTab(CaTransport* transport, QWidget* parent);
  void refresh() override;

  // Team profiles (/ca/agents) and permission roles (/ca/roles).
  void rename_selected();
  void save_team_role();
  void assign_selected_role(bool assign);
  // Provider profiles.
  void save_profile();
  void rename_profile();
  void delete_selected_profile();
  // Harnesses: one card per configured harness.
  void add_harness();

  QTableWidget* agents_table() const { return agents_table_; }
  QLineEdit* display_name_edit() const { return name_edit_; }
  QComboBox* team_role_box() const { return team_role_box_; }
  QTableWidget* roles_table() const { return roles_table_; }
  QComboBox* role_box() const { return role_box_; }
  QLabel* agent_roles_label() const { return agent_roles_label_; }
  QTableWidget* profiles_table() const { return profiles_table_; }
  QLineEdit* profile_name_edit() const { return profile_name_; }
  QComboBox* profile_provider_box() const { return profile_provider_; }
  QLineEdit* profile_model_edit() const { return profile_model_; }
  QComboBox* profile_secret_kind_box() const { return profile_secret_kind_; }
  QLineEdit* profile_secret_param_edit() const { return profile_secret_param_; }
  QLineEdit* profile_rename_edit() const { return profile_rename_; }
  QWidget* harness_list() const { return harness_list_; }
  QComboBox* new_harness_box() const { return new_harness_; }
  QLineEdit* new_harness_executable() const { return new_executable_; }
  // The model/effort/profile boxes of a harness card, for tests.
  QComboBox* harness_box(const std::string& harness, const std::string& key) const;
  QCheckBox* harness_check(const std::string& harness, const std::string& field) const;

 private:
  void show_agents();
  void show_roles();
  void show_profiles();
  void show_harnesses();
  void load_agent_roles();
  std::string selected_agent() const;
  std::string selected_profile() const;
  void harness_select(const HarnessRow& row, const std::string& key, const std::string& value);

  std::vector<AgentRow> agents_;
  std::vector<PermissionRole> roles_;
  std::vector<ProfileSnapshot> profiles_;
  std::vector<HarnessRow> harnesses_;
  std::map<std::string, HarnessCatalog> catalogs_;
  std::map<std::string, std::map<std::string, QWidget*>> harness_widgets_;

  QTableWidget* agents_table_ = nullptr;
  QLineEdit* name_edit_ = nullptr;
  QComboBox* team_role_box_ = nullptr;
  QTableWidget* roles_table_ = nullptr;
  QComboBox* role_box_ = nullptr;
  QLabel* agent_roles_label_ = nullptr;
  QTableWidget* profiles_table_ = nullptr;
  QLineEdit* profile_name_ = nullptr;
  QComboBox* profile_provider_ = nullptr;
  QLineEdit* profile_model_ = nullptr;
  QLineEdit* profile_base_url_ = nullptr;
  QComboBox* profile_secret_kind_ = nullptr;
  QLineEdit* profile_secret_param_ = nullptr;
  QLineEdit* profile_rename_ = nullptr;
  QWidget* harness_list_ = nullptr;
  QVBoxLayout* harness_layout_ = nullptr;
  QLabel* harness_empty_ = nullptr;
  QComboBox* new_harness_ = nullptr;
  QLineEdit* new_executable_ = nullptr;
};

// ---- Creative Tools and External MCP ------------------------------------------------------

class McpTab : public SettingsTabBase {
  Q_OBJECT
 public:
  // `family` is "creative" (CreativeToolsTab.tsx) or "external" (ExternalMcpTab.tsx).
  McpTab(const std::string& family, CaTransport* transport, QWidget* parent);
  void refresh() override;
  void reapply();
  void set_enabled(int row, bool enabled);
  void copy_codex_snippet();  // creative only

  QTableWidget* table() const { return table_; }
  QLabel* written_notice() const { return written_; }
  QPushButton* reapply_button() const { return reapply_; }
  QPushButton* snippet_button() const { return snippet_btn_; }
  QPlainTextEdit* snippet_view() const { return snippet_; }
  QLabel* workspace_label() const { return workspace_label_; }

 private:
  void show_creative(const ca_overview_ops::CreativeToolsStatus& status);
  void show_external(const ca_overview_ops::ExternalMcpStatus& status);
  void show_status(const std::string& body, bool reapply_notice);

  std::string family_;
  std::vector<std::string> keys_;
  bool filling_ = false;
  QLabel* workspace_label_ = nullptr;
  QTableWidget* table_ = nullptr;
  QLabel* written_ = nullptr;
  QPushButton* reapply_ = nullptr;
  QPushButton* snippet_btn_ = nullptr;
  QPlainTextEdit* snippet_ = nullptr;
};

// ---- Credentials -------------------------------------------------------------------------

class CredentialsTab : public SettingsTabBase {
  Q_OBJECT
 public:
  CredentialsTab(CaTransport* transport, QWidget* parent);
  void refresh() override;
  // Sends the typed value write-only, then empties the field (on success).
  void set_credential(const std::string& field_id);
  void clear_credential(const std::string& field_id);
  void link_selected_account();
  void unlink_selected_account();

  QLineEdit* value_edit(const std::string& field_id) const;
  QPushButton* source_pill(const std::string& field_id) const;
  QPushButton* save_button(const std::string& field_id) const;
  QPushButton* clear_button(const std::string& field_id) const;
  QTableWidget* accounts_table() const { return accounts_table_; }
  QLineEdit* account_label_edit() const { return account_label_; }

 private:
  struct Row {
    QPushButton* source = nullptr;  // the source pill: Keychain, File, Env Var, Not Set
    QLabel* updated = nullptr;
    QLabel* env = nullptr;
    QLineEdit* value = nullptr;
    QPushButton* save = nullptr;
    QPushButton* clear = nullptr;
    QLabel* error = nullptr;
  };
  void build_fields(const std::vector<CredentialField>& fields);
  void load_status(const std::string& field_id);
  void show_status(const std::string& field_id, const SecretStatus& status);
  void show_accounts();

  std::vector<CredentialField> fields_;
  std::map<std::string, Row> rows_;
  std::vector<LinkedAccount> accounts_;
  QWidget* fields_box_ = nullptr;
  QVBoxLayout* fields_layout_ = nullptr;
  QTableWidget* accounts_table_ = nullptr;
  QLineEdit* account_label_ = nullptr;
};

// ---- Sync --------------------------------------------------------------------------------

class SyncTab : public SettingsTabBase {
  Q_OBJECT
 public:
  SyncTab(CaTransport* transport, QWidget* parent);
  void refresh() override;
  void preview();
  void start(const std::string& action);
  void retry();
  void cancel();
  QLabel* account_value() const { return account_; }
  QLabel* lock_value() const { return lock_; }
  QLabel* counts_value() const { return counts_; }

 private:
  void show_plan(const SyncPlan& plan);
  void show_session(const std::string& body);
  QLabel* account_ = nullptr;
  QLabel* schema_ = nullptr;
  QLabel* schema_warning_ = nullptr;
  QLabel* base_ = nullptr;
  QLabel* counts_ = nullptr;
  QLabel* lock_ = nullptr;
  QLabel* warnings_ = nullptr;
};

// ---- Orchestration -----------------------------------------------------------------------

class OrchestrationTab : public SettingsTabBase {
  Q_OBJECT
 public:
  OrchestrationTab(CaTransport* transport, QWidget* parent);
  void refresh() override;
  void toggle(const std::string& field);
  void set_wake_flag(bool confirm_wakes, bool value);
  void save_memory_recall_limit();
  void save_quota_interval();
  void set_sandbox(const std::string& level);
  void save_retention_days();
  void save_budget();
  void reset(const std::string& field);

  QCheckBox* confirm_wakes_box() const { return confirm_wakes_; }
  QCheckBox* auto_wake_box() const { return auto_wake_; }
  QCheckBox* toggle_box(const std::string& field) const;
  QPushButton* toggle_pill(const std::string& field) const;
  QPushButton* reset_button(const std::string& field) const;
  QSpinBox* recall_limit_spin() const { return recall_spin_; }
  QSpinBox* interval_spin() const { return interval_spin_; }
  QPushButton* interval_save() const { return interval_save_; }
  QPushButton* sandbox_button(const std::string& level) const;
  QLineEdit* retention_edit() const { return retention_edit_; }
  QTableWidget* budgets_table() const { return budgets_table_; }
  QComboBox* budget_agent_box() const { return budget_agent_; }
  QLineEdit* budget_limit_edit() const { return budget_limit_; }

 private:
  void show(const EffectiveSettings& effective);
  void show_budgets(const std::vector<BudgetStatus>& budgets);
  void apply_snapshot_write(const Request& request, const std::string& what);

  EffectiveSettings effective_;
  bool filling_ = false;
  QCheckBox* confirm_wakes_ = nullptr;
  QCheckBox* auto_wake_ = nullptr;
  std::map<std::string, QCheckBox*> toggles_;
  std::map<std::string, QPushButton*> pills_;
  std::map<std::string, QPushButton*> resets_;
  QSpinBox* recall_spin_ = nullptr;
  QSpinBox* interval_spin_ = nullptr;
  QPushButton* interval_save_ = nullptr;
  std::map<std::string, QPushButton*> sandbox_;
  QLineEdit* retention_edit_ = nullptr;
  QTableWidget* budgets_table_ = nullptr;
  QComboBox* budget_agent_ = nullptr;
  QLineEdit* budget_limit_ = nullptr;
};

// ---- Memory & storage --------------------------------------------------------------------

class MemoryTab : public SettingsTabBase {
  Q_OBJECT
 public:
  MemoryTab(CaTransport* transport, QWidget* parent);
  void refresh() override;
  void save();
  QSpinBox* retention_spin() const { return spin_; }
  QPushButton* pill() const { return pill_; }
  QPushButton* reset_button() const { return reset_; }

 private:
  QSpinBox* spin_ = nullptr;
  QPushButton* pill_ = nullptr;
  QPushButton* reset_ = nullptr;
};

// ---- Diagnostics -------------------------------------------------------------------------

class DiagnosticsTab : public SettingsTabBase {
  Q_OBJECT
 public:
  DiagnosticsTab(CaTransport* transport, QWidget* parent);
  void refresh() override;
  void copy_payload();
  QPlainTextEdit* payload_view() const { return payload_; }
  QLabel* store_status_value() const { return status_; }
  QComboBox* log_level_box() const { return log_level_; }
  // The payload's timestamp; tests pin it.
  void set_clock(std::function<std::string()> clock) { clock_ = std::move(clock); }

 private:
  void render();
  EffectiveSettings effective_;
  LoadStatus load_;
  bool have_effective_ = false;
  std::function<std::string()> clock_;
  QLabel* status_ = nullptr;
  QLabel* schema_ = nullptr;
  QLabel* workspace_ = nullptr;
  QLabel* profiles_ = nullptr;
  QComboBox* log_level_ = nullptr;
  QPlainTextEdit* payload_ = nullptr;
};

// ---- Danger zone -------------------------------------------------------------------------

class DangerTab : public SettingsTabBase {
  Q_OBJECT
 public:
  DangerTab(CaTransport* transport, QWidget* parent);
  void refresh() override;
  void start_confirm(const std::string& action_id);
  void cancel_confirm();
  void confirm();  // runs the action being confirmed when the typed text matches

  QPushButton* action_button(const std::string& action_id) const;
  QWidget* confirm_box(const std::string& action_id) const;
  QLineEdit* confirm_edit(const std::string& action_id) const;
  QPushButton* confirm_button(const std::string& action_id) const;
  QPushButton* cancel_button(const std::string& action_id) const;
  QComboBox* profile_box() const { return profile_box_; }
  QLabel* result_label() const { return result_; }
  std::string confirming() const { return confirming_; }

 private:
  struct Section {
    QPushButton* action = nullptr;
    QWidget* box = nullptr;
    QLabel* prompt = nullptr;
    QLineEdit* edit = nullptr;
    QPushButton* confirm = nullptr;
    QPushButton* cancel = nullptr;
    QLabel* description = nullptr;
  };
  std::string target_for(const std::string& action_id) const;
  const char* tone_of(const std::string& action_id) const;  // "error" (red) or "warn" (amber)
  void update_sections();
  void finish(const std::string& message);
  void run_reset_overrides();
  void run_queue(std::vector<Request> queue, std::function<void()> done);

  std::map<std::string, Section> sections_;
  std::vector<std::string> profiles_;
  std::string confirming_;
  bool executing_ = false;
  QComboBox* profile_box_ = nullptr;
  QLabel* result_ = nullptr;
};

}  // namespace rp::dashboard::ca_settings
