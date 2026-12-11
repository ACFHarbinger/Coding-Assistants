// ca-settings Agents & harnesses tab (AgentsTab.tsx): team profiles (/ca/agents), permission
// roles (/ca/roles), provider profiles and the per-harness model, effort, profile and runtime
// toggles (/ca/settings/harnesses, /ca/settings/harness-models). Avatars and the V-Tuber
// controls of TeamProfilesSection.tsx are not here.

#include <QFrame>
#include <QGridLayout>
#include <QSignalBlocker>

#include <algorithm>
#include <set>
#include <tuple>

#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_settings/ca_settings_tabs.hpp"
#include "screens/ca_settings/ca_settings_widgets.hpp"

namespace rp::dashboard::ca_settings {

using ca_overview_ops::cell;
using ca_overview_ops::fit_columns;
using ca_overview_ops::make_table;
using ca_overview_ops::set_label_tone;

namespace {

QLabel* bold(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  QFont f = label->font();
  f.setBold(true);
  label->setFont(f);
  return label;
}

// The harnesses the "Add harness" box offers: the catalog ids and the React provider ids.
std::vector<std::string> known_harnesses(const std::map<std::string, HarnessCatalog>& catalogs) {
  std::set<std::string> ids = {"claude", "chat", "gemini", "grok", "opencode", "deepseek", "vibe",
                               "qwen", "kimi", "cursor", "muse"};
  for (const auto& [id, catalog] : catalogs) {
    (void)catalog;
    ids.insert(id);
  }
  return {ids.begin(), ids.end()};
}

}  // namespace

AgentsTab::AgentsTab(CaTransport* transport, QWidget* parent) : SettingsTabBase(transport, parent) {
  QWidget* pw = page_widget();

  // ---- Team profiles ------------------------------------------------------------------------
  QVBoxLayout* team = nullptr;
  page()->addWidget(make_card(pw, QStringLiteral("Team and identity profiles"), &team));
  team->addWidget(muted_label(pw, QStringLiteral(
      "Display names and team roles for human developers and AI coding agents. Any identity can be renamed.")));
  agents_table_ = make_table(pw, {QStringLiteral("Agent"), QStringLiteral("Display name"),
                                  QStringLiteral("Team role"), QStringLiteral("Enrolled")},
                             "caSettingsAgents");
  connect(agents_table_, &QTableWidget::itemSelectionChanged, this, [this] {
    const std::string id = selected_agent();
    for (const auto& a : agents_) {
      if (a.id != id) continue;
      name_edit_->setText(qs(a.display_name));
      team_role_box_->setEditText(qs(a.role));
    }
    load_agent_roles();
  });
  team->addWidget(agents_table_);
  auto* rename_row = new QHBoxLayout();
  rename_row->addWidget(new QLabel(QStringLiteral("Display name:"), pw));
  name_edit_ = new QLineEdit(pw);
  name_edit_->setObjectName("caSettingsDisplayName");
  name_edit_->setMaxLength(64);
  connect(name_edit_, &QLineEdit::returnPressed, this, [this] { rename_selected(); });
  rename_row->addWidget(name_edit_, 1);
  auto* rename_btn = new QPushButton(QStringLiteral("Rename"), pw);
  connect(rename_btn, &QPushButton::clicked, this, [this] { rename_selected(); });
  rename_row->addWidget(rename_btn);
  rename_row->addSpacing(16);
  rename_row->addWidget(new QLabel(QStringLiteral("Team role:"), pw));
  team_role_box_ = new QComboBox(pw);
  team_role_box_->setObjectName("caSettingsTeamRole");
  team_role_box_->setEditable(true);
  team_role_box_->setMinimumContentsLength(14);
  for (const auto& preset : team_role_presets()) team_role_box_->addItem(qs(preset.label), qs(preset.id));
  rename_row->addWidget(team_role_box_);
  auto* role_btn = new QPushButton(QStringLiteral("Save role"), pw);
  connect(role_btn, &QPushButton::clicked, this, [this] { save_team_role(); });
  rename_row->addWidget(role_btn);
  auto* clear_role_btn = new QPushButton(QStringLiteral("Clear role"), pw);
  connect(clear_role_btn, &QPushButton::clicked, this, [this] {
    team_role_box_->setEditText(QString());
    save_team_role();
  });
  rename_row->addWidget(clear_role_btn);
  team->addLayout(rename_row);

  // ---- Permission roles ---------------------------------------------------------------------
  QVBoxLayout* roles = nullptr;
  page()->addWidget(make_card(pw, QStringLiteral("Permission roles"), &roles));
  roles->addWidget(muted_label(pw, QStringLiteral(
      "What an agent may do without a human gate. Assign a role to the agent selected above.")));
  roles_table_ = make_table(pw, {QStringLiteral("Role"), QStringLiteral("Id"), QStringLiteral("Built-in"),
                                 QStringLiteral("May"), QStringLiteral("Limits"),
                                 QStringLiteral("Responsibilities")},
                            "caSettingsRoles");
  roles->addWidget(roles_table_);
  auto* assign_row = new QHBoxLayout();
  assign_row->addWidget(new QLabel(QStringLiteral("Role:"), pw));
  role_box_ = new QComboBox(pw);
  role_box_->setObjectName("caSettingsRoleBox");
  role_box_->setMinimumContentsLength(18);
  assign_row->addWidget(role_box_);
  auto* assign_btn = new QPushButton(QStringLiteral("Assign to agent"), pw);
  connect(assign_btn, &QPushButton::clicked, this, [this] { assign_selected_role(true); });
  assign_row->addWidget(assign_btn);
  auto* unassign_btn = new QPushButton(QStringLiteral("Unassign"), pw);
  connect(unassign_btn, &QPushButton::clicked, this, [this] { assign_selected_role(false); });
  assign_row->addWidget(unassign_btn);
  agent_roles_label_ = muted_label(pw, QString());
  agent_roles_label_->setObjectName("caSettingsAgentRoles");
  assign_row->addWidget(agent_roles_label_, 1);
  roles->addLayout(assign_row);

  // ---- Provider profiles --------------------------------------------------------------------
  QVBoxLayout* prof = nullptr;
  page()->addWidget(make_card(pw, QStringLiteral("Provider profiles"), &prof));
  prof->addWidget(muted_label(pw, QStringLiteral(
      "Global credential bindings and endpoint overrides. A profile names where its secret lives; "
      "it never holds the secret.")));
  profiles_table_ = make_table(pw, {QStringLiteral("Profile"), QStringLiteral("Provider"), QStringLiteral("Model"),
                                    QStringLiteral("Base URL"), QStringLiteral("Secret")},
                               "caSettingsProfiles");
  prof->addWidget(profiles_table_);
  auto* manage = new QHBoxLayout();
  manage->addWidget(new QLabel(QStringLiteral("Rename selected to:"), pw));
  profile_rename_ = new QLineEdit(pw);
  profile_rename_->setObjectName("caSettingsProfileRename");
  manage->addWidget(profile_rename_, 1);
  auto* rename_profile_btn = new QPushButton(QStringLiteral("Rename"), pw);
  connect(rename_profile_btn, &QPushButton::clicked, this, [this] { rename_profile(); });
  manage->addWidget(rename_profile_btn);
  auto* delete_btn = new QPushButton(QStringLiteral("Delete selected"), pw);
  connect(delete_btn, &QPushButton::clicked, this, [this] { delete_selected_profile(); });
  manage->addWidget(delete_btn);
  prof->addLayout(manage);

  prof->addWidget(bold(pw, QStringLiteral("New provider profile")));
  auto* form = new QGridLayout();
  profile_name_ = new QLineEdit(pw);
  profile_name_->setObjectName("caSettingsProfileName");
  profile_name_->setPlaceholderText(QStringLiteral("Profile name (e.g. personal, work)"));
  profile_provider_ = new QComboBox(pw);
  profile_provider_->setObjectName("caSettingsProfileProvider");
  for (const auto& option : provider_options()) profile_provider_->addItem(qs(option.label), qs(option.id));
  profile_model_ = new QLineEdit(pw);
  profile_model_->setObjectName("caSettingsProfileModel");
  profile_model_->setPlaceholderText(QStringLiteral("Model id (optional)"));
  profile_base_url_ = new QLineEdit(pw);
  profile_base_url_->setPlaceholderText(QStringLiteral("Base URL (optional, defaults to the official endpoint)"));
  profile_secret_kind_ = new QComboBox(pw);
  profile_secret_kind_->setObjectName("caSettingsProfileSecretKind");
  profile_secret_kind_->addItem(QStringLiteral("Environment variable ($NAME)"), QStringLiteral("env_var"));
  profile_secret_kind_->addItem(QStringLiteral("System keychain (key id)"), QStringLiteral("keychain"));
  profile_secret_kind_->addItem(QStringLiteral("CLI native login"), QStringLiteral("provider_login"));
  profile_secret_param_ = new QLineEdit(QStringLiteral("ANTHROPIC_API_KEY"), pw);
  profile_secret_param_->setObjectName("caSettingsProfileSecretParam");
  connect(profile_provider_, QOverload<int>::of(&QComboBox::activated), this, [this](int) {
    const std::string env = default_secret_env(profile_provider_->currentData().toString().toStdString());
    if (!env.empty()) profile_secret_param_->setText(qs(env));
  });
  connect(profile_secret_kind_, QOverload<int>::of(&QComboBox::currentIndexChanged), this, [this](int) {
    const QString kind = profile_secret_kind_->currentData().toString();
    profile_secret_param_->setVisible(kind != QStringLiteral("provider_login"));
    profile_secret_param_->setPlaceholderText(kind == QStringLiteral("env_var")
                                                  ? QStringLiteral("Variable name (e.g. ANTHROPIC_API_KEY)")
                                                  : QStringLiteral("Keychain id"));
  });
  form->addWidget(profile_name_, 0, 0);
  form->addWidget(profile_provider_, 0, 1);
  form->addWidget(profile_model_, 1, 0);
  form->addWidget(profile_base_url_, 1, 1);
  form->addWidget(profile_secret_kind_, 2, 0);
  form->addWidget(profile_secret_param_, 2, 1);
  form->setColumnStretch(0, 1);
  form->setColumnStretch(1, 1);
  prof->addLayout(form);
  auto* save_row = new QHBoxLayout();
  save_row->addStretch(1);
  auto* save_profile_btn = new QPushButton(QStringLiteral("Save profile"), pw);
  save_profile_btn->setObjectName("caSettingsSaveProfile");
  connect(save_profile_btn, &QPushButton::clicked, this, [this] { save_profile(); });
  save_row->addWidget(save_profile_btn);
  prof->addLayout(save_row);

  // ---- Harnesses ----------------------------------------------------------------------------
  QVBoxLayout* harn = nullptr;
  page()->addWidget(make_card(pw, QStringLiteral("Harness models, defaults and runtime policy"), &harn));
  harn->addWidget(muted_label(pw, QStringLiteral(
      "Per-harness model, reasoning effort, the workspace's provider profile, and the capture and "
      "inject permissions. Model lists are the built-in fallbacks plus what the harness CLI lists.")));
  harness_empty_ = muted_label(pw, QStringLiteral("No harness has saved settings yet. Add one below."));
  harn->addWidget(harness_empty_);
  harness_list_ = new QWidget(pw);
  harness_layout_ = new QVBoxLayout(harness_list_);
  harness_layout_->setContentsMargins(0, 0, 0, 0);
  harn->addWidget(harness_list_);
  auto* add_row = new QHBoxLayout();
  add_row->addWidget(new QLabel(QStringLiteral("Add harness:"), pw));
  new_harness_ = new QComboBox(pw);
  new_harness_->setObjectName("caSettingsNewHarness");
  new_harness_->setEditable(true);
  new_harness_->setMinimumContentsLength(12);
  add_row->addWidget(new_harness_);
  new_executable_ = new QLineEdit(pw);
  new_executable_->setObjectName("caSettingsNewHarnessExecutable");
  new_executable_->setPlaceholderText(QStringLiteral("Executable (defaults to the harness id)"));
  add_row->addWidget(new_executable_, 1);
  auto* add_btn = new QPushButton(QStringLiteral("Save harness"), pw);
  connect(add_btn, &QPushButton::clicked, this, [this] { add_harness(); });
  add_row->addWidget(add_btn);
  harn->addLayout(add_row);
  page()->addStretch(1);
}

void AgentsTab::refresh() {
  ++generation_;
  set_notice({});
  load(kAgentsPath, "Team profiles", [this](const std::string& body) {
    parse_agents(body, agents_);
    show_agents();
  });
  load(kRolesPath, "Permission roles", [this](const std::string& body) {
    parse_roles(body, roles_);
    show_roles();
  });
  load(kProfilesPath, "Provider profiles", [this](const std::string& body) {
    parse_profiles(body, profiles_);
    show_profiles();
    show_harnesses();
  });
  load(kHarnessCatalogsPath, "Harness model options", [this](const std::string& body) {
    parse_catalogs(body, catalogs_);
    const QString current = new_harness_->currentText();
    new_harness_->clear();
    for (const auto& id : known_harnesses(catalogs_)) new_harness_->addItem(qs(id));
    new_harness_->setEditText(current.isEmpty() ? QStringLiteral("claude") : current);
    show_harnesses();
  });
  load(harnesses_path(scope_.target()), "Harness settings", [this](const std::string& body) {
    parse_harnesses(body, harnesses_);
    show_harnesses();
  });
}

std::string AgentsTab::selected_agent() const {
  const int row = agents_table_->currentRow();
  if (row < 0 || !agents_table_->item(row, 0)) return {};
  return agents_table_->item(row, 0)->text().toStdString();
}

std::string AgentsTab::selected_profile() const {
  const int row = profiles_table_->currentRow();
  if (row < 0 || !profiles_table_->item(row, 0)) return {};
  return profiles_table_->item(row, 0)->text().toStdString();
}

void AgentsTab::show_agents() {
  const std::string keep = selected_agent();
  QSignalBlocker block(agents_table_);
  agents_table_->setRowCount(static_cast<int>(agents_.size()));
  int select = -1;
  for (size_t i = 0; i < agents_.size(); ++i) {
    const auto& a = agents_[i];
    const int r = static_cast<int>(i);
    agents_table_->setItem(r, 0, cell(a.id));
    agents_table_->setItem(r, 1, cell(a.display_name + (a.id == "human" ? "  (you)" : "")));
    agents_table_->setItem(r, 2, cell(a.role.empty() ? "-" : a.role));
    agents_table_->setItem(r, 3, cell(a.team_member ? "yes" : "no"));
    if (a.id == keep) select = r;
  }
  fit_columns(agents_table_);
  fit_rows(agents_table_, 8);
  if (select >= 0) agents_table_->selectRow(select);
}

void AgentsTab::show_roles() {
  roles_table_->setRowCount(static_cast<int>(roles_.size()));
  const QString keep = role_box_->currentData().toString();
  role_box_->clear();
  for (size_t i = 0; i < roles_.size(); ++i) {
    const auto& role = roles_[i];
    const int r = static_cast<int>(i);
    std::string duties;
    for (const auto& d : role.responsibilities) duties += (duties.empty() ? "" : ", ") + d;
    roles_table_->setItem(r, 0, cell(role.display_name));
    roles_table_->setItem(r, 1, cell(role.id));
    roles_table_->setItem(r, 2, cell(role.is_builtin ? "yes" : "no"));
    roles_table_->setItem(r, 3, cell(role_permissions_text(role)));
    roles_table_->setItem(r, 4, cell(role_limits_text(role)));
    roles_table_->setItem(r, 5, cell(duties.empty() ? "-" : duties));
    role_box_->addItem(qs(role.display_name), qs(role.id));
  }
  const int index = role_box_->findData(keep);
  if (index >= 0) role_box_->setCurrentIndex(index);
  fit_columns(roles_table_);
  fit_rows(roles_table_, 8);
}

void AgentsTab::load_agent_roles() {
  const std::string agent = selected_agent();
  if (agent.empty()) {
    agent_roles_label_->setText(QStringLiteral("Select an agent above."));
    return;
  }
  transport_->send("GET", agent_roles_path(agent), {}, [this, agent](const CaReply& reply) {
    if (agent != selected_agent()) return;
    if (!reply.ok()) {
      fail(reply, "The agent's roles");
      return;
    }
    std::vector<PermissionRole> assigned;
    parse_roles(reply.body, assigned);
    std::string names;
    for (const auto& r : assigned) names += (names.empty() ? "" : ", ") + r.display_name;
    agent_roles_label_->setText(qs("Roles of " + agent + ": " + (names.empty() ? "none" : names)));
  });
}

void AgentsTab::rename_selected() {
  const std::string agent = selected_agent();
  if (agent.empty()) {
    set_notice("Select an agent to rename.", Tone::kWarn);
    return;
  }
  const std::string name = name_edit_->text().toStdString();
  if (const std::string error = display_name_error(agents_, agent, name); !error.empty()) {
    set_notice(error, Tone::kError);
    return;
  }
  write(set_display_name(agent, name), "Renaming " + agent, [this, agent](const std::string&) {
    refresh();
    set_notice("Renamed @" + agent + ".", Tone::kOk);
  });
}

void AgentsTab::save_team_role() {
  const std::string agent = selected_agent();
  if (agent.empty()) {
    set_notice("Select an agent to give a team role.", Tone::kWarn);
    return;
  }
  // A preset shows its label; send its id.
  std::string role = team_role_box_->currentText().toStdString();
  const int preset = team_role_box_->findText(team_role_box_->currentText());
  if (preset >= 0) role = team_role_box_->itemData(preset).toString().toStdString();
  if (const std::string error = team_role_error(role); !error.empty()) {
    set_notice(error, Tone::kError);
    return;
  }
  write(set_team_role(agent, role), "Setting the team role of " + agent, [this, agent](const std::string&) {
    refresh();
    set_notice("Team role of @" + agent + " saved.", Tone::kOk);
  });
}

void AgentsTab::assign_selected_role(bool assign) {
  const std::string agent = selected_agent();
  const std::string role = role_box_->currentData().toString().toStdString();
  if (agent.empty() || role.empty()) {
    set_notice("Select an agent above and a role.", Tone::kWarn);
    return;
  }
  write(assign ? assign_role(agent, role) : unassign_role(agent, role),
        (assign ? "Assigning " : "Unassigning ") + role, [this, agent, role, assign](const std::string&) {
          load_agent_roles();
          set_notice((assign ? "Assigned " : "Unassigned ") + role + (assign ? " to @" : " from @") + agent + ".",
                     Tone::kOk);
        });
}

void AgentsTab::show_profiles() {
  profiles_table_->setRowCount(static_cast<int>(profiles_.size()));
  for (size_t i = 0; i < profiles_.size(); ++i) {
    const auto& p = profiles_[i];
    const int r = static_cast<int>(i);
    profiles_table_->setItem(r, 0, cell(p.name));
    profiles_table_->setItem(r, 1, cell(p.provider));
    profiles_table_->setItem(r, 2, cell(p.model.empty() ? "-" : p.model));
    profiles_table_->setItem(r, 3, cell(p.base_url.empty() ? "default" : p.base_url));
    profiles_table_->setItem(r, 4, cell(p.secret_badge));
  }
  fit_columns(profiles_table_);
  fit_rows(profiles_table_, 6);
}

void AgentsTab::save_profile() {
  ProfileDraft draft;
  draft.name = profile_name_->text().toStdString();
  draft.provider = profile_provider_->currentData().toString().toStdString();
  draft.model = profile_model_->text().toStdString();
  draft.base_url = profile_base_url_->text().toStdString();
  draft.secret_kind = profile_secret_kind_->currentData().toString().toStdString();
  draft.secret_param = profile_secret_param_->text().toStdString();
  Request request;
  std::string error;
  if (!upsert_profile(draft, request, error)) {
    set_notice(error, Tone::kError);
    return;
  }
  write(request, "Saving the profile", [this](const std::string&) {
    const std::string name = profile_name_->text().trimmed().toStdString();
    profile_name_->clear();
    profile_model_->clear();
    profile_base_url_->clear();
    refresh();
    set_notice("Profile " + name + " saved.", Tone::kOk);
  });
}

void AgentsTab::rename_profile() {
  const std::string from = selected_profile();
  const std::string to = profile_rename_->text().trimmed().toStdString();
  if (from.empty() || to.empty()) {
    set_notice("Select a profile and type its new name.", Tone::kWarn);
    return;
  }
  write(ca_settings::rename_profile(from, to), "Renaming the profile", [this, from, to](const std::string&) {
    profile_rename_->clear();
    refresh();
    set_notice("Profile " + from + " renamed to " + to + ".", Tone::kOk);
  });
}

void AgentsTab::delete_selected_profile() {
  const std::string name = selected_profile();
  if (name.empty()) {
    set_notice("Select a profile to delete.", Tone::kWarn);
    return;
  }
  write(remove_profile(name), "Deleting the profile", [this, name](const std::string&) {
    refresh();
    set_notice("Profile " + name + " deleted.", Tone::kOk);
  });
}

void AgentsTab::add_harness() {
  const std::string harness = new_harness_->currentText().trimmed().toStdString();
  if (harness.empty()) {
    set_notice("Name the harness to add.", Tone::kWarn);
    return;
  }
  HarnessRow row;
  row.harness = harness;
  row.executable = new_executable_->text().trimmed().isEmpty() ? harness
                                                                : new_executable_->text().trimmed().toStdString();
  for (const auto& h : harnesses_) {
    if (h.harness == harness) row = h;  // keep its toggles; only the executable changes
  }
  if (!new_executable_->text().trimmed().isEmpty()) row.executable = new_executable_->text().trimmed().toStdString();
  // toggle_harness_field flips the named field; name none to send the row as it is.
  write(toggle_harness_field(row, {}), "Saving harness " + harness, [this, harness](const std::string&) {
    new_executable_->clear();
    refresh();
    set_notice("Harness " + harness + " saved.", Tone::kOk);
  });
}

QComboBox* AgentsTab::harness_box(const std::string& harness, const std::string& key) const {
  const auto h = harness_widgets_.find(harness);
  if (h == harness_widgets_.end()) return nullptr;
  const auto w = h->second.find(key);
  return w == h->second.end() ? nullptr : qobject_cast<QComboBox*>(w->second);
}

QCheckBox* AgentsTab::harness_check(const std::string& harness, const std::string& field) const {
  const auto h = harness_widgets_.find(harness);
  if (h == harness_widgets_.end()) return nullptr;
  const auto w = h->second.find(field);
  return w == h->second.end() ? nullptr : qobject_cast<QCheckBox*>(w->second);
}

void AgentsTab::harness_select(const HarnessRow& row, const std::string& key, const std::string& value) {
  Request request;
  if (key == "profile") {
    if (!scope_.workspace || scope_.root.empty()) return;
    request = select_workspace_profile(scope_.root, row.harness, value);
  } else {
    if (scope_.workspace && scope_.root.empty()) return;
    request = select_harness_value(scope_.target(), row.harness, key, value);
  }
  write(request, "Saving the " + key + " of " + row.harness, [this](const std::string&) { refresh(); });
}

void AgentsTab::show_harnesses() {
  // Old cards go later: this can run inside a signal of one of their widgets.
  for (auto* old : harness_list_->findChildren<QFrame*>(QString(), Qt::FindDirectChildrenOnly)) {
    old->hide();
    old->deleteLater();
  }
  harness_widgets_.clear();
  harness_empty_->setVisible(harnesses_.empty());
  const bool workspace = scope_.workspace && !scope_.root.empty();

  for (const auto& h : harnesses_) {
    auto* card = new QFrame(harness_list_);
    card->setObjectName("statCard");
    card->setFrameShape(QFrame::StyledPanel);
    auto* layout = new QVBoxLayout(card);
    layout->addWidget(bold(card, qs(harness_title(h.harness) + "  (" + h.harness + ", runs " + h.executable + ")")));
    auto* grid = new QGridLayout();
    grid->setColumnStretch(1, 1);
    const auto catalog_it = catalogs_.find(h.harness);
    const HarnessCatalog catalog = catalog_it == catalogs_.end() ? HarnessCatalog{} : catalog_it->second;
    auto& widgets = harness_widgets_[h.harness];
    int row = 0;

    // Model.
    auto* model = new QComboBox(card);
    model->setObjectName(qs("caSettingsModel-" + h.harness));
    if (!h.selected_model.empty() &&
        std::find(catalog.models.begin(), catalog.models.end(), h.selected_model) == catalog.models.end()) {
      model->addItem(qs(h.selected_model + " (custom)"), qs(h.selected_model));
    }
    for (const auto& m : catalog.models) model->addItem(qs(m), qs(m));
    model->setCurrentIndex(std::max(0, model->findData(qs(h.selected_model))));
    if (h.selected_model.empty()) model->setCurrentIndex(-1);
    connect(model, QOverload<int>::of(&QComboBox::activated), this, [this, h, model](int) {
      harness_select(h, "model", model->currentData().toString().toStdString());
    });
    auto* model_pill = make_pill(card);
    if (!h.selected_model_status.empty()) set_status_pill(model_pill, h.selected_model_status, workspace);
    auto* model_reset = new QPushButton(QStringLiteral("Reset model"), card);
    model_reset->setVisible(workspace && h.selected_model_status == "override");
    connect(model_reset, &QPushButton::clicked, this, [this, h] {
      write(reset_workspace_harness_value(scope_.root, h.harness, "model"), "Resetting the model of " + h.harness,
            [this](const std::string&) { refresh(); });
    });
    grid->addWidget(new QLabel(QStringLiteral("Model:"), card), row, 0);
    grid->addWidget(model, row, 1);
    grid->addWidget(model_pill, row, 2);
    grid->addWidget(model_reset, row, 3);
    widgets["model"] = model;
    ++row;

    // Effort, when the harness has levels.
    if (!catalog.effort_options.empty()) {
      auto* effort = new QComboBox(card);
      effort->setObjectName(qs("caSettingsEffort-" + h.harness));
      effort->addItem(QStringLiteral("Default (None)"), QString());
      for (const auto& e : catalog.effort_options) effort->addItem(qs(e).toUpper(), qs(e));
      effort->setCurrentIndex(std::max(0, effort->findData(qs(h.selected_effort))));
      connect(effort, QOverload<int>::of(&QComboBox::activated), this, [this, h, effort](int) {
        harness_select(h, "effort", effort->currentData().toString().toStdString());
      });
      auto* effort_pill = make_pill(card);
      if (!h.selected_effort_status.empty()) set_status_pill(effort_pill, h.selected_effort_status, workspace);
      auto* effort_reset = new QPushButton(QStringLiteral("Reset effort"), card);
      effort_reset->setVisible(workspace && h.selected_effort_status == "override");
      connect(effort_reset, &QPushButton::clicked, this, [this, h] {
        write(reset_workspace_harness_value(scope_.root, h.harness, "effort"), "Resetting the effort of " + h.harness,
              [this](const std::string&) { refresh(); });
      });
      grid->addWidget(new QLabel(QStringLiteral("Reasoning effort:"), card), row, 0);
      grid->addWidget(effort, row, 1);
      grid->addWidget(effort_pill, row, 2);
      grid->addWidget(effort_reset, row, 3);
      widgets["effort"] = effort;
      ++row;
    }

    // Provider profile: a workspace default, so it needs a workspace.
    auto* profile = new QComboBox(card);
    profile->setObjectName(qs("caSettingsProfile-" + h.harness));
    profile->addItem(QStringLiteral("(None / default provider CLI)"), QString());
    for (const auto& name : profile_choices(profiles_, h.harness)) profile->addItem(qs(name), qs(name));
    profile->setCurrentIndex(std::max(0, profile->findData(qs(h.default_profile))));
    // A workspace default: chosen in the workspace scope only.
    profile->setEnabled(workspace);
    profile->setToolTip(workspace ? QStringLiteral("Default profile for this harness in the selected workspace.")
                                  : QStringLiteral("A workspace default: pick a workspace and This workspace at the top."));
    connect(profile, QOverload<int>::of(&QComboBox::activated), this, [this, h, profile](int) {
      harness_select(h, "profile", profile->currentData().toString().toStdString());
    });
    auto* profile_pill = make_pill(card);
    set_status_pill(profile_pill, h.default_profile_status, workspace);
    auto* profile_reset = new QPushButton(QStringLiteral("Reset profile"), card);
    profile_reset->setVisible(workspace && h.default_profile_status == "override");
    connect(profile_reset, &QPushButton::clicked, this, [this, h] { harness_select(h, "profile", {}); });
    grid->addWidget(new QLabel(QStringLiteral("Provider profile:"), card), row, 0);
    grid->addWidget(profile, row, 1);
    grid->addWidget(profile_pill, row, 2);
    grid->addWidget(profile_reset, row, 3);
    widgets["profile"] = profile;
    layout->addLayout(grid);

    // Runtime toggles (global, the full harness record).
    const std::vector<std::tuple<std::string, QString, QString>> toggles = {
        {"capture_polling", QStringLiteral("Capture polling"),
         QStringLiteral("Periodically scan and capture on-disk session transcripts into the Hub transcript.")},
        {"inject_permission", QStringLiteral("Inject permission"),
         QStringLiteral("Allow Hub task and wake deliveries to inject turns directly into this harness.")}};
    for (const auto& [field, label, hint] : toggles) {
      auto* box = new QCheckBox(label, card);
      box->setObjectName(qs("caSettings-" + field + "-" + h.harness));
      box->setChecked(field == "capture_polling" ? h.capture_polling : h.inject_permission);
      box->setToolTip(hint);
      const std::string f = field;
      connect(box, &QCheckBox::clicked, this, [this, h, f](bool) {
        write(toggle_harness_field(h, f), "Saving " + f + " of " + h.harness, [this](const std::string&) { refresh(); });
      });
      layout->addWidget(box);
      layout->addWidget(muted_label(card, hint));
      widgets[field] = box;
    }
    harness_layout_->addWidget(card);
  }
}

}  // namespace rp::dashboard::ca_settings
