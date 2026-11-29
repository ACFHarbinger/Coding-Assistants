#pragma once

// Shared test/demo helper (#304): redirect LayoutStore to a throwaway temp
// INI for the lifetime of a test or demo main, so constructing a screen never
// reads or writes the overseer's real settings
// ($ROGUE_PLAY_DATA/dashboard/layout.ini or ~/.config/RoguePlay/*.ini).
//
// Usage: put `rp::dashboard::test::IsolatedSettings isolated_settings;` as the
// first statement of any test/demo main that constructs a QApplication/screen.
// `tools/helper/settings_guard.py --scan` (wired into `just ci guards`) fails
// if such a main is missing this helper (or an explicit set_backing_file call).

#include <QDir>
#include <QTemporaryFile>
#include <QtGlobal>

#include "dashboard/screens/common/layout_store.hpp"

namespace rp::dashboard::test {

// RAII: points LayoutStore at a fresh temp file on construction and restores
// the previous backing file on destruction (the temp file is auto-removed).
class IsolatedSettings {
 public:
  IsolatedSettings()
      : previous_(rp::dashboard::common::LayoutStore::backing_file()) {
    temp_.setFileTemplate(QDir::tempPath() +
                          QStringLiteral("/rp_dashboard_test_XXXXXX.ini"));
    temp_.setAutoRemove(true);
    if (!temp_.open()) {
      // Never fall back to the real user settings from a test/demo.
      qFatal("IsolatedSettings: cannot create temp INI in %s",
             qPrintable(QDir::tempPath()));
    }
    rp::dashboard::common::LayoutStore::set_backing_file(temp_.fileName());
  }
  ~IsolatedSettings() {
    rp::dashboard::common::LayoutStore::set_backing_file(previous_);
  }

  IsolatedSettings(const IsolatedSettings&) = delete;
  IsolatedSettings& operator=(const IsolatedSettings&) = delete;

 private:
  QString previous_;
  QTemporaryFile temp_;
};

}  // namespace rp::dashboard::test
