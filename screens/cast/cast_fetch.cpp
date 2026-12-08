// Every request of the Cast screen. Replies to a superseded request are dropped.

#include "dashboard/screens/common/layout_store.hpp"
#include "dashboard/screens/cast/cast_screen.hpp"

#include <QClipboard>
#include <QGuiApplication>
#include <QJsonDocument>
#include <QStackedWidget>

#include "dashboard/screens/cast/cast_characters_view.hpp"
#include "dashboard/screens/cast/cast_designer_view.hpp"
#include "dashboard/screens/cast/cast_health_view.hpp"
#include "dashboard/screens/cast/cast_model.hpp"
#include "dashboard/screens/cast/cast_profile_panel.hpp"
#include "dashboard/screens/cast/cast_squads_view.hpp"
#include "dashboard/screens/common/screen_status_strip.hpp"

namespace rp::dashboard::cast {
namespace {

constexpr int kTimeoutMs = 60000;  // the server starts a Python process per request

QString one_line(const Reply& reply) {
  QString out = reply.title;
  if (!reply.message.isEmpty()) out += QStringLiteral(": ") + reply.message;
  return out;
}

}  // namespace

void CastWidget::send(const ApiRequest& request, ApiCallback callback) {
  if (transport_) {
    transport_(request, std::move(callback));
  } else if (api_) {
    api_->send(request, this, std::move(callback));
  }
}

void CastWidget::request(const QByteArray& verb, const QString& path, const QJsonObject* body,
                         std::function<void(const Reply&)> done) {
  ApiRequest out;
  out.verb = verb;
  out.path = path;
  out.timeout_ms = kTimeoutMs;
  if (body) {
    out.body = QJsonDocument(*body).toJson(QJsonDocument::Compact);
    out.content_type = "application/json";
  }
  send(out, [done = std::move(done)](const ApiResponse& response) {
    done(read_reply(response.status, response.raw_body, response.transport_error));
  });
}

void CastWidget::reload() {
  const quint64 generation = ++load_generation_;
  art_cache_.clear();
  profile_requested_.clear();
  // Drop the shown art at once: Safe Share may have changed since it was fetched.
  if (!characters_->profile()->profile_id().isEmpty()) {  // otherwise keep its placeholder
    characters_->profile()->show_message(QStringLiteral("Loading the profile..."));
  }
  strip_->set_loading(QStringLiteral("Reading the character cards..."));
  request("GET", meta_path(), nullptr, [this, generation](const Reply& reply) {
    if (generation != load_generation_) return;
    if (!reply.ok()) {
      show_notice(reply);
      return;
    }
    failure_ = Failure::None;
    pages_->setCurrentIndex(0);
    apply_meta(parse_meta(reply.data));
    fetch_view();
    fetch_health();
    fetch_composition();
    resolve_pending_character();
    fetch_profile();
  });
}

void CastWidget::fetch_view() {
  const quint64 generation = ++view_generation_;
  strip_->set_loading(QStringLiteral("Computing statistics..."));
  request("GET", view_path(category_, forms_), nullptr, [this, generation](const Reply& reply) {
    if (generation != view_generation_ || !meta_) return;
    if (!reply.ok()) {
      show_notice(reply);
      return;
    }
    failure_ = Failure::None;
    pages_->setCurrentIndex(0);
    apply_view(parse_view(reply.data));
    if (failure_announced_ && status_callback_) {
      status_callback_("Cast: the cards loaded");  // replaces the old failure
    }
    failure_announced_ = false;
  });
}

void CastWidget::fetch_health() {
  const quint64 generation = load_generation_;
  request("GET", health_path(), nullptr, [this, generation](const Reply& reply) {
    if (generation != load_generation_) return;
    if (!reply.ok()) {
      health_data_.reset();
      health_->show_message(one_line(reply));
      return;
    }
    health_data_ = parse_health(reply.data);
    health_->set_data(*health_data_, category_);
  });
}

void CastWidget::fetch_composition() {
  const quint64 generation = load_generation_;
  request("GET", composition_path(), nullptr, [this, generation](const Reply& reply) {
    if (generation != load_generation_) return;
    if (!reply.ok()) {
      squads_->show_message(one_line(reply));
      return;
    }
    squads_->set_data(parse_composition(reply.data));
  });
}

// Profiles are fetched only while they are on screen.
void CastWidget::fetch_profile() {
  if (!meta_ || current_tab() != Tab::Characters || selected_.isEmpty() ||
      selected_ == profile_requested_ || !known_character(selected_)) {
    return;
  }
  const quint64 generation = ++profile_generation_;
  const QString id = selected_;
  profile_requested_ = id;
  characters_->profile()->show_message(QStringLiteral("Loading the profile..."));
  request("GET", profile_path(id), nullptr, [this, generation, id](const Reply& reply) {
    if (generation != profile_generation_ || !meta_) return;
    if (!reply.ok()) {
      profile_requested_.clear();
      characters_->profile()->show_message(reply.title, reply.message);
      return;
    }
    characters_->profile()->show_profile(parse_profile(reply.data), *meta_);
    characters_->profile()->set_selected(selected_);
  });
}

void CastWidget::fetch_art(const QString& id, int index) {
  // The Atlas's Safe Share setting covers the art shown here as well.
  const bool safe = common::LayoutStore::load_filter_bool("atlas", "safe_share", false);
  const QString key = art_path(id, index, safe);
  const QString shown = characters_->profile()->profile_id();
  if (art_cache_.contains(key)) {
    characters_->profile()->set_art(index, art_cache_.value(key));
    return;
  }
  ApiRequest out;
  out.path = key;
  out.timeout_ms = kTimeoutMs;
  out.parse_json = false;
  const quint64 generation = load_generation_;
  send(out, [this, generation, key, shown, index](const ApiResponse& response) {
    if (generation != load_generation_) return;
    const QByteArray bytes = response.ok ? response.raw_body : QByteArray();
    if (response.ok) art_cache_.insert(key, bytes);
    if (characters_->profile()->profile_id() == shown) {
      characters_->profile()->set_art(index, bytes);
    }
  });
}

void CastWidget::request_whatif(const QJsonObject& traits) {
  const quint64 generation = ++whatif_generation_;
  if (traits.isEmpty()) {
    designer_->show_whatif_message(QStringLiteral("Pick a trait to see its effect."));
    return;
  }
  const QJsonObject body = whatif_body(traits, category_, forms_);
  request("POST", QStringLiteral("/cast/whatif"), &body, [this, generation](const Reply& reply) {
    if (generation != whatif_generation_) return;
    if (!reply.ok()) {
      designer_->show_whatif_message(one_line(reply));
      return;
    }
    designer_->show_whatif(parse_sketch(reply.data));
  });
}

void CastWidget::request_suggestions(const QJsonObject& fixed, int count, int seed) {
  const quint64 generation = ++suggest_generation_;
  const QJsonObject body = suggest_body(fixed, count, seed, category_, forms_);
  request("POST", QStringLiteral("/cast/suggest"), &body, [this, generation](const Reply& reply) {
    if (generation != suggest_generation_) return;
    if (!reply.ok()) {
      designer_->show_suggest_message(one_line(reply));
      return;
    }
    designer_->show_suggestions(parse_suggestions(reply.data));
  });
}

void CastWidget::request_stub(const QJsonObject& traits, const QString& category,
                              const QString& source) {
  const quint64 generation = ++stub_generation_;
  const QJsonObject body = stub_body(traits, category);
  request("POST", QStringLiteral("/cast/stub"), &body, [this, generation, traits,
                                                        source](const Reply& reply) {
    if (generation != stub_generation_) return;  // the clipboard gets the latest ask only
    const QString markdown = reply.data.value(QStringLiteral("markdown")).toString();
    if (!reply.ok() || markdown.isEmpty()) {
      designer_->show_status(reply.ok() ? QStringLiteral("The server returned an empty stub.")
                                        : one_line(reply));
      return;
    }
    QGuiApplication::clipboard()->setText(markdown);
    QStringList left_out;
    for (const QString& path : traits_not_in_stub(markdown, traits)) left_out << field_label(path);
    const qsizetype carried = traits.size() - left_out.size();
    QString what = source;
    if (what.isEmpty() && traits.isEmpty()) {
      what = QStringLiteral("a blank card (no trait is picked)");
    } else if (what.isEmpty() && carried == 0) {
      what = QStringLiteral("a blank card");
    } else if (what.isEmpty()) {
      what = left_out.isEmpty()
                 ? QStringLiteral("the %1 picked trait(s)").arg(carried)
                 : QStringLiteral("%1 of the %2 picked traits").arg(carried).arg(traits.size());
    }
    QString done = QStringLiteral("Copied the card stub of %1 to the clipboard.").arg(what);
    QString footer = QStringLiteral("Cast: card stub copied");
    if (!left_out.isEmpty()) {
      const QString names = left_out.join(QStringLiteral(", "));
      done += QStringLiteral(" The stub leaves out: %1.").arg(names);
      footer += QStringLiteral(" without %1").arg(names);
    }
    designer_->show_status(done);
    if (status_callback_) status_callback_(footer.toStdString());
  });
}

}  // namespace rp::dashboard::cast
