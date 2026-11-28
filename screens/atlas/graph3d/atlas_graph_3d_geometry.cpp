#include "dashboard/screens/atlas/graph3d/atlas_graph_3d_geometry.hpp"
#include "dashboard/screens/atlas/graph3d/atlas_graph_3d_window.hpp"

#include <QByteArray>
#include <QQmlEngine>

#include <algorithm>
#include <cmath>
#include <cstring>
#include <mutex>

namespace rp::dashboard::atlas_graph_3d {
namespace {

constexpr float kPiF = 3.14159265358979323846f;

float hw_offset(float half_width) { return std::max(2.6f, half_width * 1.9f); }

struct VertexPN {
  float x, y, z;
  float nx, ny, nz;
};

void push_quad(std::vector<VertexPN>& verts, const QVector3D& a, const QVector3D& b,
               const QVector3D& c, const QVector3D& d, const QVector3D& n) {
  const VertexPN va{a.x(), a.y(), a.z(), n.x(), n.y(), n.z()};
  const VertexPN vb{b.x(), b.y(), b.z(), n.x(), n.y(), n.z()};
  const VertexPN vc{c.x(), c.y(), c.z(), n.x(), n.y(), n.z()};
  const VertexPN vd{d.x(), d.y(), d.z(), n.x(), n.y(), n.z()};
  verts.push_back(va);
  verts.push_back(vb);
  verts.push_back(vc);
  verts.push_back(va);
  verts.push_back(vc);
  verts.push_back(vd);
}

QVector3D to_qvec(const Vec3& v) {
  return QVector3D(static_cast<float>(v.x), static_cast<float>(v.y), static_cast<float>(v.z));
}

QVector3D eval_quad(const QVector3D& p0, const QVector3D& ctrl, const QVector3D& p1, float t) {
  const float u = 1.0f - t;
  return (u * u) * p0 + (2.0f * u * t) * ctrl + (t * t) * p1;
}

void upload_vertices(QQuick3DGeometry* geom, const std::vector<VertexPN>& verts) {
  geom->clear();
  geom->setPrimitiveType(QQuick3DGeometry::PrimitiveType::Triangles);
  geom->setStride(sizeof(VertexPN));
  geom->addAttribute(QQuick3DGeometry::Attribute::PositionSemantic, 0,
                     QQuick3DGeometry::Attribute::F32Type);
  geom->addAttribute(QQuick3DGeometry::Attribute::NormalSemantic, 3 * sizeof(float),
                     QQuick3DGeometry::Attribute::F32Type);

  if (verts.empty()) {
    // Provide a single degenerate triangle at origin so Qt Quick 3D never complains about
    // zero-byte vertex buffers when a filter hides every edge in a style bucket.
    VertexPN dummy[3] = {
        {0.f, 0.f, 0.f, 0.f, 1.f, 0.f},
        {0.f, 0.f, 0.f, 0.f, 1.f, 0.f},
        {0.f, 0.f, 0.f, 0.f, 1.f, 0.f},
    };
    QByteArray data(reinterpret_cast<const char*>(dummy), sizeof(dummy));
    geom->setVertexData(data);
    geom->setBounds(QVector3D(-1.f, -1.f, -1.f), QVector3D(1.f, 1.f, 1.f));
    geom->update();
    return;
  }

  QVector3D min_b(verts[0].x, verts[0].y, verts[0].z);
  QVector3D max_b = min_b;
  for (const auto& v : verts) {
    min_b.setX(std::min(min_b.x(), v.x));
    min_b.setY(std::min(min_b.y(), v.y));
    min_b.setZ(std::min(min_b.z(), v.z));
    max_b.setX(std::max(max_b.x(), v.x));
    max_b.setY(std::max(max_b.y(), v.y));
    max_b.setZ(std::max(max_b.z(), v.z));
  }

  QByteArray data(static_cast<qsizetype>(verts.size() * sizeof(VertexPN)), Qt::Uninitialized);
  std::memcpy(data.data(), verts.data(), verts.size() * sizeof(VertexPN));
  geom->setVertexData(data);
  geom->setBounds(min_b, max_b);
  geom->update();
}

}  // namespace

FloorRingsGeometry::FloorRingsGeometry(QQuick3DObject* parent) : QQuick3DGeometry(parent) {
  rebuild();
}

void FloorRingsGeometry::set_inner_radius(float r) {
  if (std::abs(inner_radius_ - r) < 0.01f) return;
  inner_radius_ = r;
  rebuild();
  emit geometry_changed();
}

void FloorRingsGeometry::set_mid_radius(float r) {
  if (std::abs(mid_radius_ - r) < 0.01f) return;
  mid_radius_ = r;
  rebuild();
  emit geometry_changed();
}

void FloorRingsGeometry::set_outer_radius(float r) {
  if (std::abs(outer_radius_ - r) < 0.01f) return;
  outer_radius_ = r;
  rebuild();
  emit geometry_changed();
}

void FloorRingsGeometry::set_floor_y(float y) {
  if (std::abs(floor_y_ - y) < 0.01f) return;
  floor_y_ = y;
  rebuild();
  emit geometry_changed();
}

void FloorRingsGeometry::rebuild() {
  std::vector<VertexPN> verts;
  const QVector3D up(0.f, 1.f, 0.f);

  auto add_ring = [&](float radius, float half_thick, int segments) {
    const float r_in = std::max(1.0f, radius - half_thick);
    const float r_out = radius + half_thick;
    for (int i = 0; i < segments; ++i) {
      const float a0 = (2.0f * kPiF * static_cast<float>(i)) / static_cast<float>(segments);
      const float a1 = (2.0f * kPiF * static_cast<float>(i + 1)) / static_cast<float>(segments);
      const QVector3D p00(r_in * std::cos(a0), floor_y_, r_in * std::sin(a0));
      const QVector3D p01(r_out * std::cos(a0), floor_y_, r_out * std::sin(a0));
      const QVector3D p11(r_out * std::cos(a1), floor_y_, r_out * std::sin(a1));
      const QVector3D p10(r_in * std::cos(a1), floor_y_, r_in * std::sin(a1));
      push_quad(verts, p00, p01, p11, p10, up);
    }
  };

  // Three stratified guide rings matching the Boss / Mid / Outer orbital tiers.
  add_ring(inner_radius_, 1.7f, 72);
  add_ring(mid_radius_, 1.5f, 96);
  add_ring(outer_radius_, 1.5f, 112);

  // Eight faint compass spokes connecting inner ring to outer ring for 3D perspective cues.
  for (int s = 0; s < 8; ++s) {
    const float a = (2.0f * kPiF * static_cast<float>(s)) / 8.0f;
    const QVector3D dir(std::cos(a), 0.f, std::sin(a));
    const QVector3D perp(-std::sin(a), 0.f, std::cos(a));
    const float hw = 0.75f;
    const QVector3D p_start = dir * inner_radius_ + QVector3D(0.f, floor_y_, 0.f);
    const QVector3D p_end = dir * outer_radius_ + QVector3D(0.f, floor_y_, 0.f);
    push_quad(verts, p_start - perp * hw, p_start + perp * hw, p_end + perp * hw,
              p_end - perp * hw, up);
  }

  upload_vertices(this, verts);
}

EdgeRibbonGeometry::EdgeRibbonGeometry(QQuick3DObject* parent) : QQuick3DGeometry(parent) {
  rebuild({}, 1.5f);
}

void EdgeRibbonGeometry::set_curves(const std::vector<RibbonCurveSpec>& curves, float half_width) {
  rebuild(curves, half_width);
}

void EdgeRibbonGeometry::rebuild(const std::vector<RibbonCurveSpec>& curves, float half_width) {
  std::vector<VertexPN> verts;
  constexpr int kSteps = 22;
  verts.reserve(curves.size() * static_cast<std::size_t>(kSteps) * 12);

  auto append_strand = [&](const QVector3D& p0, const QVector3D& ctrl, const QVector3D& p1,
                           bool dashed, float hw) {
    for (int i = 0; i < kSteps; ++i) {
      // Crisp alternating dash/gap pattern for inferred/dashed edges.
      if (dashed && (i % 2 == 1)) continue;
      const float t0 = static_cast<float>(i) / static_cast<float>(kSteps);
      const float t1 = static_cast<float>(i + 1) / static_cast<float>(kSteps);
      const QVector3D a = eval_quad(p0, ctrl, p1, t0);
      const QVector3D b = eval_quad(p0, ctrl, p1, t1);
      QVector3D tangent = b - a;
      if (tangent.lengthSquared() < 1e-6f) continue;
      tangent.normalize();

      // Build an orthonormal frame (side, up_n) around the tangent and emit TWO crossed
      // ribbon quads so the filament never disappears edge-on from any orbit camera angle.
      QVector3D ref_up(0.f, 1.f, 0.f);
      if (std::abs(QVector3D::dotProduct(tangent, ref_up)) > 0.94f) {
        ref_up = QVector3D(1.f, 0.f, 0.f);
      }
      const QVector3D side = QVector3D::crossProduct(tangent, ref_up).normalized();
      const QVector3D up_n = QVector3D::crossProduct(side, tangent).normalized();

      push_quad(verts, a - side * hw, a + side * hw, b + side * hw, b - side * hw, up_n);
      push_quad(verts, a - up_n * hw, a + up_n * hw, b + up_n * hw, b - up_n * hw, side);
    }
  };

  for (const auto& c : curves) {
    const QVector3D p0 = to_qvec(c.p0);
    const QVector3D ctrl = to_qvec(c.ctrl);
    const QVector3D p1 = to_qvec(c.p1);
    if (c.bidirectional) {
      // Twin parallel ribbons offset slightly sideways for bidirectional §7 relationships.
      QVector3D chord = p1 - p0;
      QVector3D perp(-chord.z(), 0.f, chord.x());
      if (perp.lengthSquared() < 1e-4f) perp = QVector3D(1.f, 0.f, 0.f);
      perp.normalize();
      const QVector3D off = perp * (hw_offset(half_width));
      append_strand(p0 + off, ctrl + off, p1 + off, c.dashed, half_width * 0.82f);
      append_strand(p0 - off, ctrl - off, p1 - off, c.dashed, half_width * 0.82f);
    } else {
      append_strand(p0, ctrl, p1, c.dashed, half_width);
    }
  }

  upload_vertices(this, verts);
}

PortraitTextureData::PortraitTextureData(QQuick3DObject* parent) : QQuick3DTextureData(parent) {
  QImage blank(4, 4, QImage::Format_RGBA8888);
  blank.fill(Qt::transparent);
  set_image(blank);
}

void PortraitTextureData::set_controller(QObject* c) {
  if (controller_ == c) return;
  controller_ = c;
  refresh();
  emit changed();
}

void PortraitTextureData::set_node_id(const QString& id) {
  if (node_id_ == id) return;
  node_id_ = id;
  refresh();
  emit changed();
}

void PortraitTextureData::set_revision(int rev) {
  if (revision_ == rev) return;
  revision_ = rev;
  refresh();
  emit changed();
}

void PortraitTextureData::refresh() {
  if (!controller_ || node_id_.isEmpty()) return;
  if (auto* ctrl = qobject_cast<Graph3DController*>(controller_)) {
    const QImage img = ctrl->medallion_image_for(node_id_);
    if (!img.isNull()) set_image(img);
  }
}

void PortraitTextureData::set_image(const QImage& src) {
  if (src.isNull()) return;
  const QImage rgba = (src.format() == QImage::Format_RGBA8888)
                          ? src
                          : src.convertToFormat(QImage::Format_RGBA8888);
  setSize(rgba.size());
  setFormat(QQuick3DTextureData::RGBA8);
  setHasTransparency(true);
  QByteArray bytes;
  bytes.resize(rgba.width() * rgba.height() * 4);
  const int row_bytes = rgba.width() * 4;
  for (int y = 0; y < rgba.height(); ++y) {
    // Flip vertically for Qt Quick 3D UV origin (v=0 at bottom of #Rectangle).
    const uchar* row = rgba.constScanLine(rgba.height() - 1 - y);
    std::memcpy(bytes.data() + y * row_bytes, row, static_cast<std::size_t>(row_bytes));
  }
  setTextureData(bytes);
}

void register_graph_3d_qml_types() {
  static std::once_flag once;
  std::call_once(once, []() {
    qmlRegisterType<FloorRingsGeometry>("RoguePlay.AtlasGraph3D", 1, 0, "FloorRingsGeometry");
    qmlRegisterType<EdgeRibbonGeometry>("RoguePlay.AtlasGraph3D", 1, 0, "EdgeRibbonGeometry");
    qmlRegisterType<PortraitTextureData>("RoguePlay.AtlasGraph3D", 1, 0, "PortraitTextureData");
  });
}

}  // namespace rp::dashboard::atlas_graph_3d
