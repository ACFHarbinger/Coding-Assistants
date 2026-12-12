#pragma once

// Qt 6 "Terminals" screen (id "ca-terminals", lane S4): React's Orchestrate -> Terminal Grid.
// Harness CLIs run in PTYs owned by this process (control returns what to run from
// POST /ca/harness/relaunch/embedded); layouts are saved through /ca/terminal-layouts; the
// llama.cpp form posts to /ca/llamacpp/launch; the browser pane is a QWebEngineView. Harness
// panes are registered for workspace presence through /ca/harness/sessions/embedded.

#include <QFrame>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QTreeWidget>
#include <QWidget>

#include <functional>
#include <map>
#include <memory>
#include <string>

#include "browser_policy.hpp"
#include "core/screen.h"
#include "grid_panes.hpp"
#include "pty_hub.hpp"
#include "screens/ca_overview/ca_api_transport.hpp"
#include "terminal_grid_model.hpp"

class QWebEngineProfile;

namespace rp::dashboard {
class ApiClient;
class SettingsStore;
}  // namespace rp::dashboard

namespace rp::dashboard::ca_terminals {

inline constexpr const char* kScreenId = "ca-terminals";
inline constexpr const char* kWorkspaceKey = "ca.terminals.workspace";

class CaTerminalsWidget : public QWidget {
  Q_OBJECT

 public:
  // `transport` replaces the ApiClient transport (tests hand in a fake CA control).
  explicit CaTerminalsWidget(QWidget* parent = nullptr, CaTransport* transport = nullptr);
  ~CaTerminalsWidget() override;

  void set_api(rp::dashboard::ApiClient* api);
  void set_settings(rp::dashboard::SettingsStore* settings, const std::string& default_workspace);
  // Where the browser pane keeps cookies: <data_root>/dashboard/browser-pane. Empty: a
  // private in-memory profile (tests and screenshots).
  void set_data_root(const std::string& data_root);
  // Replaces the browser pane's URL rules (default_browser_policy()). Only the browser test and
  // the screenshot program call it, to allow exactly their local file:// page.
  void set_browser_policy(BrowserUrlPolicy policy);
  // Export/import ask for a path through this (default: a file dialog). Empty: cancelled.
  void set_path_chooser(std::function<QString(bool for_export)> chooser) { choose_path_ = std::move(chooser); }
  // Delete asks through this (default: a message box).
  void set_confirm(std::function<bool(const QString&)> confirm) { confirm_ = std::move(confirm); }

  void set_workspace(const QString& workspace);
  QString workspace() const;
  void render();

  TerminalGridModel& model() { return *model_; }
  ControlPresenceRegistrar& presence() { return *presence_; }
  PtyHub& hub() { return *hub_; }
  GridCanvas* canvas() const { return canvas_; }
  QLabel* message_label() const { return message_; }
  QFrame* layouts_panel() const { return layouts_panel_; }
  QTreeWidget* layouts_tree() const { return layouts_tree_; }
  QLineEdit* layout_name_edit() const { return layout_name_; }
  QPushButton* save_layout_button() const { return save_btn_; }
  QPushButton* load_layout_button() const { return load_btn_; }
  QPushButton* delete_layout_button() const { return delete_btn_; }
  QPushButton* export_button() const { return export_btn_; }
  QPushButton* import_button() const { return import_btn_; }
  QPushButton* layouts_button() const { return layouts_btn_; }
  QFrame* llama_form() const { return llama_form_; }
  QLineEdit* llama_model_edit() const { return llama_model_; }
  QLineEdit* llama_port_edit() const { return llama_port_; }
  QPushButton* llama_start_button() const { return llama_start_; }
  QPushButton* add_button(const std::string& harness) const;
  QPushButton* reset_button() const { return reset_btn_; }

  void toggle_layouts_panel(bool open);
  void open_llama_form();

 protected:
  void changeEvent(QEvent* event) override;  // a theme change recolours the message

 private:
  void build_ui();
  QWebEngineProfile* browser_profile();

  std::unique_ptr<ca_overview_ops::ApiTransport> api_transport_;
  CaTransport* transport_ = nullptr;
  PtyHub* hub_ = nullptr;
  // Before model_: ~TerminalGridModel ends the live registrations through it.
  std::unique_ptr<ControlPresenceRegistrar> presence_;
  std::unique_ptr<TerminalGridModel> model_;
  rp::dashboard::SettingsStore* settings_ = nullptr;
  std::string data_root_;
  QWebEngineProfile* profile_ = nullptr;
  bool profile_made_ = false;
  std::function<QString(bool)> choose_path_;
  std::function<bool(const QString&)> confirm_;

  QLineEdit* workspace_edit_ = nullptr;
  std::map<std::string, QPushButton*> add_buttons_;
  QPushButton* restore_btn_ = nullptr;
  QPushButton* layouts_btn_ = nullptr;
  QPushButton* reset_btn_ = nullptr;
  QLabel* canvas_label_ = nullptr;
  QLabel* message_ = nullptr;
  QFrame* llama_form_ = nullptr;
  QLineEdit* llama_model_ = nullptr;
  QLineEdit* llama_port_ = nullptr;
  QPushButton* llama_start_ = nullptr;
  QFrame* layouts_panel_ = nullptr;
  QLineEdit* layout_name_ = nullptr;
  QPushButton* save_btn_ = nullptr;
  QPushButton* export_btn_ = nullptr;
  QPushButton* import_btn_ = nullptr;
  QTreeWidget* layouts_tree_ = nullptr;
  QPushButton* load_btn_ = nullptr;
  QPushButton* delete_btn_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;
  GridCanvas* canvas_ = nullptr;
};

class CaTerminalsScreen : public rp::dashboard::Screen {
 public:
  explicit CaTerminalsScreen(QWidget* parent);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;

  CaTerminalsWidget* terminals_widget() const { return widget_; }

 private:
  CaTerminalsWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::ca_terminals
