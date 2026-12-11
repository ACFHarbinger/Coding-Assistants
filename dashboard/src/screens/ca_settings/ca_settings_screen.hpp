#pragma once

// Qt 6 "Settings" screen (id "ca-settings", lane S3): the React Settings window
// (src/components/settings/SettingsApp.tsx) with its eleven tabs over CA control's settings,
// credentials, danger, roles and MCP routes. A header picks the workspace and the scope
// (Global or This workspace) every tab uses; a left list picks the tab; the drawer at the
// bottom lists recent settings changes. Every route is the overseer's: a 403 shows the
// server's text in the tab and in a banner under the header.

#include <QLabel>
#include <QListWidget>
#include <QPushButton>
#include <QStackedWidget>
#include <QTableWidget>
#include <QWidget>

#include <memory>
#include <set>
#include <string>
#include <vector>

#include "core/screen.h"
#include "screens/ca_settings/ca_settings_core.hpp"
#include "screens/ca_settings/ca_settings_tabs.hpp"

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::ca_overview_ops {
class ApiTransport;
}

namespace rp::dashboard::ca_settings {

class CaSettingsWidget : public QWidget {
  Q_OBJECT

 public:
  // With `transport` (tests) the widget uses it; otherwise it sends through the ApiClient
  // given to set_api().
  explicit CaSettingsWidget(QWidget* parent = nullptr, CaTransport* transport = nullptr);
  ~CaSettingsWidget() override;

  void set_api(rp::dashboard::ApiClient* api);
  void refresh();  // header, the current tab, the audit drawer
  void select_tab(const std::string& id);
  std::string current_tab() const;
  void set_workspace(const std::string& root);  // "" for none
  void set_workspace_scope(bool workspace);
  void set_active(bool active);
  void set_audit_open(bool open);

  SettingsTabBase* tab(const std::string& id) const;
  QListWidget* nav() const { return nav_; }
  QStackedWidget* stack() const { return stack_; }
  QComboBox* workspace_box() const { return workspace_box_; }
  QPushButton* global_button() const { return global_btn_; }
  QPushButton* workspace_button() const { return workspace_btn_; }
  QLabel* banner() const { return banner_; }
  QLabel* store_label() const { return store_; }
  QPushButton* audit_toggle() const { return audit_toggle_; }
  QTableWidget* audit_table() const { return audit_table_; }
  const SettingsScope& scope() const { return scope_; }

 private:
  void load_header();
  void load_audit();
  void apply_scope();
  void show_banner();
  void on_nav_changed(int row);

  std::unique_ptr<ca_overview_ops::ApiTransport> own_transport_;
  CaTransport* transport_ = nullptr;
  SettingsScope scope_;
  bool active_ = false;
  bool audit_open_ = false;
  int header_generation_ = 0;
  std::set<int> loaded_;
  std::vector<SettingsTab> tab_specs_;
  std::vector<SettingsTabBase*> tabs_;
  std::string forbidden_text_;
  std::string load_text_;
  QComboBox* workspace_box_ = nullptr;
  QPushButton* global_btn_ = nullptr;
  QPushButton* workspace_btn_ = nullptr;
  QLabel* store_ = nullptr;
  QLabel* banner_ = nullptr;
  QListWidget* nav_ = nullptr;
  QStackedWidget* stack_ = nullptr;
  QPushButton* audit_toggle_ = nullptr;
  QTableWidget* audit_table_ = nullptr;
  QLabel* audit_notice_ = nullptr;
  int audit_count_ = 0;
};

class CaSettingsScreen : public rp::dashboard::Screen {
 public:
  explicit CaSettingsScreen(QWidget* parent, CaTransport* transport = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  // Params: tab=<tab id>, workspace=<absolute path>, scope=global|workspace.
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  void on_deactivated() override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;

  CaSettingsWidget* settings_widget() const { return widget_; }

 private:
  CaSettingsWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::ca_settings
