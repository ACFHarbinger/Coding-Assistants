#pragma once

// Custom Qt Quick 3D procedural geometries for the Lore Atlas 3D relationship graph (#274):
//   - FloorRingsGeometry: concentric depth-cue floor rings & compass spokes.
//   - EdgeRibbonGeometry: 2-plane crossed 3D quadratic Bézier ribbons (solid, dashed,
//     bidirectional twin ribbons) visible cleanly from any orbit angle.

#include <QImage>
#include <QQuick3DGeometry>
#include <QQuick3DTextureData>
#include <QVector3D>

#include <vector>

#include "dashboard/screens/atlas/graph3d/atlas_graph_3d_model.hpp"

namespace rp::dashboard::atlas_graph_3d {

class FloorRingsGeometry : public QQuick3DGeometry {
  Q_OBJECT
  Q_PROPERTY(float innerRadius READ inner_radius WRITE set_inner_radius NOTIFY geometry_changed)
  Q_PROPERTY(float midRadius READ mid_radius WRITE set_mid_radius NOTIFY geometry_changed)
  Q_PROPERTY(float outerRadius READ outer_radius WRITE set_outer_radius NOTIFY geometry_changed)
  Q_PROPERTY(float floorY READ floor_y WRITE set_floor_y NOTIFY geometry_changed)

 public:
  explicit FloorRingsGeometry(QQuick3DObject* parent = nullptr);

  float inner_radius() const { return inner_radius_; }
  void set_inner_radius(float r);

  float mid_radius() const { return mid_radius_; }
  void set_mid_radius(float r);

  float outer_radius() const { return outer_radius_; }
  void set_outer_radius(float r);

  float floor_y() const { return floor_y_; }
  void set_floor_y(float y);

 signals:
  void geometry_changed();

 private:
  void rebuild();

  float inner_radius_ = 128.0f;
  float mid_radius_ = 272.0f;
  float outer_radius_ = 408.0f;
  float floor_y_ = -52.0f;
};

struct RibbonCurveSpec {
  Vec3 p0;
  Vec3 ctrl;
  Vec3 p1;
  bool dashed = false;
  bool bidirectional = false;
};

class EdgeRibbonGeometry : public QQuick3DGeometry {
  Q_OBJECT

 public:
  explicit EdgeRibbonGeometry(QQuick3DObject* parent = nullptr);

  void set_curves(const std::vector<RibbonCurveSpec>& curves, float half_width);

 private:
  void rebuild(const std::vector<RibbonCurveSpec>& curves, float half_width);
};

// Direct GPU RGBA8 texture uploader for circular portrait medallions (instantiated
// directly inside QML `Texture { textureData: PortraitTextureData { ... } }` so
// Qt Quick 3D owns its scene-graph lifecycle cleanly).
class Graph3DController;

class PortraitTextureData : public QQuick3DTextureData {
  Q_OBJECT
  Q_PROPERTY(QObject* controller READ controller WRITE set_controller NOTIFY changed)
  Q_PROPERTY(QString nodeId READ node_id WRITE set_node_id NOTIFY changed)
  Q_PROPERTY(int revision READ revision WRITE set_revision NOTIFY changed)

 public:
  explicit PortraitTextureData(QQuick3DObject* parent = nullptr);

  QObject* controller() const { return controller_; }
  void set_controller(QObject* c);

  QString node_id() const { return node_id_; }
  void set_node_id(const QString& id);

  int revision() const { return revision_; }
  void set_revision(int rev);

  void set_image(const QImage& rgba_image);

 signals:
  void changed();

 private:
  void refresh();

  QObject* controller_ = nullptr;
  QString node_id_;
  int revision_ = 0;
};

// Idempotent registration of FloorRingsGeometry, EdgeRibbonGeometry, and
// PortraitTextureData under QML module `RoguePlay.AtlasGraph3D 1.0`.
void register_graph_3d_qml_types();

}  // namespace rp::dashboard::atlas_graph_3d
