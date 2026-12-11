#include "browser_pane.hpp"

#include <QHBoxLayout>
#include <QVBoxLayout>

#ifdef CA_TERMINALS_HAS_WEBENGINE
#include <QWebEnginePage>
#include <QWebEngineProfile>
#include <QWebEngineView>
#endif

namespace rp::dashboard::ca_terminals {

#ifdef CA_TERMINALS_HAS_WEBENGINE
namespace {

// The Tauri pane's on_navigation and on_new_window guards.
class GuardedPage : public QWebEnginePage {
 public:
  GuardedPage(QWebEngineProfile* profile, std::function<bool(const QString&)> accept, QObject* parent)
      : QWebEnginePage(profile, parent), accept_(std::move(accept)) {}

 protected:
  bool acceptNavigationRequest(const QUrl& url, NavigationType, bool is_main_frame) override {
    if (!is_main_frame) return true;
    return accept_(url.toString(QUrl::FullyEncoded));
  }
  QWebEnginePage* createWindow(WebWindowType) override { return nullptr; }

 private:
  std::function<bool(const QString&)> accept_;
};

}  // namespace
#endif

BrowserPane::BrowserPane(const std::string& leaf_id, QWebEngineProfile* profile, BrowserUrlPolicy policy,
                         QWidget* parent)
    : QWidget(parent), leaf_id_(leaf_id), policy_(policy ? std::move(policy) : default_browser_policy()) {
  setObjectName("caTerminalsBrowserPane");
  auto* layout = new QVBoxLayout(this);
  layout->setContentsMargins(0, 0, 0, 0);
  layout->setSpacing(0);

  title_bar_ = new QWidget(this);
  title_bar_->setObjectName("caTerminalsPaneTitle");
  auto* bar = new QHBoxLayout(title_bar_);
  bar->setContentsMargins(6, 3, 6, 3);
  bar->setSpacing(4);
  auto* name = new QLabel(QStringLiteral("DeepSeek GUI"), title_bar_);
  QFont f = name->font();
  f.setBold(true);
  name->setFont(f);
  bar->addWidget(name);
  url_edit_ = new QLineEdit(title_bar_);
  url_edit_->setObjectName("caTerminalsBrowserUrl");
  url_edit_->setPlaceholderText(QStringLiteral("https://…"));
  bar->addWidget(url_edit_, 1);
  auto* go = new QPushButton(QStringLiteral("Go"), title_bar_);
  auto* home = new QPushButton(QStringLiteral("Home"), title_bar_);
  max_btn_ = new QPushButton(QStringLiteral("Maximize"), title_bar_);
  close_btn_ = new QPushButton(QStringLiteral("Close"), title_bar_);
  for (QPushButton* b : {go, home, max_btn_, close_btn_}) bar->addWidget(b);
  layout->addWidget(title_bar_);

  error_ = new QLabel(this);
  error_->setObjectName("caTerminalsBrowserError");
  error_->setWordWrap(true);
  error_->hide();
  layout->addWidget(error_);

  connect(url_edit_, &QLineEdit::returnPressed, this, [this] { navigate(url_edit_->text()); });
  connect(go, &QPushButton::clicked, this, [this] { navigate(url_edit_->text()); });
  connect(home, &QPushButton::clicked, this, [this] { navigate(QString::fromUtf8(kDeepSeekGuiHome)); });
  connect(max_btn_, &QPushButton::clicked, this, &BrowserPane::maximize_clicked);
  connect(close_btn_, &QPushButton::clicked, this, &BrowserPane::close_clicked);

#ifdef CA_TERMINALS_HAS_WEBENGINE
  if (profile) {
    view_ = new QWebEngineView(this);
    view_->setObjectName("caTerminalsBrowserView");
    auto* page = new GuardedPage(profile, [this](const QString& url) { return accept_page_navigation(url); }, view_);
    view_->setPage(page);
    connect(view_, &QWebEngineView::urlChanged, this, [this](const QUrl& url) {
      const QString text = url.toString();
      if (text.isEmpty() || text == QStringLiteral("about:blank")) return;
      url_edit_->setText(text);
      url_edit_->setCursorPosition(0);  // show the scheme and host, not the tail
      emit url_changed(text);
    });
    connect(view_, &QWebEngineView::loadFinished, this, &BrowserPane::load_finished);
    layout->addWidget(view_, 1);
    return;
  }
#else
  (void)profile;
#endif
  auto* none = new QLabel(QStringLiteral("This dashboard was built without Qt WebEngine, so the browser "
                                         "pane cannot show pages."),
                          this);
  none->setObjectName("mutedLabel");
  none->setWordWrap(true);
  none->setAlignment(Qt::AlignCenter);
  layout->addWidget(none, 1);
}

BrowserPane::~BrowserPane() {
#ifdef CA_TERMINALS_HAS_WEBENGINE
  // The page must go before its profile; the screen deletes panes before the profile.
  if (view_) delete view_->page();
#endif
}

void BrowserPane::show_error(const QString& text) {
  error_->setText(text);
  error_->setVisible(!text.isEmpty());
}

bool BrowserPane::accept_page_navigation(const QString& url) {
  if (auto error = page_navigation_error(policy_, url.toStdString())) {
    show_error(QString::fromStdString(*error));
    return false;
  }
  return true;
}

QString BrowserPane::navigate(const QString& url) {
  const QString trimmed = url.trimmed();
  if (auto error = policy_.open(trimmed.toStdString())) {
    const QString text = QString::fromStdString(*error);
    show_error(text);
    return text;
  }
  show_error({});
  url_edit_->setText(trimmed);
  url_edit_->setCursorPosition(0);
#ifdef CA_TERMINALS_HAS_WEBENGINE
  if (view_) view_->setUrl(QUrl(trimmed));
#endif
  return {};
}

QString BrowserPane::current_url() const {
#ifdef CA_TERMINALS_HAS_WEBENGINE
  if (view_) return view_->url().toString();
#endif
  return url_edit_->text();
}

void BrowserPane::set_maximized(bool maximized) {
  max_btn_->setText(maximized ? QStringLiteral("Restore") : QStringLiteral("Maximize"));
}

}  // namespace rp::dashboard::ca_terminals
