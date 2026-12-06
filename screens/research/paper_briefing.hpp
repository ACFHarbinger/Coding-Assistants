#pragma once

#include <QJsonObject>
#include <QWidget>

namespace rp::dashboard::research {
class ResearchClient;
QWidget* make_paper_briefing(const QJsonObject& briefing, const QString& journal,
                             ResearchClient* client, QWidget* parent);
}
