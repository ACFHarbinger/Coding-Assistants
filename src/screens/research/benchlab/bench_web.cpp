#include "bench_web.hpp"

#include <QLabel>
#include <QMutex>
#include <QMutexLocker>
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
int effective_port(const QUrl& u) {
  if (u.port() > 0) return u.port();
  if (u.scheme() == QLatin1String("http")) return 80;
  if (u.scheme() == QLatin1String("https")) return 443;
  return -1;
}

bool same_origin(const QUrl& a, const QUrl& b) {
  return !b.scheme().isEmpty() && !b.host().isEmpty() && a.scheme() == b.scheme() && a.host() == b.host() &&
         effective_port(a) == effective_port(b);
}

// Adds the bearer only to requests for the control server's own origin (called on the IO thread).
class AuthInterceptor : public QWebEngineUrlRequestInterceptor {
 public:
  using QWebEngineUrlRequestInterceptor::QWebEngineUrlRequestInterceptor;

  void set_endpoint(const QUrl& origin, const QByteArray& header) {
    QMutexLocker lock(&mu_);
    origin_ = origin;
    header_ = header;
  }

  void interceptRequest(QWebEngineUrlRequestInfo& info) override {
    QUrl origin;
    QByteArray header;
    {
      QMutexLocker lock(&mu_);
      origin = origin_;
      header = header_;
    }
    if (!header.isEmpty() && same_origin(info.requestUrl(), origin)) {
      info.setHttpHeader("Authorization", header);
    }
  }

 private:
  mutable QMutex mu_;
  QUrl origin_;
  QByteArray header_;
};

class BenchWebPage : public QWebEnginePage {
 public:
  BenchWebPage(QWebEngineProfile* profile, QObject* parent = nullptr) : QWebEnginePage(profile, parent) {}

  void set_origin(const QUrl& origin) { origin_ = origin; }
  QStringList console_errors() const { return errors_; }
  void clear_errors() { errors_.clear(); }

 protected:
  bool acceptNavigationRequest(const QUrl& url, NavigationType, bool) override {
    if (url.scheme() == QLatin1String("about")) return true;
    return same_origin(url, origin_);
  }

  void javaScriptConsoleMessage(JavaScriptConsoleMessageLevel level, const QString& message, int line,
                                const QString& source) override {
    if (level == ErrorMessageLevel) {
      errors_.push_back(QStringLiteral("%1:%2: %3").arg(source, QString::number(line), message));
    }
  }

 private:
  QUrl origin_;
  QStringList errors_;
};
}  // namespace

struct WebPanel::Engine {
  QWebEngineProfile* profile = nullptr;
  AuthInterceptor* interceptor = nullptr;
  QWebEngineView* view = nullptr;
  BenchWebPage* page = nullptr;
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

void WebPanel::ensure_engine() {
#if RP_BENCH_WEB
  if (engine_->view) return;
  // Off the record: no cookies, cache or local storage on disk.
  engine_->profile = new QWebEngineProfile(this);
  engine_->interceptor = new AuthInterceptor(engine_->profile);
  engine_->interceptor->set_endpoint(QUrl(base_url_), auth_header_.toUtf8());
  engine_->profile->setUrlRequestInterceptor(engine_->interceptor);
  engine_->view = new QWebEngineView(this);
  engine_->page = new BenchWebPage(engine_->profile, engine_->view);
  engine_->page->set_origin(QUrl(base_url_));
  engine_->page->settings()->setAttribute(QWebEngineSettings::LocalContentCanAccessRemoteUrls, false);
  engine_->page->settings()->setAttribute(QWebEngineSettings::WebGLEnabled, true);
  engine_->view->setPage(engine_->page);
  connect(engine_->view, &QWebEngineView::loadFinished, this, [this](bool ok) {
    loaded_ = ok;
    emit load_finished(ok);
  });
  view_ = engine_->view;
  layout()->addWidget(view_);
#endif
}

WebPanel::~WebPanel() {
#if RP_BENCH_WEB
  // Clear the IO-thread interceptor and destroy view + page before their profile.
  if (engine_) {
    if (engine_->profile) engine_->profile->setUrlRequestInterceptor(nullptr);
    QPointer<QWebEnginePage> page = engine_->view ? engine_->view->page() : nullptr;
    delete engine_->view;
    engine_->view = nullptr;
    delete page.data();
    engine_->page = nullptr;
    delete engine_->profile;
    engine_->profile = nullptr;
  }
#endif
  delete engine_;
}

QString WebPanel::page_url() const { return base_url_ + "/benchlab/" + page_; }

QStringList WebPanel::console_errors() const {
#if RP_BENCH_WEB
  return (engine_ && engine_->page) ? engine_->page->console_errors() : QStringList{};
#else
  return {};
#endif
}

void WebPanel::set_endpoint(const QString& base_url, const QString& auth_header) {
  QString b = base_url;
  while (b.endsWith('/')) b.chop(1);
  const bool base_changed = !b.isEmpty() && b != base_url_;
  if (!b.isEmpty()) base_url_ = b;
  auth_header_ = auth_header;
#if RP_BENCH_WEB
  if (engine_->interceptor) {
    const QUrl origin(base_url_);
    engine_->interceptor->set_endpoint(origin, auth_header_.toUtf8());
    if (engine_->page) engine_->page->set_origin(origin);
  }
  if (requested_ && base_changed) load();
#else
  (void)base_changed;
  fallback_->setText(tr("This dashboard was built without Qt WebEngine, so the Bench Lab web panel cannot be shown "
                        "here.\nPage: %1\nBuild with qt6-webengine-dev (see dashboard/src/screens/research/benchlab/README.md).")
                         .arg(page_url()));
#endif
}

void WebPanel::load() {
  requested_ = true;
#if RP_BENCH_WEB
  ensure_engine();
  loaded_ = false;
  if (engine_->page) engine_->page->clear_errors();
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
  ensure_engine();
  engine_->view->page()->runJavaScript(script, [done](const QVariant& v) {
    if (done) done(v.toString());
  });
#else
  (void)script;
  if (done) done(QString());
#endif
}

}  // namespace rp::dashboard::research::bench
