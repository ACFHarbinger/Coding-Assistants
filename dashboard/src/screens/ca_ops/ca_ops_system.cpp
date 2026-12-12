// ca-ops: the tab base and the System tab (GET /ca/system/snapshot).

#include <QFont>
#include <QFrame>
#include <QHBoxLayout>
#include <QScrollArea>
#include <QVBoxLayout>

#include <algorithm>
#include <cmath>

#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_overview/ca_widgets.hpp"
#include "screens/ca_ops/ca_ops_tabs.hpp"

namespace rp::dashboard::ca_overview_ops {

OpsTabBase::OpsTabBase(CaTransport* transport, QWidget* parent) : QWidget(parent), transport_(transport) {
  notice_ = new QLabel(this);
  notice_->setObjectName("caOpsNotice");
  notice_->setWordWrap(true);
}

void OpsTabBase::set_notice(const std::string& text, Tone tone) {
  notice_->setText(qs(text));
  notice_->setVisible(!text.empty());
  notice_tone_ = text.empty() ? Tone::kNormal : tone;
  set_label_tone(notice_, tone);
}

namespace {

// A stat card: caption, big value, a sub line; returns the value label.
QLabel* stat_card(QWidget* parent, QHBoxLayout* row, const QString& caption, QLabel** sub_out,
                  QProgressBar** bar_out = nullptr) {
  auto* card = new QFrame(parent);
  card->setObjectName("statCard");
  card->setFrameShape(QFrame::StyledPanel);
  auto* layout = new QVBoxLayout(card);
  auto* cap = new QLabel(caption, card);
  cap->setObjectName("statCaption");
  auto* value = new QLabel(QStringLiteral("-"), card);
  value->setObjectName("statValue");
  QFont f = value->font();
  f.setBold(true);
  f.setPointSizeF(f.pointSizeF() * 1.5);
  value->setFont(f);
  layout->addWidget(cap);
  layout->addWidget(value);
  if (bar_out) {
    auto* bar = new QProgressBar(card);
    bar->setRange(0, 100);
    bar->setTextVisible(false);
    bar->setMaximumHeight(8);
    layout->addWidget(bar);
    *bar_out = bar;
  }
  auto* sub = new QLabel(card);
  sub->setObjectName("statSub");
  sub->setWordWrap(true);
  layout->addWidget(sub);
  if (sub_out) *sub_out = sub;
  row->addWidget(card, 1);
  return value;
}

}  // namespace

OpsSystemTab::OpsSystemTab(CaTransport* transport, QWidget* parent) : OpsTabBase(transport, parent) {
  auto* outer = new QVBoxLayout(this);
  outer->setContentsMargins(0, 0, 0, 0);
  auto* scroll = new QScrollArea(this);
  scroll->setWidgetResizable(true);
  auto* page = new QWidget(scroll);
  auto* layout = new QVBoxLayout(page);
  layout->addWidget(muted_label(page, QStringLiteral(
      "Host CPU, memory, disks, GPUs and the busiest processes, read by CA control every few "
      "seconds while this tab is open. Agent harness processes are listed first.")));
  notice_->setParent(page);
  layout->addWidget(notice_);
  notice_->hide();

  auto* cards = new QHBoxLayout();
  cpu_value_ = stat_card(page, cards, QStringLiteral("CPU"), &cpu_sub_);
  mem_value_ = stat_card(page, cards, QStringLiteral("Memory"), &mem_sub_, &mem_bar_);
  mem_bar_->setObjectName("caOpsMemoryBar");
  swap_value_ = stat_card(page, cards, QStringLiteral("Swap"), &swap_sub_, &swap_bar_);
  gpu_value_ = stat_card(page, cards, QStringLiteral("GPU"), &gpu_label_);
  gpu_label_->setObjectName("caOpsGpuLabel");
  layout->addLayout(cards);

  auto* mid = new QHBoxLayout();
  QVBoxLayout* cores_layout = nullptr;
  auto* cores_card = make_card(page, QStringLiteral("CPU cores"), &cores_layout);
  cores_table_ = make_table(cores_card, {QStringLiteral("Core"), QStringLiteral("Usage"), QStringLiteral("MHz")},
                            "caOpsCores");
  cores_table_->setMinimumHeight(200);
  cores_layout->addWidget(cores_table_);
  mid->addWidget(cores_card, 1);

  QVBoxLayout* disks_layout = nullptr;
  auto* disks_card = make_card(page, QStringLiteral("Disks"), &disks_layout);
  disks_table_ = make_table(disks_card,
                            {QStringLiteral("Mount"), QStringLiteral("Device"), QStringLiteral("FS"),
                             QStringLiteral("Used"), QStringLiteral("Total"), QStringLiteral("Use"),
                             QStringLiteral("Read/s"), QStringLiteral("Write/s")},
                            "caOpsDisks");
  disks_table_->setMinimumHeight(200);
  disks_layout->addWidget(disks_table_);
  mid->addWidget(disks_card, 3);
  layout->addLayout(mid);

  QVBoxLayout* gpu_layout = nullptr;
  auto* gpu_card = make_card(page, QStringLiteral("GPUs"), &gpu_layout);
  gpus_table_ = make_table(gpu_card,
                           {QStringLiteral("#"), QStringLiteral("Name"), QStringLiteral("Usage"),
                            QStringLiteral("Memory")},
                           "caOpsGpus");
  gpus_table_->setMaximumHeight(140);
  gpu_layout->addWidget(gpus_table_);
  layout->addWidget(gpu_card);
  gpus_card_ = gpu_card;

  QVBoxLayout* procs_layout = nullptr;
  auto* procs_card = make_card(page, QStringLiteral("Processes"), &procs_layout);
  procs_table_ = make_table(procs_card,
                            {QStringLiteral("PID"), QStringLiteral("Name"), QStringLiteral("CPU"),
                             QStringLiteral("Memory"), QStringLiteral("Harness"),
                             QStringLiteral("Workspace")},
                            "caOpsProcesses");
  procs_table_->setMinimumHeight(240);
  procs_layout->addWidget(procs_table_);
  layout->addWidget(procs_card, 1);

  scroll->setWidget(page);
  outer->addWidget(scroll);

  timer_ = new QTimer(this);
  timer_->setObjectName("caOpsSystemTimer");
  connect(timer_, &QTimer::timeout, this, [this] {
    if (isVisible()) refresh();
  });
}

void OpsSystemTab::set_polling(bool on, int interval_ms) {
  if (on) {
    timer_->start(interval_ms);
  } else {
    timer_->stop();
  }
}

void OpsSystemTab::refresh() {
  if (in_flight_) return;
  in_flight_ = true;
  transport_->send("GET", "/ca/system/snapshot", {}, [this](const CaReply& reply) {
    in_flight_ = false;
    if (!reply.ok()) {
      set_notice(describe_failure(reply, "The system snapshot (/ca/system/snapshot)"), Tone::kError);
      return;
    }
    SystemSnapshot snapshot;
    if (!parse_system_snapshot(reply.body, snapshot)) {
      set_notice("The system snapshot sent a reply this screen cannot read.", Tone::kError);
      return;
    }
    set_notice({});
    show_snapshot(snapshot);
  });
}

void OpsSystemTab::show_snapshot(const SystemSnapshot& s) {
  cpu_value_->setText(qs(format_percent(s.cpu_total_percent)));
  set_label_tone(cpu_value_, load_tone(s.cpu_total_percent));
  cpu_sub_->setText(QStringLiteral("%1 cores").arg(s.cpus.size()));

  const double mem_pct = ratio_percent(s.mem_used, s.mem_total);
  mem_value_->setText(qs(format_percent(mem_pct)));
  set_label_tone(mem_value_, load_tone(mem_pct));
  mem_bar_->setValue(static_cast<int>(std::lround(mem_pct)));
  mem_sub_->setText(qs(format_bytes(s.mem_used) + " of " + format_bytes(s.mem_total) + ", " +
                       format_bytes(s.mem_available) + " available"));
  const double swap_pct = ratio_percent(s.swap_used, s.swap_total);
  swap_value_->setText(s.swap_total > 0 ? qs(format_percent(swap_pct)) : QStringLiteral("none"));
  swap_bar_->setValue(static_cast<int>(std::lround(swap_pct)));
  swap_sub_->setText(qs(format_bytes(s.swap_used) + " of " + format_bytes(s.swap_total)));

  if (s.gpu_available && !s.gpus.empty()) {
    double peak = 0;
    for (const auto& g : s.gpus) peak = std::max(peak, g.usage_percent);
    gpu_value_->setText(qs(format_percent(peak)));
    set_label_tone(gpu_value_, load_tone(peak));
    gpu_label_->setText(QStringLiteral("%1 GPU(s), busiest shown").arg(s.gpus.size()));
  } else {
    gpu_value_->setText(QStringLiteral("n/a"));
    set_label_tone(gpu_value_, Tone::kMuted);
    gpu_label_->setText(s.gpu_detail.empty() ? QStringLiteral("No GPU telemetry") : qs(s.gpu_detail));
  }

  cores_table_->setRowCount(static_cast<int>(s.cpus.size()));
  for (int row = 0; row < static_cast<int>(s.cpus.size()); ++row) {
    const auto& c = s.cpus[static_cast<size_t>(row)];
    cores_table_->setItem(row, 0, cell(c.name));
    auto* usage = num_cell(format_percent(c.usage_percent));
    set_item_tone(usage, this, load_tone(c.usage_percent));
    cores_table_->setItem(row, 1, usage);
    cores_table_->setItem(row, 2, num_cell(c.freq_mhz > 0 ? std::to_string(c.freq_mhz) : "-"));
  }
  fit_columns(cores_table_);

  disks_table_->setRowCount(static_cast<int>(s.disks.size()));
  for (int row = 0; row < static_cast<int>(s.disks.size()); ++row) {
    const auto& d = s.disks[static_cast<size_t>(row)];
    const double used = std::max(0.0, d.total_bytes - d.available_bytes);
    const double pct = ratio_percent(used, d.total_bytes);
    const auto rates = previous_ ? disk_rates(*previous_, s, d.mount_point) : std::make_pair(0.0, 0.0);
    disks_table_->setItem(row, 0, cell(d.mount_point));
    disks_table_->setItem(row, 1, cell(d.name));
    disks_table_->setItem(row, 2, cell(d.file_system));
    disks_table_->setItem(row, 3, num_cell(format_bytes(used)));
    disks_table_->setItem(row, 4, num_cell(format_bytes(d.total_bytes)));
    auto* use = num_cell(format_percent(pct));
    set_item_tone(use, this, load_tone(pct));
    disks_table_->setItem(row, 5, use);
    disks_table_->setItem(row, 6, num_cell(previous_ ? format_bytes(rates.first) : "-"));
    disks_table_->setItem(row, 7, num_cell(previous_ ? format_bytes(rates.second) : "-"));
  }
  fit_columns(disks_table_, 240);

  gpus_table_->setRowCount(static_cast<int>(s.gpus.size()));
  for (int row = 0; row < static_cast<int>(s.gpus.size()); ++row) {
    const auto& g = s.gpus[static_cast<size_t>(row)];
    gpus_table_->setItem(row, 0, num_cell(std::to_string(g.index)));
    gpus_table_->setItem(row, 1, cell(g.name));
    auto* usage = num_cell(format_percent(g.usage_percent));
    set_item_tone(usage, this, load_tone(g.usage_percent));
    gpus_table_->setItem(row, 2, usage);
    gpus_table_->setItem(row, 3, cell(format_bytes(g.mem_used_bytes) + " / " + format_bytes(g.mem_total_bytes)));
  }
  fit_columns(gpus_table_);
  gpus_table_->setVisible(!s.gpus.empty());
  gpus_card_->setVisible(!s.gpus.empty());

  procs_table_->setRowCount(static_cast<int>(s.processes.size()));
  for (int row = 0; row < static_cast<int>(s.processes.size()); ++row) {
    const auto& p = s.processes[static_cast<size_t>(row)];
    procs_table_->setItem(row, 0, num_cell(std::to_string(p.pid)));
    procs_table_->setItem(row, 1, cell(p.name));
    auto* cpu = num_cell(format_number(p.cpu_percent, 1) + "%");
    set_item_tone(cpu, this, load_tone(p.cpu_percent));
    procs_table_->setItem(row, 2, cpu);
    procs_table_->setItem(row, 3, num_cell(format_bytes(p.mem_bytes)));
    auto* harness = cell(p.harness.empty() ? "-" : p.harness);
    set_item_tone(harness, this, p.harness.empty() ? Tone::kMuted : Tone::kOk);
    procs_table_->setItem(row, 4, harness);
    procs_table_->setItem(row, 5, cell(p.workspace));
  }
  fit_columns(procs_table_);
  previous_ = s;
}

}  // namespace rp::dashboard::ca_overview_ops
