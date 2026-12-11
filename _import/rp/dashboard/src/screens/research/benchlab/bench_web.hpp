#pragma once

// Bench Lab web panel host (steps 4–5). With Qt WebEngine (RP_BENCH_HAS_WEBENGINE) it is a
// QWebEngineView on an off-the-record profile that loads <control>/benchlab/<page> and adds
// the dashboard's Authorization header to requests for that origin only. Without WebEngine
// it shows the page URL and a plain explanation instead.

#include <QString>
#include <QWidget>

#include <functional>

class QLabel;

namespace rp::dashboard::research::bench {

class WebPanel : public QWidget {
  Q_OBJECT

 public:
  explicit WebPanel(const QString& page, QWidget* parent = nullptr);
  ~WebPanel() override;

  static bool has_engine();

  void set_endpoint(const QString& base_url, const QString& auth_header);
  void load();             // (re)load the page
  void ensure_loaded();    // load once, on first show
  QString page_url() const;
  bool loaded() const { return loaded_; }

  // Runs `script` in the page; `done` gets the result as a JSON/text string ("" without engine).
  void run_js(const QString& script, std::function<void(const QString&)> done);
  QWidget* view() const { return view_; }
  QStringList console_errors() const;

 signals:
  void load_finished(bool ok);

 protected:
  void showEvent(QShowEvent* event) override;

 private:
  void ensure_engine();  // QWebEngineView starts Chromium; wait until the tab is shown
  QString page_;
  QString base_url_ = QStringLiteral("http://127.0.0.1:8877");
  QString auth_header_;
  QWidget* view_ = nullptr;
  QLabel* fallback_ = nullptr;
  bool loaded_ = false;
  bool requested_ = false;
  struct Engine;
  Engine* engine_ = nullptr;
};

}  // namespace rp::dashboard::research::bench
