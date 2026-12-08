#include "dashboard/screens/cast/register.hpp"

#include "dashboard/screens/cast/cast_designer_view.hpp"
#include "dashboard/screens/cast/cast_screen.hpp"

namespace rp::dashboard::cast {

std::unique_ptr<rp::dashboard::Screen> create_cast_screen(QWidget* parent) {
  return std::make_unique<CastScreen>(parent);
}

CastScreen::CastScreen(QWidget* parent) : widget_(new CastWidget(parent)) {}

rp::dashboard::ScreenDescriptor CastScreen::descriptor() const {
  return {"cast", "Cast", "Command & Telemetry",
          "Character statistics"};
}

void CastScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  widget_->set_api(ctx.api);
  widget_->set_status_callback(ctx.set_status);
}

void CastScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  widget_->apply_navigation(request);
  widget_->reload();
}

std::vector<rp::dashboard::ScreenCommand> CastScreen::commands() {
  std::vector<rp::dashboard::ScreenCommand> out;
  const char* const views[kTabCount] = {"Overview", "Characters",     "Look-alikes", "Relations",
                                        "Squads & Wings", "Health", "Designer"};
  for (int i = 0; i < kTabCount; ++i) {
    const Tab tab = static_cast<Tab>(i);
    out.push_back({std::string("cast.view.") + tab_key(tab),
                   std::string("Cast: show ") + views[i], "Cast", "Ctrl+" + std::to_string(i + 1),
                   "cast character statistics view", [this, tab]() { widget_->show_tab(tab); }});
  }
  out.push_back({"cast.reload", "Cast: reload the cards", "Cast", "F5", "cast reload refresh",
                 [this]() { widget_->reload(); }});
  out.push_back({"cast.forms", "Cast: toggle forms", "Cast", "",
                 "cast include forms personas skins phases",
                 [this]() { widget_->set_include_forms(!widget_->include_forms()); }});
  out.push_back({"cast.suggest", "Cast: suggest new characters", "Cast", "",
                 "cast designer concept suggest", [this]() {
                   widget_->show_tab(Tab::Designer);
                   widget_->designer()->request_suggestions();
                 }});
  out.push_back({"cast.copy_stub", "Cast: copy a card stub of the picked traits", "Cast", "",
                 "cast designer card stub clipboard", [this]() {
                   widget_->show_tab(Tab::Designer);
                   widget_->designer()->copy_stub();
                 }});
  out.push_back({"cast.html", "Cast: open the HTML explorer", "Cast", "",
                 "cast html explorer report browser",
                 [this]() { widget_->open_html_explorer(); }});
  return out;
}

std::vector<rp::dashboard::ShortcutHint> CastScreen::shortcuts() const {
  return {
      {"Ctrl+1 ... Ctrl+7", "Switch view, Overview to Designer", "Cast"},
      {"Ctrl+F", "Filter the character list", "Cast"},
      {"Arrows", "Move between the marks of the focused chart", "Charts"},
      {"Space", "Highlight that character everywhere", "Charts"},
      {"Enter", "Open that character's profile", "Charts"},
  };
}

void CastScreen::on_layout_reset() { widget_->reset_layout(); }

}  // namespace rp::dashboard::cast
