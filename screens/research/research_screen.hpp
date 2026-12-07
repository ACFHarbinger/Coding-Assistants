#pragma once

// Qt 6 Widgets Research screen (round 11l): research journals, experiment
// runs, and a Graphs tab whose editor widget is supplied separately through
// set_graphs_widget() (built in dashboard/screens/research/graphs/).

#include <QWidget>

#include <functional>
#include <string>

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_RESEARCH_HAS_SCREEN_IFACE 1
#else
#define RP_RESEARCH_HAS_SCREEN_IFACE 0
#endif

class QTabWidget;

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::research {

class ResearchClient;
class JournalsPanel;
class RunsPanel;
namespace bench {
class BenchLabWidget;
}

class ResearchWidget : public QWidget {
  Q_OBJECT

 public:
  enum Tab { JournalsTab = 0, RunsTab = 1, GraphsTab = 2, BenchLabTab = 3 };

  explicit ResearchWidget(QWidget* parent = nullptr);

  void set_api_client(rp::dashboard::ApiClient* api);
  void set_status_callback(std::function<void(const std::string&)> cb);

  void reload();
  void show_tab(Tab tab);
  Tab current_tab() const;

  // Graphs hook: replaces the Graphs placeholder page with `widget` (the
  // workflow graph editor). The tab takes ownership. Passing nullptr restores
  // the placeholder.
  void set_graphs_widget(QWidget* widget);
  QWidget* graphs_widget() const { return graphs_widget_; }

  // Ctrl+K actions.
  void open_journal();
  void add_result();
  void launch_experiment();
  void reset_layout_state();
  // "Add to journal…": prefill the Add result form from the shown run's detail.
  void add_result_from_run(const QString& run);

  JournalsPanel* journals() const { return journals_; }
  RunsPanel* runs() const { return runs_; }
  bench::BenchLabWidget* bench_lab() const { return bench_; }
  ResearchClient* client() const { return client_; }
  QTabWidget* tabs() const { return tabs_; }

 private:
  QWidget* make_graphs_placeholder();

  ResearchClient* client_ = nullptr;
  QTabWidget* tabs_ = nullptr;
  JournalsPanel* journals_ = nullptr;
  RunsPanel* runs_ = nullptr;
  QWidget* graphs_widget_ = nullptr;
  bench::BenchLabWidget* bench_ = nullptr;
  std::function<void(const std::string&)> status_cb_;
  bool loaded_once_ = false;
};

#if RP_RESEARCH_HAS_SCREEN_IFACE
class ResearchScreen : public rp::dashboard::Screen {
 public:
  explicit ResearchScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  // Deep link params: tab=journals|runs|graphs|bench (bench_a=/bench_b= runs), journal=<id>, run=<name>,
  // view=list|lineage|leaderboard|queue (the Runs tab's side view).
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;
  std::vector<rp::dashboard::ShortcutHint> shortcuts() const override;
  void on_layout_reset() override;

  // Graphs hook (forwards to ResearchWidget::set_graphs_widget).
  void set_graphs_widget(QWidget* widget);

 private:
  ResearchWidget* widget_ = nullptr;
};
#endif

}  // namespace rp::dashboard::research
