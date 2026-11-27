#include "register.hpp"

#include "editor_screen.hpp"

namespace rp::desk::editor {

std::unique_ptr<rp::desk::Screen> create_editor_screen(QWidget* parent) {
  return std::make_unique<EditorScreen>(parent);
}

rp::desk::ScreenFactory editor_screen_factory() {
  return [](QWidget* parent) { return create_editor_screen(parent); };
}

}  // namespace rp::desk::editor
