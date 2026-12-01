#include "bench_web.hpp"

#include <QLabel>
#include <QPointer>
#include <QUrl>
#include <QVBoxLayout>

#if defined(RP_BENCH_HAS_WEBENGINE) && RP_BENCH_HAS_WEBENGINE
#include <QWebEnginePage>
#include <QWebEngineProfile>
#include <QWebEngineSettings>
#include <QWebEngineUrlRequestInterceptor>
#include <QWebEngineView>
#define RP_BENCH_WEB 1
#else
#define RP_BENCH_WEB 0
#endif

namespace rp::dashboard::research::bench {

#if RP_BENCH_WEB
namespace {
// Adds the bearer only to requests for the control server's own origin.
class AuthInterceptor : public QWebEngineUrlRequestInterceptor {
 public:
  using QWebEngineUrlRequestInterceptor::QWebEngineUrlRequestInterceptor;
  QUrl origin;
  QByteArray header;
  void interceptRequest(QWebEngineUrlRequestInfo& info) override {
    const QUrl u = info.requestUrl();
    if (!header.isEmpty() && u.scheme() == origin.scheme() && u.host() == origin.host() && u.port() == origin.port()) {
      info.setHttpHeader("Authorization", header);
    }
  }
};
}  // namespace

struct WebPanel::Engine {
  QWebEngineProfile* profile = nullptr;
  AuthInterceptor* interceptor = nullptr;
  QWebEngineView* view = nullptr;
};
#else
struct WebPanel::Engine {};
#endif

bool WebPanel::has_engine() { return RP_BENCH_WEB != 0; }

WebPanel::WebPanel(const QString& page, QWidget* parent) : QWidget(parent), page_(page) {
  setObjectName("benchWebPanel");
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(0, 0, 0, 0);
#if RP_BENCH_WEB
  engine_ = new Engine;
  // Off the record: no cookies, cache or local storage on disk.
  engine_->profile = new QWebEngineProfile(this);
  engine_->interceptor = new AuthInterceptor(engine_->profile);
  engine_->profile->setUrlRequestInterceptor(engine_->interceptor);
  engine_->view = new QWebEngineView(this);
  auto* web_page = new QWebEnginePage(engine_->profile, engine_->view);
  web_page->settings()->setAttribute(QWebEngineSettings::LocalContentCanAccessRemoteUrls, false);
  web_page->settings()->setAttribute(QWebEngineSettings::WebGLEnabled, true);
  engine_->view->setPage(web_page);
  connect(engine_->view, &QWebEngineView::loadFinished, this, [this](bool ok) {
    loaded_ = ok;
    emit load_finished(ok);
  });
  view_ = engine_->view;
  root->addWidget(view_);
#else
  fallback_ = new QLabel(this);
  fallback_->setObjectName("benchWebFallback");
  fallback_->setWordWrap(true);
  fallback_->setAlignment(Qt::AlignCenter);
  fallback_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  view_ = fallback_;
  root->addWidget(fallback_);
#endif
}

WebPanel::~WebPanel() {
#if RP_BENCH_WEB
  // The page must be gone before its profile (an earlier child of this widget).
  if (engine_ && engine_->view) {
    QPointer<QWebEnginePage> page = engine_->view->page();
    delete engine_->view;
    delete page.data();
    delete engine_->profile;
  }
#endif
  delete engine_;
}

QString WebPanel::page_url() const { return base_url_ + "/benchlab/" + page_; }

void WebPanel::set_endpoint(const QString& base_url, const QString& auth_header) {
  QString b = base_url;
  while (b.endsWith('/')) b.chop(1);
  if (!b.isEmpty()) base_url_ = b;
  auth_header_ = auth_header;
#if RP_BENCH_WEB
  engine_->interceptor->origin = QUrl(base_url_);
  engine_->interceptor->header = auth_header_.toUtf8();
#else
  fallback_->setText(tr("This dashboard was built without Qt WebEngine, so the Bench Lab web panel cannot be shown "
                        "here.\nPage: %1\nBuild with qt6-webengine-dev (see dashboard/screens/research/benchlab/README.md).")
                         .arg(page_url()));
#endif
}

void WebPanel::load() {
  requested_ = true;
#if RP_BENCH_WEB
  loaded_ = false;
  engine_->view->load(QUrl(page_url()));
#else
  set_endpoint(base_url_, auth_header_);
#endif
}

void WebPanel::ensure_loaded() {
  if (!requested_) load();
}

void WebPanel::showEvent(QShowEvent* event) {
  QWidget::showEvent(event);
  ensure_loaded();
}

void WebPanel::run_js(const QString& script, std::function<void(const QString&)> done) {
#if RP_BENCH_WEB
  engine_->view->page()->runJavaScript(script, [done](const QVariant& v) {
    if (done) done(v.toString());
  });
#else
  (void)script;
  if (done) done(QString());
#endif
}

}  // namespace rp::dashboard::research::bench
