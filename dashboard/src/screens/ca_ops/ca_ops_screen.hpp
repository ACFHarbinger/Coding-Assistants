#pragma once

// Qt 6 "Operations" screen (id "ca-ops", lane S2): the React Operations view with its five
// tabs, System, Usage, Tools, Wakes and Scorecard (ca_ops_tabs.hpp). A tab loads when it
// is first shown and on Refresh; the System tab polls while it is visible.

#include <QLabel>
#include <QPushButton>
#include <QTabWidget>
#include <QWidget>

#include <memory>
#include <set>
#include <string>
#include <vector>

#include "core/screen.h"
#include "screens/ca_ops/ca_ops_core.hpp"
#include "screens/ca_ops/ca_ops_tabs.hpp"

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::ca_overview_ops {

class ApiTransport;

class CaOpsWidget : public QWidget {
  Q_OBJECT

 public:
  // With `transport` (tests) the widget uses it; otherwise it sends through the ApiClient
  // given to set_api().
  explicit CaOpsWidget(QWidget* parent = nullptr, CaTransport* transport = nullptr);
  ~CaOpsWidget() override;

  void set_api(rp::dashboard::ApiClient* api);
  void refresh();                            // the current tab
  void select_tab(const std::string& id);    // system, usage, tools, wakes, scorecard
  std::string current_tab() const;
  void set_active(bool active);              // screen shown or hidden: System polling

  QTabWidget* tabs() const { return tabs_; }
  OpsSystemTab* system_tab() const { return system_; }
  OpsUsageTab* usage_tab() const { return usage_; }
  OpsToolsTab* tools_tab() const { return tools_; }
  OpsWakesTab* wakes_tab() const { return wakes_; }
  OpsScorecardTab* scorecard_tab() const { return scorecard_; }

 private:
  void on_tab_changed(int index);

  std::unique_ptr<ApiTransport> own_transport_;
  CaTransport* transport_ = nullptr;
  bool active_ = false;
  std::set<int> loaded_;
  QTabWidget* tabs_ = nullptr;
  OpsSystemTab* system_ = nullptr;
  OpsUsageTab* usage_ = nullptr;
  OpsToolsTab* tools_ = nullptr;
  OpsWakesTab* wakes_ = nullptr;
  OpsScorecardTab* scorecard_ = nullptr;
};

class CaOpsScreen : public rp::dashboard::Screen {
 public:
  explicit CaOpsScreen(QWidget* parent, CaTransport* transport = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  // Params: tab=system|usage|tools|wakes|scorecard.
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  void on_deactivated() override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;

  CaOpsWidget* ops_widget() const { return widget_; }

 private:
  CaOpsWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::ca_overview_ops
