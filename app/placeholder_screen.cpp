#include "dashboard/app/placeholder_screen.hpp"

#include <QFont>
#include <QStringList>
#include <QVBoxLayout>

#include <utility>

namespace rp::dashboard {

PlaceholderScreen::PlaceholderScreen(ScreenDescriptor desc, QWidget* parent)
    : desc_(std::move(desc)), root_(new QWidget(parent)) {
  auto* layout = new QVBoxLayout(root_.data());
  layout->setContentsMargins(24, 24, 24, 24);
  layout->setSpacing(10);

  auto* title = new QLabel(QString::fromStdString(desc_.label), root_.data());
  QFont f = title->font();
  f.setPointSize(f.pointSize() + 6);
  f.setBold(true);
  title->setFont(f);

  auto* summary = new QLabel(QString::fromStdString(desc_.summary), root_.data());
  summary->setWordWrap(true);

  auto* note = new QLabel(
      QString("Native Qt screen `%1` is awaiting its feature lane implementation.")
          .arg(QString::fromStdString(desc_.id)),
      root_.data());
  note->setWordWrap(true);

  params_label_ = new QLabel("", root_.data());
  params_label_->setWordWrap(true);
  params_label_->setVisible(false);

  layout->addWidget(title);
  layout->addWidget(summary);
  layout->addWidget(note);
  layout->addWidget(params_label_);
  layout->addStretch(1);
}

PlaceholderScreen::~PlaceholderScreen() {
  delete root_.data();
}

void PlaceholderScreen::on_activated(const NavigationRequest& request) {
  if (request.params.empty()) {
    params_label_->clear();
    params_label_->setVisible(false);
    return;
  }
  QStringList parts;
  for (const auto& [k, v] : request.params) {
    parts.push_back(QString("%1=%2")
                        .arg(QString::fromStdString(k), QString::fromStdString(v)));
  }
  params_label_->setText("Navigation params: " + parts.join(", "));
  params_label_->setVisible(true);
}

}  // namespace rp::dashboard
