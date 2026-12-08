#pragma once

// The Cast screen: character statistics from the control server's /cast routes.
// All requests go through ApiClient (or the transport a test puts in its place).

#include <QByteArray>
#include <QHash>
#include <QJsonObject>
#include <QString>
#include <QWidget>

#include <functional>
#include <optional>

#include "dashboard/core/api/api_client.hpp"
#include "dashboard/core/screen.h"
#include "dashboard/screens/cast/cast_reply.hpp"
#include "dashboard/screens/cast/cast_types.hpp"

class QCheckBox;
class QComboBox;
class QLabel;
class QListWidget;
class QStackedWidget;
class QTabWidget;

namespace rp::dashboard::common {
class ScreenStatusStrip;
}

namespace rp::dashboard::cast {

class CharactersView;
class DesignerView;
class HealthView;
class LookalikesView;
class OverviewView;
class RelationsView;
class SquadsView;
class ViewBase;

enum class Tab { Overview, Characters, Lookalikes, Relations, Squads, Health, Designer };
inline constexpr int kTabCount = 7;
const char* tab_key(Tab tab);  // stable name for deep links and settings

class CastWidget : public QWidget {
  Q_OBJECT

 public:
  using Transport = std::function<void(const ApiRequest&, ApiCallback)>;
  using Opener = std::function<bool(const QString& path)>;

  explicit CastWidget(QWidget* parent = nullptr);

  void set_api(ApiClient* api);
  void set_transport(Transport transport);  // tests answer requests themselves
  void set_opener(Opener opener);           // opens the HTML explorer
  void set_status_callback(std::function<void(const std::string&)> callback);

  void reload();
  void apply_navigation(const NavigationRequest& request);
  void reset_layout();

  void set_category(const QString& category);  // "all" or a category name
  QString category() const { return category_; }
  void set_include_forms(bool include);
  bool include_forms() const { return forms_; }
  void show_tab(Tab tab);
  Tab current_tab() const;

  void select_character(const QString& id);  // highlight everywhere
  void open_character(const QString& id);    // and show the profile
  QString selected_id() const { return selected_; }

  void open_html_explorer();

  const Meta* meta() const { return meta_ ? &*meta_ : nullptr; }
  const View* view() const { return view_ ? &*view_ : nullptr; }
  // The failure that replaces the views, if any.
  Failure failure() const { return failure_; }
  QString notice_title() const;
  QStringList notice_problems() const;
  common::ScreenStatusStrip* status_strip() const { return strip_; }

  OverviewView* overview() const { return overview_; }
  CharactersView* characters() const { return characters_; }
  LookalikesView* lookalikes() const { return lookalikes_; }
  RelationsView* relations() const { return relations_; }
  SquadsView* squads() const { return squads_; }
  HealthView* health() const { return health_; }
  DesignerView* designer() const { return designer_; }

 protected:
  void changeEvent(QEvent* event) override;

 private:
  void build_ui();
  QWidget* build_filters();
  QWidget* build_notice();
  void connect_view(ViewBase* view);
  void connect_designer();
  void show_notice(const Reply& reply);
  void apply_meta(Meta meta);
  void apply_view(View view);
  void apply_selection();
  void resolve_pending_character();
  bool known_character(const QString& id) const;

  void request(const QByteArray& verb, const QString& path, const QJsonObject* body,
               std::function<void(const Reply&)> done);
  void send(const ApiRequest& request, ApiCallback callback);
  void fetch_view();
  void fetch_health();
  void fetch_composition();
  void fetch_profile();
  void fetch_art(const QString& id, int index);
  void request_whatif(const QJsonObject& traits);
  void request_suggestions(const QJsonObject& fixed, int count, int seed);
  void request_stub(const QJsonObject& traits, const QString& category, const QString& source);

  ApiClient* api_ = nullptr;
  Transport transport_;
  Opener opener_;
  std::function<void(const std::string&)> status_callback_;

  QString category_ = QStringLiteral("all");
  bool forms_ = false;
  QString selected_;
  QString pending_character_;  // from a deep link, until the cast is known
  QString profile_requested_;  // id whose profile is loaded or on its way
  Failure failure_ = Failure::None;
  bool failure_announced_ = false;  // the footer still shows it

  std::optional<Meta> meta_;
  std::optional<View> view_;
  std::optional<Health> health_data_;
  QHash<QString, QByteArray> art_cache_;

  quint64 load_generation_ = 0;
  quint64 view_generation_ = 0;
  quint64 profile_generation_ = 0;
  quint64 whatif_generation_ = 0;
  quint64 suggest_generation_ = 0;
  quint64 stub_generation_ = 0;

  QComboBox* category_box_ = nullptr;
  QCheckBox* forms_box_ = nullptr;
  QLabel* counts_label_ = nullptr;
  common::ScreenStatusStrip* strip_ = nullptr;
  QStackedWidget* pages_ = nullptr;
  QTabWidget* tabs_ = nullptr;
  QLabel* notice_title_ = nullptr;
  QLabel* notice_message_ = nullptr;
  QListWidget* notice_problems_ = nullptr;

  OverviewView* overview_ = nullptr;
  CharactersView* characters_ = nullptr;
  LookalikesView* lookalikes_ = nullptr;
  RelationsView* relations_ = nullptr;
  SquadsView* squads_ = nullptr;
  HealthView* health_ = nullptr;
  DesignerView* designer_ = nullptr;
};

class CastScreen : public rp::dashboard::Screen {
 public:
  explicit CastScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  CastWidget* cast_widget() const { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;
  std::vector<rp::dashboard::ShortcutHint> shortcuts() const override;
  void on_layout_reset() override;

 private:
  CastWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::cast
