#include "research_screen.hpp"

#include <QLabel>
#include <QTabWidget>
#include <QVBoxLayout>

#include "benchlab/bench_widgets.hpp"
#include "research_insights.hpp"
#include "research_journals_panel.hpp"
#include "research_net.hpp"
#include "research_runs_panel.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::research {

ResearchWidget::ResearchWidget(QWidget* parent) : QWidget(parent) {
  setObjectName("researchScreen");
  client_ = new ResearchClient(this);
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(8, 8, 8, 8);
  tabs_ = new QTabWidget(this);
  tabs_->setObjectName("researchTabs");
  journals_ = new JournalsPanel(client_, tabs_);
  runs_ = new RunsPanel(client_, tabs_);
  tabs_->addTab(journals_, tr("Journals"));
  tabs_->addTab(runs_, tr("Runs"));
  tabs_->addTab(make_graphs_placeholder(), tr("Graphs"));
  bench_ = new bench::BenchLabWidget(client_, tabs_);
  tabs_->addTab(bench_, tr("Bench Lab"));
  root->addWidget(tabs_);

  connect(journals_, &JournalsPanel::run_activated, this, [this](const QString& run) {
    show_tab(RunsTab);
    runs_->select_run(run);
  });
  auto relay = [this](const QString& text) {
    if (status_cb_ && !text.isEmpty()) status_cb_(text.toStdString());
  };
  connect(journals_, &JournalsPanel::status_message, this, relay);
  connect(runs_, &RunsPanel::status_message, this, relay);
  connect(bench_, &bench::BenchLabWidget::status_message, this, relay);
  connect(runs_, &RunsPanel::add_to_journal_requested, this, [this](const QString& run) {
    add_result_from_run(run);
  });
  connect(runs_, &RunsPanel::graph_requested, this, [this, relay](const QByteArray& json, const QString& name) {
    if (!graphs_widget_) {
      relay(tr("The graph editor is not built into this dashboard."));
      return;
    }
    bool ok = false;
    QMetaObject::invokeMethod(graphs_widget_, "open_json", Qt::DirectConnection, Q_RETURN_ARG(bool, ok),
                              Q_ARG(QByteArray, json), Q_ARG(QString, name));
    if (!ok) relay(tr("Could not open %1 in the graph editor.").arg(name));
    tabs_->setCurrentIndex(GraphsTab);
  });
}

QWidget* ResearchWidget::make_graphs_placeholder() {
  auto* page = new QWidget(tabs_);
  page->setObjectName("researchGraphsPlaceholder");
  auto* v = new QVBoxLayout(page);
  auto* label = new QLabel(tr("Workflow graph editor — coming in this round"), page);
  label->setAlignment(Qt::AlignCenter);
  label->setStyleSheet("color: #8f9bb3; font-size: 15px;");
  v->addStretch(1);
  v->addWidget(label);
  v->addStretch(1);
  return page;
}

void ResearchWidget::set_graphs_widget(QWidget* widget) {
  QWidget* old = tabs_->widget(GraphsTab);
  const bool was_current = tabs_->currentIndex() == GraphsTab;
  QWidget* page = widget ? widget : make_graphs_placeholder();
  tabs_->removeTab(GraphsTab);
  tabs_->insertTab(GraphsTab, page, tr("Graphs"));
  if (old && old != page) old->deleteLater();
  graphs_widget_ = widget;
  if (was_current) tabs_->setCurrentIndex(GraphsTab);
}

void ResearchWidget::set_control_endpoint(const QString& base_url, const QString& auth_header) {
  client_->set_endpoint(base_url, auth_header);
}

void ResearchWidget::set_status_callback(std::function<void(const std::string&)> cb) {
  status_cb_ = std::move(cb);
}

void ResearchWidget::reload() {
  loaded_once_ = true;
  journals_->reload();
  runs_->reload();
  bench_->reload();
}

void ResearchWidget::show_tab(Tab tab) { tabs_->setCurrentIndex(static_cast<int>(tab)); }

ResearchWidget::Tab ResearchWidget::current_tab() const {
  return static_cast<Tab>(tabs_->currentIndex());
}

void ResearchWidget::open_journal() {
  show_tab(JournalsTab);
  journals_->focus_journal_list();
}

void ResearchWidget::add_result() {
  show_tab(JournalsTab);
  journals_->focus_add_result();
}

void ResearchWidget::add_result_from_run(const QString& run) {
  if (runs_->detail().name != run.toStdString()) return;
  RunDetail detail = runs_->detail();
  if (detail.base.empty()) {
    // No recorded base: use the lineage parent (resolved through the journal).
    for (const auto& n : runs_->lineage_nodes()) {
      if (n.name == detail.name) detail.base = n.parent;
    }
  }
  const AddRowForm form = journal_row_from_run(detail, journals_->detail().all_rows());
  show_tab(JournalsTab);
  journals_->fill_add_result(form);
  journals_->focus_add_result();
  if (status_cb_) {
    status_cb_(tr("Research: Add result prefilled from %1; pick a verdict").arg(run).toStdString());
  }
}

void ResearchWidget::launch_experiment() {
  show_tab(RunsTab);
  runs_->open_launch_dialog();
}

void ResearchWidget::reset_layout_state() {
  journals_->reset_layout_state();
  runs_->reset_layout_state();
}

#if RP_RESEARCH_HAS_SCREEN_IFACE
ResearchScreen::ResearchScreen(QWidget* parent) : widget_(new ResearchWidget(parent)) {}

rp::dashboard::ScreenDescriptor ResearchScreen::descriptor() const {
  return {"research", "Research", "Creation & Pipeline",
          "Research journals, experiment runs with side-by-side images, and launching new runs"};
}

void ResearchScreen::attach(const rp::dashboard::ScreenContext& ctx) {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (ctx.api) {
    widget_->set_control_endpoint(QString::fromStdString(ctx.api->base_url().origin),
                                  QString::fromStdString(ctx.api->auth().authorization_header));
  }
#endif
  if (ctx.set_status) widget_->set_status_callback(ctx.set_status);
}

void ResearchScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  widget_->reload();
  const auto param = [&request](const char* key) -> QString {
    auto it = request.params.find(key);
    return it == request.params.end() ? QString() : QString::fromStdString(it->second);
  };
  const QString tab = param("tab");
  if (tab == "runs") widget_->show_tab(ResearchWidget::RunsTab);
  else if (tab == "graphs") widget_->show_tab(ResearchWidget::GraphsTab);
  else if (tab == "journals") widget_->show_tab(ResearchWidget::JournalsTab);
  else if (tab == "bench") widget_->show_tab(ResearchWidget::BenchLabTab);
  if (const QString a = param("bench_a"); !a.isEmpty()) {
    widget_->show_tab(ResearchWidget::BenchLabTab);
    widget_->bench_lab()->open_run(a, param("bench_b"));
  }
  if (const QString j = param("journal"); !j.isEmpty()) {
    widget_->show_tab(ResearchWidget::JournalsTab);
    widget_->journals()->select_journal(j);
  }
  if (const QString r = param("run"); !r.isEmpty()) {
    widget_->show_tab(ResearchWidget::RunsTab);
    widget_->runs()->select_run(r);
  }
  if (const QString v = param("view"); !v.isEmpty()) {
    static const QStringList views = {"list", "lineage", "leaderboard", "queue"};
    if (const int i = views.indexOf(v); i >= 0) {
      widget_->show_tab(ResearchWidget::RunsTab);
      widget_->runs()->show_side_view(static_cast<RunsPanel::SideView>(i));
    }
  }
}

std::vector<rp::dashboard::ScreenCommand> ResearchScreen::commands() {
  if (!widget_) return {};
  return {
      {"research.open_journal", "Research: open journal", "Research", "",
       "research journal open log experiments", [this]() { widget_->open_journal(); }},
      {"research.add_result", "Research: add result", "Research", "",
       "research journal append row result experiment", [this]() { widget_->add_result(); }},
      {"research.launch_experiment", "Research: launch experiment", "Research", "",
       "research run launch experiment comfyui render score",
       [this]() { widget_->launch_experiment(); }},
      {"research.bench_launch", "Bench Lab: launch benchmark", "Research", "",
       "bench lab benchmark launch pipeline run score sheet",
       [this]() {
         widget_->show_tab(ResearchWidget::BenchLabTab);
         widget_->bench_lab()->open_launch_dialog();
       }},
      {"research.reload", "Reload Research", "Research", "F5", "refresh research journals runs",
       [this]() { widget_->reload(); }},
  };
}

std::vector<rp::dashboard::ShortcutHint> ResearchScreen::shortcuts() const {
  return {
      {"Click Run cell", "Open that run in the Runs tab", "Journals"},
      {"Click column header", "Sort the experiment table", "Journals"},
      {"Click image", "Zoom to full resolution", "Runs"},
      {"Click lineage / leaderboard row", "Show that run in the browser", "Runs"},
      {"Click leaderboard header", "Sort by that column", "Runs"},
  };
}

void ResearchScreen::on_layout_reset() {
  if (widget_) widget_->reset_layout_state();
}

void ResearchScreen::set_graphs_widget(QWidget* widget) {
  if (widget_) widget_->set_graphs_widget(widget);
}
#endif

}  // namespace rp::dashboard::research
