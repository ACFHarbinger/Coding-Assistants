#include "media_panel.hpp"

#include <QDesktopServices>
#include <QDoubleSpinBox>
#include <QDragEnterEvent>
#include <QDropEvent>
#include <QFile>
#include <QFileDialog>
#include <QFileInfo>
#include <QHBoxLayout>
#include <QIcon>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMessageBox>
#include <QMimeData>
#include <QPainter>
#include <QNetworkReply>
#include <QPointer>
#include <QProgressBar>
#include <QPushButton>
#include <QSplitter>
#include <QStackedWidget>
#include <QUrl>
#include <QVBoxLayout>

#ifdef RP_PLAYTESTS_HAS_MULTIMEDIA
#include <QAudioOutput>
#include <QMediaPlayer>
#include <QVideoWidget>
#endif

#include "net/api_client.hpp"
#include "qt_json.hpp"

namespace rp::dashboard::playtests {

class FitImageView : public QWidget {
 public:
  explicit FitImageView(QWidget* parent = nullptr) : QWidget(parent) {
    setMinimumSize(200, 160);
    setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Expanding);
  }
  void set_pixmap(const QPixmap& p) {
    pix_ = p;
    update();
  }
  bool has_image() const { return !pix_.isNull(); }

 protected:
  void paintEvent(QPaintEvent*) override {
    QPainter p(this);
    p.fillRect(rect(), palette().window());
    if (pix_.isNull()) return;
    const QPixmap scaled = pix_.scaled(size(), Qt::KeepAspectRatio, Qt::SmoothTransformation);
    p.drawPixmap((width() - scaled.width()) / 2, (height() - scaled.height()) / 2, scaled);
  }

 private:
  QPixmap pix_;
};

namespace {
constexpr int kTimestampNone = -1;
}

bool MediaPanel::has_video_player() {
#ifdef RP_PLAYTESTS_HAS_MULTIMEDIA
  return true;
#else
  return false;
#endif
}

MediaPanel::MediaPanel(QWidget* parent) : QWidget(parent) {
  connect(this, &MediaPanel::video_ready, this, &MediaPanel::play_local_video);
  setAcceptDrops(true);
  auto* layout = new QVBoxLayout(this);
  auto* bar = new QHBoxLayout();
  auto* add_btn = new QPushButton(tr("Add files..."), this);
  delete_btn_ = new QPushButton(tr("Delete"), this);
  bar->addWidget(add_btn);
  bar->addWidget(delete_btn_);
  bar->addWidget(new QLabel(tr("or drop png/jpg/webp (25 MB) and mp4/webm (200 MB) here"), this));
  bar->addStretch();
  layout->addLayout(bar);
  status_ = new QLabel(this);
  status_->setWordWrap(true);
  layout->addWidget(status_);

  auto* split = new QSplitter(Qt::Horizontal, this);
  grid_ = new QListWidget(split);
  grid_->setViewMode(QListView::IconMode);
  grid_->setIconSize(QSize(120, 90));
  grid_->setResizeMode(QListView::Adjust);
  grid_->setMovement(QListView::Static);
  grid_->setWordWrap(true);
  grid_->setGridSize(QSize(140, 130));
  grid_->setMinimumWidth(300);

  auto* right = new QWidget(split);
  auto* rl = new QVBoxLayout(right);
  rl->setContentsMargins(0, 0, 0, 0);
  stack_ = new QStackedWidget(right);
  message_ = new QLabel(tr("Select a media item to view it."), stack_);
  message_->setAlignment(Qt::AlignCenter);
  message_->setWordWrap(true);
  stack_->addWidget(message_);
  image_ = new FitImageView(stack_);
  stack_->addWidget(image_);
#ifdef RP_PLAYTESTS_HAS_MULTIMEDIA
  video_ = new QVideoWidget(stack_);
  stack_->addWidget(video_);
#endif
  rl->addWidget(stack_, 1);

  auto* controls = new QHBoxLayout();
  play_btn_ = new QPushButton(tr("Play / pause"), right);
  open_btn_ = new QPushButton(tr("Open with system viewer"), right);
  controls->addWidget(play_btn_);
  controls->addWidget(open_btn_);
  progress_ = new QProgressBar(right);
  progress_->setRange(0, 100);
  progress_->setMaximumWidth(260);
  cancel_btn_ = new QPushButton(tr("Cancel download"), right);
  controls->addWidget(progress_);
  controls->addWidget(cancel_btn_);
  progress_->setVisible(false);
  cancel_btn_->setVisible(false);
  controls->addStretch();
  rl->addLayout(controls);

  auto* meta = new QHBoxLayout();
  meta->addWidget(new QLabel(tr("Caption"), right));
  caption_ = new QLineEdit(right);
  caption_->setMaxLength(500);
  meta->addWidget(caption_, 1);
  meta->addWidget(new QLabel(tr("Timestamp (s)"), right));
  timestamp_ = new QDoubleSpinBox(right);
  timestamp_->setRange(kTimestampNone, 86400);
  timestamp_->setDecimals(1);
  timestamp_->setSpecialValueText(tr("none"));
  timestamp_->setValue(kTimestampNone);
  meta->addWidget(timestamp_);
  save_btn_ = new QPushButton(tr("Save caption"), right);
  meta->addWidget(save_btn_);
  rl->addLayout(meta);
  split->setStretchFactor(1, 1);
  layout->addWidget(split, 1);

  connect(add_btn, &QPushButton::clicked, this, [this] {
    const QStringList files = QFileDialog::getOpenFileNames(
        this, tr("Add playtest media"), QString(),
        tr("Media (*.png *.jpg *.jpeg *.webp *.mp4 *.webm)"));
    if (!files.isEmpty()) upload_files(files);
  });
  connect(grid_, &QListWidget::currentRowChanged, this, [this](int row) { select_row(row); });
  connect(delete_btn_, &QPushButton::clicked, this, [this] {
    const MediaItem* it = current_item();
    if (!it || !api_) return;
    if (QMessageBox::question(this, tr("Delete media"),
                              tr("Delete \"%1\" from this session?")
                                  .arg(QString::fromStdString(it->filename))) != QMessageBox::Yes)
      return;
    QPointer<MediaPanel> self(this);
    api_->delete_json(QString::fromStdString(media_path(sid_, it->id)),
                      [self](const ApiResponse& r) {
                        if (!self) return;
                        if (!r.ok) return self->set_status(error_text(r), true);
                        self->set_status(tr("Media deleted."));
                        emit self->session_changed();
                      });
  });
  connect(save_btn_, &QPushButton::clicked, this, [this] {
    const MediaItem* it = current_item();
    if (!it || !api_) return;
    std::optional<double> ts;
    if (timestamp_->value() > kTimestampNone) ts = timestamp_->value();
    const auto body = to_qjson(build_media_patch(caption_->text().toStdString(), ts));
    QPointer<MediaPanel> self(this);
    api_->patch_json(QString::fromStdString(media_path(sid_, it->id)), body,
                     [self](const ApiResponse& r) {
                       if (!self) return;
                       if (!r.ok) return self->set_status(error_text(r), true);
                       self->set_status(tr("Caption saved."));
                       emit self->session_changed();
                     });
  });
  connect(play_btn_, &QPushButton::clicked, this, [this] {
#ifdef RP_PLAYTESTS_HAS_MULTIMEDIA
    ensure_player();
    if (player_->playbackState() == QMediaPlayer::PlayingState) player_->pause();
    else player_->play();
#endif
  });
  connect(open_btn_, &QPushButton::clicked, this, [this] {
    if (!current_file_.isEmpty()) QDesktopServices::openUrl(QUrl::fromLocalFile(current_file_));
  });
  connect(cancel_btn_, &QPushButton::clicked, this, [this] {
    discard_video();
    message_->setText(tr("Download cancelled."));
    stack_->setCurrentWidget(message_);
  });
  play_btn_->setVisible(has_video_player());
  open_btn_->setVisible(false);
  play_btn_->setEnabled(false);
}

MediaPanel::~MediaPanel() { discard_video(); }

int MediaPanel::item_count() const { return grid_->count(); }
QString MediaPanel::status_text() const { return status_->text(); }
void MediaPanel::select_index(int row) { grid_->setCurrentRow(row); }

const MediaItem* MediaPanel::current_item() const {
  const int row = grid_->currentRow();
  if (row < 0 || row >= static_cast<int>(items_.size())) return nullptr;
  return &items_[row];
}

void MediaPanel::set_status(const QString& text, bool error) {
  status_->setStyleSheet(error ? QStringLiteral("color: #c0392b;") : QString());
  status_->setText(text);
}

void MediaPanel::ensure_player() {
#ifdef RP_PLAYTESTS_HAS_MULTIMEDIA
  if (player_) return;
  player_ = new QMediaPlayer(this);
  audio_ = new QAudioOutput(this);
  player_->setAudioOutput(audio_);
  player_->setVideoOutput(video_);
#endif
}

void MediaPanel::stop_video() {
#ifdef RP_PLAYTESTS_HAS_MULTIMEDIA
  if (player_) {
    player_->stop();
    player_->setSource(QUrl());
  }
#endif
}

void MediaPanel::discard_video() {
  if (download_) download_->abort();  // its callback sees a stale token and deletes the file
  download_.clear();
  progress_->setVisible(false);
  cancel_btn_->setVisible(false);
  stop_video();
  if (!current_file_.isEmpty()) QFile::remove(current_file_);
  current_file_.clear();
}

void MediaPanel::clear() { set_session(std::string(), {}); }

void MediaPanel::set_session(const std::string& sid, const std::vector<MediaItem>& items) {
  const QString keep = grid_->currentItem() ? grid_->currentItem()->data(Qt::UserRole).toString()
                                            : QString();
  const bool same_session = (sid == sid_);
  sid_ = sid;
  items_ = items;
  const int gen = ++generation_;
  grid_->blockSignals(true);
  grid_->clear();
  int select = -1;
  for (int i = 0; i < static_cast<int>(items_.size()); ++i) {
    const auto& m = items_[i];
    const QString label = !m.caption.empty() ? QString::fromStdString(m.caption)
                                             : QString::fromStdString(m.filename);
    auto* li = new QListWidgetItem(
        QStringLiteral("%1%2").arg(m.kind == "video" ? QStringLiteral("[video] ") : QString(), label),
        grid_);
    li->setData(Qt::UserRole, QString::fromStdString(m.id));
    li->setToolTip(QString::fromStdString(m.filename + " - " + format_bytes(m.bytes)));
    if (same_session && li->data(Qt::UserRole).toString() == keep) select = i;
    if (api_ && !m.thumb.empty()) {
      QPointer<MediaPanel> self(this);
      const QString mid = QString::fromStdString(m.id);
      api_->get_bytes(QString::fromStdString(media_path(sid_, m.id, true)),
                      [self, gen, mid](const ApiResponse& r) {
                        if (!self || gen != self->generation_ || !r.ok) return;
                        QPixmap pm;
                        if (!pm.loadFromData(r.raw_body)) return;
                        for (int j = 0; j < self->grid_->count(); ++j) {
                          auto* it = self->grid_->item(j);
                          if (it->data(Qt::UserRole).toString() == mid) {
                            it->setIcon(QIcon(pm));
                            break;
                          }
                        }
                      });
    }
  }
  grid_->blockSignals(false);
  if (select >= 0) {
    grid_->setCurrentRow(select);
    // keep viewer as is; only refresh caption fields
    const auto& m = items_[select];
    caption_->setText(QString::fromStdString(m.caption));
    timestamp_->setValue(m.timestamp_s ? *m.timestamp_s : kTimestampNone);
  } else {
    grid_->setCurrentRow(-1);
    select_row(-1);
  }
}

void MediaPanel::select_row(int row) {
  ++view_token_;
  discard_video();
  open_btn_->setVisible(false);
  play_btn_->setEnabled(false);
  const bool valid = row >= 0 && row < static_cast<int>(items_.size());
  delete_btn_->setEnabled(valid);
  save_btn_->setEnabled(valid);
  if (!valid) {
    caption_->clear();
    timestamp_->setValue(kTimestampNone);
    message_->setText(tr("Select a media item to view it."));
    stack_->setCurrentWidget(message_);
    return;
  }
  const auto& m = items_[row];
  caption_->setText(QString::fromStdString(m.caption));
  timestamp_->setValue(m.timestamp_s ? *m.timestamp_s : kTimestampNone);
  load_viewer(m);
}

void MediaPanel::load_viewer(const MediaItem& item) {
  message_->setText(tr("Loading %1...").arg(QString::fromStdString(item.filename)));
  stack_->setCurrentWidget(message_);
  if (!api_) return;
  if (item.kind == "video") return load_video(item);
  const int token = view_token_;
  QPointer<MediaPanel> self(this);
  api_->get_bytes(QString::fromStdString(media_path(sid_, item.id)),
                  [self, token](const ApiResponse& r) {
                    if (!self || token != self->view_token_) return;
                    if (!r.ok) {
                      self->message_->setText(error_text(r));
                      return;
                    }
                    QPixmap pm;
                    if (!pm.loadFromData(r.raw_body)) {
                      self->message_->setText(tr("Cannot decode this image."));
                      return;
                    }
                    self->image_->set_pixmap(pm);
                    self->stack_->setCurrentWidget(self->image_);
                  });
}

// Videos are streamed to a file in temp_ chunk by chunk (never a whole-file
// QByteArray) and played once complete: QMediaPlayer cannot send the bearer
// header, and the token must never go into a URL, so it plays the local copy.
void MediaPanel::load_video(const MediaItem& item) {
  if (!temp_.isValid()) {
    message_->setText(tr("No temporary directory available for video."));
    return;
  }
  const int token = view_token_;
  const QString ext = QFileInfo(QString::fromStdString(item.filename)).suffix().toLower();
  const QString path = temp_.filePath(QStringLiteral("%1-%2.%3")
                                          .arg(QString::fromStdString(item.id), QString::number(token),
                                               ext.isEmpty() ? QStringLiteral("mp4") : ext));
  auto* file = new QFile(path);
  if (!file->open(QIODevice::WriteOnly)) {
    delete file;
    message_->setText(tr("Cannot write the temporary video file."));
    return;
  }
  current_file_ = path;
  progress_->setValue(0);
  progress_->setVisible(true);
  cancel_btn_->setVisible(true);
  QPointer<MediaPanel> self(this);
  const QString fname = QString::fromStdString(item.filename);
  download_ = api_->get_to_device(
      QString::fromStdString(media_path(sid_, item.id)), file,
      [self, token, fname](qint64 got, qint64 total) {
        if (!self || token != self->view_token_) return;
        if (total > 0) self->progress_->setValue(static_cast<int>(got * 100 / total));
        self->message_->setText(tr("Downloading %1 (%2)...").arg(fname, QString::fromStdString(format_bytes(got))));
      },
      [self, token, path](const ApiResponse& r) {
        if (!self || token != self->view_token_) {
          QFile::remove(path);  // cancelled or superseded
          return;
        }
        self->download_.clear();
        self->progress_->setVisible(false);
        self->cancel_btn_->setVisible(false);
        if (!r.ok) {
          QFile::remove(path);
          self->current_file_.clear();
          self->message_->setText(error_text(r));
          return;
        }
        self->open_btn_->setVisible(true);
        emit self->video_ready(path);
      });
}

void MediaPanel::play_local_video(const QString& path) {
#ifdef RP_PLAYTESTS_HAS_MULTIMEDIA
  ensure_player();
  player_->setSource(QUrl::fromLocalFile(path));
  stack_->setCurrentWidget(video_);
  play_btn_->setEnabled(true);
  player_->play();
#else
  message_->setText(
      tr("Video playback needs QtMultimedia, which this build does not "
         "include. Use \"Open with system viewer\" to watch it."));
  QDesktopServices::openUrl(QUrl::fromLocalFile(path));
#endif
}

void MediaPanel::dragEnterEvent(QDragEnterEvent* e) {
  if (e->mimeData()->hasUrls()) e->acceptProposedAction();
}

void MediaPanel::dropEvent(QDropEvent* e) {
  QStringList paths;
  for (const QUrl& u : e->mimeData()->urls()) {
    if (u.isLocalFile()) paths << u.toLocalFile();
  }
  if (!paths.isEmpty()) {
    e->acceptProposedAction();
    upload_files(paths);
  }
}

int MediaPanel::upload_files(const QStringList& paths) {
  if (!api_ || sid_.empty()) {
    set_status(tr("Select or create a session before adding media."), true);
    return 0;
  }
  int accepted = 0;
  QStringList problems;
  for (const QString& path : paths) {
    const QFileInfo info(path);
    QFile f(path);
    if (!info.isFile() || !f.open(QIODevice::ReadOnly)) {
      problems << tr("%1: cannot read file").arg(info.fileName());
      continue;
    }
    const QByteArray head = f.read(16);
    f.close();
    const auto check = check_upload(info.fileName().toStdString(), info.size(),
                                    head.toStdString());
    if (!check.ok) {
      problems << QStringLiteral("%1: %2").arg(info.fileName(), QString::fromStdString(check.error));
      continue;
    }
    upload_queue_ << path;
    ++accepted;
  }
  if (!problems.isEmpty()) set_status(tr("Skipped - %1").arg(problems.join("; ")), true);
  if (accepted > 0 && !uploading_) start_next_upload();
  return accepted;
}

void MediaPanel::start_next_upload() {
  if (upload_queue_.isEmpty()) {
    uploading_ = false;
    if (upload_changed_) {
      upload_changed_ = false;
      emit session_changed();
    }
    return;
  }
  uploading_ = true;
  const QString path = upload_queue_.takeFirst();
  const QFileInfo info(path);
  auto* file = new QFile(path);
  if (!file->open(QIODevice::ReadOnly)) {
    delete file;
    set_status(tr("Cannot read %1").arg(info.fileName()), true);
    start_next_upload();
    return;
  }
  set_status(tr("Uploading %1 (%2 queued)...").arg(info.fileName(), QString::number(upload_queue_.size())));
  QPointer<MediaPanel> self(this);
  const QString fname = info.fileName();
  api_->post_device(
      QString::fromStdString(media_path(sid_, "")), file,
      {{"X-File-Name", QByteArray::fromStdString(percent_encode(fname.toStdString()))}},
      [self, fname](const ApiResponse& r) {
        if (!self) return;
        if (r.ok) {
          self->upload_changed_ = true;
          self->set_status(tr("Uploaded %1.").arg(fname));
        } else {
          self->set_status(tr("%1: %2").arg(fname, error_text(r)), true);
        }
        self->start_next_upload();
      });
}

}  // namespace rp::dashboard::playtests
