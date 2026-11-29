#pragma once

// Native Qt 6 "How are they connected?" side-panel card + Ctrl+K dialog (#313).
// Drives AtlasGraphWidget shortest-path highlighting (up to 3 hops) and renders
// every edge's label (respecting Rule 4 GDD/Mechanics), style (decided/inferred/open),
// and verbatim §7 source quote with read-only Open Source navigation.

#include <QDialog>
#include <QFrame>
#include <QString>

#include <string>

#include "dashboard/screens/atlas/graph/atlas_graph_path.hpp"
#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"

class QCheckBox;
class QComboBox;
class QLabel;
class QLineEdit;
class QPushButton;
class QVBoxLayout;

namespace rp::dashboard::atlas_shell {

class AtlasConnectionPanel : public QFrame {
  Q_OBJECT

 public:
  explicit AtlasConnectionPanel(QWidget* parent = nullptr);
  ~AtlasConnectionPanel() override = default;

  void set_index(const AtlasIndex* index);
  void set_show_mechanics(bool show_mechanics);
  void set_selected_entity_hint(const QString& entity_id);

  // Programmatic API (used by Ctrl+K commands, AtlasWidget, and tests).
  void set_endpoints(const QString& from_id, const QString& to_id, bool decided_only = false);
  void set_decided_only(bool decided_only);
  void swap_endpoints();
  void clear_connection();

  QString from_id() const;
  QString to_id() const;
  bool decided_only() const;
  bool has_active_query() const { return result_.active(); }
  const rp::dashboard::atlas_graph::PathFindResult& result() const { return result_; }
  QString summary_text() const;
  int rendered_edge_card_count() const { return rendered_edge_cards_; }

 signals:
  void path_changed(const rp::dashboard::atlas_graph::PathFindResult& result);
  void entity_selected(const QString& entity_id);
  void source_requested(const QString& file_rel, const QString& anchor, int line);

 private:
  void rebuild_combos();
  void recompute_and_render();
  void render_result();
  void clear_results_layout();
  void update_quick_fill_buttons();

  const AtlasIndex* index_ = nullptr;
  bool show_mechanics_ = false;
  bool updating_controls_ = false;
  QString selected_entity_hint_;
  rp::dashboard::atlas_graph::PathFindResult result_;
  int rendered_edge_cards_ = 0;

  QComboBox* from_combo_ = nullptr;
  QComboBox* to_combo_ = nullptr;
  QPushButton* swap_btn_ = nullptr;
  QPushButton* clear_btn_ = nullptr;
  QCheckBox* decided_only_check_ = nullptr;
  QPushButton* set_a_btn_ = nullptr;
  QPushButton* set_b_btn_ = nullptr;
  QLabel* summary_label_ = nullptr;
  QVBoxLayout* results_layout_ = nullptr;
};

// Velvet dialog opened by Ctrl+K "Connect two entities… (How are they connected?)".
class AtlasConnectDialog : public QDialog {
  Q_OBJECT

 public:
  explicit AtlasConnectDialog(const AtlasIndex& index, const QString& initial_from = {},
                              const QString& initial_to = {}, bool initial_decided_only = false,
                              QWidget* parent = nullptr);

  QString selected_from_id() const;
  QString selected_to_id() const;
  bool decided_only() const;

 private:
  void apply_quick_query();

  const AtlasIndex& index_;
  QLineEdit* quick_edit_ = nullptr;
  QComboBox* from_combo_ = nullptr;
  QComboBox* to_combo_ = nullptr;
  QCheckBox* decided_only_check_ = nullptr;
  QLabel* parse_hint_label_ = nullptr;
  QPushButton* connect_btn_ = nullptr;
};

}  // namespace rp::dashboard::atlas_shell
