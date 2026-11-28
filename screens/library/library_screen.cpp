#include "library_screen.hpp"

#include <QFrame>
#include <QGridLayout>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QScrollArea>
#include <QSignalBlocker>
#include <QUrl>
#include <QVBoxLayout>

#include <algorithm>

#include "json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::library {

LibraryWidget::LibraryWidget(QWidget* parent) : QWidget(parent) {
  build_ui();
  refresh_catalog_views();
  refresh_ledger_view();
}

void LibraryWidget::build_ui() {
  auto* outer = new QVBoxLayout(this);
  outer->setContentsMargins(0, 0, 0, 0);

  auto* scroll = new QScrollArea(this);
  scroll->setWidgetResizable(true);
  scroll->setFrameShape(QFrame::NoFrame);
  auto* host = new QWidget(scroll);
  auto* root = new QVBoxLayout(host);
  root->setContentsMargins(10, 10, 10, 10);
  root->setSpacing(10);

  auto* top = new QHBoxLayout();
  auto* subtitle = new QLabel("Checked-in workflows, prompt recipes, style block, custom nodes, and model ledger", host);
  subtitle->setStyleSheet("color: #9aa7bd;");
  top->addWidget(subtitle);
  top->addStretch(1);
  auto* reload_btn = new QPushButton("Reload", host);
  top->addWidget(reload_btn);
  root->addLayout(top);

  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  {
      auto* top_lay = qobject_cast<QVBoxLayout*>(layout());
      if (top_lay) top_lay->insertWidget(0, status_strip_);
  }
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });
  error_label_ = new QLabel(host);
  error_label_->setStyleSheet("color: #eb3b5a;");
  error_label_->setWordWrap(true);
  error_label_->hide();
  root->addWidget(error_label_);

  // 4 summary stat cards.
  auto* stats = new QGridLayout();
  auto make_stat = [&](int col, const QString& title, QLabel*& out_val) {
    auto* box = new QGroupBox(title, host);
    auto* bl = new QVBoxLayout(box);
    out_val = new QLabel("0", box);
    out_val->setStyleSheet("font-size: 16px; font-weight: bold;");
    bl->addWidget(out_val);
    stats->addWidget(box, 0, col);
  };
  make_stat(0, "Workflows", stat_workflows_);
  make_stat(1, "Prompt Recipes", stat_prompts_);
  make_stat(2, "Custom Nodes", stat_nodes_);
  make_stat(3, "Models on Disk", stat_models_);
  root->addLayout(stats);

  // Style card.
  auto* style_box = new QGroupBox("Style", host);
  auto* stl = new QVBoxLayout(style_box);
  style_pos_ = new QLabel(style_box);
  style_pos_->setWordWrap(true);
  style_neg_ = new QLabel(style_box);
  style_neg_->setWordWrap(true);
  style_neg_->setStyleSheet("color: #8f9bb3;");
  style_lora_ = new QLabel(style_box);
  style_lora_->setStyleSheet("color: #9aa7bd;");
  stl->addWidget(style_pos_);
  stl->addWidget(style_neg_);
  stl->addWidget(style_lora_);
  root->addWidget(style_box);

  // Workflows & Prompts card with search + Issues-only filter.
  auto* wp_box = new QGroupBox("Workflows and prompts", host);
  auto* wpl = new QVBoxLayout(wp_box);
  auto* filter_row = new QHBoxLayout();
  search_edit_ = new QLineEdit(wp_box);
  search_edit_->setPlaceholderText("Search asset_id, workflow, target…");
  issues_only_check_ = new QCheckBox("Issues only", wp_box);
  sort_combo_ = new QComboBox(wp_box);
  sort_combo_->addItem("Default", "default");
  sort_combo_->addItem("Name (A–Z)", "name_asc");
  sort_combo_->addItem("Name (Z–A)", "name_desc");
  sort_combo_->addItem("Issues first", "issues_first");
  filter_row->addWidget(search_edit_, 1);
  filter_row->addWidget(issues_only_check_);
  filter_row->addWidget(new QLabel("Sort:", wp_box));
  filter_row->addWidget(sort_combo_);
  wpl->addLayout(filter_row);

  workflows_heading_ = new QLabel("<b>Workflows (0)</b>", wp_box);
  workflows_list_ = new QListWidget(wp_box);
  workflows_list_->setMaximumHeight(160);
  workflows_list_->setTextElideMode(Qt::ElideRight);
  workflows_list_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  prompts_heading_ = new QLabel("<b>Prompts (0)</b>", wp_box);
  prompts_list_ = new QListWidget(wp_box);
  prompts_list_->setMaximumHeight(220);
  prompts_list_->setTextElideMode(Qt::ElideRight);
  prompts_list_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);

  wpl->addWidget(workflows_heading_);
  wpl->addWidget(workflows_list_);
  wpl->addWidget(prompts_heading_);
  wpl->addWidget(prompts_list_);
  root->addWidget(wp_box);

  // Custom nodes card.
  auto* nodes_box = new QGroupBox("Custom nodes", host);
  auto* nl = new QVBoxLayout(nodes_box);
  nodes_list_ = new QListWidget(nodes_box);
  nodes_list_->setMaximumHeight(150);
  nodes_list_->setTextElideMode(Qt::ElideRight);
  nodes_list_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  nl->addWidget(nodes_list_);
  root->addWidget(nodes_box);

  // Model ledger card.
  auto* ledger_box = new QGroupBox("Model ledger", host);
  auto* ll = new QVBoxLayout(ledger_box);
  models_root_label_ = new QLabel("Hashing reads the whole file.", ledger_box);
  models_root_label_->setStyleSheet("color: #8f9bb3;");
  hash_note_label_ = new QLabel(ledger_box);
  hash_note_label_->setStyleSheet("color: #26de81;");
  hash_note_label_->hide();

  ledger_table_ = new QTableWidget(0, 5, ledger_box);
  ledger_table_->setHorizontalHeaderLabels({"File", "Licence", "Size", "On disk", "Verify"});
  ledger_table_->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
  for (int c = 1; c < 5; ++c) {
    ledger_table_->horizontalHeader()->setSectionResizeMode(c, QHeaderView::ResizeToContents);
  }
  ledger_table_->verticalHeader()->setVisible(false);
  ledger_table_->verticalHeader()->setDefaultSectionSize(34);
  ledger_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  ledger_table_->setMinimumHeight(240);

  ll->addWidget(models_root_label_);
  ll->addWidget(hash_note_label_);
  ll->addWidget(ledger_table_);
  root->addWidget(ledger_box);

  scroll->setWidget(host);
  outer->addWidget(scroll);

  restoring_layout_ = true;
  {
    using rp::dashboard::common::LayoutStore;
    search_edit_->setText(LayoutStore::load_filter_string("library", "search", ""));
    issues_only_check_->setChecked(LayoutStore::load_filter_bool("library", "issues_only", false));
    const QString saved_sort = LayoutStore::load_sort_string("library", "order", "default");
    if (int idx = sort_combo_->findData(saved_sort); idx >= 0) {
      sort_combo_->setCurrentIndex(idx);
    }
  }
  restoring_layout_ = false;

  connect(reload_btn, &QPushButton::clicked, this, &LibraryWidget::reload);
  connect(search_edit_, &QLineEdit::textChanged, this, [this](const QString& text) {
    if (!restoring_layout_) {
      rp::dashboard::common::LayoutStore::save_filter_string("library", "search", text);
    }
    refresh_catalog_views();
  });
  connect(issues_only_check_, &QCheckBox::toggled, this, [this](bool checked) {
    if (!restoring_layout_) {
      rp::dashboard::common::LayoutStore::save_filter_bool("library", "issues_only", checked);
    }
    refresh_catalog_views();
  });
  connect(sort_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, [this](int) {
    if (!restoring_layout_) {
      rp::dashboard::common::LayoutStore::save_sort_string("library", "order",
                                                           sort_combo_->currentData().toString());
    }
    refresh_catalog_views();
  });
}

void LibraryWidget::set_control_endpoint(const QString& base_url, const QString& auth_header) {
  base_url_ = base_url;
  auth_header_ = auth_header;
}

void LibraryWidget::set_status_callback(std::function<void(const std::string&)> cb) {
  status_cb_ = std::move(cb);
}

void LibraryWidget::set_catalog(const CatalogData& catalog) {
  catalog_ = catalog;
  error_label_->hide();
  refresh_catalog_views();
  emit catalog_loaded(static_cast<int>(catalog_.workflows.size()),
                      static_cast<int>(catalog_.prompts.size()));
}

void LibraryWidget::set_ledger(const LedgerData& ledger) {
  ledger_ = ledger;
  error_label_->hide();
  refresh_ledger_view();
  emit ledger_loaded(static_cast<int>(ledger_.rows.size()));
}

void LibraryWidget::reload() {
  status_strip_->set_loading(QStringLiteral("Loading the library…"));
  ++in_flight_;
  ++in_flight_;
  error_label_->hide();

  auto make_get = [&](const QString& path) {
    QString base = base_url_;
    while (base.endsWith('/')) base.chop(1);
    QNetworkRequest req(QUrl(base + path));
    req.setAttribute(QNetworkRequest::RedirectPolicyAttribute,
                     QNetworkRequest::ManualRedirectPolicy);
    req.setRawHeader("Cache-Control", "no-store");
    if (!auth_header_.isEmpty()) {
      req.setRawHeader("Authorization", auth_header_.toUtf8());
    }
    return nam_.get(req);
  };

  QNetworkReply* cat_rep = make_get("/catalog");
  connect(cat_rep, &QNetworkReply::finished, this, [this, cat_rep]() {
    const QByteArray body = cat_rep->readAll();
    const int st = cat_rep->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (cat_rep->error() == QNetworkReply::NoError && st >= 200 && st < 300) {
      CatalogData parsed;
      std::string err;
      if (parse_catalog_json(std::string_view(body.constData(), body.size()), parsed, &err)) {
        set_catalog(parsed);
        if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
      } else {
        in_flight_ = 0;
        status_strip_->set_error(QString::fromStdString(err));
        error_label_->setText(QString::fromStdString(err));
        error_label_->show();
        emit error_occurred(QString::fromStdString(err));
      }
    } else {
      const QString msg = st > 0 ? QString("HTTP %1: %2").arg(st).arg(cat_rep->errorString())
                                 : cat_rep->errorString();
      in_flight_ = 0;
      status_strip_->set_error(msg);
      error_label_->setText(msg);
      error_label_->show();
      emit error_occurred(msg);
    }
    cat_rep->deleteLater();
  });

  QNetworkReply* led_rep = make_get("/ledger");
  connect(led_rep, &QNetworkReply::finished, this, [this, led_rep]() {
    const QByteArray body = led_rep->readAll();
    const int st = led_rep->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (led_rep->error() == QNetworkReply::NoError && st >= 200 && st < 300) {
      LedgerData parsed;
      std::string err;
      if (parse_ledger_json(std::string_view(body.constData(), body.size()), parsed, &err)) {
        set_ledger(parsed);
        if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
      } else {
        in_flight_ = 0;
        status_strip_->set_error(QString::fromStdString(err));
        error_label_->setText(QString::fromStdString(err));
        error_label_->show();
        emit error_occurred(QString::fromStdString(err));
      }
    } else {
      const QString msg = st > 0 ? QString("HTTP %1: %2").arg(st).arg(led_rep->errorString())
                                 : led_rep->errorString();
      in_flight_ = 0;
      status_strip_->set_error(msg);
      error_label_->setText(msg);
      error_label_->show();
      emit error_occurred(msg);
    }
    led_rep->deleteLater();
  });
}

void LibraryWidget::refresh_catalog_views() {
  const int clean_wf = count_clean_workflows(catalog_.workflows);
  stat_workflows_->setText(QString("%1 (%2 clean)").arg(catalog_.workflows.size()).arg(clean_wf));
  stat_nodes_->setText(QString("%1 pinned").arg(catalog_.nodes.size()));

  style_pos_->setText(QString::fromStdString(catalog_.style.positive_prefix));
  style_neg_->setText(QString::fromStdString(catalog_.style.negative_block));
  const std::string lora =
      catalog_.style.lora_name.empty() ? "none pinned" : catalog_.style.lora_name;
  style_lora_->setText(QString("LoRA name: %1").arg(QString::fromStdString(lora)));

  const std::string q = search_edit_->text().toStdString();
  const bool issues_only = issues_only_check_->isChecked();
  auto wfs = filter_workflows(catalog_.workflows, q, issues_only);
  auto ps = filter_prompts(catalog_.prompts, q, issues_only);
  const QString sort_order = sort_combo_ ? sort_combo_->currentData().toString()
                                         : QStringLiteral("default");
  if (sort_order == "name_asc") {
    std::stable_sort(wfs.begin(), wfs.end(), [](const WorkflowEntry& a, const WorkflowEntry& b) {
      return QString::fromStdString(a.name).toLower() < QString::fromStdString(b.name).toLower();
    });
    std::stable_sort(ps.begin(), ps.end(), [](const PromptEntry& a, const PromptEntry& b) {
      return QString::fromStdString(a.asset_id).toLower() <
             QString::fromStdString(b.asset_id).toLower();
    });
  } else if (sort_order == "name_desc") {
    std::stable_sort(wfs.begin(), wfs.end(), [](const WorkflowEntry& a, const WorkflowEntry& b) {
      return QString::fromStdString(a.name).toLower() > QString::fromStdString(b.name).toLower();
    });
    std::stable_sort(ps.begin(), ps.end(), [](const PromptEntry& a, const PromptEntry& b) {
      return QString::fromStdString(a.asset_id).toLower() >
             QString::fromStdString(b.asset_id).toLower();
    });
  } else if (sort_order == "issues_first") {
    std::stable_sort(wfs.begin(), wfs.end(), [](const WorkflowEntry& a, const WorkflowEntry& b) {
      return a.issues.size() > b.issues.size();
    });
    std::stable_sort(ps.begin(), ps.end(), [](const PromptEntry& a, const PromptEntry& b) {
      return a.issues.size() > b.issues.size();
    });
  }

  stat_prompts_->setText(QString("%1 (%2 shown)").arg(catalog_.prompts.size()).arg(ps.size()));
  workflows_heading_->setText(QString("<b>Workflows (%1)</b>").arg(wfs.size()));
  prompts_heading_->setText(QString("<b>Prompts (%1)</b>").arg(ps.size()));

  workflows_list_->clear();
  for (const auto& w : wfs) {
    QStringList pipe;
    for (const auto& s : w.pipeline) pipe << QString::fromStdString(s);
    QString line = QString("%1 · [%2] · %3")
                       .arg(QString::fromStdString(w.name),
                            QString::fromStdString(w.format),
                            pipe.join(" -> "));
    if (!w.issues.empty()) {
      line += QString(" · %1 issue(s)").arg(w.issues.size());
    } else {
      line += " · ok";
    }
    workflows_list_->addItem(line);
  }

  prompts_list_->clear();
  for (const auto& p : ps) {
    QString line = QString("%1 · %2 · seed %3 · %4")
                       .arg(QString::fromStdString(p.asset_id),
                            QString::fromStdString(p.workflow),
                            p.seed.has_value() ? QString::number(*p.seed) : "none",
                            QString::fromStdString(p.target));
    line += p.issues.empty() ? " · ready" : " · issues";
    prompts_list_->addItem(line);
  }

  nodes_list_->clear();
  for (const auto& n : catalog_.nodes) {
    nodes_list_->addItem(QString("%1 · %2 · %3")
                             .arg(QString::fromStdString(n.id),
                                  QString::fromStdString(n.license),
                                  QString::fromStdString(n.short_commit())));
  }
}

void LibraryWidget::refresh_ledger_view() {
  const int verified = count_verified_models(ledger_.rows);
  stat_models_->setText(QString("%1 / %2").arg(verified).arg(ledger_.rows.size()));
  models_root_label_->setText(
      QString("%1. Hashing reads the whole file.").arg(QString::fromStdString(ledger_.models_root)));

  ledger_table_->setRowCount(static_cast<int>(ledger_.rows.size()));
  for (size_t i = 0; i < ledger_.rows.size(); ++i) {
    const auto& row = ledger_.rows[i];
    const int r = static_cast<int>(i);
    ledger_table_->setItem(r, 0, new QTableWidgetItem(QString::fromStdString(row.key)));
    ledger_table_->setItem(r, 1, new QTableWidgetItem(QString::fromStdString(row.license)));
    ledger_table_->setItem(r, 2, new QTableWidgetItem(QString::fromStdString(format_bytes(row.size))));
    ledger_table_->setItem(r, 3, new QTableWidgetItem(QString::fromStdString(ledger_row_status_label(row))));

    auto* btn = new QPushButton("Hash this file", ledger_table_);
    btn->setEnabled(row.present && hashing_key_ != row.key);
    const std::string key = row.key;
    connect(btn, &QPushButton::clicked, this, [this, key]() { hash_model_file(key); });
    ledger_table_->setCellWidget(r, 4, btn);
  }
}

void LibraryWidget::hash_model_file(const std::string& key) {
  hashing_key_ = key;
  hash_note_label_->setText(QString("Reading %1.").arg(QString::fromStdString(key)));
  hash_note_label_->show();
  refresh_ledger_view();

  QString base = base_url_;
  while (base.endsWith('/')) base.chop(1);
  QNetworkRequest req(QUrl(base + "/ledger/hash"));
  req.setAttribute(QNetworkRequest::RedirectPolicyAttribute,
                   QNetworkRequest::ManualRedirectPolicy);
  req.setHeader(QNetworkRequest::ContentTypeHeader, "application/json");
  req.setRawHeader("Cache-Control", "no-store");
  if (!auth_header_.isEmpty()) {
    req.setRawHeader("Authorization", auth_header_.toUtf8());
  }

  QNetworkReply* rep = nam_.post(req, QByteArray::fromStdString(build_hash_request_payload(key)));
  connect(rep, &QNetworkReply::finished, this, [this, rep, key]() {
    hashing_key_.clear();
    const QByteArray body = rep->readAll();
    const int st = rep->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (rep->error() == QNetworkReply::NoError && st >= 200 && st < 300) {
      HashResult res;
      if (parse_hash_result_json(std::string_view(body.constData(), body.size()), res)) {
        const QString note = res.matches
                                 ? QString("%1 matches the lock.").arg(QString::fromStdString(key))
                                 : QString("%1 hash differs.").arg(QString::fromStdString(key));
        hash_note_label_->setText(note);
        hash_note_label_->show();
        if (status_cb_) status_cb_(note.toStdString());
      }
    } else {
      const QString msg = st > 0 ? QString("HTTP %1: %2").arg(st).arg(rep->errorString())
                                 : rep->errorString();
      error_label_->setText(msg);
      error_label_->show();
      emit error_occurred(msg);
    }
    refresh_ledger_view();
    rep->deleteLater();
  });
}

void LibraryWidget::reset_layout_state() {
  restoring_layout_ = true;
  {
    const QSignalBlocker b1(search_edit_);
    const QSignalBlocker b2(issues_only_check_);
    const QSignalBlocker b3(sort_combo_);
    search_edit_->clear();
    issues_only_check_->setChecked(false);
    sort_combo_->setCurrentIndex(0);
  }
  restoring_layout_ = false;
  refresh_catalog_views();
}

QString LibraryWidget::current_search_filter() const {
  return search_edit_ ? search_edit_->text() : QString();
}
bool LibraryWidget::current_issues_only() const {
  return issues_only_check_ && issues_only_check_->isChecked();
}
QString LibraryWidget::current_sort_order() const {
  return sort_combo_ ? sort_combo_->currentData().toString() : QStringLiteral("default");
}
void LibraryWidget::set_filters_and_sort(const QString& search, bool issues_only,
                                         const QString& sort_order) {
  search_edit_->setText(search);
  issues_only_check_->setChecked(issues_only);
  if (int idx = sort_combo_->findData(sort_order); idx >= 0) sort_combo_->setCurrentIndex(idx);
}

#if RP_LIBRARY_HAS_SCREEN_IFACE
LibraryScreen::LibraryScreen(QWidget* parent) : widget_(new LibraryWidget(parent)) {}

rp::dashboard::ScreenDescriptor LibraryScreen::descriptor() const {
  return {"library", "Library", "Dataset & Models",
          "Workflows, prompt recipes, style block, pinned custom nodes, and model ledger"};
}

void LibraryScreen::attach(const rp::dashboard::ScreenContext& ctx) {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (ctx.api) {
    widget_->set_control_endpoint(
        QString::fromStdString(ctx.api->base_url().origin),
        QString::fromStdString(ctx.api->auth().authorization_header));
  }
#endif
  if (ctx.set_status) {
    widget_->set_status_callback(ctx.set_status);
  }
}

void LibraryScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->reload(); }

std::vector<rp::dashboard::ScreenCommand> LibraryScreen::commands() {
  if (!widget_) return {};
  return {
      {"library.reload", "Reload Catalog & Model Ledger", "Library", "F5",
       "refresh workflows prompts ledger sha256",
       [this]() { if (widget_) widget_->reload(); }},
  };
}

void LibraryScreen::on_layout_reset() {
  if (widget_) widget_->reset_layout_state();
}
#endif

}  // namespace rp::dashboard::library
