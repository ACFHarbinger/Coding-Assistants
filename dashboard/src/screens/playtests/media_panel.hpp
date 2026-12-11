#pragma once

// Media gallery for one playtest session: thumbnail grid, image viewer, video
// player (QtMultimedia when built in, otherwise open-with-system), caption and
// timestamp editing, delete, and drag-and-drop / "Add files" upload with
// client-side type/size pre-checks. Nothing is cached outside a QTemporaryDir.

#include <QPixmap>
#include <QPointer>
#include <QStringList>
#include <QTemporaryDir>
#include <QWidget>

#include <string>
#include <vector>

#include "playtests_model.hpp"

class QDoubleSpinBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QProgressBar;
class QPushButton;
class QNetworkReply;
class QStackedWidget;
#ifdef RP_PLAYTESTS_HAS_MULTIMEDIA
class QAudioOutput;
class QMediaPlayer;
class QVideoWidget;
#endif

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::playtests {

class FitImageView;

class MediaPanel : public QWidget {
  Q_OBJECT
 public:
  explicit MediaPanel(QWidget* parent = nullptr);
  ~MediaPanel() override;
  void set_api(rp::dashboard::ApiClient* api) { api_ = api; }
  void set_session(const std::string& sid, const std::vector<MediaItem>& items);
  void clear();
  // Pre-checks every path (type, size, magic bytes) and uploads the valid ones
  // one at a time. Returns the number of files accepted for upload.
  int upload_files(const QStringList& paths);
  static bool has_video_player();
  int item_count() const;
  QString status_text() const;
  // Test hooks: the video file currently downloaded/playing (empty if none) and
  // the panel's private temp directory.
  void select_index(int row);
  QString current_video_file() const { return current_file_; }
  QString temp_dir_path() const { return temp_.path(); }

 signals:
  void session_changed();
  void video_ready(const QString& path);

 protected:
  void dragEnterEvent(QDragEnterEvent* e) override;
  void dropEvent(QDropEvent* e) override;

 private:
  void select_row(int row);
  void load_viewer(const MediaItem& item);
  void start_next_upload();
  void set_status(const QString& text, bool error = false);
  void stop_video();
  void discard_video();  // abort any download, release and delete the temp video
  void load_video(const MediaItem& item);
  void play_local_video(const QString& path);
  void ensure_player();  // QMediaPlayer/QAudioOutput: creating them probes PipeWire
  const MediaItem* current_item() const;

  rp::dashboard::ApiClient* api_ = nullptr;
  std::string sid_;
  std::vector<MediaItem> items_;
  int generation_ = 0;
  int view_token_ = 0;
  QStringList upload_queue_;
  bool uploading_ = false;
  bool upload_changed_ = false;
  QTemporaryDir temp_;
  QString current_file_;  // downloaded video file in temp_
  QPointer<QNetworkReply> download_;

  QListWidget* grid_ = nullptr;
  QLabel* status_ = nullptr;
  QStackedWidget* stack_ = nullptr;
  QLabel* message_ = nullptr;
  FitImageView* image_ = nullptr;
  QLineEdit* caption_ = nullptr;
  QDoubleSpinBox* timestamp_ = nullptr;
  QPushButton* delete_btn_ = nullptr;
  QPushButton* save_btn_ = nullptr;
  QPushButton* open_btn_ = nullptr;
  QPushButton* play_btn_ = nullptr;
  QProgressBar* progress_ = nullptr;
  QPushButton* cancel_btn_ = nullptr;
#ifdef RP_PLAYTESTS_HAS_MULTIMEDIA
  QMediaPlayer* player_ = nullptr;
  QAudioOutput* audio_ = nullptr;
  QVideoWidget* video_ = nullptr;
#endif
};

}  // namespace rp::dashboard::playtests
