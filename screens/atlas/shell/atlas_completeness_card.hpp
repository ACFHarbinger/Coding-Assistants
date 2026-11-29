#pragma once

// Native Qt 6 Inspector card "What's missing" (#318).
// Displays the per-entity completeness checklist (✓ / ○) computed client-side
// by atlas_completeness_model.{hpp,cpp} with read-only Open Source navigation.

#include <QFrame>
#include <QString>

#include "dashboard/screens/atlas/shell/atlas_completeness_model.hpp"

class QPushButton;
class QVBoxLayout;
class QWidget;

namespace rp::dashboard::atlas_shell {

class AtlasCompletenessCard : public QFrame {
  Q_OBJECT

 public:
  explicit AtlasCompletenessCard(QWidget* parent = nullptr);
  ~AtlasCompletenessCard() override = default;

  void set_completeness(const EntityCompleteness& data);
  void clear();

  void set_expanded(bool expanded);
  bool expanded() const { return expanded_; }
  const EntityCompleteness& completeness() const { return data_; }
  QString header_text() const;
  int rendered_row_count() const { return rendered_rows_; }

 signals:
  void open_source_requested(const QString& file_rel, const QString& anchor, int line);

 private:
  void rebuild_rows();
  void clear_rows();

  EntityCompleteness data_;
  bool expanded_ = true;
  int rendered_rows_ = 0;

  QPushButton* header_btn_ = nullptr;
  QWidget* body_widget_ = nullptr;
  QVBoxLayout* rows_layout_ = nullptr;
};

}  // namespace rp::dashboard::atlas_shell
