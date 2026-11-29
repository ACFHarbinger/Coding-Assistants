#include "atlas_connection_panel.hpp"

#include <QCheckBox>
#include <QComboBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QVBoxLayout>

#include <algorithm>
#include <utility>
#include <vector>

namespace rp::dashboard::atlas_shell {
namespace {

using rp::dashboard::atlas_graph::EdgeStatus;
using rp::dashboard::atlas_graph::PathEdgeEvidence;
using rp::dashboard::atlas_graph::PathFindOptions;
using rp::dashboard::atlas_graph::PathFindResult;
using rp::dashboard::atlas_graph::edge_status_label;
using rp::dashboard::atlas_graph::find_shortest_paths;
using rp::dashboard::atlas_graph::graph_node_display;
using rp::dashboard::atlas_graph::parse_connect_query;

struct NodeChoice {
  QString id;
  QString display;
};

std::vector<NodeChoice> sorted_graph_choices(const AtlasIndex* idx) {
  std::vector<NodeChoice> choices;
  if (!idx) return choices;
  choices.reserve(idx->graph_nodes.size());
  for (const auto& n : idx->graph_nodes) {
    choices.push_back(
        {QString::fromStdString(n.id), QString::fromStdString(graph_node_display(*idx, n.id))});
  }
  std::sort(choices.begin(), choices.end(), [](const NodeChoice& a, const NodeChoice& b) {
    const int cmp = a.display.compare(b.display, Qt::CaseInsensitive);
    if (cmp != 0) return cmp < 0;
    return a.id < b.id;
  });
  return choices;
}

QString style_arrow_symbol(const std::string& style) {
  if (style == "bidirectional") return QStringLiteral("↔");
  if (style == "undirected") return QStringLiteral("—");
  if (style == "dashed") return QStringLiteral("⇢");
  return QStringLiteral("→");
}

QString status_pill_style(EdgeStatus status) {
  switch (status) {
    case EdgeStatus::Decided:
      return QStringLiteral(
          "QLabel { background: #18362a; color: #8ae6c1; border: 1px solid #35755a; "
          "border-radius: 9px; padding: 1px 7px; font-size: 10px; font-weight: bold; }");
    case EdgeStatus::Inferred:
      return QStringLiteral(
          "QLabel { background: #3b2613; color: #f7ba74; border: 1px dashed #a86b2d; "
          "border-radius: 9px; padding: 1px 7px; font-size: 10px; font-weight: bold; }");
    case EdgeStatus::Open:
      return QStringLiteral(
          "QLabel { background: #3d1d18; color: #f5a08c; border: 1px dashed #a84f3e; "
          "border-radius: 9px; padding: 1px 7px; font-size: 10px; font-weight: bold; }");
  }
  return {};
}

QString clean_quote(const std::string& raw) {
  QString q = QString::fromStdString(raw);
  q.replace(QStringLiteral("\\n"), QStringLiteral(" "));
  q.replace(QLatin1Char('\n'), QLatin1Char(' '));
  return q.simplified();
}

void select_combo_by_id(QComboBox* combo, const QString& id) {
  if (!combo) return;
  if (id.isEmpty()) {
    combo->setCurrentIndex(0);
    return;
  }
  const int idx = combo->findData(id);
  combo->setCurrentIndex(idx >= 0 ? idx : 0);
}

QString combo_style() {
  return QStringLiteral(
      "QComboBox { background: #19110d; color: #f0e2d0; border: 1px solid #593e2e; "
      "border-radius: 5px; padding: 3px 8px; min-height: 22px; }"
      "QComboBox:hover { border-color: #9e7544; }"
      "QComboBox::drop-down { border: none; width: 18px; }"
      "QComboBox QAbstractItemView { background: #1f1511; color: #f0e2d0; "
      "selection-background-color: #4a3322; selection-color: #f6d37b; }");
}

}  // namespace

AtlasConnectionPanel::AtlasConnectionPanel(QWidget* parent) : QFrame(parent) {
  setObjectName(QStringLiteral("atlasConnectionPanel"));
  setFrameShape(QFrame::StyledPanel);
  setMinimumWidth(0);
  setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  setStyleSheet(QStringLiteral(
      "QFrame#atlasConnectionPanel { background: #211611; border: 1px solid #6b4e35; "
      "border-radius: 10px; }"));

  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(10, 10, 10, 10);
  root->setSpacing(7);

  // Header row: title + <=3 hops pill + Clear.
  auto* hdr = new QHBoxLayout();
  hdr->setSpacing(6);
  auto* title = new QLabel(QStringLiteral("How are they connected?"), this);
  title->setStyleSheet(QStringLiteral(
      "QLabel { background: transparent; border: none; color: #f6d37b; font-weight: bold; "
      "font-size: 13px; }"));
  hdr->addWidget(title);

  auto* hop_chip = new QLabel(QStringLiteral("≤ 3 hops"), this);
  hop_chip->setStyleSheet(QStringLiteral(
      "QLabel { background: #2e2017; color: #cbb69e; border: 1px solid #5c4230; "
      "border-radius: 8px; padding: 1px 6px; font-size: 10px; }"));
  hdr->addWidget(hop_chip);
  hdr->addStretch(1);

  clear_btn_ = new QPushButton(QStringLiteral("Clear"), this);
  clear_btn_->setObjectName(QStringLiteral("atlasConnectClearBtn"));
  clear_btn_->setFixedHeight(22);
  clear_btn_->setEnabled(false);
  clear_btn_->setStyleSheet(QStringLiteral(
      "QPushButton { background: #2b1d16; color: #d9c6b2; border: 1px solid #5a3f2f; "
      "border-radius: 4px; padding: 0 8px; font-size: 11px; }"
      "QPushButton:hover { border-color: #b88c4a; color: #f6e7cf; }"
      "QPushButton:disabled { color: #6e5a4b; border-color: #3a2920; }"));
  connect(clear_btn_, &QPushButton::clicked, this, &AtlasConnectionPanel::clear_connection);
  hdr->addWidget(clear_btn_);
  root->addLayout(hdr);

  // Endpoint A row.
  auto* row_a = new QHBoxLayout();
  row_a->setSpacing(6);
  auto* badge_a = new QLabel(QStringLiteral("A"), this);
  badge_a->setAlignment(Qt::AlignCenter);
  badge_a->setFixedSize(20, 20);
  badge_a->setStyleSheet(QStringLiteral(
      "QLabel { background: #f6d37b; color: #1a110e; border-radius: 4px; "
      "font-weight: bold; font-size: 11px; }"));
  row_a->addWidget(badge_a);

  from_combo_ = new QComboBox(this);
  from_combo_->setObjectName(QStringLiteral("atlasConnectFromCombo"));
  from_combo_->setStyleSheet(combo_style());
  from_combo_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
  from_combo_->setMinimumContentsLength(6);
  from_combo_->setMinimumWidth(0);
  from_combo_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
  row_a->addWidget(from_combo_, 1);

  swap_btn_ = new QPushButton(QStringLiteral("⇄"), this);
  swap_btn_->setObjectName(QStringLiteral("atlasConnectSwapBtn"));
  swap_btn_->setToolTip(QStringLiteral("Swap A and B"));
  swap_btn_->setFixedSize(28, 24);
  swap_btn_->setStyleSheet(QStringLiteral(
      "QPushButton { background: #2b1d16; color: #f0e2d0; border: 1px solid #593e2e; "
      "border-radius: 5px; font-weight: bold; }"
      "QPushButton:hover { border-color: #c49a45; color: #f6d37b; }"));
  connect(swap_btn_, &QPushButton::clicked, this, &AtlasConnectionPanel::swap_endpoints);
  row_a->addWidget(swap_btn_);
  root->addLayout(row_a);

  // Endpoint B row.
  auto* row_b = new QHBoxLayout();
  row_b->setSpacing(6);
  auto* badge_b = new QLabel(QStringLiteral("B"), this);
  badge_b->setAlignment(Qt::AlignCenter);
  badge_b->setFixedSize(20, 20);
  badge_b->setStyleSheet(QStringLiteral(
      "QLabel { background: #f6d37b; color: #1a110e; border-radius: 4px; "
      "font-weight: bold; font-size: 11px; }"));
  row_b->addWidget(badge_b);

  to_combo_ = new QComboBox(this);
  to_combo_->setObjectName(QStringLiteral("atlasConnectToCombo"));
  to_combo_->setStyleSheet(combo_style());
  to_combo_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
  to_combo_->setMinimumContentsLength(6);
  to_combo_->setMinimumWidth(0);
  to_combo_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
  row_b->addWidget(to_combo_, 1);
  root->addLayout(row_b);

  // Controls row: Decided only + quick-fill Sel→A / Sel→B.
  auto* ctrl_row = new QHBoxLayout();
  ctrl_row->setSpacing(6);
  decided_only_check_ = new QCheckBox(QStringLiteral("Decided only"), this);
  decided_only_check_->setObjectName(QStringLiteral("atlasConnectDecidedOnlyCheck"));
  decided_only_check_->setToolTip(QStringLiteral("Avoid inferred and open (dashed) §7 edges"));
  decided_only_check_->setStyleSheet(QStringLiteral(
      "QCheckBox { color: #e2d1be; background: transparent; spacing: 6px; font-size: 11px; }"));
  ctrl_row->addWidget(decided_only_check_);
  ctrl_row->addStretch(1);

  set_a_btn_ = new QPushButton(QStringLiteral("Sel→A"), this);
  set_a_btn_->setObjectName(QStringLiteral("atlasConnectSetABtn"));
  set_a_btn_->setToolTip(QStringLiteral("Use currently selected entity as A"));
  set_a_btn_->setFixedHeight(22);
  set_a_btn_->setStyleSheet(QStringLiteral(
      "QPushButton { background: #251a14; color: #cbb69e; border: 1px solid #4e3729; "
      "border-radius: 4px; padding: 0 6px; font-size: 10px; }"
      "QPushButton:hover { border-color: #b88c4a; color: #f6d37b; }"
      "QPushButton:disabled { color: #614e41; border-color: #33241c; }"));
  connect(set_a_btn_, &QPushButton::clicked, this, [this]() {
    if (selected_entity_hint_.isEmpty()) return;
    select_combo_by_id(from_combo_, selected_entity_hint_);
  });
  ctrl_row->addWidget(set_a_btn_);

  set_b_btn_ = new QPushButton(QStringLiteral("Sel→B"), this);
  set_b_btn_->setObjectName(QStringLiteral("atlasConnectSetBBtn"));
  set_b_btn_->setToolTip(QStringLiteral("Use currently selected entity as B"));
  set_b_btn_->setFixedHeight(22);
  set_b_btn_->setStyleSheet(set_a_btn_->styleSheet());
  connect(set_b_btn_, &QPushButton::clicked, this, [this]() {
    if (selected_entity_hint_.isEmpty()) return;
    select_combo_by_id(to_combo_, selected_entity_hint_);
  });
  ctrl_row->addWidget(set_b_btn_);
  root->addLayout(ctrl_row);

  // Summary strip.
  summary_label_ = new QLabel(
      QStringLiteral("Pick two §7 graph entities or use Ctrl+K → Connect to highlight shortest "
                     "paths (up to 3 hops)."),
      this);
  summary_label_->setObjectName(QStringLiteral("atlasConnectSummary"));
  summary_label_->setWordWrap(true);
  summary_label_->setMinimumWidth(0);
  summary_label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  summary_label_->setStyleSheet(QStringLiteral(
      "QLabel { background: #19110d; color: #bfb09e; border: 1px solid #443022; "
      "border-radius: 6px; padding: 6px 8px; font-size: 11px; }"));
  root->addWidget(summary_label_);

  results_layout_ = new QVBoxLayout();
  results_layout_->setContentsMargins(0, 2, 0, 0);
  results_layout_->setSpacing(8);
  root->addLayout(results_layout_);

  connect(from_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, [this](int) {
    if (!updating_controls_) recompute_and_render();
  });
  connect(to_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, [this](int) {
    if (!updating_controls_) recompute_and_render();
  });
  connect(decided_only_check_, &QCheckBox::toggled, this, [this](bool) {
    if (!updating_controls_) recompute_and_render();
  });

  rebuild_combos();
  update_quick_fill_buttons();
}

void AtlasConnectionPanel::set_index(const AtlasIndex* index) {
  const QString prev_from = from_id();
  const QString prev_to = to_id();
  index_ = index;
  rebuild_combos();
  updating_controls_ = true;
  select_combo_by_id(from_combo_, prev_from);
  select_combo_by_id(to_combo_, prev_to);
  updating_controls_ = false;
  update_quick_fill_buttons();
  recompute_and_render();
}

void AtlasConnectionPanel::set_show_mechanics(bool show_mechanics) {
  if (show_mechanics_ == show_mechanics) return;
  show_mechanics_ = show_mechanics;
  render_result();
}

void AtlasConnectionPanel::set_selected_entity_hint(const QString& entity_id) {
  selected_entity_hint_ = entity_id;
  update_quick_fill_buttons();
}

void AtlasConnectionPanel::set_endpoints(const QString& from_id, const QString& to_id,
                                         bool decided_only) {
  updating_controls_ = true;
  select_combo_by_id(from_combo_, from_id);
  select_combo_by_id(to_combo_, to_id);
  decided_only_check_->setChecked(decided_only);
  updating_controls_ = false;
  recompute_and_render();
}

void AtlasConnectionPanel::set_decided_only(bool decided_only) {
  if (decided_only_check_->isChecked() == decided_only) return;
  decided_only_check_->setChecked(decided_only);
}

void AtlasConnectionPanel::swap_endpoints() {
  const QString a = from_id();
  const QString b = to_id();
  if (a.isEmpty() && b.isEmpty()) return;
  updating_controls_ = true;
  select_combo_by_id(from_combo_, b);
  select_combo_by_id(to_combo_, a);
  updating_controls_ = false;
  recompute_and_render();
}

void AtlasConnectionPanel::clear_connection() {
  updating_controls_ = true;
  from_combo_->setCurrentIndex(0);
  to_combo_->setCurrentIndex(0);
  decided_only_check_->setChecked(false);
  updating_controls_ = false;
  recompute_and_render();
}

QString AtlasConnectionPanel::from_id() const {
  return from_combo_ ? from_combo_->currentData().toString() : QString{};
}

QString AtlasConnectionPanel::to_id() const {
  return to_combo_ ? to_combo_->currentData().toString() : QString{};
}

bool AtlasConnectionPanel::decided_only() const {
  return decided_only_check_ && decided_only_check_->isChecked();
}

QString AtlasConnectionPanel::summary_text() const {
  return summary_label_ ? summary_label_->text() : QString{};
}

void AtlasConnectionPanel::rebuild_combos() {
  updating_controls_ = true;
  from_combo_->clear();
  to_combo_->clear();
  from_combo_->addItem(QStringLiteral("— pick entity A —"), QString{});
  to_combo_->addItem(QStringLiteral("— pick entity B —"), QString{});
  for (const auto& ch : sorted_graph_choices(index_)) {
    from_combo_->addItem(ch.display, ch.id);
    to_combo_->addItem(ch.display, ch.id);
  }
  updating_controls_ = false;
}

void AtlasConnectionPanel::update_quick_fill_buttons() {
  bool in_graph = false;
  if (index_ && !selected_entity_hint_.isEmpty()) {
    const std::string target = selected_entity_hint_.toStdString();
    for (const auto& n : index_->graph_nodes) {
      if (n.id == target) {
        in_graph = true;
        break;
      }
    }
  }
  if (set_a_btn_) set_a_btn_->setEnabled(in_graph);
  if (set_b_btn_) set_b_btn_->setEnabled(in_graph);
}

void AtlasConnectionPanel::recompute_and_render() {
  const QString a = from_id();
  const QString b = to_id();
  if (!index_ || a.isEmpty() || b.isEmpty()) {
    result_ = {};
  } else {
    PathFindOptions opts;
    opts.max_hops = 3;
    opts.decided_only = decided_only();
    result_ = find_shortest_paths(*index_, a.toStdString(), b.toStdString(), opts);
  }
  if (clear_btn_) clear_btn_->setEnabled(!a.isEmpty() || !b.isEmpty() || decided_only());
  render_result();
  emit path_changed(result_);
}

void AtlasConnectionPanel::clear_results_layout() {
  if (!results_layout_) return;
  while (QLayoutItem* item = results_layout_->takeAt(0)) {
    if (QWidget* w = item->widget()) {
      w->hide();
      w->setParent(nullptr);
      w->deleteLater();
    }
    delete item;
  }
  rendered_edge_cards_ = 0;
}

void AtlasConnectionPanel::render_result() {
  clear_results_layout();

  if (!result_.active()) {
    summary_label_->setStyleSheet(QStringLiteral(
        "QLabel { background: #19110d; color: #bfb09e; border: 1px solid #443022; "
        "border-radius: 6px; padding: 6px 8px; font-size: 11px; }"));
    summary_label_->setText(
        QStringLiteral("Pick two §7 graph entities or use Ctrl+K → Connect to highlight shortest "
                       "paths (up to 3 hops)."));
    return;
  }

  if (!result_.found) {
    summary_label_->setStyleSheet(QStringLiteral(
        "QLabel { background: #2a1513; color: #f5c2b6; border: 1px solid #a15242; "
        "border-radius: 6px; padding: 7px 9px; font-size: 11px; font-weight: bold; }"));
    summary_label_->setText(QString::fromStdString(result_.summary));
    return;
  }

  summary_label_->setStyleSheet(QStringLiteral(
      "QLabel { background: #261d11; color: #f7e3bd; border: 1px solid #b58b42; "
      "border-radius: 6px; padding: 7px 9px; font-size: 11px; font-weight: bold; }"));
  summary_label_->setText(QString::fromStdString(result_.summary));

  if (result_.hop_count == 0) return;

  const std::size_t total_paths = result_.paths.size();
  for (std::size_t pi = 0; pi < total_paths; ++pi) {
    const auto& path = result_.paths[pi];

    auto* path_box = new QFrame(this);
    path_box->setMinimumWidth(0);
    path_box->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
    path_box->setStyleSheet(QStringLiteral(
        "QFrame { background: #1b120e; border: 1px solid #4c3627; border-radius: 7px; }"));
    auto* p_lay = new QVBoxLayout(path_box);
    p_lay->setContentsMargins(8, 7, 8, 7);
    p_lay->setSpacing(6);

    // Clickable, naturally-wrapping breadcrumb route header.
    QStringList linked_crumbs;
    for (const auto& nid : path.node_ids) {
      const QString qid = QString::fromStdString(nid);
      const QString ndisp = QString::fromStdString(
          index_ ? graph_node_display(*index_, nid) : nid);
      linked_crumbs << QStringLiteral("<a href=\"%1\" style=\"color:#f6d37b;text-decoration:none;\">%2</a>")
                           .arg(qid.toHtmlEscaped(), ndisp.toHtmlEscaped());
    }
    const QString route_html =
        (total_paths > 1
             ? QStringLiteral("<span style=\"color:#c4aa8e;\">Path %1/%2 ·</span> ").arg(pi + 1).arg(total_paths)
             : QString{}) +
        linked_crumbs.join(QStringLiteral(" <span style=\"color:#8c735f;\">→</span> "));

    auto* chain_lbl = new QLabel(route_html, path_box);
    chain_lbl->setTextFormat(Qt::RichText);
    chain_lbl->setWordWrap(true);
    chain_lbl->setMinimumWidth(0);
    chain_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
    chain_lbl->setStyleSheet(QStringLiteral(
        "QLabel { background: transparent; border: none; color: #f6d37b; "
        "font-weight: bold; font-size: 11px; }"));
    connect(chain_lbl, &QLabel::linkActivated, this,
            [this](const QString& id) { emit entity_selected(id); });
    p_lay->addWidget(chain_lbl);

    // Each hop's §7 edge(s): label, style (decided/inferred/open), verbatim source quote.
    for (std::size_t si = 0; si < path.steps.size(); ++si) {
      const auto& step = path.steps[si];
      for (const PathEdgeEvidence& ev : step.edges) {
        ++rendered_edge_cards_;
        auto* card = new QFrame(path_box);
        card->setMinimumWidth(0);
        card->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
        const QString card_border = ev.decided ? QStringLiteral("1px solid #493426")
                                               : QStringLiteral("1px dashed #915c2d");
        card->setStyleSheet(
            QStringLiteral("QFrame { background: #140d0a; border: %1; border-radius: 6px; }")
                .arg(card_border));
        auto* c_lay = new QVBoxLayout(card);
        c_lay->setContentsMargins(8, 6, 8, 6);
        c_lay->setSpacing(4);

        // Top row: hop endpoints (original §7 edge direction) + status/style pill.
        auto* top = new QHBoxLayout();
        top->setSpacing(6);
        const QString ef_disp = QString::fromStdString(
            index_ ? graph_node_display(*index_, ev.edge_from) : ev.edge_from);
        const QString et_disp = QString::fromStdString(
            index_ ? graph_node_display(*index_, ev.edge_to) : ev.edge_to);
        auto* dir_lbl = new QLabel(
            QStringLiteral("%1. %2 %3 %4")
                .arg(si + 1)
                .arg(ef_disp, style_arrow_symbol(ev.style), et_disp),
            card);
        dir_lbl->setWordWrap(true);
        dir_lbl->setMinimumWidth(0);
        dir_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
        dir_lbl->setStyleSheet(QStringLiteral(
            "QLabel { background: transparent; border: none; color: #d8c7b5; "
            "font-size: 11px; font-weight: bold; }"));
        top->addWidget(dir_lbl, 1);

        auto* status_pill = new QLabel(
            QStringLiteral("%1 · %2")
                .arg(QString::fromStdString(edge_status_label(ev.status)),
                     QString::fromStdString(ev.style)),
            card);
        status_pill->setStyleSheet(status_pill_style(ev.status));
        top->addWidget(status_pill, 0, Qt::AlignTop);
        c_lay->addLayout(top);

        // Label row (honoring Rule 4: show_mechanics_).
        const std::string shown_str = show_mechanics_ ? ev.label : ev.lore_label;
        QString label_text = QString::fromStdString(shown_str);
        if (label_text.isEmpty() && !ev.label.empty()) {
          label_text =
              QStringLiteral("§7 relationship (enable GDD / Mechanics to show gate title)");
        }
        auto* label_lbl = new QLabel(label_text, card);
        label_lbl->setWordWrap(true);
        label_lbl->setMinimumWidth(0);
        label_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
        label_lbl->setStyleSheet(QStringLiteral(
            "QLabel { background: transparent; border: none; color: #f4e7d6; font-size: 12px; }"));
        c_lay->addWidget(label_lbl);

        // Source quote + read-only Open Source button.
        const QString quote_text = clean_quote(ev.source.quote);
        if (!quote_text.isEmpty()) {
          auto* quote_lbl = new QLabel(QStringLiteral("“%1”").arg(quote_text), card);
          quote_lbl->setWordWrap(true);
          quote_lbl->setMinimumWidth(0);
          quote_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
          quote_lbl->setTextInteractionFlags(Qt::TextSelectableByMouse);
          quote_lbl->setStyleSheet(QStringLiteral(
              "QLabel { background: #1d1410; color: #c7b49f; border: none; "
              "border-left: 2px solid #6b4e35; padding: 3px 6px; "
              "font-family: monospace; font-size: 10px; }"));
          c_lay->addWidget(quote_lbl);
        }

        if (!ev.source.file.empty()) {
          auto* src_row = new QHBoxLayout();
          src_row->setSpacing(6);
          QString file_short = QString::fromStdString(ev.source.file);
          const int slash = file_short.lastIndexOf(QLatin1Char('/'));
          if (slash >= 0) file_short = file_short.mid(slash + 1);
          QString cite = file_short;
          if (!ev.source.anchor.empty()) {
            cite += QString::fromStdString(ev.source.anchor);
          } else if (ev.source.line > 0) {
            cite += QStringLiteral(":%1").arg(ev.source.line);
          }
          auto* cite_lbl = new QLabel(cite, card);
          cite_lbl->setToolTip(QString::fromStdString(ev.source.file + ev.source.anchor));
          cite_lbl->setMinimumWidth(0);
          cite_lbl->setWordWrap(true);
          cite_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
          cite_lbl->setStyleSheet(QStringLiteral(
              "QLabel { background: transparent; border: none; color: #9c8673; font-size: 10px; }"));
          src_row->addWidget(cite_lbl, 1);

          auto* open_btn = new QPushButton(QStringLiteral("Open Source"), card);
          open_btn->setObjectName(QStringLiteral("atlasConnectOpenSourceBtn"));
          open_btn->setFixedHeight(20);
          open_btn->setStyleSheet(QStringLiteral(
              "QPushButton { background: #261b15; color: #d9c6b2; border: 1px solid #593e2e; "
              "border-radius: 4px; padding: 0 7px; font-size: 10px; }"
              "QPushButton:hover { border-color: #f6d37b; color: #f6d37b; }"));
          const QString f = QString::fromStdString(ev.source.file);
          const QString a = QString::fromStdString(ev.source.anchor);
          const int ln = ev.source.line;
          connect(open_btn, &QPushButton::clicked, this,
                  [this, f, a, ln]() { emit source_requested(f, a, ln); });
          src_row->addWidget(open_btn, 0, Qt::AlignTop);
          c_lay->addLayout(src_row);
        }

        p_lay->addWidget(card);
      }
    }

    results_layout_->addWidget(path_box);
  }
}

// ---------------------------------------------------------------------------
// AtlasConnectDialog (Ctrl+K "Connect two entities…")
// ---------------------------------------------------------------------------

AtlasConnectDialog::AtlasConnectDialog(const AtlasIndex& index, const QString& initial_from,
                                       const QString& initial_to, bool initial_decided_only,
                                       QWidget* parent)
    : QDialog(parent), index_(index) {
  setWindowTitle(QStringLiteral("Connect Entities — §7 Relationship Path Finder"));
  setMinimumWidth(440);
  setStyleSheet(QStringLiteral(
      "QDialog { background: #1c130f; color: #f0e2d0; }"
      "QLabel { color: #e2d1be; }"
      "QLineEdit { background: #140d0a; color: #f0e2d0; border: 1px solid #593e2e; "
      "border-radius: 5px; padding: 6px 8px; }"
      "QLineEdit:focus { border-color: #c49a45; }"));

  auto* lay = new QVBoxLayout(this);
  lay->setContentsMargins(16, 14, 16, 14);
  lay->setSpacing(10);

  auto* subtitle = new QLabel(
      QStringLiteral("Highlight the shortest §7 path(s) between two entities (up to 3 hops)."),
      this);
  subtitle->setWordWrap(true);
  subtitle->setStyleSheet(QStringLiteral("QLabel { color: #cbb69e; font-size: 12px; }"));
  lay->addWidget(subtitle);

  quick_edit_ = new QLineEdit(this);
  quick_edit_->setPlaceholderText(
      QStringLiteral("Quick type: e.g. \"Connect Scarlett and Thalassa\" or pick below…"));
  lay->addWidget(quick_edit_);

  parse_hint_label_ = new QLabel(this);
  parse_hint_label_->setStyleSheet(QStringLiteral("QLabel { color: #8ae6c1; font-size: 11px; }"));
  parse_hint_label_->hide();
  lay->addWidget(parse_hint_label_);

  from_combo_ = new QComboBox(this);
  from_combo_->setStyleSheet(combo_style());
  to_combo_ = new QComboBox(this);
  to_combo_->setStyleSheet(combo_style());
  from_combo_->addItem(QStringLiteral("— pick entity A —"), QString{});
  to_combo_->addItem(QStringLiteral("— pick entity B —"), QString{});
  for (const auto& ch : sorted_graph_choices(&index_)) {
    from_combo_->addItem(ch.display, ch.id);
    to_combo_->addItem(ch.display, ch.id);
  }
  select_combo_by_id(from_combo_, initial_from);
  select_combo_by_id(to_combo_, initial_to);

  auto* row_a = new QHBoxLayout();
  row_a->addWidget(new QLabel(QStringLiteral("From (A):"), this));
  row_a->addWidget(from_combo_, 1);
  lay->addLayout(row_a);

  auto* row_b = new QHBoxLayout();
  row_b->addWidget(new QLabel(QStringLiteral("To (B):"), this));
  row_b->addWidget(to_combo_, 1);
  lay->addLayout(row_b);

  decided_only_check_ = new QCheckBox(QStringLiteral("Decided only (avoid inferred / open)"), this);
  decided_only_check_->setChecked(initial_decided_only);
  lay->addWidget(decided_only_check_);

  auto* btns = new QHBoxLayout();
  btns->addStretch(1);
  auto* cancel_btn = new QPushButton(QStringLiteral("Cancel"), this);
  cancel_btn->setStyleSheet(QStringLiteral(
      "QPushButton { background: #261b15; color: #d9c6b2; border: 1px solid #593e2e; "
      "border-radius: 5px; padding: 6px 14px; }"));
  connect(cancel_btn, &QPushButton::clicked, this, &QDialog::reject);
  btns->addWidget(cancel_btn);

  connect_btn_ = new QPushButton(QStringLiteral("Find Shortest Path"), this);
  connect_btn_->setDefault(true);
  connect_btn_->setStyleSheet(QStringLiteral(
      "QPushButton { background: #5a3f1d; color: #f7e3bd; border: 1px solid #c49a45; "
      "border-radius: 5px; padding: 6px 16px; font-weight: bold; }"
      "QPushButton:hover { background: #6e4e25; }"
      "QPushButton:disabled { background: #2a2018; color: #6e5a4b; border-color: #3d2e22; }"));
  connect(connect_btn_, &QPushButton::clicked, this, &QDialog::accept);
  btns->addWidget(connect_btn_);
  lay->addLayout(btns);

  auto sync_ok = [this]() {
    connect_btn_->setEnabled(!selected_from_id().isEmpty() && !selected_to_id().isEmpty());
  };
  connect(quick_edit_, &QLineEdit::textChanged, this, [this, sync_ok]() {
    apply_quick_query();
    sync_ok();
  });
  connect(from_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this,
          [sync_ok](int) { sync_ok(); });
  connect(to_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this,
          [sync_ok](int) { sync_ok(); });
  sync_ok();
}

void AtlasConnectDialog::apply_quick_query() {
  const QString raw = quick_edit_->text().trimmed();
  if (raw.isEmpty()) {
    parse_hint_label_->hide();
    return;
  }
  const auto parsed = parse_connect_query(index_, raw.toStdString());
  if (parsed.has_value()) {
    select_combo_by_id(from_combo_, QString::fromStdString(parsed->first));
    select_combo_by_id(to_combo_, QString::fromStdString(parsed->second));
    parse_hint_label_->setText(
        QStringLiteral("Matched: %1 ↔ %2")
            .arg(QString::fromStdString(graph_node_display(index_, parsed->first)),
                 QString::fromStdString(graph_node_display(index_, parsed->second))));
    parse_hint_label_->show();
  } else {
    parse_hint_label_->hide();
  }
}

QString AtlasConnectDialog::selected_from_id() const {
  return from_combo_ ? from_combo_->currentData().toString() : QString{};
}

QString AtlasConnectDialog::selected_to_id() const {
  return to_combo_ ? to_combo_->currentData().toString() : QString{};
}

bool AtlasConnectDialog::decided_only() const {
  return decided_only_check_ && decided_only_check_->isChecked();
}

}  // namespace rp::dashboard::atlas_shell
