// Qt 6 Widgets layer for the native dashboard Review screen (#219). See review_screen.hpp.
#include "review_screen.hpp"

#include <QApplication>
#include <QCheckBox>
#include <QChildEvent>
#include <QColor>
#include <QDateTime>
#include <QEvent>
#include <QFile>
#include <QFrame>
#include <QFileInfo>
#include <QPalette>
#include <QSettings>
#include <QSizePolicy>
#include <QTimer>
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

#if RP_DASHBOARD_HAS_CORE_SCREEN && __has_include("dashboard/core/api/api_client.hpp")
#include "dashboard/core/api/api_client.hpp"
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

namespace rp::dashboard::review {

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

bool escape_leaves(const QWidget* widget) {
  return qobject_cast<const QLineEdit*>(widget) || qobject_cast<const QPlainTextEdit*>(widget) ||
         qobject_cast<const QTextEdit*>(widget) || qobject_cast<const QComboBox*>(widget);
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
  setFocusPolicy(Qt::StrongFocus);
  thumbs_ = new ThumbnailProvider(this);
  QObject::connect(thumbs_, &ThumbnailProvider::thumbReady, this,
                   &ReviewWidget::on_thumb_ready);
  build_ui();
  restore_session();
  refresh_all();
}

void ReviewWidget::set_base_url(const QString& base_url) {
  const QString clean =
      base_url.endsWith(QLatin1Char('/')) ? base_url.left(base_url.size() - 1) : base_url;
  if (clean == base_url_) return;
  base_url_ = clean;
  if (thumbs_) thumbs_->set_http_fallback_base(base_url_);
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
  error_label_->setWordWrap(true);
  error_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
  error_label_->setVisible(false);
  notice_label_ = new QLabel(this);
  notice_label_->setStyleSheet(QStringLiteral("color: #1e8449;"));
  notice_label_->setWordWrap(true);
  notice_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
  notice_label_->setVisible(false);
  header->addWidget(error_label_);
  header->addWidget(notice_label_);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  status_strip_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
  status_strip_->setMinimumWidth(0);
  header->insertWidget(0, status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { refresh_all(); });

  library_tabs_ = new QWidget(this);
  library_tabs_->setLayout(new QHBoxLayout());
  library_tabs_->layout()->setContentsMargins(0, 0, 0, 0);
  auto* lib_scroll = new QScrollArea(this);
  lib_scroll->setObjectName(QStringLiteral("reviewLibraryScroll"));
  lib_scroll->setFrameShape(QFrame::NoFrame);
  lib_scroll->setWidgetResizable(true);
  lib_scroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAsNeeded);
  lib_scroll->setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  lib_scroll->setWidget(library_tabs_);
  lib_scroll->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
  lib_scroll->setMinimumHeight(48);
  lib_scroll->setMaximumHeight(56);
  header->addWidget(lib_scroll);

  type_tabs_ = new QWidget(this);
  type_tabs_->setLayout(new QHBoxLayout());
  type_tabs_->layout()->setContentsMargins(0, 0, 0, 0);
  header->addWidget(type_tabs_);

  auto* filters = new QHBoxLayout();
  filters->setContentsMargins(0, 0, 0, 0);
  auto* toolbar = new QHBoxLayout();
  toolbar->setContentsMargins(0, 0, 0, 0);
  unreviewed_check_ = new QCheckBox(QStringLiteral("Unreviewed only"), this);
  include_sub_check_ = new QCheckBox(QStringLiteral("Include subfolders"), this);
  search_edit_ = new QLineEdit(this);
  search_edit_->setPlaceholderText(QStringLiteral("Filter by filename, variant, or seed…"));
  search_edit_->setClearButtonEnabled(true);
  search_edit_->setMinimumWidth(80);
  search_edit_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
  count_label_ = new QLabel(this);
  count_label_->setObjectName(QStringLiteral("mutedLabel"));
  count_label_->setWordWrap(true);
  count_label_->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Preferred);
  count_label_->setMinimumWidth(72);
  auto* smaller = new QToolButton(this);
  smaller->setText(QStringLiteral("−"));
  auto* larger = new QToolButton(this);
  larger->setText(QStringLiteral("+"));
  thumb_slider_ = new QSlider(Qt::Horizontal, this);
  thumb_slider_->setRange(kThumbMin, kThumbMax);
  thumb_slider_->setValue(thumb_px_);
  thumb_slider_->setMaximumWidth(160);
  thumb_slider_->setMinimumWidth(72);
  thumb_slider_->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Fixed);
  auto* mark_folder = new QPushButton(QStringLiteral("Mark folder read"), this);
  auto* reload = new QPushButton(QStringLiteral("↻ Reload"), this);
  reload->setToolTip(QStringLiteral("Reload this review set (F5)"));
  verdict_combo_ = new QComboBox(this);
  verdict_combo_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
  verdict_combo_->setMinimumContentsLength(8);
  verdict_combo_->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Fixed);
  for (VerdictFilter vf : {VerdictFilter::All, VerdictFilter::Keep, VerdictFilter::Maybe,
                           VerdictFilter::Reject, VerdictFilter::Unrated}) {
    verdict_combo_->addItem(QString::fromStdString(verdict_filter_label(vf)),
                            QString::fromStdString(verdict_filter_id(vf)));
  }
  tag_edit_ = new QLineEdit(this);
  tag_edit_->setPlaceholderText(QStringLiteral("Filter by tag…"));
  tag_edit_->setClearButtonEnabled(true);
  tag_edit_->setMaximumWidth(160);
  tag_edit_->setMinimumWidth(72);
  tag_edit_->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Fixed);
  mark_shown_btn_ = new QPushButton(QStringLiteral("Mark shown read"), this);
  filters->addWidget(unreviewed_check_);
  filters->addWidget(verdict_combo_);
  filters->addWidget(tag_edit_);
  filters->addWidget(include_sub_check_);
  filters->addWidget(search_edit_, /*stretch*/ 1);
  toolbar->addWidget(count_label_);
  toolbar->addWidget(smaller);
  toolbar->addWidget(thumb_slider_);
  toolbar->addWidget(larger);
  toolbar->addWidget(mark_folder);
  toolbar->addWidget(mark_shown_btn_);
  toolbar->addWidget(reload);
  header->addLayout(filters);
  header->addLayout(toolbar);
  keyboard_hint_ = new QLabel(qstr(review_keyboard_hint()), this);
  keyboard_hint_->setObjectName(QStringLiteral("mutedLabel"));
  keyboard_hint_->setWordWrap(true);
  keyboard_hint_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
  header->addWidget(keyboard_hint_);
  update_position_readout();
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
  viewer_title_->setWordWrap(true);
  viewer_title_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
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
  viewer_image_->setAutoFillBackground(true);
  {
    QPalette pal = viewer_image_->palette();
    pal.setColor(QPalette::Window, QColor(9, 6, 5));
    pal.setColor(QPalette::WindowText, pal.color(QPalette::PlaceholderText));
    viewer_image_->setPalette(pal);
  }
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
  last_verdict_label_->setObjectName(QStringLiteral("mutedLabel"));
  last_verdict_label_->setWordWrap(true);
  last_verdict_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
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
  // #224: overseer metadata editor (images) under the verdict form.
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
    save_library_state();
  });
  connect(include_sub_check_, &QCheckBox::toggled, this, [this](bool on) {
    include_subfolders_ = on;
    refresh_listing();
  });
  connect(search_edit_, &QLineEdit::textChanged, this, [this](const QString& text) {
    query_ = stdstr(text);
    apply_filter_and_rebuild();
  });
  connect(verdict_combo_, &QComboBox::currentIndexChanged, this, [this](int index) {
    Q_UNUSED(index);
    verdict_filter_ =
        parse_verdict_filter(verdict_combo_->currentData().toString().toStdString())
            .value_or(VerdictFilter::All);
    apply_filter_and_rebuild();
  });
  tag_debounce_ = new QTimer(this);
  tag_debounce_->setSingleShot(true);
  tag_debounce_->setInterval(200);
  connect(tag_edit_, &QLineEdit::textChanged, this, [this](const QString& text) {
    Q_UNUSED(text);
    tag_debounce_->start();
  });
  connect(tag_debounce_, &QTimer::timeout, this, [this] {
    reload_meta_index();
    tag_query_ = stdstr(tag_edit_->text());
    apply_filter_and_rebuild();
  });
  connect(mark_shown_btn_, &QPushButton::clicked, this, [this] { mark_shown_read(); });
  connect(thumb_slider_, &QSlider::valueChanged, this, [this](int value) {
    thumb_px_ = clamp_thumb(value);
    rebuild_grid();
    save_library_state();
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
  watch_keys(this);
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
  // Snapshot the base: set_base_url() supersedes every in-flight call, and a
  // stale reply (e.g. the constructor's load against the default URL) must
  // never paint the shared status strip.
  const QString req_base = base_url_;
  QNetworkRequest request{QUrl(base_url_ + path)};
  request.setHeader(QNetworkRequest::ContentTypeHeader, QStringLiteral("application/json"));
  QNetworkReply* reply = nam_->get(request);
  connect(reply, &QNetworkReply::finished, this, [this, reply, path, req_base, on_ok = std::move(on_ok),
                                                  on_fail = std::move(on_fail)] {
    const QByteArray body = reply->readAll();
    const bool ok = reply->error() == QNetworkReply::NoError;
    const auto qerr = reply->error();
    const QString err = reply->errorString();
    reply->deleteLater();
    if (ok) {
      on_ok(QString::fromUtf8(body));
    } else {
      // A missing folder (404) is skippable per-tree; anything else — above all
      // connection-level failures — must paint the shared status strip (#252),
      // unless a newer base URL already superseded this request.
      if (qerr != QNetworkReply::ContentNotFoundError && req_base == base_url_) {
        in_flight_ = 0;
        status_strip_->set_error(QStringLiteral("GET %1 failed: %2").arg(base_url_ + path, err));
      }
      if (on_fail) {
        on_fail(err);
      } else {
        set_error(QStringLiteral("GET %1 failed: %2").arg(base_url_ + path, err));
      }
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
  status_strip_->set_loading(QStringLiteral("Loading the library…"));
  // Generation guard: listings are fetched async; a stale response (from a
  // previous library/folder switch) must never overwrite newer state. Seen in
  // the real window: switching Packs -> Stills while the packs listing was
  // still in flight left the packs grid/tree on screen.
  const int generation = ++listing_generation_;
  const bool shared = is_shared_root(library_);
  const std::vector<std::string> trees =
      (!shared && !linked_worktrees_.empty()) ? linked_worktrees_ : std::vector<std::string>{};
  // A task link that names items but no folder lists each item's own folder, so items
  // spread across folders (boss-1/a.jpg, elite-3/b.jpg) all show up highlighted.
  std::vector<std::string> list_dirs{dir_};
  if (library_ != Library::Packs && dir_.empty() && !linked_.empty()) {
    list_dirs.clear();
    for (const LinkedPath& row : linked_) {
      if (row.library != library_) continue;
      if (std::find(list_dirs.begin(), list_dirs.end(), row.dir) == list_dirs.end())
        list_dirs.push_back(row.dir);
    }
    if (list_dirs.empty()) list_dirs.push_back(dir_);
  }
  std::vector<std::string> list_urls;
  std::vector<std::string> url_dirs;  // folder each listing URL covers
  if (library_ == Library::Packs) {
    list_urls.push_back(gallery_url(dir_, std::nullopt));
    url_dirs.push_back(dir_);
  } else {
    for (const std::string& d : list_dirs) {
      if (trees.empty()) {
        list_urls.push_back(media_list_url(library_, d, std::nullopt));
        url_dirs.push_back(d);
      } else {
        for (const std::string& tree : trees) {
          list_urls.push_back(media_list_url(library_, d, tree));
          url_dirs.push_back(d);
        }
      }
    }
  }
  const bool multi_dir = list_dirs.size() > 1;

  auto consume = [this, generation, trees, url_dirs, multi_dir](const std::vector<std::string>& bodies) {
    if (generation != listing_generation_) return;  // superseded by a newer refresh
    listing_applied_at_ = QDateTime::currentMSecsSinceEpoch();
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
      std::vector<std::string> listing_dirs;
      for (size_t i = 0; i < bodies.size(); ++i) {
        if (auto listing = media_listing_from_json(bodies[i])) {
          listings.push_back(*listing);
          listing_dirs.push_back(i < url_dirs.size() ? url_dirs[i] : dir_);
        }
      }
      if (multi_dir) {
        // Several folders: keep each file's own folder in its rel; no subfolder tree.
        for (size_t li = 0; li < listings.size(); ++li) {
          truncated = truncated || listings[li].truncated;
          const std::string& d = listing_dirs[li];
          for (const MediaFile& file : listings[li].files) {
            GridItem item;
            item.library = library_;
            item.name = file.name;
            item.kind = file.kind;
            item.worktree = file.worktree;
            item.size = file.size;
            item.mtime = file.mtime;
            item.has_record = file.has_record;
            item.reviewed = file.reviewed;
            item.seen = file.seen;
            item.rel = d.empty() ? file.name : d + "/" + file.name;
            rows.push_back(std::move(item));
          }
        }
        listings.clear();
      }
      MediaListing merged = listings.empty()        ? MediaListing{}
                            : listings.size() == 1 ? listings[0]
                                                   : merge_listings(listings);
      if (!multi_dir) {
        dirs = merged.dirs;
        truncated = merged.truncated;
      }
      for (const MediaFile& file : merged.files) {
        GridItem item;
        item.library = library_;
        item.name = file.name;
        item.kind = file.kind;
        item.worktree = file.worktree;
        item.size = file.size;
        item.mtime = file.mtime;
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
    listing_truncated_ = truncated;
    items_ = std::move(rows);
    apply_filter_and_rebuild();
    rebuild_folder_tree_with(dirs);
    // #240: "Include subfolders" expands the folder BFS-style (web parity:
    // <= 4 levels, <= 500 files), which is also the large-library view.
    if (!is_pack_root(library_) && trees.empty() && !multi_dir &&
        should_auto_expand(include_subfolders_, rows.size(), dirs.size())) {
      std::vector<std::string> subs;
      for (const std::string& name : dirs) subs.push_back(join_dir(dir_, name));
      expand_subfolders_bfs(subs, generation);
    }
  };

  // Fetch every URL in parallel, then consume in order.
  in_flight_ += static_cast<int>(list_urls.size());
  auto bodies = std::make_shared<std::vector<std::string>>(list_urls.size());
  auto remaining = std::make_shared<int>(static_cast<int>(list_urls.size()));
  for (size_t i = 0; i < list_urls.size(); ++i) {
    get_json(qstr(list_urls[i]),
             [this, i, bodies, remaining, consume](const QString& body) {
               if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
               (*bodies)[i] = stdstr(body);
               if (--(*remaining) == 0) consume(*bodies);
             },
             [this, remaining, consume, bodies](const QString&) {
               if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
               // A tree missing the folder is skipped (server parity); an empty
               // body just parses to nothing.
               if (--(*remaining) == 0) consume(*bodies);
             });
  }

  // Verdicts + meta badges for the current folder.
  std::vector<std::string> verdict_urls;
  std::vector<std::string> meta_urls;
  if (library_ != Library::Packs) {
    for (const std::string& d : list_dirs) {
      if (trees.empty()) {
        verdict_urls.push_back(media_verdicts_url(library_, d, std::nullopt));
        meta_urls.push_back(media_meta_list_url(library_, d, std::nullopt));
      } else {
        for (const std::string& tree : trees) {
          verdict_urls.push_back(media_verdicts_url(library_, d, tree));
          meta_urls.push_back(media_meta_list_url(library_, d, tree));
        }
      }
    }
  }
  if (!verdict_urls.empty()) {
    in_flight_ += static_cast<int>(verdict_urls.size());
    auto vbodies = std::make_shared<std::vector<std::string>>(verdict_urls.size());
    auto vremaining = std::make_shared<int>(static_cast<int>(verdict_urls.size()));
    for (size_t i = 0; i < verdict_urls.size(); ++i) {
      get_json(qstr(verdict_urls[i]),
               [this, i, vbodies, vremaining, generation](const QString& body) {
                 if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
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
    in_flight_ += static_cast<int>(meta_urls.size());
    auto mbodies = std::make_shared<std::vector<JsonValue>>(meta_urls.size());
    auto mremaining = std::make_shared<int>(static_cast<int>(meta_urls.size()));
    for (size_t i = 0; i < meta_urls.size(); ++i) {
      get_json(qstr(meta_urls[i]),
               [this, i, mbodies, mremaining, generation](const QString& body) {
                 if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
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

void ReviewWidget::expand_subfolders_bfs(std::vector<std::string> top_subs, int generation) {
  // Breadth-first expansion of subfolder listings (web policy: <= 4 levels,
  // <= 500 files). All state lives in shared pointers: the fetch callbacks
  // outlive this function. Each wave issues its fetches in parallel; deeper
  // subfolders queue for the next wave.
  struct Pending {
    std::string rel;
    int depth = 1;
  };
  auto queue = std::make_shared<std::vector<Pending>>();
  for (std::string& rel : top_subs) queue->push_back({std::move(rel), 1});
  auto collected = std::make_shared<std::vector<MediaFile>>();
  auto wave_remaining = std::make_shared<int>(0);
  auto run_wave = std::make_shared<std::function<void()>>();
  *run_wave = [this, generation, queue, collected, wave_remaining, run_wave]() {
    if (queue->empty()) {
      // Merge the prefixed files into the current listing.
      if (generation != listing_generation_) return;
      for (const MediaFile& file : *collected) {
        GridItem item;
        item.library = library_;
        item.name = file.name;
        item.kind = file.kind;
        item.worktree = file.worktree;
        item.size = file.size;
        item.mtime = file.mtime;
        item.has_record = file.has_record;
        item.reviewed = file.reviewed;
        item.seen = file.seen;
        item.rel = item.name;  // already prefixed by prefix_subfolder_files
        if (seen_local_.count(seen_key_of(item))) item.seen = true;
        items_.push_back(std::move(item));
      }
      apply_filter_and_rebuild();
      return;
    }
    std::vector<Pending> batch;
    batch.swap(*queue);
    *wave_remaining = static_cast<int>(batch.size());
    for (const Pending& pending : batch) {
      get_json(qstr(media_list_url(library_, pending.rel, std::nullopt)),
               [this, generation, pending, collected, wave_remaining, queue,
                run_wave](const QString& body) {
                 if (generation == listing_generation_) {
                   if (auto listing = media_listing_from_json(stdstr(body))) {
                     std::vector<MediaFile> prefixed =
                         prefix_subfolder_files(listing->files, pending.rel);
                     for (MediaFile& file : prefixed) collected->push_back(std::move(file));
                     if (pending.depth < kExpandMaxDepth &&
                         !expansion_cap_reached(collected->size())) {
                       for (const std::string& sub : listing->dirs) {
                         queue->push_back({join_dir(pending.rel, sub), pending.depth + 1});
                       }
                     }
                   }
                 }
                 if (--(*wave_remaining) == 0) (*run_wave)();
               },
               [wave_remaining, run_wave](const QString&) {
                 if (--(*wave_remaining) == 0) (*run_wave)();
               });
    }
  };
  (*run_wave)();
}

ReviewWidget::ThumbPerf ReviewWidget::last_thumb_perf() const {
  ThumbPerf perf;
  perf.thumbs_ready = thumbs_ready_count_;
  perf.thumbs_total = thumbs_total_count_;
  if (listing_applied_at_ > 0 && first_thumb_ready_at_ > 0) {
    perf.listing_to_first_thumb_ms = first_thumb_ready_at_ - listing_applied_at_;
  }
  if (listing_applied_at_ > 0 && all_thumbs_ready_at_ > 0) {
    perf.listing_to_all_thumbs_ms = all_thumbs_ready_at_ - listing_applied_at_;
  }
  return perf;
}

void ReviewWidget::on_thumb_ready(const QString& key, const QImage& image) {
  auto it = thumb_cells_.find(key);
  if (it == thumb_cells_.end()) return;  // stale delivery from a superseded rebuild
  thumbs_ready_count_ += 1;
  if (first_thumb_ready_at_ == 0) first_thumb_ready_at_ = QDateTime::currentMSecsSinceEpoch();
  if (!image.isNull()) {
    const QIcon icon(QPixmap::fromImage(image));
    QList<QPointer<QToolButton>>& cells = it.value();
    for (auto cell_it = cells.begin(); cell_it != cells.end();) {
      if (QToolButton* cell = cell_it->data()) {
        cell->setIcon(icon);
        ++cell_it;
      } else {
        cell_it = cells.erase(cell_it);
      }
    }
  }
  if (thumbs_ready_count_ >= thumbs_total_count_) {
    all_thumbs_ready_at_ = QDateTime::currentMSecsSinceEpoch();
  }
}

void ReviewWidget::set_data_root(const QString& dir) {
  data_root_ = dir;
  thumbs_->set_disk_cache_dir(dir.isEmpty() ? QString() : dir + QStringLiteral("/dashboard/thumbs"));
  meta_file_ = dir.isEmpty() ? QString() : dir + QStringLiteral("/media/meta.jsonl");
  meta_file_mtime_ = -1;
}

void ReviewWidget::set_repo_root(const QString& dir) {
  repo_root_ = dir;
  std::map<std::string, std::string> env;
  const QStringList names = {QStringLiteral("HOME"), QStringLiteral("ROGUE_PLAY_MEDIA_CLIPS"),
                             QStringLiteral("ROGUE_PLAY_MEDIA_CONCEPTS"),
                             QStringLiteral("ROGUE_PLAY_MEDIA_UI"),
                             QStringLiteral("ROGUE_PLAY_MEDIA_MODELS"),
                             QStringLiteral("ROGUE_PLAY_MEDIA_ART_MODELS"),
                             QStringLiteral("ROGUE_PLAY_MEDIA_OUTFITS"),
                             QStringLiteral("ROGUE_PLAY_PACKS")};
  for (const QString& name : names) {
    const QByteArray value = qgetenv(name.toUtf8().constData());
    if (!value.isEmpty()) env[name.toStdString()] = std::string(value.constData());
  }
  const auto roots = resolve_media_roots(dir.toStdString(), env);
  QMap<QString, QString> qroots;
  for (const auto& [id, path] : roots) {
    qroots.insert(QString::fromStdString(id), QString::fromStdString(path));
  }
  thumbs_->set_local_roots(qroots);
}

void ReviewWidget::reload_meta_index() {
  if (meta_file_.isEmpty()) {
    meta_text_.clear();
    return;
  }
  QFileInfo info(meta_file_);
  const long long mtime = info.exists() ? static_cast<long long>(info.lastModified().toMSecsSinceEpoch())
                                        : 0;
  if (mtime == meta_file_mtime_) return;
  meta_file_mtime_ = mtime;
  meta_text_.clear();
  if (!info.isFile()) return;
  QFile file(meta_file_);
  if (!file.open(QIODevice::ReadOnly | QIODevice::Text)) return;
  std::vector<std::string> lines;
  while (!file.atEnd()) {
    lines.push_back(QString::fromUtf8(file.readLine()).trimmed().toStdString());
  }
  meta_text_ = index_meta_text_lines(lines);
}

void ReviewWidget::save_library_state() {
  if (!session_restored_) return;
  LibraryState& state = library_state_[library_id(library_)];
  state.dir = dir_;
  state.open_key = open_key_;
  state.thumb_px = thumb_px_;
  state.unreviewed_only = unreviewed_only_;
  // Persist for the next app run.
  QSettings settings;
  settings.beginGroup(QStringLiteral("review/positions"));
  settings.setValue(QString::fromStdString(library_id(library_) + "/dir"),
                    QString::fromStdString(state.dir));
  settings.setValue(QString::fromStdString(library_id(library_) + "/open"),
                    QString::fromStdString(state.open_key));
  settings.setValue(QString::fromStdString(library_id(library_) + "/thumb"), state.thumb_px);
  settings.setValue(QString::fromStdString(library_id(library_) + "/unreviewed"),
                    state.unreviewed_only);
  settings.setValue(QStringLiteral("last_library"), QString::fromStdString(library_id(library_)));
}

void ReviewWidget::restore_session() {
  QSettings settings;
  settings.beginGroup(QStringLiteral("review/positions"));
  const QStringList libs = {QStringLiteral("packs"),    QStringLiteral("concepts"),
                            QStringLiteral("ui"),       QStringLiteral("clips"),
                            QStringLiteral("models"),   QStringLiteral("art_models"),
                            QStringLiteral("outfits")};
  for (const QString& lib : libs) {
    if (!settings.contains(lib + QStringLiteral("/dir"))) continue;
    LibraryState state;
    state.dir = settings.value(lib + QStringLiteral("/dir")).toString().toStdString();
    state.open_key = settings.value(lib + QStringLiteral("/open")).toString().toStdString();
    state.thumb_px = settings.value(lib + QStringLiteral("/thumb"), 185).toInt();
    state.unreviewed_only = settings.value(lib + QStringLiteral("/unreviewed"), false).toBool();
    library_state_[lib.toStdString()] = state;
  }
  const QString last = settings.value(QStringLiteral("last_library")).toString();
  if (!last.isEmpty()) {
    if (const auto parsed = parse_library(last.toStdString())) library_ = *parsed;
  }
  const auto it = library_state_.find(library_id(library_));
  if (it != library_state_.end()) {
    dir_ = it->second.dir;
    open_key_ = it->second.open_key;
    thumb_px_ = clamp_thumb(it->second.thumb_px);
    unreviewed_only_ = it->second.unreviewed_only;
    thumb_slider_->setValue(thumb_px_);
    unreviewed_check_->setChecked(unreviewed_only_);
  }
  session_restored_ = true;
}

void ReviewWidget::mark_shown_read() {
  if (is_pack_root(library_)) return;
  std::vector<GridItem> targets;
  for (const GridItem& item : filtered_) {
    if (!is_seen(item) && !is_reviewed(item, verdicts_)) targets.push_back(item);
  }
  if (targets.empty()) {
    set_notice(QStringLiteral("Nothing to mark: every shown item is already read."));
    return;
  }
  set_notice(QStringLiteral("Marking %1 shown items read…").arg(targets.size()));
  auto remaining = std::make_shared<int>(static_cast<int>(targets.size()));
  auto marked = std::make_shared<int>(0);
  const int total = static_cast<int>(targets.size());
  for (const GridItem& item : targets) {
    const std::string seen_key = seen_key_of(item);
    seen_local_.insert(seen_key);
    post_json(QStringLiteral("/media/seen"),
              seen_request_json(item.library, item_rel(item, ""), item.worktree),
              [this, remaining, marked, total](const QString&) {
                *marked += 1;
                if (--(*remaining) == 0) {
                  ++tick_;
                  refresh_all();
                  set_notice(QStringLiteral("Marked %1 items read.").arg(total));
                }
              },
              [this, remaining, marked, total](const QString&) {
                if (--(*remaining) == 0) {
                  ++tick_;
                  refresh_all();
                  set_notice(QStringLiteral("Marked %1 of %2 items read (some failed).")
                                 .arg(*marked)
                                 .arg(total));
                }
              });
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
  // The library set is static, so update buttons in place: deleting and
  // recreating them on every refresh raced real clicks (a button could be
  // destroyed between press and release, crashing the dashboard) — #240.
  QLayout* layout = library_tabs_->layout();
  for (Library lib : all_libraries()) {
    const auto existing = library_buttons_.find(lib);
    QPushButton* button = existing != library_buttons_.end() ? existing->second : nullptr;
    if (button == nullptr) {
      button = new QPushButton(qstr(library_label(lib)), library_tabs_);
      button->setCheckable(true);
      library_buttons_[lib] = button;
      layout->addWidget(button);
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
      connect(button, &QPushButton::clicked, this, [this, lib] { on_library_tab_clicked(lib); });
    }
    button->setChecked(lib == library_);
    long long count = 0;
    if (lib != Library::Packs) {
      const auto it = unreviewed_.by_root.find(library_id(lib));
      if (it != unreviewed_.by_root.end()) count = it->second;
    }
    const auto root_it = std::find_if(roots_.begin(), roots_.end(), [&](const auto& row) {
      return row.first == library_id(lib);
    });
    QString text = qstr(library_label(lib));
    if (root_it != roots_.end() && !root_it->second && lib != Library::Packs) text += QStringLiteral(" (missing)");
    if (count > 0) text += QStringLiteral(" [%1]").arg(count);
    button->setText(text);
  }
  if (auto* box = qobject_cast<QBoxLayout*>(layout)) {
    // Keep exactly one trailing stretch.
    for (int i = 0; i < box->count(); ++i) {
      if (box->itemAt(i)->spacerItem() != nullptr) return;
    }
    box->addStretch(1);
  }
}

void ReviewWidget::on_library_tab_clicked(Library lib) {
  if (lib == library_) return;
  save_library_state();
  library_ = lib;
  dir_.clear();
  open_key_.clear();
  close_item();
  query_.clear();
  search_edit_->setText(QString());
  verdict_filter_ = VerdictFilter::All;
  verdict_combo_->setCurrentIndex(0);
  tag_query_.clear();
  tag_edit_->setText(QString());
  // Restore the remembered position for this library, if any.
  const auto it = library_state_.find(library_id(lib));
  if (it != library_state_.end()) {
    dir_ = it->second.dir;
    open_key_ = it->second.open_key;
    thumb_px_ = clamp_thumb(it->second.thumb_px);
    unreviewed_only_ = it->second.unreviewed_only;
    thumb_slider_->setValue(thumb_px_);
    unreviewed_check_->setChecked(unreviewed_only_);
  }
  refresh_all();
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

void ReviewWidget::rebuild_breadcrumbs() { update_position_readout(); }

// ---------------------------------------------------------------------------
// Grid and filtering

void ReviewWidget::apply_filter_and_rebuild() {
  ItemFilter filter;
  filter.type = type_filter_;
  filter.query = query_;
  filter.unreviewed_only = unreviewed_only_;
  filter.linked = linked_;
  filter.verdict = verdict_filter_;
  filter.tag_query = tag_query_;
  filtered_ = filter_items(items_, filter, verdicts_, meta_text_);
  rebuild_breadcrumbs();
  rebuild_grid();
  rebuild_viewer();
}

void ReviewWidget::rebuild_grid() {
  thumb_cells_.clear();
  thumbs_requested_at_ = QDateTime::currentMSecsSinceEpoch();
  first_thumb_ready_at_ = 0;
  all_thumbs_ready_at_ = 0;
  thumbs_ready_count_ = 0;
  thumbs_total_count_ = 0;  // bumped per image request below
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
    // #240: thumbnails generate off the UI thread via ThumbnailProvider
    // (memory + disk cache); cells stay placeholders until their key resolves.
    const std::string key = item_key(item);
    QString thumb_key;
    if (item.kind == Kind::Image) {
      const QString root_id = QString::fromStdString(library_id(item.library));
      const QString rel = QString::fromStdString(item_rel(item, ""));
      thumb_key = thumbs_->request(root_id, rel, item.mtime, thumb_px_);
      thumb_cells_[thumb_key].append(cell);
      thumbs_total_count_ += 1;
    }
    cell->setProperty("thumb_key", thumb_key);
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
  const bool was_open = !open_key_.empty();
  open_key_.clear();
  compare_key_.clear();
#if RP_REVIEW_CLIP_PLAYERS
  if (primary_clip_) primary_clip_->pause_playback();
  if (compare_clip_) compare_clip_->pause_playback();
#endif
  if (meta_panel_) meta_panel_->clear();
  if (viewer_) viewer_->setVisible(false);
  update_position_readout();
  if (was_open) rebuild_grid();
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

void ReviewWidget::toggle_unreviewed_only() {
  if (unreviewed_check_) {
    unreviewed_check_->toggle();
  }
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

QString ReviewWidget::position_text() const {
  return count_label_ ? count_label_->text() : QString();
}

QString ReviewWidget::keyboard_hint_text() const {
  return keyboard_hint_ ? keyboard_hint_->text() : QString();
}

void ReviewWidget::update_position_readout() {
  if (!count_label_) return;
  const int total = static_cast<int>(filtered_.size());
  const int index = review_selection_index(filtered_, open_key_);
  QString text = qstr(format_review_position(index, total));
  if (listing_truncated_) text += QStringLiteral(" · list truncated");
  count_label_->setText(text);
  QString tip = dir_.empty() ? QStringLiteral("/root") : qstr("/" + dir_);
  tip += QStringLiteral("\nPosition in this review set");
  if (listing_truncated_) tip += QStringLiteral("\nListing truncated");
  count_label_->setToolTip(tip);
}

void ReviewWidget::show_grid_items(std::vector<GridItem> items) {
  ++listing_generation_;
  listing_truncated_ = false;
  items_ = std::move(items);
  open_key_.clear();
  compare_key_.clear();
  if (meta_panel_) meta_panel_->clear();
  if (viewer_) viewer_->setVisible(false);
  apply_filter_and_rebuild();
}

void ReviewWidget::open_filtered_index(int index_1based) {
  if (index_1based < 1 || index_1based > static_cast<int>(filtered_.size())) return;
  open_item(item_key(filtered_[static_cast<std::size_t>(index_1based - 1)]));
}

QSize ReviewWidget::minimumSizeHint() const {
  QSize hint = QWidget::minimumSizeHint();
  constexpr int kMaxWidth = 1040;
  if (hint.width() > kMaxWidth) hint.setWidth(kMaxWidth);
  return hint;
}

void ReviewWidget::watch_keys(QWidget* root) {
  if (!root) return;
  root->installEventFilter(this);
  const auto kids = root->children();
  for (QObject* child : kids) {
    if (auto* widget = qobject_cast<QWidget*>(child)) watch_keys(widget);
  }
}

bool ReviewWidget::defer_escape(QWidget* target) {
  if (QApplication::activePopupWidget() != nullptr) return false;
  QWidget* field = nullptr;
  if (escape_leaves(target)) field = target;
  else if (escape_leaves(focusWidget())) field = focusWidget();
  if (!field || field == this) return false;
  field->clearFocus();
  return true;
}

bool ReviewWidget::eventFilter(QObject* watched, QEvent* event) {
  if (event->type() == QEvent::ChildAdded) {
    auto* child_event = static_cast<QChildEvent*>(event);
    if (auto* child = qobject_cast<QWidget*>(child_event->child())) watch_keys(child);
    return false;
  }
  if (event->type() != QEvent::KeyPress) return false;
  auto* widget = qobject_cast<QWidget*>(watched);
  if (!widget || (widget != this && !isAncestorOf(widget))) return false;
  auto* key_event = static_cast<QKeyEvent*>(event);
  if (key_event->key() == Qt::Key_F5 && key_event->modifiers() == Qt::NoModifier) {
    if (!key_event->isAutoRepeat()) on_reload();
    return true;
  }
  if (key_event->key() == Qt::Key_Escape && key_event->modifiers() == Qt::NoModifier) {
    if (key_event->isAutoRepeat()) return true;
    if (defer_escape(widget)) return true;
  }
  return false;
}

void ReviewWidget::keyPressEvent(QKeyEvent* event) {
  if (event->key() == Qt::Key_Escape && event->modifiers() == Qt::NoModifier) {
    // One press, one dismiss: leave a popup, combo, or text field before Close.
    // Close does not post a verdict. Auto-repeat must not skip that step.
    if (event->isAutoRepeat()) {
      event->accept();
      return;
    }
    if (QApplication::activePopupWidget() != nullptr) {
      QWidget::keyPressEvent(event);
      return;
    }
    if (defer_escape(focusWidget())) {
      event->accept();
      return;
    }
  }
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
    case ReviewAction::Keep:
    case ReviewAction::Maybe:
    case ReviewAction::Reject: {
      // Keyboard triage (#240): verdict the open item and advance, mouse-free.
      const std::string verdict = *action == ReviewAction::Keep   ? "keep"
                                  : *action == ReviewAction::Maybe ? "maybe"
                                                                   : "reject";
      const std::string key = open_key_;
      submit_verdict(verdict);
      if (!key.empty()) {
        QTimer::singleShot(0, this, [this, key] {
          if (open_key_ == key) step_open(1);
        });
      }
      break;
    }
  }
}

#if RP_DASHBOARD_HAS_CORE_SCREEN
ReviewScreen::ReviewScreen() = default;

rp::dashboard::ScreenDescriptor ReviewScreen::descriptor() const {
  return {"review", "Review", "Art Review",
          "Review generated stills, clips and 3D models; keep/maybe/reject verdicts."};
}

void ReviewScreen::attach(const rp::dashboard::ScreenContext& ctx) {
#if RP_REVIEW_HAS_API_CLIENT
  if (ctx.api) {
    widget_.set_base_url(QString::fromStdString(ctx.api->base_url().origin));
  }
#endif
  widget_.set_data_root(QString::fromStdString(ctx.data_root));
  widget_.set_repo_root(QString::fromStdString(ctx.repo_root));
  // Surface ReviewWidget status lines through the shell status bar when wired.
  QObject::connect(&widget_, &ReviewWidget::status_message, &widget_,
                   [ctx](const QString& msg) {
                     if (ctx.set_status) ctx.set_status(msg.toStdString());
                   });
}

void ReviewScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  // The shell's F5 calls on_activated with an empty param map. That must reload
  // the set already on screen. apply_nav() would clear the folder and the open
  // item. Deep links still carry params and are applied as navigation.
  if (request.params.empty()) {
    widget_.reload_now();
    return;
  }
  std::string hash = "#/" + request.screen_id;
  bool first = true;
  for (const auto& [key, value] : request.params) {
    hash += first ? "?" : "&";
    first = false;
    hash += key + "=" + value;
  }
  widget_.apply_nav_string(hash);
}

std::vector<rp::dashboard::ScreenCommand> ReviewScreen::commands() {
  return {
      {"review.refresh", "Refresh Library", "Review", "F5", "reload media verdicts thumbnails",
       [this]() { widget_.reload_now(); }},
      {"review.mark_shown_read", "Mark Shown Read", "Review", "", "seen unread clear badges",
       [this]() { widget_.mark_shown_read_now(); }},
      {"review.mark_folder_read", "Mark Folder Read (Recursive)", "Review", "",
       "seen unread folder directory recursive",
       [this]() { widget_.mark_folder_read_now(); }},
      {"review.toggle_unreviewed", "Toggle Unread Only Filter", "Review", "",
       "unreviewed new filter unread",
       [this]() { widget_.toggle_unreviewed_only(); }},
  };
}

std::vector<rp::dashboard::ShortcutHint> ReviewScreen::shortcuts() const {
  return {
      {"k", "Mark open item Keep and advance to next", "Triage"},
      {"m", "Mark open item Maybe and advance to next", "Triage"},
      {"r", "Mark open item Reject and advance to next", "Triage"},
      {"← / →", "Open previous / next item in grid", "Viewer"},
      {"f", "Toggle 100% / fit zoom", "Viewer"},
      {"+ / -", "Zoom in / zoom out", "Viewer"},
      {"0", "Reset zoom to fit", "Viewer"},
      {"Esc", "Leave a text field, then close the open item", "Viewer"},
      {"F5", "Reload the current review set", "Viewer"},
  };
}
#endif

}  // namespace rp::dashboard::review
