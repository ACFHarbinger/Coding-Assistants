#include "register.hpp"
#include "dataset_screen.hpp"

namespace rp::dashboard::dataset {

#if RP_DATASET_HAS_CORE_SCREEN
std::unique_ptr<rp::dashboard::Screen> create_dataset_screen(QWidget* parent) {
    return std::make_unique<DatasetScreen>(parent);
}
#else
std::unique_ptr<rp::dashboard::Screen> create_dataset_screen(QWidget*) {
    return nullptr;
}
#endif

}  // namespace rp::dashboard::dataset
