#include "bench_inspect.hpp"

#include <QCheckBox>
#include <QComboBox>
#include <QDoubleSpinBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QListWidget>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QVBoxLayout>

#include <cmath>

#include "core/json/json_lite.hpp"
#include "screens/research/research_net.hpp"

namespace rp::dashboard::research::bench {

namespace {
QString q(const std::string& s) { return QString::fromStdString(s); }
RgbaView view_of(const QImage& img) {
  return {img.constBits(), img.width(), img.height(), static_cast<int>(img.bytesPerLine())};
}
QImage from_buffer(const std::vector<uint8_t>& buf, int w, int h) {
  if (buf.empty()) return {};
  return QImage(buf.data(), w, h, w * 4, QImage::Format_RGBA8888).copy();
}
const char* kChannelNames[kChannels] = {"R", "G", "B", "A", "L"};
const QColor kChannelColours[kChannels] = {QColor(230, 80, 80), QColor(80, 200, 100), QColor(80, 140, 240),
                                           QColor(200, 200, 200), QColor(240, 200, 80)};
}  // namespace

// ------------------------------------------------------------------ loupe

LoupeWidget::LoupeWidget(QWidget* parent) : QWidget(parent) {
  setObjectName("benchLoupe");
  setMinimumSize(180, 180);
}

void LoupeWidget::set_samples(const std::vector<PixelSample>& samples, int radius) {
  samples_ = samples;
  radius_ = radius;
  update();
}

void LoupeWidget::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.fillRect(rect(), QColor("#0b0e13"));
  const int n = 2 * radius_ + 1;
  if (samples_.size() != static_cast<size_t>(n * n)) {
    p.setPen(QColor("#8f9bb3"));
    p.drawText(rect(), Qt::AlignCenter, tr("hover the image"));
    return;
  }
  const double cell = std::min(width(), height()) / double(n);
  p.translate((width() - cell * n) / 2, (height() - cell * n) / 2);  // centre the grid
  for (int y = 0; y < n; ++y) {
    for (int x = 0; x < n; ++x) {
      const PixelSample& s = samples_[static_cast<size_t>(y * n + x)];
      const QRectF r(x * cell, y * cell, cell, cell);
      if (!s.valid) {
        p.fillRect(r, QColor("#1a1f29"));
        continue;
      }
      // Alpha over a two-tone checker locked to image pixel coordinates.
      const int bg = ((s.x + s.y) & 1) ? 200 : 120;
      auto mix = [&](int c) { return (c * s.a + bg * (255 - s.a) + 127) / 255; };
      p.fillRect(r, QColor(mix(s.r), mix(s.g), mix(s.b)));
    }
  }
  p.setPen(QColor(255, 255, 255, 40));
  for (int i = 0; i <= n; ++i) {
    p.drawLine(QPointF(i * cell, 0), QPointF(i * cell, n * cell));
    p.drawLine(QPointF(0, i * cell), QPointF(n * cell, i * cell));
  }
  p.setPen(QPen(QColor("#ffcc00"), 2));
  p.drawRect(QRectF(radius_ * cell, radius_ * cell, cell, cell));
}

// ------------------------------------------------------------------ histogram

HistogramWidget::HistogramWidget(QWidget* parent) : QWidget(parent) {
  setObjectName("benchHistogram");
  setMinimumHeight(140);
}

void HistogramWidget::set_histograms(const Histograms& h) {
  h_ = h;
  update();
}

void HistogramWidget::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.fillRect(rect(), QColor("#0b0e13"));
  if (!h_.pixels) return;
  p.setRenderHint(QPainter::Antialiasing, true);
  const QRectF area = QRectF(rect()).adjusted(4, 4, -4, -16);
  double top = 1;
  for (int c = 0; c < kChannels; ++c) {
    if (c == static_cast<int>(Channel::A) && !h_.has_alpha()) continue;
    for (uint32_t v : h_.bins[static_cast<size_t>(c)]) top = std::max(top, log_ ? std::log1p(double(v)) : double(v));
  }
  for (int c = 0; c < kChannels; ++c) {
    if (c == static_cast<int>(Channel::A) && !h_.has_alpha()) continue;  // flat at 255: hides the rest
    QPainterPath path(QPointF(area.left(), area.bottom()));
    for (int i = 0; i < 256; ++i) {
      const double v = h_.bins[static_cast<size_t>(c)][static_cast<size_t>(i)];
      const double y = (log_ ? std::log1p(v) : v) / top;
      path.lineTo(area.left() + area.width() * i / 255.0, area.bottom() - y * area.height());
    }
    p.setPen(QPen(kChannelColours[c], 1.2));
    p.drawPath(path);
  }
  p.setPen(QColor("#8f9bb3"));
  p.drawText(QRectF(4, height() - 15, width() - 8, 14), Qt::AlignLeft,
             log_ ? tr("0 … 255 · log counts · R G B L%1").arg(h_.has_alpha() ? " A" : "")
                  : tr("0 … 255 · counts · R G B L%1").arg(h_.has_alpha() ? " A" : ""));
}

// ------------------------------------------------------------------ canvas

void InspectCanvas::paint_overlay(QPainter& p) {
  if (mx_ < 0 || image_.isNull()) return;
  const QRectF r = image_rect();
  const double sx = r.width() / image_.width(), sy = r.height() / image_.height();
  const QRectF cell(r.x() + mx_ * sx, r.y() + my_ * sy, std::max(1.0, sx), std::max(1.0, sy));
  p.setPen(QPen(QColor("#ffcc00"), 1));
  p.drawLine(QPointF(r.left(), cell.center().y()), QPointF(cell.left() - 3, cell.center().y()));
  p.drawLine(QPointF(cell.right() + 3, cell.center().y()), QPointF(r.right(), cell.center().y()));
  p.drawLine(QPointF(cell.center().x(), r.top()), QPointF(cell.center().x(), cell.top() - 3));
  p.drawLine(QPointF(cell.center().x(), cell.bottom() + 3), QPointF(cell.center().x(), r.bottom()));
  p.drawRect(cell.adjusted(-1, -1, 1, 1));
}

void InspectCanvas::mousePressEvent(QMouseEvent* e) {
  const QPointF n = to_image(e->position());
  if (!image_.isNull() && n.x() >= 0 && n.y() >= 0 && n.x() < 1 && n.y() < 1) {
    emit clicked(int(n.x() * image_.width()), int(n.y() * image_.height()));
  }
}

// ------------------------------------------------------------------ view

InspectView::InspectView(ResearchClient* client, QWidget* parent) : QWidget(parent), client_(client) {
  setObjectName("benchInspect");
  auto* root = new QVBoxLayout(this);
  auto* bar = new QHBoxLayout();
  mode_box_ = new QComboBox(this);
  mode_box_->setObjectName("benchInspectMode");
  mode_box_->addItems({tr("RGBA (alpha over checker)"), tr("R"), tr("G"), tr("B"), tr("Alpha"), tr("Luma"),
                       tr("Diff heatmap vs reference")});
  reference_ = new QComboBox(this);
  reference_->setObjectName("benchInspectReference");
  reference_->setMinimumWidth(220);
  tinted_ = new QCheckBox(tr("tinted"), this);
  gain_ = new QDoubleSpinBox(this);
  gain_->setRange(1, 20);
  gain_->setValue(4);
  gain_->setPrefix(tr("gain ×"));
  log_ = new QCheckBox(tr("log histogram"), this);
  log_->setChecked(true);
  bar->addWidget(new QLabel(tr("View"), this));
  bar->addWidget(mode_box_);
  bar->addWidget(tinted_);
  bar->addWidget(gain_);
  bar->addWidget(new QLabel(tr("Reference"), this));
  bar->addWidget(reference_);
  bar->addWidget(log_);
  bar->addStretch(1);
  root->addLayout(bar);
  info_ = new QLabel(this);
  info_->setObjectName("benchInspectInfo");
  info_->setStyleSheet("color: #8f9bb3;");
  root->addWidget(info_);

  auto* body = new QHBoxLayout();
  images_ = new QListWidget(this);
  images_->setObjectName("benchInspectImages");
  images_->setMaximumWidth(220);
  body->addWidget(images_);
  canvas_ = new InspectCanvas(this);
  canvas_->setObjectName("benchInspectCanvas");
  body->addWidget(canvas_, 1);
  auto* side = new QVBoxLayout();
  loupe_ = new LoupeWidget(this);
  side->addWidget(loupe_);
  readout_ = new QLabel(this);
  readout_->setObjectName("benchInspectReadout");
  readout_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  readout_->setStyleSheet("font-family: monospace;");
  side->addWidget(readout_);
  histogram_ = new HistogramWidget(this);
  side->addWidget(histogram_);
  stats_ = new QLabel(this);
  stats_->setObjectName("benchInspectStats");
  stats_->setStyleSheet("font-family: monospace; color: #b8c2d6;");
  stats_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  side->addWidget(stats_);
  side->addStretch(1);
  auto* side_host = new QWidget(this);
  side_host->setLayout(side);
  side_host->setFixedWidth(330);
  body->addWidget(side_host);
  root->addLayout(body, 1);

  connect(images_, &QListWidget::currentRowChanged, this, [this](int r) {
    if (!syncing_) select_image(r);
  });
  connect(reference_, &QComboBox::currentIndexChanged, this, [this](int r) {
    if (!syncing_) select_reference(r);
  });
  connect(mode_box_, &QComboBox::currentIndexChanged, this, [this](int i) { set_mode(static_cast<Mode>(i)); });
  connect(tinted_, &QCheckBox::toggled, this, [this]() { render(); });
  connect(gain_, &QDoubleSpinBox::valueChanged, this, [this]() {
    render();
    update_stats();
  });
  connect(log_, &QCheckBox::toggled, histogram_, &HistogramWidget::set_log);
  connect(canvas_, &ImageCanvas::hovered, this, [this](int x, int y) {
    if (!pinned_ && x >= 0) inspect_pixel(x, y);
  });
  connect(canvas_, &InspectCanvas::clicked, this, &InspectView::pin_pixel);
}

void InspectView::open_run(const QString& run) {
  if (run.isEmpty()) return;
  run_ = run;
  client_->get(q(compare_route(run.toStdString())), this, [this, run](const HttpResult& r) {
    if (run != run_) return;
    if (!r.ok || !parse_compare(r.body_str(), compare_)) {
      emit status_message(tr("Inspect: could not load %1").arg(run));
      return;
    }
    rebuild_lists();
  });
}

QString InspectView::route_for(const ImageRef& ref) const {
  const std::string run = run_.toStdString();
  return ref.kind == ImageRef::Kind::Og ? q(og_image_route(run, ref.key)) : q(gen_image_route(run, ref.key));
}

void InspectView::rebuild_lists() {
  refs_.clear();
  for (const auto& shot : compare_.shots) {
    if (!shot.og.empty()) refs_.push_back({ImageRef::Kind::Og, shot.shot});
    for (const auto& v : shot.variants) {
      if (v.exists && !v.file.empty()) refs_.push_back({ImageRef::Kind::Gen, v.file});
    }
  }
  syncing_ = true;
  images_->clear();
  for (const auto& ref : refs_) images_->addItem(q(ref.label()));
  syncing_ = false;
  const int first_gen = [this]() {
    for (int i = 0; i < static_cast<int>(refs_.size()); ++i) {
      if (refs_[static_cast<size_t>(i)].kind == ImageRef::Kind::Gen) return i;
    }
    return 0;
  }();
  if (!refs_.empty()) select_image(first_gen);
}

void InspectView::select_image(int row) {
  if (row < 0 || row >= static_cast<int>(refs_.size())) return;
  current_row_ = row;
  pinned_ = false;
  if (images_->currentRow() != row) {
    syncing_ = true;
    images_->setCurrentRow(row);
    syncing_ = false;
  }
  const ImageRef ref = refs_[static_cast<size_t>(row)];
  // Reference choices: the shot's OG first, then the other images of the same shot.
  std::string shot = ref.kind == ImageRef::Kind::Og ? ref.key : std::string();
  for (const auto& s : compare_.shots) {
    for (const auto& v : s.variants) {
      if (ref.kind == ImageRef::Kind::Gen && v.file == ref.key) shot = s.shot;
    }
  }
  ref_choices_.clear();
  for (const auto& s : compare_.shots) {
    if (s.shot != shot) continue;
    if (!s.og.empty() && !(ref.kind == ImageRef::Kind::Og)) ref_choices_.push_back({ImageRef::Kind::Og, s.shot});
    for (const auto& v : s.variants) {
      if (v.exists && v.file != ref.key) ref_choices_.push_back({ImageRef::Kind::Gen, v.file});
    }
  }
  syncing_ = true;
  reference_->clear();
  for (const auto& c : ref_choices_) reference_->addItem(q(c.label()));
  if (ref_choices_.empty()) reference_->addItem(tr("— none —"));
  ref_row_ = 0;
  syncing_ = false;
  src_ = QImage();
  ref_ = QImage();
  hist_ = Histograms{};
  ref_hist_ = Histograms{};
  diff_ = DiffStats{};
  js_luma_ = 0;
  current_ = PixelSample{};
  histogram_->set_histograms(hist_);
  loupe_->set_samples({}, 7);
  readout_->clear();
  stats_->clear();
  info_->clear();
  canvas_->set_placeholder(q(ref.label()));
  const uint64_t ig = ++img_gen_;
  client_->load_image(route_for(ref), QSize(), this, [this, row, ig](const QImage& img, const QString& err) {
    if (ig != img_gen_ || row != current_row_) return;
    if (img.isNull()) {
      canvas_->set_placeholder(err);
      return;
    }
    src_ = img.convertToFormat(QImage::Format_RGBA8888);
    hist_ = histograms(view_of(src_));
    histogram_->set_histograms(hist_);
    render();
    update_stats();
  });
  const uint64_t infog = ++info_gen_;
  const QString info_path = route_for(ref).replace("/image?", "/image_info?");
  client_->get(info_path, this, [this, row, infog](const HttpResult& r) {
    if (infog != info_gen_ || row != current_row_ || !r.ok) return;
    json_lite::Value v;
    if (!json_lite::parse(r.body_str(), v) || !v.is_object()) return;
    const int64_t bytes = v.int_or("bytes");
    const QString sz = bytes < 1024 ? tr("%1 B").arg(bytes) : tr("%1 KB").arg((bytes + 512) / 1024);
    info_->setText(tr("%1 · %2 %3×%4 · %5 %6-bit%7 · %8 · decoded as 8-bit RGBA")
                       .arg(q(v.string_or("name")), q(v.string_or("format")).toUpper(),
                            QString::number(v.int_or("width")), QString::number(v.int_or("height")),
                            q(v.string_or("colour")), QString::number(v.int_or("bit_depth")),
                            v.bool_or("alpha") ? tr(" · has alpha") : QString(), sz));
  });
  load_reference();
}

void InspectView::select_reference(int row) {
  ref_row_ = row;
  load_reference();
}

void InspectView::load_reference() {
  ref_ = QImage();
  ref_hist_ = Histograms{};
  diff_ = DiffStats{};
  const uint64_t rg = ++ref_gen_;
  if (ref_row_ < 0 || ref_row_ >= static_cast<int>(ref_choices_.size())) {
    update_stats();
    render();
    return;
  }
  const int row = current_row_, rrow = ref_row_;
  client_->load_image(route_for(ref_choices_[static_cast<size_t>(rrow)]), QSize(), this,
                      [this, row, rrow, rg](const QImage& img, const QString&) {
                        if (rg != ref_gen_ || row != current_row_ || rrow != ref_row_ || img.isNull()) return;
                        ref_ = img.convertToFormat(QImage::Format_RGBA8888);
                        ref_hist_ = histograms(view_of(ref_));
                        render();
                        update_stats();
                      });
}

void InspectView::set_mode(Mode mode) {
  mode_ = mode;
  if (mode_box_->currentIndex() != static_cast<int>(mode)) mode_box_->setCurrentIndex(static_cast<int>(mode));
  render();
  update_stats();
}

void InspectView::render() {
  if (src_.isNull() || current_row_ < 0) return;
  const QString name = q(refs_[static_cast<size_t>(current_row_)].label());
  const RgbaView v = view_of(src_);
  switch (mode_) {
    case Mode::Rgba:
      canvas_->set_image(from_buffer(over_checker(v), src_.width(), src_.height()), name + tr(" · RGBA"));
      break;
    case Mode::R:
    case Mode::G:
    case Mode::B:
    case Mode::A:
    case Mode::Luma: {
      const auto ch = static_cast<Channel>(static_cast<int>(mode_) - 1);
      canvas_->set_image(from_buffer(channel_image(v, ch, tinted_->isChecked()), src_.width(), src_.height()),
                         name + " · " + kChannelNames[static_cast<int>(ch)]);
      break;
    }
    case Mode::DiffHeatmap: {
      if (ref_.isNull()) {
        diff_ = DiffStats{};
        canvas_->set_image(src_, name + tr(" · diff: waiting for the reference"));
        break;
      }
      QImage r = ref_;
      if (r.size() != src_.size()) r = r.scaled(src_.size(), Qt::IgnoreAspectRatio, Qt::SmoothTransformation);
      const auto heat = diff_heatmap(v, view_of(r), gain_->value(), &diff_);
      canvas_->set_image(from_buffer(heat, diff_.width, diff_.height),
                         tr("%1 vs %2 · max-channel |Δ| × %3 (inferno)").arg(name, reference_->currentText(), QString::number(gain_->value())));
      break;
    }
  }
  if (current_.valid) inspect_pixel(current_.x, current_.y);
}

void InspectView::inspect_pixel(int x, int y) {
  if (src_.isNull()) return;
  current_ = sample(view_of(src_), x, y);
  canvas_->set_marker(current_.valid ? x : -1, y);
  loupe_->set_samples(bench::loupe(view_of(src_), x, y, 7), 7);
  if (!current_.valid) {
    readout_->clear();
    return;
  }
  QString ref_line;
  if (!ref_.isNull()) {
    const int rx = ref_.width() == src_.width() ? x : int(double(x) * ref_.width() / src_.width());
    const int ry = ref_.height() == src_.height() ? y : int(double(y) * ref_.height() / src_.height());
    const PixelSample rs = sample(view_of(ref_), rx, ry);
    if (rs.valid) {
      ref_line = tr("\nref   %1  Δ %2 %3 %4 %5").arg(q(rs.argb_hex()),
                     QString::number(int(current_.r) - rs.r), QString::number(int(current_.g) - rs.g),
                     QString::number(int(current_.b) - rs.b), QString::number(int(current_.a) - rs.a));
    }
  }
  readout_->setText(tr("x %1  y %2%3\nARGB  %4\nRGBA  %5 %6 %7 %8\nHSV   %9° %10% %11%\nluma  %12")
                        .arg(x).arg(y)
                        .arg(pinned_ ? tr("  (pinned)") : QString(), q(current_.argb_hex()),
                             QString::number(current_.r), QString::number(current_.g),
                             QString::number(current_.b), QString::number(current_.a),
                             QString::number(current_.h, 'f', 0), QString::number(current_.s * 100, 'f', 0),
                             QString::number(current_.v * 100, 'f', 0), QString::number(current_.luma, 'f', 1)) +
                    ref_line);
}

void InspectView::pin_pixel(int x, int y) {
  pinned_ = !(pinned_ && current_.x == x && current_.y == y);  // click the pinned pixel again to unpin
  inspect_pixel(x, y);
}

void InspectView::update_stats() {
  if (!hist_.pixels) {
    stats_->clear();
    return;
  }
  QString text = tr("ch   mean   std  min max  p1 p99\n");
  for (int c = 0; c < kChannels; ++c) {
    const ChannelStats& s = hist_.stats[static_cast<size_t>(c)];
    text += QStringLiteral("%1 %2 %3 %4 %5 %6 %7\n")
                .arg(kChannelNames[c], -2)
                .arg(s.mean, 6, 'f', 1).arg(s.stddev, 5, 'f', 1)
                .arg(s.min, 4).arg(s.max, 3).arg(s.p01, 3).arg(s.p99, 3);
  }
  const double n = double(hist_.pixels);
  text += tr("alpha: %1% transparent, %2% translucent\n")
              .arg(100.0 * hist_.transparent / n, 0, 'f', 2).arg(100.0 * hist_.translucent / n, 0, 'f', 2);
  js_luma_ = 0;
  if (ref_hist_.pixels) {
    js_luma_ = histogram_js(hist_, ref_hist_, Channel::Luma);
    text += tr("JS vs ref: L %1  R %2\n           G %3  B %4\n")
                .arg(js_luma_, 0, 'f', 3)
                .arg(histogram_js(hist_, ref_hist_, Channel::R), 0, 'f', 3)
                .arg(histogram_js(hist_, ref_hist_, Channel::G), 0, 'f', 3)
                .arg(histogram_js(hist_, ref_hist_, Channel::B), 0, 'f', 3);
    if (mode_ == Mode::DiffHeatmap && diff_.width) {
      text += tr("|Δ| mean %1 · p99 %2 · >10: %3%").arg(diff_.mean, 0, 'f', 2).arg(diff_.p99).arg(diff_.pct_over_10, 0, 'f', 1);
    }
  }
  stats_->setText(text);
}

QString InspectView::readout_text() const { return readout_->text(); }
QString InspectView::info_text() const { return info_->text(); }

}  // namespace rp::dashboard::research::bench
