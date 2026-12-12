#pragma once

// The grid's browser pane (src-tauri/src/browser_pane.rs: open, place, navigate, close), as a
// QWebEngineView inside the screen instead of a Tauri child webview. Placing is the grid's
// geometry; closing is deleting the pane. Every main-frame navigation goes through the URL
// policy (browser_policy.hpp), typed or followed, and new windows are denied. Without Qt
// WebEngine the pane says so and opens nothing.

#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QString>
#include <QWidget>

#include <functional>
#include <string>

#include "browser_policy.hpp"

class QWebEngineProfile;
class QWebEngineView;

namespace rp::dashboard::ca_terminals {

class BrowserPane : public QWidget {
  Q_OBJECT

 public:
  // `profile` may be null (no WebEngine, or tests that never load a page).
  BrowserPane(const std::string& leaf_id, QWebEngineProfile* profile, BrowserUrlPolicy policy,
              QWidget* parent = nullptr);
  ~BrowserPane() override;

  const std::string& leaf_id() const { return leaf_id_; }

  // browser_pane_navigate: the policy's refusal text, or empty when the page is loading.
  QString navigate(const QString& url);
  // The page guard (on_navigation): whether a navigation the page started may proceed; a
  // refusal is shown in the pane. Followed URLs have no length cap, unlike typed ones.
  bool accept_page_navigation(const QString& url);
  QString current_url() const;
  QString error_text() const { return error_->text(); }
  QLineEdit* url_edit() const { return url_edit_; }
  QWebEngineView* view() const { return view_; }
  QWidget* title_bar() const { return title_bar_; }
  QPushButton* maximize_button() const { return max_btn_; }
  QPushButton* close_button() const { return close_btn_; }
  bool has_engine() const { return view_ != nullptr; }

  void set_maximized(bool maximized);

 signals:
  void url_changed(const QString& url);  // after an allowed navigation
  void load_finished(bool ok);
  void maximize_clicked();
  void close_clicked();

 private:
  void show_error(const QString& text);

  std::string leaf_id_;
  BrowserUrlPolicy policy_;
  QWidget* title_bar_ = nullptr;
  QLineEdit* url_edit_ = nullptr;
  QLabel* error_ = nullptr;
  QPushButton* max_btn_ = nullptr;
  QPushButton* close_btn_ = nullptr;
  QWebEngineView* view_ = nullptr;
};

}  // namespace rp::dashboard::ca_terminals
