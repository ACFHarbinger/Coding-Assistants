#include "register.hpp"
#include "dataset_screen.hpp"

namespace rp::dashboard::dataset {

std::unique_ptr<rp::dashboard::Screen> create_dataset_screen(QWidget* parent) {
    return std::make_unique<DatasetScreen>(parent);
}

}  // namespace rp::dashboard::dataset
