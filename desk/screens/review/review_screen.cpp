// Qt 6 Widgets layer for the native desk Review screen (#219). See review_screen.hpp.
#include "review_screen.hpp"

#include <QCheckBox>
#include <QComboBox>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QMenu>
#include <QNetworkAccessManager>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPixmap>
#include <QPlainTextEdit>
#include <QPointer>
#include <QPushButton>
#include <QScrollArea>
#include <QSlider>
#include <QSplitter>
#include <QStackedWidget>
#include <QStyle>
#include <QTextEdit>
#include <QToolButton>
#include <QTreeWidget>
#include <QVBoxLayout>

#include <algorithm>
#include <cmath>
#include <functional>

#if RP_DESK_HAS_CORE_SCREEN && __has_include("desk/core/api/api_client.hpp")
#include "desk/core/api/api_client.hpp"
#define RP_REVIEW_HAS_API_CLIENT 1
#else
#define RP_REVIEW_HAS_API_CLIENT 0
#endif

#include "meta_panel_widget.hpp"

#if defined(RP_REVIEW_WITH_PLAYER) && RP_REVIEW_WITH_PLAYER
#include "clip_player_widget.hpp"
#define RP_REVIEW_CLIP_PLAYERS 1
#else
#define RP_REVIEW_CLIP_PLAYERS 0
#endif

namespace rp::desk::review {

namespace {

QString qstr(const std::string& s) { return QString::fromStdString(s); }

std::string stdstr(const QString& s) { return s.toStdString(); }

// Maps a QKeyEvent to the key names review_action_for_key understands.
QString key_name(const QKeyEvent* event) {
  switch (event->key()) {
    case Qt::Key_Left: return QStringLiteral("Left");
    case Qt::Key_Right: return QStringLiteral("Right");
    case Qt::Key_Escape: return QStringLiteral("Escape");
    case Qt::Key_Plus: return QStringLiteral("+");
    case Qt::Key_Equal: return QStringLiteral("=");
    case Qt::Key_Minus: return QStringLiteral("-");
    case Qt::Key_Underscore: return QStringLiteral("_");
    case Qt::Key_0: return QStringLiteral("0");
    default: return event->text();
  }
}

QString pretty_json(const JsonValue& v, int depth = 0) {
  const QString pad = QStringLiteral("  ").repeated(depth);
  const QString child_pad = QStringLiteral("  ").repeated(depth + 1);
  switch (v.type) {
    case JsonValue::Type::Array: {
      if (v.array.empty()) return QStringLiteral("[]");
      QString out = QStringLiteral("[\n");
      bool first = true;
      for (const JsonValue& item : v.array) {
        if (!first) out += QStringLiteral(",\n");
        first = false;
        out += child_pad + pretty_json(item, depth + 1);
      }
      out += QStringLiteral("\n") + pad + QStringLiteral("]");
      return out;
    }
    case JsonValue::Type::Object: {
      if (v.object.empty()) return QStringLiteral("{}");
      QString out = QStringLiteral("{\n");
      bool first = true;
      for (const auto& [key, value] : v.object) {
        if (!first) out += QStringLiteral(",\n");
        first = false;
        out += child_pad + QStringLiteral("\"") + qstr(key) + QStringLiteral("\": ") +
               pretty_json(value, depth + 1);
      }
      out += QStringLiteral("\n") + pad + QStringLiteral("}");
      return out;
    }
    default:
      return qstr(json_stringify(v));
  }
}

QString mark_for(const Verdict& verdict) {
  if (verdict.verdict == "keep") return QStringLiteral("keep");
  if (verdict.verdict == "reject") return QStringLiteral("reject");
  return QStringLiteral("maybe");
}

}  // namespace

ReviewWidget::ReviewWidget(QWidget* parent) : QWidget(parent), nam_(new QNetworkAccessManager(this)) {
  build_ui();
  refresh_all();
}

void ReviewWidget::set_base_url(const QString& base_url) {
  const QString clean =
      base_url.endsWith(QLatin1Char('/')) ? base_url.left(base_url.size() - 1) : base_url;
  if (clean == base_url_) return;
  base_url_ = clean;
  // The meta panel issues its own /media/meta* fetches; keep it on the same base.
  if (meta_panel_) meta_panel_->set_base_url(base_url_);
  // The constructor already kicked a load against the previous (default) URL;
  // a later URL change (shell attach, standalone embedder) must reload, or the
  // screen sits empty until the user manually re-navigates.
  refresh_all();
}

void ReviewWidget::apply_nav_string(const std::string& hash) { apply_nav(parse_review_nav(hash)); }

void ReviewWidget::apply_nav(const ReviewNav& nav) {
  if (nav.library.has_value()) library_ = *nav.library;
  if (nav.type.has_value()) type_filter_ = *nav.type;
  dir_ = nav.dir;
  unreviewed_only_ = nav.unreviewed_only;
  linked_worktrees_ = nav.worktrees;
  linked_.clear();
  for (const std::string& path : nav.paths) linked_.push_back(parse_linked_path(path, library_));
  open_key_.clear();
  query_.clear();
  if (search_edit_) search_edit_->setText(QString());
  refresh_all();
}

// ---------------------------------------------------------------------------
// UI construction

void ReviewWidget::build_ui() {
  auto* root = new QVBoxLayout(this);
  auto* header = new QVBoxLayout();
  header->setContentsMargins(0, 0, 0, 0);

  error_label_ = new QLabel(this);
  error_label_->setStyleSheet(QStringLiteral("color: #c0392b;"));
  error_label_->setVisible(false);
  notice_label_ = new QLabel(this);
  notice_label_->setStyleSheet(QStringLiteral("color: #1e8449;"));
  notice_label_->setVisible(false);
  header->addWidget(error_label_);
  header->addWidget(notice_label_);

  library_tabs_ = new QWidget(this);
  library_tabs_->setLayout(new QHBoxLayout());
  library_tabs_->layout()->setContentsMargins(0, 0, 0, 0);
  header->addWidget(library_tabs_);

  type_tabs_ = new QWidget(this);
  type_tabs_->setLayout(new QHBoxLayout());
  type_tabs_->layout()->setContentsMargins(0, 0, 0, 0);
  header->addWidget(type_tabs_);

  auto* toolbar = new QHBoxLayout();
  toolbar->setContentsMargins(0, 0, 0, 0);
  unreviewed_check_ = new QCheckBox(QStringLiteral("Unreviewed only"), this);
  include_sub_check_ = new QCheckBox(QStringLiteral("Include subfolders"), this);
  search_edit_ = new QLineEdit(this);
  search_edit_->setPlaceholderText(QStringLiteral("Filter by filename, variant, or seed…"));
  search_edit_->setClearButtonEnabled(true);
  count_label_ = new QLabel(this);
  auto* smaller = new QToolButton(this);
  smaller->setText(QStringLiteral("−"));
  auto* larger = new QToolButton(this);
  larger->setText(QStringLiteral("+"));
  thumb_slider_ = new QSlider(Qt::Horizontal, this);
  thumb_slider_->setRange(kThumbMin, kThumbMax);
  thumb_slider_->setValue(thumb_px_);
  thumb_slider_->setMaximumWidth(160);
  auto* mark_folder = new QPushButton(QStringLiteral("Mark folder read"), this);
  auto* reload = new QPushButton(QStringLiteral("↻ Reload"), this);
  toolbar->addWidget(unreviewed_check_);
  toolbar->addWidget(include_sub_check_);
  toolbar->addWidget(search_edit_, /*stretch*/ 1);
  toolbar->addWidget(count_label_);
  toolbar->addWidget(smaller);
  toolbar->addWidget(thumb_slider_);
  toolbar->addWidget(larger);
  toolbar->addWidget(mark_folder);
  toolbar->addWidget(reload);
  header->addLayout(toolbar);
  root->addLayout(header);

  auto* splitter = new QSplitter(Qt::Horizontal, this);
  folder_tree_ = new QTreeWidget(splitter);
  folder_tree_->setHeaderLabel(QStringLiteral("Folders"));
  folder_tree_->setMaximumWidth(360);
  folder_tree_->setContextMenuPolicy(Qt::CustomContextMenu);
  splitter->addWidget(folder_tree_);

  auto* right = new QWidget(splitter);
  auto* right_layout = new QVBoxLayout(right);
  right_layout->setContentsMargins(0, 0, 0, 0);
  grid_layout_ = new QGridLayout();
  grid_layout_->setAlignment(Qt::AlignTop | Qt::AlignLeft);
  grid_scroll_ = new QScrollArea(right);
  auto* grid_host = new QWidget(grid_scroll_);
  grid_host->setLayout(grid_layout_);
  grid_scroll_->setWidget(grid_host);
  grid_scroll_->setWidgetResizable(true);
  right_layout->addWidget(grid_scroll_, /*stretch*/ 1);
  viewer_ = new QWidget(right);
  viewer_title_ = new QLabel(viewer_);
  auto* viewer_toolbar = new QHBoxLayout();
  auto* prev = new QPushButton(QStringLiteral("← Previous"), viewer_);
  auto* next = new QPushButton(QStringLiteral("Next →"), viewer_);
  auto* zoom_out = new QPushButton(QStringLiteral("−"), viewer_);
  auto* zoom_in = new QPushButton(QStringLiteral("+"), viewer_);
  auto* zoom_fit = new QPushButton(QStringLiteral("Fit (0)"), viewer_);
  auto* close = new QPushButton(QStringLiteral("Close (Esc)"), viewer_);
  viewer_toolbar->addWidget(prev);
  viewer_toolbar->addWidget(next);
  viewer_toolbar->addWidget(zoom_out);
  viewer_toolbar->addWidget(zoom_in);
  viewer_toolbar->addWidget(zoom_fit);
  viewer_toolbar->addStretch(1);
  viewer_toolbar->addWidget(close);
  viewer_image_ = new QLabel(viewer_);
  viewer_image_->setMinimumHeight(280);
  viewer_image_->setAlignment(Qt::AlignCenter);
  viewer_image_->setStyleSheet(QStringLiteral("background: #090605; color: #b0a090;"));
  // #224: page 0 = image/model label, page 1 = embedded clips + blind compare.
  viewer_stack_ = new QStackedWidget(viewer_);
  viewer_stack_->addWidget(viewer_image_);
  clip_players_host_ = new QWidget(viewer_);
  auto* clip_page_layout = new QVBoxLayout(clip_players_host_);
  clip_page_layout->setContentsMargins(0, 0, 0, 0);
  auto* compare_bar = new QHBoxLayout();
  compare_bar->addWidget(new QLabel(QStringLiteral("Compare with"), clip_players_host_));
  compare_combo_ = new QComboBox(clip_players_host_);
  compare_bar->addWidget(compare_combo_);
  play_both_btn_ = new QPushButton(QStringLiteral("Play both"), clip_players_host_);
  pause_both_btn_ = new QPushButton(QStringLiteral("Pause both"), clip_players_host_);
  step_back_btn_ = new QPushButton(QStringLiteral("Step both back"), clip_players_host_);
  step_fwd_btn_ = new QPushButton(QStringLiteral("Step both forward"), clip_players_host_);
  compare_bar->addWidget(play_both_btn_);
  compare_bar->addWidget(pause_both_btn_);
  compare_bar->addWidget(step_back_btn_);
  compare_bar->addWidget(step_fwd_btn_);
  compare_bar->addStretch(1);
  clip_page_layout->addLayout(compare_bar);
  viewer_stack_->addWidget(clip_players_host_);
  auto* verdict_row = new QHBoxLayout();
  verdict_row->addWidget(new QLabel(QStringLiteral("Verdict note:"), viewer_));
  watched_check_ = new QCheckBox(QStringLiteral("I watched every frame"), viewer_);
  verdict_row->addWidget(watched_check_);
  verdict_row->addStretch(1);
  note_edit_ = new QPlainTextEdit(viewer_);
  note_edit_->setMaximumHeight(64);
  auto* score_row = new QHBoxLayout();
  score_row->addWidget(new QLabel(QStringLiteral("Score (0–4):"), viewer_));
  for (int n = 0; n <= 4; ++n) {
    auto* button = new QPushButton(QString::number(n), viewer_);
    button->setCheckable(true);
    score_buttons_.push_back(button);
    score_row->addWidget(button);
  }
  score_row->addStretch(1);
  auto* submit_row = new QHBoxLayout();
  auto* keep = new QPushButton(QStringLiteral("Keep"), viewer_);
  auto* maybe = new QPushButton(QStringLiteral("Maybe"), viewer_);
  auto* reject = new QPushButton(QStringLiteral("Reject"), viewer_);
  submit_row->addWidget(keep);
  submit_row->addWidget(maybe);
  submit_row->addWidget(reject);
  submit_row->addStretch(1);
  last_verdict_label_ = new QLabel(viewer_);
  record_view_ = new QPlainTextEdit(viewer_);
  record_view_->setReadOnly(true);
  record_view_->setMaximumHeight(180);
  auto* viewer_layout_all = new QVBoxLayout(viewer_);
  viewer_layout_all->addWidget(viewer_title_);
  viewer_layout_all->addLayout(viewer_toolbar);
  viewer_layout_all->addWidget(viewer_stack_);
  viewer_layout_all->addLayout(verdict_row);
  viewer_layout_all->addWidget(note_edit_);
  viewer_layout_all->addLayout(score_row);
  viewer_layout_all->addLayout(submit_row);
  viewer_layout_all->addWidget(last_verdict_label_);
  viewer_layout_all->addWidget(record_view_);
  // #224: owner metadata editor (images) under the verdict form.
  meta_panel_ = new MetaPanelWidget(nam_, viewer_);
  meta_panel_->setObjectName(QStringLiteral("meta_panel"));
  meta_panel_->set_base_url(base_url_);
  QObject::connect(meta_panel_, &MetaPanelWidget::status_message, this,
                   [this](const QString& msg) { emit status_message(msg); });
  QObject::connect(meta_panel_, &MetaPanelWidget::saved, this, [this] { refresh_listing(); });
  viewer_layout_all->addWidget(meta_panel_);
  // #224: blind-compare verdict form (web: "Verdict · <compare file>").
  compare_note_edit_ = new QPlainTextEdit(viewer_);
  compare_note_edit_->setMaximumHeight(56);
  compare_note_edit_->setPlaceholderText(QStringLiteral("What you saw on this take"));
  compare_watched_check_ = new QCheckBox(QStringLiteral("I watched every frame of the compare clip"), viewer_);
  auto* compare_submit_row = new QHBoxLayout();
  auto* compare_keep = new QPushButton(QStringLiteral("Keep compare"), viewer_);
  auto* compare_maybe = new QPushButton(QStringLiteral("Maybe compare"), viewer_);
  auto* compare_reject = new QPushButton(QStringLiteral("Reject compare"), viewer_);
  compare_submit_row->addWidget(compare_keep);
  compare_submit_row->addWidget(compare_maybe);
  compare_submit_row->addWidget(compare_reject);
  compare_submit_row->addStretch(1);
  viewer_layout_all->addWidget(compare_watched_check_);
  viewer_layout_all->addWidget(compare_note_edit_);
  viewer_layout_all->addLayout(compare_submit_row);
  compare_watched_check_->setVisible(false);
  compare_note_edit_->setVisible(false);
  viewer_->setVisible(false);
  right_layout->addWidget(viewer_);
  splitter->addWidget(right);
  splitter->setStretchFactor(1, 1);
  root->addWidget(splitter, /*stretch*/ 1);

  connect(unreviewed_check_, &QCheckBox::toggled, this, [this](bool on) {
    unreviewed_only_ = on;
    apply_filter_and_rebuild();
  });
  connect(include_sub_check_, &QCheckBox::toggled, this, [this](bool on) {
    include_subfolders_ = on;
    refresh_listing();
  });
  connect(search_edit_, &QLineEdit::textChanged, this, [this](const QString& text) {
    query_ = stdstr(text);
    apply_filter_and_rebuild();
  });
  connect(thumb_slider_, &QSlider::valueChanged, this, [this](int value) {
    thumb_px_ = clamp_thumb(value);
    rebuild_grid();
  });
  connect(smaller, &QToolButton::clicked, this, [this] {
    thumb_px_ = clamp_thumb(static_cast<int>(std::lround(thumb_px_ * 0.8)));
    thumb_slider_->setValue(thumb_px_);
    rebuild_grid();
  });
  connect(larger, &QToolButton::clicked, this, [this] {
    thumb_px_ = clamp_thumb(static_cast<int>(std::lround(thumb_px_ * 1.25)));
    thumb_slider_->setValue(thumb_px_);
    rebuild_grid();
  });
  connect(mark_folder, &QPushButton::clicked, this, &ReviewWidget::on_mark_folder_read);
  connect(reload, &QPushButton::clicked, this, &ReviewWidget::on_reload);
  connect(folder_tree_, &QTreeWidget::itemExpanded, this, [this](QTreeWidgetItem* item) {
    if (item->childCount() == 1 && item->child(0)->data(0, Qt::UserRole + 2).toString() ==
                                        QStringLiteral("__loading__")) {
      QString rel = item->data(0, Qt::UserRole).toString();
      item->removeChild(item->child(0));
      // Lazy-load the subfolders of the expanded node.
      auto* placeholder_parent = item;
      const QString base_dir = rel;
      get_json(qstr(is_pack_root(library_) ? gallery_url(stdstr(base_dir), std::nullopt)
                                           : media_list_url(library_, stdstr(base_dir), std::nullopt)),
               [this, placeholder_parent](const QString& body) {
                 std::vector<std::string> dirs;
                 if (is_pack_root(library_)) {
                   if (auto listing = pack_listing_from_json(stdstr(body))) dirs = listing->dirs;
                 } else if (auto listing = media_listing_from_json(stdstr(body))) {
                   dirs = listing->dirs;
                 }
                 for (const std::string& name : dirs) {
                   auto* child = new QTreeWidgetItem(placeholder_parent);
                   child->setText(0, qstr(name) + QStringLiteral("/"));
                   const QString parent_rel = placeholder_parent->data(0, Qt::UserRole).toString();
                   child->setData(0, Qt::UserRole,
                                  parent_rel.isEmpty() ? qstr(name)
                                                       : parent_rel + QStringLiteral("/") + qstr(name));
                   child->addChild(new QTreeWidgetItem());
                   child->child(0)->setData(0, Qt::UserRole + 2, QStringLiteral("__loading__"));
                 }
                 placeholder_parent->setExpanded(true);
               });
    }
  });
  connect(folder_tree_, &QTreeWidget::itemClicked, this, [this](QTreeWidgetItem* item, int) {
    dir_ = stdstr(item->data(0, Qt::UserRole).toString());
    open_key_.clear();
    close_item();
    refresh_listing();
  });
  connect(folder_tree_, &QWidget::customContextMenuRequested, this, [this](const QPoint& pos) {
    QTreeWidgetItem* item = folder_tree_->itemAt(pos);
    if (!item || is_pack_root(library_)) return;
    const QString rel = item->data(0, Qt::UserRole).toString();
    QMenu menu(this);
    menu.addAction(QStringLiteral("Mark this folder read"), this, [this, rel] {
      post_mark_dir(stdstr(rel), false, library_);
    });
    menu.addAction(QStringLiteral("Mark folder + subfolders read"), this, [this, rel] {
      post_mark_dir(stdstr(rel), true, library_);
    });
    menu.exec(folder_tree_->viewport()->mapToGlobal(pos));
  });
  connect(prev, &QPushButton::clicked, this, [this] { step_open(-1); });
  connect(next, &QPushButton::clicked, this, [this] { step_open(1); });
  connect(zoom_out, &QPushButton::clicked, this, [this] {
    zoom_ = std::max(0.1, (zoom_.value_or(1.0)) * 0.8);
    rebuild_viewer();
  });
  connect(zoom_in, &QPushButton::clicked, this, [this] {
    zoom_ = std::min(4.0, (zoom_.value_or(1.0)) * 1.25);
    rebuild_viewer();
  });
  connect(zoom_fit, &QPushButton::clicked, this, [this] {
    zoom_.reset();
    rebuild_viewer();
  });
  connect(close, &QPushButton::clicked, this, [this] { close_item(); });
  connect(keep, &QPushButton::clicked, this, [this] { submit_verdict("keep"); });
  connect(maybe, &QPushButton::clicked, this, [this] { submit_verdict("maybe"); });
  connect(reject, &QPushButton::clicked, this, [this] { submit_verdict("reject"); });
  connect(compare_keep, &QPushButton::clicked, this, [this] { submit_compare_verdict("keep"); });
  connect(compare_maybe, &QPushButton::clicked, this, [this] { submit_compare_verdict("maybe"); });
  connect(compare_reject, &QPushButton::clicked, this, [this] { submit_compare_verdict("reject"); });
  // #224 blind compare transport.
  connect(compare_combo_, &QComboBox::currentIndexChanged, this, [this](int index) {
    compare_key_ = index > 0 ? stdstr(compare_combo_->itemData(index).toString()) : "";
    rebuild_viewer();
  });
  connect(play_both_btn_, &QPushButton::clicked, this, [this] {
    sync_group_.set_time(0, primary_clip_ ? primary_clip_->time_s() : 0.0);
    sync_group_.set_time(1, compare_clip_ ? compare_clip_->time_s() : 0.0);
    const std::vector<double> targets = sync_group_.play_both_targets();
#if RP_REVIEW_CLIP_PLAYERS
    if (primary_clip_) primary_clip_->restart_play();
    if (compare_clip_) compare_clip_->restart_play();
#endif
    (void)targets;
  });
  connect(pause_both_btn_, &QPushButton::clicked, this, [this] {
#if RP_REVIEW_CLIP_PLAYERS
    if (primary_clip_) primary_clip_->pause_playback();
    if (compare_clip_) compare_clip_->pause_playback();
#endif
  });
  connect(step_back_btn_, &QPushButton::clicked, this, [this] { sync_group_step(-1); });
  connect(step_fwd_btn_, &QPushButton::clicked, this, [this] { sync_group_step(1); });
  for (size_t i = 0; i < score_buttons_.size(); ++i) {
    connect(score_buttons_[i], &QPushButton::clicked, this, [this, i] {
      const bool was = score_buttons_[i]->isChecked();
      for (auto* button : score_buttons_) button->setChecked(false);
      score_buttons_[i]->setChecked(was);
    });
  }
}

// ---------------------------------------------------------------------------
// Status helpers

void ReviewWidget::set_error(const QString& msg) {
  error_label_->setText(msg);
  error_label_->setVisible(!msg.isEmpty());
}

void ReviewWidget::set_notice(const QString& msg) {
  notice_label_->setText(msg);
  notice_label_->setVisible(!msg.isEmpty());
}

// ---------------------------------------------------------------------------
// Network helpers (loopback control server)

void ReviewWidget::get_json(const QString& path, std::function<void(const QString&)> on_ok,
                            std::function<void(const QString&)> on_fail) {
  QNetworkRequest request{QUrl(base_url_ + path)};
  request.setHeader(QNetworkRequest::ContentTypeHeader, QStringLiteral("application/json"));
  QNetworkReply* reply = nam_->get(request);
  connect(reply, &QNetworkReply::finished, this, [this, reply, path, on_ok = std::move(on_ok),
                                                  on_fail = std::move(on_fail)] {
    const QByteArray body = reply->readAll();
    const bool ok = reply->error() == QNetworkReply::NoError;
    const QString err = reply->errorString();
    reply->deleteLater();
    if (ok) {
      on_ok(QString::fromUtf8(body));
    } else if (on_fail) {
      on_fail(err);
    } else {
      set_error(QStringLiteral("GET %1 failed: %2").arg(base_url_ + path, err));
    }
  });
}

void ReviewWidget::post_json(const QString& path, const std::string& body,
                             std::function<void(const QString&)> on_ok,
                             std::function<void(const QString&)> on_fail) {
  QNetworkRequest request{QUrl(base_url_ + path)};
  request.setHeader(QNetworkRequest::ContentTypeHeader, QStringLiteral("application/json"));
  QNetworkReply* reply = nam_->post(request, QByteArray::fromStdString(body));
  connect(reply, &QNetworkReply::finished, this, [this, reply, path, on_ok = std::move(on_ok),
                                                  on_fail = std::move(on_fail)] {
    const QByteArray body = reply->readAll();
    const bool ok = reply->error() == QNetworkReply::NoError;
    const QString err = reply->errorString();
    reply->deleteLater();
    if (ok) {
      if (on_ok) on_ok(QString::fromUtf8(body));
    } else {
      set_error(QStringLiteral("POST failed: %1").arg(err));
      if (on_fail) on_fail(err);
    }
  });
}

// ---------------------------------------------------------------------------
// Refresh orchestration

void ReviewWidget::on_reload() {
  ++tick_;
  refresh_all();
}

void ReviewWidget::refresh_all() {
  get_json(qstr(media_unreviewed_url(std::nullopt)), [this](const QString& body) {
    unreviewed_ = unreviewed_from_json(stdstr(body));
    rebuild_library_tabs();
    rebuild_type_tabs();
  });
  get_json(QStringLiteral("/media"), [this](const QString& body) {
    roots_ = roots_from_json(stdstr(body));
    rebuild_library_tabs();
  });
  refresh_listing();
}

void ReviewWidget::refresh_listing() {
  set_error(QString());
  set_notice(QString());
  // Generation guard: listings are fetched async; a stale response (from a
  // previous library/folder switch) must never overwrite newer state. Seen in
  // the real window: switching Packs -> Stills while the packs listing was
  // still in flight left the packs grid/tree on screen.
  const int generation = ++listing_generation_;
  const bool shared = is_shared_root(library_);
  const std::vector<std::string> trees =
      (!shared && !linked_worktrees_.empty()) ? linked_worktrees_ : std::vector<std::string>{};
  std::vector<std::string> list_urls;
  if (library_ == Library::Packs) {
    list_urls.push_back(gallery_url(dir_, std::nullopt));
  } else if (trees.empty()) {
    list_urls.push_back(media_list_url(library_, dir_, std::nullopt));
  } else {
    for (const std::string& tree : trees) list_urls.push_back(media_list_url(library_, dir_, tree));
  }

  auto consume = [this, generation](const std::vector<std::string>& bodies) {
    if (generation != listing_generation_) return;  // superseded by a newer refresh
    std::vector<GridItem> rows;
    std::vector<std::string> dirs;
    bool truncated = false;
    if (library_ == Library::Packs) {
      PackListing merged;
      for (const std::string& body : bodies) {
        if (auto listing = pack_listing_from_json(body)) {
          for (const std::string& d : listing->dirs)
            if (std::find(dirs.begin(), dirs.end(), d) == dirs.end()) dirs.push_back(d);
          merged.images.insert(merged.images.end(), listing->images.begin(), listing->images.end());
          truncated = truncated || listing->truncated;
        }
      }
      for (const PackImage& image : merged.images) {
        GridItem item;
        item.library = library_;
        item.name = image.name;
        item.kind = Kind::Image;
        item.worktree = image.worktree;
        item.reviewed = true;  // packs are read-only and count as reviewed
        item.rel = dir_.empty() ? image.name : dir_ + "/" + image.name;
        rows.push_back(std::move(item));
      }
    } else {
      std::vector<MediaListing> listings;
      for (const std::string& body : bodies) {
        if (auto listing = media_listing_from_json(body)) listings.push_back(*listing);
      }
      MediaListing merged = listings.size() == 1 ? listings[0] : merge_listings(listings);
      dirs = merged.dirs;
      truncated = merged.truncated;
      for (const MediaFile& file : merged.files) {
        GridItem item;
        item.library = library_;
        item.name = file.name;
        item.kind = file.kind;
        item.worktree = file.worktree;
        item.size = file.size;
        item.has_record = file.has_record;
        item.reviewed = file.reviewed;
        item.seen = file.seen;
        item.rel = dir_.empty() ? file.name : dir_ + "/" + file.name;
        rows.push_back(std::move(item));
      }
    }
    // Apply the client-side opened set so "New" clears like the web seenKeys.
    for (GridItem& item : rows) {
      if (seen_local_.count(seen_key_of(item))) item.seen = true;
    }
    items_ = std::move(rows);
    apply_filter_and_rebuild();
    count_label_->setText(truncated ? QStringLiteral("(list truncated)")
                                    : QStringLiteral("%1 items").arg(static_cast<int>(items_.size())));
    rebuild_folder_tree_with(dirs);
  };

  // Fetch every URL in parallel, then consume in order.
  auto bodies = std::make_shared<std::vector<std::string>>(list_urls.size());
  auto remaining = std::make_shared<int>(static_cast<int>(list_urls.size()));
  for (size_t i = 0; i < list_urls.size(); ++i) {
    get_json(qstr(list_urls[i]),
             [this, i, bodies, remaining, consume](const QString& body) {
               (*bodies)[i] = stdstr(body);
               if (--(*remaining) == 0) consume(*bodies);
             },
             [this, remaining, consume, bodies](const QString&) {
               // A tree missing the folder is skipped (server parity); an empty
               // body just parses to nothing.
               if (--(*remaining) == 0) consume(*bodies);
             });
  }

  // Verdicts + meta badges for the current folder.
  std::vector<std::string> verdict_urls;
  std::vector<std::string> meta_urls;
  if (library_ != Library::Packs) {
    if (trees.empty()) {
      verdict_urls.push_back(media_verdicts_url(library_, dir_, std::nullopt));
      meta_urls.push_back(media_meta_list_url(library_, dir_, std::nullopt));
    } else {
      for (const std::string& tree : trees) {
        verdict_urls.push_back(media_verdicts_url(library_, dir_, tree));
        meta_urls.push_back(media_meta_list_url(library_, dir_, tree));
      }
    }
  }
  if (!verdict_urls.empty()) {
    auto vbodies = std::make_shared<std::vector<std::string>>(verdict_urls.size());
    auto vremaining = std::make_shared<int>(static_cast<int>(verdict_urls.size()));
    for (size_t i = 0; i < verdict_urls.size(); ++i) {
      get_json(qstr(verdict_urls[i]),
               [this, i, vbodies, vremaining, generation](const QString& body) {
                 (*vbodies)[i] = stdstr(body);
                 if (--(*vremaining) == 0 && generation == listing_generation_) {
                   VerdictIndex merged;
                   for (const std::string& vb : *vbodies) {
                     JsonValue payload;
                     if (!json_parse(vb, payload)) continue;
                     VerdictIndex part = index_verdicts(payload);
                     merged.insert(part.begin(), part.end());
                   }
                   verdicts_ = std::move(merged);
                   apply_filter_and_rebuild();
                 }
               });
    }
    auto mbodies = std::make_shared<std::vector<JsonValue>>(meta_urls.size());
    auto mremaining = std::make_shared<int>(static_cast<int>(meta_urls.size()));
    for (size_t i = 0; i < meta_urls.size(); ++i) {
      get_json(qstr(meta_urls[i]),
               [this, i, mbodies, mremaining, generation](const QString& body) {
                 JsonValue payload;
                 json_parse(stdstr(body), payload);
                 (*mbodies)[i] = std::move(payload);
                 if (--(*mremaining) == 0 && generation == listing_generation_) {
                   std::map<std::string, MetaBadge> merged;
                   for (const JsonValue& payload : *mbodies) {
                     auto part = index_meta_badges(payload);
                     merged.insert(part.begin(), part.end());
                   }
                   badges_ = std::move(merged);
                 }
               });
    }
  } else {
    verdicts_.clear();
    badges_.clear();
  }
}

void ReviewWidget::rebuild_folder_tree_with(const std::vector<std::string>& dirs) {
  folder_tree_->clear();
  auto* root_item = new QTreeWidgetItem(folder_tree_);
  const QString label = library_ == Library::Packs
                            ? QStringLiteral("art_samples/")
                            : qstr(library_label(library_));
  root_item->setText(0, label);
  root_item->setData(0, Qt::UserRole, QString());
  for (const std::string& name : dirs) {
    auto* child = new QTreeWidgetItem(root_item);
    child->setText(0, qstr(name) + QStringLiteral("/"));
    // Full rel from the library root, not just the folder name: clicking a
    // subfolder below depth 1 otherwise fetches dir=<name> and 404s
    // ("unknown folder"), which also shifted the layout under the cursor.
    child->setData(0, Qt::UserRole,
                   qstr(dir_.empty() ? name : dir_ + "/" + name));
    child->addChild(new QTreeWidgetItem());
    child->child(0)->setData(0, Qt::UserRole + 2, QStringLiteral("__loading__"));
  }
  folder_tree_->expandItem(root_item);
  // Reveal the current dir inside the tree without emitting clicks.
  if (!dir_.empty()) {
    QTreeWidgetItem* node = root_item;
    const QStringList parts = qstr(dir_).split(QLatin1Char('/'));
    for (const QString& part : parts) {
      QTreeWidgetItem* found = nullptr;
      for (int i = 0; i < node->childCount(); ++i) {
        if (node->child(i)->text(0) == part + QStringLiteral("/")) {
          found = node->child(i);
          break;
        }
      }
      if (!found) break;
      folder_tree_->expandItem(found);
      node = found;
    }
    if (node && node != root_item) folder_tree_->setCurrentItem(node);
  }
}

void ReviewWidget::rebuild_folder_tree() { rebuild_folder_tree_with({}); }

// ---------------------------------------------------------------------------
// Tabs and breadcrumbs

void ReviewWidget::rebuild_library_tabs() {
  QLayout* layout = library_tabs_->layout();
  while (QLayoutItem* item = layout->takeAt(0)) {
    delete item->widget();
    delete item;
  }
  for (Library lib : all_libraries()) {
    auto* button = new QPushButton(qstr(library_label(lib)), library_tabs_);
    button->setCheckable(true);
    button->setChecked(lib == library_);
    long long count = 0;
    if (lib != Library::Packs) {
      const auto it = unreviewed_.by_root.find(library_id(lib));
      if (it != unreviewed_.by_root.end()) count = it->second;
    }
    const auto root_it = std::find_if(roots_.begin(), roots_.end(), [&](const auto& row) {
      return row.first == library_id(lib);
    });
    QString text = button->text();
    if (root_it != roots_.end() && !root_it->second && lib != Library::Packs) text += QStringLiteral(" (missing)");
    if (count > 0) text += QStringLiteral(" [%1]").arg(count);
    button->setText(text);
    if (lib != Library::Packs) {
      button->setContextMenuPolicy(Qt::CustomContextMenu);
      button->setToolTip(QStringLiteral("Right-click for Mark all as read"));
      connect(button, &QWidget::customContextMenuRequested, this, [this, lib](const QPoint& pos) {
        QMenu menu(this);
        menu.addAction(QStringLiteral("Mark whole library read"), this, [this, lib] {
          post_mark_dir("", true, lib);
        });
        menu.exec(static_cast<QWidget*>(sender())->mapToGlobal(pos));
      });
    }
    connect(button, &QPushButton::clicked, this, [this, lib] {
      if (lib == library_) return;
      library_ = lib;
      dir_.clear();
      open_key_.clear();
      close_item();
      query_.clear();
      search_edit_->setText(QString());
      refresh_all();
    });
    layout->addWidget(button);
  }
  if (auto* box = qobject_cast<QBoxLayout*>(layout)) box->addStretch(1);
}

void ReviewWidget::rebuild_type_tabs() {
  QLayout* layout = type_tabs_->layout();
  while (QLayoutItem* item = layout->takeAt(0)) {
    delete item->widget();
    delete item;
  }
  const TypeFilter filters[] = {TypeFilter::All, TypeFilter::Image, TypeFilter::Video, TypeFilter::Model};
  for (TypeFilter filter : filters) {
    auto* button = new QPushButton(qstr(type_filter_label(filter)), type_tabs_);
    button->setCheckable(true);
    button->setChecked(filter == type_filter_);
    long long count = 0;
    if (filter == TypeFilter::All) {
      count = unreviewed_.total;
    } else if (filter == TypeFilter::Image) {
      for (const char* root : {"concepts", "ui", "outfits"}) {
        const auto it = unreviewed_.by_root.find(root);
        if (it != unreviewed_.by_root.end()) count += it->second;
      }
    } else if (filter == TypeFilter::Video) {
      const auto it = unreviewed_.by_root.find("clips");
      if (it != unreviewed_.by_root.end()) count = it->second;
    } else {
      for (const char* root : {"models", "art_models"}) {
        const auto it = unreviewed_.by_root.find(root);
        if (it != unreviewed_.by_root.end()) count += it->second;
      }
    }
    if (count > 0) button->setText(button->text() + QStringLiteral(" [%1]").arg(count));
    connect(button, &QPushButton::clicked, this, [this, filter] {
      type_filter_ = filter;
      open_key_.clear();
      close_item();
      const Library dest = default_library_for_type(filter, library_);
      if (dest != library_) {
        library_ = dest;
        dir_.clear();
      }
      rebuild_library_tabs();
      rebuild_type_tabs();
      refresh_listing();
    });
    layout->addWidget(button);
  }
  if (auto* box = qobject_cast<QBoxLayout*>(layout)) box->addStretch(1);
}

void ReviewWidget::rebuild_breadcrumbs() {
  // The folder tree covers navigation; breadcrumbs stay in the header label.
  count_label_->setToolTip(dir_.empty() ? QStringLiteral("/root") : qstr("/" + dir_));
}

// ---------------------------------------------------------------------------
// Grid and filtering

void ReviewWidget::apply_filter_and_rebuild() {
  ItemFilter filter;
  filter.type = type_filter_;
  filter.query = query_;
  filter.unreviewed_only = unreviewed_only_;
  filter.linked = linked_;
  filtered_ = filter_items(items_, filter, verdicts_);
  rebuild_breadcrumbs();
  rebuild_grid();
  rebuild_viewer();
}

void ReviewWidget::rebuild_grid() {
  while (QLayoutItem* item = grid_layout_->takeAt(0)) {
    delete item->widget();
    delete item;
  }
  const int columns = std::max(1, grid_scroll_->viewport()->width() / std::max(1, thumb_px_ + 24));
  for (size_t i = 0; i < filtered_.size(); ++i) {
    const GridItem& item = filtered_[i];
    auto* cell = new QToolButton(grid_scroll_->widget());
    cell->setToolButtonStyle(Qt::ToolButtonTextUnderIcon);
    cell->setFixedWidth(thumb_px_ + 24);
    cell->setText(qstr(item.name));
    cell->setProperty("review_key", qstr(item_key(item)));
    const bool unreviewed = is_new_item(item, verdicts_);
    const bool open = item_key(item) == open_key_;
    QString cell_style = QStringLiteral("QToolButton { border: 2px solid %1; border-radius: 4px; padding: 2px; }")
                             .arg(open ? QStringLiteral("#d8a657") : unreviewed ? QStringLiteral("#7aa2f7")
                                                                                : QStringLiteral("#3a322c"));
    cell->setStyleSheet(cell_style);
    cell->setCheckable(true);
    cell->setChecked(open);
    QString caption = qstr(thumbnail_caption(item, verdicts_));
    const auto badge_it = badges_.find(badge_key(item_rel(item, ""), item.worktree));
    if (badge_it == badges_.end()) {
      const auto bare = badges_.find(item_rel(item, ""));
      if (bare != badges_.end() && !bare->second.tier.empty())
        caption += QStringLiteral("\ntier ") + qstr(bare->second.tier);
    } else if (!badge_it->second.tier.empty()) {
      caption += QStringLiteral("\ntier ") + qstr(badge_it->second.tier);
    }
    if (unreviewed) caption += QStringLiteral("\nNew");
    cell->setToolTip(caption);
    // Placeholder glyph per kind until a thumbnail arrives.
    cell->setIconSize(QSize(thumb_px_, thumb_px_));
    if (item.kind == Kind::Video) {
      cell->setIcon(style()->standardIcon(QStyle::SP_MediaPlay));
    } else if (item.kind == Kind::Model) {
      cell->setIcon(style()->standardIcon(QStyle::SP_FileDialogDetailedView));
    } else {
      cell->setIcon(style()->standardIcon(QStyle::SP_FileDialogContentsView));
    }
    const std::string key = item_key(item);
    const std::string url =
        is_pack_root(item.library)
            ? gallery_image_url(item_rel(item, ""), item.worktree, tick_)
            : media_file_url(item.library, item_rel(item, ""), item.worktree);
    QNetworkRequest thumb_request{QUrl(base_url_ + qstr(url))};
    QNetworkReply* thumb_reply = nam_->get(thumb_request);
    // QPointer: rebuild_grid() deletes the cells while thumbnail fetches are
    // still in flight; a raw capture would setIcon() on a freed button.
    const QPointer<QToolButton> cell_guard(cell);
    connect(thumb_reply, &QNetworkReply::finished, this, [this, cell_guard, thumb_reply] {
      const QByteArray bytes = thumb_reply->readAll();
      thumb_reply->deleteLater();
      QPixmap pixmap;
      if (cell_guard && pixmap.loadFromData(bytes)) {
        cell_guard->setIcon(QIcon(pixmap.scaled(thumb_px_, thumb_px_, Qt::KeepAspectRatio,
                                                Qt::SmoothTransformation)));
      }
    });
    cell->setContextMenuPolicy(Qt::CustomContextMenu);
    connect(cell, &QWidget::customContextMenuRequested, this, [this, item](const QPoint& pos) {
      if (is_pack_root(item.library)) return;
      QMenu menu(this);
      menu.addAction(QStringLiteral("Mark read"), this, [this, item] { mark_seen_local(item); });
      menu.exec(static_cast<QWidget*>(sender())->mapToGlobal(pos));
    });
    connect(cell, &QToolButton::clicked, this, [this, key] { open_item(key); });
    grid_layout_->addWidget(cell, static_cast<int>(i / columns), static_cast<int>(i % columns));
  }
}

// ---------------------------------------------------------------------------
// Viewer

const GridItem* find_by_key(const std::vector<GridItem>& items, const std::string& key) {
  for (const GridItem& item : items) {
    if (item_key(item) == key) return &item;
  }
  return nullptr;
}

void ReviewWidget::open_item(const std::string& key) {
  open_key_ = key;
  compare_key_.clear();
  if (compare_combo_) compare_combo_->setCurrentIndex(0);
  apply_filter_and_rebuild();  // updates highlight + viewer
  const GridItem* item = find_by_key(filtered_, key);
  if (!item) item = find_by_key(items_, key);
  if (item && !is_pack_root(item->library)) mark_seen_local(*item);
}

void ReviewWidget::close_item() {
  open_key_.clear();
#if RP_REVIEW_CLIP_PLAYERS
  if (primary_clip_) primary_clip_->pause_playback();
  if (compare_clip_) compare_clip_->pause_playback();
#endif
  if (meta_panel_) meta_panel_->clear();
  if (viewer_) viewer_->setVisible(false);
}

void ReviewWidget::step_open(int delta) {
  if (filtered_.empty()) return;
  const GridItem* current = find_by_key(filtered_, open_key_);
  size_t index = current ? static_cast<size_t>(current - filtered_.data()) : 0;
  index = (index + delta + filtered_.size()) % filtered_.size();
  open_item(item_key(filtered_[index]));
}

void ReviewWidget::mark_seen_local(const GridItem& item) {
  if (is_reviewed(item, verdicts_) || is_seen(item)) return;
  const std::string key = seen_key_of(item);
  if (marking_seen_.count(key)) return;
  marking_seen_.insert(key);
  seen_local_.insert(key);
  post_seen(item);
  // Clear the New badge locally without a full reload (web seenKeys behavior).
  for (GridItem& row : items_) {
    if (seen_key_of(row) == key) row.seen = true;
  }
  for (GridItem& row : filtered_) {
    if (seen_key_of(row) == key) row.seen = true;
  }
  if (unreviewed_.total > 0) --unreviewed_.total;
  auto it = unreviewed_.by_root.find(library_id(item.library));
  if (it != unreviewed_.by_root.end() && it->second > 0) --it->second;
  rebuild_library_tabs();
  rebuild_type_tabs();
  rebuild_grid();
}

void ReviewWidget::post_seen(const GridItem& item) {
  const std::string rel = item_rel(item, "");
  const std::string seen_key = seen_key_of(item);
  post_json(QStringLiteral("/media/seen"),
            seen_request_json(item.library, rel, item.worktree),
            [this, seen_key](const QString&) {
              marking_seen_.erase(seen_key);
              emit status_message(QStringLiteral("Marked read"));
            });
}

void ReviewWidget::post_mark_dir(const std::string& dir_rel, bool recursive, Library root) {
  set_error(QString());
  set_notice(QString());
  const std::optional<std::string> tree =
      linked_worktrees_.size() == 1 && !is_shared_root(root) ? std::optional(linked_worktrees_[0])
                                                             : std::nullopt;
  post_json(QStringLiteral("/media/seen/dir"), seen_dir_request_json(root, dir_rel, tree, recursive),
            [this, recursive](const QString& body) {
              const MarkDirResult result = mark_dir_result_from_json(stdstr(body));
              set_notice(qstr(format_mark_notice(result, recursive)));
              ++tick_;
              refresh_all();
            });
}

void ReviewWidget::on_mark_folder_read() {
  if (is_pack_root(library_)) return;
  post_mark_dir(dir_, true, library_);
}

void ReviewWidget::rebuild_viewer() {
  const GridItem* item = find_by_key(filtered_, open_key_);
  if (!item) item = find_by_key(items_, open_key_);
  if (!open_key_.empty() && item) {
    viewer_->setVisible(true);
    QString title = qstr(item->name);
    if (item->worktree) title += QStringLiteral(" · ") + qstr(*item->worktree);
    title += QStringLiteral(" · ") + qstr(kind_string(item->kind));
    if (const auto seed = extract_seed(item->name)) title += QStringLiteral(" · seed ") + qstr(*seed);
    viewer_title_->setText(title);
    const std::string url =
        is_pack_root(item->library)
            ? gallery_image_url(item_rel(*item, ""), item->worktree, tick_)
            : media_file_url(item->library, item_rel(*item, ""), item->worktree);
    if (item->kind == Kind::Image) {
      viewer_stack_->setCurrentIndex(0);
      if (is_pack_root(item->library)) {
        meta_panel_->clear();
      } else {
        meta_panel_->load(library_id(item->library), item_rel(*item, ""), item->worktree);
      }
      QNetworkRequest request{QUrl(base_url_ + qstr(url))};
      QNetworkReply* reply = nam_->get(request);
      connect(reply, &QNetworkReply::finished, this, [this, reply] {
        const QByteArray bytes = reply->readAll();
        reply->deleteLater();
        QPixmap pixmap;
        if (pixmap.loadFromData(bytes)) {
          const double factor = zoom_.value_or(0.0);  // 0 = fit width
          const int target_w = factor > 0 ? static_cast<int>(pixmap.width() * factor)
                                          : std::min(920, viewer_image_->width() - 12);
          viewer_image_->setPixmap(pixmap.scaledToWidth(std::max(64, target_w),
                                                        Qt::SmoothTransformation));
        } else {
          viewer_image_->setText(QStringLiteral("(could not decode image)"));
        }
      });
    } else if (item->kind == Kind::Video) {
      meta_panel_->clear();
      // Blind-compare dropdown: every other video in the filtered grid.
      // blockSignals: repopulating the combo re-emits currentIndexChanged,
      // whose handler calls rebuild_viewer() again — unguarded that recurses
      // until the stack overflows (crashed the real window on compare pick).
      compare_combo_->blockSignals(true);
      compare_combo_->clear();
      compare_combo_->addItem(QStringLiteral("(none)"), QString());
      for (const GridItem& candidate : compare_candidates(filtered_, open_key_)) {
        QString label = qstr(candidate.name);
        if (candidate.worktree) label += QStringLiteral(" · ") + qstr(*candidate.worktree);
        compare_combo_->addItem(label, qstr(item_key(candidate)));
      }
      const int wanted = compare_key_.empty()
                             ? 0
                             : compare_combo_->findData(qstr(compare_key_));
      compare_combo_->setCurrentIndex(std::max(0, wanted));
      compare_combo_->blockSignals(false);
      rebuild_clip_area();
    } else {
      viewer_stack_->setCurrentIndex(0);
      meta_panel_->clear();
      viewer_image_->setText(QStringLiteral("3D model preview is a follow-up (web GlbViewer); the file stays listed here."));
    }
    // Verdict form pre-fill, like the web useEffect on openRel.
    const Verdict* prior = nullptr;
    auto it = verdicts_.find(verdict_key(item_rel(*item, ""), item->worktree));
    if (it == verdicts_.end()) it = verdicts_.find(item_rel(*item, ""));
    if (it != verdicts_.end()) prior = &it->second;
    note_edit_->blockSignals(true);
    note_edit_->setPlainText(prior ? qstr(prior->note) : QString());
    note_edit_->blockSignals(false);
    watched_check_->setChecked(prior && prior->watched_all);
    for (auto* button : score_buttons_) button->setChecked(false);
    if (prior && prior->has_score && prior->score >= 0 &&
        prior->score < static_cast<int>(score_buttons_.size()))
      score_buttons_[static_cast<size_t>(prior->score)]->setChecked(true);
    QString last = prior ? QStringLiteral("Last verdict: ") + mark_for(*prior) : QString();
    if (prior && prior->watched_all) last += QStringLiteral(", watched every frame");
    if (prior && prior->has_score) last += QStringLiteral(", score %1/4").arg(prior->score);
    if (prior && !prior->note.empty()) last += QStringLiteral(" — ") + qstr(prior->note);
    last_verdict_label_->setText(last);
    // Take record details.
    if (!is_pack_root(item->library)) {
      get_json(qstr(media_info_url(item->library, item_rel(*item, ""), item->worktree)),
               [this](const QString& body) {
                 long long size = 0;
                 JsonValue record;
                 if (media_info_from_json(stdstr(body), size, record) && !record.is_null()) {
                   record_view_->setPlainText(pretty_json(record));
                   record_view_->setVisible(true);
                   clip_fps_ = frame_rate_from_record(record);
                 } else {
                   record_view_->setVisible(false);
                   clip_fps_ = 16.0;
                 }
#if RP_REVIEW_CLIP_PLAYERS
                 if (primary_clip_) primary_clip_->set_take_fps(clip_fps_);
                 if (compare_clip_) compare_clip_->set_take_fps(clip_fps_);
#endif
               });
    } else {
      record_view_->setVisible(false);
    }
  } else {
    viewer_->setVisible(false);
  }
}

void ReviewWidget::rebuild_clip_area() {
#if RP_REVIEW_CLIP_PLAYERS
  const GridItem* item = find_by_key(filtered_, open_key_);
  if (!item || item->kind != Kind::Video) return;
  viewer_stack_->setCurrentIndex(1);
  const std::string rel = item_rel(*item, "");
  const std::string url = base_url_.toStdString() + media_file_url(item->library, rel, item->worktree);

  sync_group_.clear();
  if (!primary_clip_) {
    primary_clip_ = new ClipPlayerWidget(clip_players_host_);
    QObject::connect(primary_clip_, &ClipPlayerWidget::watched, this, [this] {
      watched_check_->setChecked(true);  // web onWatched -> watched_all
    });
    qobject_cast<QVBoxLayout*>(clip_players_host_->layout())->addWidget(primary_clip_);
  }
  primary_clip_->set_take_fps(clip_fps_);
  primary_clip_->open(qstr(url));
  sync_group_.add_player(0.0);

  const std::optional<GridItem> target = compare_target(filtered_, compare_key_);
  const bool compare_active =
      target.has_value() && !is_pack_root(target->library) && item_key(*target) != open_key_;
  if (compare_active) {
    if (!compare_clip_) {
      compare_clip_ = new ClipPlayerWidget(clip_players_host_);
      qobject_cast<QVBoxLayout*>(clip_players_host_->layout())->addWidget(compare_clip_);
    }
    const std::string target_rel = item_rel(*target, "");
    const std::string target_url =
        base_url_.toStdString() + media_file_url(target->library, target_rel, target->worktree);
    compare_clip_->set_take_fps(clip_fps_);
    compare_clip_->open(qstr(target_url));
    compare_clip_->setVisible(true);
    sync_group_.add_player(0.0);
    // Compare verdict pre-fill from the prior verdict, like the web effect.
    auto it = verdicts_.find(verdict_key(target_rel, target->worktree));
    if (it == verdicts_.end()) it = verdicts_.find(target_rel);
    compare_note_edit_->blockSignals(true);
    compare_note_edit_->setPlainText(it != verdicts_.end() ? qstr(it->second.note) : QString());
    compare_note_edit_->blockSignals(false);
    compare_watched_check_->setChecked(it != verdicts_.end() && it->second.watched_all);
  } else if (compare_clip_) {
    compare_clip_->pause_playback();
    compare_clip_->setVisible(false);
  }
  const bool has_compare = compare_clip_ && compare_clip_->isVisibleTo(clip_players_host_);
  play_both_btn_->setVisible(has_compare);
  pause_both_btn_->setVisible(has_compare);
  step_back_btn_->setVisible(has_compare);
  step_fwd_btn_->setVisible(has_compare);
  compare_note_edit_->setVisible(has_compare);
  compare_watched_check_->setVisible(has_compare);
#else
  viewer_stack_->setCurrentIndex(0);
  viewer_image_->setText(QStringLiteral("Embedded clip playback needs the #217 Extract player target; watch clips in Extract."));
#endif
}

void ReviewWidget::sync_group_step(int delta_frames) {
#if RP_REVIEW_CLIP_PLAYERS
  if (primary_clip_) {
    sync_group_.set_time(0, primary_clip_->time_s());
    sync_group_.set_duration(0, primary_clip_->duration_s());
  }
  if (compare_clip_ && compare_clip_->isVisibleTo(clip_players_host_)) {
    sync_group_.set_time(1, compare_clip_->time_s());
    sync_group_.set_duration(1, compare_clip_->duration_s());
  }
  const std::vector<double> targets = sync_group_.step_both_targets(delta_frames, clip_fps_);
  if (primary_clip_ && targets.size() > 0) primary_clip_->seek_to_s(targets[0]);
  if (compare_clip_ && compare_clip_->isVisibleTo(clip_players_host_) && targets.size() > 1)
    compare_clip_->seek_to_s(targets[1]);
#endif
}

void ReviewWidget::submit_compare_verdict(const std::string& verdict) {
  const std::optional<GridItem> target = compare_target(filtered_, compare_key_);
  if (!target || is_pack_root(target->library)) return;
  const std::string rel = item_rel(*target, "");
  post_json(QStringLiteral("/media/verdict"),
            verdict_request_json(target->library, rel, verdict, stdstr(compare_note_edit_->toPlainText()),
                                 compare_watched_check_->isChecked(), target->worktree, std::nullopt),
            [this](const QString&) {
              emit status_message(QStringLiteral("Compare verdict saved"));
              set_notice(QStringLiteral("Compare verdict saved."));
              refresh_listing();
            });
}

void ReviewWidget::submit_verdict(const std::string& verdict) {
  const GridItem* item = find_by_key(filtered_, open_key_);
  if (!item || is_pack_root(item->library)) return;
  std::optional<int> score;
  for (size_t i = 0; i < score_buttons_.size(); ++i) {
    if (score_buttons_[i]->isChecked()) score = static_cast<int>(i);
  }
  const std::string rel = item_rel(*item, "");
  post_json(QStringLiteral("/media/verdict"),
            verdict_request_json(item->library, rel, verdict, stdstr(note_edit_->toPlainText()),
                                 watched_check_->isChecked(), item->worktree, score),
            [this](const QString&) {
              emit status_message(QStringLiteral("Verdict saved"));
              set_notice(QStringLiteral("Verdict saved."));
              refresh_listing();  // picks up reviewed flags + latest verdicts
            });
}

void ReviewWidget::keyPressEvent(QKeyEvent* event) {
  // Text edits keep their keys; the web flow only handles bare shortcuts.
  if (qobject_cast<QLineEdit*>(focusWidget()) || qobject_cast<QPlainTextEdit*>(focusWidget()) ||
      qobject_cast<QTextEdit*>(focusWidget())) {
    QWidget::keyPressEvent(event);
    return;
  }
  const auto action = review_action_for_key(stdstr(key_name(event)), !open_key_.empty());
  if (!action.has_value()) {
    QWidget::keyPressEvent(event);
    return;
  }
  event->accept();
  switch (*action) {
    case ReviewAction::Prev: step_open(-1); break;
    case ReviewAction::Next: step_open(1); break;
    case ReviewAction::Close: close_item(); break;
    case ReviewAction::ToggleZoom:
      zoom_ = zoom_.has_value() ? std::optional<double>() : std::optional(1.0);
      rebuild_viewer();
      break;
    case ReviewAction::ZoomIn:
      zoom_ = std::min(4.0, (zoom_.value_or(1.0)) * 1.25);
      rebuild_viewer();
      break;
    case ReviewAction::ZoomOut:
      zoom_ = std::max(0.1, (zoom_.value_or(1.0)) * 0.8);
      rebuild_viewer();
      break;
    case ReviewAction::ZoomFit:
      zoom_.reset();
      rebuild_viewer();
      break;
  }
}

#if RP_DESK_HAS_CORE_SCREEN
ReviewScreen::ReviewScreen() = default;

rp::desk::ScreenDescriptor ReviewScreen::descriptor() const {
  return {"review", "Review", "Art Review",
          "Review generated stills, clips and 3D models; keep/maybe/reject verdicts."};
}

void ReviewScreen::attach(const rp::desk::ScreenContext& ctx) {
#if RP_REVIEW_HAS_API_CLIENT
  if (ctx.api) {
    widget_.set_base_url(QString::fromStdString(ctx.api->base_url().origin));
  }
#endif
  // Surface ReviewWidget status lines through the shell status bar when wired.
  QObject::connect(&widget_, &ReviewWidget::status_message, &widget_,
                   [ctx](const QString& msg) {
                     if (ctx.set_status) ctx.set_status(msg.toStdString());
                   });
}

void ReviewScreen::on_activated(const rp::desk::NavigationRequest& request) {
  std::string hash = "#/" + request.screen_id;
  bool first = true;
  for (const auto& [key, value] : request.params) {
    hash += first ? "?" : "&";
    first = false;
    hash += key + "=" + value;
  }
  widget_.apply_nav_string(hash);
}
#endif

}  // namespace rp::desk::review
