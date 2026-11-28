#pragma once

#include <QLabel>
#include <QPointer>
#include <QWidget>

#include "dashboard/core/screen.h"

namespace rp::dashboard {

// Honest placeholder widget for screens whose native Qt implementation lands
// in a sibling lane (#217 Extract player, #218 Extract side + Stitch, #219 Review).
class PlaceholderScreen final : public Screen {
 public:
  explicit PlaceholderScreen(ScreenDescriptor desc, QWidget* parent = nullptr);
  ~PlaceholderScreen() override;

  ScreenDescriptor descriptor() const override { return desc_; }
  QWidget* widget() override { return root_.data(); }
  void on_activated(const NavigationRequest& request) override;

 private:
  ScreenDescriptor desc_;
  QPointer<QWidget> root_;
  QLabel* params_label_ = nullptr;
};

}  // namespace rp::dashboard
