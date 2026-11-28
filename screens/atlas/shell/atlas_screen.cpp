#include "dashboard/screens/atlas/shell/atlas_screen.hpp"

#include <QApplication>
#include <QCheckBox>
#include <QClipboard>
#include <QColor>
#include <QDesktopServices>
#include <QDialog>
#include <QFile>
#include <QFont>
#include <QFontDatabase>
#include <QFrame>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QImage>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QPen>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QScrollArea>
#include <QSet>
#include <QShortcut>
#include <QSplitter>
#include <QStackedWidget>
#include <QTableWidget>
#include <QTextBlock>
#include <QTextCursor>
#include <QTextStream>
#include <QToolButton>
#include <QUrl>
#include <QVBoxLayout>
#include <QWheelEvent>

#include <algorithm>
#include <array>
#include <cmath>
#include <utility>

#include "dashboard/core/api/api_client.hpp"
#include "dashboard/screens/common/layout_store.hpp"

#if defined(RP_ATLAS_HAS_MAP_WIDGET) && RP_ATLAS_HAS_MAP_WIDGET
#include "dashboard/screens/atlas/map/atlas_map_widget.hpp"
#endif
#if defined(RP_ATLAS_HAS_GRAPH_WIDGET) && RP_ATLAS_HAS_GRAPH_WIDGET
#include "dashboard/screens/atlas/graph/atlas_graph_widget.hpp"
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

}  // namespace

// ===========================================================================
// Built-in CPU QPainter fallback map canvas (used when lane B's atlas_map_qt
// is not yet merged onto this branch; zero OpenGL, enforces Rule 6 plate guard).
// ===========================================================================
class AtlasFallbackMapCanvas : public QWidget {
  Q_OBJECT

 public:
  explicit AtlasFallbackMapCanvas(QWidget* parent = nullptr) : QWidget(parent) {
    setMinimumSize(460, 340);
    setMouseTracking(true);
    setFocusPolicy(Qt::StrongFocus);

    hud_ = new QWidget(this);
    hud_->setStyleSheet(
        "QWidget { background: rgba(20, 13, 10, 205); border: 1px solid #463022; "
        "border-radius: 6px; }"
        "QToolButton { background: #2d1e17; color: #f0e2d0; border: 1px solid #593e2e; "
        "border-radius: 4px; padding: 3px 8px; font-weight: bold; }"
        "QToolButton:hover { background: #463022; }"
        "QLabel { background: transparent; border: none; color: #f0e2d0; padding: 0 6px; }");
    auto* hl = new QHBoxLayout(hud_);
    hl->setContentsMargins(6, 4, 6, 4);
    hl->setSpacing(4);
    auto* out_btn = new QToolButton(hud_);
    out_btn->setText("-");
    zoom_lbl_ = new QLabel("100%", hud_);
    auto* in_btn = new QToolButton(hud_);
    in_btn->setText("+");
    auto* fit_btn = new QToolButton(hud_);
    fit_btn->setText("Fit");
    hl->addWidget(out_btn);
    hl->addWidget(zoom_lbl_);
    hl->addWidget(in_btn);
    hl->addWidget(fit_btn);
    hud_->adjustSize();

    connect(out_btn, &QToolButton::clicked, this, [this]() { zoom_out(); });
    connect(in_btn, &QToolButton::clicked, this, [this]() { zoom_in(); });
    connect(fit_btn, &QToolButton::clicked, this, [this]() { fit_to_window(); });
  }

  void set_index(const AtlasIndex* idx) {
    index_ = idx;
    update();
  }

  void load_plate(const QString& path, const AtlasPlate& expected) {
    plate_valid_ = false;
    plate_error_.clear();
    plate_image_ = QImage();

    if (path.isEmpty()) {
      plate_error_ = "No map plate configured.";
      update();
      return;
    }
    const std::filesystem::path fs_path(path.toStdString());
    std::error_code ec;
    if (!std::filesystem::is_regular_file(fs_path, ec)) {
      plate_error_ = "Map plate file missing: " + path;
      update();
      return;
    }

    // Roadmap Rule 6: verify SHA-256 + expected dimensions before drawing any pins.
    if (!expected.sha256.empty()) {
      std::string actual;
      if (!verify_file_sha256(fs_path, expected.sha256, &actual)) {
        plate_error_ = QStringLiteral("Plate SHA-256 mismatch (refusing to draw pins). Expected %1, got %2.")
                           .arg(QString::fromStdString(expected.sha256.substr(0, 12)),
                                QString::fromStdString(actual.substr(0, 12)));
        update();
        return;
      }
    }

    QImage img(path);
    if (img.isNull()) {
      plate_error_ = "Failed to decode map plate PNG: " + path;
      update();
      return;
    }
    if (expected.width > 0 && expected.height > 0 &&
        (img.width() != expected.width || img.height() != expected.height)) {
      plate_error_ = QStringLiteral("Plate dimension mismatch (%1x%2 != %3x%4); refusing to draw pins.")
                         .arg(img.width())
                         .arg(img.height())
                         .arg(expected.width)
                         .arg(expected.height);
      update();
      return;
    }

    plate_image_ = std::move(img);
    plate_valid_ = true;
    fit_to_window();
  }

  void set_selected_pin(const QString& pin_id) {
    selected_pin_ = pin_id;
    update();
  }

  void set_undecided_only(bool enabled) {
    undecided_only_ = enabled;
    update();
  }

  void set_search_query(const QString& query) {
    search_query_ = normalize_q(query);
    update();
  }

  void fit_to_window() {
    zoom_ = 1.0;
    pan_u_ = 0.5;
    pan_v_ = 0.5;
    update_hud();
    update();
  }

  void zoom_in() { set_zoom(zoom_ * 1.35); }
  void zoom_out() { set_zoom(zoom_ / 1.35); }

  void set_zoom(double z) {
    zoom_ = std::clamp(z, 0.7, 5.0);
    update_hud();
    update();
  }

  bool focus_pin(const QString& pin_id, double target_zoom = 2.4) {
    if (!index_) return false;
    const auto* r = find_region(*index_, pin_id.toStdString());
    if (!r || !r->has_uv) return false;
    pan_u_ = r->world_u;
    pan_v_ = r->world_v;
    zoom_ = std::clamp(target_zoom, 0.7, 5.0);
    selected_pin_ = QString::fromStdString(r->id);
    update_hud();
    update();
    return true;
  }

 signals:
  void pin_clicked(const QString& pin_id);
  void cluster_clicked(const QString& cluster_id, const QStringList& member_ids);

 protected:
  void resizeEvent(QResizeEvent* ev) override {
    QWidget::resizeEvent(ev);
    if (hud_) {
      hud_->adjustSize();
      hud_->move(width() - hud_->width() - 12, 12);
    }
  }

  void paintEvent(QPaintEvent*) override {
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing, true);
    p.setRenderHint(QPainter::SmoothPixmapTransform, true);
    p.fillRect(rect(), QColor("#120d0a"));

    if (!plate_valid_ || plate_image_.isNull()) {
      paint_plate_guard_banner(p);
      return;
    }

    const QRectF plate_rect = compute_plate_rect();
    p.drawImage(plate_rect, plate_image_);

    // Subtle dark vignette frame so pins read crisply.
    p.setPen(QPen(QColor(210, 178, 128, 90), 1.5));
    p.setBrush(Qt::NoBrush);
    p.drawRect(plate_rect);

    rebuild_hit_targets(plate_rect);
    std::vector<QRectF> placed_labels;
    for (const auto& item : hit_items_) {
      paint_marker(p, item, placed_labels);
    }
    paint_legend(p);
  }

  void mousePressEvent(QMouseEvent* ev) override {
    if (ev->button() == Qt::LeftButton) {
      dragging_ = true;
      moved_ = false;
      press_pos_ = ev->position();
      last_pos_ = ev->position();
    }
  }

  void mouseMoveEvent(QMouseEvent* ev) override {
    if (dragging_) {
      const QPointF delta = ev->position() - last_pos_;
      last_pos_ = ev->position();
      if ((ev->position() - press_pos_).manhattanLength() > 4.0) moved_ = true;
      const QRectF r = compute_plate_rect();
      if (r.width() > 1.0 && r.height() > 1.0) {
        pan_u_ = std::clamp(pan_u_ - delta.x() / r.width(), 0.05, 0.95);
        pan_v_ = std::clamp(pan_v_ - delta.y() / r.height(), 0.05, 0.95);
        update();
      }
      return;
    }
    const QString prev = hovered_id_;
    hovered_id_.clear();
    for (auto it = hit_items_.rbegin(); it != hit_items_.rend(); ++it) {
      if (it->hit_rect.contains(ev->position())) {
        hovered_id_ = it->id;
        break;
      }
    }
    if (hovered_id_ != prev) {
      setCursor(hovered_id_.isEmpty() ? Qt::ArrowCursor : Qt::PointingHandCursor);
      update();
    }
  }

  void mouseReleaseEvent(QMouseEvent* ev) override {
    if (ev->button() == Qt::LeftButton) {
      dragging_ = false;
      if (!moved_) {
        for (auto it = hit_items_.rbegin(); it != hit_items_.rend(); ++it) {
          if (it->hit_rect.contains(ev->position())) {
            if (it->is_cluster) {
              emit cluster_clicked(it->id, it->members);
            } else {
              emit pin_clicked(it->id);
            }
            return;
          }
        }
      }
    }
  }

  void mouseDoubleClickEvent(QMouseEvent* ev) override {
    for (auto it = hit_items_.rbegin(); it != hit_items_.rend(); ++it) {
      if (it->hit_rect.contains(ev->position()) && it->is_cluster) {
        pan_u_ = 0.608;
        pan_v_ = 0.254;
        set_zoom(2.6);
        emit cluster_clicked(it->id, it->members);
        return;
      }
    }
  }

  void wheelEvent(QWheelEvent* ev) override {
    if (ev->angleDelta().y() > 0) {
      zoom_in();
    } else if (ev->angleDelta().y() < 0) {
      zoom_out();
    }
    ev->accept();
  }

 private:
  struct DrawItem {
    QString id;
    QString label;
    QPointF pos;
    QRectF hit_rect;
    bool is_cluster = false;
    QStringList members;
    std::string placement_conf;
    std::string coord_conf;
  };

  void update_hud() {
    if (zoom_lbl_) {
      zoom_lbl_->setText(QString::number(static_cast<int>(std::round(zoom_ * 100.0))) + "%");
      hud_->adjustSize();
      hud_->move(width() - hud_->width() - 12, 12);
    }
  }

  QRectF compute_plate_rect() const {
    if (plate_image_.isNull() || width() <= 0 || height() <= 0) return {};
    const double iw = static_cast<double>(plate_image_.width());
    const double ih = static_cast<double>(plate_image_.height());
    const double fit_scale = std::min((width() - 24.0) / iw, (height() - 24.0) / ih);
    const double scale = std::max(0.05, fit_scale * zoom_);
    const double rw = iw * scale;
    const double rh = ih * scale;
    const double cx = width() * 0.5;
    const double cy = height() * 0.5;
    return QRectF(cx - pan_u_ * rw, cy - pan_v_ * rh, rw, rh);
  }

  void rebuild_hit_targets(const QRectF& plate_rect) {
    hit_items_.clear();
    if (!index_) return;

    const bool collapse_causeway = (zoom_ < 1.85);
    std::vector<const AtlasRegion*> visible_causeway;
    for (const auto& r : index_->regions) {
      if (!r.has_uv) continue;
      if (undecided_only_ && !is_region_undecided(r)) continue;
      if (!region_matches_search(r, search_query_)) continue;
      if (collapse_causeway && is_causeway_member_id(r.id)) {
        visible_causeway.push_back(&r);
        continue;
      }
      DrawItem item;
      item.id = QString::fromStdString(r.id);
      const bool inferred = (r.placement_confidence == "inferred");
      item.label = (inferred ? QStringLiteral("~ ") : QString()) + QString::fromStdString(r.title);
      item.pos = QPointF(plate_rect.left() + r.world_u * plate_rect.width(),
                         plate_rect.top() + r.world_v * plate_rect.height());
      item.hit_rect = QRectF(item.pos.x() - 16, item.pos.y() - 16, 32, 32);
      item.placement_conf = r.placement_confidence;
      item.coord_conf = r.coord_confidence;
      hit_items_.push_back(std::move(item));
    }

    if (visible_causeway.size() >= 2) {
      double su = 0.0;
      double sv = 0.0;
      QStringList member_ids;
      for (const auto* r : visible_causeway) {
        su += r->world_u;
        sv += r->world_v;
        member_ids.push_back(QString::fromStdString(r->id));
      }
      su /= static_cast<double>(visible_causeway.size());
      sv /= static_cast<double>(visible_causeway.size());
      DrawItem cluster;
      cluster.id = QStringLiteral("causeway_island");
      cluster.label = QStringLiteral("Causeway Island (%1)").arg(visible_causeway.size());
      cluster.pos = QPointF(plate_rect.left() + su * plate_rect.width(),
                            plate_rect.top() + sv * plate_rect.height());
      cluster.hit_rect = QRectF(cluster.pos.x() - 20, cluster.pos.y() - 20, 40, 40);
      cluster.is_cluster = true;
      cluster.members = std::move(member_ids);
      cluster.placement_conf = "overseer";
      cluster.coord_conf = "drafted";
      hit_items_.push_back(std::move(cluster));
    } else {
      for (const auto* r : visible_causeway) {
        DrawItem item;
        item.id = QString::fromStdString(r->id);
        item.label = QString::fromStdString(r->title);
        item.pos = QPointF(plate_rect.left() + r->world_u * plate_rect.width(),
                           plate_rect.top() + r->world_v * plate_rect.height());
        item.hit_rect = QRectF(item.pos.x() - 16, item.pos.y() - 16, 32, 32);
        item.placement_conf = r->placement_confidence;
        item.coord_conf = r->coord_confidence;
        hit_items_.push_back(std::move(item));
      }
    }
  }

  void paint_marker(QPainter& p, const DrawItem& item,
                    std::vector<QRectF>& placed_labels) const {
    const bool selected = (!item.is_cluster && item.id == selected_pin_) ||
                          (item.is_cluster && item.members.contains(selected_pin_));
    const bool hovered = (item.id == hovered_id_);

    if (selected || hovered) {
      p.setBrush(Qt::NoBrush);
      p.setPen(QPen(selected ? QColor("#ffe29a") : QColor("#8ee2f7"), selected ? 2.6 : 1.8));
      p.drawEllipse(item.pos, item.is_cluster ? 20.0 : 15.0, item.is_cluster ? 20.0 : 15.0);
    }

    if (item.is_cluster) {
      p.setBrush(QColor("#2c1d12"));
      p.setPen(QPen(QColor("#48b6d4"), 2.0, Qt::DashLine));
      p.drawEllipse(item.pos, 15.0, 15.0);
      p.setPen(QColor("#f6d37b"));
      QFont f = font();
      f.setBold(true);
      f.setPointSize(10);
      p.setFont(f);
      p.drawText(QRectF(item.pos.x() - 14, item.pos.y() - 14, 28, 28), Qt::AlignCenter,
                 QString::number(item.members.size()));
    } else if (item.placement_conf == "inferred") {
      // Hatched amber diamond + dashed rim for inferred placements (e.g. Sovereign Sanctum).
      QPolygonF dia;
      dia << QPointF(item.pos.x(), item.pos.y() - 11)
          << QPointF(item.pos.x() + 11, item.pos.y())
          << QPointF(item.pos.x(), item.pos.y() + 11)
          << QPointF(item.pos.x() - 11, item.pos.y());
      p.setBrush(QBrush(QColor("#e38b3b"), Qt::BDiagPattern));
      p.setPen(QPen(QColor("#f7ba74"), 2.0, Qt::DashLine));
      p.drawPolygon(dia);
    } else if (item.placement_conf == "open" || item.placement_conf.empty()) {
      p.setBrush(QColor("#2d2220"));
      p.setPen(QPen(QColor("#c7b5a3"), 1.8, Qt::DotLine));
      p.drawEllipse(item.pos, 9.0, 9.0);
      p.setPen(QColor("#f0e2d0"));
      p.drawText(QRectF(item.pos.x() - 8, item.pos.y() - 8, 16, 16), Qt::AlignCenter, "?");
    } else {
      // Overseer / doc placement: solid gold pin; cyan dashed outer ring when coords drafted.
      if (item.coord_conf == "drafted") {
        p.setBrush(Qt::NoBrush);
        p.setPen(QPen(QColor("#48b6d4"), 1.6, Qt::DashLine));
        p.drawEllipse(item.pos, 12.0, 12.0);
      }
      p.setBrush(QColor("#d9a74a"));
      p.setPen(QPen(QColor("#1c120b"), 1.8));
      p.drawEllipse(item.pos, 8.0, 8.0);
    }

    // Label pill with greedy 4-slot AABB decluttering (bottom, top, right, left).
    QFont lf = font();
    lf.setPointSize(9);
    lf.setBold(selected || item.is_cluster);
    p.setFont(lf);
    const QFontMetrics fm(lf);
    const QRect text_box = fm.boundingRect(item.label);
    const double pw = text_box.width() + 12.0;
    const double ph = text_box.height() + 4.0;

    const std::array<QRectF, 4> candidates = {{
        QRectF(item.pos.x() - pw * 0.5, item.pos.y() + 16.0, pw, ph),
        QRectF(item.pos.x() - pw * 0.5, item.pos.y() - ph - 16.0, pw, ph),
        QRectF(item.pos.x() + 18.0, item.pos.y() - ph * 0.5, pw, ph),
        QRectF(item.pos.x() - pw - 18.0, item.pos.y() - ph * 0.5, pw, ph),
    }};
    QRectF pill = candidates[0];
    for (const auto& cand : candidates) {
      bool collides = false;
      for (const auto& prev : placed_labels) {
        if (cand.adjusted(-3, -2, 3, 2).intersects(prev)) {
          collides = true;
          break;
        }
      }
      if (!collides) {
        pill = cand;
        break;
      }
    }
    placed_labels.push_back(pill);

    p.setBrush(QColor(20, 13, 10, selected ? 235 : 205));
    p.setPen(QPen(selected ? QColor("#f6d37b") : QColor(120, 92, 68, 180), 1.0));
    p.drawRoundedRect(pill, 4.0, 4.0);
    p.setPen(QColor("#f4e8d8"));
    p.drawText(pill, Qt::AlignCenter, item.label);
  }

  void paint_legend(QPainter& p) const {
    const QRectF box(12, height() - 78, 372, 66);
    p.setBrush(QColor(20, 13, 10, 220));
    p.setPen(QPen(QColor("#463022"), 1.0));
    p.drawRoundedRect(box, 6, 6);
    QFont f = font();
    f.setPointSize(8);
    p.setFont(f);
    p.setPen(QColor("#f6d37b"));
    p.drawText(QRectF(box.left() + 10, box.top() + 6, box.width() - 20, 18),
               Qt::AlignVCenter, "● Overseer / Doc   ◌ Cyan dashed: Drafted coords");
    p.setPen(QColor("#f7ba74"));
    p.drawText(QRectF(box.left() + 10, box.top() + 24, box.width() - 20, 18),
               Qt::AlignVCenter, "◆ ~ Hatched amber: Inferred placement   ? Open");
    p.setPen(QColor("#b8a391"));
    p.drawText(QRectF(box.left() + 10, box.top() + 42, box.width() - 20, 18),
               Qt::AlignVCenter, "Click Causeway (3) for site list · Scroll zoom · Drag pan");
  }

  void paint_plate_guard_banner(QPainter& p) const {
    const QRectF card(width() * 0.5 - 240, height() * 0.5 - 56, 480, 112);
    p.setBrush(QColor("#2c1411"));
    p.setPen(QPen(QColor("#d15648"), 2.0));
    p.drawRoundedRect(card, 8, 8);
    QFont tf = font();
    tf.setBold(true);
    tf.setPointSize(11);
    p.setFont(tf);
    p.setPen(QColor("#ffd9d2"));
    p.drawText(QRectF(card.left() + 16, card.top() + 14, card.width() - 32, 24),
               Qt::AlignCenter, "Map Plate Unavailable / Guard Triggered");
    QFont bf = font();
    bf.setPointSize(9);
    p.setFont(bf);
    p.setPen(QColor("#e8c8c1"));
    p.drawText(QRectF(card.left() + 16, card.top() + 42, card.width() - 32, 58),
               Qt::AlignCenter | Qt::TextWordWrap,
               plate_error_.isEmpty() ? QStringLiteral("Waiting for validated /lore/index map plate...")
                                      : plate_error_);
  }

  const AtlasIndex* index_ = nullptr;
  QImage plate_image_;
  bool plate_valid_ = false;
  QString plate_error_;

  double zoom_ = 1.0;
  double pan_u_ = 0.5;
  double pan_v_ = 0.5;
  QString selected_pin_;
  QString hovered_id_;
  bool undecided_only_ = false;
  QString search_query_;

  bool dragging_ = false;
  bool moved_ = false;
  QPointF press_pos_;
  QPointF last_pos_;
  std::vector<DrawItem> hit_items_;

  QWidget* hud_ = nullptr;
  QLabel* zoom_lbl_ = nullptr;
};

// ===========================================================================
// Built-in §7 Relationship Graph panel (default view until lane D #265 slots in).
// ===========================================================================
class AtlasFallbackGraphView : public QWidget {
  Q_OBJECT

 public:
  explicit AtlasFallbackGraphView(QWidget* parent = nullptr) : QWidget(parent) {
    auto* lay = new QVBoxLayout(this);
    lay->setContentsMargins(10, 10, 10, 10);
    lay->setSpacing(8);

    summary_label_ = new QLabel("§7 Relationship Graph — waiting for /lore/index...", this);
    summary_label_->setWordWrap(true);
    QFont sf = summary_label_->font();
    sf.setBold(true);
    summary_label_->setFont(sf);
    lay->addWidget(summary_label_);

    auto* legend = new QLabel(
        "Solid edge = documented canon  ·  Dashed edge = inferred  ·  "
        "Click any row to inspect & focus on map",
        this);
    legend->setStyleSheet("color: #c2ae9b; font-size: 11px;");
    lay->addWidget(legend);

    edge_table_ = new QTableWidget(0, 5, this);
    edge_table_->setHorizontalHeaderLabels({"From", "Relationship", "To", "Style", "Source"});
    edge_table_->horizontalHeader()->setStretchLastSection(true);
    edge_table_->horizontalHeader()->setSectionResizeMode(0, QHeaderView::ResizeToContents);
    edge_table_->horizontalHeader()->setSectionResizeMode(1, QHeaderView::Stretch);
    edge_table_->horizontalHeader()->setSectionResizeMode(2, QHeaderView::ResizeToContents);
    edge_table_->horizontalHeader()->setSectionResizeMode(3, QHeaderView::ResizeToContents);
    edge_table_->setSelectionBehavior(QAbstractItemView::SelectRows);
    edge_table_->setSelectionMode(QAbstractItemView::SingleSelection);
    edge_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
    lay->addWidget(edge_table_, 1);

    connect(edge_table_, &QTableWidget::cellClicked, this, [this](int row, int col) {
      if (row < 0 || row >= static_cast<int>(row_endpoints_.size())) return;
      const auto& [from_id, to_id] = row_endpoints_[static_cast<size_t>(row)];
      const QString target = (col == 2 && !to_id.isEmpty()) ? to_id : from_id;
      if (!target.isEmpty()) emit entity_clicked(target);
    });
  }

  void set_index(const AtlasIndex* idx) {
    index_ = idx;
    rebuild();
  }

  void set_filters(const QString& query, bool undecided_only, bool show_mechanics) {
    query_ = normalize_q(query);
    undecided_only_ = undecided_only;
    show_mechanics_ = show_mechanics;
    rebuild();
  }

  void set_selected_entity(const QString& id) {
    selected_id_ = id;
    for (int r = 0; r < static_cast<int>(row_endpoints_.size()); ++r) {
      if (row_endpoints_[static_cast<size_t>(r)].first == id ||
          row_endpoints_[static_cast<size_t>(r)].second == id) {
        edge_table_->selectRow(r);
        return;
      }
    }
  }

  int visible_edge_count() const { return edge_table_->rowCount(); }

 signals:
  void entity_clicked(const QString& entity_id);

 private:
  QString display_node_name(const std::string& id) const {
    if (!index_) return QString::fromStdString(id);
    if (const auto* ch = find_character(*index_, id)) return QString::fromStdString(ch->name);
    if (const auto* n = find_graph_node(*index_, id)) return QString::fromStdString(n->display);
    return QString::fromStdString(id);
  }

  void rebuild() {
    edge_table_->setRowCount(0);
    row_endpoints_.clear();
    if (!index_) {
      summary_label_->setText("§7 Relationship Graph — no index loaded");
      return;
    }

    int shown = 0;
    for (const auto& e : index_->graph_edges) {
      if (undecided_only_ && e.style != "dashed") continue;
      if (!show_mechanics_ && is_mechanics_text(e.label)) continue;
      const QString from_name = display_node_name(e.from);
      const QString to_name = display_node_name(e.to);
      if (!query_.isEmpty()) {
        const bool hit = from_name.toLower().contains(query_) ||
                         to_name.toLower().contains(query_) ||
                         matches_query(query_, e.from) || matches_query(query_, e.to) ||
                         matches_query(query_, e.label);
        if (!hit) continue;
      }

      const int row = edge_table_->rowCount();
      edge_table_->insertRow(row);
      edge_table_->setItem(row, 0, new QTableWidgetItem(from_name));
      edge_table_->setItem(row, 1, new QTableWidgetItem(QString::fromStdString(e.label)));
      edge_table_->setItem(row, 2, new QTableWidgetItem(to_name));
      const QString style_lbl = (e.style == "dashed")
                                    ? QStringLiteral("dashed (inferred)")
                                    : (e.style.empty() ? QStringLiteral("?")
                                                       : QString::fromStdString(e.style));
      edge_table_->setItem(row, 3, new QTableWidgetItem(style_lbl));
      edge_table_->setItem(
          row, 4, new QTableWidgetItem(QString::fromStdString(format_source_summary(e.source))));
      row_endpoints_.push_back(
          {QString::fromStdString(e.from), QString::fromStdString(e.to)});
      ++shown;
    }

    summary_label_->setText(
        QStringLiteral("§7 Relationship Graph — %1 nodes · %2/%3 edges shown · %4 factions")
            .arg(index_->graph_nodes.size())
            .arg(shown)
            .arg(index_->graph_edges.size())
            .arg(index_->factions.size()));
  }

  const AtlasIndex* index_ = nullptr;
  QString query_;
  bool undecided_only_ = false;
  bool show_mechanics_ = false;
  QString selected_id_;
  QLabel* summary_label_ = nullptr;
  QTableWidget* edge_table_ = nullptr;
  std::vector<std::pair<QString, QString>> row_endpoints_;
};

// ===========================================================================
// AtlasWidget implementation
// ===========================================================================
AtlasWidget::AtlasWidget(QWidget* parent) : QWidget(parent) {
  build_ui();
  restore_persisted_filters();
  sync_toolbar_state();
  refresh_inspector();
}

void AtlasWidget::build_ui() {
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(10, 8, 10, 10);
  root->setSpacing(8);

  // Shared ScreenStatusStrip (#252): Loading / Empty / Error / Recover.
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this]() { reload(); });
  root->addWidget(status_strip_);

  // Compact top toolbar.
  auto* bar = new QHBoxLayout();
  bar->setSpacing(8);

  map_view_btn_ = new QPushButton("Map", this);
  map_view_btn_->setCheckable(true);
  map_view_btn_->setChecked(true);
  map_view_btn_->setToolTip("Show world map view (M)");
  connect(map_view_btn_, &QPushButton::clicked, this,
          [this]() { set_view_mode(AtlasViewMode::Map); });
  bar->addWidget(map_view_btn_);

  graph_view_btn_ = new QPushButton("Relationship Graph", this);
  graph_view_btn_->setCheckable(true);
  graph_view_btn_->setToolTip("Show §7 Relationship Graph view (M)");
  connect(graph_view_btn_, &QPushButton::clicked, this,
          [this]() { set_view_mode(AtlasViewMode::Graph); });
  bar->addWidget(graph_view_btn_);

  search_edit_ = new QLineEdit(this);
  search_edit_->setPlaceholderText("Filter pins, characters, factions, edges...");
  search_edit_->setClearButtonEnabled(true);
  connect(search_edit_, &QLineEdit::textChanged, this, [this](const QString& q) {
    if (!restoring_filters_) {
      rp::dashboard::common::LayoutStore::save_filter_string(kScreenId, "search", q);
    }
#if defined(RP_ATLAS_HAS_MAP_WIDGET) && RP_ATLAS_HAS_MAP_WIDGET
    if (map_widget_) map_widget_->set_search_query(q);
#else
    if (fallback_map_) fallback_map_->set_search_query(q);
#endif
    sync_graph_filters();
    refresh_directory();
  });
  bar->addWidget(search_edit_, 1);

  undecided_check_ = new QCheckBox("Undecided only (U)", this);
  undecided_check_->setToolTip(
      "Show only pins and characters with inferred/open placement, drafted coords, or untyped links");
  connect(undecided_check_, &QCheckBox::toggled, this,
          [this](bool on) { set_undecided_only(on); });
  bar->addWidget(undecided_check_);

  mechanics_check_ = new QCheckBox("Show GDD / Mechanics (G)", this);
  mechanics_check_->setChecked(false);  // Roadmap Rule 4: default OFF.
  mechanics_check_->setToolTip(
      "Reveal GDD mechanics notes ([H], stage numbers, raw UVs, plate SHA-256). Off by default.");
  connect(mechanics_check_, &QCheckBox::toggled, this,
          [this](bool on) { set_show_mechanics(on); });
  bar->addWidget(mechanics_check_);

  causeway_btn_ = new QPushButton("Causeway (3)", this);
  causeway_btn_->setToolTip("Open Causeway Island (3) site click list");
  connect(causeway_btn_, &QPushButton::clicked, this, [this]() { open_causeway_cluster_list(); });
  bar->addWidget(causeway_btn_);

  reload_btn_ = new QPushButton("Reload", this);
  reload_btn_->setToolTip("Fetch latest /lore/index from the control server (F5)");
  connect(reload_btn_, &QPushButton::clicked, this, [this]() { reload(); });
  bar->addWidget(reload_btn_);

  root->addLayout(bar);

  // Main splitter: left Map/Graph stack + right Click / Inspector Panel.
  main_splitter_ = new QSplitter(Qt::Horizontal, this);

  view_stack_ = new QStackedWidget(main_splitter_);
#if defined(RP_ATLAS_HAS_MAP_WIDGET) && RP_ATLAS_HAS_MAP_WIDGET
  map_widget_ = new rp::dashboard::atlas::AtlasMapWidget(view_stack_);
  connect(map_widget_, &rp::dashboard::atlas::AtlasMapWidget::pin_clicked, this,
          [this](const QString& pin_id) { select_pin(pin_id, false); });
  connect(map_widget_, &rp::dashboard::atlas::AtlasMapWidget::cluster_clicked, this,
          [this](const QString&, const QStringList& members) {
            open_causeway_cluster_list(members);
          });
  connect(map_widget_, &rp::dashboard::atlas::AtlasMapWidget::plate_validation_changed, this,
          [this](bool ok, const QString& msg) {
            if (!ok && status_cb_) status_cb_(msg.toStdString());
          });
  view_stack_->addWidget(map_widget_);
#else
  fallback_map_ = new AtlasFallbackMapCanvas(view_stack_);
  connect(fallback_map_, &AtlasFallbackMapCanvas::pin_clicked, this,
          [this](const QString& pin_id) { select_pin(pin_id, false); });
  connect(fallback_map_, &AtlasFallbackMapCanvas::cluster_clicked, this,
          [this](const QString&, const QStringList& members) {
            open_causeway_cluster_list(members);
          });
  view_stack_->addWidget(fallback_map_);
#endif

  graph_host_ = new QWidget(view_stack_);
  graph_host_layout_ = new QVBoxLayout(graph_host_);
  graph_host_layout_->setContentsMargins(0, 0, 0, 0);
  fallback_graph_ = new AtlasFallbackGraphView(graph_host_);
  connect(fallback_graph_, &AtlasFallbackGraphView::entity_clicked, this,
          [this](const QString& id) { on_graph_entity_clicked(id); });
  graph_host_layout_->addWidget(fallback_graph_);
#if defined(RP_ATLAS_HAS_GRAPH_WIDGET) && RP_ATLAS_HAS_GRAPH_WIDGET
  graph_widget_ = new rp::dashboard::atlas_graph::AtlasGraphWidget(graph_host_);
  connect(graph_widget_, &rp::dashboard::atlas_graph::AtlasGraphWidget::entity_clicked, this,
          [this](const QString& id) { on_graph_entity_clicked(id); });
  set_graph_widget(graph_widget_);
#endif
  view_stack_->addWidget(graph_host_);

  // Right Click / Inspector Panel inside a scroll area.
  inspector_scroll_ = new QScrollArea(main_splitter_);
  inspector_scroll_->setWidgetResizable(true);
  inspector_scroll_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  inspector_scroll_->setMinimumWidth(380);
  auto* right_content = new QWidget(inspector_scroll_);
  auto* right_lay = new QVBoxLayout(right_content);
  right_lay->setContentsMargins(10, 8, 10, 12);
  right_lay->setSpacing(10);

  // 1. Causeway Island (3) click list (shown on Causeway cluster click).
  causeway_group_ = new QGroupBox("Causeway Island (3) — Select a Site", right_content);
  auto* cw_outer = new QVBoxLayout(causeway_group_);
  cw_outer->setSpacing(6);
  auto* cw_hdr = new QHBoxLayout();
  auto* cw_note = new QLabel("Click a site to inspect its canon & focus it on the map:", causeway_group_);
  cw_note->setWordWrap(true);
  auto* cw_close = new QPushButton("Hide", causeway_group_);
  cw_close->setFixedWidth(56);
  connect(cw_close, &QPushButton::clicked, this, [this]() { close_causeway_cluster_list(); });
  cw_hdr->addWidget(cw_note, 1);
  cw_hdr->addWidget(cw_close);
  cw_outer->addLayout(cw_hdr);
  causeway_list_layout_ = new QVBoxLayout();
  causeway_list_layout_->setSpacing(6);
  cw_outer->addLayout(causeway_list_layout_);
  causeway_group_->hide();
  right_lay->addWidget(causeway_group_);

  // 2. Main Entity Inspector Card.
  inspector_card_ = new QFrame(right_content);
  inspector_card_->setFrameShape(QFrame::StyledPanel);
  auto* card_lay = new QVBoxLayout(inspector_card_);
  card_lay->setContentsMargins(10, 10, 10, 10);
  card_lay->setSpacing(8);

  auto* title_row = new QHBoxLayout();
  title_label_ = new QLabel("Select a pin or character", inspector_card_);
  QFont tf = title_label_->font();
  tf.setPointSize(tf.pointSize() + 3);
  tf.setBold(true);
  title_label_->setFont(tf);
  title_label_->setWordWrap(true);
  title_row->addWidget(title_label_, 1);

  kind_chip_ = new QLabel("", inspector_card_);
  kind_chip_->hide();
  title_row->addWidget(kind_chip_);
  card_lay->addLayout(title_row);

  auto* conf_row = new QHBoxLayout();
  conf_row->setSpacing(6);
  primary_conf_chip_ = new QLabel("", inspector_card_);
  primary_conf_chip_->hide();
  secondary_conf_chip_ = new QLabel("", inspector_card_);
  secondary_conf_chip_->hide();
  conf_row->addWidget(primary_conf_chip_);
  conf_row->addWidget(secondary_conf_chip_);
  conf_row->addStretch(1);
  card_lay->addLayout(conf_row);

  deeplink_btn_ = new QPushButton("", inspector_card_);
  deeplink_btn_->setFlat(true);
  deeplink_btn_->setCursor(Qt::PointingHandCursor);
  deeplink_btn_->setStyleSheet(
      "QPushButton { text-align: left; color: #8ee2f7; background: transparent; "
      "padding: 0; font-family: monospace; font-size: 11px; }"
      "QPushButton:hover { text-decoration: underline; }");
  deeplink_btn_->setToolTip("Click to copy deep link URI to clipboard");
  deeplink_btn_->hide();
  connect(deeplink_btn_, &QPushButton::clicked, this, [this]() {
    const QString uri = active_deep_link();
    if (!uri.isEmpty()) {
      if (auto* cb = QApplication::clipboard()) cb->setText(uri);
      if (status_cb_) status_cb_("Copied deep link: " + uri.toStdString());
    }
  });
  card_lay->addWidget(deeplink_btn_);

  description_label_ = new QLabel(
      "Click any pin on the map, click Causeway Island (3), or press Ctrl+K to jump to a pin or character.",
      inspector_card_);
  description_label_->setWordWrap(true);
  card_lay->addWidget(description_label_);

  right_lay->addWidget(inspector_card_);

  // 3. Typed Character / Region Links section.
  links_group_ = new QGroupBox("Typed Links", right_content);
  links_layout_ = new QVBoxLayout(links_group_);
  links_layout_->setSpacing(5);
  links_group_->hide();
  right_lay->addWidget(links_group_);

  // 4. Connected §7 Relationships.
  edges_group_ = new QGroupBox("§7 Relationships", right_content);
  edges_layout_ = new QVBoxLayout(edges_group_);
  edges_layout_->setSpacing(5);
  edges_group_->hide();
  right_lay->addWidget(edges_group_);

  // 5. GDD / Mechanics box (hidden while show_mechanics_ == false, Roadmap Rule 4).
  mechanics_group_ = new QGroupBox("GDD / Mechanics (Toggle G)", right_content);
  auto* mech_lay = new QVBoxLayout(mechanics_group_);
  mechanics_body_ = new QLabel("", mechanics_group_);
  mechanics_body_->setWordWrap(true);
  mech_lay->addWidget(mechanics_body_);
  mechanics_group_->hide();
  right_lay->addWidget(mechanics_group_);

  // 6. Source citation + Open source button.
  source_group_ = new QGroupBox("Source Citation", right_content);
  auto* src_lay = new QVBoxLayout(source_group_);
  src_lay->setSpacing(6);
  source_text_label_ = new QLabel("?", source_group_);
  source_text_label_->setWordWrap(true);
  src_lay->addWidget(source_text_label_);
  open_source_btn_ = new QPushButton("Open source (O)", source_group_);
  open_source_btn_->setToolTip("Open the cited markdown file at its source line (read-only)");
  connect(open_source_btn_, &QPushButton::clicked, this, [this]() { open_selected_source(true); });
  src_lay->addWidget(open_source_btn_);
  source_group_->hide();
  right_lay->addWidget(source_group_);

  // 7. Quick Directory (matching regions & characters).
  directory_group_ = new QGroupBox("Atlas Directory", right_content);
  auto* dir_lay = new QVBoxLayout(directory_group_);
  directory_list_ = new QListWidget(directory_group_);
  directory_list_->setMaximumHeight(200);
  connect(directory_list_, &QListWidget::itemClicked, this, [this](QListWidgetItem* item) {
    if (!item) return;
    const QString kind = item->data(Qt::UserRole).toString();
    const QString id = item->data(Qt::UserRole + 1).toString();
    if (kind == "pin") {
      select_pin(id, true);
    } else if (kind == "who") {
      select_character(id, true);
    } else if (kind == "faction") {
      select_faction(id);
    }
  });
  dir_lay->addWidget(directory_list_);
  right_lay->addWidget(directory_group_);

  right_lay->addStretch(1);
  inspector_scroll_->setWidget(right_content);

  main_splitter_->addWidget(view_stack_);
  main_splitter_->addWidget(inspector_scroll_);
  main_splitter_->setStretchFactor(0, 3);
  main_splitter_->setStretchFactor(1, 1);
  rp::dashboard::common::LayoutStore::bind_splitter(kScreenId, "main_splitter", main_splitter_,
                                                    {820, 420});
  root->addWidget(main_splitter_, 1);

  // Local keyboard shortcuts matching AtlasScreen::shortcuts() (skip when typing in a QLineEdit).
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
}

void AtlasWidget::restore_persisted_filters() {
  restoring_filters_ = true;
  const QString saved_view =
      rp::dashboard::common::LayoutStore::load_filter_string(kScreenId, "view", "map");
  view_mode_ = (saved_view.toLower() == "graph") ? AtlasViewMode::Graph : AtlasViewMode::Map;
  undecided_only_ =
      rp::dashboard::common::LayoutStore::load_filter_bool(kScreenId, "undecided_only", false);
  // Roadmap Rule 4: Show GDD / Mechanics ALWAYS starts OFF on fresh launch unless explicitly set.
  show_mechanics_ =
      rp::dashboard::common::LayoutStore::load_filter_bool(kScreenId, "show_mechanics", false);
  const QString saved_search =
      rp::dashboard::common::LayoutStore::load_filter_string(kScreenId, "search", "");
  if (search_edit_) search_edit_->setText(saved_search);
  if (undecided_check_) undecided_check_->setChecked(undecided_only_);
  if (mechanics_check_) mechanics_check_->setChecked(show_mechanics_);
  restoring_filters_ = false;
}

void AtlasWidget::sync_toolbar_state() {
  if (map_view_btn_) map_view_btn_->setChecked(view_mode_ == AtlasViewMode::Map);
  if (graph_view_btn_) graph_view_btn_->setChecked(view_mode_ == AtlasViewMode::Graph);
  if (view_stack_) view_stack_->setCurrentIndex(view_mode_ == AtlasViewMode::Graph ? 1 : 0);
}

void AtlasWidget::set_repo_root(std::filesystem::path repo_root) {
  repo_root_ = std::move(repo_root);
  if (index_loaded_) resolve_and_load_plate();
}

void AtlasWidget::set_graph_widget(QWidget* graph_widget) {
  if (!graph_host_layout_ || graph_widget == custom_graph_widget_) return;
  if (custom_graph_widget_) {
    graph_host_layout_->removeWidget(custom_graph_widget_);
    custom_graph_widget_->hide();
  }
  custom_graph_widget_ = graph_widget;
  if (custom_graph_widget_) {
    if (fallback_graph_) fallback_graph_->hide();
    custom_graph_widget_->setParent(graph_host_);
    graph_host_layout_->addWidget(custom_graph_widget_);
    custom_graph_widget_->show();
  } else if (fallback_graph_) {
    fallback_graph_->show();
  }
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
  apply_pending_navigation();
  refresh_inspector();
  return true;
}

void AtlasWidget::apply_index_to_views() {
#if defined(RP_ATLAS_HAS_MAP_WIDGET) && RP_ATLAS_HAS_MAP_WIDGET
  if (map_widget_) {
    map_widget_->set_index_json(index_.raw_json);
    map_widget_->set_undecided_only(undecided_only_);
    map_widget_->set_search_query(search_query());
  }
#else
  if (fallback_map_) {
    fallback_map_->set_index(&index_);
    fallback_map_->set_undecided_only(undecided_only_);
    fallback_map_->set_search_query(search_query());
  }
#endif
  if (fallback_graph_) {
    fallback_graph_->set_index(&index_);
    fallback_graph_->set_filters(search_query(), undecided_only_, show_mechanics_);
  }
#if defined(RP_ATLAS_HAS_GRAPH_WIDGET) && RP_ATLAS_HAS_GRAPH_WIDGET
  if (graph_widget_) {
    graph_widget_->set_index(&index_);
    graph_widget_->set_filters(search_query(), undecided_only_, show_mechanics_);
  }
#endif
}

void AtlasWidget::sync_graph_filters() {
  const QString q = search_query();
  if (fallback_graph_) fallback_graph_->set_filters(q, undecided_only_, show_mechanics_);
#if defined(RP_ATLAS_HAS_GRAPH_WIDGET) && RP_ATLAS_HAS_GRAPH_WIDGET
  if (graph_widget_) graph_widget_->set_filters(q, undecided_only_, show_mechanics_);
#endif
}

void AtlasWidget::sync_graph_selection() {
  if (fallback_graph_) fallback_graph_->set_selected_entity(selected_id_);
#if defined(RP_ATLAS_HAS_GRAPH_WIDGET) && RP_ATLAS_HAS_GRAPH_WIDGET
  if (graph_widget_) graph_widget_->set_selected_entity(selected_id_);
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
#if defined(RP_ATLAS_HAS_MAP_WIDGET) && RP_ATLAS_HAS_MAP_WIDGET
  if (map_widget_ && !plate_file.isEmpty()) {
    map_widget_->set_plate_path_async(plate_file);
  }
#else
  if (fallback_map_) {
    fallback_map_->load_plate(plate_file, index_.plate);
  }
#endif
}

void AtlasWidget::apply_navigation(const rp::dashboard::NavigationRequest& request) {
  const AtlasRoute route = parse_atlas_route(request);
  if (request.params.count("view")) {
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
  selection_kind_ = SelectionKind::Region;
  selected_id_ = QString::fromStdString(r->id);
  if (!is_causeway_member_id(r->id)) {
    close_causeway_cluster_list();
  }

#if defined(RP_ATLAS_HAS_MAP_WIDGET) && RP_ATLAS_HAS_MAP_WIDGET
  if (map_widget_) {
    map_widget_->set_selected_pin(selected_id_);
    if (focus_map) map_widget_->focus_pin(selected_id_);
  }
#else
  if (fallback_map_) {
    fallback_map_->set_selected_pin(selected_id_);
    if (focus_map) fallback_map_->focus_pin(selected_id_);
  }
#endif
  sync_graph_selection();
  refresh_inspector();
  emit selection_changed(QStringLiteral("pin"), selected_id_);
  return true;
}

bool AtlasWidget::select_character(const QString& who_id, bool focus_map) {
  const auto* ch = find_character(index_, who_id.toStdString());
  if (!ch) return false;
  selection_kind_ = SelectionKind::Character;
  selected_id_ = QString::fromStdString(ch->id);
  close_causeway_cluster_list();

  const auto linked = regions_for_character(index_, ch->id);
  const QString first_region =
      linked.empty() ? QString() : QString::fromStdString(linked.front().region_id);

#if defined(RP_ATLAS_HAS_MAP_WIDGET) && RP_ATLAS_HAS_MAP_WIDGET
  if (map_widget_) {
    map_widget_->set_selected_pin(first_region);
    if (focus_map) map_widget_->focus_character(selected_id_);
  }
#else
  if (fallback_map_) {
    fallback_map_->set_selected_pin(first_region);
    if (focus_map && !first_region.isEmpty()) fallback_map_->focus_pin(first_region, 2.0);
  }
#endif
  sync_graph_selection();
  refresh_inspector();
  emit selection_changed(QStringLiteral("who"), selected_id_);
  return true;
}

bool AtlasWidget::select_faction(const QString& faction_id) {
  const auto* fac = find_faction(index_, faction_id.toStdString());
  if (!fac) return false;
  selection_kind_ = SelectionKind::Faction;
  selected_id_ = QString::fromStdString(fac->id);
  close_causeway_cluster_list();
  sync_graph_selection();
  refresh_inspector();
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
        "color: #f4e8d8; border: 1px solid #593e2e; border-radius: 5px; }"
        "QPushButton:hover { background: #3b281d; border-color: #d9a74a; }");
    const QString rid = QString::fromStdString(r->id);
    connect(btn, &QPushButton::clicked, this, [this, rid]() { select_pin(rid, true); });
    causeway_list_layout_->addWidget(btn);
  }
  if (members.empty()) {
    causeway_list_layout_->addWidget(
        new QLabel("No Causeway Island sites loaded in current index.", causeway_group_));
  }
}

void AtlasWidget::set_view_mode(AtlasViewMode mode) {
  view_mode_ = mode;
  sync_toolbar_state();
  if (!restoring_filters_) {
    rp::dashboard::common::LayoutStore::save_filter_string(
        kScreenId, "view", mode == AtlasViewMode::Graph ? QStringLiteral("graph") : QStringLiteral("map"));
  }
}

void AtlasWidget::set_undecided_only(bool enabled) {
  undecided_only_ = enabled;
  if (undecided_check_ && undecided_check_->isChecked() != enabled) {
    undecided_check_->setChecked(enabled);
  }
  if (!restoring_filters_) {
    rp::dashboard::common::LayoutStore::save_filter_bool(kScreenId, "undecided_only", enabled);
  }
#if defined(RP_ATLAS_HAS_MAP_WIDGET) && RP_ATLAS_HAS_MAP_WIDGET
  if (map_widget_) map_widget_->set_undecided_only(enabled);
#else
  if (fallback_map_) fallback_map_->set_undecided_only(enabled);
#endif
  sync_graph_filters();
  refresh_directory();
}

void AtlasWidget::set_show_mechanics(bool enabled) {
  show_mechanics_ = enabled;
  if (mechanics_check_ && mechanics_check_->isChecked() != enabled) {
    mechanics_check_->setChecked(enabled);
  }
  if (!restoring_filters_) {
    rp::dashboard::common::LayoutStore::save_filter_bool(kScreenId, "show_mechanics", enabled);
  }
  sync_graph_filters();
  refresh_inspector();
}

void AtlasWidget::set_search_query(const QString& query) {
  if (search_edit_) search_edit_->setText(query);
}

QString AtlasWidget::search_query() const {
  return search_edit_ ? search_edit_->text() : QString();
}

void AtlasWidget::zoom_in() {
  if (view_mode_ == AtlasViewMode::Graph) {
#if defined(RP_ATLAS_HAS_GRAPH_WIDGET) && RP_ATLAS_HAS_GRAPH_WIDGET
    if (graph_widget_) {
      graph_widget_->zoom_in();
      return;
    }
#endif
  }
#if defined(RP_ATLAS_HAS_MAP_WIDGET) && RP_ATLAS_HAS_MAP_WIDGET
  if (map_widget_) map_widget_->zoom_in();
#else
  if (fallback_map_) fallback_map_->zoom_in();
#endif
}

void AtlasWidget::zoom_out() {
  if (view_mode_ == AtlasViewMode::Graph) {
#if defined(RP_ATLAS_HAS_GRAPH_WIDGET) && RP_ATLAS_HAS_GRAPH_WIDGET
    if (graph_widget_) {
      graph_widget_->zoom_out();
      return;
    }
#endif
  }
#if defined(RP_ATLAS_HAS_MAP_WIDGET) && RP_ATLAS_HAS_MAP_WIDGET
  if (map_widget_) map_widget_->zoom_out();
#else
  if (fallback_map_) fallback_map_->zoom_out();
#endif
}

void AtlasWidget::fit_map() {
  if (view_mode_ == AtlasViewMode::Graph) {
#if defined(RP_ATLAS_HAS_GRAPH_WIDGET) && RP_ATLAS_HAS_GRAPH_WIDGET
    if (graph_widget_) {
      graph_widget_->fit_to_window();
      return;
    }
#endif
  }
#if defined(RP_ATLAS_HAS_MAP_WIDGET) && RP_ATLAS_HAS_MAP_WIDGET
  if (map_widget_) map_widget_->fit_to_window();
#else
  if (fallback_map_) fallback_map_->fit_to_window();
#endif
}

void AtlasWidget::reset_layout() {
  restoring_filters_ = true;
  if (main_splitter_) main_splitter_->setSizes({820, 420});
  if (search_edit_) search_edit_->clear();
  undecided_only_ = false;
  show_mechanics_ = false;
  view_mode_ = AtlasViewMode::Map;
  if (undecided_check_) undecided_check_->setChecked(false);
  if (mechanics_check_) mechanics_check_->setChecked(false);
  restoring_filters_ = false;

  sync_toolbar_state();
#if defined(RP_ATLAS_HAS_MAP_WIDGET) && RP_ATLAS_HAS_MAP_WIDGET
  if (map_widget_) {
    map_widget_->set_undecided_only(false);
    map_widget_->set_search_query({});
    map_widget_->fit_to_window();
  }
#else
  if (fallback_map_) {
    fallback_map_->set_undecided_only(false);
    fallback_map_->set_search_query({});
    fallback_map_->fit_to_window();
  }
#endif
  if (fallback_graph_) fallback_graph_->set_filters({}, false, false);
#if defined(RP_ATLAS_HAS_GRAPH_WIDGET) && RP_ATLAS_HAS_GRAPH_WIDGET
  if (graph_widget_) {
    graph_widget_->set_filters({}, false, false);
    graph_widget_->fit_to_window();
  }
#endif
  refresh_directory();
  refresh_inspector();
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

SourceRef AtlasWidget::primary_source_for_selection() const {
  if (selection_kind_ == SelectionKind::Region) {
    if (const auto* r = find_region(index_, selected_id_.toStdString())) {
      if (!r->source.file.empty()) return r->source;
      // If the region's own source is a chat/draft note (no file), check if any linked
      // character citation provides a concrete repo file while still keeping raw_text!
      return r->source;
    }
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
  // Fallback for regions whose own source is e.g. "overseer (chat 2026-11-28)" without a file:
  // open the first linked character's cited markdown file if available, else world_map.json.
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
  auto* ext_btn = new QPushButton("Open in external editor", dlg);
  connect(ext_btn, &QPushButton::clicked, dlg, [abs_path]() {
    QDesktopServices::openUrl(QUrl::fromLocalFile(QString::fromStdString(abs_path.string())));
  });
  auto* close_btn = new QPushButton("Close", dlg);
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

void AtlasWidget::refresh_inspector() {
  clear_layout(links_layout_);
  clear_layout(edges_layout_);

  if (selection_kind_ == SelectionKind::None || selected_id_.isEmpty()) {
    title_label_->setText("Select a pin or character");
    kind_chip_->hide();
    primary_conf_chip_->hide();
    secondary_conf_chip_->hide();
    deeplink_btn_->hide();
    description_label_->setText(
        "Click any pin on the map, click Causeway Island (3), or press Ctrl+K to jump to a pin or character.");
    links_group_->hide();
    edges_group_->hide();
    mechanics_group_->hide();
    source_group_->hide();
    return;
  }

  deeplink_btn_->setText(active_deep_link());
  deeplink_btn_->show();

  if (selection_kind_ == SelectionKind::Region) {
    const auto* r = find_region(index_, selected_id_.toStdString());
    if (!r) return;
    title_label_->setText(QString::fromStdString(r->title));
    kind_chip_->setText("Region");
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

    description_label_->setText(r->description.empty()
                                    ? QStringLiteral("? (no description recorded in lore docs)")
                                    : QString::fromStdString(r->description));

    // Typed character links (never invent role: missing role renders as "?").
    links_group_->setTitle(QStringLiteral("Typed Character Links (%1)").arg(r->characters.size()));
    if (r->characters.empty()) {
      links_layout_->addWidget(new QLabel("No linked characters recorded.", links_group_));
    } else {
      for (const auto& cl : r->characters) {
        const auto* ch = find_character(index_, cl.character_id);
        const QString cname =
            ch ? QString::fromStdString(ch->name) : QString::fromStdString(cl.character_id);
        const QString role = QString::fromStdString(display_role(cl.role));
        const QString conf = QString::fromStdString(display_confidence(cl.confidence));
        auto* btn = new QPushButton(
            QStringLiteral("%1   [%2]   (%3)").arg(cname, role, conf), links_group_);
        btn->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
        btn->setCursor(Qt::PointingHandCursor);
        btn->setToolTip(QString::fromStdString(format_source_summary(cl.source)));
        btn->setStyleSheet(
            "QPushButton { text-align: left; padding: 5px 8px; background: #241913; "
            "color: #f0e2d0; border: 1px solid #4d3627; border-radius: 4px; }"
            "QPushButton:hover { background: #36241b; border-color: #d9a74a; }");
        const QString cid = QString::fromStdString(cl.character_id);
        connect(btn, &QPushButton::clicked, this, [this, cid]() { select_character(cid, true); });
        links_layout_->addWidget(btn);
      }
    }
    links_group_->show();

    // §7 edges touching linked characters (compact cross-reference).
    QSet<QString> seen_edges;
    int edge_count = 0;
    for (const auto& cl : r->characters) {
      for (const auto* e : edges_for_entity(index_, cl.character_id)) {
        if (!show_mechanics_ && is_mechanics_text(e->label)) continue;
        const QString ek = QString::fromStdString(e->id + e->from + e->to);
        if (seen_edges.contains(ek)) continue;
        seen_edges.insert(ek);
        const auto* from_c = find_character(index_, e->from);
        const auto* to_c = find_character(index_, e->to);
        const QString txt = QStringLiteral("%1 → %2: %3 [%4]")
                                .arg(from_c ? QString::fromStdString(from_c->name)
                                            : QString::fromStdString(e->from),
                                     to_c ? QString::fromStdString(to_c->name)
                                          : QString::fromStdString(e->to),
                                     QString::fromStdString(e->label),
                                     QString::fromStdString(e->style.empty() ? "?" : e->style));
        auto* lbl = new QLabel(txt, edges_group_);
        lbl->setWordWrap(true);
        edges_layout_->addWidget(lbl);
        if (++edge_count >= 6) break;
      }
      if (edge_count >= 6) break;
    }
    edges_group_->setVisible(edge_count > 0);

    // GDD / Mechanics (hidden unless show_mechanics_ == true).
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
    source_group_->show();
    return;
  }

  if (selection_kind_ == SelectionKind::Character) {
    const auto* ch = find_character(index_, selected_id_.toStdString());
    if (!ch) return;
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

    QStringList desc_lines;
    if (!ch->lore.quote.empty()) desc_lines << QString::fromStdString(ch->lore.quote);
    if (!ch->brief.quote.empty() && ch->brief.quote != ch->lore.quote) {
      desc_lines << QString::fromStdString(ch->brief.quote);
    }
    if (!ch->aliases.empty()) {
      QStringList al;
      for (const auto& a : ch->aliases) al << QString::fromStdString(a);
      desc_lines << QStringLiteral("Aliases: %1").arg(al.join(", "));
    }
    description_label_->setText(desc_lines.isEmpty() ? QStringLiteral("?")
                                                     : desc_lines.join("\n"));

    // Linked Regions.
    const auto regs = regions_for_character(index_, ch->id);
    links_group_->setTitle(QStringLiteral("Linked Regions (%1)").arg(regs.size()));
    if (regs.empty()) {
      links_layout_->addWidget(new QLabel("No linked map regions recorded (?)", links_group_));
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
            "QPushButton { text-align: left; padding: 5px 8px; background: #241913; "
            "color: #f0e2d0; border: 1px solid #4d3627; border-radius: 4px; }"
            "QPushButton:hover { background: #36241b; border-color: #d9a74a; }");
        const QString rid = QString::fromStdString(rl.region_id);
        connect(btn, &QPushButton::clicked, this, [this, rid]() { select_pin(rid, true); });
        links_layout_->addWidget(btn);
      }
    }
    links_group_->show();

    // §7 Relationships for this character.
    const auto edges = edges_for_entity(index_, ch->id);
    int shown_edges = 0;
    for (const auto* e : edges) {
      if (!show_mechanics_ && is_mechanics_text(e->label)) continue;
      const bool outgoing = (e->from == ch->id);
      const std::string peer_id = outgoing ? e->to : e->from;
      const auto* peer = find_character(index_, peer_id);
      const QString peer_name =
          peer ? QString::fromStdString(peer->name) : QString::fromStdString(peer_id);
      const QString arrow = outgoing ? QStringLiteral("→") : QStringLiteral("←");
      const QString style_tag =
          (e->style == "dashed") ? QStringLiteral("inferred") : QString::fromStdString(e->style);
      auto* btn = new QPushButton(
          QStringLiteral("%1 %2: %3  [%4]")
              .arg(arrow, peer_name, QString::fromStdString(e->label), style_tag),
          edges_group_);
      btn->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
      btn->setCursor(Qt::PointingHandCursor);
      btn->setStyleSheet(
          "QPushButton { text-align: left; padding: 4px 8px; background: #1e1612; "
          "color: #ead8c5; border: 1px solid #463022; border-radius: 4px; }"
          "QPushButton:hover { border-color: #d9a74a; }");
      const QString pid = QString::fromStdString(peer_id);
      connect(btn, &QPushButton::clicked, this, [this, pid]() { select_character(pid, true); });
      edges_layout_->addWidget(btn);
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
      mechanics_body_->setText(mech.join("\n"));
      mechanics_group_->show();
    } else {
      mechanics_group_->hide();
    }

    QStringList sources;
    if (!ch->lore.empty()) {
      sources << QStringLiteral("Lore: %1").arg(QString::fromStdString(format_source_summary(ch->lore)));
    }
    if (!ch->brief.empty()) {
      sources << QStringLiteral("Brief: %1").arg(QString::fromStdString(format_source_summary(ch->brief)));
    }
    if (sources.isEmpty()) sources << "?";
    source_text_label_->setText(sources.join("\n"));
    source_group_->show();
    return;
  }

  if (selection_kind_ == SelectionKind::Faction) {
    const auto* fac = find_faction(index_, selected_id_.toStdString());
    if (!fac) return;
    title_label_->setText(QString::fromStdString(fac->name));
    kind_chip_->setText("Faction");
    kind_chip_->setStyleSheet(chip_style("#26291a", "#d9e89b", "#7c8c3d"));
    kind_chip_->show();
    primary_conf_chip_->setText(
        QStringLiteral("Confidence: %1")
            .arg(QString::fromStdString(display_confidence(fac->confidence))));
    primary_conf_chip_->setStyleSheet(confidence_chip_style(fac->confidence));
    primary_conf_chip_->show();
    secondary_conf_chip_->hide();
    description_label_->setText(fac->source.quote.empty()
                                    ? QStringLiteral("?")
                                    : QString::fromStdString(fac->source.quote));

    links_group_->setTitle(QStringLiteral("Members (%1)").arg(fac->members.size()));
    for (const auto& mid : fac->members) {
      const auto* ch = find_character(index_, mid);
      auto* btn = new QPushButton(
          ch ? QString::fromStdString(ch->name) : QString::fromStdString(mid), links_group_);
      const QString cid = QString::fromStdString(mid);
      connect(btn, &QPushButton::clicked, this, [this, cid]() { select_character(cid, true); });
      links_layout_->addWidget(btn);
    }
    links_group_->show();
    edges_group_->hide();
    mechanics_group_->hide();
    source_text_label_->setText(QString::fromStdString(format_source_summary(fac->source)));
    source_group_->show();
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
        QStringLiteral("[Pin] %1  (%2 / %3)")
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
        QStringLiteral("[Who] %1  (%2)")
            .arg(QString::fromStdString(ch.name),
                 QString::fromStdString(ch.kind.empty() ? "?" : ch.kind)));
    item->setData(Qt::UserRole, "who");
    item->setData(Qt::UserRole + 1, QString::fromStdString(ch.id));
    directory_list_->addItem(item);
    ++count;
  }

  directory_group_->setTitle(QStringLiteral("Atlas Directory (%1)").arg(count));
}

QString AtlasWidget::active_deep_link() const {
  if (selection_kind_ == SelectionKind::Region) {
    return QString::fromStdString(format_atlas_pin_uri(selected_id_.toStdString(), view_mode_));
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

// ===========================================================================
// AtlasScreen (rp::dashboard::Screen adapter)
// ===========================================================================
AtlasScreen::AtlasScreen(QWidget* parent) : widget_(new AtlasWidget(parent)) {}

rp::dashboard::ScreenDescriptor AtlasScreen::descriptor() const {
  return {"atlas", "Atlas", "Command & Telemetry",
          "Interactive lore world map, §7 relationship graph, and cited canon inspector"};
}

void AtlasScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  widget_->set_api_client(ctx.api);
  if (!ctx.repo_root.empty()) {
    widget_->set_repo_root(std::filesystem::path(ctx.repo_root));
  }
  widget_->set_navigate_callback(ctx.navigate);
  widget_->set_status_callback(ctx.set_status);
}

void AtlasScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  widget_->apply_navigation(request);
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
  out.push_back({"atlas.view.toggle", "Switch Map / Relationship Graph", "Atlas", "M",
                 "atlas map graph view switch", [this]() {
                   widget_->set_view_mode(widget_->view_mode() == AtlasViewMode::Map
                                              ? AtlasViewMode::Graph
                                              : AtlasViewMode::Map);
                 }});
  out.push_back({"atlas.filter.undecided", "Toggle Undecided Only", "Atlas", "U",
                 "atlas undecided inferred drafted open filter",
                 [this]() { widget_->set_undecided_only(!widget_->undecided_only()); }});
  out.push_back({"atlas.filter.mechanics", "Toggle Show GDD / Mechanics", "Atlas", "G",
                 "atlas mechanics gdd rules toggle",
                 [this]() { widget_->set_show_mechanics(!widget_->show_mechanics()); }});
  out.push_back({"atlas.open_source", "Open Source for Current Selection", "Atlas", "O",
                 "atlas open source markdown citation",
                 [this]() { widget_->open_selected_source(true); }});
  out.push_back({"atlas.causeway", "Open Causeway Island (3) Site List", "Atlas", "",
                 "atlas causeway conservatory gallery annex cluster",
                 [this]() { widget_->open_causeway_cluster_list(); }});
  out.push_back({"atlas.reload", "Reload Lore Index", "Atlas", "F5", "atlas reload refresh lore",
                 [this]() { widget_->reload(); }});

  // Dynamic Ctrl+K jump entries for every pin and character in the loaded index.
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

  return out;
}

std::vector<rp::dashboard::ShortcutHint> AtlasScreen::shortcuts() const {
  return {
      {"M", "Switch between World Map and §7 Relationship Graph", "View"},
      {"U", "Toggle Undecided-Only filter (inferred / drafted / open)", "Filters"},
      {"G", "Toggle Show GDD / Mechanics (off by default)", "Filters"},
      {"O", "Open cited markdown source for current selection (read-only)", "Inspector"},
      {"F5", "Reload /lore/index from control server", "Data"},
      {"+ / - / 0", "Zoom in / Zoom out / Fit map to viewport", "Map"},
  };
}

void AtlasScreen::on_layout_reset() {
  if (widget_) widget_->reset_layout();
}

}  // namespace rp::dashboard::atlas_shell

#include "atlas_screen.moc"
