#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::dataset {

std::unique_ptr<rp::dashboard::Screen> create_dataset_screen(QWidget* parent = nullptr);

}  // namespace rp::dashboard::dataset
