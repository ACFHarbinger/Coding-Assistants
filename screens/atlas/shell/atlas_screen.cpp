#include "dashboard/screens/atlas/shell/atlas_screen.hpp"

#include "dashboard/screens/atlas/shell/atlas_completeness_card.hpp"
#include "dashboard/screens/atlas/shell/atlas_connection_panel.hpp"
#include "dashboard/screens/atlas/shell/atlas_docs_health_panel.hpp"
#include "dashboard/screens/atlas/shell/atlas_mentions_section.hpp"
#include "dashboard/screens/atlas/shell/atlas_retired_names_panel.hpp"
#include "dashboard/screens/atlas/shell/atlas_saved_views_panel.hpp"

#include <QAction>
#include <QApplication>
#include <QClipboard>
#include <QColor>
#include <QDate>
#include <QDesktopServices>
#include <QDialog>
#include <QEasingCurve>
#include <QFile>
#include <QFont>
#include <QFontDatabase>
#include <QFrame>
#include <QGraphicsOpacityEffect>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QImage>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMenu>
#include <QMessageBox>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QPen>
#include <QPlainTextEdit>
#include <QPropertyAnimation>
#include <QPushButton>
#include <QScrollArea>
#include <QScrollBar>
#include <QSet>
#include <QShortcut>
#include <QSplitter>
#include <QStackedWidget>
#include <QTextBlock>
#include <QTextCursor>
#include <QTextStream>
#include <QToolButton>
#include <QUrl>
#include <QVBoxLayout>
#include <QVariantAnimation>

#include <algorithm>
#include <iterator>
#include <cmath>
#include <utility>

#include "dashboard/core/api/api_client.hpp"
#include "dashboard/screens/atlas/graph/atlas_graph_widget.hpp"
#include "dashboard/screens/atlas/map/atlas_map_widget.hpp"
#include "dashboard/screens/atlas/shell/atlas_changes_panel.hpp"
#include "dashboard/screens/atlas/shell/atlas_commit_diff_dialog.hpp"
#include "dashboard/screens/atlas/shell/atlas_decisions_panel.hpp"
#include "dashboard/screens/atlas/shell/atlas_open_questions_panel.hpp"
#include "dashboard/screens/atlas/tiles/atlas_poster_export.hpp"
#include "dashboard/screens/atlas/tiles/atlas_tiles_widget.hpp"
#include "dashboard/screens/common/layout_store.hpp"
#ifdef RP_ATLAS_HAS_GRAPH_3D
#include "dashboard/screens/atlas/graph3d/atlas_graph_3d_window.hpp"
#endif
#ifdef RP_ATLAS_HAS_BUILDING_VIEWER
#include "dashboard/screens/atlas/buildings/atlas_building_viewer.hpp"
#endif
#ifdef RP_ATLAS_HAS_SCENE_VIEW
#include "dashboard/screens/atlas/scene/scene_viewport.hpp"
#endif

namespace rp::dashboard::atlas_shell {

namespace {

constexpr const char* kScreenId = "atlas";

QString chip_style(const QString& bg, const QString& fg, const QString& border,
                   bool dashed = false) {
  return QStringLiteral(
             "QLabel { background: %1; color: %2; border: 1px %4 %3; "
             "border-radius: 9px; padding: 2px 8px; font-weight: bold; font-size: 11px; }")
      .arg(bg, fg, border, dashed ? QStringLiteral("dashed") : QStringLiteral("solid"));
}

QString confidence_chip_style(const std::string& raw_conf) {
  std::string c = raw_conf;
  std::transform(c.begin(), c.end(), c.begin(),
                 [](unsigned char ch) { return static_cast<char>(std::tolower(ch)); });
  if (c == "overseer" || c == "overseer_reviewed") {
    return chip_style("#3a2b12", "#f6d37b", "#d9a74a", false);
  }
  if (c == "doc") {
    return chip_style("#18332a", "#8ae6c1", "#3e9b78", false);
  }
  if (c == "drafted") {
    return chip_style("#152d36", "#8ee2f7", "#48b6d4", true);
  }
  if (c == "inferred") {
    return chip_style("#3b2312", "#f7ba74", "#e38b3b", true);
  }
  return chip_style("#2d2220", "#d4c3b3", "#8c7565", true);
}

QColor confidence_rim_color(const std::string& raw_conf) {
  std::string c = raw_conf;
  std::transform(c.begin(), c.end(), c.begin(),
                 [](unsigned char ch) { return static_cast<char>(std::tolower(ch)); });
  if (c == "overseer" || c == "overseer_reviewed") return QColor("#e5b254");
  if (c == "doc") return QColor("#5ed4a4");
  if (c == "drafted") return QColor("#5ac6e4");
  if (c == "inferred") return QColor("#ee9442");
  return QColor("#9e9084");
}

bool is_dashed_confidence(const std::string& raw_conf) {
  std::string c = raw_conf;
  std::transform(c.begin(), c.end(), c.begin(),
                 [](unsigned char ch) { return static_cast<char>(std::tolower(ch)); });
  return c == "inferred" || c == "open" || c == "drafted" || c.empty();
}

QString pill_button_style(const QString& bg, const QString& fg, const QString& border,
                          const QString& checked_bg, const QString& checked_fg,
                          const QString& checked_border) {
  return QStringLiteral(
             "QPushButton { background: %1; color: %2; border: 1px solid %3; "
             "border-radius: 12px; padding: 4px 9px; font-weight: bold; font-size: 12px; }"
             "QPushButton:hover { border-color: #e5b254; }"
             "QPushButton:checked { background: %4; color: %5; border: 1px solid %6; }")
      .arg(bg, fg, border, checked_bg, checked_fg, checked_border);
}

QString normalize_q(const QString& s) { return s.trimmed().toLower(); }

bool matches_query(const QString& needle, const std::string& hay) {
  if (needle.isEmpty()) return true;
  return QString::fromStdString(hay).toLower().contains(needle);
}

bool region_matches_search(const AtlasRegion& r, const QString& needle) {
  if (needle.isEmpty()) return true;
  if (matches_query(needle, r.id) || matches_query(needle, r.title) ||
      matches_query(needle, r.description)) {
    return true;
  }
  for (const auto& a : r.aliases) {
    if (matches_query(needle, a)) return true;
  }
  for (const auto& c : r.characters) {
    if (matches_query(needle, c.character_id) || matches_query(needle, c.role)) return true;
  }
  return false;
}

bool character_matches_search(const AtlasCharacter& c, const QString& needle) {
  if (needle.isEmpty()) return true;
  if (matches_query(needle, c.id) || matches_query(needle, c.name) ||
      matches_query(needle, c.kind)) {
    return true;
  }
  for (const auto& a : c.aliases) {
    if (matches_query(needle, a)) return true;
  }
  return false;
}

QImage crop_top_weighted_square(const QImage& src, double top_bias = 0.06) {
  if (src.isNull()) return {};
  // Tall full-body character sheets (height > 1.18 * width) zoom into an upper
  // head-and-shoulders crop for circular portrait framing; medallions (top_bias >= 0.25)
  // and square/landscape portraits keep full-width framing.
  if (top_bias < 0.25 && src.height() > static_cast<int>(std::round(src.width() * 1.18))) {
    const int side = std::max(1, static_cast<int>(std::round(src.width() * 0.62)));
    const int x = (src.width() - side) / 2;
    const int y = static_cast<int>(std::round(src.height() * 0.03));
    return src.copy(x, std::clamp(y, 0, std::max(0, src.height() - side)), side, side);
  }
  const int side = std::min(src.width(), src.height());
  const int x = (src.width() - side) / 2;
  const int y = static_cast<int>(std::round((src.height() - side) * top_bias));
  return src.copy(x, std::clamp(y, 0, src.height() - side), side, side);
}

}  // namespace

class ClickableCardFrame : public QFrame {
  Q_OBJECT

 public:
  explicit ClickableCardFrame(QWidget* parent = nullptr) : QFrame(parent) {
    setCursor(Qt::PointingHandCursor);
  }

 signals:
  void clicked();

 protected:
  void mouseReleaseEvent(QMouseEvent* ev) override {
    if (ev && ev->button() == Qt::LeftButton && rect().contains(ev->position().toPoint())) {
      emit clicked();
      ev->accept();
      return;
    }
    QFrame::mouseReleaseEvent(ev);
  }
};

// ===========================================================================
// Crisp CPU QPainter circular portrait / medallion widget (U0 Mockups 01 & 02).
// Renders all 4 U1 portrait states (T0, T1/T2, T0 MASK, '?') + confidence rims.
// ===========================================================================
class AtlasAvatarWidget : public QWidget {
  Q_OBJECT

 public:
  explicit AtlasAvatarWidget(int diameter_px, QWidget* parent = nullptr)
      : QWidget(parent), diameter_(diameter_px) {
    const int pad = (diameter_ >= 72) ? 14 : 4;
    setFixedSize(diameter_ + pad, diameter_ + pad);
  }

  void set_character_visual(const QString& initials, PortraitVisualState state,
                            const QString& tier_badge, const QColor& rim_color, bool dashed_rim,
                            const QImage& image = QImage()) {
    initials_ = initials;
    state_ = state;
    tier_badge_ = tier_badge;
    rim_color_ = rim_color;
    dashed_rim_ = dashed_rim;
    outer_dashed_cyan_ = false;
    desaturate_ = false;
    top_crop_bias_ = 0.05;
    image_ = image;
    update();
  }

  void set_region_visual(const QString& initials, const QColor& rim_color, bool dashed_rim,
                         bool outer_drafted_cyan, bool inferred_desat,
                         const QImage& medallion = QImage()) {
    initials_ = initials;
    state_ = medallion.isNull() ? PortraitVisualState::Missing : PortraitVisualState::NormalT0;
    tier_badge_.clear();
    rim_color_ = rim_color;
    dashed_rim_ = dashed_rim;
    outer_dashed_cyan_ = outer_drafted_cyan;
    desaturate_ = inferred_desat;
    top_crop_bias_ = 0.5;
    image_ = medallion;
    update();
  }

  void set_image(const QImage& image) {
    image_ = image;
    update();
  }

  PortraitVisualState visual_state() const { return state_; }
  bool has_image() const { return !image_.isNull(); }

 protected:
  void paintEvent(QPaintEvent*) override {
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing, true);
    p.setRenderHint(QPainter::SmoothPixmapTransform, true);

    const bool draw_bottom_badge =
        (diameter_ >= 72 && !tier_badge_.isEmpty() &&
         !(state_ == PortraitVisualState::SafeMasked && image_.isNull()));
    const qreal cx = width() * 0.5;
    const qreal cy = draw_bottom_badge ? (height() * 0.5 - 4.0) : (height() * 0.5);
    const qreal r = diameter_ * 0.5;
    const QRectF circle(cx - r, cy - r, diameter_, diameter_);

    // Optional cyan dashed outer ring for Overseer + Drafted coordinates (Rule 3).
    if (outer_dashed_cyan_) {
      p.setBrush(Qt::NoBrush);
      p.setPen(QPen(QColor("#5ac6e4"), 1.8, Qt::DashLine));
      p.drawEllipse(circle.adjusted(-4.0, -4.0, 4.0, 4.0));
    }

    // Clip circular interior.
    QPainterPath clip;
    clip.addEllipse(circle);
    p.save();
    p.setClipPath(clip);

    if (!image_.isNull()) {
      QImage sq = crop_top_weighted_square(image_, top_crop_bias_);
      if (desaturate_) {
        QImage gray = sq.convertToFormat(QImage::Format_Grayscale8)
                          .convertToFormat(QImage::Format_ARGB32);
        QImage blended(sq.size(), QImage::Format_ARGB32);
        QPainter bp(&blended);
        bp.drawImage(0, 0, sq);
        bp.setOpacity(0.50);
        bp.drawImage(0, 0, gray);
        sq = blended;
      }
      p.drawImage(circle, sq);
    } else if (state_ == PortraitVisualState::SafeMasked) {
      // Offline Safe Share mask visual (when live server bytes aren't attached yet).
      p.fillRect(circle, QColor("#2f1d23"));
      p.setPen(Qt::NoPen);
      p.setBrush(QColor(238, 148, 66, 48));
      p.drawEllipse(QPointF(cx, cy - r * 0.16), r * 0.28, r * 0.28);
      p.drawEllipse(QPointF(cx, cy + r * 0.56), r * 0.56, r * 0.44);
      if (diameter_ >= 64) {
        const QRectF pill(cx - r * 0.64, cy - 11.0, r * 1.28, 22.0);
        p.setBrush(QColor(20, 13, 11, 228));
        p.setPen(QPen(QColor("#ee9442"), 1.3, Qt::DashLine));
        p.drawRoundedRect(pill, 6.0, 6.0);
        QFont f = font();
        f.setBold(true);
        f.setPointSize(8);
        p.setFont(f);
        p.setPen(QColor("#ee9442"));
        p.drawText(pill, Qt::AlignCenter, QStringLiteral("T0 MASK"));
      }
    } else {
      // Missing portrait ('?') or monogram placeholder — never invented art (Rule 5).
      const bool missing = (state_ == PortraitVisualState::Missing);
      p.fillRect(circle, missing ? QColor("#2a201d") : QColor("#231c28"));
      if (!missing) {
        p.setPen(Qt::NoPen);
        p.setBrush(QColor(255, 255, 255, 18));
        p.drawEllipse(QPointF(cx, cy - r * 0.22), r * 0.24, r * 0.24);
        p.drawEllipse(QPointF(cx, cy + r * 0.52), r * 0.52, r * 0.42);
      }
      QFont f = font();
      f.setBold(true);
      f.setPointSize(diameter_ >= 72 ? 22 : 11);
      p.setFont(f);
      p.setPen(missing ? QColor("#9e9084") : QColor("#f2e6d6"));
      p.drawText(circle, Qt::AlignCenter, missing ? QStringLiteral("?") : initials_);
    }
    p.restore();

    // Confidence-coded rim.
    const bool use_dashed =
        dashed_rim_ || state_ == PortraitVisualState::SafeMasked ||
        state_ == PortraitVisualState::Missing;
    const QColor rim = (state_ == PortraitVisualState::SafeMasked)
                           ? QColor("#ee9442")
                           : (state_ == PortraitVisualState::Missing ? QColor("#9e9084")
                                                                     : rim_color_);
    p.setBrush(Qt::NoBrush);
    p.setPen(QPen(rim, diameter_ >= 72 ? 2.6 : 1.6, use_dashed ? Qt::DashLine : Qt::SolidLine));
    p.drawEllipse(circle);

    // Optional bottom-center tier badge on hero portraits (96 px).
    if (draw_bottom_badge) {
      QFont bf = font();
      bf.setBold(true);
      bf.setPointSize(8);
      p.setFont(bf);
      const QFontMetrics fm(bf);
      const int bw = std::max(34, fm.horizontalAdvance(tier_badge_) + 14);
      const QRectF pill(cx - bw * 0.5, circle.bottom() - 9.0, bw, 17.0);
      const bool masked = (state_ == PortraitVisualState::SafeMasked);
      const bool t0 = (state_ == PortraitVisualState::NormalT0);
      const QColor bg = masked ? QColor("#3c2312") : (t0 ? QColor("#16342a") : QColor("#2a201d"));
      const QColor fg = masked ? QColor("#ee9442") : (t0 ? QColor("#5ed4a4") : QColor("#e5b254"));
      p.setBrush(bg);
      p.setPen(QPen(fg, 1.1, masked ? Qt::DashLine : Qt::SolidLine));
      p.drawRoundedRect(pill, 8.0, 8.0);
      p.setPen(fg);
      p.drawText(pill, Qt::AlignCenter, tier_badge_);
    }
  }

 private:
  int diameter_ = 96;
  QString initials_ = "?";
  PortraitVisualState state_ = PortraitVisualState::Missing;
  QString tier_badge_;
  QColor rim_color_ = QColor("#9e9084");
  bool dashed_rim_ = true;
  bool outer_dashed_cyan_ = false;
  bool desaturate_ = false;
  double top_crop_bias_ = 0.05;
  QImage image_;
};

// ===========================================================================
// AtlasWidget implementation (U3 layout, animations, side-panel portraits)
// ===========================================================================
AtlasWidget::AtlasWidget(QWidget* parent) : QWidget(parent) {
  build_ui();
  restore_persisted_filters();
  load_saved_views_from_store();
  rebuild_saved_views_menu();
  sync_toolbar_state();
  sync_drawer_tabs();
  refresh_inspector(false);
}

AtlasWidget::~AtlasWidget() {
  close_3d_graph_window();
  close_building_viewer();
}

void AtlasWidget::set_api_client(rp::dashboard::ApiClient* api) {
  api_ = api;
  if (changes_panel_) changes_panel_->set_api_client(api_);
  if (decisions_panel_) decisions_panel_->set_api_client(api_);
  if (active_commit_diff_dialog_) active_commit_diff_dialog_->set_api_client(api_);
  if (map_widget_) map_widget_->set_api_client(api_);  // U4 pin portraits via /lore/portrait
#ifdef RP_ATLAS_HAS_GRAPH_3D
  if (auto* w = graph_3d_window()) w->set_api_client(api_);
#endif
}

void AtlasWidget::build_ui() {
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(8, 6, 8, 8);
  root->setSpacing(6);

  // Shared ScreenStatusStrip (#252): Loading / Empty / Error / Recover.
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this]() { reload(); });
  root->addWidget(status_strip_);

  // Slim 44 px 3-zone header bar (U0 Mockup 01).
  auto* header_bar = new QFrame(this);
  header_bar->setFixedHeight(44);
  header_bar->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
  header_bar->setStyleSheet(
      "QFrame { background: #1c130f; border: 1px solid #463022; border-radius: 8px; }");
  auto* bar = new QHBoxLayout(header_bar);
  bar->setContentsMargins(8, 4, 8, 4);
  bar->setSpacing(4);

  auto configure_header_button = [](QAbstractButton* btn) {
    btn->setCursor(Qt::PointingHandCursor);
    btn->setSizePolicy(QSizePolicy::Fixed, QSizePolicy::Fixed);
  };

  // Zone 1 (Left): View segmented pills + 3D Graph Pop-Out trigger.
  map_view_btn_ = new QPushButton(QStringLiteral("Map"), header_bar);
  map_view_btn_->setCheckable(true);
  map_view_btn_->setChecked(true);
  configure_header_button(map_view_btn_);
  map_view_btn_->setToolTip(QStringLiteral("World Map view (M)"));
  map_view_btn_->setStyleSheet(
      pill_button_style("#261a14", "#f0e2d0", "#4e3729", "#e5b254", "#110b09", "#e5b254"));
  connect(map_view_btn_, &QPushButton::clicked, this,
          [this]() { set_view_mode(AtlasViewMode::Map); });
  bar->addWidget(map_view_btn_);

  graph_view_btn_ = new QPushButton(QStringLiteral("2D Graph"), header_bar);
  graph_view_btn_->setCheckable(true);
  configure_header_button(graph_view_btn_);
  graph_view_btn_->setToolTip(QStringLiteral("§7 Relationship Graph 2D view (M)"));
  graph_view_btn_->setStyleSheet(
      pill_button_style("#261a14", "#f0e2d0", "#4e3729", "#e5b254", "#110b09", "#e5b254"));
  connect(graph_view_btn_, &QPushButton::clicked, this,
          [this]() { set_view_mode(AtlasViewMode::Graph); });
  bar->addWidget(graph_view_btn_);

  graph_3d_btn_ = new QPushButton(QStringLiteral("3D Graph ↗"), header_bar);
  configure_header_button(graph_3d_btn_);
  graph_3d_btn_->setToolTip(QStringLiteral(
      "Open §7 Relationship Graph in an independent Qt Quick 3D pop-out window (Shift+M)"));
  graph_3d_btn_->setStyleSheet(
      pill_button_style("#261a14", "#e5b254", "#76563e", "#16342a", "#5ed4a4", "#5ed4a4"));
  connect(graph_3d_btn_, &QPushButton::clicked, this, [this]() {
    emit open_3d_graph_requested();
    open_3d_graph_window();
  });
#ifndef RP_ATLAS_HAS_GRAPH_3D
  graph_3d_btn_->setEnabled(false);
  graph_3d_btn_->setToolTip(
      QStringLiteral("Qt Quick 3D module not present in this build (2D Graph remains active)"));
#endif
  bar->addWidget(graph_3d_btn_);

  // Zone 2 (Center): Unified search & filter input.
  search_edit_ = new QLineEdit(header_bar);
  search_edit_->setPlaceholderText(QStringLiteral("Search pins, cast, factions, edges… (/)"));
  search_edit_->setToolTip(QStringLiteral(
      "Filter pins, cast, factions, edges, and open gaps (/ to focus, Esc to clear, Ctrl+K for commands)"));
  search_edit_->setClearButtonEnabled(true);
  search_edit_->setMinimumWidth(140);
  search_edit_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
  search_edit_->installEventFilter(this);
  search_edit_->setStyleSheet(
      "QLineEdit { background: #120c09; color: #f2e6d6; border: 1px solid #4e3729; "
      "border-radius: 12px; padding: 4px 10px; }"
      "QLineEdit:focus { border-color: #e5b254; }");
  connect(search_edit_, &QLineEdit::textChanged, this, [this](const QString& q) {
    if (!restoring_filters_) {
      rp::dashboard::common::LayoutStore::save_filter_string(kScreenId, "search", q);
    }
    if (map_widget_) map_widget_->set_search_query(q);
    sync_graph_filters();
    refresh_directory();
    refresh_open_gaps();
    if (open_questions_panel_) open_questions_panel_->set_search_query(q);
    if (docs_health_panel_) docs_health_panel_->set_search_query(q);
    if (decisions_panel_) decisions_panel_->set_search_query(q);
    if (retired_names_panel_) retired_names_panel_->set_search_query(q);
  });
  bar->addWidget(search_edit_, 1);

  // Zone 3 (Right): Semantic toggle pills + compact Tools dropdown.
  undecided_btn_ = new QPushButton(QStringLiteral("Undecided"), header_bar);
  undecided_btn_->setCheckable(true);
  configure_header_button(undecided_btn_);
  undecided_btn_->setToolTip(QStringLiteral(
      "Show only pins & characters with inferred/open placement, drafted coords, or untyped links (U)"));
  undecided_btn_->setStyleSheet(
      pill_button_style("#261a14", "#b6a18d", "#4e3729", "#3c2312", "#ee9442", "#ee9442"));
  connect(undecided_btn_, &QPushButton::toggled, this, [this](bool on) { set_undecided_only(on); });
  bar->addWidget(undecided_btn_);

  mechanics_btn_ = new QPushButton(QStringLiteral("GDD: OFF"), header_bar);
  mechanics_btn_->setCheckable(true);
  mechanics_btn_->setChecked(false);  // Roadmap Rule 4: ALWAYS default OFF.
  configure_header_button(mechanics_btn_);
  mechanics_btn_->setToolTip(QStringLiteral(
      "Reveal GDD mechanics notes ([H], stage numbers, raw UVs, plate SHA-256) (G). Off by default."));
  mechanics_btn_->setStyleSheet(
      pill_button_style("#261a14", "#847060", "#4e3729", "#3c2312", "#ee9442", "#ee9442"));
  connect(mechanics_btn_, &QPushButton::toggled, this,
          [this](bool on) { set_show_mechanics(on); });
  bar->addWidget(mechanics_btn_);

  safe_share_btn_ = new QPushButton(QStringLiteral("Safe Share: Off"), header_bar);
  safe_share_btn_->setCheckable(true);
  safe_share_btn_->setChecked(false);
  configure_header_button(safe_share_btn_);
  safe_share_btn_->setToolTip(QStringLiteral(
      "Server-enforced Safe-for-Sharing mask: masks any portrait not provably T0 (Rule 7)"));
  safe_share_btn_->setStyleSheet(
      pill_button_style("#261a14", "#b6a18d", "#4e3729", "#3c2312", "#ee9442", "#ee9442"));
  connect(safe_share_btn_, &QPushButton::toggled, this, [this](bool on) { set_safe_share(on); });
  bar->addWidget(safe_share_btn_);

  motion_btn_ = new QPushButton(QStringLiteral("Motion: ON"), header_bar);
  motion_btn_->setCheckable(true);
  motion_btn_->setChecked(true);
  configure_header_button(motion_btn_);
  motion_btn_->setToolTip(QStringLiteral(
      "Toggle smooth Atlas UI transitions (120–320 ms OutCubic). Turn OFF for instant 0 ms snaps."));
  motion_btn_->setStyleSheet(
      pill_button_style("#261a14", "#847060", "#4e3729", "#16342a", "#5ed4a4", "#5ed4a4"));
  connect(motion_btn_, &QPushButton::toggled, this,
          [this](bool on) { set_animations_enabled(on); });
  bar->addWidget(motion_btn_);

  // Visible badge while Pin Nudge Workbench is active or has unsaved moves.
  nudge_status_btn_ = new QPushButton(QStringLiteral("Nudge (N)"), header_bar);
  nudge_status_btn_->setCheckable(true);
  configure_header_button(nudge_status_btn_);
  nudge_status_btn_->setToolTip(QStringLiteral("Toggle Pin Nudge Workbench (N)"));
  nudge_status_btn_->setStyleSheet(
      pill_button_style("#3a2b12", "#f6d37b", "#e5b254", "#e5b254", "#110b09", "#e5b254"));
  connect(nudge_status_btn_, &QPushButton::toggled, this, [this](bool on) { set_nudge_mode(on); });
  nudge_status_btn_->hide();
  bar->addWidget(nudge_status_btn_);

  // Saved Views dropdown (#295): quick list + Save Current + Manage Saved Views.
  views_btn_ = new QToolButton(header_bar);
  views_btn_->setText(QStringLiteral("Views ▾"));
  views_btn_->setPopupMode(QToolButton::InstantPopup);
  configure_header_button(views_btn_);
  views_btn_->setToolTip(QStringLiteral(
      "Saved Atlas views (zoom, pan, layers, selection, Safe Share) & #/atlas?view=<name> links"));
  views_btn_->setStyleSheet(
      "QToolButton { background: #32231b; color: #f2e6d6; border: 1px solid #76563e; "
      "border-radius: 12px; padding: 4px 9px; font-weight: bold; font-size: 12px; }"
      "QToolButton:hover { border-color: #e5b254; color: #f6d37b; }"
      "QToolButton::menu-indicator { image: none; }");
  views_menu_ = new QMenu(views_btn_);
  connect(views_menu_, &QMenu::aboutToShow, this, [this]() {
    load_saved_views_from_store();
    rebuild_saved_views_menu();
  });
  views_btn_->setMenu(views_menu_);
  bar->addWidget(views_btn_);

  // Compact Tools menu (Street View, Causeway (3), Pin Nudge (N), Drawer toggle (\), Reload (F5)).
  tools_btn_ = new QToolButton(header_bar);
  tools_btn_->setText(QStringLiteral("Tools ▾"));
  tools_btn_->setPopupMode(QToolButton::InstantPopup);
  configure_header_button(tools_btn_);
  tools_btn_->setToolTip(QStringLiteral(
      "Atlas tools: Street View, Causeway sites, Pin Nudge (N), Inspector drawer (\\), Export, Reload (F5)"));
  tools_btn_->setStyleSheet(
      "QToolButton { background: #32231b; color: #f2e6d6; border: 1px solid #76563e; "
      "border-radius: 12px; padding: 4px 10px; font-weight: bold; font-size: 12px; }"
      "QToolButton:hover { border-color: #e5b254; }"
      "QToolButton::menu-indicator { image: none; }");
  tools_menu_ = new QMenu(tools_btn_);
  tools_street_view_act_ =
      tools_menu_->addAction(QStringLiteral("Enter Street View (Selected Region)"));
  tools_street_view_act_->setEnabled(false);
  connect(tools_street_view_act_, &QAction::triggered, this,
          [this]() { enter_street_view_for_selection(); });
  tools_causeway_act_ = tools_menu_->addAction(QStringLiteral("Causeway Island (3) Site List"));
  connect(tools_causeway_act_, &QAction::triggered, this, [this]() {
    set_drawer_collapsed(false);
    set_drawer_tab(DrawerTab::Inspector);
    open_causeway_cluster_list();
  });
  tools_nudge_act_ = tools_menu_->addAction(QStringLiteral("Pin Nudge Workbench (N)"));
  tools_nudge_act_->setCheckable(true);
  connect(tools_nudge_act_, &QAction::toggled, this, [this](bool on) { set_nudge_mode(on); });
  tools_drawer_act_ = tools_menu_->addAction(QStringLiteral("Toggle Inspector Drawer (\\)"));
  connect(tools_drawer_act_, &QAction::triggered, this,
          [this]() { set_drawer_collapsed(!drawer_collapsed_); });
  tools_export_act_ = tools_menu_->addAction(QStringLiteral("Export view…"));
  connect(tools_export_act_, &QAction::triggered, this,
          [this]() { open_poster_export_dialog(); });
  tools_export_cast_act_ = tools_menu_->addAction(QStringLiteral("Export cast sheets…"));
  connect(tools_export_cast_act_, &QAction::triggered, this,
          [this]() { open_cast_export_dialog(); });
  tools_menu_->addSeparator();
  tools_reload_act_ = tools_menu_->addAction(QStringLiteral("Reload Lore Index (F5)"));
  connect(tools_reload_act_, &QAction::triggered, this, [this]() { reload(); });
  tools_btn_->setMenu(tools_menu_);
  bar->addWidget(tools_btn_);

  reopen_drawer_btn_ = new QPushButton(QStringLiteral("⇤ Inspector"), header_bar);
  configure_header_button(reopen_drawer_btn_);
  reopen_drawer_btn_->setToolTip(QStringLiteral("Expand Inspector drawer (\\)"));
  reopen_drawer_btn_->setStyleSheet(
      pill_button_style("#3a2b12", "#f6d37b", "#e5b254", "#e5b254", "#110b09", "#e5b254"));
  connect(reopen_drawer_btn_, &QPushButton::clicked, this, [this]() { set_drawer_collapsed(false); });
  reopen_drawer_btn_->hide();
  bar->addWidget(reopen_drawer_btn_);

  root->addWidget(header_bar);

  // Dismissible non-blocking notice bar for Saved Views (#295) when a view's pin/building
  // no longer exists in the live lore index or a deep-linked view name is missing.
  saved_view_notice_bar_ = new QFrame(this);
  saved_view_notice_bar_->setObjectName(QStringLiteral("atlasSavedViewNotice"));
  saved_view_notice_bar_->setStyleSheet(
      "#atlasSavedViewNotice { background: #332215; border: 1px solid #e5b254; "
      "border-radius: 6px; }"
      "QLabel { background: transparent; color: #f6d37b; font-size: 12px; }"
      "QPushButton { background: transparent; color: #f6d37b; border: 1px solid #76563e; "
      "border-radius: 4px; padding: 1px 7px; font-weight: bold; }"
      "QPushButton:hover { border-color: #e5b254; }");
  auto* notice_row = new QHBoxLayout(saved_view_notice_bar_);
  notice_row->setContentsMargins(10, 4, 8, 4);
  notice_row->setSpacing(8);
  saved_view_notice_label_ = new QLabel(saved_view_notice_bar_);
  saved_view_notice_label_->setWordWrap(true);
  auto* dismiss_notice_btn = new QPushButton(QStringLiteral("×"), saved_view_notice_bar_);
  dismiss_notice_btn->setToolTip(QStringLiteral("Dismiss notice"));
  dismiss_notice_btn->setCursor(Qt::PointingHandCursor);
  connect(dismiss_notice_btn, &QPushButton::clicked, this,
          [this]() { dismiss_saved_view_notice(); });
  notice_row->addWidget(saved_view_notice_label_, 1);
  notice_row->addWidget(dismiss_notice_btn);
  saved_view_notice_bar_->hide();
  root->addWidget(saved_view_notice_bar_);

  // Main splitter: left edge-to-edge Map/Graph canvas + right collapsible tabbed drawer.
  main_splitter_ = new QSplitter(Qt::Horizontal, this);
  main_splitter_->setHandleWidth(4);

  view_stack_ = new QStackedWidget(main_splitter_);
  map_widget_ = new rp::dashboard::atlas::AtlasMapWidget(view_stack_);
  connect(map_widget_, &rp::dashboard::atlas::AtlasMapWidget::pin_clicked, this,
          [this](const QString& pin_id) { select_pin(pin_id, false); });
  // U8 (#280) + #296: a building on the deep-zoom layer selects it in the inspector
  // (showing its "Last changed" provenance) and opens the 3D viewer framed on it.
  connect(map_widget_, &rp::dashboard::atlas::AtlasMapWidget::building_clicked, this,
          [this](const QString& region_id, const QString& building_id) {
            select_building(region_id, building_id, false);
            emit open_building_viewer_requested(region_id);
            open_building_viewer(region_id, building_id);
          });
  connect(map_widget_, &rp::dashboard::atlas::AtlasMapWidget::cluster_clicked, this,
          [this](const QString&, const QStringList& members) {
            set_drawer_collapsed(false);
            set_drawer_tab(DrawerTab::Inspector);
            open_causeway_cluster_list(members);
          });
  connect(map_widget_, &rp::dashboard::atlas::AtlasMapWidget::plate_validation_changed, this,
          [this](bool ok, const QString& msg) {
            if (!ok && status_cb_) status_cb_(msg.toStdString());
          });
  connect(map_widget_, &rp::dashboard::atlas::AtlasMapWidget::changed_since_toggled, this,
          [this](bool enabled) {
            if (!restoring_filters_) {
              rp::dashboard::common::LayoutStore::save_filter_bool(
                  kScreenId, "changed_since_highlight", enabled);
            }
            if (enabled && changes_panel_ && changes_panel_->raw_feed_json().empty()) {
              changes_panel_->ensure_loaded();
            }
            sync_map_change_highlights();
          });
  view_stack_->addWidget(map_widget_);

  // Lane B (#263): smooth multi-scale plate pyramid off the UI thread after hash guard.
  pyramid_ = new rp::dashboard::atlas_tiles::AtlasPlatePyramid(this);
  pyramid_->attach(map_widget_);

  graph_widget_ = new rp::dashboard::atlas_graph::AtlasGraphWidget(view_stack_);
  connect(graph_widget_, &rp::dashboard::atlas_graph::AtlasGraphWidget::entity_clicked, this,
          [this](const QString& id) { on_graph_entity_clicked(id); });
  view_stack_->addWidget(graph_widget_);

#ifdef RP_ATLAS_HAS_SCENE_VIEW
  scene_viewport_ = new rp::dashboard::atlas_scene::AtlasSceneViewport(view_stack_);
  view_stack_->addWidget(scene_viewport_);
  connect(map_widget_, &rp::dashboard::atlas::AtlasMapWidget::enter_scene_requested, this,
          [this](const QString& region_id, double u, double v, double zoom) {
            enter_placeholder_scene(region_id, u, v, zoom);
          });
  connect(scene_viewport_, &rp::dashboard::atlas_scene::AtlasSceneViewport::exit_to_map_requested,
          this, [this](double target_zoom) { exit_placeholder_scene(target_zoom); });
  connect(scene_viewport_, &rp::dashboard::atlas_scene::AtlasSceneViewport::deep_link_copied, this,
          [this](const QString& uri) {
            if (status_cb_) status_cb_(("Copied scene deep-link: " + uri).toStdString());
          });
#endif

  // Right Collapsible Tabbed Drawer (Inspector | Directory | Open Gaps).
  drawer_container_ = new QWidget(main_splitter_);
  drawer_container_->setMinimumWidth(0);
  auto* drawer_root = new QVBoxLayout(drawer_container_);
  drawer_root->setContentsMargins(6, 0, 0, 0);
  drawer_root->setSpacing(6);

  // Drawer tab bar + collapse toggle (Inspector | Directory | Gaps | Changes).
  auto* tab_bar = new QFrame(drawer_container_);
  tab_bar->setStyleSheet(
      "QFrame { background: #1c130f; border: 1px solid #463022; border-radius: 8px; }");
  auto* tab_lay = new QHBoxLayout(tab_bar);
  tab_lay->setContentsMargins(6, 5, 6, 5);
  tab_lay->setSpacing(3);

  auto compact_tab_style = [](const QString& bg, const QString& fg, const QString& border,
                              const QString& checked_bg, const QString& checked_fg,
                              const QString& checked_border) {
    return QStringLiteral(
               "QPushButton { background: %1; color: %2; border: 1px solid %3; "
               "border-radius: 10px; padding: 3px 6px; font-weight: bold; font-size: 11px; }"
               "QPushButton:hover { border-color: #e5b254; }"
               "QPushButton:checked { background: %4; color: %5; border: 1px solid %6; }")
        .arg(bg, fg, border, checked_bg, checked_fg, checked_border);
  };

  const QString tab_style =
      compact_tab_style("#261a14", "#b6a18d", "#4e3729", "#3a2b12", "#f6d37b", "#e5b254");
  tab_inspector_btn_ = new QPushButton(QStringLiteral("Inspector"), tab_bar);
  tab_inspector_btn_->setCheckable(true);
  tab_inspector_btn_->setCursor(Qt::PointingHandCursor);
  tab_inspector_btn_->setStyleSheet(tab_style);
  connect(tab_inspector_btn_, &QPushButton::clicked, this,
          [this]() { set_drawer_tab(DrawerTab::Inspector); });
  tab_lay->addWidget(tab_inspector_btn_);

  tab_directory_btn_ = new QPushButton(QStringLiteral("Directory (0)"), tab_bar);
  tab_directory_btn_->setCheckable(true);
  tab_directory_btn_->setCursor(Qt::PointingHandCursor);
  tab_directory_btn_->setStyleSheet(tab_style);
  connect(tab_directory_btn_, &QPushButton::clicked, this,
          [this]() { set_drawer_tab(DrawerTab::Directory); });
  tab_lay->addWidget(tab_directory_btn_);

  tab_gaps_btn_ = new QPushButton(QStringLiteral("Gaps (0)"), tab_bar);
  tab_gaps_btn_->setCheckable(true);
  tab_gaps_btn_->setCursor(Qt::PointingHandCursor);
  tab_gaps_btn_->setToolTip(
      QStringLiteral("Open Gaps — undecided pins, untyped links, and missing portraits"));
  tab_gaps_btn_->setStyleSheet(
      compact_tab_style("#261a14", "#ee9442", "#4e3729", "#3c2312", "#ee9442", "#ee9442"));
  connect(tab_gaps_btn_, &QPushButton::clicked, this,
          [this]() { set_drawer_tab(DrawerTab::OpenGaps); });
  tab_lay->addWidget(tab_gaps_btn_);

  tab_changes_btn_ = new QPushButton(QStringLiteral("Changes"), tab_bar);
  tab_changes_btn_->setCheckable(true);
  tab_changes_btn_->setCursor(Qt::PointingHandCursor);
  tab_changes_btn_->setToolTip(
      QStringLiteral("Recent lore changes since a chosen git revision or date (#296)"));
  tab_changes_btn_->setStyleSheet(
      compact_tab_style("#261a14", "#8ee2f7", "#4e3729", "#152d36", "#8ee2f7", "#5ac6e4"));
  connect(tab_changes_btn_, &QPushButton::clicked, this,
          [this]() { set_drawer_tab(DrawerTab::Changes); });
  tab_lay->addWidget(tab_changes_btn_);

  tab_decisions_btn_ = new QPushButton(QStringLiteral("Decisions"), tab_bar);
  tab_decisions_btn_->setCheckable(true);
  tab_decisions_btn_->setCursor(Qt::PointingHandCursor);
  tab_decisions_btn_->setToolTip(
      QStringLiteral("Canon decision ledger — dated overseer decisions & §1 rules (#319)"));
  tab_decisions_btn_->setStyleSheet(
      compact_tab_style("#261a14", "#d6c5ff", "#4e3729", "#281e3d", "#e4d8ff", "#9b82e0"));
  connect(tab_decisions_btn_, &QPushButton::clicked, this,
          [this]() { set_drawer_tab(DrawerTab::Decisions); });
  tab_lay->addWidget(tab_decisions_btn_);

  tab_lay->addStretch(1);

  collapse_drawer_btn_ = new QPushButton(QStringLiteral("⇥"), tab_bar);
  collapse_drawer_btn_->setFixedWidth(30);
  collapse_drawer_btn_->setCursor(Qt::PointingHandCursor);
  collapse_drawer_btn_->setToolTip(
      QStringLiteral("Collapse inspector drawer for full map focus (\\)"));
  collapse_drawer_btn_->setStyleSheet(
      "QPushButton { background: transparent; color: #b6a18d; border: 1px solid #4e3729; "
      "border-radius: 6px; padding: 2px; font-weight: bold; }"
      "QPushButton:hover { color: #f6d37b; border-color: #e5b254; }");
  connect(collapse_drawer_btn_, &QPushButton::clicked, this,
          [this]() { set_drawer_collapsed(true); });
  tab_lay->addWidget(collapse_drawer_btn_);
  drawer_root->addWidget(tab_bar);

  // Pin-nudge workbench (#263), docked above the drawer stack while Nudge mode is ON.
  workbench_ = new rp::dashboard::atlas_tiles::PinNudgeWorkbench(drawer_container_);
  workbench_->setStyleSheet(
      "QPushButton { background: #2b1e17; color: #f2e6d6; border: 1px solid #6b4e38; "
      "border-radius: 6px; padding: 5px 10px; font-weight: bold; }"
      "QPushButton:hover { background: #3b2a20; border-color: #e5b254; }"
      "QPushButton:disabled { background: #1d1511; color: #6e5f53; border-color: #36261d; }");
  workbench_->attach(map_widget_);
  connect(workbench_, &rp::dashboard::atlas_tiles::PinNudgeWorkbench::save_failed, this,
          [this](const QString& err) { QMessageBox::warning(this, "Save pin positions", err); });
  connect(workbench_, &rp::dashboard::atlas_tiles::PinNudgeWorkbench::pending_changed, this,
          [this](int unsaved) {
            const QString txt = unsaved > 0
                                    ? QStringLiteral("Nudge (N) · %1 unsaved").arg(unsaved)
                                    : QStringLiteral("Nudge (N)");
            if (nudge_status_btn_) {
              nudge_status_btn_->setText(txt);
              nudge_status_btn_->setVisible(nudge_mode() || unsaved > 0);
            }
            if (tools_nudge_act_) {
              tools_nudge_act_->setText(unsaved > 0
                                            ? QStringLiteral("Pin Nudge Workbench (N) · %1 unsaved")
                                                  .arg(unsaved)
                                            : QStringLiteral("Pin Nudge Workbench (N)"));
            }
          });
  connect(workbench_, &rp::dashboard::atlas_tiles::PinNudgeWorkbench::saved, this, [this](int n) {
    if (status_cb_) status_cb_("Saved " + std::to_string(n) + " pin position(s) to world_map.json");
    reload();
  });
  drawer_root->addWidget(workbench_);

  drawer_stack_ = new QStackedWidget(drawer_container_);

  // ---- Drawer Tab 0: Inspector ----
  inspector_scroll_ = new QScrollArea(drawer_stack_);
  inspector_scroll_->setWidgetResizable(true);
  inspector_scroll_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  inspector_body_ = new QWidget(inspector_scroll_);
  inspector_body_->setMinimumWidth(0);
  auto* right_lay = new QVBoxLayout(inspector_body_);
  right_lay->setContentsMargins(6, 4, 8, 10);
  right_lay->setSpacing(10);

  // Causeway Island (3) quick-switch card (shown on Causeway cluster click).
  causeway_group_ = new QGroupBox(QStringLiteral("Causeway Island (3) — Select a Site"),
                                  inspector_body_);
  auto* cw_outer = new QVBoxLayout(causeway_group_);
  cw_outer->setSpacing(6);
  auto* cw_hdr = new QHBoxLayout();
  auto* cw_note = new QLabel(QStringLiteral("Click a site to inspect its canon & focus on map:"),
                             causeway_group_);
  cw_note->setWordWrap(true);
  auto* cw_close = new QPushButton(QStringLiteral("Hide"), causeway_group_);
  cw_close->setFixedWidth(54);
  connect(cw_close, &QPushButton::clicked, this, [this]() { close_causeway_cluster_list(); });
  cw_hdr->addWidget(cw_note, 1);
  cw_hdr->addWidget(cw_close);
  cw_outer->addLayout(cw_hdr);
  causeway_list_layout_ = new QVBoxLayout();
  causeway_list_layout_->setSpacing(5);
  cw_outer->addLayout(causeway_list_layout_);
  causeway_group_->hide();
  right_lay->addWidget(causeway_group_);

  // §7 Graph "How are they connected?" shortest-path finder card (#313).
  // Shown in 2D Graph view (or whenever a path query is active).
  connection_panel_ = new AtlasConnectionPanel(inspector_body_);
  connection_panel_->hide();
  connect(connection_panel_, &AtlasConnectionPanel::path_changed, this,
          [this](const rp::dashboard::atlas_graph::PathFindResult& res) {
            if (graph_widget_) {
              if (res.active()) {
                graph_widget_->set_highlighted_paths(res);
              } else {
                graph_widget_->clear_highlighted_paths();
              }
            }
            sync_connection_panel_visibility();
            if (res.active() && status_cb_) status_cb_(res.summary);
          });
  connect(connection_panel_, &AtlasConnectionPanel::entity_selected, this,
          [this](const QString& id) {
            if (!id.isEmpty()) on_graph_entity_clicked(id);
          });
  connect(connection_panel_, &AtlasConnectionPanel::source_requested, this,
          [this](const QString& file_rel, const QString& anchor, int line) {
            open_source_location(file_rel, anchor, line, true);
          });
  right_lay->addWidget(connection_panel_);

  // Hero Inspector Card (Portrait / Medallion + Title + Split Confidence + Deep Link + Prose).
  inspector_card_ = new QFrame(inspector_body_);
  inspector_card_->setFrameShape(QFrame::StyledPanel);
  inspector_card_->setStyleSheet(
      "QFrame { background: #221712; border: 1px solid #593e2e; border-radius: 10px; }");
  auto* card_lay = new QVBoxLayout(inspector_card_);
  card_lay->setContentsMargins(12, 12, 12, 12);
  card_lay->setSpacing(8);

  auto* hero_row = new QHBoxLayout();
  hero_row->setSpacing(12);
  hero_avatar_ = new AtlasAvatarWidget(96, inspector_card_);
  hero_avatar_->hide();
  hero_row->addWidget(hero_avatar_, 0, Qt::AlignTop);

  auto* meta_col = new QVBoxLayout();
  meta_col->setSpacing(5);

  title_label_ = new QLabel(QStringLiteral("Select a pin or character"), inspector_card_);
  QFont tf = title_label_->font();
  tf.setPointSize(tf.pointSize() + 3);
  tf.setBold(true);
  title_label_->setFont(tf);
  title_label_->setWordWrap(true);
  title_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  title_label_->setStyleSheet("QLabel { background: transparent; border: none; color: #f2e6d6; }");
  meta_col->addWidget(title_label_);

  auto* conf_col = new QVBoxLayout();
  conf_col->setSpacing(4);
  auto* conf_row1 = new QHBoxLayout();
  conf_row1->setSpacing(6);
  primary_conf_chip_ = new QLabel("", inspector_card_);
  primary_conf_chip_->hide();
  conf_row1->addWidget(primary_conf_chip_);
  conf_row1->addStretch(1);
  conf_col->addLayout(conf_row1);

  auto* conf_row2 = new QHBoxLayout();
  conf_row2->setSpacing(6);
  secondary_conf_chip_ = new QLabel("", inspector_card_);
  secondary_conf_chip_->hide();
  kind_chip_ = new QLabel("", inspector_card_);
  kind_chip_->hide();
  conf_row2->addWidget(secondary_conf_chip_);
  conf_row2->addWidget(kind_chip_);
  conf_row2->addStretch(1);
  conf_col->addLayout(conf_row2);
  meta_col->addLayout(conf_col);

  deeplink_btn_ = new QPushButton("", inspector_card_);
  deeplink_btn_->setFlat(true);
  deeplink_btn_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Fixed);
  deeplink_btn_->setCursor(Qt::PointingHandCursor);
  deeplink_btn_->setStyleSheet(
      "QPushButton { text-align: left; color: #5ac6e4; background: transparent; border: none; "
      "padding: 0; font-family: monospace; font-size: 11px; }"
      "QPushButton:hover { text-decoration: underline; }");
  deeplink_btn_->setToolTip(QStringLiteral("Click to copy deep link URI to clipboard"));
  deeplink_btn_->hide();
  connect(deeplink_btn_, &QPushButton::clicked, this, [this]() {
    const QString uri = active_deep_link();
    if (!uri.isEmpty()) {
      if (auto* cb = QApplication::clipboard()) cb->setText(uri);
      if (status_cb_) status_cb_("Copied deep link: " + uri.toStdString());
    }
  });
  meta_col->addWidget(deeplink_btn_);

  inspector_open_questions_btn_ = new QPushButton(QStringLiteral("Open questions: 0"), inspector_card_);
  inspector_open_questions_btn_->setFlat(true);
  inspector_open_questions_btn_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Fixed);
  inspector_open_questions_btn_->setCursor(Qt::PointingHandCursor);
  inspector_open_questions_btn_->setStyleSheet(
      "QPushButton { text-align: left; color: #f7ba74; background: transparent; border: none; "
      "padding: 2px 0 0 0; font-size: 11px; font-weight: bold; }"
      "QPushButton:hover { color: #ffe2b3; text-decoration: underline; }"
      "QPushButton:disabled { color: #8c7868; font-weight: normal; }");
  inspector_open_questions_btn_->setToolTip(
      QStringLiteral("Jump to this entity's open questions in the Gaps tab (#302)"));
  inspector_open_questions_btn_->hide();
  connect(inspector_open_questions_btn_, &QPushButton::clicked, this, [this]() {
    open_entity_open_questions(active_open_questions_group_id_);
  });
  meta_col->addWidget(inspector_open_questions_btn_);
  meta_col->addStretch(1);
  hero_row->addLayout(meta_col, 1);
  card_lay->addLayout(hero_row);

  description_label_ = new QLabel(
      QStringLiteral("Click any pin on the map, open Directory / Open Gaps, or press Ctrl+K to jump to a pin or character."),
      inspector_card_);
  description_label_->setWordWrap(true);
  description_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  description_label_->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #d8c6b2; padding-top: 4px; }");
  card_lay->addWidget(description_label_);
  right_lay->addWidget(inspector_card_);

  // Inspector "What's missing" completeness checklist card (#318).
  completeness_card_ = new AtlasCompletenessCard(inspector_body_);
  connect(completeness_card_, &AtlasCompletenessCard::open_source_requested, this,
          [this](const QString& file_rel, const QString& anchor, int line) {
            open_source_location(file_rel, anchor, line, true);
          });
  completeness_card_->hide();
  right_lay->addWidget(completeness_card_);

  // 3D Buildings & Sites card (Region view hook for lane U6 #278).
  buildings_group_ = new QGroupBox(QStringLiteral("3D Buildings && Sites (U6 · Qt Quick 3D)"),
                                   inspector_body_);
  auto* bld_lay = new QVBoxLayout(buildings_group_);
  bld_lay->setSpacing(6);
  buildings_note_ = new QLabel(
      QStringLiteral("Local glTF models open on demand; Atlas never starts Blender or ComfyUI."),
      buildings_group_);
  buildings_note_->setWordWrap(true);
  buildings_note_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  buildings_note_->setStyleSheet("QLabel { color: #b6a18d; font-size: 11px; }");
  enter_street_view_btn_ = new QPushButton(QStringLiteral("Enter Street View"), buildings_group_);
  enter_street_view_btn_->setObjectName(QStringLiteral("atlasEnterStreetViewBtn"));
  enter_street_view_btn_->setCursor(Qt::PointingHandCursor);
  enter_street_view_btn_->setToolTip(QStringLiteral(
      "Explore this region's 3D street scene directly (same as zooming past 7.2x on the map)"));
  enter_street_view_btn_->setStyleSheet(
      "QPushButton { background: #1c3a32; color: #8ae6c1; border: 1px solid #3e9b78; "
      "border-radius: 8px; padding: 6px 12px; font-weight: bold; }"
      "QPushButton:hover { background: #254d42; border-color: #5ed4a4; }"
      "QPushButton:disabled { background: #1d1511; color: #6e5f53; border-color: #36261d; }");
  connect(enter_street_view_btn_, &QPushButton::clicked, this,
          [this]() { enter_street_view_for_selection(); });
#ifndef RP_ATLAS_HAS_SCENE_VIEW
  enter_street_view_btn_->setEnabled(false);
  enter_street_view_btn_->setToolTip(QStringLiteral("Street View scene module not enabled in this build"));
#endif
  enter_street_view_btn_->hide();

  inspect_3d_btn_ = new QPushButton(QStringLiteral("Inspect 3D ↗"), buildings_group_);
  inspect_3d_btn_->setCursor(Qt::PointingHandCursor);
  inspect_3d_btn_->setStyleSheet(
      "QPushButton { background: #e5b254; color: #110b09; border: none; border-radius: 8px; "
      "padding: 6px 14px; font-weight: bold; }"
      "QPushButton:hover { background: #f0c571; }");
  connect(inspect_3d_btn_, &QPushButton::clicked, this, [this]() {
    if (selection_kind_ == SelectionKind::Region && !selected_id_.isEmpty()) {
      emit open_building_viewer_requested(selected_id_);
      open_building_viewer(selected_id_);
    } else if (selection_kind_ == SelectionKind::Building && !selected_building_region_id_.isEmpty()) {
      emit open_building_viewer_requested(selected_building_region_id_);
      open_building_viewer(selected_building_region_id_, selected_id_);
    }
  });
#ifndef RP_ATLAS_HAS_BUILDING_VIEWER
  inspect_3d_btn_->setEnabled(false);
  inspect_3d_btn_->setToolTip(QStringLiteral("Qt Quick 3D module not present in this build"));
#endif
  bld_lay->addWidget(buildings_note_);
  buildings_list_layout_ = new QVBoxLayout();
  buildings_list_layout_->setSpacing(4);
  bld_lay->addLayout(buildings_list_layout_);
  auto* bld_btn_row = new QHBoxLayout();
  bld_btn_row->setSpacing(6);
  bld_btn_row->addStretch(1);
  bld_btn_row->addWidget(enter_street_view_btn_);
  bld_btn_row->addWidget(inspect_3d_btn_);
  bld_lay->addLayout(bld_btn_row);
  buildings_group_->hide();
  right_lay->addWidget(buildings_group_);

  // Typed Character / Region Links section (with 36 px circular portraits!).
  links_group_ = new QGroupBox(QStringLiteral("Typed Links"), inspector_body_);
  links_layout_ = new QVBoxLayout(links_group_);
  links_layout_->setSpacing(6);
  links_group_->hide();
  right_lay->addWidget(links_group_);

  // Connected §7 Relationships section.
  edges_group_ = new QGroupBox(QStringLiteral("§7 Relationships"), inspector_body_);
  edges_layout_ = new QVBoxLayout(edges_group_);
  edges_layout_->setSpacing(6);
  edges_group_->hide();
  right_lay->addWidget(edges_group_);

  // GDD / Mechanics box (hidden while show_mechanics_ == false, Roadmap Rule 4).
  mechanics_group_ = new QGroupBox(QStringLiteral("GDD / Mechanics (Toggle G)"), inspector_body_);
  auto* mech_lay = new QVBoxLayout(mechanics_group_);
  mechanics_body_ = new QLabel("", mechanics_group_);
  mechanics_body_->setWordWrap(true);
  mechanics_body_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  mech_lay->addWidget(mechanics_body_);
  mechanics_group_->hide();
  right_lay->addWidget(mechanics_group_);

  // Source Citation + Last Changed provenance (#296) + Open Source / Open in Review action row.
  source_group_ = new QGroupBox(QStringLiteral("Source Citation (Read-Only)"), inspector_body_);
  auto* src_lay = new QVBoxLayout(source_group_);
  src_lay->setSpacing(6);
  source_text_label_ = new QLabel(QStringLiteral("?"), source_group_);
  source_text_label_->setWordWrap(true);
  source_text_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  src_lay->addWidget(source_text_label_);

  // Compact "Last changed" provenance block (#296, from GET /lore/changes).
  last_changed_frame_ = new QFrame(source_group_);
  last_changed_frame_->setStyleSheet(
      "QFrame { background: #1a120e; border: 1px solid #3f2b1f; border-radius: 6px; }");
  auto* lc_lay = new QVBoxLayout(last_changed_frame_);
  lc_lay->setContentsMargins(8, 6, 8, 6);
  lc_lay->setSpacing(3);
  auto* lc_hdr = new QHBoxLayout();
  lc_hdr->setSpacing(6);
  auto* lc_title = new QLabel(QStringLiteral("Last changed"), last_changed_frame_);
  lc_title->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #b8a391; font-weight: bold; "
      "font-size: 11px; }");
  lc_hdr->addWidget(lc_title);

  last_changed_sha_btn_ = new QPushButton(QStringLiteral("?"), last_changed_frame_);
  last_changed_sha_btn_->setCursor(Qt::PointingHandCursor);
  last_changed_sha_btn_->setStyleSheet(
      "QPushButton { background: #120c09; color: #5ac6e4; border: 1px solid #3c5864; "
      "border-radius: 5px; padding: 1px 6px; font-family: monospace; font-size: 11px; "
      "font-weight: bold; }"
      "QPushButton:hover { background: #1f2b31; border-color: #5ac6e4; }");
  connect(last_changed_sha_btn_, &QPushButton::clicked, this, [this]() {
    if (!last_changed_full_sha_.isEmpty()) copy_commit_sha(last_changed_full_sha_);
  });
  last_changed_sha_btn_->hide();
  lc_hdr->addWidget(last_changed_sha_btn_);

  last_changed_retry_btn_ = new QPushButton(QStringLiteral("Retry"), last_changed_frame_);
  last_changed_retry_btn_->setCursor(Qt::PointingHandCursor);
  last_changed_retry_btn_->setStyleSheet(
      "QPushButton { background: #3c2312; color: #f7ba74; border: 1px solid #e38b3b; "
      "border-radius: 5px; padding: 1px 7px; font-size: 10px; font-weight: bold; }"
      "QPushButton:hover { background: #523018; }");
  connect(last_changed_retry_btn_, &QPushButton::clicked, this,
          [this]() { refresh_entity_changes(); });
  last_changed_retry_btn_->hide();
  lc_hdr->addWidget(last_changed_retry_btn_);
  lc_hdr->addStretch(1);
  lc_lay->addLayout(lc_hdr);

  last_changed_label_ = new QLabel(QStringLiteral("?"), last_changed_frame_);
  last_changed_label_->setWordWrap(true);
  last_changed_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  last_changed_label_->setStyleSheet(
      "QLabel { background: transparent; border: none; color: #d8c6b2; font-size: 11px; }");
  lc_lay->addWidget(last_changed_label_);
  src_lay->addWidget(last_changed_frame_);
  auto* src_btns = new QHBoxLayout();
  src_btns->setSpacing(8);
  open_source_btn_ = new QPushButton(QStringLiteral("Open Source (O)"), source_group_);
  open_source_btn_->setCursor(Qt::PointingHandCursor);
  open_source_btn_->setToolTip(
      QStringLiteral("Open the cited markdown file at its source line (read-only)"));
  connect(open_source_btn_, &QPushButton::clicked, this, [this]() { open_selected_source(true); });
  src_btns->addWidget(open_source_btn_, 1);

  open_review_btn_ = new QPushButton(QStringLiteral("Open in Review ↗"), source_group_);
  open_review_btn_->setCursor(Qt::PointingHandCursor);
  open_review_btn_->setToolTip(
      QStringLiteral("Jump to this portrait's folder in Review (Roadmap Rule 8)"));
  open_review_btn_->setStyleSheet(
      "QPushButton { background: #32231b; color: #f2e6d6; border: 1px solid #76563e; "
      "border-radius: 5px; padding: 5px 10px; font-weight: bold; }"
      "QPushButton:hover { border-color: #e5b254; }");
  connect(open_review_btn_, &QPushButton::clicked, this, [this]() {
    if (!navigate_cb_ || selection_kind_ != SelectionKind::Character) return;
    const auto* ch = find_character(index_, selected_id_.toStdString());
    if (!ch || ch->portrait.path.empty()) return;
    std::string rel = ch->portrait.path;
    const std::string prefix = "game/art/concepts/";
    if (rel.rfind(prefix, 0) == 0) rel = rel.substr(prefix.size());
    rp::dashboard::NavigationRequest req;
    req.screen_id = "review";
    req.params["library"] = "concepts";
    req.params["path"] = rel;
    navigate_cb_(req);
  });
  open_review_btn_->hide();
  src_btns->addWidget(open_review_btn_);
  src_lay->addLayout(src_btns);

  export_char_sheet_btn_ = new QPushButton(QStringLiteral("Export character sheet…"), source_group_);
  export_char_sheet_btn_->setCursor(Qt::PointingHandCursor);
  export_char_sheet_btn_->setToolTip(QStringLiteral(
      "Render a PNG character sheet card to ~/RoguePlay-Data/atlas/exports/ (honours Safe Share, #309)"));
  export_char_sheet_btn_->setStyleSheet(
      "QPushButton { background: #2c2013; color: #f6d37b; border: 1px solid #c99a42; "
      "border-radius: 5px; padding: 5px 10px; font-weight: bold; }"
      "QPushButton:hover { background: #3d2c19; border-color: #f6d37b; }");
  connect(export_char_sheet_btn_, &QPushButton::clicked, this,
          [this]() { open_character_sheet_export_dialog(); });
  export_char_sheet_btn_->hide();
  src_lay->addWidget(export_char_sheet_btn_);

  show_in_cast_btn_ = new QPushButton(QStringLiteral("Show in Cast ↗"), source_group_);
  show_in_cast_btn_->setCursor(Qt::PointingHandCursor);
  show_in_cast_btn_->setToolTip(QStringLiteral(
      "Open this character's profile on the Cast screen, if a card has the same id"));
  show_in_cast_btn_->setStyleSheet(open_review_btn_->styleSheet());
  connect(show_in_cast_btn_, &QPushButton::clicked, this, [this]() { show_selected_in_cast(); });
  show_in_cast_btn_->hide();
  src_lay->addWidget(show_in_cast_btn_);

  source_group_->hide();
  right_lay->addWidget(source_group_);

  // Collapsible "Mentions (N)" section (#301, from GET /lore/concordance #300).
  mentions_section_ = new AtlasMentionsSection(inspector_body_);
  connect(mentions_section_, &AtlasMentionsSection::open_source_requested, this,
          [this](const QString& file_rel, const QString& anchor, int line) {
            open_source_location(file_rel, anchor, line, true);
          });
  connect(mentions_section_, &AtlasMentionsSection::retry_requested, this,
          [this]() { refresh_concordance(); });
  mentions_section_->hide();
  right_lay->addWidget(mentions_section_);

  right_lay->addStretch(1);
  inspector_scroll_->setWidget(inspector_body_);
  drawer_stack_->addWidget(inspector_scroll_);

  // ---- Drawer Tab 1: Full-height Atlas Directory ----
  directory_list_ = new QListWidget(drawer_stack_);
  directory_list_->setWordWrap(true);
  directory_list_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  directory_list_->setTextElideMode(Qt::ElideNone);
  directory_list_->setStyleSheet(
      "QListWidget { background: #1c130f; border: 1px solid #463022; border-radius: 8px; "
      "padding: 4px; }"
      "QListWidget::item { padding: 6px 8px; border-radius: 5px; }"
      "QListWidget::item:hover { background: #2d1e17; }");
  connect(directory_list_, &QListWidget::itemClicked, this, [this](QListWidgetItem* item) {
    if (!item) return;
    const QString kind = item->data(Qt::UserRole).toString();
    const QString id = item->data(Qt::UserRole + 1).toString();
    set_drawer_tab(DrawerTab::Inspector);
    if (kind == "pin" || kind == "retired_pin") {
      select_pin(id, true);
    } else if (kind == "who" || kind == "retired_who") {
      select_character(id, true);
    } else if (kind == "faction" || kind == "retired_faction") {
      select_faction(id);
    }
  });
  drawer_stack_->addWidget(directory_list_);

  // ---- Drawer Tab 2: Open Gaps (existing lint gaps + #302 Open questions sub-list) ----
  gaps_splitter_ = new QSplitter(Qt::Vertical, drawer_stack_);
  gaps_splitter_->setHandleWidth(5);

  auto* lint_gaps_pane = new QWidget(gaps_splitter_);
  auto* lint_gaps_lay = new QVBoxLayout(lint_gaps_pane);
  lint_gaps_lay->setContentsMargins(0, 0, 0, 0);
  lint_gaps_lay->setSpacing(4);
  auto* lint_gaps_hdr_row = new QHBoxLayout();
  lint_gaps_hdr_row->setContentsMargins(0, 0, 0, 0);
  lint_gaps_hdr_row->setSpacing(6);
  lint_gaps_header_label_ = new QLabel(QStringLiteral("Index & Lint Gaps (0)"), lint_gaps_pane);
  lint_gaps_header_label_->setStyleSheet(
      "QLabel { background: #1c130f; color: #f7ba74; border: 1px solid #463022; "
      "border-radius: 7px; padding: 4px 8px; font-weight: bold; font-size: 11px; }");
  lint_gaps_hdr_row->addWidget(lint_gaps_header_label_, 1);

  gaps_sort_missing_btn_ = new QPushButton(QStringLiteral("Most missing"), lint_gaps_pane);
  gaps_sort_missing_btn_->setObjectName(QStringLiteral("atlasGapsSortMissingBtn"));
  gaps_sort_missing_btn_->setCheckable(true);
  gaps_sort_missing_btn_->setCursor(Qt::PointingHandCursor);
  gaps_sort_missing_btn_->setToolTip(
      QStringLiteral("Sort entities by how many checklist items they miss (#318)"));
  gaps_sort_missing_btn_->setStyleSheet(
      "QPushButton { background: #261b15; color: #d9c6b2; border: 1px solid #593e2e; "
      "border-radius: 7px; padding: 4px 9px; font-size: 11px; font-weight: bold; }"
      "QPushButton:hover { border-color: #c99a42; color: #f6e7cf; }"
      "QPushButton:checked { background: #4a3519; color: #f6d37b; border-color: #e5b254; }");
  connect(gaps_sort_missing_btn_, &QPushButton::toggled, this,
          [this](bool checked) { set_gaps_sort_by_missing(checked); });
  lint_gaps_hdr_row->addWidget(gaps_sort_missing_btn_);
  lint_gaps_lay->addLayout(lint_gaps_hdr_row);

  gaps_list_ = new QListWidget(lint_gaps_pane);
  gaps_list_->setWordWrap(true);
  gaps_list_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  gaps_list_->setTextElideMode(Qt::ElideNone);
  gaps_list_->setStyleSheet(
      "QListWidget { background: #1c130f; border: 1px solid #463022; border-radius: 8px; "
      "padding: 4px; }"
      "QListWidget::item { padding: 7px 8px; border-radius: 5px; color: #f7ba74; }"
      "QListWidget::item:hover { background: #2d1e17; }");
  connect(gaps_list_, &QListWidget::itemClicked, this, [this](QListWidgetItem* item) {
    if (!item) return;
    const QString kind = item->data(Qt::UserRole).toString();
    const QString id = item->data(Qt::UserRole + 1).toString();
    set_drawer_tab(DrawerTab::Inspector);
    if (kind == "pin") {
      select_pin(id, true);
    } else if (kind == "who") {
      select_character(id, true);
    } else if (kind == "faction") {
      select_faction(id);
    } else if (kind == "building") {
      const QString rid = item->data(Qt::UserRole + 2).toString();
      select_building(rid, id, true);
    }
  });
  lint_gaps_lay->addWidget(gaps_list_, 1);
  gaps_splitter_->addWidget(lint_gaps_pane);

  open_questions_panel_ = new AtlasOpenQuestionsPanel(gaps_splitter_);
  connect(open_questions_panel_, &AtlasOpenQuestionsPanel::retry_requested, this,
          [this]() { refresh_open_questions(); });
  connect(open_questions_panel_, &AtlasOpenQuestionsPanel::question_row_clicked, this,
          [this](const QString& group_id, const QString& group_label, const QString& anchor) {
            focus_entity_from_open_question(group_id, group_label, anchor);
          });
  connect(open_questions_panel_, &AtlasOpenQuestionsPanel::open_source_requested, this,
          [this](const QString& file_rel, const QString& anchor, const QString& quote, int line) {
            open_question_source(file_rel, anchor, quote, line, true);
          });
  gaps_splitter_->addWidget(open_questions_panel_);

  docs_health_panel_ = new AtlasDocsHealthPanel(gaps_splitter_);
  connect(docs_health_panel_, &AtlasDocsHealthPanel::retry_requested, this,
          [this]() { refresh_docs_health(); });
  connect(docs_health_panel_, &AtlasDocsHealthPanel::open_source_requested, this,
          [this](const QString& file_rel, int line) {
            open_source_location(file_rel, QString(), line, true);
          });
  gaps_splitter_->addWidget(docs_health_panel_);

  retired_names_panel_ = new AtlasRetiredNamesPanel(gaps_splitter_);
  connect(retired_names_panel_, &AtlasRetiredNamesPanel::retry_requested, this,
          [this]() { refresh_concordance(); });
  connect(retired_names_panel_, &AtlasRetiredNamesPanel::open_source_requested, this,
          [this](const QString& file_rel, const QString& anchor, int line) {
            open_source_location(file_rel, anchor, line, true);
          });
  connect(retired_names_panel_, &AtlasRetiredNamesPanel::entity_jump_requested, this,
          [this](const QString& entity_kind, const QString& entity_id) {
            set_drawer_collapsed(false);
            set_drawer_tab(DrawerTab::Inspector);
            if (entity_kind == QStringLiteral("character")) {
              select_character(entity_id, true);
            } else if (entity_kind == QStringLiteral("region")) {
              select_pin(entity_id, true);
            } else if (entity_kind == QStringLiteral("faction")) {
              select_faction(entity_id);
            }
          });
  gaps_splitter_->addWidget(retired_names_panel_);
  gaps_splitter_->setStretchFactor(0, 2);
  gaps_splitter_->setStretchFactor(1, 3);
  gaps_splitter_->setStretchFactor(2, 3);
  gaps_splitter_->setStretchFactor(3, 3);
  gaps_splitter_->setSizes({120, 220, 200, 210});
  drawer_stack_->addWidget(gaps_splitter_);

  // ---- Drawer Tab 3: Recent Lore Changes (#296) ----
  changes_panel_ = new AtlasChangesPanel(drawer_stack_);
  changes_panel_->set_entity_display_resolver([this](const QString& kind, const QString& id) {
    const std::string sid = id.toStdString();
    if (kind == "character") {
      if (const auto* ch = find_character(index_, sid)) return QString::fromStdString(ch->name);
    } else if (kind == "region") {
      if (const auto* r = find_region(index_, sid)) return QString::fromStdString(r->title);
    } else if (kind == "building") {
      const auto fb = find_building(index_, sid);
      if (fb.building) return QString::fromStdString(fb.building->title);
    } else if (kind == "faction") {
      if (const auto* f = find_faction(index_, sid)) return QString::fromStdString(f->name);
    }
    return id;
  });
  connect(changes_panel_, &AtlasChangesPanel::entity_selected, this,
          [this](const QString& kind, const QString& id) {
            set_drawer_collapsed(false);
            if (kind == "character") {
              select_character(id, true);
            } else if (kind == "region") {
              select_pin(id, true);
            } else if (kind == "building") {
              const auto fb = find_building(index_, id.toStdString());
              if (fb.region && fb.building) {
                select_building(QString::fromStdString(fb.region->id),
                                QString::fromStdString(fb.building->id), true);
              }
            } else if (kind == "faction") {
              select_faction(id);
            }
          });
  connect(changes_panel_, &AtlasChangesPanel::commit_hash_copied, this,
          [this](const QString& full_sha) {
            last_copied_commit_sha_ = full_sha;
            emit commit_hash_copied(full_sha);
            if (status_cb_) status_cb_("Copied commit SHA: " + full_sha.toStdString());
          });
  connect(changes_panel_, &AtlasChangesPanel::feed_changed, this,
          [this]() { sync_map_change_highlights(); });
  connect(changes_panel_, &AtlasChangesPanel::commit_selected, this,
          [this](const QString& full_sha) {
            if (!full_sha.isEmpty() && map_widget_ && !map_widget_->changed_since_enabled()) {
              map_widget_->set_changed_since_enabled(true);
            }
            sync_map_change_highlights();
          });
  connect(changes_panel_, &AtlasChangesPanel::commit_diff_requested, this,
          [this](const QString& full_sha, const QString& date_iso, const QString& author,
                 const QString& subject) {
            open_commit_diff_preview(full_sha, date_iso, author, subject, true);
          });
  drawer_stack_->addWidget(changes_panel_);

  // ---- Drawer Tab 4: Canon Decision Ledger (#319) ----
  decisions_panel_ = new AtlasDecisionsPanel(drawer_stack_);
  decisions_panel_->set_entity_display_resolver([this](const QString& id) {
    const std::string sid = id.toStdString();
    if (const auto* ch = find_character(index_, sid)) return QString::fromStdString(ch->name);
    if (const auto* r = find_region(index_, sid)) return QString::fromStdString(r->title);
    const auto fb = find_building(index_, sid);
    if (fb.building) return QString::fromStdString(fb.building->title);
    if (const auto* f = find_faction(index_, sid)) return QString::fromStdString(f->name);
    return id;
  });
  connect(decisions_panel_, &AtlasDecisionsPanel::entity_selected, this,
          [this](const QString& id) {
            set_drawer_collapsed(false);
            if (select_character(id, true)) return;
            if (select_pin(id, true)) return;
            const auto fb = find_building(index_, id.toStdString());
            if (fb.region && fb.building) {
              select_building(QString::fromStdString(fb.region->id),
                              QString::fromStdString(fb.building->id), true);
              return;
            }
            select_faction(id);
          });
  connect(decisions_panel_, &AtlasDecisionsPanel::open_source_requested, this,
          [this](const QString& file_rel, const QString& anchor, int line) {
            open_source_location(file_rel, anchor, line, true);
          });
  drawer_stack_->addWidget(decisions_panel_);

  drawer_root->addWidget(drawer_stack_, 1);

  main_splitter_->addWidget(view_stack_);
  main_splitter_->addWidget(drawer_container_);
  main_splitter_->setStretchFactor(0, 7);
  main_splitter_->setStretchFactor(1, 3);
  rp::dashboard::common::LayoutStore::bind_splitter(kScreenId, "main_splitter", main_splitter_,
                                                    {920, 430});
  connect(main_splitter_, &QSplitter::splitterMoved, this, [this](int, int) {
    const auto sz = main_splitter_->sizes();
    if (sz.size() == 2 && sz[1] >= 260) {
      expanded_drawer_width_ = sz[1];
    }
  });
  root->addWidget(main_splitter_, 1);

  // Animations: drawer width OutCubic (180 ms) + inspector crossfade OutQuad (140 ms).
  drawer_anim_ = new QVariantAnimation(this);
  drawer_anim_->setEasingCurve(QEasingCurve::OutCubic);
  connect(drawer_anim_, &QVariantAnimation::valueChanged, this, [this](const QVariant& val) {
    if (!main_splitter_) return;
    const int dw = std::max(0, val.toInt());
    const int total = std::max(dw + 240, main_splitter_->width());
    main_splitter_->setSizes({std::max(0, total - dw), dw});
  });
  connect(drawer_anim_, &QVariantAnimation::finished, this, [this]() {
    if (drawer_collapsed_ && drawer_container_) drawer_container_->hide();
  });

  inspector_opacity_ = new QGraphicsOpacityEffect(inspector_body_);
  inspector_opacity_->setOpacity(1.0);
  inspector_body_->setGraphicsEffect(inspector_opacity_);
  crossfade_anim_ = new QPropertyAnimation(inspector_opacity_, "opacity", this);
  crossfade_anim_->setEasingCurve(QEasingCurve::OutQuad);

  // Local keyboard shortcuts matching AtlasScreen::shortcuts() (skip when typing in QLineEdit).
  auto bind_key = [this](const QKeySequence& seq, auto&& fn) {
    auto* sc = new QShortcut(seq, this);
    sc->setContext(Qt::WidgetWithChildrenShortcut);
    connect(sc, &QShortcut::activated, this, [this, fn = std::forward<decltype(fn)>(fn)]() {
      if (qobject_cast<QLineEdit*>(QApplication::focusWidget()) != nullptr) return;
      fn();
    });
  };
  bind_key(QKeySequence(Qt::Key_M), [this]() {
    set_view_mode(view_mode_ == AtlasViewMode::Map ? AtlasViewMode::Graph : AtlasViewMode::Map);
  });
  bind_key(QKeySequence(Qt::Key_U), [this]() { set_undecided_only(!undecided_only_); });
  bind_key(QKeySequence(Qt::Key_G), [this]() { set_show_mechanics(!show_mechanics_); });
  bind_key(QKeySequence(Qt::Key_O), [this]() { open_selected_source(true); });
  bind_key(QKeySequence(Qt::Key_Plus), [this]() { zoom_in(); });
  bind_key(QKeySequence(Qt::Key_Equal), [this]() { zoom_in(); });
  bind_key(QKeySequence(Qt::Key_Minus), [this]() { zoom_out(); });
  bind_key(QKeySequence(Qt::Key_0), [this]() { fit_map(); });
  bind_key(QKeySequence(Qt::Key_N), [this]() { set_nudge_mode(!nudge_mode()); });
  bind_key(QKeySequence(Qt::Key_Slash), [this]() { focus_search(); });
  bind_key(QKeySequence(Qt::Key_Backslash),
           [this]() { set_drawer_collapsed(!drawer_collapsed_); });
  bind_key(QKeySequence(Qt::SHIFT | Qt::Key_M), [this]() { open_3d_graph_window(); });
  bind_key(QKeySequence(Qt::SHIFT | Qt::Key_B), [this]() {
    if (selection_kind_ == SelectionKind::Region && !selected_id_.isEmpty()) {
      open_building_viewer(selected_id_);
    }
  });
}

bool AtlasWidget::eventFilter(QObject* watched, QEvent* event) {
  if (watched == search_edit_ && event && event->type() == QEvent::KeyPress) {
    auto* ke = static_cast<QKeyEvent*>(event);
    if (ke->key() == Qt::Key_Escape) {
      if (!search_edit_->text().isEmpty()) {
        search_edit_->clear();
      }
      focus_active_canvas();
      ke->accept();
      return true;
    }
  }
  return QWidget::eventFilter(watched, event);
}

void AtlasWidget::restore_persisted_filters() {
  restoring_filters_ = true;
  const QString saved_view =
      rp::dashboard::common::LayoutStore::load_filter_string(kScreenId, "view", "map");
  view_mode_ = (saved_view.toLower() == "graph") ? AtlasViewMode::Graph : AtlasViewMode::Map;
  undecided_only_ =
      rp::dashboard::common::LayoutStore::load_filter_bool(kScreenId, "undecided_only", false);
  // Roadmap Rule 4: Show GDD / Mechanics ALWAYS starts OFF on fresh launch.
  show_mechanics_ =
      rp::dashboard::common::LayoutStore::load_filter_bool(kScreenId, "show_mechanics", false);
  safe_share_ =
      rp::dashboard::common::LayoutStore::load_filter_bool(kScreenId, "safe_share", false);
  animations_enabled_ =
      rp::dashboard::common::LayoutStore::load_filter_bool(kScreenId, "animations", true);
  const QString saved_search =
      rp::dashboard::common::LayoutStore::load_filter_string(kScreenId, "search", "");
  if (search_edit_) search_edit_->setText(saved_search);
  const bool saved_changed_since = rp::dashboard::common::LayoutStore::load_filter_bool(
      kScreenId, "changed_since_highlight", false);
  if (map_widget_) map_widget_->set_changed_since_enabled(saved_changed_since);
  restoring_filters_ = false;
}

void AtlasWidget::sync_toolbar_state() {
  const bool in_scene = is_in_placeholder_scene();
  if (map_view_btn_) map_view_btn_->setChecked(!in_scene && view_mode_ == AtlasViewMode::Map);
  if (graph_view_btn_) graph_view_btn_->setChecked(!in_scene && view_mode_ == AtlasViewMode::Graph);
  if (view_stack_ && !in_scene) {
    view_stack_->setCurrentIndex(view_mode_ == AtlasViewMode::Graph ? 1 : 0);
  }

  if (undecided_btn_) {
    QSignalBlocker b(undecided_btn_);
    undecided_btn_->setChecked(undecided_only_);
  }
  if (mechanics_btn_) {
    QSignalBlocker b(mechanics_btn_);
    mechanics_btn_->setChecked(show_mechanics_);
    mechanics_btn_->setText(show_mechanics_ ? QStringLiteral("GDD: ON")
                                            : QStringLiteral("GDD: OFF"));
  }
  if (safe_share_btn_) {
    QSignalBlocker b(safe_share_btn_);
    safe_share_btn_->setChecked(safe_share_);
    safe_share_btn_->setText(safe_share_ ? QStringLiteral("Safe Share: T0")
                                         : QStringLiteral("Safe Share: Off"));
  }
  if (motion_btn_) {
    QSignalBlocker b(motion_btn_);
    motion_btn_->setChecked(animations_enabled_);
    motion_btn_->setText(animations_enabled_ ? QStringLiteral("Motion: ON")
                                             : QStringLiteral("Motion: OFF"));
  }
  if (reopen_drawer_btn_) reopen_drawer_btn_->setVisible(drawer_collapsed_);
}

void AtlasWidget::sync_drawer_tabs() {
  const int idx = static_cast<int>(drawer_tab_);
  if (drawer_stack_) drawer_stack_->setCurrentIndex(idx);
  if (tab_inspector_btn_) tab_inspector_btn_->setChecked(drawer_tab_ == DrawerTab::Inspector);
  if (tab_directory_btn_) tab_directory_btn_->setChecked(drawer_tab_ == DrawerTab::Directory);
  if (tab_gaps_btn_) tab_gaps_btn_->setChecked(drawer_tab_ == DrawerTab::OpenGaps);
  if (tab_changes_btn_) tab_changes_btn_->setChecked(drawer_tab_ == DrawerTab::Changes);
  if (tab_decisions_btn_) tab_decisions_btn_->setChecked(drawer_tab_ == DrawerTab::Decisions);
}

void AtlasWidget::set_nudge_mode(bool on) {
  if (!workbench_) return;
  if (on) {
    if (view_mode_ != AtlasViewMode::Map) set_view_mode(AtlasViewMode::Map);
    if (drawer_collapsed_) set_drawer_collapsed(false);
  }
  workbench_->set_active(on);
  if (tools_nudge_act_) {
    QSignalBlocker b(tools_nudge_act_);
    tools_nudge_act_->setChecked(on);
  }
  if (nudge_status_btn_) {
    QSignalBlocker b(nudge_status_btn_);
    nudge_status_btn_->setChecked(on);
    nudge_status_btn_->setVisible(on || workbench_->pending_count() > 0);
  }
}

bool AtlasWidget::nudge_mode() const { return workbench_ && workbench_->active(); }

void AtlasWidget::open_poster_export_dialog() {
  if (!map_widget_) return;
  QString focus;
  if (!selected_id_.isEmpty()) {
    focus = selected_id_;
  } else if (map_widget_->view_state().zoom >= 1.8) {
    focus = QStringLiteral("detail");
  } else {
    focus = QStringLiteral("world");
  }
  rp::dashboard::atlas_tiles::AtlasPosterExportDialog dlg(map_widget_, pyramid_, repo_root_,
                                                          data_root_, focus, this);
  connect(&dlg, &rp::dashboard::atlas_tiles::AtlasPosterExportDialog::export_finished, this,
          [this](bool ok, const QString& saved_path, const QString& error) {
            if (!status_cb_) return;
            if (ok) {
              status_cb_(("Atlas poster saved: " + saved_path).toStdString());
            } else if (!error.isEmpty()) {
              status_cb_(("Atlas poster export failed: " + error).toStdString());
            }
          });
  dlg.exec();
}

CharacterSheetExportSnapshot AtlasWidget::capture_character_sheet_snapshot(
    const QString& char_id, bool force_safe_share) const {
  CharacterSheetExportSnapshot snap;
  const bool eff_safe = safe_share_ || force_safe_share;
  snap.safe_share = eff_safe;
  snap.show_mechanics = show_mechanics_;
  snap.base_font = font();

  const std::string cid = char_id.trimmed().toStdString();
  const std::string today = QDate::currentDate().toString(Qt::ISODate).toStdString();
  const OpenQuestionsReport* oq_ptr = open_questions_loaded_ ? &open_questions_ : nullptr;
  if (!build_character_sheet_data(index_, cid, oq_ptr, today, eff_safe, show_mechanics_,
                                  snap.data)) {
    return snap;
  }

  const auto* ch = find_character(index_, cid);
  if (!ch || snap.data.portrait_state == PortraitVisualState::Missing) {
    return snap;
  }

  auto cache_key_for = [&](const QString& sz, bool safe_flag) {
    return QStringLiteral("%1|%2|safe=%3")
        .arg(QString::fromStdString(ch->id), sz, safe_flag ? "1" : "0");
  };

  if (snap.data.portrait_state == PortraitVisualState::SafeMasked) {
    // Rule 7 hard boundary: NEVER copy safe=0 pixels for above-T0 / unknown-tier portraits!
    QImage masked = portrait_cache_.value(cache_key_for(QStringLiteral("full"), true));
    if (masked.isNull()) {
      masked = portrait_cache_.value(cache_key_for(QStringLiteral("thumb"), true));
    }
    if (!masked.isNull()) {
      snap.portrait_image = masked;
      snap.portrait_is_server_mask = true;
    }
    return snap;
  }

  // NormalT0 or NormalHigherTier (when Safe Share is OFF).
  QImage img = portrait_cache_.value(cache_key_for(QStringLiteral("full"), false));
  if (img.isNull()) img = portrait_cache_.value(cache_key_for(QStringLiteral("thumb"), false));
  if (img.isNull() && snap.data.portrait_state == PortraitVisualState::NormalT0) {
    img = portrait_cache_.value(cache_key_for(QStringLiteral("full"), true));
  }
  if (img.isNull() && !ch->portrait.path.empty()) {
    const auto resolved = resolve_source_path(repo_root_, ch->portrait.path);
    if (resolved.ok && resolved.exists) {
      img.load(QString::fromStdString(resolved.absolute_path.string()));
    }
  }
  snap.portrait_image = img;
  return snap;
}

void AtlasWidget::open_character_sheet_export_dialog() {
  if (selection_kind_ != SelectionKind::Character || selected_id_.isEmpty()) {
    if (status_cb_) {
      status_cb_("Select a character in the Lore Atlas first to export a character sheet.");
    }
    return;
  }
  const CharacterSheetExportSnapshot snap = capture_character_sheet_snapshot(selected_id_);
  if (snap.data.id.empty()) {
    if (status_cb_) status_cb_("Could not prepare character sheet snapshot for current selection.");
    return;
  }
  AtlasCharacterSheetExportDialog dlg(snap, repo_root_, data_root_, this);
  connect(&dlg, &AtlasCharacterSheetExportDialog::export_finished, this,
          [this](bool ok, const QString& saved_path, const QString& error) {
            if (!status_cb_) return;
            if (ok) {
              status_cb_(("Atlas character sheet saved: " + saved_path).toStdString());
            } else if (!error.isEmpty()) {
              status_cb_(("Atlas character sheet export failed: " + error).toStdString());
            }
          });
  dlg.exec();
}

bool AtlasWidget::show_selected_in_cast() {
  if (!navigate_cb_ || selection_kind_ != SelectionKind::Character || selected_id_.isEmpty()) {
    return false;
  }
  rp::dashboard::NavigationRequest request;
  request.screen_id = "cast";
  request.params["who"] = selected_id_.toStdString();
  request.params["tab"] = "characters";
  navigate_cb_(request);
  return true;
}

bool AtlasWidget::show_in_cast_button_visible() const {
  return show_in_cast_btn_ && !show_in_cast_btn_->isHidden();
}

bool AtlasWidget::export_character_sheet_button_visible() const {
  return export_char_sheet_btn_ && !export_char_sheet_btn_->isHidden();
}

std::vector<CharacterSheetExportSnapshot> AtlasWidget::capture_cast_sheet_snapshots(
    const CastExportFilter& filter, bool force_safe_share) const {
  std::vector<CharacterSheetExportSnapshot> out;
  const auto matched = filter_cast_for_export(index_, filter);
  out.reserve(matched.size());
  for (const auto* ch : matched) {
    if (!ch) continue;
    auto snap =
        capture_character_sheet_snapshot(QString::fromStdString(ch->id), force_safe_share);
    if (!snap.data.id.empty()) {
      out.push_back(std::move(snap));
    }
  }
  return out;
}

void AtlasWidget::open_cast_export_dialog() {
  if (!index_loaded_ || index_.characters.empty()) {
    if (status_cb_) {
      status_cb_("Load the Lore Atlas index first to export cast sheets.");
    }
    return;
  }
  auto count_provider = [this](const CastExportFilter& filter) -> int {
    return static_cast<int>(filter_cast_for_export(index_, filter).size());
  };
  auto snapshot_provider = [this](const CastExportFilter& filter,
                                  bool force_safe_share) -> std::vector<CharacterSheetExportSnapshot> {
    return capture_cast_sheet_snapshots(filter, force_safe_share);
  };
  AtlasCastExportDialog dlg(std::move(count_provider), std::move(snapshot_provider), safe_share_,
                            show_mechanics_, repo_root_, data_root_, this);
  connect(&dlg, &AtlasCastExportDialog::export_finished, this,
          [this](const CastExportResult& res) {
            if (!status_cb_) return;
            if (res.ok) {
              status_cb_(QStringLiteral("Atlas cast export saved (%1 sheets + contact sheet): %2")
                             .arg(res.sheet_paths.size())
                             .arg(res.output_dir)
                             .toStdString());
            } else if (!res.error.isEmpty()) {
              status_cb_(("Atlas cast export: " + res.error).toStdString());
            }
          });
  dlg.exec();
}

void AtlasWidget::set_repo_root(std::filesystem::path repo_root) {
  repo_root_ = std::move(repo_root);
  if (map_widget_) map_widget_->set_repo_root(QString::fromStdString(repo_root_.string()));
  if (workbench_) workbench_->set_world_map_path(repo_root_ / rp::dashboard::atlas_tiles::kWorldMapRelPath);
#ifdef RP_ATLAS_HAS_GRAPH_3D
  if (auto* w = graph_3d_window()) w->set_repo_root(repo_root_);
#endif
#ifdef RP_ATLAS_HAS_BUILDING_VIEWER
  if (auto* bw = building_viewer_window()) bw->set_repo_root(repo_root_);
#endif
#ifdef RP_ATLAS_HAS_SCENE_VIEW
  if (scene_viewport_) scene_viewport_->set_repo_root(repo_root_);
#endif
  if (index_loaded_) {
    resolve_and_load_plate();
    refresh_inspector(false);
  }
}

void AtlasWidget::set_data_root(std::filesystem::path data_root) {
  data_root_ = std::move(data_root);
  if (map_widget_) map_widget_->set_data_root(QString::fromStdString(data_root_.string()));
#ifdef RP_ATLAS_HAS_BUILDING_VIEWER
  if (auto* bw = building_viewer_window()) bw->set_data_root(data_root_);
#endif
#ifdef RP_ATLAS_HAS_SCENE_VIEW
  if (scene_viewport_) scene_viewport_->set_data_root(data_root_);
#endif
}

void AtlasWidget::set_plate_path_override(const QString& path) {
  plate_path_override_ = path;
  if (index_loaded_) resolve_and_load_plate();
}

void AtlasWidget::reload() {
  if (!api_) {
    status_strip_->set_error("Control API client not attached; cannot fetch /lore/index.");
    emit index_load_completed(false);
    return;
  }

  fetch_in_flight_ = true;
  const uint64_t gen = ++fetch_generation_;
  status_strip_->set_loading("Loading lore index from /lore/index...");

  api_->get_json(QStringLiteral("/lore/index"), [this, gen](const rp::dashboard::ApiResponse& resp) {
    if (gen != fetch_generation_) return;
    fetch_in_flight_ = false;
    if (!resp.ok || resp.status >= 400) {
      const std::string msg = format_lore_fetch_error(
          resp.status, resp.error.toStdString(),
          std::string(resp.raw_body.constData(), static_cast<size_t>(resp.raw_body.size())));
      status_strip_->set_error(QString::fromStdString(msg));
      if (status_cb_) status_cb_(msg);
      emit index_load_completed(false);
      return;
    }

    std::string parse_err;
    const std::string raw(resp.raw_body.constData(), static_cast<size_t>(resp.raw_body.size()));
    if (!load_index_json(raw, &parse_err)) {
      const QString msg = QStringLiteral("Invalid /lore/index payload: %1")
                              .arg(QString::fromStdString(parse_err));
      status_strip_->set_error(msg);
      emit index_load_completed(false);
      return;
    }
    emit index_load_completed(true);
  });

  // Fetch per-entity last-changed provenance (#296) and open questions (#302) alongside /lore/index.
  refresh_entity_changes();
  refresh_open_questions();
  if (changes_panel_ &&
      (drawer_tab_ == DrawerTab::Changes || changes_panel_->loaded_once() ||
       (map_widget_ && map_widget_->changed_since_enabled()))) {
    changes_panel_->refresh();
  }
  if (decisions_panel_ &&
      (drawer_tab_ == DrawerTab::Decisions || decisions_panel_->loaded_once())) {
    decisions_panel_->refresh();
  }
  // Fetch read-only concordance once per index load and cache client-side (#301).
  refresh_concordance();
  // Fetch read-only docs link health once per index load (#307 / #312).
  refresh_docs_health();
}

void AtlasWidget::refresh_open_questions() {
  if (!api_) {
    open_questions_loading_ = false;
    open_questions_error_ = QStringLiteral("Control API client not attached; cannot fetch /lore/open-questions.");
    if (open_questions_panel_) open_questions_panel_->set_error(open_questions_error_);
    refresh_inspector_open_questions_row();
    emit open_questions_load_completed(false);
    return;
  }

  open_questions_loading_ = true;
  open_questions_error_.clear();
  const uint64_t gen = ++open_questions_generation_;
  if (open_questions_panel_) {
    open_questions_panel_->set_loading(QStringLiteral("Loading open questions from /lore/open-questions…"));
  }
  refresh_inspector_open_questions_row();

  api_->get_json(QStringLiteral("/lore/open-questions?format=json"),
                 [this, gen](const rp::dashboard::ApiResponse& resp) {
                   if (gen != open_questions_generation_) return;
                   open_questions_loading_ = false;
                   const std::string raw(resp.raw_body.constData(),
                                         static_cast<size_t>(resp.raw_body.size()));
                   if (!resp.ok || resp.status >= 400) {
                     open_questions_error_ = QString::fromStdString(
                         format_open_questions_fetch_error(resp.status, resp.error.toStdString(), raw));
                     if (open_questions_panel_) open_questions_panel_->set_error(open_questions_error_);
                     refresh_inspector_open_questions_row();
                     emit open_questions_load_completed(false);
                     return;
                   }

                   std::string parse_err;
                   if (!load_open_questions_json(raw, &parse_err)) {
                     open_questions_error_ = QStringLiteral("Invalid /lore/open-questions payload: %1")
                                                 .arg(QString::fromStdString(parse_err));
                     if (open_questions_panel_) open_questions_panel_->set_error(open_questions_error_);
                     refresh_inspector_open_questions_row();
                     emit open_questions_load_completed(false);
                     return;
                   }
                   emit open_questions_load_completed(true);
                 });
}

bool AtlasWidget::load_open_questions_json(const std::string& json_text, std::string* error_out) {
  OpenQuestionsReport parsed;
  if (!parse_lore_open_questions_json(json_text, parsed, error_out)) {
    return false;
  }
  open_questions_ = std::move(parsed);
  open_questions_loaded_ = true;
  open_questions_loading_ = false;
  open_questions_error_.clear();
  if (open_questions_panel_) open_questions_panel_->set_report(open_questions_);
  refresh_inspector_open_questions_row();
  refresh_completeness_card();
  if (sort_gaps_by_missing_) refresh_open_gaps();
  if (tab_gaps_btn_) {
    tab_gaps_btn_->setToolTip(
        QStringLiteral("Open Gaps (%1 lint gaps · %2 open questions across %3 groups)")
            .arg(open_gaps_count_)
            .arg(open_questions_.total_questions)
            .arg(open_questions_.groups.size()));
  }
  return true;
}

void AtlasWidget::refresh_docs_health() {
  if (!api_) {
    docs_health_loading_ = false;
    docs_health_loaded_ = false;
    docs_health_error_ =
        QStringLiteral("Control API client not attached; cannot fetch /lore/docs-links.");
    if (docs_health_panel_) docs_health_panel_->set_error(docs_health_error_);
    emit docs_health_load_completed(false);
    return;
  }

  docs_health_loading_ = true;
  docs_health_error_.clear();
  const uint64_t gen = ++docs_health_generation_;
  if (docs_health_panel_) {
    docs_health_panel_->set_loading(
        QStringLiteral("Loading docs link health from /lore/docs-links…"));
  }

  api_->get_json(QStringLiteral("/lore/docs-links"),
                 [this, gen](const rp::dashboard::ApiResponse& resp) {
                   if (gen != docs_health_generation_) return;
                   docs_health_loading_ = false;
                   const std::string raw(resp.raw_body.constData(),
                                         static_cast<size_t>(resp.raw_body.size()));
                   if (!resp.ok || resp.status >= 400) {
                     docs_health_loaded_ = false;
                     docs_health_error_ = QString::fromStdString(
                         format_docs_health_fetch_error(resp.status, resp.error.toStdString(), raw));
                     if (docs_health_panel_) docs_health_panel_->set_error(docs_health_error_);
                     emit docs_health_load_completed(false);
                     return;
                   }

                   std::string parse_err;
                   if (!load_docs_health_json(raw, &parse_err)) {
                     docs_health_loaded_ = false;
                     docs_health_error_ = QStringLiteral("Invalid /lore/docs-links payload: %1")
                                              .arg(QString::fromStdString(parse_err));
                     if (docs_health_panel_) docs_health_panel_->set_error(docs_health_error_);
                     emit docs_health_load_completed(false);
                     return;
                   }
                   emit docs_health_load_completed(true);
                 });
}

bool AtlasWidget::load_docs_health_json(const std::string& json_text, std::string* error_out) {
  DocsHealthReport parsed;
  if (!parse_lore_docs_links_json(json_text, parsed, error_out)) {
    return false;
  }
  docs_health_ = std::move(parsed);
  docs_health_loaded_ = true;
  docs_health_loading_ = false;
  docs_health_error_.clear();
  if (docs_health_panel_) docs_health_panel_->set_report(docs_health_);
  refresh_completeness_card();
  if (sort_gaps_by_missing_) refresh_open_gaps();
  return true;
}

bool AtlasWidget::open_question_source(const QString& file_rel, const QString& anchor,
                                       const QString& quote, int line, bool show_dialog) {
  SourceRef ref;
  ref.file = file_rel.trimmed().toStdString();
  ref.anchor = anchor.trimmed().toStdString();
  ref.quote = quote.trimmed().toStdString();
  ref.line = line > 0 ? line : 0;

  const auto resolved = resolve_source_path(repo_root_, ref.file);
  if (!resolved.ok || !resolved.exists) {
    if (status_cb_) status_cb_(resolved.reason);
    return false;
  }

  const int resolved_line = locate_source_line(resolved.absolute_path, ref);
  last_opened_source_file_ = QString::fromStdString(ref.file);
  last_opened_source_line_ = resolved_line;
  emit source_open_requested(last_opened_source_file_, QString::fromStdString(ref.anchor),
                             resolved_line);
  if (show_dialog) {
    show_source_preview_dialog(resolved.absolute_path, ref, resolved_line);
  }
  return true;
}

void AtlasWidget::open_entity_open_questions(const QString& group_id) {
  if (drawer_collapsed_) set_drawer_collapsed(false);
  set_drawer_tab(DrawerTab::OpenGaps);
  if (open_questions_panel_) {
    if (!group_id.trimmed().isEmpty()) {
      open_questions_panel_->focus_entity_group(group_id);
    } else {
      open_questions_panel_->clear_entity_focus();
    }
  }
}

void AtlasWidget::focus_entity_from_open_question(const QString& group_id,
                                                  const QString& group_label,
                                                  const QString& anchor) {
  const std::string gid = group_id.trimmed().toStdString();
  const std::string glabel = group_label.trimmed().toStdString();
  const std::string anc = anchor.trimmed().toStdString();

  auto focus_character_keep_gaps = [this](const AtlasCharacter* ch) {
    selection_kind_ = SelectionKind::Character;
    selected_id_ = QString::fromStdString(ch->id);
    selected_building_region_id_.clear();
    const auto linked = regions_for_character(index_, ch->id);
    const QString first_region =
        linked.empty() ? QString() : QString::fromStdString(linked.front().region_id);
    if (map_widget_) {
      map_widget_->set_selected_pin(first_region);
      map_widget_->focus_character(selected_id_);
    }
    sync_graph_selection();
    refresh_inspector(false);
    emit selection_changed(QStringLiteral("who"), selected_id_);
  };

  auto focus_region_keep_gaps = [this](const AtlasRegion* r) {
    selection_kind_ = SelectionKind::Region;
    selected_id_ = QString::fromStdString(r->id);
    selected_building_region_id_.clear();
    if (map_widget_) {
      map_widget_->set_selected_pin(selected_id_);
      map_widget_->focus_pin(selected_id_);
    }
    sync_graph_selection();
    refresh_inspector(false);
    emit selection_changed(QStringLiteral("pin"), selected_id_);
  };

  // 1. Check building anchor inside world_map.json first if present.
  if (!anc.empty() && anc[0] != '#') {
    const auto fb = find_building(index_, anc, gid);
    if (fb.region && fb.building) {
      selection_kind_ = SelectionKind::Building;
      selected_id_ = QString::fromStdString(fb.building->id);
      selected_building_region_id_ = QString::fromStdString(fb.region->id);
      if (map_widget_) {
        map_widget_->set_selected_pin(selected_building_region_id_);
        map_widget_->focus_pin(selected_building_region_id_);
      }
      sync_graph_selection();
      refresh_inspector(false);
      emit selection_changed(QStringLiteral("building"), selected_id_);
      return;
    }
  }

  // 2. Direct region or character match on group_id.
  if (const auto* r = find_region(index_, gid)) {
    focus_region_keep_gaps(r);
    return;
  }
  if (const auto* ch = find_character(index_, gid)) {
    focus_character_keep_gaps(ch);
    return;
  }

  // 3. Shared brief ("nyxara+vaelen"): focus the first resolvable member.
  for (const auto& member : split_group_member_ids(gid)) {
    if (const auto* ch = find_character(index_, member)) {
      focus_character_keep_gaps(ch);
      return;
    }
    if (const auto* r = find_region(index_, member)) {
      focus_region_keep_gaps(r);
      return;
    }
  }

  // 4. Unbriefed lint group ("char:<Display Name>") or label fallback.
  const std::string unbriefed = unbriefed_char_group_name(gid);
  if (!unbriefed.empty()) {
    if (const auto* ch = find_character(index_, unbriefed)) {
      focus_character_keep_gaps(ch);
      return;
    }
  }
  if (!glabel.empty()) {
    if (const auto* ch = find_character(index_, glabel)) {
      focus_character_keep_gaps(ch);
      return;
    }
    if (const auto* r = find_region(index_, glabel)) {
      focus_region_keep_gaps(r);
      return;
    }
  }
}

void AtlasWidget::refresh_inspector_open_questions_row() {
  if (!inspector_open_questions_btn_) return;
  active_open_questions_group_id_.clear();

  if (selection_kind_ == SelectionKind::None || selected_id_.isEmpty()) {
    inspector_open_questions_btn_->hide();
    return;
  }

  if (open_questions_loading_ && !open_questions_loaded_) {
    inspector_open_questions_btn_->setText(QStringLiteral("Open questions: loading…"));
    inspector_open_questions_btn_->setEnabled(false);
    inspector_open_questions_btn_->show();
    return;
  }
  if (!open_questions_error_.isEmpty() && !open_questions_loaded_) {
    inspector_open_questions_btn_->setText(QStringLiteral("Open questions: unavailable"));
    inspector_open_questions_btn_->setEnabled(true);
    inspector_open_questions_btn_->show();
    return;
  }
  if (!open_questions_loaded_) {
    inspector_open_questions_btn_->hide();
    return;
  }

  std::string kind_hint;
  std::string display_name;
  switch (selection_kind_) {
    case SelectionKind::Region:
      kind_hint = "region";
      if (const auto* r = find_region(index_, selected_id_.toStdString())) display_name = r->title;
      break;
    case SelectionKind::Building:
      kind_hint = "building";
      if (const auto fb = find_building(index_, selected_id_.toStdString(),
                                        selected_building_region_id_.toStdString());
          fb.building) {
        display_name = fb.building->title;
      }
      break;
    case SelectionKind::Character:
      kind_hint = "character";
      if (const auto* ch = find_character(index_, selected_id_.toStdString())) display_name = ch->name;
      break;
    case SelectionKind::Faction:
      kind_hint = "faction";
      if (const auto* f = find_faction(index_, selected_id_.toStdString())) display_name = f->name;
      break;
    case SelectionKind::None:
      break;
  }

  const auto summary = summarize_entity_open_questions(
      open_questions_, selected_id_.toStdString(), display_name, kind_hint);
  const std::string ref_iso =
      open_questions_panel_ ? open_questions_panel_->effective_reference_date().toStdString()
                            : std::string();
  const QString text =
      QString::fromStdString(format_inspector_open_questions_summary(summary, ref_iso));
  active_open_questions_group_id_ = QString::fromStdString(summary.group_id);
  inspector_open_questions_btn_->setText(
      summary.count > 0 ? (text + QStringLiteral(" ▸")) : text);
  inspector_open_questions_btn_->setEnabled(summary.count > 0);
  inspector_open_questions_btn_->show();
}

void AtlasWidget::refresh_entity_changes() {
  if (!api_) {
    entity_changes_loading_ = false;
    entity_changes_error_ = QStringLiteral("Control API client not attached.");
    refresh_last_changed_row();
    emit entity_changes_load_completed(false);
    return;
  }

  entity_changes_loading_ = true;
  entity_changes_error_.clear();
  const uint64_t gen = ++changes_generation_;
  refresh_last_changed_row();

  api_->get_json(QStringLiteral("/lore/changes"), [this, gen](const rp::dashboard::ApiResponse& resp) {
    if (gen != changes_generation_) return;
    entity_changes_loading_ = false;
    const std::string raw(resp.raw_body.constData(), static_cast<size_t>(resp.raw_body.size()));
    if (!resp.ok || resp.status >= 400) {
      entity_changes_error_ = QString::fromStdString(
          format_changes_fetch_error(resp.status, resp.error.toStdString(), raw));
      refresh_last_changed_row();
      emit entity_changes_load_completed(false);
      return;
    }

    std::string parse_err;
    if (!load_entity_changes_json(raw, &parse_err)) {
      entity_changes_error_ = QStringLiteral("Invalid /lore/changes payload: %1")
                                  .arg(QString::fromStdString(parse_err));
      refresh_last_changed_row();
      emit entity_changes_load_completed(false);
      return;
    }
    emit entity_changes_load_completed(true);
  });
}

bool AtlasWidget::load_entity_changes_json(const std::string& json_text, std::string* error_out) {
  LoreEntityChangesFeed parsed;
  if (!parse_lore_entity_changes_json(json_text, parsed, error_out)) {
    return false;
  }
  entity_changes_ = std::move(parsed);
  entity_changes_loaded_ = true;
  entity_changes_loading_ = false;
  entity_changes_error_.clear();
  refresh_last_changed_row();
  return true;
}

void AtlasWidget::refresh_concordance() {
  if (!api_) {
    concordance_loading_ = false;
    concordance_loaded_ = false;
    concordance_error_ =
        QStringLiteral("Control API client not attached; cannot fetch /lore/concordance.");
    refresh_mentions_section();
    refresh_retired_names_panel();
    emit concordance_load_completed(false);
    return;
  }

  concordance_loading_ = true;
  concordance_error_.clear();
  const uint64_t gen = ++concordance_generation_;
  refresh_mentions_section();
  refresh_retired_names_panel();

  api_->get_json(QStringLiteral("/lore/concordance"),
                 [this, gen](const rp::dashboard::ApiResponse& resp) {
                   if (gen != concordance_generation_) return;
                   concordance_loading_ = false;
                   const std::string raw(resp.raw_body.constData(),
                                         static_cast<size_t>(resp.raw_body.size()));
                   if (!resp.ok || resp.status >= 400) {
                     concordance_loaded_ = false;
                     concordance_error_ = QString::fromStdString(
                         format_concordance_fetch_error(resp.status, resp.error.toStdString(), raw));
                     refresh_mentions_section();
                     refresh_retired_names_panel();
                     emit concordance_load_completed(false);
                     return;
                   }

                   std::string parse_err;
                   if (!load_concordance_json(raw, &parse_err)) {
                     concordance_loaded_ = false;
                     concordance_error_ = QStringLiteral("Invalid /lore/concordance payload: %1")
                                              .arg(QString::fromStdString(parse_err));
                     refresh_mentions_section();
                     refresh_retired_names_panel();
                     emit concordance_load_completed(false);
                     return;
                   }
                   emit concordance_load_completed(true);
                 });
}

bool AtlasWidget::load_concordance_json(const std::string& json_text, std::string* error_out) {
  LoreConcordance parsed;
  if (!parse_lore_concordance_json(json_text, parsed, error_out)) {
    return false;
  }
  concordance_ = std::move(parsed);
  concordance_loaded_ = true;
  concordance_loading_ = false;
  concordance_error_.clear();
  refresh_mentions_section();
  refresh_completeness_card();
  if (sort_gaps_by_missing_) refresh_open_gaps();
  refresh_retired_names_panel();
  return true;
}

void AtlasWidget::simulate_fetch_error(int http_status, const QString& message) {
  fetch_in_flight_ = false;
  ++fetch_generation_;
  const std::string msg = format_lore_fetch_error(http_status, message.toStdString(), "");
  status_strip_->set_error(QString::fromStdString(msg));
}

bool AtlasWidget::load_index_json(const std::string& json_text, std::string* error_out) {
  AtlasIndex parsed;
  if (!parse_lore_index_json(json_text, parsed, error_out)) {
    return false;
  }
  index_ = std::move(parsed);
  index_loaded_ = true;
  portrait_cache_.clear();
  ++portrait_generation_;

  if (index_.empty()) {
    status_strip_->set_empty(
        "Lore index is empty",
        "Check docs/design/bibles/lore_bible.md and game/data/world_map/world_map.json, then click Reload.");
  } else {
    status_strip_->clear();
  }

  apply_index_to_views();
  resolve_and_load_plate();
  refresh_directory();
  refresh_open_gaps();
  refresh_retired_names_panel();
  apply_pending_navigation();
  refresh_inspector(false);
  return true;
}

void AtlasWidget::apply_index_to_views() {
  if (map_widget_) {
    map_widget_->set_index_json(index_.raw_json);
    if (workbench_ && workbench_->pending_count() == 0) map_widget_->clear_pin_uv_overrides();
    map_widget_->set_undecided_only(undecided_only_);
    map_widget_->set_search_query(search_query());
    sync_map_change_highlights();
  }
  if (graph_widget_) {
    graph_widget_->set_index(&index_);
    graph_widget_->set_filters(search_query(), undecided_only_, show_mechanics_);
  }
  if (connection_panel_) {
    connection_panel_->set_show_mechanics(show_mechanics_);
    connection_panel_->set_index(&index_);
    connection_panel_->set_selected_entity_hint(selected_id_);
  }
  sync_connection_panel_visibility();
#ifdef RP_ATLAS_HAS_GRAPH_3D
  if (auto* w = graph_3d_window()) {
    w->set_index(index_);
    w->set_filters(search_query(), undecided_only_, show_mechanics_);
    w->set_safe_share(safe_share_);
    w->set_selected_id(selected_id_);
  }
#endif
}

void AtlasWidget::sync_graph_filters() {
  const QString q = search_query();
  if (graph_widget_) graph_widget_->set_filters(q, undecided_only_, show_mechanics_);
#ifdef RP_ATLAS_HAS_GRAPH_3D
  if (auto* w = graph_3d_window()) {
    w->set_filters(q, undecided_only_, show_mechanics_);
  }
#endif
}

void AtlasWidget::sync_graph_selection() {
  if (graph_widget_) graph_widget_->set_selected_entity(selected_id_);
  if (connection_panel_) connection_panel_->set_selected_entity_hint(selected_id_);
#ifdef RP_ATLAS_HAS_GRAPH_3D
  if (auto* w = graph_3d_window()) {
    w->set_selected_id(selected_id_);
  }
#endif
}

void AtlasWidget::sync_connection_panel_visibility() {
  if (!connection_panel_) return;
  const bool show = (view_mode_ == AtlasViewMode::Graph) || connection_panel_->has_active_query();
  connection_panel_->setVisible(show);
}

void AtlasWidget::connect_entities(const QString& from_id, const QString& to_id,
                                   bool decided_only) {
  set_view_mode(AtlasViewMode::Graph);
  set_drawer_collapsed(false);
  set_drawer_tab(DrawerTab::Inspector);
  // Clear search/undecided filters that could hide the queried endpoints or decided edges.
  if (!search_query().isEmpty()) set_search_query({});
  if (undecided_only_) set_undecided_only(false);
  if (connection_panel_) {
    connection_panel_->set_endpoints(from_id, to_id, decided_only);
  }
  sync_connection_panel_visibility();
  if (inspector_scroll_ && inspector_scroll_->verticalScrollBar()) {
    inspector_scroll_->verticalScrollBar()->setValue(0);
  }
}

void AtlasWidget::clear_entity_connection() {
  if (connection_panel_) connection_panel_->clear_connection();
  if (graph_widget_) graph_widget_->clear_highlighted_paths();
  sync_connection_panel_visibility();
}

void AtlasWidget::open_connect_entities_dialog() {
  if (!index_loaded_ || index_.graph_nodes.empty()) {
    if (status_cb_) status_cb_("No §7 graph entities loaded yet.");
    return;
  }
  QString init_a = connection_panel_ ? connection_panel_->from_id() : QString{};
  QString init_b = connection_panel_ ? connection_panel_->to_id() : QString{};
  const bool init_dec = connection_panel_ && connection_panel_->decided_only();
  if (init_a.isEmpty() && !selected_id_.isEmpty()) {
    init_a = selected_id_;
  }
  AtlasConnectDialog dlg(index_, init_a, init_b, init_dec, this);
  if (dlg.exec() == QDialog::Accepted) {
    connect_entities(dlg.selected_from_id(), dlg.selected_to_id(), dlg.decided_only());
  }
}

void AtlasWidget::open_3d_graph_window() {
#ifdef RP_ATLAS_HAS_GRAPH_3D
  auto* w = graph_3d_window();
  if (!w) {
    // Strictly lazy on demand (Roadmap Rule 9): only allocate Qt Quick 3D when requested.
    w = new rp::dashboard::atlas_graph_3d::AtlasGraph3DWindow(nullptr);
    w->setAttribute(Qt::WA_DeleteOnClose);
    graph_3d_window_ = w;

    w->set_api_client(api_);
    if (!repo_root_.empty()) w->set_repo_root(repo_root_);
    if (index_loaded_) w->set_index(index_);
    w->set_filters(search_query(), undecided_only_, show_mechanics_);
    w->set_safe_share(safe_share_);
    w->set_selected_id(selected_id_);

    connect(w, &rp::dashboard::atlas_graph_3d::AtlasGraph3DWindow::entity_selected, this,
            [this](const QString& id) {
              if (!id.isEmpty()) on_graph_entity_clicked(id);
            });
    connect(w, &rp::dashboard::atlas_graph_3d::AtlasGraph3DWindow::jump_on_map_requested, this,
            [this](const QString& id) {
              set_view_mode(AtlasViewMode::Map);
              if (!select_character(id, true)) {
                select_pin(id, true);
              }
            });
    connect(w, &rp::dashboard::atlas_graph_3d::AtlasGraph3DWindow::show_mechanics_toggled, this,
            [this](bool on) { set_show_mechanics(on); });
    connect(w, &rp::dashboard::atlas_graph_3d::AtlasGraph3DWindow::undecided_only_toggled, this,
            [this](bool on) { set_undecided_only(on); });
    connect(w, &rp::dashboard::atlas_graph_3d::AtlasGraph3DWindow::safe_share_toggled, this,
            [this](bool on) { set_safe_share(on); });
  }
  w->show();
  w->raise();
  w->activateWindow();
#else
  if (status_cb_) {
    status_cb_("3D Relationship Graph requires Qt Quick 3D (2D Relationship Graph remains active).");
  }
#endif
}

void AtlasWidget::close_3d_graph_window() {
  if (graph_3d_window_) {
    QWidget* w = graph_3d_window_.data();
    graph_3d_window_.clear();
    w->setAttribute(Qt::WA_DeleteOnClose, false);
    w->close();
    delete w;
  }
}

bool AtlasWidget::is_3d_graph_open() const {
  return graph_3d_window_ && graph_3d_window_->isVisible();
}

rp::dashboard::atlas_graph_3d::AtlasGraph3DWindow* AtlasWidget::graph_3d_window() const {
#ifdef RP_ATLAS_HAS_GRAPH_3D
  return qobject_cast<rp::dashboard::atlas_graph_3d::AtlasGraph3DWindow*>(graph_3d_window_.data());
#else
  return nullptr;
#endif
}


void AtlasWidget::open_building_viewer(const QString& region_id, const QString& building_id) {
#ifdef RP_ATLAS_HAS_BUILDING_VIEWER
  auto* w = building_viewer_window();
  if (!w) {
    // Strictly lazy on demand (Roadmap Rule 9): only allocate Qt Quick 3D when requested.
    w = new rp::dashboard::atlas_buildings::AtlasBuildingViewerWindow(nullptr);
    w->setAttribute(Qt::WA_DeleteOnClose);
    building_viewer_window_ = w;
    if (!data_root_.empty()) w->set_data_root(data_root_);
    if (!repo_root_.empty()) w->set_repo_root(repo_root_);
  }
  QString rtitle;
  QString pconf;
  QString cconf;
  if (const auto* r = find_region(index_, region_id.toStdString())) {
    rtitle = QString::fromStdString(r->title);
    pconf = QString::fromStdString(r->placement_confidence);
    cconf = QString::fromStdString(r->coord_confidence);
  }
  if (building_id.isEmpty()) {
    w->load_region(region_id, rtitle, pconf, cconf);
  } else {
    QString btitle;
    QString bpconf;
    QString bcconf;
    QString bsource;
    if (map_widget_) {
      for (const auto& b : map_widget_->laid_out_buildings()) {
        if (QString::fromStdString(b.region_id) == region_id &&
            QString::fromStdString(b.building_id) == building_id) {
          btitle = QString::fromStdString(b.title);
          // Raw world_map tokens (the viewer formats its own chips; the map's labels differ).
          using PC = rp::dashboard::atlas::PlacementConfidence;
          using CC = rp::dashboard::atlas::CoordConfidence;
          bpconf = b.placement_confidence == PC::Overseer   ? QStringLiteral("overseer")
                   : b.placement_confidence == PC::Inferred ? QStringLiteral("inferred")
                                                            : QStringLiteral("open");
          bcconf = b.coord_confidence == CC::OverseerReviewed ? QStringLiteral("overseer_reviewed")
                   : b.coord_confidence == CC::Drafted        ? QStringLiteral("drafted")
                                                              : QString();
          bsource = QString::fromStdString(b.source);
          break;
        }
      }
    }
    w->open_building(region_id, building_id, rtitle, pconf, cconf, btitle, bpconf, bcconf,
                     bsource);
  }
  w->show();
  w->raise();
  w->activateWindow();
#else
  Q_UNUSED(region_id);
  Q_UNUSED(building_id);
  if (status_cb_) {
    status_cb_("3D Building Viewer requires Qt Quick 3D (Atlas map & inspector remain active).");
  }
#endif
}

void AtlasWidget::close_building_viewer() {
  if (building_viewer_window_) {
    QWidget* w = building_viewer_window_.data();
    building_viewer_window_.clear();
    w->setAttribute(Qt::WA_DeleteOnClose, false);
    w->close();
    delete w;
  }
}

bool AtlasWidget::is_building_viewer_open() const {
  return building_viewer_window_ && building_viewer_window_->isVisible();
}

rp::dashboard::atlas_buildings::AtlasBuildingViewerWindow* AtlasWidget::building_viewer_window()
    const {
#ifdef RP_ATLAS_HAS_BUILDING_VIEWER
  return qobject_cast<rp::dashboard::atlas_buildings::AtlasBuildingViewerWindow*>(
      building_viewer_window_.data());
#else
  return nullptr;
#endif
}

void AtlasWidget::on_graph_entity_clicked(const QString& id) {
  if (select_character(id, true)) return;
  if (select_faction(id)) return;
  select_pin(id, true);
}

void AtlasWidget::resolve_and_load_plate() {
  QString plate_file = plate_path_override_;
  if (plate_file.isEmpty() && !index_.plate.path.empty()) {
    const auto resolved = resolve_source_path(repo_root_, index_.plate.path);
    if (resolved.ok && resolved.exists) {
      plate_file = QString::fromStdString(resolved.absolute_path.string());
    }
  }
  if (map_widget_ && !plate_file.isEmpty()) {
    map_widget_->set_plate_path_async(plate_file);
  }
}

void AtlasWidget::apply_navigation(const rp::dashboard::NavigationRequest& request) {
  const AtlasRoute route = parse_atlas_route(request);
  if (!route.saved_view_name.empty()) {
    if (!index_loaded_) {
      pending_nav_ = request;
      return;
    }
    open_saved_view(QString::fromStdString(route.saved_view_name));
    return;
  }
  if (route.has_view_mode) {
    set_view_mode(route.view);
  }
  if (!index_loaded_) {
    if (!route.pin_id.empty() || !route.who_id.empty()) {
      pending_nav_ = request;
    }
    return;
  }
  if (!route.pin_id.empty()) {
    if (route.pin_id == "causeway" || route.pin_id == "causeway_island") {
      set_drawer_collapsed(false);
      set_drawer_tab(DrawerTab::Inspector);
      open_causeway_cluster_list();
    } else {
      select_pin(QString::fromStdString(route.pin_id), true);
    }
  } else if (!route.who_id.empty()) {
    select_character(QString::fromStdString(route.who_id), true);
  }
}

void AtlasWidget::apply_pending_navigation() {
  if (!pending_nav_.has_value()) return;
  const auto req = *pending_nav_;
  pending_nav_.reset();
  apply_navigation(req);
}

bool AtlasWidget::select_pin(const QString& pin_id, bool focus_map) {
  const auto* r = find_region(index_, pin_id.toStdString());
  if (!r) return false;
  const bool changed =
      (selection_kind_ != SelectionKind::Region || selected_id_ != QString::fromStdString(r->id));
  selection_kind_ = SelectionKind::Region;
  selected_id_ = QString::fromStdString(r->id);
  selected_building_region_id_.clear();
  if (!is_causeway_member_id(r->id)) {
    close_causeway_cluster_list();
  }
  if (drawer_collapsed_) set_drawer_collapsed(false);
  set_drawer_tab(DrawerTab::Inspector);

  if (map_widget_) {
    map_widget_->set_selected_pin(selected_id_);
    if (focus_map) map_widget_->focus_pin(selected_id_);
  }
  sync_graph_selection();
  refresh_inspector(changed);
  emit selection_changed(QStringLiteral("pin"), selected_id_);
  return true;
}

bool AtlasWidget::select_building(const QString& region_id, const QString& building_id,
                                  bool focus_map) {
  const auto fb = find_building(index_, building_id.toStdString(), region_id.toStdString());
  if (!fb.region || !fb.building) return false;
  const QString bid = QString::fromStdString(fb.building->id);
  const QString rid = QString::fromStdString(fb.region->id);
  const bool changed = (selection_kind_ != SelectionKind::Building || selected_id_ != bid ||
                        selected_building_region_id_ != rid);
  selection_kind_ = SelectionKind::Building;
  selected_id_ = bid;
  selected_building_region_id_ = rid;
  close_causeway_cluster_list();
  if (drawer_collapsed_) set_drawer_collapsed(false);
  set_drawer_tab(DrawerTab::Inspector);

  if (map_widget_) {
    map_widget_->set_selected_pin(rid);
    if (focus_map) map_widget_->focus_pin(rid);
  }
  sync_graph_selection();
  refresh_inspector(changed);
  emit selection_changed(QStringLiteral("building"), selected_id_);
  return true;
}

bool AtlasWidget::select_character(const QString& who_id, bool focus_map) {
  const auto* ch = find_character(index_, who_id.toStdString());
  if (!ch) return false;
  const bool changed = (selection_kind_ != SelectionKind::Character ||
                        selected_id_ != QString::fromStdString(ch->id));
  selection_kind_ = SelectionKind::Character;
  selected_id_ = QString::fromStdString(ch->id);
  selected_building_region_id_.clear();
  close_causeway_cluster_list();
  if (drawer_collapsed_) set_drawer_collapsed(false);
  set_drawer_tab(DrawerTab::Inspector);

  const auto linked = regions_for_character(index_, ch->id);
  const QString first_region =
      linked.empty() ? QString() : QString::fromStdString(linked.front().region_id);

  if (map_widget_) {
    map_widget_->set_selected_pin(first_region);
    if (focus_map) map_widget_->focus_character(selected_id_);
  }
  sync_graph_selection();
  refresh_inspector(changed);
  emit selection_changed(QStringLiteral("who"), selected_id_);
  return true;
}

bool AtlasWidget::select_faction(const QString& faction_id) {
  const auto* fac = find_faction(index_, faction_id.toStdString());
  if (!fac) return false;
  const bool changed = (selection_kind_ != SelectionKind::Faction ||
                        selected_id_ != QString::fromStdString(fac->id));
  selection_kind_ = SelectionKind::Faction;
  selected_id_ = QString::fromStdString(fac->id);
  selected_building_region_id_.clear();
  close_causeway_cluster_list();
  if (drawer_collapsed_) set_drawer_collapsed(false);
  set_drawer_tab(DrawerTab::Inspector);
  sync_graph_selection();
  refresh_inspector(changed);
  emit selection_changed(QStringLiteral("faction"), selected_id_);
  return true;
}

void AtlasWidget::open_causeway_cluster_list(const QStringList& member_ids) {
  populate_causeway_list(member_ids);
  if (causeway_group_) causeway_group_->show();
}

void AtlasWidget::close_causeway_cluster_list() {
  if (causeway_group_) causeway_group_->hide();
}

void AtlasWidget::populate_causeway_list(const QStringList& member_ids) {
  clear_layout(causeway_list_layout_);
  causeway_titles_.clear();

  std::vector<const AtlasRegion*> members;
  if (!member_ids.isEmpty()) {
    for (const QString& id : member_ids) {
      if (const auto* r = find_region(index_, id.toStdString())) {
        members.push_back(r);
      }
    }
  }
  if (members.empty()) {
    members = causeway_cluster_members(index_);
  }

  for (const auto* r : members) {
    causeway_titles_.push_back(QString::fromStdString(r->title));
    const QString label = QStringLiteral("%1\nPlacement: %2 · Coords: %3")
                              .arg(QString::fromStdString(r->title),
                                   QString::fromStdString(display_confidence(r->placement_confidence)),
                                   QString::fromStdString(display_coord_confidence(r->coord_confidence)));
    auto* btn = new QPushButton(label, causeway_group_);
    btn->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
    btn->setCursor(Qt::PointingHandCursor);
    btn->setToolTip(QString::fromStdString(r->description));
    btn->setStyleSheet(
        "QPushButton { text-align: left; padding: 7px 10px; background: #291c15; "
        "color: #f4e8d8; border: 1px solid #593e2e; border-radius: 6px; }"
        "QPushButton:hover { background: #3b281d; border-color: #e5b254; }");
    const QString rid = QString::fromStdString(r->id);
    connect(btn, &QPushButton::clicked, this, [this, rid]() { select_pin(rid, true); });
    causeway_list_layout_->addWidget(btn);
  }
  if (members.empty()) {
    causeway_list_layout_->addWidget(
        new QLabel(QStringLiteral("No Causeway Island sites loaded in current index."),
                   causeway_group_));
  }
}

void AtlasWidget::set_view_mode(AtlasViewMode mode) {
  view_mode_ = mode;
  if (mode != AtlasViewMode::Map && nudge_mode()) set_nudge_mode(false);
  if (view_stack_) view_stack_->setCurrentIndex(view_mode_ == AtlasViewMode::Graph ? 1 : 0);
  sync_toolbar_state();
  sync_connection_panel_visibility();
  if (!restoring_filters_) {
    rp::dashboard::common::LayoutStore::save_filter_string(
        kScreenId, "view", mode == AtlasViewMode::Graph ? QStringLiteral("graph") : QStringLiteral("map"));
  }
}

void AtlasWidget::set_undecided_only(bool enabled) {
  undecided_only_ = enabled;
  sync_toolbar_state();
  if (!restoring_filters_) {
    rp::dashboard::common::LayoutStore::save_filter_bool(kScreenId, "undecided_only", enabled);
  }
  if (map_widget_) map_widget_->set_undecided_only(enabled);
  sync_graph_filters();
  refresh_directory();
}

QString AtlasWidget::edge_text(const std::string& label) const {
  return QString::fromStdString(show_mechanics_ ? label : lore_label(label));
}

void AtlasWidget::set_show_mechanics(bool enabled) {
  show_mechanics_ = enabled;
  sync_toolbar_state();
  if (!restoring_filters_) {
    rp::dashboard::common::LayoutStore::save_filter_bool(kScreenId, "show_mechanics", enabled);
  }
  sync_graph_filters();
  if (connection_panel_) connection_panel_->set_show_mechanics(enabled);
  refresh_inspector(false);
}

void AtlasWidget::set_safe_share(bool enabled) {
  if (safe_share_ == enabled) {
    sync_toolbar_state();
    return;
  }
  safe_share_ = enabled;
  ++portrait_generation_;
  sync_toolbar_state();
  if (map_widget_) map_widget_->set_safe_share(safe_share_);
#ifdef RP_ATLAS_HAS_GRAPH_3D
  if (auto* w = graph_3d_window()) w->set_safe_share(safe_share_);
#endif
  if (!restoring_filters_) {
    rp::dashboard::common::LayoutStore::save_filter_bool(kScreenId, "safe_share", enabled);
  }
  refresh_inspector(false);
  emit safe_share_changed(enabled);
}

void AtlasWidget::set_animations_enabled(bool enabled) {
  animations_enabled_ = enabled;
  sync_toolbar_state();
  if (map_widget_) map_widget_->set_animations_enabled(enabled);
  if (!enabled) {
    if (drawer_anim_ && drawer_anim_->state() == QAbstractAnimation::Running) {
      drawer_anim_->stop();
      apply_drawer_width(drawer_collapsed_ ? 0 : expanded_drawer_width_, false);
    }
    if (crossfade_anim_ && crossfade_anim_->state() == QAbstractAnimation::Running) {
      crossfade_anim_->stop();
      if (inspector_opacity_) inspector_opacity_->setOpacity(1.0);
    }
  }
  if (!restoring_filters_) {
    rp::dashboard::common::LayoutStore::save_filter_bool(kScreenId, "animations", enabled);
  }
  emit animations_enabled_changed(enabled);
}

void AtlasWidget::set_drawer_collapsed(bool collapsed) {
  if (drawer_collapsed_ == collapsed) {
    sync_toolbar_state();
    return;
  }
  drawer_collapsed_ = collapsed;
  if (!collapsed && drawer_container_) {
    drawer_container_->show();
  }
  if (collapsed && main_splitter_) {
    const auto sz = main_splitter_->sizes();
    if (sz.size() == 2 && sz[1] >= 260) expanded_drawer_width_ = sz[1];
  }
  sync_toolbar_state();
  apply_drawer_width(collapsed ? 0 : expanded_drawer_width_, true);
}

void AtlasWidget::apply_drawer_width(int target_width, bool animate) {
  if (!main_splitter_) return;
  const int dur = animate ? effective_anim_duration_ms(kAnimDrawerSlideMs, animations_enabled_) : 0;
  last_drawer_anim_duration_ms_ = dur;

  const auto sz = main_splitter_->sizes();
  const int current_w = (sz.size() == 2) ? sz[1] : (drawer_collapsed_ ? 0 : expanded_drawer_width_);
  if (drawer_anim_) drawer_anim_->stop();

  if (dur <= 0 || !isVisible()) {
    const int total = std::max(target_width + 240, main_splitter_->width());
    main_splitter_->setSizes({std::max(0, total - target_width), target_width});
    if (drawer_collapsed_ && drawer_container_) drawer_container_->hide();
    return;
  }

  drawer_anim_->setDuration(dur);
  drawer_anim_->setStartValue(current_w);
  drawer_anim_->setEndValue(target_width);
  drawer_anim_->start();
}

void AtlasWidget::set_drawer_tab(DrawerTab tab) {
  drawer_tab_ = tab;
  sync_drawer_tabs();
  if (tab == DrawerTab::Changes && changes_panel_) {
    changes_panel_->ensure_loaded();
  } else if (tab == DrawerTab::Decisions && decisions_panel_) {
    decisions_panel_->ensure_loaded();
  }
}

void AtlasWidget::set_search_query(const QString& query) {
  if (search_edit_) search_edit_->setText(query);
}

QString AtlasWidget::search_query() const {
  return search_edit_ ? search_edit_->text() : QString();
}

void AtlasWidget::focus_search() {
  if (!search_edit_) return;
  search_edit_->setFocus(Qt::ShortcutFocusReason);
  search_edit_->selectAll();
}

void AtlasWidget::focus_active_canvas() {
  if (is_in_placeholder_scene()) {
#ifdef RP_ATLAS_HAS_SCENE_VIEW
    if (scene_viewport_) scene_viewport_->setFocus(Qt::OtherFocusReason);
#endif
    return;
  }
  if (view_mode_ == AtlasViewMode::Graph) {
    if (graph_widget_) graph_widget_->setFocus(Qt::OtherFocusReason);
    return;
  }
  if (map_widget_) map_widget_->setFocus(Qt::OtherFocusReason);
}

void AtlasWidget::zoom_in() {
  if (view_mode_ == AtlasViewMode::Graph) {
    if (graph_widget_) {
      graph_widget_->zoom_in();
      return;
    }
  }
  if (map_widget_) map_widget_->zoom_in();
}

void AtlasWidget::zoom_out() {
  if (view_mode_ == AtlasViewMode::Graph) {
    if (graph_widget_) {
      graph_widget_->zoom_out();
      return;
    }
  }
  if (map_widget_) map_widget_->zoom_out();
}

void AtlasWidget::fit_map() {
  if (view_mode_ == AtlasViewMode::Graph) {
    if (graph_widget_) {
      graph_widget_->fit_to_window();
      return;
    }
  }
  if (map_widget_) map_widget_->fit_to_window();
}

void AtlasWidget::reset_layout() {
  restoring_filters_ = true;
  if (search_edit_) search_edit_->clear();
  undecided_only_ = false;
  show_mechanics_ = false;
  safe_share_ = false;
  animations_enabled_ = true;
  drawer_collapsed_ = false;
  drawer_tab_ = DrawerTab::Inspector;
  expanded_drawer_width_ = 430;
  view_mode_ = AtlasViewMode::Map;
  if (view_stack_) view_stack_->setCurrentIndex(0);
  if (drawer_container_) drawer_container_->show();
  if (main_splitter_) main_splitter_->setSizes({920, 430});
  restoring_filters_ = false;

  sync_toolbar_state();
  sync_drawer_tabs();
  if (map_widget_) {
    map_widget_->set_undecided_only(false);
    map_widget_->set_search_query({});
    map_widget_->set_changed_since_enabled(false);
    map_widget_->fit_to_window();
  }
  if (graph_widget_) {
    graph_widget_->set_filters({}, false, false);
    graph_widget_->clear_highlighted_paths();
    graph_widget_->fit_to_window();
  }
  if (connection_panel_) {
    connection_panel_->set_show_mechanics(false);
    connection_panel_->clear_connection();
  }
  sync_connection_panel_visibility();
  if (changes_panel_) changes_panel_->reset_layout();
  if (decisions_panel_) {
    decisions_panel_->reset_layout();
    decisions_panel_->set_search_query({});
  }
  if (open_questions_panel_) {
    open_questions_panel_->clear_entity_focus();
    open_questions_panel_->set_search_query({});
  }
  if (docs_health_panel_) {
    docs_health_panel_->set_include_archive(false);
    docs_health_panel_->clear_entity_filter();
    docs_health_panel_->set_search_query({});
  }
  sort_gaps_by_missing_ = false;
  if (gaps_sort_missing_btn_) {
    gaps_sort_missing_btn_->blockSignals(true);
    gaps_sort_missing_btn_->setChecked(false);
    gaps_sort_missing_btn_->blockSignals(false);
  }
  if (retired_names_panel_) {
    retired_names_panel_->set_search_query({});
  }
  if (gaps_splitter_) gaps_splitter_->setSizes({120, 220, 200, 210});
  sync_map_change_highlights();
  refresh_directory();
  refresh_open_gaps();
  refresh_inspector(false);
  emit safe_share_changed(false);
  emit animations_enabled_changed(true);
}

// ===========================================================================
// Saved Views (#295): LayoutStore persistence, restore, deep links & notices
// ===========================================================================

namespace {
constexpr const char* kSavedViewsSettingsKey = "atlas/saved_views/json";
}  // namespace

void AtlasWidget::load_saved_views_from_store() {
  auto settings = rp::dashboard::common::LayoutStore::make_settings();
  const QString raw = settings->value(QString::fromLatin1(kSavedViewsSettingsKey)).toString();
  std::vector<SavedAtlasView> parsed;
  if (deserialize_saved_views_json(raw.toStdString(), parsed)) {
    saved_views_ = std::move(parsed);
  }
}

void AtlasWidget::persist_saved_views_to_store() {
  auto settings = rp::dashboard::common::LayoutStore::make_settings();
  const std::string json = serialize_saved_views_json(saved_views_);
  settings->setValue(QString::fromLatin1(kSavedViewsSettingsKey), QString::fromStdString(json));
  settings->sync();
}

void AtlasWidget::reload_saved_views() {
  load_saved_views_from_store();
  rebuild_saved_views_menu();
}

void AtlasWidget::clear_saved_views() {
  saved_views_.clear();
  active_saved_view_name_.clear();
  auto settings = rp::dashboard::common::LayoutStore::make_settings();
  settings->remove(QString::fromLatin1(kSavedViewsSettingsKey));
  settings->sync();
  rebuild_saved_views_menu();
  emit saved_views_changed();
}

void AtlasWidget::rebuild_saved_views_menu() {
  if (!views_menu_) return;
  views_menu_->clear();

  if (views_btn_) {
    views_btn_->setText(saved_views_.empty()
                            ? QStringLiteral("Views ▾")
                            : QStringLiteral("Views (%1) ▾").arg(saved_views_.size()));
  }

  if (saved_views_.empty()) {
    QAction* empty_act = views_menu_->addAction(QStringLiteral("(No saved views yet)"));
    empty_act->setEnabled(false);
  } else {
    for (const auto& v : saved_views_) {
      const QString qname = QString::fromStdString(v.name);
      const QString summary = QString::fromStdString(format_saved_view_summary(v));
      QAction* act = views_menu_->addAction(QStringLiteral("%1  —  %2").arg(qname, summary));
      act->setCheckable(true);
      act->setChecked(!active_saved_view_name_.isEmpty() &&
                      active_saved_view_name_.compare(qname, Qt::CaseInsensitive) == 0);
      connect(act, &QAction::triggered, this, [this, qname]() { open_saved_view(qname); });
    }
  }

  views_menu_->addSeparator();
  QAction* save_act = views_menu_->addAction(QStringLiteral("Save Current View…"));
  connect(save_act, &QAction::triggered, this, [this]() { open_saved_views_dialog(true); });
  QAction* manage_act = views_menu_->addAction(QStringLiteral("Manage Saved Views…"));
  connect(manage_act, &QAction::triggered, this, [this]() { open_saved_views_dialog(false); });
}

SavedAtlasView AtlasWidget::capture_current_view(const QString& name) const {
  SavedAtlasView v;
  v.name = name.trimmed().toStdString();
  v.mode = view_mode_;
  v.undecided_only = undecided_only_;
  v.show_mechanics = show_mechanics_;
  v.safe_share = safe_share_;

  if (map_widget_) {
    const auto& mv = map_widget_->view_state();
    v.zoom = mv.zoom;
    v.pan_x = mv.pan_x;
    v.pan_y = mv.pan_y;

    const int pw = map_widget_->model().plate.width > 0 ? map_widget_->model().plate.width : 1672;
    const int ph = map_widget_->model().plate.height > 0 ? map_widget_->model().plate.height : 941;
    if (map_widget_->width() > 0 && map_widget_->height() > 0 && mv.zoom > 0.0) {
      const auto c = rp::dashboard::atlas::screen_to_uv(
          mv, static_cast<double>(map_widget_->width()) * 0.5,
          static_cast<double>(map_widget_->height()) * 0.5, pw, ph);
      v.has_center_uv = true;
      v.center_u = std::clamp(c.x, 0.0, 1.0);
      v.center_v = std::clamp(c.y, 0.0, 1.0);
    }

    v.region_art_enabled = map_widget_->region_art_enabled();
    v.region_art_opacity = map_widget_->region_art_opacity();
    v.buildings_enabled = map_widget_->buildings_enabled();
    v.pin_portraits_enabled = map_widget_->pin_portraits_enabled();
    v.pin_medallions_enabled = map_widget_->pin_medallions_enabled();
  }

  if (selection_kind_ == SelectionKind::Character && !selected_id_.isEmpty()) {
    v.selected_who_id = selected_id_.toStdString();
  } else if (selection_kind_ == SelectionKind::Region && !selected_id_.isEmpty()) {
    v.selected_pin_id = selected_id_.toStdString();
    if (map_widget_ && !map_widget_->selected_building_id().isEmpty() &&
        map_widget_->selected_building_region_id() == selected_id_) {
      v.selected_building_region_id = map_widget_->selected_building_region_id().toStdString();
      v.selected_building_id = map_widget_->selected_building_id().toStdString();
    }
  } else if (map_widget_) {
    if (!map_widget_->selected_building_id().isEmpty()) {
      v.selected_building_region_id = map_widget_->selected_building_region_id().toStdString();
      v.selected_building_id = map_widget_->selected_building_id().toStdString();
    }
    if (!map_widget_->selected_pin().isEmpty()) {
      v.selected_pin_id = map_widget_->selected_pin().toStdString();
    }
  }
  return v;
}

bool AtlasWidget::save_current_view(const QString& name, QString* error_out) {
  load_saved_views_from_store();
  SavedAtlasView snap = capture_current_view(name);
  std::string err;
  if (!upsert_saved_view(saved_views_, std::move(snap), &err)) {
    if (error_out) *error_out = QString::fromStdString(err);
    return false;
  }
  active_saved_view_name_ = name.trimmed();
  persist_saved_views_to_store();
  rebuild_saved_views_menu();
  if (status_cb_) {
    status_cb_("Saved Atlas view: " + active_saved_view_name_.toStdString());
  }
  emit saved_views_changed();
  return true;
}

bool AtlasWidget::open_saved_view(const QString& name, QString* notice_out) {
  load_saved_views_from_store();
  const SavedAtlasView* found = find_saved_view(saved_views_, name.toStdString());
  if (!found) {
    const QString msg = QStringLiteral("Saved view '%1' was not found.").arg(name.trimmed());
    show_saved_view_notice(msg);
    if (notice_out) *notice_out = msg;
    emit saved_view_opened(name.trimmed(), msg);
    return false;
  }

  const SavedAtlasView view = *found;
  active_saved_view_name_ = QString::fromStdString(view.name);

  // Restore view mode, Safe Share, and global filters first.
  set_view_mode(view.mode);
  set_safe_share(view.safe_share);
  set_undecided_only(view.undecided_only);
  set_show_mechanics(view.show_mechanics);

  // Restore map layer toggles & exact camera position.
  if (map_widget_) {
    map_widget_->set_region_art_enabled(view.region_art_enabled);
    map_widget_->set_region_art_opacity(view.region_art_opacity);
    map_widget_->set_buildings_enabled(view.buildings_enabled);
    map_widget_->set_pin_portraits_enabled(view.pin_portraits_enabled);
    map_widget_->set_pin_medallions_enabled(view.pin_medallions_enabled);

    const int pw = map_widget_->model().plate.width > 0 ? map_widget_->model().plate.width : 1672;
    const int ph = map_widget_->model().plate.height > 0 ? map_widget_->model().plate.height : 941;
    rp::dashboard::atlas::MapView target{view.zoom, view.pan_x, view.pan_y};
    if (view.has_center_uv && map_widget_->width() > 0 && map_widget_->height() > 0) {
      target = rp::dashboard::atlas::focus_uv(static_cast<double>(map_widget_->width()),
                                              static_cast<double>(map_widget_->height()), pw, ph,
                                              view.center_u, view.center_v, view.zoom);
    }
    map_widget_->set_view_state(target);
  }

  // Restore selection gracefully: if a pin, building, or character no longer exists in the
  // live lore index, the view still opens cleanly and reports a clear notice (#295).
  QStringList notices;
  if (!view.selected_who_id.empty()) {
    if (map_widget_) map_widget_->set_selected_building({}, {});
    if (!select_character(QString::fromStdString(view.selected_who_id), /*focus_map=*/false)) {
      notices << QStringLiteral("Character '%1' no longer exists")
                     .arg(QString::fromStdString(view.selected_who_id));
    }
  } else if (!view.selected_building_id.empty()) {
    const QString rid = QString::fromStdString(view.selected_building_region_id);
    const QString bid = QString::fromStdString(view.selected_building_id);
    const bool bldg_exists =
        map_widget_ &&
        map_widget_->model().find_building(view.selected_building_region_id,
                                           view.selected_building_id) != nullptr;
    if (bldg_exists) {
      if (!rid.isEmpty()) select_pin(rid, /*focus_map=*/false);
      map_widget_->set_selected_building(rid, bid);
    } else {
      if (map_widget_) map_widget_->set_selected_building({}, {});
      if (!rid.isEmpty() && find_region(index_, view.selected_building_region_id)) {
        select_pin(rid, /*focus_map=*/false);
      } else if (!rid.isEmpty() && !view.selected_pin_id.empty() &&
                 !find_region(index_, view.selected_pin_id)) {
        notices << QStringLiteral("Pin '%1' no longer exists")
                       .arg(QString::fromStdString(view.selected_pin_id));
      }
      notices << QStringLiteral("Building '%1/%2' no longer exists").arg(rid, bid);
    }
  } else if (!view.selected_pin_id.empty()) {
    if (map_widget_) map_widget_->set_selected_building({}, {});
    if (!select_pin(QString::fromStdString(view.selected_pin_id), /*focus_map=*/false)) {
      notices << QStringLiteral("Pin '%1' no longer exists")
                     .arg(QString::fromStdString(view.selected_pin_id));
    }
  } else if (map_widget_) {
    map_widget_->set_selected_building({}, {});
  }

  QString combined_notice;
  if (!notices.isEmpty()) {
    combined_notice = QStringLiteral("Opened view '%1' with notice: %2.")
                          .arg(active_saved_view_name_, notices.join(QStringLiteral("; ")));
    show_saved_view_notice(combined_notice);
  } else {
    dismiss_saved_view_notice();
    if (status_cb_) {
      status_cb_("Opened Atlas view: " + active_saved_view_name_.toStdString());
    }
  }

  rebuild_saved_views_menu();
  if (notice_out) *notice_out = combined_notice;
  emit saved_view_opened(active_saved_view_name_, combined_notice);
  return true;
}

bool AtlasWidget::rename_saved_view(const QString& old_name, const QString& new_name,
                                    QString* error_out) {
  load_saved_views_from_store();
  std::string err;
  if (!rename_saved_view_in_list(saved_views_, old_name.toStdString(), new_name.toStdString(),
                                 &err)) {
    if (error_out) *error_out = QString::fromStdString(err);
    return false;
  }
  if (active_saved_view_name_.compare(old_name.trimmed(), Qt::CaseInsensitive) == 0) {
    active_saved_view_name_ = new_name.trimmed();
  }
  persist_saved_views_to_store();
  rebuild_saved_views_menu();
  emit saved_views_changed();
  return true;
}

bool AtlasWidget::delete_saved_view(const QString& name) {
  load_saved_views_from_store();
  if (!delete_saved_view_from_list(saved_views_, name.toStdString())) return false;
  if (active_saved_view_name_.compare(name.trimmed(), Qt::CaseInsensitive) == 0) {
    active_saved_view_name_.clear();
  }
  persist_saved_views_to_store();
  rebuild_saved_views_menu();
  emit saved_views_changed();
  return true;
}

QString AtlasWidget::saved_view_deep_link(const QString& name) const {
  return QString::fromStdString(format_atlas_saved_view_uri(name.toStdString()));
}

void AtlasWidget::show_saved_view_notice(const QString& notice) {
  last_saved_view_notice_ = notice;
  if (saved_view_notice_label_) saved_view_notice_label_->setText(notice);
  if (saved_view_notice_bar_) saved_view_notice_bar_->setVisible(!notice.isEmpty());
  if (status_cb_ && !notice.isEmpty()) status_cb_(notice.toStdString());
}

void AtlasWidget::dismiss_saved_view_notice() {
  last_saved_view_notice_.clear();
  if (saved_view_notice_bar_) saved_view_notice_bar_->hide();
}

bool AtlasWidget::saved_view_notice_visible() const {
  return saved_view_notice_bar_ && !saved_view_notice_bar_->isHidden();
}

void AtlasWidget::open_saved_views_dialog(bool focus_save_input) {
  load_saved_views_from_store();
  AtlasSavedViewsDialog dlg(
      [this]() { return saved_views_; },
      [this](const QString& name, QString* err) { return save_current_view(name, err); },
      [this](const QString& name, QString* notice) { return open_saved_view(name, notice); },
      [this](const QString& old_n, const QString& new_n, QString* err) {
        return rename_saved_view(old_n, new_n, err);
      },
      [this](const QString& name) { return delete_saved_view(name); }, active_saved_view_name_,
      this);
  if (focus_save_input) dlg.focus_save_input();
  dlg.exec();
}

void AtlasWidget::clear_layout(QVBoxLayout* layout) {
  if (!layout) return;
  while (QLayoutItem* item = layout->takeAt(0)) {
    if (QWidget* w = item->widget()) {
      w->hide();
      w->setParent(nullptr);
      w->deleteLater();
    }
    delete item;
  }
}

QString AtlasWidget::portrait_cache_key(const std::string& char_id,
                                        const QString& size_token) const {
  return QStringLiteral("%1|%2|safe=%3")
      .arg(QString::fromStdString(char_id), size_token, safe_share_ ? "1" : "0");
}

void AtlasWidget::bind_character_avatar(AtlasAvatarWidget* avatar, const AtlasCharacter& ch,
                                        const QString& size_token) {
  if (!avatar) return;
  const PortraitVisualState st = portrait_visual_state(ch.portrait, safe_share_);
  const QString initials = QString::fromStdString(character_initials(ch.name));
  const QString tier_badge = QString::fromStdString(portrait_tier_badge(ch.portrait, safe_share_));
  const QColor rim = confidence_rim_color(ch.confidence);
  const bool dashed = is_dashed_confidence(ch.confidence);

  if (st == PortraitVisualState::Missing) {
    avatar->set_character_visual(initials, st, tier_badge, rim, dashed);
    return;
  }

  const QString key = portrait_cache_key(ch.id, size_token);
  if (portrait_cache_.contains(key)) {
    avatar->set_character_visual(initials, st, tier_badge, rim, dashed, portrait_cache_.value(key));
    return;
  }

  // Offline / no-ApiClient fallback: never leak >T0 or unknown-tier pixels when Safe Share is ON!
  if (!api_) {
    QImage local_img;
    if (st != PortraitVisualState::SafeMasked && !ch.portrait.path.empty()) {
      const auto resolved = resolve_source_path(repo_root_, ch.portrait.path);
      if (resolved.ok && resolved.exists) {
        local_img.load(QString::fromStdString(resolved.absolute_path.string()));
        if (!local_img.isNull()) portrait_cache_.insert(key, local_img);
      }
    }
    avatar->set_character_visual(initials, st, tier_badge, rim, dashed, local_img);
    return;
  }

  // Live control server path: paint immediate confidence frame, then fetch bytes from U1 route.
  avatar->set_character_visual(initials, st, tier_badge, rim, dashed);
  fetch_portrait_async(ch, size_token, QPointer<AtlasAvatarWidget>(avatar));
}

void AtlasWidget::fetch_portrait_async(const AtlasCharacter& ch, const QString& size_token,
                                       QPointer<AtlasAvatarWidget> target) {
  if (!api_ || !target) return;
  const uint64_t gen = portrait_generation_;
  const QString key = portrait_cache_key(ch.id, size_token);
  const QString route =
      QString::fromStdString(portrait_request_path(ch, size_token.toStdString(), safe_share_));
  if (route.isEmpty()) return;

  api_->get_bytes(route, [this, gen, key, target](const rp::dashboard::ApiResponse& resp) {
    if (gen != portrait_generation_) return;
    if (!resp.ok || resp.status >= 400 || resp.raw_body.isEmpty()) return;
    QImage decoded;
    if (!decoded.loadFromData(resp.raw_body)) return;
    portrait_cache_.insert(key, decoded);
    if (target) target->set_image(decoded);
  });
}

void AtlasWidget::bind_region_medallion(AtlasAvatarWidget* avatar, const AtlasRegion& r) {
  if (!avatar) return;
  const bool inferred = (r.placement_confidence == "inferred");
  const bool drafted = (r.coord_confidence == "drafted");
  const QColor rim = confidence_rim_color(r.placement_confidence);
  const bool dashed = is_dashed_confidence(r.placement_confidence);

  QImage med;
  const std::string rel = picked_pin_medallion_rel_path(r.id);
  if (!rel.empty()) {
    const auto resolved = resolve_source_path(repo_root_, rel);
    if (resolved.ok && resolved.exists) {
      med.load(QString::fromStdString(resolved.absolute_path.string()));
    }
  }
  avatar->set_region_visual(QString::fromStdString(character_initials(r.title)), rim, dashed,
                            drafted && !inferred, inferred, med);
}

void AtlasWidget::trigger_inspector_crossfade() {
  if (!inspector_opacity_ || !crossfade_anim_) return;
  const int dur = effective_anim_duration_ms(kAnimInspectorCrossfadeMs, animations_enabled_);
  last_crossfade_duration_ms_ = dur;
  crossfade_anim_->stop();
  if (dur <= 0 || !isVisible()) {
    inspector_opacity_->setOpacity(1.0);
    return;
  }
  crossfade_anim_->setDuration(dur);
  crossfade_anim_->setStartValue(0.35);
  crossfade_anim_->setEndValue(1.0);
  crossfade_anim_->start();
}

SourceRef AtlasWidget::primary_source_for_selection() const {
  if (selection_kind_ == SelectionKind::Region) {
    if (const auto* r = find_region(index_, selected_id_.toStdString())) {
      return r->source;
    }
  } else if (selection_kind_ == SelectionKind::Building) {
    const auto fb =
        find_building(index_, selected_id_.toStdString(), selected_building_region_id_.toStdString());
    if (fb.building) return fb.building->source;
  } else if (selection_kind_ == SelectionKind::Character) {
    if (const auto* ch = find_character(index_, selected_id_.toStdString())) {
      if (!ch->lore.file.empty()) return ch->lore;
      if (!ch->brief.file.empty()) return ch->brief;
      if (!ch->squad_source.file.empty()) return ch->squad_source;
      if (!ch->lore.empty()) return ch->lore;
      if (!ch->brief.empty()) return ch->brief;
    }
  } else if (selection_kind_ == SelectionKind::Faction) {
    if (const auto* fac = find_faction(index_, selected_id_.toStdString())) {
      return fac->source;
    }
  }
  return {};
}

bool AtlasWidget::open_selected_source(bool show_dialog) {
  SourceRef ref = primary_source_for_selection();
  if (ref.file.empty() && selection_kind_ == SelectionKind::Region) {
    if (const auto* r = find_region(index_, selected_id_.toStdString())) {
      for (const auto& cl : r->characters) {
        if (!cl.source.file.empty()) {
          ref = cl.source;
          break;
        }
      }
      if (ref.file.empty()) {
        ref.file = "game/data/world_map/world_map.json";
        ref.quote = r->id;
      }
    }
  } else if (ref.file.empty() && selection_kind_ == SelectionKind::Building) {
    ref.file = "game/data/world_map/world_map.json";
    ref.quote = selected_id_.toStdString();
  }

  const auto resolved = resolve_source_path(repo_root_, ref.file);
  if (!resolved.ok || !resolved.exists) {
    if (status_cb_) status_cb_(resolved.reason);
    return false;
  }

  const int line = locate_source_line(resolved.absolute_path, ref);
  last_opened_source_file_ = QString::fromStdString(ref.file);
  last_opened_source_line_ = line;
  emit source_open_requested(last_opened_source_file_, QString::fromStdString(ref.anchor), line);

  if (show_dialog) {
    show_source_preview_dialog(resolved.absolute_path, ref, line);
  }
  return true;
}

bool AtlasWidget::open_source_location(const QString& file_rel, const QString& anchor, int line,
                                       bool show_dialog) {
  SourceRef ref;
  ref.file = file_rel.toStdString();
  ref.anchor = anchor.toStdString();
  ref.line = line;

  const auto resolved = resolve_source_path(repo_root_, ref.file);
  if (!resolved.ok || !resolved.exists) {
    if (status_cb_) status_cb_(resolved.reason);
    return false;
  }

  const int resolved_line = (line > 0) ? line : locate_source_line(resolved.absolute_path, ref);
  last_opened_source_file_ = QString::fromStdString(ref.file);
  last_opened_source_line_ = resolved_line;
  emit source_open_requested(last_opened_source_file_, anchor, resolved_line);

  if (show_dialog) {
    show_source_preview_dialog(resolved.absolute_path, ref, resolved_line);
  }
  return true;
}

void AtlasWidget::show_source_preview_dialog(const std::filesystem::path& abs_path,
                                             const SourceRef& ref, int line) {
  if (active_source_dialog_) {
    active_source_dialog_->close();
    active_source_dialog_->deleteLater();
    active_source_dialog_ = nullptr;
  }

  auto* dlg = new QDialog(this);
  dlg->setAttribute(Qt::WA_DeleteOnClose);
  dlg->setWindowTitle(
      QStringLiteral("Source (Read-Only): %1:%2").arg(QString::fromStdString(ref.file)).arg(line));
  dlg->resize(760, 520);

  auto* lay = new QVBoxLayout(dlg);
  auto* hdr = new QLabel(
      QStringLiteral("%1  (line %2%3)")
          .arg(QString::fromStdString(ref.file))
          .arg(line)
          .arg(ref.anchor.empty() ? QString()
                                  : QStringLiteral(" · ") + QString::fromStdString(ref.anchor)),
      dlg);
  hdr->setWordWrap(true);
  QFont hf = hdr->font();
  hf.setBold(true);
  hdr->setFont(hf);
  lay->addWidget(hdr);

  auto* viewer = new QPlainTextEdit(dlg);
  viewer->setReadOnly(true);
  viewer->setFont(QFontDatabase::systemFont(QFontDatabase::FixedFont));
  QFile f(QString::fromStdString(abs_path.string()));
  if (f.open(QIODevice::ReadOnly | QIODevice::Text)) {
    QTextStream ts(&f);
    viewer->setPlainText(ts.readAll());
  }
  if (line > 0) {
    const QTextBlock blk = viewer->document()->findBlockByLineNumber(line - 1);
    if (blk.isValid()) {
      QTextCursor cur(blk);
      viewer->setTextCursor(cur);
      viewer->centerCursor();
      QList<QTextEdit::ExtraSelection> extras;
      QTextEdit::ExtraSelection sel;
      sel.format.setBackground(QColor("#3d2b18"));
      sel.format.setProperty(QTextFormat::FullWidthSelection, true);
      sel.cursor = cur;
      extras.push_back(sel);
      viewer->setExtraSelections(extras);
    }
  }
  lay->addWidget(viewer, 1);

  auto* btn_row = new QHBoxLayout();
  auto* ext_btn = new QPushButton(QStringLiteral("Open in external editor"), dlg);
  connect(ext_btn, &QPushButton::clicked, dlg, [abs_path]() {
    QDesktopServices::openUrl(QUrl::fromLocalFile(QString::fromStdString(abs_path.string())));
  });
  auto* close_btn = new QPushButton(QStringLiteral("Close"), dlg);
  connect(close_btn, &QPushButton::clicked, dlg, &QDialog::accept);
  btn_row->addWidget(ext_btn);
  btn_row->addStretch(1);
  btn_row->addWidget(close_btn);
  lay->addLayout(btn_row);

  active_source_dialog_ = dlg;
  connect(dlg, &QObject::destroyed, this, [this, dlg]() {
    if (active_source_dialog_ == dlg) active_source_dialog_ = nullptr;
  });
  dlg->show();
}

AtlasCommitDiffDialog* AtlasWidget::open_commit_diff_preview(const QString& full_sha,
                                                             const QString& date_iso,
                                                             const QString& author,
                                                             const QString& subject,
                                                             bool trigger_fetch) {
  if (!active_commit_diff_dialog_) {
    auto* dlg = new AtlasCommitDiffDialog(this);
    dlg->setAttribute(Qt::WA_DeleteOnClose, true);
    dlg->set_api_client(api_);
    connect(dlg, &AtlasCommitDiffDialog::open_source_requested, this,
            [this](const QString& file_rel, int new_line) {
              open_source_location(file_rel, QString(), new_line, true);
            });
    connect(dlg, &AtlasCommitDiffDialog::commit_hash_copied, this,
            [this](const QString& sha) {
              last_copied_commit_sha_ = sha;
              emit commit_hash_copied(sha);
              if (status_cb_) status_cb_("Copied commit SHA: " + sha.toStdString());
            });
    connect(dlg, &QObject::destroyed, this, [this, dlg]() {
      if (active_commit_diff_dialog_ == dlg) active_commit_diff_dialog_ = nullptr;
    });
    active_commit_diff_dialog_ = dlg;
  } else {
    active_commit_diff_dialog_->set_api_client(api_);
  }
  active_commit_diff_dialog_->load_commit(full_sha, date_iso, author, subject, trigger_fetch);
  active_commit_diff_dialog_->show();
  active_commit_diff_dialog_->raise();
  return active_commit_diff_dialog_;
}

void AtlasWidget::sync_map_change_highlights() {
  if (!map_widget_) return;
  rp::dashboard::atlas::MapChangeHighlights hl;
  if (changes_panel_) {
    const std::string& filtered = changes_panel_->filtered_feed_json();
    const std::string sel_sha = changes_panel_->selected_commit_sha().toStdString();
    const std::string since_lbl = changes_panel_->active_highlight_label().toStdString();
    if (!filtered.empty()) {
      rp::dashboard::atlas::parse_and_map_changes_json(
          filtered, map_widget_->model(), hl, sel_sha, {}, since_lbl);
    } else {
      hl.since_label = since_lbl;
    }
  }
  map_widget_->set_change_highlights(std::move(hl));
}

void AtlasWidget::sync_changes_panel_selection() {
  auto push = [this](const QString& kind, const QString& id, const QString& label) {
    if (changes_panel_) changes_panel_->set_current_selection(kind, id, label);
    if (decisions_panel_) decisions_panel_->set_current_selection(kind, id, label);
  };
  if (selection_kind_ == SelectionKind::None || selected_id_.isEmpty()) {
    push({}, {}, {});
    return;
  }
  const std::string sid = selected_id_.toStdString();
  if (selection_kind_ == SelectionKind::Character) {
    const auto* ch = find_character(index_, sid);
    push(QStringLiteral("character"), selected_id_,
         ch ? QString::fromStdString(ch->name) : selected_id_);
  } else if (selection_kind_ == SelectionKind::Region) {
    const auto* r = find_region(index_, sid);
    push(QStringLiteral("region"), selected_id_,
         r ? QString::fromStdString(r->title) : selected_id_);
  } else if (selection_kind_ == SelectionKind::Building) {
    const auto fb = find_building(index_, sid, selected_building_region_id_.toStdString());
    push(QStringLiteral("building"), selected_id_,
         fb.building ? QString::fromStdString(fb.building->title) : selected_id_);
  } else if (selection_kind_ == SelectionKind::Faction) {
    const auto* f = find_faction(index_, sid);
    push(QStringLiteral("faction"), selected_id_,
         f ? QString::fromStdString(f->name) : selected_id_);
  } else {
    push({}, {}, {});
  }
}

void AtlasWidget::copy_commit_sha(const QString& full_sha) {
  if (full_sha.isEmpty()) return;
  last_copied_commit_sha_ = full_sha;
  if (auto* cb = QApplication::clipboard()) {
    cb->setText(full_sha);
  }
  emit commit_hash_copied(full_sha);
  if (status_cb_) status_cb_("Copied commit SHA: " + full_sha.toStdString());
}

void AtlasWidget::refresh_last_changed_row() {
  if (!last_changed_frame_ || !last_changed_label_ || !last_changed_sha_btn_ ||
      !last_changed_retry_btn_) {
    return;
  }
  last_changed_full_sha_.clear();
  last_changed_sha_btn_->hide();
  last_changed_retry_btn_->hide();

  if (selection_kind_ == SelectionKind::None || selected_id_.isEmpty()) {
    last_changed_frame_->hide();
    return;
  }
  last_changed_frame_->show();

  if (entity_changes_loading_ && !entity_changes_loaded_) {
    last_changed_label_->setText(QStringLiteral("Loading commit history from /lore/changes…"));
    return;
  }
  if (!entity_changes_error_.isEmpty() && !entity_changes_loaded_) {
    last_changed_label_->setText(entity_changes_error_);
    last_changed_retry_btn_->show();
    return;
  }

  std::string kind_hint;
  switch (selection_kind_) {
    case SelectionKind::Region:
      kind_hint = "region";
      break;
    case SelectionKind::Building:
      kind_hint = "building";
      break;
    case SelectionKind::Character:
      kind_hint = "character";
      break;
    case SelectionKind::Faction:
      kind_hint = "faction";
      break;
    case SelectionKind::None:
      break;
  }

  const auto* entry = entity_changes_.find_entity(selected_id_.toStdString(), kind_hint);
  if (!entry || !entry->last_commit.has_value()) {
    last_changed_label_->setText(
        entity_changes_loaded_ ? QStringLiteral("? (no git commit recorded for this source)")
                               : QStringLiteral("?"));
    return;
  }

  const auto& commit = *entry->last_commit;
  last_changed_full_sha_ = QString::fromStdString(commit.sha);
  last_changed_sha_btn_->setText(QString::fromStdString(format_short_sha(commit.sha)));
  last_changed_sha_btn_->setToolTip(
      QStringLiteral("Click to copy full commit SHA: %1").arg(last_changed_full_sha_));
  last_changed_sha_btn_->show();
  last_changed_label_->setText(QString::fromStdString(format_last_changed_summary(commit)));
}

void AtlasWidget::refresh_mentions_section() {
  if (!mentions_section_) return;
  if (selection_kind_ == SelectionKind::None || selected_id_.isEmpty()) {
    mentions_section_->clear_selection();
    mentions_section_->hide();
    sync_docs_health_entity_filter();
    return;
  }
  mentions_section_->show();

  if (concordance_loading_ && !concordance_loaded_) {
    mentions_section_->set_loading();
    sync_docs_health_entity_filter();
    return;
  }
  if (!concordance_error_.isEmpty() && !concordance_loaded_) {
    mentions_section_->set_error(concordance_error_);
    sync_docs_health_entity_filter();
    return;
  }
  if (!concordance_loaded_) {
    ConcordanceEntityMentions empty;
    empty.entity_id = selected_id_.toStdString();
    mentions_section_->set_mentions(empty);
    sync_docs_health_entity_filter();
    return;
  }

  std::string group_hint;
  switch (selection_kind_) {
    case SelectionKind::Region:
      group_hint = "regions";
      break;
    case SelectionKind::Building:
      group_hint = "buildings";
      break;
    case SelectionKind::Character:
      group_hint = "characters";
      break;
    case SelectionKind::Faction:
      group_hint = "factions";
      break;
    case SelectionKind::None:
      break;
  }
  mentions_section_->set_mentions(
      collect_entity_mentions(concordance_, selected_id_.toStdString(), group_hint));
  sync_docs_health_entity_filter();
}

void AtlasWidget::refresh_retired_names_panel() {
  if (!retired_names_panel_) return;
  if (concordance_loading_ && !concordance_loaded_) {
    retired_names_panel_->set_loading();
    return;
  }
  if (!concordance_error_.isEmpty() && !concordance_loaded_) {
    retired_names_panel_->set_error(concordance_error_);
    return;
  }
  const LoreConcordance* conc_ptr = concordance_loaded_ ? &concordance_ : nullptr;
  retired_names_panel_->set_summary(build_retired_names_summary(index_, conc_ptr));
  retired_names_panel_->set_search_query(search_query());
}

void AtlasWidget::sync_docs_health_entity_filter() {
  if (!docs_health_panel_) return;
  if (selection_kind_ == SelectionKind::None || selected_id_.isEmpty() || !concordance_loaded_) {
    docs_health_panel_->clear_entity_filter();
    return;
  }

  std::string group_hint;
  QString display_label = selected_id_;
  switch (selection_kind_) {
    case SelectionKind::Region:
      group_hint = "regions";
      if (const auto* r = find_region(index_, selected_id_.toStdString())) {
        display_label = QString::fromStdString(r->title);
      }
      break;
    case SelectionKind::Building:
      group_hint = "buildings";
      if (const auto fb = find_building(index_, selected_id_.toStdString(),
                                        selected_building_region_id_.toStdString());
          fb.building) {
        display_label = QString::fromStdString(fb.building->title);
      }
      break;
    case SelectionKind::Character:
      group_hint = "characters";
      if (const auto* ch = find_character(index_, selected_id_.toStdString())) {
        display_label = QString::fromStdString(ch->name);
      }
      break;
    case SelectionKind::Faction:
      group_hint = "factions";
      if (const auto* fac = find_faction(index_, selected_id_.toStdString())) {
        display_label = QString::fromStdString(fac->name);
      }
      break;
    case SelectionKind::None:
      break;
  }

  const auto files =
      mentioned_files_for_entity(concordance_, selected_id_.toStdString(), group_hint);
  docs_health_panel_->set_entity_filter(selected_id_, display_label, files);
}

void AtlasWidget::refresh_inspector(bool animate_crossfade) {
  sync_changes_panel_selection();
  clear_layout(links_layout_);
  clear_layout(edges_layout_);
  clear_layout(buildings_list_layout_);
  if (show_in_cast_btn_) show_in_cast_btn_->hide();

  const bool can_enter_street_view =
      (selection_kind_ == SelectionKind::Region && !selected_id_.isEmpty() &&
       find_region(index_, selected_id_.toStdString()) != nullptr);
  if (enter_street_view_btn_) {
    enter_street_view_btn_->setVisible(can_enter_street_view);
#ifdef RP_ATLAS_HAS_SCENE_VIEW
    enter_street_view_btn_->setEnabled(can_enter_street_view);
#else
    enter_street_view_btn_->setEnabled(false);
#endif
  }
  if (tools_street_view_act_) {
#ifdef RP_ATLAS_HAS_SCENE_VIEW
    tools_street_view_act_->setEnabled(can_enter_street_view);
#else
    tools_street_view_act_->setEnabled(false);
#endif
  }

  if (selection_kind_ == SelectionKind::None || selected_id_.isEmpty()) {
    hero_avatar_->hide();
    title_label_->setText(QStringLiteral("Select a pin or character"));
    kind_chip_->hide();
    primary_conf_chip_->hide();
    secondary_conf_chip_->hide();
    deeplink_btn_->hide();
    if (inspector_open_questions_btn_) inspector_open_questions_btn_->hide();
    description_label_->setText(QStringLiteral(
        "Click any pin on the map, browse Directory / Open Gaps, or press Ctrl+K to jump to a pin or character."));
    buildings_group_->hide();
    links_group_->hide();
    edges_group_->hide();
    mechanics_group_->hide();
    source_group_->hide();
    open_review_btn_->hide();
    if (export_char_sheet_btn_) export_char_sheet_btn_->hide();
    refresh_completeness_card();
    refresh_mentions_section();
    return;
  }

  deeplink_btn_->setText(active_deep_link());
  deeplink_btn_->show();
  refresh_inspector_open_questions_row();
  refresh_completeness_card();

  if (selection_kind_ == SelectionKind::Region) {
    const auto* r = find_region(index_, selected_id_.toStdString());
    if (!r) return;
    bind_region_medallion(hero_avatar_, *r);
    hero_avatar_->show();

    title_label_->setText(QString::fromStdString(r->title));
    kind_chip_->setText(QStringLiteral("Region"));
    kind_chip_->setStyleSheet(chip_style("#262038", "#d2c4ff", "#6e5aa8"));
    kind_chip_->show();

    primary_conf_chip_->setText(
        QStringLiteral("Placement: %1")
            .arg(QString::fromStdString(display_confidence(r->placement_confidence))));
    primary_conf_chip_->setStyleSheet(confidence_chip_style(r->placement_confidence));
    primary_conf_chip_->show();

    secondary_conf_chip_->setText(
        QStringLiteral("Coords: %1")
            .arg(QString::fromStdString(display_coord_confidence(r->coord_confidence))));
    secondary_conf_chip_->setStyleSheet(confidence_chip_style(r->coord_confidence));
    secondary_conf_chip_->show();

    description_label_->setText(
        r->description.empty()
            ? QStringLiteral("? (no description recorded in lore docs)")
            : QString::fromStdString(clean_lore_prose_for_display(r->description)));

    // Populate clickable building pills for this region so each building's inspector &
    // "Last changed" provenance is directly reachable alongside Inspect 3D.
    if (!r->buildings.empty() && buildings_list_layout_) {
      for (const auto& b : r->buildings) {
        const QString bkind = b.kind.empty() ? QStringLiteral("?") : QString::fromStdString(b.kind);
        auto* bbtn = new QPushButton(
            QStringLiteral("%1  [%2]").arg(QString::fromStdString(b.title), bkind),
            buildings_group_);
        bbtn->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
        bbtn->setCursor(Qt::PointingHandCursor);
        bbtn->setStyleSheet(
            "QPushButton { text-align: left; padding: 5px 9px; background: #1c272b; "
            "color: #d8f1f7; border: 1px solid #3f6d78; border-radius: 6px; font-size: 11px; }"
            "QPushButton:hover { background: #263940; border-color: #e5b254; }");
        const QString rid_q = QString::fromStdString(r->id);
        const QString bid_q = QString::fromStdString(b.id);
        connect(bbtn, &QPushButton::clicked, this,
                [this, rid_q, bid_q]() { select_building(rid_q, bid_q, false); });
        buildings_list_layout_->addWidget(bbtn);
      }
    }
    buildings_group_->show();
    open_review_btn_->hide();
    if (export_char_sheet_btn_) export_char_sheet_btn_->hide();

    // Linked characters with 36 px circular portraits & wrapped layout (no truncation!).
    links_group_->setTitle(QStringLiteral("Linked Characters (%1)").arg(r->characters.size()));
    if (r->characters.empty()) {
      links_layout_->addWidget(new QLabel(QStringLiteral("No linked characters recorded."), links_group_));
    } else {
      for (const auto& cl : r->characters) {
        const auto* ch = find_character(index_, cl.character_id);
        const QString cname =
            ch ? QString::fromStdString(ch->name) : QString::fromStdString(cl.character_id);
        const QString role = QString::fromStdString(display_role(cl.role));
        const QString conf = QString::fromStdString(display_confidence(cl.confidence));

        auto* row_frame = new ClickableCardFrame(links_group_);
        row_frame->setToolTip(QString::fromStdString(format_source_summary(cl.source)));
        row_frame->setStyleSheet(
            "ClickableCardFrame { background: #241913; border: 1px solid #4d3627; border-radius: 7px; }"
            "ClickableCardFrame:hover { background: #32221a; border-color: #e5b254; }");
        auto* row_lay = new QHBoxLayout(row_frame);
        row_lay->setContentsMargins(8, 6, 8, 6);
        row_lay->setSpacing(8);

        auto* av = new AtlasAvatarWidget(36, row_frame);
        if (ch) {
          bind_character_avatar(av, *ch, QStringLiteral("thumb"));
        } else {
          av->set_character_visual(QStringLiteral("?"), PortraitVisualState::Missing,
                                   QStringLiteral("?"), QColor("#9e9084"), true);
        }
        row_lay->addWidget(av, 0, Qt::AlignVCenter);

        auto* text_col = new QVBoxLayout();
        text_col->setContentsMargins(0, 0, 0, 0);
        text_col->setSpacing(1);
        auto* name_lbl = new QLabel(cname, row_frame);
        name_lbl->setWordWrap(true);
        name_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
        name_lbl->setStyleSheet(
            "QLabel { background: transparent; border: none; color: #f2e6d6; font-weight: bold; }");
        auto* sub_lbl = new QLabel(QStringLiteral("%1 · %2").arg(role, conf), row_frame);
        sub_lbl->setWordWrap(true);
        sub_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
        sub_lbl->setStyleSheet(
            "QLabel { background: transparent; border: none; color: #b8a391; font-size: 11px; }");
        text_col->addWidget(name_lbl);
        text_col->addWidget(sub_lbl);
        row_lay->addLayout(text_col, 1);

        const QString cid = QString::fromStdString(cl.character_id);
        connect(row_frame, &ClickableCardFrame::clicked, this,
                [this, cid]() { select_character(cid, true); });
        links_layout_->addWidget(row_frame);
      }
    }
    links_group_->show();

    // §7 edges touching linked characters.
    QSet<QString> seen_edges;
    int edge_count = 0;
    for (const auto& cl : r->characters) {
      for (const auto* e : edges_for_entity(index_, cl.character_id)) {
        const QString ek = QString::fromStdString(e->id + e->from + e->to);
        if (seen_edges.contains(ek)) continue;
        seen_edges.insert(ek);
        const auto* from_c = find_character(index_, e->from);
        const auto* to_c = find_character(index_, e->to);
        const QString shown = edge_text(e->label);
        const QString txt = QStringLiteral("%1 → %2%3 [%4]")
                                .arg(from_c ? QString::fromStdString(from_c->name)
                                            : QString::fromStdString(e->from),
                                     to_c ? QString::fromStdString(to_c->name)
                                          : QString::fromStdString(e->to),
                                     shown.isEmpty() ? QString() : QStringLiteral(": ") + shown,
                                     QString::fromStdString(e->style.empty() ? "?" : e->style));
        auto* lbl = new QLabel(txt, edges_group_);
        lbl->setWordWrap(true);
        lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
        edges_layout_->addWidget(lbl);
        if (++edge_count >= 6) break;
      }
      if (edge_count >= 6) break;
    }
    edges_group_->setVisible(edge_count > 0);

    if (show_mechanics_) {
      QStringList mech;
      mech << QStringLiteral("Region ID: %1").arg(QString::fromStdString(r->id));
      if (r->has_uv) {
        mech << QStringLiteral("World UV: (%1, %2)")
                    .arg(r->world_u, 0, 'f', 3)
                    .arg(r->world_v, 0, 'f', 3);
      }
      if (!index_.plate.sha256.empty()) {
        mech << QStringLiteral("Plate: %1 (%2x%3 · sha256 %4…)")
                    .arg(QString::fromStdString(index_.plate.path))
                    .arg(index_.plate.width)
                    .arg(index_.plate.height)
                    .arg(QString::fromStdString(index_.plate.sha256.substr(0, 12)));
      }
      mechanics_body_->setText(mech.join("\n"));
      mechanics_group_->show();
    } else {
      mechanics_group_->hide();
    }

    source_text_label_->setText(QString::fromStdString(format_source_summary(r->source)));
    refresh_last_changed_row();
    source_group_->show();
    refresh_mentions_section();
    if (animate_crossfade) trigger_inspector_crossfade();
    return;
  }

  if (selection_kind_ == SelectionKind::Building) {
    const auto fb =
        find_building(index_, selected_id_.toStdString(), selected_building_region_id_.toStdString());
    if (!fb.region || !fb.building) return;
    const auto& r = *fb.region;
    const auto& b = *fb.building;

    bind_region_medallion(hero_avatar_, r);
    hero_avatar_->show();

    title_label_->setText(QString::fromStdString(b.title));
    const QString bkind = b.kind.empty() ? QStringLiteral("?") : QString::fromStdString(b.kind);
    kind_chip_->setText(QStringLiteral("Building · %1").arg(bkind));
    kind_chip_->setStyleSheet(chip_style("#193136", "#9ce6f5", "#3f8291"));
    kind_chip_->show();

    primary_conf_chip_->setText(
        QStringLiteral("Site: %1")
            .arg(QString::fromStdString(display_confidence(b.placement_confidence))));
    primary_conf_chip_->setStyleSheet(confidence_chip_style(b.placement_confidence));
    primary_conf_chip_->show();

    secondary_conf_chip_->setText(
        QStringLiteral("Spot: %1")
            .arg(QString::fromStdString(display_coord_confidence(b.coord_confidence))));
    secondary_conf_chip_->setStyleSheet(confidence_chip_style(b.coord_confidence));
    secondary_conf_chip_->show();

    description_label_->setText(
        QStringLiteral("Site inside %1.").arg(QString::fromStdString(r.title)));

    buildings_group_->show();
    open_review_btn_->hide();
    if (export_char_sheet_btn_) export_char_sheet_btn_->hide();

    links_group_->setTitle(QStringLiteral("Parent Region"));
    auto* rbtn = new QPushButton(QString::fromStdString(r.title), links_group_);
    rbtn->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
    rbtn->setCursor(Qt::PointingHandCursor);
    rbtn->setStyleSheet(
        "QPushButton { text-align: left; padding: 6px 10px; background: #241913; "
        "color: #f0e2d0; border: 1px solid #4d3627; border-radius: 6px; }"
        "QPushButton:hover { background: #36241b; border-color: #e5b254; }");
    const QString rid_q = QString::fromStdString(r.id);
    connect(rbtn, &QPushButton::clicked, this, [this, rid_q]() { select_pin(rid_q, true); });
    links_layout_->addWidget(rbtn);
    links_group_->show();
    edges_group_->hide();

    if (show_mechanics_) {
      QStringList mech;
      mech << QStringLiteral("Building ID: %1 · Region: %2")
                  .arg(QString::fromStdString(b.id), QString::fromStdString(r.id));
      if (b.has_uv) {
        mech << QStringLiteral("World UV: (%1, %2)")
                    .arg(b.world_u, 0, 'f', 3)
                    .arg(b.world_v, 0, 'f', 3);
      }
      mechanics_body_->setText(mech.join("\n"));
      mechanics_group_->show();
    } else {
      mechanics_group_->hide();
    }

    source_text_label_->setText(QString::fromStdString(format_source_summary(b.source)));
    refresh_last_changed_row();
    source_group_->show();
    refresh_mentions_section();
    if (animate_crossfade) trigger_inspector_crossfade();
    return;
  }

  if (selection_kind_ == SelectionKind::Character) {
    const auto* ch = find_character(index_, selected_id_.toStdString());
    if (!ch) return;
    bind_character_avatar(hero_avatar_, *ch, QStringLiteral("full"));
    hero_avatar_->show();

    title_label_->setText(QString::fromStdString(ch->name));
    kind_chip_->setText(QString::fromStdString(ch->kind.empty() ? "?" : ch->kind));
    kind_chip_->setStyleSheet(chip_style("#2c1e2f", "#f0b8ff", "#8d58a3"));
    kind_chip_->show();

    primary_conf_chip_->setText(
        QStringLiteral("Confidence: %1")
            .arg(QString::fromStdString(display_confidence(ch->confidence))));
    primary_conf_chip_->setStyleSheet(confidence_chip_style(ch->confidence));
    primary_conf_chip_->show();

    if (ch->squad > 0) {
      secondary_conf_chip_->setText(QStringLiteral("Squad %1").arg(ch->squad));
      secondary_conf_chip_->setStyleSheet(chip_style("#1d2c3b", "#a9d4ff", "#4c7fb0"));
      secondary_conf_chip_->show();
    } else {
      secondary_conf_chip_->hide();
    }

    // Clean display prose (raw ** stripped; never modifies source markdown!).
    QStringList desc_lines;
    if (!ch->lore.quote.empty()) {
      desc_lines << QString::fromStdString(clean_lore_prose_for_display(ch->lore.quote));
    }
    // The brief quote is the brief's heading ("Character 1 Design Brief — …"); it is cited
    // under Source Citation, not repeated as prose.
    if (!ch->aliases.empty()) {
      QStringList al;
      for (const auto& a : ch->aliases) al << QString::fromStdString(a);
      desc_lines << QStringLiteral("Aliases: %1").arg(al.join(", "));
    }
    description_label_->setText(desc_lines.isEmpty() ? QStringLiteral("?")
                                                     : desc_lines.join("\n"));

    buildings_group_->hide();
    open_review_btn_->setVisible(ch->portrait.available && !ch->portrait.path.empty() &&
                                 navigate_cb_ != nullptr);
    if (export_char_sheet_btn_) export_char_sheet_btn_->show();
    show_in_cast_btn_->setVisible(navigate_cb_ != nullptr);

    // Linked Regions.
    const auto regs = regions_for_character(index_, ch->id);
    links_group_->setTitle(QStringLiteral("Linked Regions (%1)").arg(regs.size()));
    if (regs.empty()) {
      links_layout_->addWidget(
          new QLabel(QStringLiteral("Origin / Regions: ? (open lore question)"), links_group_));
    } else {
      for (const auto& rl : regs) {
        const auto* r = find_region(index_, rl.region_id);
        const QString rtitle =
            r ? QString::fromStdString(r->title) : QString::fromStdString(rl.region_id);
        const QString role = QString::fromStdString(display_role(rl.role));
        const QString conf = QString::fromStdString(display_confidence(rl.confidence));
        auto* btn = new QPushButton(
            QStringLiteral("%1   [%2]   (%3)").arg(rtitle, role, conf), links_group_);
        btn->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
        btn->setCursor(Qt::PointingHandCursor);
        btn->setToolTip(QString::fromStdString(format_source_summary(rl.source)));
        btn->setStyleSheet(
            "QPushButton { text-align: left; padding: 6px 10px; background: #241913; "
            "color: #f0e2d0; border: 1px solid #4d3627; border-radius: 6px; }"
            "QPushButton:hover { background: #36241b; border-color: #e5b254; }");
        const QString rid = QString::fromStdString(rl.region_id);
        connect(btn, &QPushButton::clicked, this, [this, rid]() { select_pin(rid, true); });
        links_layout_->addWidget(btn);
      }
    }
    links_group_->show();

    // §7 Relationships with peer 36 px circular portraits & clean 2-line rows.
    // Several §7 edges between the same pair in the same direction and style (e.g. Sabine ->
    // Charlotte: a story label and a mechanics-only label) fold into one row; labels join,
    // and a label that is empty with GDD off adds nothing.
    struct EdgeRow {
      const AtlasGraphEdge* first = nullptr;
      QStringList texts;
    };
    std::vector<EdgeRow> edge_rows;
    for (const auto* e : edges_for_entity(index_, ch->id)) {
      const QString text = edge_text(e->label);
      auto same = std::find_if(edge_rows.begin(), edge_rows.end(), [&](const EdgeRow& r) {
        return r.first->from == e->from && r.first->to == e->to && r.first->style == e->style;
      });
      if (same == edge_rows.end()) {
        edge_rows.push_back({e, {}});
        same = std::prev(edge_rows.end());
      }
      if (!text.isEmpty() && !same->texts.contains(text)) same->texts << text;
    }
    int shown_edges = 0;
    for (const auto& row : edge_rows) {
      const auto* e = row.first;
      const bool outgoing = (e->from == ch->id);
      const std::string peer_id = outgoing ? e->to : e->from;
      const auto* peer = find_character(index_, peer_id);
      const QString peer_name =
          peer ? QString::fromStdString(peer->name) : QString::fromStdString(peer_id);
      const QString arrow = outgoing ? QStringLiteral("→") : QStringLiteral("←");
      const QString style_tag =
          (e->style == "dashed") ? QStringLiteral("inferred") : QString::fromStdString(e->style);
      const QString rel_text = row.texts.join(QStringLiteral("; "));

      auto* row_frame = new ClickableCardFrame(edges_group_);
      row_frame->setStyleSheet(
          "ClickableCardFrame { background: #1e1612; border: 1px solid #463022; border-radius: 7px; }"
          "ClickableCardFrame:hover { background: #2c2019; border-color: #e5b254; }");
      auto* row_lay = new QHBoxLayout(row_frame);
      row_lay->setContentsMargins(8, 6, 8, 6);
      row_lay->setSpacing(8);

      auto* av = new AtlasAvatarWidget(32, row_frame);
      if (peer) {
        bind_character_avatar(av, *peer, QStringLiteral("thumb"));
      } else {
        av->set_character_visual(QStringLiteral("?"), PortraitVisualState::Missing,
                                 QStringLiteral("?"), QColor("#9e9084"), true);
      }
      row_lay->addWidget(av, 0, Qt::AlignVCenter);

      auto* text_col = new QVBoxLayout();
      text_col->setContentsMargins(0, 0, 0, 0);
      text_col->setSpacing(2);
      auto* head_lbl = new QLabel(QStringLiteral("%1 %2  [%3]").arg(arrow, peer_name, style_tag),
                                  row_frame);
      head_lbl->setWordWrap(true);
      head_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
      head_lbl->setStyleSheet(
          "QLabel { background: transparent; border: none; color: #f2e6d6; font-weight: bold; }");
      text_col->addWidget(head_lbl);
      if (!rel_text.isEmpty()) {
        auto* rel_lbl = new QLabel(rel_text, row_frame);
        rel_lbl->setWordWrap(true);
        rel_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
        rel_lbl->setStyleSheet(
            "QLabel { background: transparent; border: none; color: #c7b4a1; font-size: 11px; }");
        text_col->addWidget(rel_lbl);
      }
      row_lay->addLayout(text_col, 1);

      const QString pid = QString::fromStdString(peer_id);
      connect(row_frame, &ClickableCardFrame::clicked, this, [this, pid]() {
        if (!select_character(pid, true)) {
          if (!select_faction(pid)) select_pin(pid, true);
        }
      });
      edges_layout_->addWidget(row_frame);
      ++shown_edges;
    }
    edges_group_->setTitle(QStringLiteral("§7 Relationships (%1)").arg(shown_edges));
    edges_group_->setVisible(shown_edges > 0);

    if (show_mechanics_) {
      QStringList mech;
      mech << QStringLiteral("Character ID: %1 · Kind: %2")
                  .arg(QString::fromStdString(ch->id), QString::fromStdString(ch->kind));
      if (ch->squad > 0) mech << QStringLiteral("Squad: %1").arg(ch->squad);
      const auto facs = factions_for_character(index_, ch->id);
      if (!facs.empty()) {
        QStringList fn;
        for (const auto* f : facs) fn << QString::fromStdString(f->name);
        mech << QStringLiteral("Factions: %1").arg(fn.join(", "));
      }
      if (!ch->brief.file.empty()) {
        mech << QStringLiteral("Design brief: %1").arg(QString::fromStdString(ch->brief.file));
      }
      if (ch->portrait.available) {
        mech << QStringLiteral("Portrait: %1 (tier: %2)")
                    .arg(QString::fromStdString(ch->portrait.path),
                         QString::fromStdString(ch->portrait.tier.empty() ? "null"
                                                                          : ch->portrait.tier));
      }
      mechanics_body_->setText(mech.join("\n"));
      mechanics_group_->show();
    } else {
      mechanics_group_->hide();
    }

    QStringList sources;
    if (!ch->lore.empty()) {
      sources << QStringLiteral("Lore: %1")
                     .arg(QString::fromStdString(format_source_summary(ch->lore)));
    }
    if (!ch->brief.empty()) {
      sources << QStringLiteral("Brief: %1")
                     .arg(QString::fromStdString(format_source_summary(ch->brief)));
    }
    if (sources.isEmpty()) sources << QStringLiteral("?");
    source_text_label_->setText(sources.join("\n"));
    refresh_last_changed_row();
    source_group_->show();
    refresh_mentions_section();
    if (animate_crossfade) trigger_inspector_crossfade();
    return;
  }

  if (selection_kind_ == SelectionKind::Faction) {
    const auto* fac = find_faction(index_, selected_id_.toStdString());
    if (!fac) return;
    hero_avatar_->set_character_visual(QString::fromStdString(character_initials(fac->name)),
                                       PortraitVisualState::NormalHigherTier, QString(),
                                       QColor("#b086e0"), is_dashed_confidence(fac->confidence));
    hero_avatar_->show();
    title_label_->setText(QString::fromStdString(fac->name));
    kind_chip_->setText(QStringLiteral("Faction"));
    kind_chip_->setStyleSheet(chip_style("#26291a", "#d9e89b", "#7c8c3d"));
    kind_chip_->show();
    primary_conf_chip_->setText(
        QStringLiteral("Confidence: %1")
            .arg(QString::fromStdString(display_confidence(fac->confidence))));
    primary_conf_chip_->setStyleSheet(confidence_chip_style(fac->confidence));
    primary_conf_chip_->show();
    secondary_conf_chip_->hide();
    description_label_->setText(
        fac->source.quote.empty()
            ? QStringLiteral("?")
            : QString::fromStdString(clean_lore_prose_for_display(fac->source.quote)));

    buildings_group_->hide();
    open_review_btn_->hide();
    if (export_char_sheet_btn_) export_char_sheet_btn_->hide();

    links_group_->setTitle(QStringLiteral("Members (%1)").arg(fac->members.size()));
    for (const auto& mid : fac->members) {
      const auto* ch = find_character(index_, mid);
      auto* btn = new QPushButton(
          ch ? QString::fromStdString(ch->name) : QString::fromStdString(mid), links_group_);
      btn->setCursor(Qt::PointingHandCursor);
      const QString cid = QString::fromStdString(mid);
      connect(btn, &QPushButton::clicked, this, [this, cid]() { select_character(cid, true); });
      links_layout_->addWidget(btn);
    }
    links_group_->show();
    edges_group_->hide();
    mechanics_group_->hide();
    source_text_label_->setText(QString::fromStdString(format_source_summary(fac->source)));
    refresh_last_changed_row();
    source_group_->show();
    refresh_mentions_section();
    if (animate_crossfade) trigger_inspector_crossfade();
  }
}

void AtlasWidget::refresh_directory() {
  if (!directory_list_) return;
  directory_list_->clear();
  const QString q = normalize_q(search_query());
  int count = 0;

  for (const auto& r : index_.regions) {
    if (undecided_only_ && !is_region_undecided(r)) continue;
    if (!region_matches_search(r, q)) continue;
    auto* item = new QListWidgetItem(
        QStringLiteral("Pin · %1  (%2 / %3)")
            .arg(QString::fromStdString(r.title),
                 QString::fromStdString(display_confidence(r.placement_confidence)),
                 QString::fromStdString(display_coord_confidence(r.coord_confidence))));
    item->setData(Qt::UserRole, "pin");
    item->setData(Qt::UserRole + 1, QString::fromStdString(r.id));
    directory_list_->addItem(item);
    ++count;
  }

  for (const auto& ch : index_.characters) {
    if (undecided_only_ && !is_character_undecided(ch)) continue;
    if (!character_matches_search(ch, q)) continue;
    auto* item = new QListWidgetItem(
        QStringLiteral("Cast · %1  (%2)")
            .arg(QString::fromStdString(ch.name),
                 QString::fromStdString(ch.kind.empty() ? "?" : ch.kind)));
    item->setData(Qt::UserRole, "who");
    item->setData(Qt::UserRole + 1, QString::fromStdString(ch.id));
    directory_list_->addItem(item);
    ++count;
  }

  for (const auto& fac : index_.factions) {
    if (!q.isEmpty() && !matches_query(q, fac.name) && !matches_query(q, fac.id)) continue;
    auto* item = new QListWidgetItem(
        QStringLiteral("Faction · %1").arg(QString::fromStdString(fac.name)));
    item->setData(Qt::UserRole, "faction");
    item->setData(Qt::UserRole + 1, QString::fromStdString(fac.id));
    directory_list_->addItem(item);
    ++count;
  }

  // Muted retired-name search hits (#320): shown only when searching, jumping to the current
  // live entity without ever resolving as a live alias.
  if (!q.isEmpty()) {
    const auto retired_hits = search_retired_names(index_, search_query().toStdString());
    for (const auto& hit : retired_hits) {
      if (hit.former_of_id.empty() || hit.current_entity_kind.empty()) continue;
      auto* item = new QListWidgetItem(QString::fromStdString(hit.directory_label));
      item->setForeground(QColor(158, 142, 174));
      QFont f = item->font();
      f.setItalic(true);
      item->setFont(f);
      item->setToolTip(QString::fromStdString(hit.subtitle));
      if (hit.current_entity_kind == "character") {
        item->setData(Qt::UserRole, QStringLiteral("retired_who"));
      } else if (hit.current_entity_kind == "region") {
        item->setData(Qt::UserRole, QStringLiteral("retired_pin"));
      } else if (hit.current_entity_kind == "faction") {
        item->setData(Qt::UserRole, QStringLiteral("retired_faction"));
      }
      item->setData(Qt::UserRole + 1, QString::fromStdString(hit.former_of_id));
      directory_list_->addItem(item);
      ++count;
    }
  }

  if (tab_directory_btn_) {
    tab_directory_btn_->setText(QStringLiteral("Directory (%1)").arg(count));
  }
}

CompletenessFeeds AtlasWidget::current_completeness_feeds() const {
  CompletenessFeeds feeds;
  feeds.open_questions = &open_questions_;
  feeds.open_questions_loaded = open_questions_loaded_;
  feeds.concordance = &concordance_;
  feeds.concordance_loaded = concordance_loaded_;
  feeds.docs_health = &docs_health_;
  feeds.docs_health_loaded = docs_health_loaded_;
  feeds.ref_date_iso = QDate::currentDate().toString(Qt::ISODate).toStdString();
  return feeds;
}

void AtlasWidget::refresh_completeness_card() {
  if (!completeness_card_) return;
  if (!index_loaded_ || selection_kind_ == SelectionKind::None || selected_id_.isEmpty()) {
    completeness_card_->clear();
    completeness_card_->hide();
    return;
  }
  CompletenessEntityKind k = CompletenessEntityKind::Character;
  if (selection_kind_ == SelectionKind::Region) {
    k = CompletenessEntityKind::Region;
  } else if (selection_kind_ == SelectionKind::Faction) {
    k = CompletenessEntityKind::Faction;
  } else if (selection_kind_ == SelectionKind::Building) {
    k = CompletenessEntityKind::Building;
  }
  const EntityCompleteness data = evaluate_entity_completeness(
      index_, k, selected_id_.toStdString(), selected_building_region_id_.toStdString(),
      current_completeness_feeds());
  completeness_card_->set_completeness(data);
  completeness_card_->show();
}

void AtlasWidget::set_gaps_sort_by_missing(bool enabled) {
  sort_gaps_by_missing_ = enabled;
  if (gaps_sort_missing_btn_ && gaps_sort_missing_btn_->isChecked() != enabled) {
    gaps_sort_missing_btn_->blockSignals(true);
    gaps_sort_missing_btn_->setChecked(enabled);
    gaps_sort_missing_btn_->blockSignals(false);
  }
  refresh_open_gaps();
}

QStringList AtlasWidget::gaps_list_items() const {
  QStringList out;
  if (!gaps_list_) return out;
  out.reserve(gaps_list_->count());
  for (int i = 0; i < gaps_list_->count(); ++i) {
    if (auto* item = gaps_list_->item(i)) out << item->text();
  }
  return out;
}

QStringList AtlasWidget::directory_item_labels() const {
  QStringList out;
  if (!directory_list_) return out;
  for (int i = 0; i < directory_list_->count(); ++i) {
    if (auto* item = directory_list_->item(i)) {
      out.push_back(item->text());
    }
  }
  return out;
}

bool AtlasWidget::click_directory_item_at(int row) {
  if (!directory_list_ || row < 0 || row >= directory_list_->count()) return false;
  auto* item = directory_list_->item(row);
  if (!item) return false;
  emit directory_list_->itemClicked(item);
  return true;
}

void AtlasWidget::refresh_open_gaps() {
  if (!gaps_list_) return;
  gaps_list_->clear();
  const QString q = normalize_q(search_query());
  int count = 0;

  if (sort_gaps_by_missing_) {
    const auto ranked = build_completeness_ranking(index_, current_completeness_feeds(), true);
    for (const auto& c : ranked) {
      const std::string row_text = format_ranking_row_text(c);
      if (!q.isEmpty() && !matches_query(q, c.display_name) && !matches_query(q, c.id) &&
          !matches_query(q, row_text)) {
        continue;
      }
      auto* item = new QListWidgetItem(QString::fromStdString(row_text));
      QString target_kind = QStringLiteral("who");
      if (c.kind == CompletenessEntityKind::Region) {
        target_kind = QStringLiteral("pin");
      } else if (c.kind == CompletenessEntityKind::Faction) {
        target_kind = QStringLiteral("faction");
      } else if (c.kind == CompletenessEntityKind::Building) {
        target_kind = QStringLiteral("building");
      }
      item->setData(Qt::UserRole, target_kind);
      item->setData(Qt::UserRole + 1, QString::fromStdString(c.id));
      if (c.kind == CompletenessEntityKind::Building) {
        item->setData(Qt::UserRole + 2, QString::fromStdString(c.parent_region_id));
      }
      gaps_list_->addItem(item);
      ++count;
    }
    open_gaps_count_ = count;
    if (lint_gaps_header_label_) {
      lint_gaps_header_label_->setText(QStringLiteral("Entities by Most Missing (%1)").arg(count));
    }
    if (tab_gaps_btn_) {
      tab_gaps_btn_->setText(QStringLiteral("Gaps (%1)").arg(count));
    }
    return;
  }

  const auto gaps = collect_open_gaps(index_);
  for (const auto& g : gaps) {
    if (!q.isEmpty() && !matches_query(q, g.title) && !matches_query(q, g.reason) &&
        !matches_query(q, g.target_id)) {
      continue;
    }
    auto* item = new QListWidgetItem(
        QStringLiteral("%1 — %2").arg(QString::fromStdString(g.title),
                                      QString::fromStdString(g.reason)));
    item->setData(Qt::UserRole, QString::fromStdString(g.target_kind));
    item->setData(Qt::UserRole + 1, QString::fromStdString(g.target_id));
    gaps_list_->addItem(item);
    ++count;
  }
  open_gaps_count_ = count;
  if (lint_gaps_header_label_) {
    lint_gaps_header_label_->setText(QStringLiteral("Index & Lint Gaps (%1)").arg(count));
  }
  if (tab_gaps_btn_) {
    tab_gaps_btn_->setText(QStringLiteral("Gaps (%1)").arg(count));
  }
}

QString AtlasWidget::active_deep_link() const {
  if (selection_kind_ == SelectionKind::Region) {
    return QString::fromStdString(format_atlas_pin_uri(selected_id_.toStdString(), view_mode_));
  }
  if (selection_kind_ == SelectionKind::Building && !selected_building_region_id_.isEmpty()) {
    return QString::fromStdString(
        format_atlas_pin_uri(selected_building_region_id_.toStdString(), view_mode_));
  }
  if (selection_kind_ == SelectionKind::Character) {
    return QString::fromStdString(format_atlas_character_uri(selected_id_.toStdString(), view_mode_));
  }
  return QStringLiteral("#/atlas");
}

bool AtlasWidget::causeway_list_visible() const {
  return causeway_group_ && !causeway_group_->isHidden();
}

QStringList AtlasWidget::causeway_listed_titles() const { return causeway_titles_; }

bool AtlasWidget::mechanics_section_visible() const {
  return mechanics_group_ && !mechanics_group_->isHidden();
}

QString AtlasWidget::inspector_title() const {
  return title_label_ ? title_label_->text() : QString();
}

QString AtlasWidget::inspector_confidence_summary() const {
  QStringList parts;
  if (primary_conf_chip_ && !primary_conf_chip_->isHidden()) parts << primary_conf_chip_->text();
  if (secondary_conf_chip_ && !secondary_conf_chip_->isHidden()) {
    parts << secondary_conf_chip_->text();
  }
  return parts.join(" | ");
}

QString AtlasWidget::inspector_source_summary() const {
  return source_text_label_ ? source_text_label_->text() : QString();
}

QString AtlasWidget::inspector_description() const {
  return description_label_ ? description_label_->text() : QString();
}

QString AtlasWidget::inspector_last_changed_summary() const {
  return last_changed_label_ ? last_changed_label_->text() : QString();
}

QString AtlasWidget::inspector_last_changed_sha() const { return last_changed_full_sha_; }

QString AtlasWidget::inspector_open_questions_summary() const {
  return inspector_open_questions_btn_ ? inspector_open_questions_btn_->text() : QString();
}

PortraitVisualState AtlasWidget::hero_portrait_state() const {
  return hero_avatar_ ? hero_avatar_->visual_state() : PortraitVisualState::Missing;
}

bool AtlasWidget::hero_portrait_has_image() const {
  return hero_avatar_ && hero_avatar_->has_image();
}

// ===========================================================================
// AtlasScreen (rp::dashboard::Screen adapter)
// ===========================================================================
AtlasScreen::AtlasScreen(QWidget* parent) : widget_(new AtlasWidget(parent)) {}

rp::dashboard::ScreenDescriptor AtlasScreen::descriptor() const {
  return {"atlas", "Atlas", "Command & Telemetry",
          "Interactive lore world map, §7 relationship graph, portraits, and cited canon inspector"};
}

void AtlasScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  widget_->set_api_client(ctx.api);
  if (!ctx.repo_root.empty()) {
    widget_->set_repo_root(std::filesystem::path(ctx.repo_root));
  }
  if (!ctx.data_root.empty()) {
    widget_->set_data_root(std::filesystem::path(ctx.data_root));
  }
  widget_->set_navigate_callback(ctx.navigate);
  widget_->set_status_callback(ctx.set_status);
}

void AtlasWidget::enter_placeholder_scene(const QString& region_id, double u, double v,
                                          double zoom) {
#ifdef RP_ATLAS_HAS_SCENE_VIEW
  if (!scene_viewport_ || !view_stack_) return;
  QString region_name = region_id;
  if (map_widget_) {
    for (const auto& pin : map_widget_->model().pins) {
      if (pin.id == region_id.toStdString() && !pin.title.empty()) {
        region_name = QString::fromStdString(pin.title);
        break;
      }
    }
  }
  if (region_name == region_id) {
    if (const auto* r = find_region(index_, region_id.toStdString()); r && !r->title.empty()) {
      region_name = QString::fromStdString(r->title);
    }
  }
  scene_viewport_->enter_location(region_id, region_name, u, v, zoom);
  view_stack_->setCurrentWidget(scene_viewport_);
  sync_toolbar_state();
  scene_viewport_->setFocus();
  if (status_cb_) {
    status_cb_(("Entered placeholder scene: " + region_name).toStdString());
  }
#else
  (void)region_id;
  (void)u;
  (void)v;
  (void)zoom;
#endif
}

bool AtlasWidget::enter_street_view_for_selection() {
#ifdef RP_ATLAS_HAS_SCENE_VIEW
  if (selection_kind_ != SelectionKind::Region || selected_id_.isEmpty()) return false;
  const auto* r = find_region(index_, selected_id_.toStdString());
  if (!r) return false;
  const double u = r->has_uv ? std::clamp(r->world_u, 0.0, 1.0) : 0.5;
  const double v = r->has_uv ? std::clamp(r->world_v, 0.0, 1.0) : 0.5;
  enter_placeholder_scene(selected_id_, u, v, 7.5);
  return is_in_placeholder_scene();
#else
  return false;
#endif
}

void AtlasWidget::exit_placeholder_scene(double target_zoom) {
#ifdef RP_ATLAS_HAS_SCENE_VIEW
  if (!view_stack_ || !map_widget_) return;
  const double u = scene_viewport_ ? scene_viewport_->location_u() : 0.5;
  const double v = scene_viewport_ ? scene_viewport_->location_v() : 0.5;
  view_mode_ = AtlasViewMode::Map;
  view_stack_->setCurrentWidget(map_widget_);
  sync_toolbar_state();
  map_widget_->focus_uv_at(u, v, target_zoom, /*allow_animation=*/animations_enabled_);
  map_widget_->setFocus();
#else
  (void)target_zoom;
#endif
}

bool AtlasWidget::open_scene_deep_link(const QString& uri) {
#ifdef RP_ATLAS_HAS_SCENE_VIEW
  rp::dashboard::atlas_scene::SceneLocationLink link;
  if (!rp::dashboard::atlas_scene::parse_scene_deep_link(uri.toStdString(), link)) {
    return false;
  }
  if (!link.region_id.empty()) {
    select_pin(QString::fromStdString(link.region_id), false);
  }
  if (link.level == rp::dashboard::atlas_scene::AtlasZoomLevel::Scene && scene_viewport_ &&
      view_stack_) {
    QString region_name = QString::fromStdString(link.region_id);
    if (map_widget_) {
      for (const auto& pin : map_widget_->model().pins) {
        if (pin.id == link.region_id && !pin.title.empty()) {
          region_name = QString::fromStdString(pin.title);
          break;
        }
      }
    }
    scene_viewport_->apply_deep_link(link, region_name);
    view_stack_->setCurrentWidget(scene_viewport_);
    sync_toolbar_state();
    scene_viewport_->setFocus();
    return true;
  }
  if (map_widget_ && view_stack_) {
    view_mode_ = AtlasViewMode::Map;
    view_stack_->setCurrentWidget(map_widget_);
    sync_toolbar_state();
    map_widget_->focus_uv_at(link.u, link.v, link.zoom, /*allow_animation=*/false);
    return true;
  }
  return false;
#else
  (void)uri;
  return false;
#endif
}

bool AtlasWidget::is_in_placeholder_scene() const {
#ifdef RP_ATLAS_HAS_SCENE_VIEW
  return scene_viewport_ != nullptr && view_stack_ != nullptr &&
         view_stack_->currentWidget() == scene_viewport_;
#else
  return false;
#endif
}

void AtlasScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  widget_->apply_navigation(request);
  if (request.params.count("level") > 0 || request.params.count("cam") > 0) {
    std::string qs;
    for (const auto& [k, v] : request.params) {
      if (!qs.empty()) qs.push_back('&');
      qs += k + "=" + v;
    }
    widget_->open_scene_deep_link(QString::fromStdString("rogueplay://atlas/scene?" + qs));
  }
  const bool in_error =
      widget_->status_strip() &&
      widget_->status_strip()->state() == rp::dashboard::common::ScreenStatusStrip::State::Error;
  if (!activated_once_ || in_error) {
    activated_once_ = true;
    if (!widget_->index_loaded() || in_error) {
      widget_->reload();
    }
  }
}

std::vector<rp::dashboard::ScreenCommand> AtlasScreen::commands() {
  std::vector<rp::dashboard::ScreenCommand> out;
  out.push_back({"atlas.nudge", "Toggle pin nudge workbench", "Atlas", "N",
                 "atlas nudge pins move world_map workbench",
                 [this]() { widget_->set_nudge_mode(!widget_->nudge_mode()); }});
  out.push_back({"atlas.view.toggle", "Switch Map / 2D Relationship Graph", "Atlas", "M",
                 "atlas map graph view switch", [this]() {
                   widget_->set_view_mode(widget_->view_mode() == AtlasViewMode::Map
                                              ? AtlasViewMode::Graph
                                              : AtlasViewMode::Map);
                 }});
  out.push_back({"atlas.graph.connect", "Connect two entities… (How are they connected?)", "Atlas",
                 "", "atlas connect path how are they connected shortest hops graph relationship",
                 [this]() { widget_->open_connect_entities_dialog(); }});
  if (widget_->connection_panel() && widget_->connection_panel()->has_active_query()) {
    out.push_back({"atlas.graph.connect.clear", "Clear Graph Path Highlight", "Atlas", "",
                   "atlas clear path connect highlight graph",
                   [this]() { widget_->clear_entity_connection(); }});
  }
  out.push_back({"atlas.graph3d.open", "Open 3D Relationship Graph (Pop-out)", "Atlas", "Shift+M",
                 "atlas 3d relationship graph popout quick3d window",
                 [this]() { widget_->open_3d_graph_window(); }});
  out.push_back({"atlas.buildings.open", "Inspect Region 3D Buildings (glTF)", "Atlas", "Shift+B",
                 "atlas 3d buildings gltf glb model viewer quick3d",
                 [this]() {
                   if (widget_->selection_kind() == SelectionKind::Building &&
                       !widget_->selected_building_region_id().isEmpty()) {
                     widget_->open_building_viewer(widget_->selected_building_region_id(),
                                                   widget_->selected_id());
                     return;
                   }
                   const QString rid =
                       (widget_->selection_kind() == SelectionKind::Region &&
                        !widget_->selected_id().isEmpty())
                           ? widget_->selected_id()
                           : QStringLiteral("iron_conservatory");
                   widget_->open_building_viewer(rid);
                 }});
  out.push_back({"atlas.filter.undecided", "Toggle Undecided Only", "Atlas", "U",
                 "atlas undecided inferred drafted open filter",
                 [this]() { widget_->set_undecided_only(!widget_->undecided_only()); }});
  out.push_back({"atlas.filter.mechanics", "Toggle Show GDD / Mechanics", "Atlas", "G",
                 "atlas mechanics gdd rules toggle",
                 [this]() { widget_->set_show_mechanics(!widget_->show_mechanics()); }});
  out.push_back({"atlas.safe_share", "Toggle Safe Share (T0 Portrait Mask)", "Atlas", "",
                 "atlas safe share mask tier t0 portrait",
                 [this]() { widget_->set_safe_share(!widget_->safe_share()); }});
  out.push_back({"atlas.motion", "Toggle Animations (Reduce Motion)", "Atlas", "",
                 "atlas motion animation reduce off toggle",
                 [this]() { widget_->set_animations_enabled(!widget_->animations_enabled()); }});
  out.push_back({"atlas.search.focus", "Focus Atlas Search", "Atlas", "/",
                 "atlas search filter find query focus",
                 [this]() { widget_->focus_search(); }});
  out.push_back({"atlas.street_view.enter", "Enter Street View (Selected Region)", "Atlas", "",
                 "atlas street view 3d scene explore walk orbit region",
                 [this]() { widget_->enter_street_view_for_selection(); }});
  out.push_back({"atlas.drawer.toggle", "Toggle Inspector Drawer", "Atlas", "\\",
                 "atlas drawer collapse expand inspector sidebar",
                 [this]() { widget_->set_drawer_collapsed(!widget_->drawer_collapsed()); }});
  out.push_back({"atlas.drawer.gaps", "Show Open Gaps Tab", "Atlas", "",
                 "atlas open gaps missing portrait undecided", [this]() {
                   widget_->set_drawer_collapsed(false);
                   widget_->set_drawer_tab(DrawerTab::OpenGaps);
                 }});
  out.push_back({"atlas.gaps.sort_missing", "Toggle Gaps Tab: Sort by Most Missing", "Atlas", "",
                 "atlas gaps sort most missing completeness checklist whats missing", [this]() {
                   widget_->set_drawer_collapsed(false);
                   widget_->set_drawer_tab(DrawerTab::OpenGaps);
                   widget_->set_gaps_sort_by_missing(!widget_->gaps_sort_by_missing());
                 }});
  out.push_back({"atlas.drawer.changes", "Show Recent Lore Changes Tab", "Atlas", "",
                 "atlas recent lore changes git history feed commits", [this]() {
                   widget_->set_drawer_collapsed(false);
                   widget_->set_drawer_tab(DrawerTab::Changes);
                 }});
  out.push_back({"atlas.drawer.decisions", "Show Canon Decisions Ledger Tab", "Atlas", "",
                 "atlas canon decisions ledger overseer rules superseded", [this]() {
                   widget_->set_drawer_collapsed(false);
                   widget_->set_drawer_tab(DrawerTab::Decisions);
                 }});
  out.push_back({"atlas.map.changed_since", "Toggle Map 'Changed Since' Highlight", "Atlas", "",
                 "atlas changed since highlight ring glow commits diff map", [this]() {
                   widget_->set_view_mode(AtlasViewMode::Map);
                   if (auto* mw = widget_->map_widget()) {
                     mw->set_changed_since_enabled(!mw->changed_since_enabled());
                   }
                 }});
  out.push_back({"atlas.open_source", "Open Source for Current Selection", "Atlas", "O",
                 "atlas open source markdown citation",
                 [this]() { widget_->open_selected_source(true); }});
  out.push_back({"atlas.causeway", "Open Causeway Island (3) Site List", "Atlas", "",
                 "atlas causeway conservatory gallery annex cluster", [this]() {
                   widget_->set_drawer_collapsed(false);
                   widget_->set_drawer_tab(DrawerTab::Inspector);
                   widget_->open_causeway_cluster_list();
                 }});
  out.push_back({"atlas.export_poster", "Export Map View as Poster…", "Atlas", "",
                 "atlas export poster png 2x 4x highres safe share", [this]() {
                   widget_->set_view_mode(AtlasViewMode::Map);
                   widget_->open_poster_export_dialog();
                 }});
  out.push_back({"atlas.export_char_sheet", "Export Character Sheet (PNG)…", "Atlas", "",
                 "atlas export character sheet card png portrait safe share", [this]() {
                   widget_->set_drawer_collapsed(false);
                   widget_->set_drawer_tab(DrawerTab::Inspector);
                   widget_->open_character_sheet_export_dialog();
                 }});
  out.push_back({"atlas.show_in_cast", "Show Selected Character in Cast", "Atlas", "",
                 "atlas cast statistics profile character look-alikes",
                 [this]() { widget_->show_selected_in_cast(); }});
  out.push_back({"atlas.export_cast_sheets", "Export Cast Sheets & Contact Sheet…", "Atlas", "",
                 "atlas export cast sheets contact sheet batch png squad kind safe share",
                 [this]() { widget_->open_cast_export_dialog(); }});
  out.push_back({"atlas.reload", "Reload Lore Index", "Atlas", "F5", "atlas reload refresh lore",
                 [this]() { widget_->reload(); }});
  out.push_back({"atlas.views.save", "Save Current Atlas View…", "Atlas — Views", "",
                 "atlas save view bookmark snapshot deep link",
                 [this]() { widget_->open_saved_views_dialog(true); }});
  out.push_back({"atlas.views.manage", "Manage Saved Atlas Views…", "Atlas — Views", "",
                 "atlas saved views rename delete copy link manage",
                 [this]() { widget_->open_saved_views_dialog(false); }});

  widget_->reload_saved_views();
  const auto views_copy = widget_->saved_views();
  for (std::size_t i = 0; i < views_copy.size(); ++i) {
    const auto& v = views_copy[i];
    const QString qname = QString::fromStdString(v.name);
    const std::string summary = format_saved_view_summary(v);
    out.push_back({"atlas.view.saved." + std::to_string(i), "Go to view: " + v.name,
                   "Atlas — Views", "",
                   "atlas go to view saved bookmark " + v.name + " " + summary,
                   [this, qname]() { widget_->open_saved_view(qname); }});
  }

  for (const auto& r : widget_->index().regions) {
    std::string kw = "atlas pin map region " + r.id;
    for (const auto& a : r.aliases) kw += " " + a;
    const QString rid = QString::fromStdString(r.id);
    out.push_back({"atlas.pin." + r.id, "Go to Pin: " + r.title, "Atlas — Pins", "", std::move(kw),
                   [this, rid]() {
                     widget_->set_view_mode(AtlasViewMode::Map);
                     widget_->select_pin(rid, true);
                   }});
  }

  for (const auto& ch : widget_->index().characters) {
    std::string kw = "atlas character who lore " + ch.id + " " + ch.kind;
    for (const auto& a : ch.aliases) kw += " " + a;
    const QString cid = QString::fromStdString(ch.id);
    out.push_back({"atlas.who." + ch.id, "Go to Character: " + ch.name, "Atlas — Characters", "",
                   std::move(kw), [this, cid]() { widget_->select_character(cid, true); }});
  }

  // Muted Ctrl+K retired-name hits (#320): jump to the current live entity without ever
  // resolving as a live alias.
  for (const auto& hit : build_retired_name_commands(widget_->index())) {
    if (hit.former_of_id.empty() || hit.current_entity_kind.empty()) continue;
    const QString tid = QString::fromStdString(hit.former_of_id);
    const std::string tkind = hit.current_entity_kind;
    out.push_back({"atlas.retired." + retired_name_slug(hit.retired_name), hit.command_label,
                   "Atlas — Retired", "", hit.command_keywords, [this, tid, tkind]() {
                     if (tkind == "character") {
                       widget_->select_character(tid, true);
                     } else if (tkind == "region") {
                       widget_->set_view_mode(AtlasViewMode::Map);
                       widget_->select_pin(tid, true);
                     } else if (tkind == "faction") {
                       widget_->select_faction(tid);
                     }
                   }});
  }

  // Dynamic Ctrl+K "Connect X and Y" commands (#313).
  // For compact §7 graphs (<= 32 nodes), expose every unordered pair so typing
  // "Connect Scarlett and Thalassa" works from any selection state. For larger graphs,
  // expose pairs anchored on the currently selected entity alongside the Connect dialog.
  const auto& gnodes = widget_->index().graph_nodes;
  if (gnodes.size() >= 2) {
    std::vector<std::pair<std::string, std::string>> sorted_nodes;
    sorted_nodes.reserve(gnodes.size());
    for (const auto& n : gnodes) {
      sorted_nodes.emplace_back(n.id, rp::dashboard::atlas_graph::graph_node_display(
                                          widget_->index(), n.id));
    }
    std::sort(sorted_nodes.begin(), sorted_nodes.end(),
              [](const auto& a, const auto& b) { return a.second < b.second; });

    auto push_connect_pair = [&](const std::pair<std::string, std::string>& a,
                                 const std::pair<std::string, std::string>& b) {
      const QString aid = QString::fromStdString(a.first);
      const QString bid = QString::fromStdString(b.first);
      const std::string cid = "atlas.connect." + a.first + "." + b.first;
      const std::string title = "Connect " + a.second + " and " + b.second;
      const std::string kw = "atlas connect path how are they connected graph " + a.first + " " +
                             b.first + " " + b.second + " and " + a.second;
      out.push_back({cid, title, "Atlas — Connect", "", kw,
                     [this, aid, bid]() { widget_->connect_entities(aid, bid, false); }});
    };

    if (sorted_nodes.size() <= 32) {
      for (std::size_t i = 0; i < sorted_nodes.size(); ++i) {
        for (std::size_t j = i + 1; j < sorted_nodes.size(); ++j) {
          push_connect_pair(sorted_nodes[i], sorted_nodes[j]);
        }
      }
    } else {
      const std::string sel = widget_->selected_id().toStdString();
      for (const auto& a : sorted_nodes) {
        if (a.first != sel) continue;
        for (const auto& b : sorted_nodes) {
          if (b.first != sel) push_connect_pair(a, b);
        }
        break;
      }
    }
  }

  return out;
}

std::vector<rp::dashboard::ShortcutHint> AtlasScreen::shortcuts() const {
  return {
      {"/", "Focus Atlas search box (Esc clears search and returns to canvas)", "Search"},
      {"M", "Switch between World Map and 2D §7 Relationship Graph", "View"},
      {"Shift+M", "Open §7 Relationship Graph in an independent 3D pop-out window", "View"},
      {"Shift+B", "Inspect local 3D glTF building models for the selected Region", "View"},
      {"\\", "Toggle right Inspector drawer (collapse / expand)", "Inspector"},
      {"O", "Open cited markdown source for current selection (read-only)", "Inspector"},
      {"U", "Toggle Undecided-Only filter (inferred / drafted / open)", "Filters"},
      {"G", "Toggle Show GDD / Mechanics (off by default)", "Filters"},
      {"F5", "Reload /lore/index from control server", "Data"},
      {"+ / - / 0 / Home", "Zoom in / Zoom out / Fit map to viewport", "Map"},
      {"Arrow keys / WASD", "Pan map canvas smoothly (or nudge selected pin in Nudge mode)", "Map"},
      {"Esc", "Close Layers popover or clear map selection (or clear search box)", "Map"},
      {"N", "Nudge pins: drag or arrow keys, preview the world_map.json diff", "Map"},
  };
}

void AtlasScreen::on_layout_reset() {
  if (widget_) widget_->reset_layout();
}

}  // namespace rp::dashboard::atlas_shell

#include "atlas_screen.moc"
