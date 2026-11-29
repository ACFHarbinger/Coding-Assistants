#pragma once

// Read-only Qt 6 commit diff preview dialog for the Lore Atlas Changes tab (#314).
// Consumes GET /lore/changes/<sha>/diff (#316) via ApiClient.
// Displays unified hunks restricted to lore files (bible, briefs, world_map.json),
// added/removed colouring, per-file collapse for large diffs, and read-only
// "Open Source" at exact new-file lines. Zero write actions.

#include <QDialog>
#include <QString>

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "dashboard/screens/atlas/shell/atlas_commit_diff_model.hpp"
#include "dashboard/screens/common/screen_status_strip.hpp"

class QFrame;
class QLabel;
class QPushButton;
class QScrollArea;
class QVBoxLayout;
class QWidget;

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::atlas_shell {

class AtlasCommitDiffDialog : public QDialog {
  Q_OBJECT

 public:
  explicit AtlasCommitDiffDialog(QWidget* parent = nullptr);

  void set_api_client(rp::dashboard::ApiClient* api);

  // Opens and fetches GET /lore/changes/<sha>/diff for the given commit metadata.
  void load_commit(const QString& full_sha,
                   const QString& date_iso = {},
                   const QString& author = {},
                   const QString& subject = {},
                   bool trigger_fetch = true);

  // Triggers an async fetch of GET /lore/changes/<sha>/diff for the active commit.
  void refresh();

  // Direct JSON injection for offline tests and fixture verification.
  bool load_diff_json(const std::string& json_text, std::string* error_out = nullptr);

  // Per-file collapse controls.
  void set_file_collapsed(size_t index, bool collapsed);
  bool is_file_collapsed(size_t index) const;
  void expand_all_files();
  void collapse_all_files();

  // Inspection getters for smoke tests.
  QString commit_sha() const { return commit_sha_; }
  const CommitDiffPayload& payload() const { return payload_; }
  int file_count() const { return static_cast<int>(file_cards_.size()); }
  bool is_truncated() const { return payload_.truncated; }
  QString last_copied_sha() const { return last_copied_sha_; }
  rp::dashboard::common::ScreenStatusStrip* status_strip() const { return status_strip_; }

 signals:
  void open_source_requested(const QString& file_rel, int new_line);
  void commit_hash_copied(const QString& full_sha);
  void diff_load_completed(bool ok);

 private:
  struct FileCardWidgets {
    QPushButton* toggle_btn = nullptr;
    QWidget* body_widget = nullptr;
    bool collapsed = false;
    QString path;
    int added = 0;
    int removed = 0;
    int hunk_count = 0;
  };

  void build_ui();
  void update_header();
  void rebuild_file_cards();
  void clear_file_cards();
  void sync_file_card_visual(size_t index);
  void copy_sha_to_clipboard();

  rp::dashboard::ApiClient* api_ = nullptr;
  uint64_t fetch_generation_ = 0;

  QString commit_sha_;
  QString commit_date_;
  QString commit_author_;
  QString commit_subject_;
  QString last_copied_sha_;

  CommitDiffPayload payload_;
  std::vector<FileCardWidgets> file_cards_;

  QPushButton* sha_btn_ = nullptr;
  QLabel* meta_label_ = nullptr;
  QLabel* subject_label_ = nullptr;
  QLabel* stats_label_ = nullptr;
  QPushButton* expand_all_btn_ = nullptr;
  QPushButton* collapse_all_btn_ = nullptr;
  QPushButton* reload_btn_ = nullptr;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QFrame* truncation_banner_ = nullptr;
  QLabel* truncation_label_ = nullptr;
  QScrollArea* scroll_area_ = nullptr;
  QWidget* cards_host_ = nullptr;
  QVBoxLayout* cards_layout_ = nullptr;
};

}  // namespace rp::dashboard::atlas_shell
