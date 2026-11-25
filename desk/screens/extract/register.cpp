#include "extract_screen.hpp"

namespace rp::desk::extract {

#if RP_EXTRACT_HAS_CORE_SCREEN
std::unique_ptr<rp::desk::Screen> create_extract_screen(QWidget* parent) {
    return std::make_unique<ExtractScreen>(parent);
}
#endif

}  // namespace rp::desk::extract
