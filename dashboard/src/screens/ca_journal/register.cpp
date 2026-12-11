#include "register.hpp"

#include "ca_journal_screen.hpp"

namespace rp::dashboard::agents {

std::unique_ptr<rp::dashboard::Screen> create_ca_journal_screen(QWidget* parent) {
  return std::make_unique<CaJournalScreen>(parent);
}

}  // namespace rp::dashboard::agents
