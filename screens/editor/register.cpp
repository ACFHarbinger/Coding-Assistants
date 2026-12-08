#include "register.hpp"

#include "editor_screen.hpp"

namespace rp::dashboard::editor {

std::unique_ptr<rp::dashboard::Screen> create_editor_screen(QWidget* parent) {
  return std::make_unique<EditorScreen>(parent);
}

}  // namespace rp::dashboard::editor
