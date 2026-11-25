#pragma once

#include <memory>

class QWidget;

namespace rp::desk {
class Screen;
}

namespace rp::desk::dataset {

std::unique_ptr<rp::desk::Screen> create_dataset_screen(QWidget* parent = nullptr);

}  // namespace rp::desk::dataset
