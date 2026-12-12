#include "paper_briefing.hpp"
#include "research_net.hpp"

#include <QComboBox>
#include <QGraphicsScene>
#include <QGraphicsSimpleTextItem>
#include <QGraphicsView>
#include <QHeaderView>
#include <QJsonArray>
#include <QLabel>
#include <QListWidget>
#include <QSplitter>
#include <QTabWidget>
#include <QTableWidget>
#include <QTextEdit>
#include <QVBoxLayout>

#include <cmath>

namespace rp::dashboard::research {
namespace {
QStringList strings(const QJsonArray& cells) {
  QStringList result;
  for (const auto& cell : cells) result << cell.toString();
  return result;
}

struct Point { QString label; QString raw; double value; };

QList<Point> points(const QJsonArray& rows, int column) {
  QList<Point> result;
  for (const auto& r : rows) {
    const auto row = strings(r.toArray());
    const auto parts = row.value(column).split(" / ");
    QList<Point> group;
    for (int i = 0; i < parts.size(); ++i) {
      bool ok = false;
      const double value = parts[i].trimmed().toDouble(&ok);
      if (!ok || !std::isfinite(value)) { group.clear(); break; }
      QString label = row.value(0);
      if (parts.size() > 1) label += QString(" [%1/%2]").arg(i + 1).arg(parts.size());
      group.append({label, parts[i], value});
    }
    result.append(group);
  }
  return result;
}

void draw_chart(QGraphicsView* view, const QList<Point>& data) {
  auto* scene = view->scene();
  scene->clear();
  double lo = 0, hi = 0;
  qreal label_width = 0;
  const auto foreground = view->palette().brush(QPalette::Text);
  for (const auto& p : data) {
    lo = std::min(lo, p.value);
    hi = std::max(hi, p.value);
    label_width = std::max(label_width, qreal(view->fontMetrics().horizontalAdvance(p.label)));
  }
  const double scale = hi > lo ? 240 / (hi - lo) : 1;
  const double zero = label_width + 16 - lo * scale;
  int y = 0;
  for (const auto& p : data) {
    auto* label = scene->addSimpleText(p.label, view->font());
    label->setBrush(foreground);
    label->setPos(0, y);
    const double end = zero + p.value * scale;
    scene->addRect(std::min(end, zero), y + 4, std::abs(end - zero), 12,
                   Qt::NoPen, view->palette().highlight());
    auto* number = scene->addSimpleText(p.raw, view->font());
    number->setBrush(foreground);
    number->setPos(label_width + 270, y);
    y += view->fontMetrics().height() + 6;
  }
  if (!data.isEmpty()) scene->addLine(zero, 0, zero, y, QPen(foreground, 1));
  scene->setSceneRect(scene->itemsBoundingRect());
}

QWidget* metrics(const QJsonArray& tables) {
  auto* page = new QWidget;
  auto* layout = new QVBoxLayout(page);
  auto* dataset = new QComboBox;
  auto* measure = new QComboBox;
  measure->setObjectName("paperMeasure");
  auto* split = new QSplitter(Qt::Vertical);
  auto* chart = new QGraphicsView(split);
  chart->setScene(new QGraphicsScene(chart));
  chart->setAccessibleName(QObject::tr("Metric chart"));
  chart->setAlignment(Qt::AlignLeft | Qt::AlignTop);
  auto* source = new QTableWidget(split);
  source->setEditTriggers(QAbstractItemView::NoEditTriggers);
  source->verticalHeader()->hide();
  layout->addWidget(dataset);
  layout->addWidget(measure);
  layout->addWidget(split, 1);
  QObject::connect(measure, &QComboBox::currentIndexChanged, page, [=](int index) {
    auto rows = tables.at(dataset->currentIndex()).toObject()["rows"].toArray();
    draw_chart(chart, index < 0 ? QList<Point>{} : points(rows, measure->currentData().toInt()));
  });
  QObject::connect(dataset, &QComboBox::currentIndexChanged, page, [=](int index) {
    const auto table = tables.at(index).toObject();
    const auto cols = strings(table["columns"].toArray());
    const auto rows = table["rows"].toArray();
    source->setColumnCount(cols.size());
    source->setHorizontalHeaderLabels(cols);
    source->setRowCount(rows.size());
    for (int r = 0; r < rows.size(); ++r) {
      const auto cells = strings(rows.at(r).toArray());
      for (int c = 0; c < cells.size(); ++c)
        source->setItem(r, c, new QTableWidgetItem(cells.at(c)));
    }
    source->resizeColumnsToContents();
    measure->clear();
    for (int c = 1; c < cols.size(); ++c)
      if (cols[c].compare("Seeds", Qt::CaseInsensitive) != 0 && !points(rows, c).isEmpty()) measure->addItem(cols[c], c);
    measure->setPlaceholderText(QObject::tr("No numeric series"));
    chart->setVisible(measure->count() > 0);
  });
  for (const auto& t : tables) dataset->addItem(t.toObject()["title"].toString());
  if (tables.isEmpty()) dataset->setPlaceholderText(QObject::tr("No metric tables"));
  return page;
}

QWidget* queue(const QJsonArray& tables) {
  auto* split = new QSplitter;
  auto* list = new QListWidget(split);
  auto* detail = new QTextEdit(split);
  detail->setReadOnly(true);
  for (const auto& t : tables) {
    const auto cols = strings(t.toObject()["columns"].toArray());
    for (const auto& r : t.toObject()["rows"].toArray()) {
      const auto row = strings(r.toArray());
      auto* item = new QListWidgetItem(row.value(0) + "  " + row.value(1), list);
      QStringList fields;
      for (int c = 0; c < cols.size(); ++c)
        fields << "<b>" + cols[c].toHtmlEscaped() + "</b><br>" + row.value(c).toHtmlEscaped();
      item->setData(Qt::UserRole, fields.join("<p>"));
    }
  }
  QObject::connect(list, &QListWidget::currentItemChanged, detail, [detail](QListWidgetItem* item) {
    detail->setHtml(item ? item->data(Qt::UserRole).toString() : QString());
  });
  detail->setPlaceholderText(QObject::tr("No queued experiments"));
  list->setCurrentRow(0);
  return split;
}

class FigureView : public QGraphicsView {
 public:
  using QGraphicsView::QGraphicsView;
 protected:
  void resizeEvent(QResizeEvent* event) override {
    QGraphicsView::resizeEvent(event);
    if (!sceneRect().isEmpty()) fitInView(sceneRect(), Qt::KeepAspectRatio);
  }
};

// Request thumbnails only when a reader opens Examples.
class FigureStrip : public QListWidget {
 public:
  std::function<void()> on_first_show;
 protected:
  void showEvent(QShowEvent* event) override {
    QListWidget::showEvent(event);
    if (on_first_show) {
      auto load = std::move(on_first_show);
      load();
    }
  }
};

QWidget* gallery(const QJsonArray& figures, const QString& id, ResearchClient* client) {
  auto* page = new QWidget;
  auto* layout = new QVBoxLayout(page);
  auto* select = new FigureStrip;
  select->setViewMode(QListView::IconMode);
  select->setFlow(QListView::LeftToRight);
  select->setWrapping(false);
  select->setMovement(QListView::Static);
  select->setIconSize(QSize(96, 64));
  select->setGridSize(QSize(120, 90));
  select->setFixedHeight(112);
  auto* caption = new QLabel;
  caption->setWordWrap(true);
  caption->setTextFormat(Qt::PlainText);
  auto* scene = new QGraphicsScene(page);
  auto* view = new FigureView(scene);
  view->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  view->setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  layout->addWidget(select);
  layout->addWidget(view, 1);
  layout->addWidget(caption);
  QObject::connect(select, &QListWidget::currentRowChanged, page, [=](int i) {
    const auto f = figures.at(i).toObject();
    scene->clear();
    caption->setText(f["caption"].toString() + "\n" + f["path"].toString());
    const QString path = "/research/journals/" + id + "/figures/" + f["digest"].toString();
    if (!client) return;
    client->load_image(path, QSize(1200, 900), page, [=](const QImage& image, const QString& error) {
      if (i != select->currentRow()) return;
      scene->clear();
      if (image.isNull()) {
        view->resetTransform();
        scene->addText(error);
        scene->setSceneRect(scene->itemsBoundingRect());
        return;
      }
      const auto pixmap = QPixmap::fromImage(image);
      select->item(i)->setIcon(QIcon(pixmap.scaled(select->iconSize(), Qt::KeepAspectRatio, Qt::SmoothTransformation)));
      scene->addPixmap(pixmap);
      scene->setSceneRect(scene->itemsBoundingRect());
      view->fitInView(scene->sceneRect(), Qt::KeepAspectRatio);
    });
  });
  for (const auto& f : figures) {
    auto* item = new QListWidgetItem(f.toObject()["path"].toString().section('/', -1), select);
    item->setToolTip(f.toObject()["caption"].toString());
  }
  select->on_first_show = [=] {
    if (!client || figures.isEmpty()) return;
    select->setCurrentRow(0);
    for (int i = 1; i < figures.size(); ++i) {
      const QString path = "/research/journals/" + id + "/figures/" + figures.at(i).toObject()["digest"].toString();
      client->load_image(path, select->iconSize(), page, [=](const QImage& image, const QString&) {
        if (!image.isNull()) select->item(i)->setIcon(QIcon(QPixmap::fromImage(image)));
      });
    }
  };
  if (figures.isEmpty()) caption->setText(QObject::tr("No screened figures listed"));
  return page;
}
}  // namespace

QWidget* make_paper_briefing(const QJsonObject& data, const QString& id, ResearchClient* client, QWidget* parent) {
  auto* tabs = new QTabWidget(parent);
  tabs->addTab(metrics(data["metrics"].toArray()), QObject::tr("Metrics"));
  tabs->addTab(gallery(data["figures"].toArray(), id, client), QObject::tr("Examples"));
  tabs->addTab(queue(data["queue"].toArray()), QObject::tr("Experiment queue"));
  auto* notes = new QTextEdit;
  notes->setReadOnly(true);
  QStringList sections;
  for (const auto& n : data["notes"].toArray())
    sections << "## " + n.toObject()["title"].toString() + "\n\n" + n.toObject()["markdown"].toString();
  notes->document()->setMarkdown(sections.join("\n\n"), QTextDocument::MarkdownFeatures(QTextDocument::MarkdownDialectGitHub) | QTextDocument::MarkdownNoHTML);
  tabs->addTab(notes, QObject::tr("Lessons and future work"));
  return tabs;
}
}  // namespace rp::dashboard::research
