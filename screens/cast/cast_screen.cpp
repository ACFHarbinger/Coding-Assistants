#include "dashboard/screens/cast/cast_screen.hpp"

#include <QCheckBox>
#include <QComboBox>
#include <QDesktopServices>
#include <QEvent>
#include <QFileInfo>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QPushButton>
#include <QShortcut>
#include <QSignalBlocker>
#include <QStackedWidget>
#include <QTabWidget>
#include <QTimer>
#include <QUrl>
#include <QVBoxLayout>

#include "dashboard/screens/cast/cast_characters_view.hpp"
#include "dashboard/screens/cast/cast_designer_view.hpp"
#include "dashboard/screens/cast/cast_health_view.hpp"
#include "dashboard/screens/cast/cast_lookalikes_view.hpp"
#include "dashboard/screens/cast/cast_model.hpp"
#include "dashboard/screens/cast/cast_overview_view.hpp"
#include "dashboard/screens/cast/cast_profile_panel.hpp"
#include "dashboard/screens/cast/cast_relations_view.hpp"
#include "dashboard/screens/cast/cast_squads_view.hpp"
#include "dashboard/screens/cast/cast_widgets.hpp"
#include "dashboard/screens/common/layout_store.hpp"
#include "dashboard/screens/common/screen_status_strip.hpp"

namespace rp::dashboard::cast {

using common::LayoutStore;

const char* tab_key(Tab tab) {
  static const char* const keys[kTabCount] = {"overview", "characters", "lookalikes",
                                              "relations", "squads",    "health",
                                              "designer"};
  return keys[static_cast<int>(tab)];
}

namespace {

std::optional<Tab> tab_from_key(const QString& key) {
  for (int i = 0; i < kTabCount; ++i) {
    if (key == QLatin1String(tab_key(static_cast<Tab>(i)))) return static_cast<Tab>(i);
  }
  return std::nullopt;
}

}  // namespace

CastWidget::CastWidget(QWidget* parent) : QWidget(parent) {
  setObjectName(QStringLiteral("cast_screen"));
  category_ = LayoutStore::load_filter_string("cast", "category", category_);
  forms_ = LayoutStore::load_filter_bool("cast", "forms", false);
  opener_ = [](const QString& path) {
    return QDesktopServices::openUrl(QUrl::fromLocalFile(path));
  };
  build_ui();
  if (const auto tab = tab_from_key(LayoutStore::load_filter_string("cast", "tab"))) {
    show_tab(*tab);
  }
}

void CastWidget::set_api(ApiClient* api) { api_ = api; }
void CastWidget::set_transport(Transport transport) { transport_ = std::move(transport); }
void CastWidget::set_opener(Opener opener) { opener_ = std::move(opener); }
void CastWidget::set_status_callback(std::function<void(const std::string&)> callback) {
  status_callback_ = std::move(callback);
}

void CastWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  layout->setContentsMargins(8, 6, 8, 6);
  layout->addWidget(build_filters());
  strip_ = new common::ScreenStatusStrip(this);
  layout->addWidget(strip_);
  connect(strip_, &common::ScreenStatusStrip::retry_clicked, this, [this]() { reload(); });

  pages_ = new QStackedWidget(this);
  tabs_ = new QTabWidget(pages_);
  overview_ = new OverviewView(tabs_);
  characters_ = new CharactersView(tabs_);
  lookalikes_ = new LookalikesView(tabs_);
  relations_ = new RelationsView(tabs_);
  squads_ = new SquadsView(tabs_);
  health_ = new HealthView(tabs_);
  designer_ = new DesignerView(tabs_);
  tabs_->addTab(overview_, QStringLiteral("Overview"));
  tabs_->addTab(characters_, QStringLiteral("Characters"));
  tabs_->addTab(lookalikes_, QStringLiteral("Look-alikes"));
  tabs_->addTab(relations_, QStringLiteral("Relations"));
  tabs_->addTab(squads_, QStringLiteral("Squads && Wings"));
  tabs_->addTab(health_, QStringLiteral("Health"));
  tabs_->addTab(designer_, QStringLiteral("Designer"));
  for (int i = 0; i < kTabCount; ++i) {
    tabs_->setTabToolTip(i, QStringLiteral("Ctrl+%1").arg(i + 1));
    auto* shortcut = new QShortcut(QKeySequence(Qt::CTRL | (Qt::Key_1 + i)), this);
    shortcut->setContext(Qt::WidgetWithChildrenShortcut);
    connect(shortcut, &QShortcut::activated, this, [this, i]() { show_tab(static_cast<Tab>(i)); });
  }
  auto* find = new QShortcut(QKeySequence(QKeySequence::Find), this);
  find->setContext(Qt::WidgetWithChildrenShortcut);
  connect(find, &QShortcut::activated, this, [this]() {
    show_tab(Tab::Characters);
    characters_->focus_filter();
  });
  pages_->addWidget(tabs_);
  pages_->addWidget(build_notice());
  layout->addWidget(pages_, 1);

  for (ViewBase* view : std::initializer_list<ViewBase*>{
           overview_, characters_, lookalikes_, relations_, squads_, health_, designer_}) {
    connect_view(view);
  }
  connect(characters_->profile(), &ProfilePanel::art_needed, this,
          [this](const QString& id, int index) { fetch_art(id, index); });
  connect(overview_, &OverviewView::sketch_requested, this,
          [this](const QString& path, const QJsonValue& value) {
            show_tab(Tab::Designer);
            designer_->set_trait(path, value);
          });
  connect_designer();
  connect(tabs_, &QTabWidget::currentChanged, this, [this]() {
    LayoutStore::save_filter_string("cast", "tab",
                                    QString::fromLatin1(tab_key(current_tab())));
    fetch_profile();
  });
}

QWidget* CastWidget::build_filters() {
  auto* bar = new QWidget(this);
  auto* row = new QHBoxLayout(bar);
  row->setContentsMargins(0, 0, 0, 0);
  category_box_ = new QComboBox(bar);
  category_box_->setObjectName(QStringLiteral("cast_category"));
  category_box_->setAccessibleName(QStringLiteral("Category filter"));
  category_box_->addItem(QStringLiteral("All categories"), QStringLiteral("all"));
  forms_box_ = new QCheckBox(QStringLiteral("Include forms"), bar);
  forms_box_->setToolTip(QStringLiteral("Count personas, states, phases and skins too"));
  forms_box_->setChecked(forms_);
  counts_label_ = muted_label(QString(), bar);
  counts_label_->setWordWrap(false);
  auto* reload_button = new QPushButton(QStringLiteral("Reload"), bar);
  row->addWidget(category_box_);
  row->addWidget(forms_box_);
  row->addWidget(counts_label_, 1);
  row->addWidget(reload_button);
  connect(category_box_, &QComboBox::currentIndexChanged, this,
          [this]() { set_category(category_box_->currentData().toString()); });
  connect(forms_box_, &QCheckBox::toggled, this,
          [this](bool on) { set_include_forms(on); });
  connect(reload_button, &QPushButton::clicked, this, [this]() { reload(); });
  return bar;
}

QWidget* CastWidget::build_notice() {
  auto* page = new QWidget(this);
  auto* layout = new QVBoxLayout(page);
  notice_title_ = heading(QString(), page);
  notice_title_->setWordWrap(true);
  notice_message_ = muted_label(QString(), page);
  notice_problems_ = new QListWidget(page);
  notice_problems_->setAccessibleName(QStringLiteral("Card problems"));
  notice_problems_->setWordWrap(true);
  auto* retry = new QPushButton(QStringLiteral("Try again"), page);
  retry->setObjectName(QStringLiteral("cast_retry"));
  connect(retry, &QPushButton::clicked, this, [this]() { reload(); });
  layout->addWidget(notice_title_);
  layout->addWidget(notice_message_);
  layout->addWidget(notice_problems_, 1);
  layout->addWidget(retry, 0, Qt::AlignLeft);
  layout->addStretch(0);
  return page;
}

void CastWidget::connect_view(ViewBase* view) {
  connect(view, &ViewBase::character_picked, this, &CastWidget::select_character);
  connect(view, &ViewBase::character_opened, this, &CastWidget::open_character);
}

void CastWidget::connect_designer() {
  connect(designer_, &DesignerView::whatif_requested, this,
          [this](const QJsonObject& traits) { request_whatif(traits); });
  connect(designer_, &DesignerView::suggest_requested, this,
          [this](const QJsonObject& fixed, int count, int seed) {
            request_suggestions(fixed, count, seed);
          });
  connect(designer_, &DesignerView::stub_requested, this,
          [this](const QJsonObject& traits, const QString& category, const QString& source) {
            request_stub(traits, category, source);
          });
  connect(designer_, &DesignerView::html_requested, this, [this]() { open_html_explorer(); });
}

Tab CastWidget::current_tab() const { return static_cast<Tab>(tabs_->currentIndex()); }

void CastWidget::show_tab(Tab tab) { tabs_->setCurrentIndex(static_cast<int>(tab)); }

void CastWidget::set_category(const QString& category) {
  const QString wanted = category.isEmpty() ? QStringLiteral("all") : category;
  if (wanted == category_) return;
  category_ = wanted;
  LayoutStore::save_filter_string("cast", "category", category_);
  {
    const QSignalBlocker block(category_box_);
    category_box_->setCurrentIndex(category_box_->findData(category_));
  }
  designer_->set_filter_category(category_);
  if (health_data_) health_->set_data(*health_data_, category_);
  if (meta_) {
    fetch_view();
    if (!designer_->traits().isEmpty()) designer_->flush_whatif();
  }
}

void CastWidget::set_include_forms(bool include) {
  if (include == forms_) return;
  forms_ = include;
  LayoutStore::save_filter_bool("cast", "forms", forms_);
  {
    const QSignalBlocker block(forms_box_);
    forms_box_->setChecked(forms_);
  }
  if (meta_) {
    fetch_view();
    if (!designer_->traits().isEmpty()) designer_->flush_whatif();
  }
}

void CastWidget::apply_meta(Meta meta) {
  meta_ = std::move(meta);
  if (category_ != QStringLiteral("all") && !meta_->categories.contains(category_)) {
    category_ = QStringLiteral("all");
  }
  {
    const QSignalBlocker block(category_box_);
    category_box_->clear();
    category_box_->addItem(QStringLiteral("All categories"), QStringLiteral("all"));
    for (const QString& name : meta_->categories) category_box_->addItem(name, name);
    category_box_->setCurrentIndex(category_box_->findData(category_));
  }
  counts_label_->setText(
      QStringLiteral("%1 card(s), %2 form(s)").arg(meta_->cards).arg(meta_->forms));
  designer_->set_meta(*meta_);
  designer_->set_filter_category(category_);
}

void CastWidget::apply_view(View view) {
  view_ = std::move(view);
  overview_->set_data(*meta_, *view_);
  characters_->set_data(*view_);
  lookalikes_->set_data(*meta_, *view_);
  relations_->set_data(*meta_, *view_);
  apply_selection();
  if (view_->n == 0) {
    strip_->set_empty(meta_->cards == 0 ? QStringLiteral("No character cards yet")
                                        : QStringLiteral("No characters in this view"),
                      meta_->cards == 0
                          ? QStringLiteral("Add cards under docs/design/characters, then reload.")
                          : QStringLiteral("Change the category or include forms."));
  } else {
    strip_->clear();
  }
}

void CastWidget::show_notice(const Reply& reply) {
  failure_ = reply.failure;
  if (reply.failure == Failure::Unreachable) {
    // The shared strip explains an unreachable server and clears once it answers.
    strip_->set_error(reply.title);
  } else {
    strip_->clear();
  }
  notice_title_->setText(reply.title);
  notice_message_->setText(reply.message);
  notice_problems_->clear();
  notice_problems_->addItems(reply.problems);
  notice_problems_->setVisible(!reply.problems.isEmpty());
  pages_->setCurrentIndex(1);
  failure_announced_ = status_callback_ != nullptr;
  if (status_callback_) status_callback_("Cast: " + reply.title.toStdString());
}

// Item brushes and fonts hold the colours they were filled with, unlike painted widgets.
// The shell sets the theme id before the style sheet; refill once the restyle is done.
void CastWidget::changeEvent(QEvent* event) {
  QWidget::changeEvent(event);
  if (event->type() != QEvent::StyleChange) return;
  QTimer::singleShot(0, this, [this]() {
    if (health_data_) health_->set_data(*health_data_, category_);
    apply_selection();
  });
}

QString CastWidget::notice_title() const {
  return failure_ == Failure::None ? QString() : notice_title_->text();
}

QStringList CastWidget::notice_problems() const {
  QStringList out;
  for (int i = 0; i < notice_problems_->count(); ++i) out << notice_problems_->item(i)->text();
  return failure_ == Failure::None ? QStringList() : out;
}

bool CastWidget::known_character(const QString& id) const {
  if (!meta_) return false;
  const QString base = base_id_of(id);
  for (const CharacterRef& c : meta_->characters) {
    if (c.id == base) return true;
  }
  return false;
}

void CastWidget::select_character(const QString& id) {
  pending_character_.clear();  // a pick replaces a link that is still waiting
  if (id == selected_) return;
  selected_ = id;
  apply_selection();
  fetch_profile();
}

void CastWidget::open_character(const QString& id) {
  select_character(id);
  show_tab(Tab::Characters);
  fetch_profile();
}

void CastWidget::apply_selection() {
  overview_->set_selected(selected_);
  characters_->set_selected(selected_);
  lookalikes_->set_selected(selected_);
  relations_->set_selected(selected_);
  squads_->set_selected(selected_);
  health_->set_selected(selected_);
  designer_->set_selected(selected_);
}

void CastWidget::apply_navigation(const NavigationRequest& request) {
  const auto param = [&request](const char* key) {
    const auto it = request.params.find(key);
    return it == request.params.end() ? QString() : QString::fromStdString(it->second);
  };
  if (const auto tab = tab_from_key(param("tab"))) show_tab(*tab);
  const QString who = param("who");
  if (!who.isEmpty()) {
    pending_character_ = who;
    show_tab(Tab::Characters);
    resolve_pending_character();
  }
}

// Opens the character a link asked for once the cast is known, widening the filter so
// that the list shows them.
void CastWidget::resolve_pending_character() {
  if (pending_character_.isEmpty() || !meta_) return;
  const QString id = pending_character_;
  if (!known_character(id)) {  // stays pending: the next reload may bring the card
    selected_.clear();
    profile_requested_.clear();
    ++profile_generation_;
    apply_selection();
    characters_->profile()->show_message(
        QStringLiteral("No character card with id \"%1\"").arg(id),
        QStringLiteral("The Atlas may know someone who has no card yet."));
    return;
  }
  for (const CharacterRef& c : meta_->characters) {
    if (c.id == base_id_of(id) && category_ != QStringLiteral("all") && c.category != category_) {
      set_category(QStringLiteral("all"));
    }
  }
  if (id != base_id_of(id)) set_include_forms(true);
  pending_character_.clear();
  open_character(id);
}

void CastWidget::open_html_explorer() {
  designer_->show_status(QStringLiteral("Writing the HTML explorer..."));
  const QJsonObject body;
  request("POST", QStringLiteral("/cast/html"), &body, [this](const Reply& reply) {
    const QString path = reply.data.value(QStringLiteral("path")).toString();
    // The shell's footer is one unwrapped line that widens the window when it is long,
    // so it gets the file name; the Designer's wrapped line has the whole text.
    QString outcome;
    QString footer;
    if (!reply.ok()) {
      outcome = reply.title + QStringLiteral(": ") + reply.message;
      footer = reply.title;
    } else if (!path.endsWith(QStringLiteral(".html")) || !QFileInfo(path).isAbsolute()) {
      outcome = footer = QStringLiteral("The server did not return an HTML file path.");
    } else {
      const QString text = opener_ && opener_(path)
                               ? QStringLiteral("Opened %1")
                               : QStringLiteral("Wrote %1, but could not open it.");
      outcome = text.arg(path);
      footer = text.arg(QFileInfo(path).fileName());
    }
    designer_->show_status(outcome);
    if (status_callback_) status_callback_("Cast: " + footer.toStdString());
  });
}

void CastWidget::reset_layout() {
  set_category(QStringLiteral("all"));
  set_include_forms(false);
  show_tab(Tab::Overview);
  characters_->filter()->clear();
  characters_->reset_layout();
  lookalikes_->reset_layout();
  relations_->reset_layout();
  squads_->reset_layout();
  designer_->reset_layout();
}

}  // namespace rp::dashboard::cast
