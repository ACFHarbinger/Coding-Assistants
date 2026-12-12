#include "app/main_window.hpp"

#include <QApplication>
#include <QBrush>
#include <QColor>
#include <QCoreApplication>
#include <QFont>
#include <QFrame>
#include <QGuiApplication>
#include <QHBoxLayout>
#include <QIcon>
#include <QKeySequence>
#include <QLinearGradient>
#include <QPainter>
#include <QPen>
#include <QPixmap>
#include <QPolygonF>
#include <QRect>
#include <QScreen>
#include <QShortcut>
#include <QSignalBlocker>
#include <QSizePolicy>
#include <QSplitter>
#include <QStatusBar>
#include <QTreeWidgetItem>
#include <QVBoxLayout>
#include <QWidget>

#include <algorithm>
#include <utility>

#include "screens/extract/extract_screen.hpp"
#include "app/launcher_server_control.hpp"
#include "core/ca_control.hpp"
#include "core/layout_keys.hpp"
#include "core/theme.hpp"
#include "core/nav_registry.hpp"
#include "core/url_policy.hpp"
#include "ui/frame/layout_store.hpp"
#include "screens/agents/register.hpp"
#include "screens/ca_chat/register.hpp"
#include "screens/ca_journal/register.hpp"
#include "screens/ca_memory/register.hpp"
#include "screens/ca_topology/register.hpp"
#include "screens/ca_ops/register.hpp"
#include "screens/ca_overview/register.hpp"
#include "screens/ca_tasks/register.hpp"
#include "screens/ca_board/register.hpp"
#include "screens/ca_schedule/register.hpp"
#include "screens/ca_channels/register.hpp"
#include "screens/ca_terminals/register.hpp"
#include "screens/ca_settings/register.hpp"
#include "screens/ca_orchestrate/register.hpp"
#include "screens/atlas/shell/register.hpp"
#include "screens/blind/blind_screen.hpp"
#include "screens/bus/bus_screen.hpp"
#include "screens/cast/register.hpp"
#include "screens/crawl/crawl_screen.hpp"
#include "screens/curate/register.hpp"
#include "screens/dataset/register.hpp"
#include "screens/drafts/drafts_screen.hpp"
#include "screens/economy/economy_screen.hpp"
#include "screens/playtests/playtests_screen.hpp"
#include "screens/editor/editor_screen.hpp"
#include "screens/gallery/register.hpp"
#include "screens/inspect/register.hpp"
#include "screens/jobs/register.hpp"
#include "screens/hpo/register.hpp"
#include "screens/library/register.hpp"
#include "screens/media/register.hpp"
#include "screens/overview/register.hpp"
#include "screens/presets/presets_screen.hpp"
#include "screens/provenance/provenance_screen.hpp"
#include "screens/research/register.hpp"
#include "screens/workbench/register.hpp"
#include "screens/telemetry/register.hpp"
#include "screens/server/register.hpp"
#include "screens/bench_review/register.hpp"
#include "screens/report/report_screen.hpp"
#include "screens/review/review_screen.hpp"
#include "screens/search/search_screen.hpp"
#include "screens/stats/stats_screen.hpp"
#include "screens/stitch/stitch_screen.hpp"
#include "screens/stitch/workspace_screen.hpp"
#include "screens/studio/register.hpp"
#include "screens/tasks/register.hpp"
#include "screens/tasks/tasks_screen.hpp"
#include "screens/training/training_screen.hpp"

namespace rp::dashboard {

namespace {

constexpr int kRoleScreenId = Qt::UserRole + 1;
constexpr size_t kMaxNavHistory = 100;

bool same_navigation_request(const NavigationRequest& a, const NavigationRequest& b) {
  return a.screen_id == b.screen_id && a.params == b.params;
}

class EscapeEventFilter final : public QObject {
 public:
  EscapeEventFilter(std::function<bool(QWidget*)> on_escape, QObject* parent)
      : QObject(parent), on_escape_(std::move(on_escape)) {
    if (QCoreApplication* app = QCoreApplication::instance()) {
      app->installEventFilter(this);
    }
  }

  ~EscapeEventFilter() override {
    if (QCoreApplication* app = QCoreApplication::instance()) {
      app->removeEventFilter(this);
    }
  }

 protected:
  bool eventFilter(QObject* watched, QEvent* event) override {
    if (event->type() == QEvent::KeyPress) {
      auto* ke = static_cast<QKeyEvent*>(event);
      if (ke->key() == Qt::Key_Escape && ke->modifiers() == Qt::NoModifier) {
        if (auto* w = qobject_cast<QWidget*>(watched)) {
          if (on_escape_ && on_escape_(w)) {
            ke->accept();
            return true;
          }
        }
      }
    }
    return false;
  }

 private:
  std::function<bool(QWidget*)> on_escape_;
};

QPixmap paint_app_icon_pixmap(int sz) {
  QPixmap pm(sz, sz);
  pm.fill(Qt::transparent);
  QPainter p(&pm);
  p.setRenderHint(QPainter::Antialiasing, true);
  const qreal s = static_cast<qreal>(sz) / 64.0;
  p.scale(s, s);

  QLinearGradient bg(0, 0, 64, 64);
  bg.setColorAt(0.0, QColor("#2a1712"));
  bg.setColorAt(1.0, QColor("#140d0a"));
  p.setBrush(bg);
  p.setPen(QPen(QColor("#d15648"), 2.5));
  p.drawRoundedRect(QRectF(3, 3, 58, 58), 14, 14);

  p.setBrush(QColor("#221711"));
  p.setPen(QPen(QColor("#f0e2d0"), 2.0));
  p.drawRoundedRect(QRectF(11, 13, 26, 38), 4, 4);

  QLinearGradient accent(15, 18, 54, 43);
  accent.setColorAt(0.0, QColor("#e36d5e"));
  accent.setColorAt(1.0, QColor("#b83b2e"));
  p.setBrush(accent);
  p.setPen(Qt::NoPen);
  p.drawRoundedRect(QRectF(15, 18, 18, 14), 2, 2);

  p.setPen(QPen(QColor("#f0e2d0"), 2.2, Qt::SolidLine, Qt::RoundCap));
  p.drawLine(QPointF(15, 38), QPointF(33, 38));
  p.setPen(QPen(QColor("#9e8777"), 2.2, Qt::SolidLine, Qt::RoundCap));
  p.drawLine(QPointF(15, 44), QPointF(27, 44));

  p.setBrush(accent);
  p.setPen(QPen(QColor("#f0e2d0"), 1.8, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
  QPolygonF tri;
  tri << QPointF(41, 21) << QPointF(54, 32) << QPointF(41, 43);
  p.drawPolygon(tri);

  return pm;
}


}  // namespace

QIcon MainWindow::make_app_icon() {
  QIcon icon;
  icon.addPixmap(paint_app_icon_pixmap(64));
  icon.addPixmap(paint_app_icon_pixmap(128));
  return icon;
}

MainWindow::MainWindow(ApiClient* api,
                       SettingsStore* settings,
                       ServerLauncher* launcher,
                       std::string data_root,
                       std::string repo_root,
                       std::optional<NavigationRequest> initial_nav,
                       QWidget* parent)
    : QMainWindow(parent),
      api_(api),
      settings_(settings),
      launcher_(launcher),
      data_root_(std::move(data_root)),
      repo_root_(std::move(repo_root)) {
  setWindowTitle("Dashboard (Native)");
  setWindowIcon(make_app_icon());
  if (!data_root_.empty()) {
    common::LayoutStore::set_backing_file(common::LayoutStore::backing_file_for_data_root(data_root_));
  }
  build_ui();

  // Register lazy factories for all native screens so first paint only
  // instantiates the active screen (< 1 s startup target).
  server_control_ = std::make_shared<LauncherServerControl>(launcher_);
  register_default_screens();

  const std::string saved_theme =
      settings_ ? settings_->get_string("ui.theme", "velvet") : "velvet";
  if (settings_) {
    const std::string saved_scale = settings_->get_string("ui.font_scale", "1.0");
    try {
      font_scale_ = clamp_font_scale(std::stod(saved_scale));
    } catch (...) {
      font_scale_ = 1.0;
    }
  }
  apply_theme(saved_theme);

  restore_window_geometry();
  const bool start_sidebar_collapsed =
      settings_ ? settings_->get_bool("ui.sidebar_collapsed", false) : false;
  apply_sidebar_collapsed(start_sidebar_collapsed, false);

  health_timer_ = new QTimer(this);
  health_timer_->setInterval(2000);
  QObject::connect(health_timer_, &QTimer::timeout, this, [this]() { check_control_health(); });

  status_bar_timer_ = new QTimer(this);
  status_bar_timer_->setInterval(5000);
  QObject::connect(status_bar_timer_, &QTimer::timeout, this, [this]() { refresh_status_bar(); });
  status_bar_timer_->start();

  if (launcher_) {
    QObject::connect(launcher_, &ServerLauncher::status_changed, this,
                     [this](const QString& msg) {
                       footer_status_->setText(msg);
                       if (offline_banner_ && !offline_banner_->isHidden() &&
                           offline_banner_label_ && banner_mode_ != BannerMode::PortBusy) {
                         offline_banner_label_->setText(msg);
                       }
                     });
    QObject::connect(launcher_, &ServerLauncher::port_busy, this, [this](const QString& msg) {
      control_online_ = false;
      reactivated_online_ = false;
      health_pill_->setText("Control: port busy");
      update_offline_banner(BannerMode::PortBusy, msg);
      footer_status_->setText(msg);
      health_timer_->start(2000);
    });
    QObject::connect(launcher_, &ServerLauncher::server_crashed, this, [this](const QString& msg) {
      control_online_ = false;
      reactivated_online_ = false;
      health_pill_->setText("Control: crashed");
      update_offline_banner(BannerMode::Crashed, msg);
      footer_status_->setText(msg);
      health_timer_->start(2000);
    });
    QObject::connect(launcher_, &ServerLauncher::server_error, this, [this](const QString& msg) {
      control_online_ = false;
      reactivated_online_ = false;
      if (banner_mode_ != BannerMode::Crashed && banner_mode_ != BannerMode::PortBusy) {
        health_pill_->setText("Control: offline");
        update_offline_banner(BannerMode::Offline, msg);
      }
      footer_status_->setText(msg);
      health_timer_->start(2000);
    });
    QObject::connect(launcher_, &ServerLauncher::server_ready, this, [this](bool) {
      check_control_health();
    });
  }

  if (initial_nav.has_value()) {
    if (!navigate_to(*initial_nav)) {
      navigate_to("overview");
    }
  } else {
    const auto saved_route = common::LayoutStore::load_last_route();
    bool navigated = false;
    if (saved_route.has_value()) {
      navigated = navigate_to(*saved_route);
    }
    if (!navigated) {
      const std::string initial_screen =
          settings_ ? settings_->get_string("ui.last_screen", "overview") : "overview";
      if (!navigate_to(initial_screen)) {
        navigate_to("overview");
      }
    }
  }
}

void MainWindow::register_default_screens() {
  defer_nav_rebuild_ = true;

  auto reg = [&](ScreenDescriptor d, std::function<std::unique_ptr<Screen>()> fn) {
    register_screen_factory(std::move(d), std::move(fn));
  };

  // Keep canonical default descriptor ordering while lazily creating widgets on first use.
  std::map<std::string, ScreenDescriptor> defaults;
  for (const auto& d : default_screen_descriptors()) {
    defaults[d.id] = d;
  }
  auto desc_or = [&](const std::string& id, const char* label, const char* group,
                     const char* summary) -> ScreenDescriptor {
    if (auto it = defaults.find(id); it != defaults.end()) return it->second;
    return ScreenDescriptor{id, label, group, summary};
  };

  // The Agents group (Coding-Assistants, plan §5): talks to the control server's /ca/ routes.
  reg(desc_or(ca::kHomeScreenId, "Agents Home", "Agents",
              "CA control health and the agent screens still to come"),
      [this]() { return agents::create_ca_home_screen(stack_); });
  reg(desc_or("ca-chat", "Chat", "Agents", "Team channels: read, search, reply and post as human"),
      [this]() { return agents::create_ca_chat_screen(stack_); });
  reg(desc_or("ca-memory", "Memory", "Agents",
              "Agent memory: search, detail, links and the memory graph"),
      [this]() { return agents::create_ca_memory_screen(stack_); });
  reg(desc_or("ca-journal", "Journal", "Agents", "Audit events for review and agents' private journals"),
      [this]() { return agents::create_ca_journal_screen(stack_); });
  reg(desc_or("ca-topology", "Orion Topology", "Agents",
              "3D graph of agents, messages, goals and Hub wakes"),
      [this]() { return ca_topology::create_ca_topology_screen(stack_); });
  reg(desc_or("ca-overview", "Overview", "Agents",
              "Work dashboard: usage KPIs, collaboration counts, task timeline and activity"),
      [this]() { return ca_overview_ops::create_ca_overview_screen(stack_); });
  reg(desc_or("ca-ops", "Operations", "Agents",
              "System, usage, tools, wakes and the team scorecard"),
      [this]() { return ca_overview_ops::create_ca_ops_screen(stack_); });
  reg(desc_or("ca-tasks", "Tasks", "Agents",
              "Workflow tasks: stages, timeline, advance, retry and cancel"),
      [this]() { return ca_tasks::create_ca_tasks_screen(stack_); });
  reg(desc_or("ca-board", "Board", "Agents",
              "Kanban board (GitHub and Hub-only cards) and git branches"),
      [this]() { return ca_board::create_ca_board_screen(stack_); });
  reg(desc_or("ca-schedule", "Schedule", "Agents",
              "Scheduled goals, the manual tick and the systemd trigger"),
      [this]() { return ca_schedule::create_ca_schedule_screen(stack_); });
  reg(desc_or("ca-channels", "Channels", "Agents", "Hub chat channels: posts, new channels, delete"),
      [this]() { return ca_channels::create_ca_channels_screen(stack_); });
  reg(desc_or("ca-terminals", "Terminals", "Agents",
              "Terminal grid: harness CLIs in PTYs, saved layouts, llama.cpp and the browser pane"),
      [this]() { return ca_terminals::create_ca_terminals_screen(stack_); });
  reg(desc_or("ca-settings", "Settings", "Agents",
              "Coding-agent settings: workspaces, harnesses, credentials, orchestration and the danger zone"),
      [this]() { return ca_settings::create_ca_settings_screen(stack_); });
  reg(desc_or("ca-orchestrate", "Orchestrate", "Agents",
              "Agent team and task runs, harnesses, llama.cpp, remote listeners and approvals"),
      [this]() { return ca_orchestrate::create_ca_orchestrate_screen(stack_); });

  // Rogue Play's art, atlas, research and pipeline screens.
  reg(desc_or("overview", "Overview", "Command & Telemetry",
              "Pipeline health, review queue counters, and quick jumps"),
      [this]() { return overview::create_overview_screen(stack_); });
  reg(desc_or("atlas", "Atlas", "Command & Telemetry",
              "Interactive lore world map, §7 relationship graph, and cited canon inspector"),
      [this]() { return atlas_shell::create_atlas_screen(stack_); });
  reg(desc_or("cast", "Cast", "Command & Telemetry", "Character statistics"),
      [this]() { return cast::create_cast_screen(stack_); });
  reg(desc_or("stats", "Stats", "Command & Telemetry", "Dataset and pipeline statistics"),
      []() { return std::make_unique<stats::StatsScreen>(); });
  reg(desc_or("economy", "Economy", "Command & Telemetry", "Cost ledger and spend breakdown"),
      []() { return std::make_unique<economy::EconomyScreen>(); });
  reg(desc_or("playtests", "Playtests", "Command & Telemetry",
              "Playtest sessions: notes, scores, media, telemetry, and build comparison"),
      []() { return std::make_unique<playtests::PlaytestsScreen>(); });
  reg(desc_or("bus", "Agent Bus", "Command & Telemetry", "Open claims, GPU slots and stale claims"),
      []() { return std::make_unique<bus::BusScreen>(); });
  reg(desc_or("telemetry", "Command Telemetry", "Command & Telemetry",
              "Dense live view: GPU slots, job queue, HPO studies, bench trends, agent bus (read-only)"),
      []() { return telemetry::create_telemetry_screen(); });
  reg(desc_or("server", "Server", "Command & Telemetry",
              "Start, stop and attach the control server: health, PID, uptime, live log"),
      [this]() { return server::create_server_screen(stack_, server_control_); });
  reg(desc_or("report", "Report", "Command & Telemetry", "Exportable pipeline reports"),
      []() { return std::make_unique<report::ReportScreen>(); });

  reg(desc_or("blind", "Blind", "Art Review", "Blind A/B preference comparison"),
      []() { return std::make_unique<blind::BlindScreen>(); });
  reg(desc_or("editor", "Editor", "Art Review", "Quick image crop, rotate, and adjustments"),
      []() { return std::make_unique<editor::EditorScreen>(); });
  reg(desc_or("review", "Review", "Art Review",
              "Visual review of stills, clips, and 3D assets"),
      []() { return std::make_unique<review::ReviewScreen>(); });
  reg(desc_or("gallery", "Gallery", "Art Review", "Browse generated gallery images"),
      [this]() { return gallery::create_gallery_screen(stack_); });
  reg(desc_or("media", "Media", "Art Review", "Browse concepts, clips, models, and outfits"),
      [this]() { return media::create_media_screen(stack_); });
  reg(desc_or("inspect", "Inspect", "Art Review", "Side-by-side image diff and metrics"),
      [this]() { return inspect::create_inspect_screen(stack_); });
  reg(desc_or("tasks", "Tasks", "Art Review",
              "Overseer task queue: pending, in progress, done, rejected, and ask-block answers"),
      [this]() { return tasks::create_tasks_screen(stack_); });
  reg(desc_or("jobs", "Job Queue", "Art Review",
              "Art jobs, PNG edits, overseer rating, Keep/Reject decisions, and ComfyUI probe"),
      [this]() { return jobs::create_jobs_screen(stack_); });

  reg(desc_or("studio", "Studio", "Creation & Pipeline", "Workflow boards and draft studio"),
      [this]() { return studio::create_studio_screen(stack_); });
  reg(desc_or("curate", "Curate", "Creation & Pipeline", "Art sets and catalog curation"),
      [this]() { return curate::create_curate_screen(stack_); });
  reg(desc_or("drafts", "Drafts", "Creation & Pipeline", "Prompt drafts and assistant"),
      [this]() { return std::make_unique<drafts::DraftsScreen>(stack_); });
  reg(desc_or("presets", "Presets", "Creation & Pipeline", "Local model cards and dashboard rules"),
      [this]() { return std::make_unique<presets::PresetsScreen>(stack_); });
  reg(desc_or("training", "Training", "Creation & Pipeline",
              "Training plan, network variants, and dataset browser"),
      [this]() { return std::make_unique<training::TrainingScreen>(stack_); });
  reg(desc_or("provenance", "Provenance", "Creation & Pipeline", "Provenance log table"),
      [this]() { return std::make_unique<provenance::ProvenanceScreen>(stack_); });
  reg(desc_or("research", "Research", "Creation & Pipeline",
              "Research journals, experiment runs with side-by-side images, and launching new runs"),
      [this]() { return research::create_research_screen(stack_); });
  reg(desc_or("hpo", "HPO Studies", "Creation & Pipeline",
              "Read-only HPO studies: Pareto front, parameter importance, trials, and trial images"),
      [this]() { return hpo::create_hpo_screen(stack_); });
  reg(desc_or("bench-review", "Bench Review", "Creation & Pipeline",
              "Read-only style-lab run browser: score trends, per-shot dino_cos deltas, sheets"),
      [this]() { return bench_review::create_bench_review_screen(stack_); });
  reg(desc_or("workbench", "Graph Builder", "Creation & Pipeline",
              "ML-model & solver node editor validated against L0 rp-component@1 with L2 config export"),
      [this]() { return workbench::create_workbench_screen(stack_); });

  reg(desc_or("crawl", "Crawl", "Dataset & Models", "Dataset source crawl runner"),
      []() { return std::make_unique<crawl::CrawlScreen>(); });
  reg(desc_or("extract", "Extract", "Dataset & Models",
              "Direct libmpv video frame extractor, scrubber, range/cuts, and gallery"),
      [this]() { return std::make_unique<ExtractScreen>(stack_); });
  reg(desc_or("stitch", "Stitch", "Dataset & Models",
              "Merge frames into layouts, GIFs, or ASP/OpenCV panoramas"),
      []() { return std::make_unique<stitch::StitchScreen>(); });
  reg(desc_or("stitch-workspace", "Stitch Workspace", "Dataset & Models",
              "Inspect ASP match graph and adjust panorama frame transforms"),
      []() { return std::make_unique<stitch::StitchWorkspaceScreen>(); });
  reg(desc_or("library", "Library", "Dataset & Models",
              "Workflows, prompt recipes, style block, pinned custom nodes, and model ledger"),
      [this]() { return library::create_library_screen(stack_); });
  reg(desc_or("search", "Search", "Dataset & Models", "Tag query builder and catalog search"),
      [this]() { return std::make_unique<search::SearchScreen>(stack_); });
  reg(desc_or("dataset", "Dataset", "Dataset & Models", "Catalog statistics and pass-rate health"),
      [this]() { return dataset::create_dataset_screen(stack_); });

  defer_nav_rebuild_ = false;
  rebuild_nav_tree(nav_filter_ ? nav_filter_->text() : QString());
}

void MainWindow::build_ui() {
  auto* central = new QWidget(this);
  auto* root_layout = new QVBoxLayout(central);
  root_layout->setContentsMargins(0, 0, 0, 0);
  root_layout->setSpacing(0);

  main_splitter_ = new QSplitter(Qt::Horizontal, central);
  auto* splitter = main_splitter_;

  // Left navigation sidebar
  sidebar_ = new QWidget(splitter);
  sidebar_->setMinimumWidth(160);
  sidebar_->setMaximumWidth(320);
  auto* side_layout = new QVBoxLayout(sidebar_);
  side_layout->setContentsMargins(10, 12, 10, 12);
  side_layout->setSpacing(8);

  auto* brand = new QLabel("Dashboard", sidebar_);
  QFont bf = brand->font();
  bf.setPointSize(bf.pointSize() + 2);
  bf.setBold(true);
  brand->setFont(bf);
  side_layout->addWidget(brand);

  nav_filter_ = new QLineEdit(sidebar_);
  nav_filter_->setPlaceholderText("Filter screens...");
  nav_filter_->setClearButtonEnabled(true);
  QObject::connect(nav_filter_, &QLineEdit::textChanged, this,
                   [this](const QString& q) { rebuild_nav_tree(q); });
  QObject::connect(nav_filter_, &QLineEdit::returnPressed, this, [this]() {
    if (!nav_tree_) return;
    for (int i = 0; i < nav_tree_->topLevelItemCount(); ++i) {
      QTreeWidgetItem* group = nav_tree_->topLevelItem(i);
      if (!group || group->childCount() == 0) continue;
      QTreeWidgetItem* first = group->child(0);
      const QString sid = first ? first->data(0, kRoleScreenId).toString() : QString();
      if (!sid.isEmpty()) {
        navigate_to(NavigationRequest{sid.toStdString(), {}});
        if (nav_filter_ && !nav_filter_->text().isEmpty()) {
          nav_filter_->clear();
        }
        return;
      }
    }
  });
  side_layout->addWidget(nav_filter_);

  nav_tree_ = new QTreeWidget(sidebar_);
  nav_tree_->setHeaderHidden(true);
  nav_tree_->setIndentation(14);
  QObject::connect(nav_tree_, &QTreeWidget::itemClicked, this,
                   [this](QTreeWidgetItem* item, int) {
                     if (!item) return;
                     const QString sid = item->data(0, kRoleScreenId).toString();
                     if (!sid.isEmpty()) {
                       navigate_to(NavigationRequest{sid.toStdString(), {}});
                     }
                   });
  side_layout->addWidget(nav_tree_, 1);

  auto* theme_row = new QHBoxLayout();
  theme_row->addWidget(new QLabel("Theme:", sidebar_));
  theme_box_ = new QComboBox(sidebar_);
  theme_box_->addItem("Velvet", "velvet");
  theme_box_->addItem("Obsidian", "obsidian");
  theme_box_->addItem("Parchment", "parchment");
  QObject::connect(theme_box_, QOverload<int>::of(&QComboBox::currentIndexChanged), this,
                   [this](int idx) {
                     if (idx < 0) return;
                     apply_theme(theme_box_->itemData(idx).toString().toStdString());
                   });
  theme_row->addWidget(theme_box_, 1);
  side_layout->addLayout(theme_row);

  // Right content area: header bar + offline/crash/port-busy banner + stacked screens
  auto* right = new QWidget(splitter);
  auto* right_layout = new QVBoxLayout(right);
  right_layout->setContentsMargins(0, 0, 0, 0);
  right_layout->setSpacing(0);

  auto* header = new QFrame(right);
  header->setObjectName("headerBar");
  auto* header_layout = new QHBoxLayout(header);
  header_layout->setContentsMargins(12, 10, 16, 10);
  header_layout->setSpacing(6);

  sidebar_toggle_btn_ = new QPushButton(QStringLiteral("☰"), header);
  sidebar_toggle_btn_->setObjectName(QStringLiteral("headerNavBtn"));
  sidebar_toggle_btn_->setFixedWidth(32);
  sidebar_toggle_btn_->setCursor(Qt::PointingHandCursor);
  sidebar_toggle_btn_->setToolTip(QStringLiteral("Hide sidebar (Ctrl+B)"));
  sidebar_toggle_btn_->setAccessibleName(QStringLiteral("Toggle navigation sidebar"));
  QObject::connect(sidebar_toggle_btn_, &QPushButton::clicked, this,
                   [this]() { toggle_sidebar(); });
  header_layout->addWidget(sidebar_toggle_btn_);

  nav_back_btn_ = new QPushButton(QStringLiteral("<"), header);
  nav_back_btn_->setObjectName(QStringLiteral("headerNavBtn"));
  nav_back_btn_->setFixedWidth(30);
  nav_back_btn_->setEnabled(false);
  nav_back_btn_->setCursor(Qt::PointingHandCursor);
  nav_back_btn_->setToolTip(QStringLiteral("Back (Alt+Left)"));
  nav_back_btn_->setAccessibleName(QStringLiteral("Back"));
  QObject::connect(nav_back_btn_, &QPushButton::clicked, this, [this]() { navigate_back(); });
  header_layout->addWidget(nav_back_btn_);

  nav_forward_btn_ = new QPushButton(QStringLiteral(">"), header);
  nav_forward_btn_->setObjectName(QStringLiteral("headerNavBtn"));
  nav_forward_btn_->setFixedWidth(30);
  nav_forward_btn_->setEnabled(false);
  nav_forward_btn_->setCursor(Qt::PointingHandCursor);
  nav_forward_btn_->setToolTip(QStringLiteral("Forward (Alt+Right)"));
  nav_forward_btn_->setAccessibleName(QStringLiteral("Forward"));
  QObject::connect(nav_forward_btn_, &QPushButton::clicked, this,
                   [this]() { navigate_forward(); });
  header_layout->addWidget(nav_forward_btn_);

  header_layout->addSpacing(6);

  auto* title_col = new QVBoxLayout();
  title_col->setSpacing(2);
  header_title_ = new QLabel("Overview", header);
  QFont hf = header_title_->font();
  hf.setPointSize(hf.pointSize() + 3);
  hf.setBold(true);
  header_title_->setFont(hf);
  header_title_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
  header_title_->setMinimumWidth(80);
  header_summary_ = new QLabel("", header);
  header_summary_->setObjectName("mutedLabel");
  header_summary_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
  header_summary_->setMinimumWidth(60);
  title_col->addWidget(header_title_);
  title_col->addWidget(header_summary_);
  header_layout->addLayout(title_col, 1);

  health_pill_ = new QLabel("Control: checking...", header);
  header_layout->addWidget(health_pill_);

  palette_btn_ = new QPushButton("Commands (Ctrl+K)", header);
  palette_btn_->setToolTip("Open command palette to jump to any screen or run actions (Ctrl+K)");
  QObject::connect(palette_btn_, &QPushButton::clicked, this,
                   [this]() { open_command_palette(); });
  header_layout->addWidget(palette_btn_);

  shortcuts_btn_ = new QPushButton("Shortcuts (F1)", header);
  shortcuts_btn_->setToolTip("Show keyboard shortcuts for the active screen and global bindings (F1)");
  QObject::connect(shortcuts_btn_, &QPushButton::clicked, this,
                   [this]() { open_shortcut_help(); });
  header_layout->addWidget(shortcuts_btn_);

  check_dashboard_btn_ = new QPushButton("Check dashboard", header);
  QObject::connect(check_dashboard_btn_, &QPushButton::clicked, this,
                   [this]() { check_control_health(); });
  header_layout->addWidget(check_dashboard_btn_);

  right_layout->addWidget(header);

  offline_banner_ = new QFrame(right);
  offline_banner_->setObjectName("offlineBanner");
  auto* banner_layout = new QHBoxLayout(offline_banner_);
  banner_layout->setContentsMargins(16, 8, 16, 8);
  banner_layout->setSpacing(10);
  offline_banner_label_ = new QLabel(
      "Control server offline — retrying automatically every 2 s.", offline_banner_);
  offline_banner_label_->setWordWrap(true);
  banner_layout->addWidget(offline_banner_label_, 1);

  start_server_btn_ = new QPushButton("Start server", offline_banner_);
  start_server_btn_->setVisible(launcher_ != nullptr);
  QObject::connect(start_server_btn_, &QPushButton::clicked, this, [this]() {
    if (!launcher_) return;
    if (banner_mode_ == BannerMode::Crashed) {
      launcher_->restart_server();
    } else {
      launcher_->ensure_running();
    }
  });
  banner_layout->addWidget(start_server_btn_);

  retry_now_btn_ = new QPushButton("Retry now", offline_banner_);
  QObject::connect(retry_now_btn_, &QPushButton::clicked, this,
                   [this]() { check_control_health(); });
  banner_layout->addWidget(retry_now_btn_);
  offline_banner_->hide();
  right_layout->addWidget(offline_banner_);

  stack_ = new QStackedWidget(right);
  right_layout->addWidget(stack_, 1);

  // Floating open-tasks tray: overlays the top-right of the screen area on every
  // screen; the header click drops it down / rolls it up (state kept in settings).
  task_tray_ = new TaskTrayWidget(right);
  // The toggle sits in the header bar next to Commands; the panel drops below it.
  header_layout->insertWidget(header_layout->indexOf(palette_btn_), task_tray_->header_button());
  task_tray_->set_collapsed(settings_ ? settings_->get_bool("ui.task_tray_collapsed", false)
                                      : false);
  QObject::connect(task_tray_, &TaskTrayWidget::collapsed_changed, this, [this](bool collapsed) {
    if (settings_) settings_->set_bool("ui.task_tray_collapsed", collapsed);
  });
  QObject::connect(task_tray_, &TaskTrayWidget::task_activated, this, [this](const QString& id) {
    navigate_to(NavigationRequest{"tasks", {{"open", id.toStdString()}}});
  });
  QObject::connect(task_tray_, &TaskTrayWidget::open_all_tasks_requested, this, [this]() {
    if (task_tray_) task_tray_->set_collapsed(true);
    navigate_to(NavigationRequest{"tasks", {}});
  });
  stack_->installEventFilter(this);

  splitter->addWidget(sidebar_);
  splitter->addWidget(right);
  splitter->setStretchFactor(0, 0);
  splitter->setStretchFactor(1, 1);
  common::LayoutStore::bind_splitter("window", "main", splitter, {240, 1120});
  root_layout->addWidget(splitter, 1);

  // Lane 28: Persistent status bar (server, GPU slots, running jobs, bus activity, font scale).
  persistent_status_bar_ = new QFrame(central);
  persistent_status_bar_->setObjectName(QStringLiteral("persistentStatusBar"));
  persistent_status_bar_->setAccessibleName(QStringLiteral("Persistent status bar"));
  auto* sb_layout = new QHBoxLayout(persistent_status_bar_);
  sb_layout->setContentsMargins(12, 4, 12, 4);
  sb_layout->setSpacing(8);

  footer_status_ = new QLabel(QStringLiteral("Ready"), persistent_status_bar_);
  footer_status_->setAccessibleName(QStringLiteral("Status message"));
  sb_layout->addWidget(footer_status_, 1);

  auto make_pill = [this](const QString& text, const QString& tip, const QString& a11y) {
    auto* btn = new QPushButton(text, persistent_status_bar_);
    btn->setObjectName(QStringLiteral("statusPill"));
    btn->setToolTip(tip);
    btn->setAccessibleName(a11y);
    btn->setCursor(Qt::PointingHandCursor);
    return btn;
  };

  status_server_pill_ = make_pill(QStringLiteral("Server: Offline"),
                                  QStringLiteral("Click to check control server health"),
                                  QStringLiteral("Server health status"));
  status_gpu_pill_ = make_pill(QStringLiteral("GPU: --"),
                               QStringLiteral("Open Command & Telemetry screen"),
                               QStringLiteral("GPU slot utilization"));
  status_jobs_pill_ = make_pill(QStringLiteral("Jobs: Idle"),
                                QStringLiteral("Open Job Queue screen"),
                                QStringLiteral("Running and queued jobs"));
  status_bus_pill_ = make_pill(QStringLiteral("Bus: 0 open"),
                               QStringLiteral("Open Agent Bus screen"),
                               QStringLiteral("Agent bus open claims"));

  QObject::connect(status_server_pill_, &QPushButton::clicked, this,
                   [this]() { check_control_health(); });
  QObject::connect(status_gpu_pill_, &QPushButton::clicked, this,
                   [this]() { navigate_to("telemetry"); });
  QObject::connect(status_jobs_pill_, &QPushButton::clicked, this,
                   [this]() { navigate_to("jobs"); });
  QObject::connect(status_bus_pill_, &QPushButton::clicked, this,
                   [this]() { navigate_to("bus"); });

  font_dec_btn_ = make_pill(QStringLiteral("A-"), QStringLiteral("Decrease font size (Ctrl+-)"),
                            QStringLiteral("Decrease font scale"));
  font_pct_btn_ = make_pill(QStringLiteral("100%"), QStringLiteral("Reset font size (Ctrl+0)"),
                            QStringLiteral("Current font scale"));
  font_inc_btn_ = make_pill(QStringLiteral("A+"), QStringLiteral("Increase font size (Ctrl+=)"),
                            QStringLiteral("Increase font scale"));
  QObject::connect(font_dec_btn_, &QPushButton::clicked, this,
                   [this]() { step_font_scale_by(-1); });
  QObject::connect(font_pct_btn_, &QPushButton::clicked, this, [this]() { set_font_scale(1.0); });
  QObject::connect(font_inc_btn_, &QPushButton::clicked, this,
                   [this]() { step_font_scale_by(1); });

  sb_layout->addWidget(status_server_pill_);
  sb_layout->addWidget(status_gpu_pill_);
  sb_layout->addWidget(status_jobs_pill_);
  sb_layout->addWidget(status_bus_pill_);
  sb_layout->addWidget(font_dec_btn_);
  sb_layout->addWidget(font_pct_btn_);
  sb_layout->addWidget(font_inc_btn_);
  root_layout->addWidget(persistent_status_bar_);

  // Lane 28: Non-blocking job completion/failure toast notification overlay.
  toast_overlay_ = new QFrame(right);
  toast_overlay_->setObjectName(QStringLiteral("toastOverlay"));
  toast_overlay_->setAccessibleName(QStringLiteral("Job notification"));
  auto* toast_l = new QHBoxLayout(toast_overlay_);
  toast_l->setContentsMargins(12, 8, 10, 8);
  toast_l->setSpacing(8);
  auto* toast_text = new QVBoxLayout();
  toast_text->setSpacing(2);
  toast_title_label_ = new QLabel(toast_overlay_);
  toast_title_label_->setStyleSheet(QStringLiteral("font-weight: bold;"));
  toast_detail_label_ = new QLabel(toast_overlay_);
  toast_detail_label_->setWordWrap(true);
  toast_text->addWidget(toast_title_label_);
  toast_text->addWidget(toast_detail_label_);
  toast_l->addLayout(toast_text, 1);
  toast_open_btn_ = new QPushButton(QStringLiteral("View"), toast_overlay_);
  auto* toast_close_btn = new QPushButton(QStringLiteral("×"), toast_overlay_);
  toast_close_btn->setAccessibleName(QStringLiteral("Dismiss notification"));
  toast_close_btn->setMaximumWidth(28);
  QObject::connect(toast_open_btn_, &QPushButton::clicked, this, [this]() {
    const std::string target = toast_target_screen_.empty() ? "jobs" : toast_target_screen_;
    dismiss_notification();
    navigate_to(target);
  });
  QObject::connect(toast_close_btn, &QPushButton::clicked, this,
                   [this]() { dismiss_notification(); });
  toast_l->addWidget(toast_open_btn_);
  toast_l->addWidget(toast_close_btn);
  toast_overlay_->hide();

  toast_timer_ = new QTimer(this);
  toast_timer_->setSingleShot(true);
  toast_timer_->setInterval(8000);
  QObject::connect(toast_timer_, &QTimer::timeout, this, [this]() { dismiss_notification(); });

  // Accessibility: clean names & logical tab order.
  if (nav_filter_) nav_filter_->setAccessibleName(QStringLiteral("Filter navigation screens"));
  if (nav_tree_) nav_tree_->setAccessibleName(QStringLiteral("Navigation sidebar"));
  if (theme_box_) theme_box_->setAccessibleName(QStringLiteral("Dashboard theme selector"));
  if (nav_filter_ && nav_tree_) QWidget::setTabOrder(nav_filter_, nav_tree_);

  setCentralWidget(central);
  update_status_bar_pills();

  // Global window shortcuts (#250 + Lane 28 font scaling): active across all screens.
  auto bind_shortcut = [this](const QKeySequence& seq, auto&& fn) {
    auto* sc = new QShortcut(seq, this);
    sc->setContext(Qt::WindowShortcut);
    QObject::connect(sc, &QShortcut::activated, this, std::forward<decltype(fn)>(fn));
  };
  bind_shortcut(QKeySequence(QStringLiteral("Ctrl+K")), [this]() { open_command_palette(); });
  bind_shortcut(QKeySequence(Qt::Key_F1), [this]() { open_shortcut_help(); });
  bind_shortcut(QKeySequence(Qt::Key_F5), [this]() { refresh_active_screen(); });
  bind_shortcut(QKeySequence(QStringLiteral("Ctrl+R")), [this]() { refresh_active_screen(); });
  bind_shortcut(QKeySequence(QStringLiteral("Ctrl+L")), [this]() { focus_nav_filter(); });
  bind_shortcut(QKeySequence(QStringLiteral("Ctrl+B")), [this]() { toggle_sidebar(); });
  bind_shortcut(QKeySequence(Qt::ALT | Qt::Key_Left), [this]() { navigate_back(); });
  bind_shortcut(QKeySequence(Qt::ALT | Qt::Key_Right), [this]() { navigate_forward(); });
  bind_shortcut(QKeySequence(QStringLiteral("Ctrl+[")), [this]() { cycle_screen(-1); });
  bind_shortcut(QKeySequence(QStringLiteral("Ctrl+]")), [this]() { cycle_screen(1); });
  bind_shortcut(QKeySequence(QStringLiteral("Ctrl+=")), [this]() { step_font_scale_by(1); });
  bind_shortcut(QKeySequence(QStringLiteral("Ctrl++")), [this]() { step_font_scale_by(1); });
  bind_shortcut(QKeySequence(QStringLiteral("Ctrl+-")), [this]() { step_font_scale_by(-1); });
  bind_shortcut(QKeySequence(QStringLiteral("Ctrl+0")), [this]() { set_font_scale(1.0); });

  // Window-scoped Escape handling (nav filter clear -> toast dismiss -> task tray collapse)
  // even when a child widget has focus, without interfering with dialogs or popups.
  new EscapeEventFilter([this](QWidget* target) { return handle_escape_for_widget(target); }, this);
}

ScreenContext MainWindow::make_context() const {
  auto* self = const_cast<MainWindow*>(this);
  ScreenContext ctx;
  ctx.api = api_;
  ctx.settings = settings_;
  ctx.data_root = screen_data_root_.empty() ? data_root_ : screen_data_root_;
  ctx.ca_data_root = data_root_;
  ctx.repo_root = repo_root_;
  ctx.navigate = [self](const NavigationRequest& req) { self->navigate_to(req); };
  ctx.set_status = [self](const std::string& msg) {
    self->footer_status_->setText(QString::fromStdString(msg));
  };
  return ctx;
}

void MainWindow::register_screen_factory(ScreenDescriptor descriptor,
                                         std::function<std::unique_ptr<Screen>()> factory) {
  if (descriptor.id.empty() || !factory) return;
  const std::string id = descriptor.id;
  const bool is_new = !screens_.count(id) && !screen_factories_.count(id);
  if (is_new) {
    screen_order_.push_back(id);
  }
  screen_factories_[id] = LazyFactory{std::move(descriptor), std::move(factory)};
  if (!defer_nav_rebuild_) {
    rebuild_nav_tree(nav_filter_ ? nav_filter_->text() : QString());
  }
}

void MainWindow::register_screen(std::unique_ptr<Screen> screen) {
  if (!screen) return;
  const ScreenDescriptor desc = screen->descriptor();
  if (desc.id.empty()) return;

  const bool is_new = !screens_.count(desc.id) && !screen_factories_.count(desc.id);
  const auto existing = screens_.find(desc.id);
  if (existing != screens_.end()) {
    if (QWidget* old_w = existing->second->widget()) {
      stack_->removeWidget(old_w);
    }
  } else if (is_new) {
    screen_order_.push_back(desc.id);
  }
  screen_factories_.erase(desc.id);

  screen->attach(make_context());
  if (QWidget* w = screen->widget()) {
    stack_->addWidget(w);
    if (desc.id == "tasks") {
      if (auto* tw = qobject_cast<tasks::TasksWidget*>(w)) {
        QObject::connect(tw, &tasks::TasksWidget::tasks_loaded, this,
                         [this](int, int, int unread) {
                           set_tasks_unread_count(unread);
                           refresh_tasks_unread();  // keep the task tray in step
                         });
      }
    }
  }
  screens_[desc.id] = std::move(screen);
  if (!defer_nav_rebuild_) {
    rebuild_nav_tree(nav_filter_ ? nav_filter_->text() : QString());
  }

  if (active_screen_id_ == desc.id) {
    navigate_to(NavigationRequest{desc.id, {}});
  }
}

Screen* MainWindow::ensure_screen_materialized(const std::string& resolved_id) const {
  if (auto it = screens_.find(resolved_id); it != screens_.end()) {
    return it->second.get();
  }
  auto fit = screen_factories_.find(resolved_id);
  if (fit == screen_factories_.end()) return nullptr;

  std::unique_ptr<Screen> created = fit->second.create();
  screen_factories_.erase(fit);
  if (!created) return nullptr;

  created->attach(make_context());
  if (QWidget* w = created->widget()) {
    stack_->addWidget(w);
    if (resolved_id == "tasks") {
      if (auto* tw = qobject_cast<tasks::TasksWidget*>(w)) {
        auto* self = const_cast<MainWindow*>(this);
        QObject::connect(tw, &tasks::TasksWidget::tasks_loaded, self,
                         [self](int, int, int unread) {
                           self->set_tasks_unread_count(unread);
                           self->refresh_tasks_unread();  // keep the task tray in step
                         });
      }
    }
  }
  Screen* ptr = created.get();
  screens_[resolved_id] = std::move(created);
  return ptr;
}

ScreenDescriptor MainWindow::descriptor_for_id(const std::string& id) const {
  if (auto it = screens_.find(id); it != screens_.end()) {
    return it->second->descriptor();
  }
  if (auto fit = screen_factories_.find(id); fit != screen_factories_.end()) {
    return fit->second.descriptor;
  }
  return {};
}

bool MainWindow::navigate_to(const std::string& uri_or_id) {
  return navigate_to(parse_navigation_uri(uri_or_id));
}

void MainWindow::cycle_screen(int delta) {
  if (screen_order_.empty() || delta == 0) return;
  const int n = static_cast<int>(screen_order_.size());
  int idx = 0;
  if (!active_screen_id_.empty()) {
    for (int i = 0; i < n; ++i) {
      if (screen_order_[static_cast<size_t>(i)] == active_screen_id_) {
        idx = i;
        break;
      }
    }
  }
  int next = idx % n;
  // Skip unknown ids; wrap at most once around the list.
  for (int step = 0; step < n; ++step) {
    next = (next + (delta > 0 ? 1 : -1) + n) % n;
    const std::string& id = screen_order_[static_cast<size_t>(next)];
    if (navigate_to(NavigationRequest{id, {}})) return;
  }
}

bool MainWindow::navigate_to(const NavigationRequest& request) {
  const bool directly_known =
      screens_.count(request.screen_id) > 0 || screen_factories_.count(request.screen_id) > 0;
  const std::string resolved_id =
      directly_known ? request.screen_id : resolve_screen_alias(request.screen_id);
  Screen* target = ensure_screen_materialized(resolved_id);
  if (!target) return false;

  if (!active_screen_id_.empty() && active_screen_id_ != resolved_id) {
    const auto prev = screens_.find(active_screen_id_);
    if (prev != screens_.end()) {
      prev->second->on_deactivated();
    }
  }

  active_screen_id_ = resolved_id;
  const ScreenDescriptor desc = target->descriptor();
  if (QWidget* w = target->widget()) {
    stack_->setCurrentWidget(w);
  }
  header_title_->setText(QString::fromStdString(desc.label));
  header_summary_->setText(QString::fromStdString(desc.summary));

  NavigationRequest normalized = request;
  normalized.screen_id = resolved_id;
  active_route_ = normalized;

  if (!navigating_history_) {
    const bool is_dup =
        nav_history_index_ >= 0 &&
        static_cast<size_t>(nav_history_index_) < nav_history_.size() &&
        same_navigation_request(nav_history_[static_cast<size_t>(nav_history_index_)], normalized);
    if (!is_dup) {
      if (nav_history_index_ + 1 < static_cast<int>(nav_history_.size())) {
        nav_history_.erase(nav_history_.begin() + nav_history_index_ + 1, nav_history_.end());
      }
      nav_history_.push_back(normalized);
      if (nav_history_.size() > kMaxNavHistory) {
        nav_history_.erase(nav_history_.begin());
      }
      nav_history_index_ = static_cast<int>(nav_history_.size()) - 1;
    }
  }
  update_nav_history_buttons();

  target->on_activated(normalized);

  common::LayoutStore::save_last_route(normalized);
  if (settings_) {
    settings_->set_string("ui.last_screen", resolved_id);
    settings_->save();
  }
  sync_nav_selection(resolved_id);
  return true;
}

bool MainWindow::can_go_back() const {
  return nav_history_index_ > 0 && !nav_history_.empty();
}

bool MainWindow::can_go_forward() const {
  return nav_history_index_ >= 0 &&
         nav_history_index_ + 1 < static_cast<int>(nav_history_.size());
}

bool MainWindow::navigate_back() {
  if (!can_go_back()) return false;
  const int prev_idx = nav_history_index_;
  const int target_idx = nav_history_index_ - 1;
  const NavigationRequest req = nav_history_[static_cast<size_t>(target_idx)];
  nav_history_index_ = target_idx;
  navigating_history_ = true;
  const bool ok = navigate_to(req);
  navigating_history_ = false;
  if (!ok) {
    nav_history_index_ = prev_idx;
  }
  update_nav_history_buttons();
  return ok;
}

bool MainWindow::navigate_forward() {
  if (!can_go_forward()) return false;
  const int prev_idx = nav_history_index_;
  const int target_idx = nav_history_index_ + 1;
  const NavigationRequest req = nav_history_[static_cast<size_t>(target_idx)];
  nav_history_index_ = target_idx;
  navigating_history_ = true;
  const bool ok = navigate_to(req);
  navigating_history_ = false;
  if (!ok) {
    nav_history_index_ = prev_idx;
  }
  update_nav_history_buttons();
  return ok;
}

void MainWindow::update_nav_history_buttons() {
  if (nav_back_btn_) nav_back_btn_->setEnabled(can_go_back());
  if (nav_forward_btn_) nav_forward_btn_->setEnabled(can_go_forward());
}

void MainWindow::set_sidebar_collapsed(bool collapsed) {
  apply_sidebar_collapsed(collapsed, true);
}

void MainWindow::apply_sidebar_collapsed(bool collapsed, bool persist) {
  if (sidebar_) {
    if (collapsed && !sidebar_->isHidden() && main_splitter_) {
      const QList<int> sizes = main_splitter_->sizes();
      if (!sizes.isEmpty() && sizes[0] >= 120) {
        last_sidebar_width_ = sizes[0];
      }
    }
    sidebar_->setVisible(!collapsed);
    if (!collapsed && main_splitter_) {
      const QList<int> sizes = main_splitter_->sizes();
      if (sizes.size() >= 2 && sizes[0] < 120) {
        const int total = std::max(width(), sizes[0] + sizes[1]);
        const int side_w = std::clamp(last_sidebar_width_, 160, 320);
        main_splitter_->setSizes({side_w, std::max(320, total - side_w)});
      }
    }
  }
  sidebar_collapsed_ = collapsed;
  if (sidebar_toggle_btn_) {
    sidebar_toggle_btn_->setToolTip(collapsed ? QStringLiteral("Show sidebar (Ctrl+B)")
                                              : QStringLiteral("Hide sidebar (Ctrl+B)"));
  }
  if (persist && settings_) {
    settings_->set_bool("ui.sidebar_collapsed", sidebar_collapsed_);
    settings_->save();
  }
  place_task_tray();
  place_toast_overlay();
}

void MainWindow::activate_from_external(const QString& video_path, const QString& screen_uri) {
  if (isMinimized()) {
    showNormal();
  }
  show();
  raise();
  activateWindow();

  if (!video_path.isEmpty()) {
    navigate_to(NavigationRequest{"extract", {{"video", video_path.toStdString()}}});
    footer_status_->setText("Opened video in existing dashboard window");
  } else if (!screen_uri.isEmpty()) {
    navigate_to(screen_uri.toStdString());
  }
}

Screen* MainWindow::screen_by_id(const std::string& id) const {
  const bool directly_known = screens_.count(id) > 0 || screen_factories_.count(id) > 0;
  const std::string resolved_id = directly_known ? id : resolve_screen_alias(id);
  return ensure_screen_materialized(resolved_id);
}

void MainWindow::set_nav_filter(const QString& query) {
  if (nav_filter_) nav_filter_->setText(query);
}

int MainWindow::visible_nav_item_count() const {
  int count = 0;
  for (int i = 0; i < nav_tree_->topLevelItemCount(); ++i) {
    count += nav_tree_->topLevelItem(i)->childCount();
  }
  return count;
}

QString MainWindow::nav_item_text(const std::string& screen_id) const {
  if (!nav_tree_) return {};
  const QString target = QString::fromStdString(screen_id);
  for (int i = 0; i < nav_tree_->topLevelItemCount(); ++i) {
    QTreeWidgetItem* group = nav_tree_->topLevelItem(i);
    for (int j = 0; j < group->childCount(); ++j) {
      QTreeWidgetItem* child = group->child(j);
      if (child->data(0, kRoleScreenId).toString() == target) {
        return child->text(0);
      }
    }
  }
  return {};
}

void MainWindow::rebuild_nav_tree(const QString& query) {
  nav_tree_->clear();
  std::vector<ScreenDescriptor> all;
  all.reserve(screen_order_.size());
  for (const auto& id : screen_order_) {
    const ScreenDescriptor d = descriptor_for_id(id);
    if (!d.id.empty()) all.push_back(d);
  }
  const auto filtered = filter_screens(all, query.toStdString());

  std::vector<std::string> groups = default_nav_groups();
  for (const auto& d : filtered) {
    if (std::find(groups.begin(), groups.end(), d.group) == groups.end()) {
      groups.push_back(d.group);
    }
  }

  for (const auto& group : groups) {
    QTreeWidgetItem* group_item = nullptr;
    for (const auto& d : filtered) {
      if (d.group != group) continue;
      if (!group_item) {
        group_item = new QTreeWidgetItem(nav_tree_);
        group_item->setText(0, QString::fromStdString(group));
        group_item->setFlags(Qt::ItemIsEnabled);
      }
      auto* child = new QTreeWidgetItem(group_item);
      child->setText(0, QString::fromStdString(d.label));
      child->setToolTip(0, QString::fromStdString(d.summary));
      child->setData(0, kRoleScreenId, QString::fromStdString(d.id));
    }
    if (group_item) {
      group_item->setExpanded(true);
    }
  }
  update_tasks_nav_badge();
  sync_nav_selection(active_screen_id_);
}

void MainWindow::sync_nav_selection(const std::string& screen_id) {
  if (!nav_tree_) return;
  const QSignalBlocker blocker(nav_tree_);
  if (screen_id.empty()) {
    nav_tree_->setCurrentItem(nullptr);
    nav_tree_->clearSelection();
    return;
  }
  const QString target = QString::fromStdString(screen_id);
  for (int i = 0; i < nav_tree_->topLevelItemCount(); ++i) {
    QTreeWidgetItem* group = nav_tree_->topLevelItem(i);
    if (!group) continue;
    for (int j = 0; j < group->childCount(); ++j) {
      QTreeWidgetItem* child = group->child(j);
      if (child && child->data(0, kRoleScreenId).toString() == target) {
        group->setExpanded(true);
        nav_tree_->clearSelection();
        nav_tree_->setCurrentItem(child);
        child->setSelected(true);
        nav_tree_->scrollToItem(child);
        return;
      }
    }
  }
  nav_tree_->setCurrentItem(nullptr);
  nav_tree_->clearSelection();
}

std::string MainWindow::selected_nav_screen_id() const {
  if (!nav_tree_) return {};
  QTreeWidgetItem* cur = nav_tree_->currentItem();
  if (!cur) return {};
  return cur->data(0, kRoleScreenId).toString().toStdString();
}

void MainWindow::update_tasks_nav_badge() {
  if (!nav_tree_) return;
  for (int i = 0; i < nav_tree_->topLevelItemCount(); ++i) {
    QTreeWidgetItem* group = nav_tree_->topLevelItem(i);
    for (int j = 0; j < group->childCount(); ++j) {
      QTreeWidgetItem* child = group->child(j);
      if (child->data(0, kRoleScreenId).toString() == "tasks") {
        QFont f = child->font(0);
        if (tasks_unread_count_ > 0) {
          child->setText(0, QString("Tasks (%1)").arg(tasks_unread_count_));
          f.setBold(true);
          const QColor accent =
              (current_theme_ == "parchment") ? QColor("#b33b2e") : QColor("#f5b041");
          child->setForeground(0, QBrush(accent));
        } else {
          child->setText(0, "Tasks");
          f.setBold(false);
          child->setData(0, Qt::ForegroundRole, QVariant());
        }
        child->setFont(0, f);
        return;
      }
    }
  }
}

void MainWindow::set_tasks_unread_count(int unread) {
  const int clamped = std::max(0, unread);
  if (tasks_unread_count_ == clamped) {
    update_tasks_nav_badge();
    return;
  }
  tasks_unread_count_ = clamped;
  update_tasks_nav_badge();
}

void MainWindow::refresh_tasks_unread() {
  if (!api_ || tasks_unread_in_flight_) return;
  tasks_unread_in_flight_ = true;
  api_->get_json("/tasks", [this](const ApiResponse& res) {
    tasks_unread_in_flight_ = false;
    if (res.ok && res.json.isObject()) {
      set_tasks_unread_count(res.json.object().value("unread").toInt(0));
      if (task_tray_) {
        tasks::TaskList list;
        if (tasks::parse_task_list_json(res.raw_body.toStdString(), list)) {
          task_tray_->set_task_list(list);
          place_task_tray();
        }
      }
    }
  });
}

void MainWindow::place_task_tray() {
  if (task_tray_ && stack_) task_tray_->reposition(stack_->y() + 8);
}

void MainWindow::place_toast_overlay() {
  if (!toast_overlay_ || !stack_ || !toast_overlay_->isVisible()) return;
  QWidget* parent_w = toast_overlay_->parentWidget();
  if (!parent_w) return;
  toast_overlay_->adjustSize();
  const int w = std::clamp(toast_overlay_->sizeHint().width(), 280, std::max(280, parent_w->width() - 32));
  const int h = toast_overlay_->sizeHint().height();
  const int x = std::max(12, parent_w->width() - w - 16);
  const int y = std::max(12, parent_w->height() - h - 14);
  toast_overlay_->setGeometry(x, y, w, h);
  toast_overlay_->raise();
}

bool MainWindow::eventFilter(QObject* watched, QEvent* event) {
  if (watched == stack_ &&
      (event->type() == QEvent::Resize || event->type() == QEvent::Move ||
       event->type() == QEvent::Show)) {
    place_task_tray();
    place_toast_overlay();
  }
  return QMainWindow::eventFilter(watched, event);
}

bool MainWindow::handle_escape_for_widget(QWidget* target) {
  if (!target || target->window() != this) return false;
  if (QApplication::activeModalWidget() != nullptr ||
      QApplication::activePopupWidget() != nullptr) {
    return false;
  }
  if (nav_filter_ && target == nav_filter_ && !nav_filter_->text().isEmpty()) {
    nav_filter_->clear();
    return true;
  }
  if (notification_visible()) {
    dismiss_notification();
    return true;
  }
  if (task_tray_ && task_tray_->panel_shown() && !task_tray_->is_collapsed()) {
    task_tray_->set_collapsed(true);
    return true;
  }
  return false;
}

void MainWindow::keyPressEvent(QKeyEvent* event) {
  if (event->key() == Qt::Key_Escape && handle_escape_for_widget(this)) {
    event->accept();
    return;
  }
  QMainWindow::keyPressEvent(event);
}

bool MainWindow::is_offline_banner_visible() const {
  return offline_banner_ != nullptr && !offline_banner_->isHidden();
}

QString MainWindow::offline_banner_text() const {
  return offline_banner_label_ ? offline_banner_label_->text() : QString();
}

QString MainWindow::start_server_button_text() const {
  return start_server_btn_ ? start_server_btn_->text() : QString();
}

QString MainWindow::health_pill_text() const {
  return health_pill_ ? health_pill_->text() : QString();
}

void MainWindow::update_offline_banner(BannerMode mode, const QString& detail) {
  banner_mode_ = mode;
  if (!offline_banner_ || !offline_banner_label_) return;
  if (mode == BannerMode::Hidden) {
    offline_banner_->hide();
    return;
  }
  const QString reason =
      detail.trimmed().isEmpty() ? QString("Connection refused") : detail.trimmed();
  if (mode == BannerMode::Crashed) {
    offline_banner_label_->setText(
        QString("Control server stopped unexpectedly (%1) — click Restart server to relaunch.")
            .arg(reason));
    if (start_server_btn_) {
      start_server_btn_->setText("Restart server");
      start_server_btn_->setVisible(launcher_ != nullptr);
    }
  } else if (mode == BannerMode::PortBusy) {
    offline_banner_label_->setText(
        QString("%1 — stop that process or pick a free port on the Server screen (or set CA_CONTROL_URL).")
            .arg(reason));
    if (start_server_btn_) {
      start_server_btn_->setVisible(false);
    }
  } else {
    offline_banner_label_->setText(
        QString("Control server offline (%1) — retrying automatically every 2 s.").arg(reason));
    if (start_server_btn_) {
      start_server_btn_->setText("Start server");
      start_server_btn_->setVisible(launcher_ != nullptr);
    }
  }
  offline_banner_->show();
}

void MainWindow::check_control_health() {
  if (!api_) {
    control_online_ = false;
    health_pill_->setText("Control: no client");
    update_offline_banner(BannerMode::Offline, "No API client configured");
    return;
  }
  if (health_check_in_flight_) return;
  health_check_in_flight_ = true;
  if (!control_online_ && !is_offline_banner_visible()) {
    health_pill_->setText("Control: checking...");
  }
  api_->check_health([this](const ApiResponse& res) {
    health_check_in_flight_ = false;
    const bool is_dashboard_health =
        res.ok && res.status == 200 && ca::is_control_health(res.raw_body.toStdString());
    if (is_dashboard_health) {
      const QString svc = QString::fromLatin1(ca::kControlService);
      const bool was_online = control_online_;
      control_online_ = true;
      status_bar_state_.server_online = true;
      update_status_bar_pills();
      health_pill_->setText("Control: online (" + svc + ")");
      update_offline_banner(BannerMode::Hidden, {});
      if (health_timer_) {
        health_timer_->start(10000);
      }
      refresh_tasks_unread();
      refresh_status_bar();
      if (!was_online || !reactivated_online_) {
        reactivated_online_ = true;
        footer_status_->setText("Control server online");
        if (!active_screen_id_.empty()) {
          if (Screen* cur = screen_by_id(active_screen_id_)) {
            const NavigationRequest req = (active_route_.screen_id == active_screen_id_)
                                              ? active_route_
                                              : NavigationRequest{active_screen_id_, {}};
            cur->on_activated(req);
          }
        }
      }
    } else if (res.status > 0) {
      // Another HTTP server answered on our control port.
      control_online_ = false;
      reactivated_online_ = false;
      health_pill_->setText("Control: port busy");
      const int port = api_ ? api_->base_url().port : ca::kDefaultControlPort;
      const QString msg = QString("Port %1 is taken by another process (HTTP %2, not CA control)")
                              .arg(port)
                              .arg(res.status);
      update_offline_banner(BannerMode::PortBusy, msg);
      footer_status_->setText(msg);
      if (health_timer_) {
        health_timer_->start(2000);
      }
    } else {
      control_online_ = false;
      status_bar_state_.server_online = false;
      update_status_bar_pills();
      reactivated_online_ = false;
      const QString err = res.error.isEmpty() ? QString("Control server unreachable") : res.error;
      if (banner_mode_ == BannerMode::Crashed) {
        health_pill_->setText("Control: crashed");
      } else {
        health_pill_->setText("Control: offline");
        update_offline_banner(BannerMode::Offline, err);
      }
      footer_status_->setText(err);
      if (health_timer_) {
        health_timer_->start(2000);
      }
    }
  });
}

void MainWindow::apply_theme(const std::string& theme_id) {
  const std::string clean = normalize_theme_id(theme_id);
  current_theme_ = clean;
  // Painted widgets read the palette from this; set it before the restyle repaints them.
  setProperty("theme_id", QString::fromStdString(clean));
  setStyleSheet(QString::fromStdString(stylesheet_for_theme(clean, font_scale_)));
  update_tasks_nav_badge();
  update_status_bar_pills();
  if (theme_box_) {
    const int idx = theme_box_->findData(QString::fromStdString(clean));
    if (idx >= 0 && theme_box_->currentIndex() != idx) {
      theme_box_->blockSignals(true);
      theme_box_->setCurrentIndex(idx);
      theme_box_->blockSignals(false);
    }
  }
  if (settings_) {
    settings_->set_string("ui.theme", clean);
    settings_->save();
  }
}

void MainWindow::set_font_scale(double scale) {
  const double clamped = clamp_font_scale(scale);
  if (std::fabs(clamped - font_scale_) < 1e-4) return;
  font_scale_ = clamped;
  setStyleSheet(QString::fromStdString(stylesheet_for_theme(current_theme_, font_scale_)));
  update_status_bar_pills();
  if (settings_) {
    settings_->set_string("ui.font_scale", std::to_string(font_scale_));
    settings_->save();
  }
}

void MainWindow::step_font_scale_by(int delta_steps) {
  set_font_scale(step_font_scale(font_scale_, delta_steps));
}

void MainWindow::update_status_bar_pills() {
  auto set_pill = [](QPushButton* btn, const std::string& text, const char* tone) {
    if (!btn) return;
    btn->setText(QString::fromStdString(text));
    btn->setProperty("pillTone", QString::fromLatin1(tone));
    if (QStyle* s = btn->style()) {
      s->unpolish(btn);
      s->polish(btn);
    }
  };
  set_pill(status_server_pill_, format_server_pill(status_bar_state_),
           status_bar_state_.server_online ? "ok" : "error");
  const char* gpu_tone = status_bar_state_.gpu_total <= 0
                             ? "muted"
                             : (status_bar_state_.gpu_busy > 0 ? "warn" : "ok");
  set_pill(status_gpu_pill_, format_gpu_pill(status_bar_state_), gpu_tone);
  const char* jobs_tone =
      (status_bar_state_.jobs_running > 0 || status_bar_state_.jobs_queued > 0) ? "warn" : "muted";
  set_pill(status_jobs_pill_, format_jobs_pill(status_bar_state_), jobs_tone);
  const char* bus_tone = status_bar_state_.bus_stale_claims > 0
                             ? "warn"
                             : (status_bar_state_.bus_open_claims > 0 ? "ok" : "muted");
  set_pill(status_bus_pill_, format_bus_pill(status_bar_state_), bus_tone);
  if (font_pct_btn_) {
    font_pct_btn_->setText(QString::fromStdString(format_font_scale_pct(font_scale_)));
  }
}

void MainWindow::ingest_status_payloads(const std::string& gpu_json,
                                        const std::string& jobs_json,
                                        const std::string& bus_json) {
  if (!gpu_json.empty()) parse_gpu_lock_summary(gpu_json, status_bar_state_);
  if (!jobs_json.empty()) {
    int running = 0;
    int queued = 0;
    if (parse_jobs_summary(jobs_json, running, queued)) {
      status_bar_state_.jobs_running = running;
      status_bar_state_.jobs_queued = queued;
    }
    const auto notes = job_notifier_.ingest_json(jobs_json, "jobs");
    if (!notes.empty()) push_notification(notes.back());
  }
  if (!bus_json.empty()) parse_bus_claims_summary(bus_json, status_bar_state_);
  update_status_bar_pills();
}

void MainWindow::refresh_status_bar() {
  if (!api_ || !control_online_) return;
  api_->get_json("/research/gpu-lock", [this](const ApiResponse& res) {
    if (res.ok) {
      parse_gpu_lock_summary(res.raw_body.toStdString(), status_bar_state_);
      update_status_bar_pills();
    }
  });
  api_->get_json("/workbench/runs", [this](const ApiResponse& res) {
    if (res.ok) {
      ingest_status_payloads("", res.raw_body.toStdString(), "");
    }
  });
  api_->get_json("/bus/claims", [this](const ApiResponse& res) {
    if (res.ok) {
      parse_bus_claims_summary(res.raw_body.toStdString(), status_bar_state_);
      update_status_bar_pills();
    }
  });
}

void MainWindow::push_notification(const JobNotification& note) {
  if (!toast_overlay_ || !toast_title_label_ || !toast_detail_label_) return;
  toast_target_screen_ = note.target_screen;
  toast_title_label_->setText(QString::fromStdString(note.title));
  toast_detail_label_->setText(QString::fromStdString(note.detail));
  const char* sev = note.severity == NotificationSeverity::Error
                        ? "error"
                        : (note.severity == NotificationSeverity::Success ? "ok" : "info");
  toast_overlay_->setProperty("toastSeverity", QString::fromLatin1(sev));
  if (QStyle* s = toast_overlay_->style()) {
    s->unpolish(toast_overlay_);
    s->polish(toast_overlay_);
  }
  toast_overlay_->show();
  place_toast_overlay();
  if (toast_timer_) toast_timer_->start();
  if (footer_status_) footer_status_->setText(QString::fromStdString(note.title));
}

void MainWindow::dismiss_notification() {
  if (toast_timer_) toast_timer_->stop();
  if (toast_overlay_) toast_overlay_->hide();
}

bool MainWindow::notification_visible() const {
  return toast_overlay_ != nullptr && !toast_overlay_->isHidden();
}

QString MainWindow::notification_text() const {
  return toast_title_label_ ? toast_title_label_->text() : QString();
}

QString MainWindow::status_gpu_pill_text() const {
  return status_gpu_pill_ ? status_gpu_pill_->text() : QString();
}

QString MainWindow::status_jobs_pill_text() const {
  return status_jobs_pill_ ? status_jobs_pill_->text() : QString();
}

QString MainWindow::status_bus_pill_text() const {
  return status_bus_pill_ ? status_bus_pill_->text() : QString();
}

void MainWindow::focus_nav_filter() {
  if (!nav_filter_) return;
  if (sidebar_collapsed_) {
    set_sidebar_collapsed(false);
  }
  nav_filter_->setFocus(Qt::ShortcutFocusReason);
  nav_filter_->selectAll();
}

void MainWindow::refresh_active_screen() {
  if (active_screen_id_.empty()) return;
  auto it = screens_.find(active_screen_id_);
  if (it == screens_.end() || !it->second) return;
  const std::string label = it->second->descriptor().label;
  it->second->on_activated(NavigationRequest{active_screen_id_, {}});
  if (footer_status_) {
    footer_status_->setText(
        QString("Refreshed %1").arg(QString::fromStdString(label.empty() ? active_screen_id_ : label)));
  }
}

std::vector<PaletteEntry> MainWindow::collect_palette_entries(
    std::vector<std::function<void()>>* action_callbacks) const {
  auto* self = const_cast<MainWindow*>(this);
  std::vector<PaletteEntry> entries;
  if (action_callbacks) action_callbacks->clear();

  auto push_action = [&](std::string id,
                         std::string label,
                         std::string category,
                         std::string shortcut,
                         std::string keywords,
                         PaletteKind kind,
                         std::function<void()> fn) {
    PaletteEntry e;
    e.id = std::move(id);
    e.label = std::move(label);
    e.category = std::move(category);
    e.shortcut = std::move(shortcut);
    e.keywords = std::move(keywords);
    e.kind = kind;
    if (action_callbacks) {
      e.action_index = action_callbacks->size();
      action_callbacks->push_back(std::move(fn));
    }
    entries.push_back(std::move(e));
  };

  // 1. Active screen commands registered dynamically via rp::dashboard::Screen::commands().
  std::string active_label = "Current Screen";
  bool screen_provides_refresh = false;
  if (!active_screen_id_.empty()) {
    const ScreenDescriptor active_desc = descriptor_for_id(active_screen_id_);
    if (!active_desc.label.empty()) active_label = active_desc.label;
    if (auto it = screens_.find(active_screen_id_); it != screens_.end() && it->second) {
      for (auto& cmd : it->second->commands()) {
        if (cmd.label.empty() || !cmd.invoke) continue;
        if (cmd.shortcut == "F5" || cmd.shortcut == "F5 / Ctrl+R") {
          screen_provides_refresh = true;
        }
        std::string cat = cmd.category.empty() ? active_label : cmd.category;
        std::string cid = cmd.id.empty() ? (active_screen_id_ + "." + cmd.label) : cmd.id;
        push_action(std::move(cid), std::move(cmd.label), std::move(cat), std::move(cmd.shortcut),
                    std::move(cmd.keywords), PaletteKind::ScreenAction, std::move(cmd.invoke));
      }
    }
  }

  // 2. Global dashboard actions.
  if (!screen_provides_refresh) {
    push_action("global.refresh", "Refresh " + active_label, "Global", "F5",
                "reload refresh sync active screen", PaletteKind::GlobalAction,
                [self]() { self->refresh_active_screen(); });
  }
  push_action("global.shortcuts", "Show Keyboard Shortcuts", "Global", "F1",
              "help keys bindings hotkeys shortcuts overlay", PaletteKind::GlobalAction,
              [self]() { self->open_shortcut_help(); });
  push_action("global.health", "Check Control Server Health", "Global", "",
              "control server status ping reconnect online offline", PaletteKind::GlobalAction,
              [self]() { self->check_control_health(); });
  push_action("global.nav_filter", "Focus Sidebar Screen Filter", "Global", "Ctrl+L",
              "sidebar search filter navigation screens", PaletteKind::GlobalAction,
              [self]() { self->focus_nav_filter(); });
  push_action("global.sidebar.toggle", "Toggle Navigation Sidebar", "Global", "Ctrl+B",
              "sidebar collapse expand hide show navigation", PaletteKind::GlobalAction,
              [self]() { self->toggle_sidebar(); });
  push_action("global.nav.back", "Navigate Back", "Global", "Alt+Left",
              "back history previous route navigation", PaletteKind::GlobalAction,
              [self]() { self->navigate_back(); });
  push_action("global.nav.forward", "Navigate Forward", "Global", "Alt+Right",
              "forward history next route navigation", PaletteKind::GlobalAction,
              [self]() { self->navigate_forward(); });
  push_action("global.screen.prev", "Previous Screen", "Global", "Ctrl+[",
              "previous screen cycle navigation", PaletteKind::GlobalAction,
              [self]() { self->cycle_screen(-1); });
  push_action("global.screen.next", "Next Screen", "Global", "Ctrl+]",
              "next screen cycle navigation", PaletteKind::GlobalAction,
              [self]() { self->cycle_screen(1); });
  push_action("global.tray.collapse", "Collapse Task Tray", "Global", "Esc",
              "tasks tray hide overlay escape", PaletteKind::GlobalAction, [self]() {
                if (self->task_tray_ && self->task_tray_->panel_shown()) {
                  self->task_tray_->set_collapsed(true);
                }
              });
  push_action("global.reset_layout", "Reset Window Layout & Screen Filters", "Global", "",
              "reset clear layout window geometry state splitters filters sort default",
              PaletteKind::GlobalAction, [self]() { self->reset_layout(); });
  push_action("global.theme.velvet", "Switch Theme: Velvet", "Global", "",
              "theme appearance dark velvet warm", PaletteKind::GlobalAction,
              [self]() { self->apply_theme("velvet"); });
  push_action("global.theme.obsidian", "Switch Theme: Obsidian", "Global", "",
              "theme appearance dark obsidian violet", PaletteKind::GlobalAction,
              [self]() { self->apply_theme("obsidian"); });
  push_action("global.theme.parchment", "Switch Theme: Parchment", "Global", "",
              "theme appearance light parchment paper", PaletteKind::GlobalAction,
              [self]() { self->apply_theme("parchment"); });
  push_action("global.font_up", "Increase Font Size", "Accessibility", "Ctrl+=",
              "font scale zoom larger accessibility text", PaletteKind::GlobalAction,
              [self]() { self->step_font_scale_by(1); });
  push_action("global.font_down", "Decrease Font Size", "Accessibility", "Ctrl+-",
              "font scale zoom smaller accessibility text", PaletteKind::GlobalAction,
              [self]() { self->step_font_scale_by(-1); });
  push_action("global.font_reset", "Reset Font Size (100%)", "Accessibility", "Ctrl+0",
              "font scale reset default 100 accessibility text", PaletteKind::GlobalAction,
              [self]() { self->set_font_scale(1.0); });
  push_action("global.dismiss_toast", "Dismiss Notification Toast", "Global", "Esc",
              "toast notification dismiss clear hide", PaletteKind::GlobalAction,
              [self]() { self->dismiss_notification(); });

  // 3. Jump commands for all registered screens without eagerly materializing lazy widgets.
  for (const auto& id : screen_order_) {
    const ScreenDescriptor d = descriptor_for_id(id);
    if (d.id.empty()) continue;
    PaletteEntry e;
    e.id = "screen." + d.id;
    e.label = "Go to " + d.label;
    e.category = d.group.empty() ? "Screens" : d.group;
    e.keywords = d.id + " " + d.label + " " + d.summary;
    e.kind = PaletteKind::ScreenJump;
    e.screen_id = d.id;
    entries.push_back(std::move(e));
  }

  return entries;
}

std::vector<ShortcutGroup> MainWindow::collect_shortcut_groups() const {
  std::string active_label = "Dashboard";
  std::vector<ShortcutHint> screen_shortcuts;
  if (!active_screen_id_.empty()) {
    const ScreenDescriptor active_desc = descriptor_for_id(active_screen_id_);
    if (!active_desc.label.empty()) active_label = active_desc.label;
    if (auto it = screens_.find(active_screen_id_); it != screens_.end() && it->second) {
      screen_shortcuts = it->second->shortcuts();
    }
  }
  return build_shortcut_groups(active_label, screen_shortcuts, default_global_shortcuts());
}

CommandPaletteDialog* MainWindow::open_command_palette() {
  if (shortcut_help_dialog_) {
    shortcut_help_dialog_->close();
  }
  if (palette_dialog_) {
    palette_dialog_->show();
    palette_dialog_->raise();
    palette_dialog_->activateWindow();
    return palette_dialog_.data();
  }

  auto callbacks = std::make_shared<std::vector<std::function<void()>>>();
  std::vector<PaletteEntry> entries = collect_palette_entries(callbacks.get());

  auto* dlg = new CommandPaletteDialog(
      std::move(entries),
      [this, callbacks](const PaletteEntry& chosen) {
        if (chosen.kind == PaletteKind::ScreenJump) {
          if (!chosen.screen_id.empty()) {
            navigate_to(NavigationRequest{chosen.screen_id, {}});
            if (footer_status_) {
              footer_status_->setText(
                  QString("Jumped to %1").arg(QString::fromStdString(chosen.label)));
            }
          }
          return;
        }
        if (chosen.action_index < callbacks->size() && (*callbacks)[chosen.action_index]) {
          (*callbacks)[chosen.action_index]();
        }
      },
      current_theme_, this);
  dlg->setWindowModality(Qt::WindowModal);
  dlg->setAttribute(Qt::WA_DeleteOnClose);
  palette_dialog_ = dlg;
  dlg->show();
  dlg->raise();
  dlg->activateWindow();
  return dlg;
}

ShortcutHelpDialog* MainWindow::open_shortcut_help() {
  if (palette_dialog_) {
    palette_dialog_->close();
  }
  if (shortcut_help_dialog_) {
    shortcut_help_dialog_->show();
    shortcut_help_dialog_->raise();
    shortcut_help_dialog_->activateWindow();
    return shortcut_help_dialog_.data();
  }

  std::string active_label = "Dashboard";
  if (!active_screen_id_.empty()) {
    const ScreenDescriptor active_desc = descriptor_for_id(active_screen_id_);
    if (!active_desc.label.empty()) active_label = active_desc.label;
  }

  auto* dlg = new ShortcutHelpDialog(active_label, collect_shortcut_groups(), current_theme_, this);
  dlg->setWindowModality(Qt::WindowModal);
  dlg->setAttribute(Qt::WA_DeleteOnClose);
  shortcut_help_dialog_ = dlg;
  dlg->show();
  dlg->raise();
  dlg->activateWindow();
  return dlg;
}

void MainWindow::reset_layout() {
  common::LayoutStore::clear_all();
  if (settings_) {
    settings_->set_string("ui.last_screen", "overview");
    settings_->set_bool("ui.sidebar_collapsed", false);
    settings_->set_bool("window.has_pos", false);
    settings_->set_bool("window.maximized", false);
    settings_->set_int("window.width", 1360);
    settings_->set_int("window.height", 860);
    settings_->save();
  }

  if (isMaximized()) {
    showNormal();
  }
  resize(1360, 860);
  apply_sidebar_collapsed(false, false);
  if (main_splitter_) {
    main_splitter_->setSizes({240, 1120});
  }
  if (nav_filter_) {
    nav_filter_->clear();
  }
  for (auto& kv : screens_) {
    if (kv.second) {
      kv.second->on_layout_reset();
    }
  }
  if (footer_status_) {
    footer_status_->setText("Reset window layout, splitters, and screen filters to defaults.");
  }
}

void MainWindow::save_layout_state() {
  save_window_geometry();
}

void MainWindow::restore_window_geometry() {
  if (common::LayoutStore::restore_window(this)) {
    return;
  }
  const int w = std::max(800, settings_ ? settings_->get_int("window.width", 1360) : 1360);
  const int h = std::max(600, settings_ ? settings_->get_int("window.height", 860) : 860);
  resize(w, h);

  if (settings_ && settings_->get_bool("window.has_pos", false)) {
    int x = settings_->get_int("window.x", 80);
    int y = settings_->get_int("window.y", 60);
    const QRect candidate(x, y, w, h);
    bool on_any_screen = false;
    for (QScreen* scr : QGuiApplication::screens()) {
      if (scr && scr->availableGeometry().intersects(candidate)) {
        on_any_screen = true;
        break;
      }
    }
    if (!on_any_screen) {
      if (QScreen* primary = QGuiApplication::primaryScreen()) {
        const QRect avail = primary->availableGeometry();
        x = std::clamp(x, avail.left(), std::max(avail.left(), avail.right() - w));
        y = std::clamp(y, avail.top(), std::max(avail.top(), avail.bottom() - h));
      }
    }
    move(x, y);
  }

  if (settings_ && settings_->get_bool("window.maximized", false)) {
    setWindowState(windowState() | Qt::WindowMaximized);
  }
}

void MainWindow::save_window_geometry() {
  common::LayoutStore::save_window(this);
  if (main_splitter_) {
    common::LayoutStore::save_splitter("window", "main", main_splitter_);
  }
  if (!settings_) return;
  const bool maximized = isMaximized();
  const QRect g = maximized && normalGeometry().isValid() ? normalGeometry() : geometry();
  settings_->set_int("window.width", std::max(800, g.width()));
  settings_->set_int("window.height", std::max(600, g.height()));
  settings_->set_int("window.x", g.x());
  settings_->set_int("window.y", g.y());
  settings_->set_bool("window.has_pos", true);
  settings_->set_bool("window.maximized", maximized);
  settings_->save();
}

void MainWindow::paintEvent(QPaintEvent* event) {
  QMainWindow::paintEvent(event);
  if (!first_painted_) {
    first_painted_ = true;
    emit first_painted();
  }
}

void MainWindow::closeEvent(QCloseEvent* event) {
  for (auto& kv : screens_) {
    if (!kv.second->can_close()) {
      event->ignore();
      return;
    }
  }
  if (health_timer_) {
    health_timer_->stop();
  }
  if (status_bar_timer_) {
    status_bar_timer_->stop();
  }
  if (toast_timer_) {
    toast_timer_->stop();
  }
  save_window_geometry();
  if (launcher_) {
    launcher_->stop_if_owned();
  }
  event->accept();
}

}  // namespace rp::dashboard
