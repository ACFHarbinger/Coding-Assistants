// CA Operations and its optional Rogue Play credit connection.

#include "ca_ops_screen.hpp"

#include <QHBoxLayout>
#include <QVBoxLayout>

#include <utility>

#include "net/api_client.hpp"
#include "screens/credit/credit_panel.hpp"
#include "screens/ca_overview/ca_api_transport.hpp"
#include "screens/ca_overview/ca_widgets.hpp"

namespace rp::dashboard::ca_overview_ops {

namespace {

QWidget* create_rp_credit_tab(QWidget* parent) {
  // RP control issues its own overseer token. Never send the CA session's credentials there.
  const auto endpoint = qgetenv("CA_RP_CREDIT_URL").trimmed();
  const auto token = qgetenv("ROGUE_PLAY_DASHBOARD_TOKEN").trimmed();
  const auto url = validate_control_url(endpoint.toStdString());
  if (endpoint.isEmpty() || !url.ok || token.isEmpty() || token.contains('\r') || token.contains('\n')) {
    auto* setup = new QLabel(QObject::tr(
        "Set CA_RP_CREDIT_URL to the Rogue Play control URL and ROGUE_PLAY_DASHBOARD_TOKEN "
        "to its overseer token, then restart the dashboard."), parent);
    setup->setObjectName("rpCreditSetup");
    setup->setWordWrap(true);
    setup->setAlignment(Qt::AlignCenter);
    return setup;
  }

  AuthResolution auth;
  auth.authorization_header = "Bearer " + token.toStdString();
  auth.accounts_initialized = true;
  auto* client = new ApiClient(ApiTarget{url.url, std::move(auth)}, parent);
  auto* panel = new CreditPanel(client, parent);
  client->setParent(panel);
  return panel;
}

}  // namespace

CaOpsWidget::CaOpsWidget(QWidget* parent, CaTransport* transport) : QWidget(parent) {
  if (transport) {
    transport_ = transport;
  } else {
    own_transport_ = std::make_unique<ApiTransport>(this);
    transport_ = own_transport_.get();
  }

  auto* layout = new QVBoxLayout(this);
  auto* header = new QHBoxLayout();
  auto* title_col = new QVBoxLayout();
  title_col->addWidget(card_title(this, QStringLiteral("Operations")));
  title_col->addWidget(muted_label(this, QStringLiteral(
      "System telemetry, budgets and provider quotas, MCP tools, wakes and the team scorecard.")));
  header->addLayout(title_col, 1);
  auto* refresh_btn = new QPushButton(QStringLiteral("Refresh"), this);
  refresh_btn->setObjectName("caOpsRefresh");
  connect(refresh_btn, &QPushButton::clicked, this, [this] { refresh(); });
  header->addWidget(refresh_btn);
  layout->addLayout(header);

  tabs_ = new QTabWidget(this);
  tabs_->setObjectName("caOpsTabs");
  system_ = new OpsSystemTab(transport_, tabs_);
  usage_ = new OpsUsageTab(transport_, tabs_);
  tools_ = new OpsToolsTab(transport_, tabs_);
  wakes_ = new OpsWakesTab(transport_, tabs_);
  scorecard_ = new OpsScorecardTab(transport_, tabs_);
  const auto labels = ops_tabs();
  QWidget* pages[] = {system_, usage_, tools_, wakes_, scorecard_, create_rp_credit_tab(tabs_)};
  for (size_t i = 0; i < labels.size(); ++i) tabs_->addTab(pages[i], qs(labels[i].second));
  connect(tabs_, &QTabWidget::currentChanged, this, [this](int index) { on_tab_changed(index); });
  layout->addWidget(tabs_, 1);
}

CaOpsWidget::~CaOpsWidget() = default;

void CaOpsWidget::set_api(rp::dashboard::ApiClient* api) {
  if (own_transport_) own_transport_->use(api);
}

std::string CaOpsWidget::current_tab() const {
  const auto labels = ops_tabs();
  const int index = tabs_->currentIndex();
  return index >= 0 && index < static_cast<int>(labels.size()) ? labels[static_cast<size_t>(index)].first
                                                                : std::string();
}

void CaOpsWidget::select_tab(const std::string& id) {
  const auto labels = ops_tabs();
  for (size_t i = 0; i < labels.size(); ++i) {
    if (labels[i].first == id) tabs_->setCurrentIndex(static_cast<int>(i));
  }
}

void CaOpsWidget::refresh() {
  if (auto* tab = qobject_cast<OpsTabBase*>(tabs_->currentWidget())) {
    loaded_.insert(tabs_->currentIndex());
    tab->refresh();
  } else if (auto* credit = dynamic_cast<CreditPanel*>(tabs_->currentWidget())) {
    loaded_.insert(tabs_->currentIndex());
    credit->refresh_balance();
  }
}

void CaOpsWidget::on_tab_changed(int index) {
  system_->set_polling(active_ && index == 0);
  if (active_ && !loaded_.count(index)) refresh();
}

void CaOpsWidget::set_active(bool active) {
  active_ = active;
  system_->set_polling(active_ && tabs_->currentIndex() == 0);
  if (active_) refresh();
}

CaOpsScreen::CaOpsScreen(QWidget* parent, CaTransport* transport) {
  widget_ = new CaOpsWidget(parent, transport);
}

rp::dashboard::ScreenDescriptor CaOpsScreen::descriptor() const {
  return {kOpsScreenId, "Operations", "Agents", "System, usage, tools, wakes and the team scorecard"};
}

void CaOpsScreen::attach(const rp::dashboard::ScreenContext& ctx) { widget_->set_api(ctx.api); }

void CaOpsScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  const auto tab = request.params.find("tab");
  if (tab != request.params.end()) widget_->select_tab(tab->second);
  widget_->set_active(true);
}

void CaOpsScreen::on_deactivated() { widget_->set_active(false); }

std::vector<rp::dashboard::ScreenCommand> CaOpsScreen::commands() {
  std::vector<rp::dashboard::ScreenCommand> out = {
      {"ca-ops.refresh", "Refresh the operations tab", "Agents", "", "operations ca refresh",
       [w = widget_]() { w->refresh(); }}};
  for (const auto& [id, label] : ops_tabs()) {
    out.push_back({"ca-ops.tab." + id, "Operations: " + label, "Agents", "", "operations ca " + id,
                   [w = widget_, id = id]() { w->select_tab(id); }});
  }
  return out;
}

}  // namespace rp::dashboard::ca_overview_ops
