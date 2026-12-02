#pragma once

#include <QLabel>
#include <QListWidget>
#include <QPushButton>
#include <QTableWidget>
#include <QWidget>

#include <memory>
#include <string>

#include "hpo_model.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_HPO_HAS_SCREEN_IFACE 1
#else
#define RP_HPO_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::hpo {

class ParetoPlot : public QWidget {
 public:
  explicit ParetoPlot(QWidget* parent = nullptr);
  void set_study(const StudyDetail& study);

 protected:
  void paintEvent(QPaintEvent* event) override;

 private:
  StudyDetail study_;
};

class ImportanceBars : public QWidget {
 public:
  explicit ImportanceBars(QWidget* parent = nullptr);
  void set_study(const StudyDetail& study);

 protected:
  void paintEvent(QPaintEvent* event) override;

 private:
  StudyDetail study_;
};

class HpoWidget : public QWidget {
 public:
  explicit HpoWidget(QWidget* parent = nullptr);

  void set_api(ApiClient* api);
  void reload();

 private:
  void show_list(const std::string& json);
  void show_study(const std::string& json);
  void show_files(int index, const std::string& json);
  void show_image(const QByteArray& bytes);

  ApiClient* api_ = nullptr;
  StudyDetail study_;
  QListWidget* studies_ = nullptr;
  QLabel* summary_ = nullptr;
  QLabel* status_ = nullptr;
  ParetoPlot* pareto_ = nullptr;
  ImportanceBars* importance_ = nullptr;
  QTableWidget* trials_ = nullptr;
  QListWidget* files_ = nullptr;
  QLabel* preview_ = nullptr;
  QPushButton* refresh_ = nullptr;
  QPushButton* sheet_ = nullptr;
};

#if RP_HPO_HAS_SCREEN_IFACE
class HpoScreen : public rp::dashboard::Screen {
 public:
  explicit HpoScreen(QWidget* parent = nullptr);
  ScreenDescriptor descriptor() const override;
  QWidget* widget() override;
  void attach(const ScreenContext& ctx) override;
  void on_activated(const NavigationRequest& request) override;

 private:
  HpoWidget* widget_ = nullptr;
};
#endif

}  // namespace rp::dashboard::hpo
