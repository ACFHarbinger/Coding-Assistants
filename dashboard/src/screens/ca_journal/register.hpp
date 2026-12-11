#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::agents {

// Creates the Journal screen ("ca-journal", lane S1).
std::unique_ptr<rp::dashboard::Screen> create_ca_journal_screen(QWidget* parent);

}  // namespace rp::dashboard::agents
