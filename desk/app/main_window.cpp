#include "desk/app/main_window.hpp"

#include <QFont>
#include <QFrame>
#include <QHBoxLayout>
#include <QSplitter>
#include <QStatusBar>
#include <QTreeWidgetItem>
#include <QVBoxLayout>
#include <QWidget>

#include <algorithm>
#include <utility>

#include "desk/app/extract_screen.hpp"
#include "desk/screens/stats/stats_screen.hpp"
#include "desk/screens/economy/economy_screen.hpp"
#include "desk/screens/report/report_screen.hpp"
#include "desk/screens/crawl/crawl_screen.hpp"
#include "desk/screens/blind/blind_screen.hpp"
#include "desk/screens/editor/editor_screen.hpp"
#include "desk/app/placeholder_screen.hpp"
#include "desk/core/nav_registry.hpp"
#include "desk/core/url_policy.hpp"
#include "desk/screens/jobs/register.hpp"
#include "desk/screens/library/register.hpp"
#include "desk/screens/overview/register.hpp"
#include "desk/screens/drafts/drafts_screen.hpp"
#include "desk/screens/presets/presets_screen.hpp"
#include "desk/screens/provenance/provenance_screen.hpp"
#include "desk/screens/review/review_screen.hpp"
#include "desk/screens/search/search_screen.hpp"
#include "desk/screens/stitch/stitch_screen.hpp"
#include "desk/screens/stitch/workspace_screen.hpp"
#include "desk/screens/tasks/register.hpp"
#include "desk/screens/curate/register.hpp"
#include "desk/screens/dataset/register.hpp"
#include "desk/screens/gallery/register.hpp"
#include "desk/screens/inspect/register.hpp"
#include "desk/screens/media/register.hpp"
#include "desk/screens/review/review_screen.hpp"
#include "desk/screens/stitch/stitch_screen.hpp"
#include "desk/screens/stitch/workspace_screen.hpp"
#include "desk/screens/studio/register.hpp"
#include "desk/screens/training/training_screen.hpp"

namespace rp::desk {

namespace {

constexpr int kRoleScreenId = Qt::UserRole + 1;

QString stylesheet_for_theme(const std::string& theme_id) {
  if (theme_id == "parchment") {
    return R"(
      QMainWindow, QWidget { background: #f4ece0; color: #261911; }
      QTreeWidget, QLineEdit, QComboBox { background: #fcf8f2; border: 1px solid #d4c3aa; padding: 4px; }
      QPushButton { background: #b33b2e; color: #fcf8f2; border: none; padding: 5px 10px; border-radius: 4px; }
      QFrame#headerBar { border-bottom: 1px solid #d4c3aa; }
    )";
  }
  if (theme_id == "obsidian") {
    return R"(
      QMainWindow, QWidget { background: #0d1017; color: #edf2fa; }
      QTreeWidget, QLineEdit, QComboBox { background: #171d2b; border: 1px solid #2d374d; padding: 4px; }
      QPushButton { background: #c06cf5; color: #0d1017; border: none; padding: 5px 10px; border-radius: 4px; }
      QFrame#headerBar { border-bottom: 1px solid #2d374d; }
    )";
  }
  // Default: velvet
  return R"(
    QMainWindow, QWidget { background: #140d0a; color: #f0e2d0; }
    QTreeWidget, QLineEdit, QComboBox { background: #221711; border: 1px solid #463022; padding: 4px; }
    QPushButton { background: #d15648; color: #180f0a; border: none; padding: 5px 10px; border-radius: 4px; }
    QFrame#headerBar { border-bottom: 1px solid #463022; }
  )";
}

}  // namespace

MainWindow::MainWindow(ApiClient* api,
                       SettingsStore* settings,
                       ServerLauncher* launcher,
                       std::string data_root,
                       std::string repo_root,
                       QWidget* parent)
    : QMainWindow(parent),
      api_(api),
      settings_(settings),
      launcher_(launcher),
      data_root_(std::move(data_root)),
      repo_root_(std::move(repo_root)) {
  setWindowTitle("Rogue Play Desk (Native)");
  build_ui();

  // Populate default screen slots with honest placeholders, then register the
  // real native Qt screens implemented across lanes #217/#218/#219/#221.
  for (const auto& desc : default_screen_descriptors()) {
    register_screen(std::make_unique<PlaceholderScreen>(desc, stack_));
  }
  register_screen(std::make_unique<ExtractScreen>(stack_));
  register_screen(std::make_unique<review::ReviewScreen>());
  register_screen(std::make_unique<stitch::StitchScreen>());
  register_screen(std::make_unique<stitch::StitchWorkspaceScreen>());
  register_screen(tasks::create_tasks_screen(stack_));
  register_screen(overview::create_overview_screen(stack_));
  register_screen(jobs::create_jobs_screen(stack_));
  register_screen(library::create_library_screen(stack_));
  register_screen(curate::create_curate_screen(stack_));
  register_screen(dataset::create_dataset_screen(stack_));
  register_screen(inspect::create_inspect_screen(stack_));
  register_screen(gallery::create_gallery_screen(stack_));
  register_screen(media::create_media_screen(stack_));
  register_screen(studio::create_studio_screen(stack_));
  // #229: Training, Drafts, Presets, Provenance and Search as real native
  // screens (Qt-free cores + Qt widgets), replacing their placeholders.
  register_screen(std::make_unique<training::TrainingScreen>(stack_));
  register_screen(std::make_unique<drafts::DraftsScreen>(stack_));
  register_screen(std::make_unique<presets::PresetsScreen>(stack_));
  register_screen(std::make_unique<provenance::ProvenanceScreen>(stack_));
  register_screen(std::make_unique<search::SearchScreen>(stack_));
  register_screen(std::make_unique<stats::StatsScreen>());
  register_screen(std::make_unique<economy::EconomyScreen>());
  register_screen(std::make_unique<report::ReportScreen>());
  register_screen(std::make_unique<crawl::CrawlScreen>());
  register_screen(std::make_unique<blind::BlindScreen>());
  register_screen(std::make_unique<editor::EditorScreen>());

  const std::string saved_theme =
      settings_ ? settings_->get_string("ui.theme", "velvet") : "velvet";
  apply_theme(saved_theme);

  const int w = settings_ ? settings_->get_int("window.width", 1360) : 1360;
  const int h = settings_ ? settings_->get_int("window.height", 860) : 860;
  resize(std::max(800, w), std::max(600, h));

  if (launcher_) {
    QObject::connect(launcher_, &ServerLauncher::status_changed, this,
                     [this](const QString& msg) { footer_status_->setText(msg); });
    QObject::connect(launcher_, &ServerLauncher::server_error, this,
                     [this](const QString& msg) {
                       health_pill_->setText("Control: error");
                       footer_status_->setText(msg);
                     });
    QObject::connect(launcher_, &ServerLauncher::server_ready, this, [this](bool) {
      check_control_health();
      if (!active_screen_id_.empty()) {
        if (Screen* cur = screen_by_id(active_screen_id_)) {
          cur->on_activated(NavigationRequest{active_screen_id_, {}});
        }
      }
    });
  }

  const std::string initial_screen =
      settings_ ? settings_->get_string("ui.last_screen", "overview") : "overview";
  if (!navigate_to(initial_screen)) {
    navigate_to("overview");
  }
}

void MainWindow::build_ui() {
  auto* central = new QWidget(this);
  auto* root_layout = new QHBoxLayout(central);
  root_layout->setContentsMargins(0, 0, 0, 0);
  root_layout->setSpacing(0);

  auto* splitter = new QSplitter(Qt::Horizontal, central);

  // Left navigation sidebar
  auto* sidebar = new QWidget(splitter);
  sidebar->setMinimumWidth(220);
  sidebar->setMaximumWidth(320);
  auto* side_layout = new QVBoxLayout(sidebar);
  side_layout->setContentsMargins(10, 12, 10, 12);
  side_layout->setSpacing(8);

  auto* brand = new QLabel("Rogue Play Desk", sidebar);
  QFont bf = brand->font();
  bf.setPointSize(bf.pointSize() + 2);
  bf.setBold(true);
  brand->setFont(bf);
  side_layout->addWidget(brand);

  nav_filter_ = new QLineEdit(sidebar);
  nav_filter_->setPlaceholderText("Filter screens...");
  QObject::connect(nav_filter_, &QLineEdit::textChanged, this,
                   [this](const QString& q) { rebuild_nav_tree(q); });
  side_layout->addWidget(nav_filter_);

  nav_tree_ = new QTreeWidget(sidebar);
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
  theme_row->addWidget(new QLabel("Theme:", sidebar));
  theme_box_ = new QComboBox(sidebar);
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

  // Right content area: header bar + stacked screens
  auto* right = new QWidget(splitter);
  auto* right_layout = new QVBoxLayout(right);
  right_layout->setContentsMargins(0, 0, 0, 0);
  right_layout->setSpacing(0);

  auto* header = new QFrame(right);
  header->setObjectName("headerBar");
  auto* header_layout = new QHBoxLayout(header);
  header_layout->setContentsMargins(16, 10, 16, 10);

  auto* title_col = new QVBoxLayout();
  title_col->setSpacing(2);
  header_title_ = new QLabel("Overview", header);
  QFont hf = header_title_->font();
  hf.setPointSize(hf.pointSize() + 3);
  hf.setBold(true);
  header_title_->setFont(hf);
  header_summary_ = new QLabel("", header);
  title_col->addWidget(header_title_);
  title_col->addWidget(header_summary_);
  header_layout->addLayout(title_col, 1);

  health_pill_ = new QLabel("Control: checking...", header);
  header_layout->addWidget(health_pill_);

  check_desk_btn_ = new QPushButton("Check desk", header);
  QObject::connect(check_desk_btn_, &QPushButton::clicked, this,
                   [this]() { check_control_health(); });
  header_layout->addWidget(check_desk_btn_);

  right_layout->addWidget(header);

  stack_ = new QStackedWidget(right);
  right_layout->addWidget(stack_, 1);

  splitter->addWidget(sidebar);
  splitter->addWidget(right);
  splitter->setStretchFactor(0, 0);
  splitter->setStretchFactor(1, 1);
  root_layout->addWidget(splitter);
  setCentralWidget(central);

  footer_status_ = new QLabel("Ready", this);
  statusBar()->addWidget(footer_status_, 1);
}

ScreenContext MainWindow::make_context() {
  ScreenContext ctx;
  ctx.api = api_;
  ctx.settings = settings_;
  ctx.data_root = data_root_;
  ctx.repo_root = repo_root_;
  ctx.navigate = [this](const NavigationRequest& req) { navigate_to(req); };
  ctx.set_status = [this](const std::string& msg) {
    footer_status_->setText(QString::fromStdString(msg));
  };
  return ctx;
}

void MainWindow::register_screen(std::unique_ptr<Screen> screen) {
  if (!screen) return;
  const ScreenDescriptor desc = screen->descriptor();
  if (desc.id.empty()) return;

  const auto existing = screens_.find(desc.id);
  if (existing != screens_.end()) {
    if (QWidget* old_w = existing->second->widget()) {
      stack_->removeWidget(old_w);
    }
  } else {
    screen_order_.push_back(desc.id);
  }

  screen->attach(make_context());
  if (QWidget* w = screen->widget()) {
    stack_->addWidget(w);
  }
  screens_[desc.id] = std::move(screen);
  rebuild_nav_tree(nav_filter_ ? nav_filter_->text() : QString());

  if (active_screen_id_ == desc.id) {
    navigate_to(NavigationRequest{desc.id, {}});
  }
}

bool MainWindow::navigate_to(const std::string& uri_or_id) {
  return navigate_to(parse_navigation_uri(uri_or_id));
}

bool MainWindow::navigate_to(const NavigationRequest& request) {
  const std::string resolved_id =
      screens_.count(request.screen_id) ? request.screen_id : resolve_screen_alias(request.screen_id);
  const auto it = screens_.find(resolved_id);
  if (it == screens_.end()) return false;

  if (!active_screen_id_.empty() && active_screen_id_ != resolved_id) {
    const auto prev = screens_.find(active_screen_id_);
    if (prev != screens_.end()) {
      prev->second->on_deactivated();
    }
  }

  active_screen_id_ = resolved_id;
  Screen* target = it->second.get();
  const ScreenDescriptor desc = target->descriptor();
  if (QWidget* w = target->widget()) {
    stack_->setCurrentWidget(w);
  }
  header_title_->setText(QString::fromStdString(desc.label));
  header_summary_->setText(QString::fromStdString(desc.summary));

  NavigationRequest normalized = request;
  normalized.screen_id = resolved_id;
  target->on_activated(normalized);

  if (settings_) {
    settings_->set_string("ui.last_screen", resolved_id);
    settings_->save();
  }
  return true;
}

Screen* MainWindow::screen_by_id(const std::string& id) const {
  const std::string resolved_id = screens_.count(id) ? id : resolve_screen_alias(id);
  const auto it = screens_.find(resolved_id);
  return (it != screens_.end()) ? it->second.get() : nullptr;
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

void MainWindow::rebuild_nav_tree(const QString& query) {
  nav_tree_->clear();
  std::vector<ScreenDescriptor> all;
  all.reserve(screen_order_.size());
  for (const auto& id : screen_order_) {
    const auto it = screens_.find(id);
    if (it != screens_.end()) all.push_back(it->second->descriptor());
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
}

void MainWindow::check_control_health() {
  if (!api_) {
    health_pill_->setText("Control: no client");
    return;
  }
  health_pill_->setText("Control: checking...");
  api_->check_health([this](const ApiResponse& res) {
    if (res.ok && res.json.isObject() && res.json.object().value("ok").toBool()) {
      const QString svc = res.json.object().value("service").toString("rogue-play-desk");
      health_pill_->setText("Control: online (" + svc + ")");
      // The initial activation usually fired before the control server finished
      // booting (autostart is async), which leaves the screen empty until the
      // user re-navigates. Re-activate the active screen once per online spell.
      if (!reactivated_online_ && !active_screen_id_.empty()) {
        reactivated_online_ = true;
        navigate_to(active_screen_id_);
      }
    } else {
      health_pill_->setText("Control: offline");
      reactivated_online_ = false;
      if (!res.error.isEmpty()) {
        footer_status_->setText(res.error);
      }
    }
  });
}

void MainWindow::apply_theme(const std::string& theme_id) {
  const std::string clean =
      (theme_id == "obsidian" || theme_id == "parchment") ? theme_id : "velvet";
  setStyleSheet(stylesheet_for_theme(clean));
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

void MainWindow::closeEvent(QCloseEvent* event) {
  for (auto& kv : screens_) {
    if (!kv.second->can_close()) {
      event->ignore();
      return;
    }
  }
  if (settings_) {
    settings_->set_int("window.width", width());
    settings_->set_int("window.height", height());
    settings_->save();
  }
  if (launcher_) {
    launcher_->stop_if_owned();
  }
  event->accept();
}

}  // namespace rp::desk
