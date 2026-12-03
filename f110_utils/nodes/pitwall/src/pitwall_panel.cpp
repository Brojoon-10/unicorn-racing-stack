#include "pitwall/pitwall_panel.hpp"

#include <QFont>
#include <QHBoxLayout>
#include <QLabel>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QTime>
#include <QVBoxLayout>

#include <std_msgs/Bool.h>
#include <std_msgs/Empty.h>
#include <std_msgs/Float32.h>
#include <pluginlib/class_list_macros.h>

namespace pitwall
{

PitwallPanel::PitwallPanel(QWidget * parent)
: rviz::Panel(parent)
{
  auto * layout = new QVBoxLayout;

  // ===== top: current state, background coloured per state machine state =====
  state_banner_ = new QLabel("STATE: -");
  state_banner_->setAlignment(Qt::AlignCenter);
  state_banner_->setMinimumHeight(34);
  state_banner_->setStyleSheet(
    "background-color:#808080; color:white; font-weight:bold; "
    "border-radius:3px; padding:4px;");
  layout->addWidget(state_banner_);

  // ===== telemetry: live feed of /pitwall/events =====
  layout->addWidget(new QLabel("Telemetry:"));
  telemetry_log_ = new QPlainTextEdit;
  telemetry_log_->setReadOnly(true);
  telemetry_log_->setMaximumBlockCount(500);
  telemetry_log_->setMinimumHeight(140);
  {
    QFont mono("monospace");
    mono.setStyleHint(QFont::TypeWriter);
    telemetry_log_->setFont(mono);
  }
  layout->addWidget(telemetry_log_, 1);

  status_label_ = new QLabel("");
  status_label_->setWordWrap(true);
  layout->addWidget(status_label_);

  // ===== Ego control: human-drive input source (joy XOR keyboard) =====
  layout->addWidget(new QLabel("Ego control (pick one):"));
  auto * ego_row = new QHBoxLayout;
  joy_src_btn_ = new QPushButton("Joy");
  keyboard_src_btn_ = new QPushButton("Keyboard");
  joy_src_btn_->setCheckable(true);
  keyboard_src_btn_->setCheckable(true);
  joy_src_btn_->setChecked(true);
  ego_row->addWidget(joy_src_btn_);
  ego_row->addWidget(keyboard_src_btn_);
  layout->addLayout(ego_row);
  auto * ego_hint = new QLabel("Keyboard: arrows drive | H=human | A=auto (car simple_mux)");
  ego_hint->setStyleSheet("color:gray; font-size:10px;");
  layout->addWidget(ego_hint);

  layout->addStretch();

  // ===== bottom: Virtual obstacles control =====
  layout->addWidget(new QLabel("<b>Virtual obstacles control</b>"));
  auto * hint = new QLabel(
    "Spawn opponent: <i>Spawn Opponent</i> tool (2nd 2D Nav Goal, /goal_pose). "
    "Static obstacle: <i>Place Obstacle</i> tool (2nd Publish Point, /vp/clicked_point).");
  hint->setWordWrap(true);
  layout->addWidget(hint);

  auto * obs_row = new QHBoxLayout;
  auto * remove_btn = new QPushButton("Remove opponent");
  auto * clear_obs_btn = new QPushButton("Clear static obstacles");
  obs_row->addWidget(remove_btn);
  obs_row->addWidget(clear_obs_btn);
  layout->addLayout(obs_row);

  auto * mode_row = new QHBoxLayout;
  auto * manual_btn = new QPushButton("Manual");
  auto * path_btn = new QPushButton("Path");
  auto * ftg_btn = new QPushButton("FTG");
  mode_row->addWidget(manual_btn);
  mode_row->addWidget(path_btn);
  mode_row->addWidget(ftg_btn);
  layout->addLayout(mode_row);

  auto * lidar_row = new QHBoxLayout;
  lidar_row->addWidget(new QLabel("Opp LiDAR (off = faster):"));
  opp_lidar_btn_ = new QPushButton("Opp LiDAR: ON");
  opp_lidar_btn_->setCheckable(true);
  opp_lidar_btn_->setChecked(true);
  lidar_row->addWidget(opp_lidar_btn_);
  layout->addLayout(lidar_row);

  layout->addWidget(new QLabel("Virtual perception inject (pick one):"));
  auto * vp_row = new QHBoxLayout;
  scan_overlay_btn_ = new QPushButton("LiDAR Overlay");
  tracking_merge_btn_ = new QPushButton("Tracking Merge");
  scan_overlay_btn_->setCheckable(true);
  tracking_merge_btn_->setCheckable(true);
  scan_overlay_btn_->setChecked(true);
  vp_row->addWidget(scan_overlay_btn_);
  vp_row->addWidget(tracking_merge_btn_);
  layout->addLayout(vp_row);

  auto * speed_row = new QHBoxLayout;
  speed_row->addWidget(new QLabel("Opp speed:"));
  auto * down_btn = new QPushButton("-");
  auto * up_btn = new QPushButton("+");
  down_btn->setMaximumWidth(40);
  up_btn->setMaximumWidth(40);
  speed_row->addWidget(down_btn);
  speed_row->addWidget(up_btn);
  layout->addLayout(speed_row);

  setLayout(layout);

  connect(this, &PitwallPanel::stateReceived, this, &PitwallPanel::onStateUpdate);
  connect(this, &PitwallPanel::telemetryReceived, this, &PitwallPanel::onTelemetry);
  connect(remove_btn, &QPushButton::clicked, this, &PitwallPanel::onRemoveOpponent);
  connect(clear_obs_btn, &QPushButton::clicked, this, &PitwallPanel::onClearObstacles);
  connect(up_btn, &QPushButton::clicked, this, &PitwallPanel::onSpeedUp);
  connect(down_btn, &QPushButton::clicked, this, &PitwallPanel::onSpeedDown);
  connect(manual_btn, &QPushButton::clicked, this, &PitwallPanel::onModeManual);
  connect(path_btn, &QPushButton::clicked, this, &PitwallPanel::onModePath);
  connect(ftg_btn, &QPushButton::clicked, this, &PitwallPanel::onModeFtg);
  connect(opp_lidar_btn_, &QPushButton::clicked, this, &PitwallPanel::onToggleOppLidar);
  connect(scan_overlay_btn_, &QPushButton::clicked, this, &PitwallPanel::onSelectOverlay);
  connect(tracking_merge_btn_, &QPushButton::clicked, this, &PitwallPanel::onSelectMerge);
  connect(joy_src_btn_, &QPushButton::clicked, this, &PitwallPanel::onSelectJoy);
  connect(keyboard_src_btn_, &QPushButton::clicked, this, &PitwallPanel::onSelectKeyboard);
}

void PitwallPanel::onInitialize()
{
  remove_pub_ = nh_.advertise<std_msgs::Empty>("/sim/remove_opponent", 10);
  clear_obstacles_pub_ = nh_.advertise<std_msgs::Empty>("/sim/clear_obstacles", 10);
  speed_pub_ = nh_.advertise<std_msgs::Float32>("/sim/opp_speed_delta", 10);
  mode_pub_ = nh_.advertise<std_msgs::String>("/sim/opp_mode", 10);
  opp_lidar_pub_ = nh_.advertise<std_msgs::Bool>("/sim/opp_lidar_enable", 10);
  inject_mode_pub_ = nh_.advertise<std_msgs::String>("/vp/inject_mode", 10);
  ego_control_pub_ = nh_.advertise<std_msgs::Bool>("/ego/use_keyboard", 10);

  state_sub_ = nh_.subscribe("/state_machine", 1, &PitwallPanel::stateCb, this);
  // subscribing is what makes pitwall.event(...) calls in other nodes publish
  events_sub_ = nh_.subscribe("/pitwall/events", 50, &PitwallPanel::eventCb, this);
}

void PitwallPanel::stateCb(const std_msgs::String::ConstPtr & msg)
{
  Q_EMIT stateReceived(QString::fromStdString(msg->data));
}

void PitwallPanel::eventCb(const std_msgs::String::ConstPtr & msg)
{
  Q_EMIT telemetryReceived(QString::fromStdString(msg->data));
}

void PitwallPanel::onStateUpdate(const QString & state)
{
  // mirrors state_machine_node's /state_marker colours
  QString bg = "#808080", fg = "white";
  if (state == "GB_TRACK") {bg = "#1565c0"; fg = "white";}
  else if (state == "OVERTAKE") {bg = "#d32f2f"; fg = "white";}
  else if (state == "TRAILING") {bg = "#fbc02d"; fg = "black";}
  else if (state == "ATTACK") {bg = "#c2185b"; fg = "white";}
  else if (state == "FTGONLY") {bg = "#fafafa"; fg = "black";}
  else if (state == "RECOVERY") {bg = "#388e3c"; fg = "white";}
  state_banner_->setText("STATE: " + state);
  state_banner_->setStyleSheet(
    QString("background-color:%1; color:%2; font-weight:bold; "
            "border-radius:3px; padding:4px;").arg(bg, fg));
}

void PitwallPanel::onTelemetry(const QString & line)
{
  telemetry_log_->appendPlainText(QTime::currentTime().toString("HH:mm:ss.zzz") + "  " + line);
}

void PitwallPanel::onRemoveOpponent()
{
  remove_pub_.publish(std_msgs::Empty());
  status_label_->setText("Removed opponent");
}

void PitwallPanel::onClearObstacles()
{
  clear_obstacles_pub_.publish(std_msgs::Empty());
  status_label_->setText("Cleared static obstacles");
}

void PitwallPanel::publishSpeedDelta(float delta)
{
  std_msgs::Float32 m;
  m.data = delta;
  speed_pub_.publish(m);
  status_label_->setText(QString("Opp speed %1%2 m/s")
    .arg(delta >= 0 ? "+" : "").arg(static_cast<double>(delta)));
}

void PitwallPanel::onSpeedUp() {publishSpeedDelta(static_cast<float>(speed_step_));}
void PitwallPanel::onSpeedDown() {publishSpeedDelta(static_cast<float>(-speed_step_));}

void PitwallPanel::publishMode(const char * mode)
{
  std_msgs::String m;
  m.data = mode;
  mode_pub_.publish(m);
  status_label_->setText(QString("Opp mode: %1").arg(mode));
}

void PitwallPanel::onModeManual() {publishMode("manual");}
void PitwallPanel::onModePath() {publishMode("path");}

void PitwallPanel::onModeFtg()
{
  publishMode("ftg");
  // FTG drives off the opponent's lidar -> force it ON (UI + topic)
  opp_lidar_btn_->setChecked(true);
  publishOppLidar(true);
}

void PitwallPanel::publishOppLidar(bool on)
{
  opp_lidar_btn_->setText(on ? "Opp LiDAR: ON" : "Opp LiDAR: OFF");
  std_msgs::Bool m;
  m.data = on;
  opp_lidar_pub_.publish(m);
}

void PitwallPanel::onToggleOppLidar() {publishOppLidar(opp_lidar_btn_->isChecked());}

void PitwallPanel::onSelectOverlay()
{
  scan_overlay_btn_->setChecked(true);
  tracking_merge_btn_->setChecked(false);
  std_msgs::String m;
  m.data = "overlay";
  inject_mode_pub_.publish(m);
  status_label_->setText("VP inject: LiDAR overlay");
}

void PitwallPanel::onSelectMerge()
{
  scan_overlay_btn_->setChecked(false);
  tracking_merge_btn_->setChecked(true);
  std_msgs::String m;
  m.data = "merge";
  inject_mode_pub_.publish(m);
  status_label_->setText("VP inject: tracking merge");
}

void PitwallPanel::onSelectJoy()
{
  joy_src_btn_->setChecked(true);
  keyboard_src_btn_->setChecked(false);
  std_msgs::Bool m;
  m.data = false;
  ego_control_pub_.publish(m);
  status_label_->setText("Ego control: Joy");
}

void PitwallPanel::onSelectKeyboard()
{
  joy_src_btn_->setChecked(false);
  keyboard_src_btn_->setChecked(true);
  std_msgs::Bool m;
  m.data = true;
  ego_control_pub_.publish(m);
  status_label_->setText("Ego control: Keyboard");
}

}  // namespace pitwall

PLUGINLIB_EXPORT_CLASS(pitwall::PitwallPanel, rviz::Panel)
