#ifndef PITWALL_PITWALL_PANEL_HPP_
#define PITWALL_PITWALL_PANEL_HPP_

#ifndef Q_MOC_RUN
#include <ros/ros.h>
#include <rviz/panel.h>
#include <std_msgs/String.h>
#endif

#include <QString>

class QPushButton;
class QLabel;
class QPlainTextEdit;

namespace pitwall
{

// RViz (ROS 1) dockable panel for the UNICORN stack — same layout and topics
// as the ROS 2 (jazzy) panel:
//   - State banner (top): colour = state machine state (/state_machine)
//   - Telemetry box: live feed of /pitwall/events (pitwall.event(...) from any node)
//   - Ego control source (joy XOR keyboard) -> /ego/use_keyboard (simple_mux)
//   - Virtual obstacles control: remove opponent, clear static obstacles,
//     opponent drive mode / lidar, injection seam (/vp/inject_mode), opp speed.
class PitwallPanel : public rviz::Panel
{
  Q_OBJECT

public:
  explicit PitwallPanel(QWidget * parent = nullptr);
  void onInitialize() override;

Q_SIGNALS:
  // emitted from ROS callbacks; the (auto/queued) connection moves the widget
  // update onto the GUI thread
  void stateReceived(const QString & state);
  void telemetryReceived(const QString & line);

private Q_SLOTS:
  void onStateUpdate(const QString & state);
  void onTelemetry(const QString & line);
  void onRemoveOpponent();
  void onClearObstacles();
  void onSpeedUp();
  void onSpeedDown();
  void onModeManual();
  void onModePath();
  void onModeFtg();
  void onToggleOppLidar();
  void onSelectOverlay();
  void onSelectMerge();
  void onSelectJoy();
  void onSelectKeyboard();

private:
  void publishSpeedDelta(float delta);
  void publishMode(const char * mode);
  void publishOppLidar(bool on);
  void stateCb(const std_msgs::String::ConstPtr & msg);
  void eventCb(const std_msgs::String::ConstPtr & msg);

  ros::NodeHandle nh_;
  ros::Publisher remove_pub_;
  ros::Publisher clear_obstacles_pub_;
  ros::Publisher speed_pub_;
  ros::Publisher mode_pub_;
  ros::Publisher opp_lidar_pub_;
  ros::Publisher inject_mode_pub_;
  ros::Publisher ego_control_pub_;
  ros::Subscriber state_sub_;
  ros::Subscriber events_sub_;

  QPushButton * opp_lidar_btn_ {nullptr};
  QPushButton * scan_overlay_btn_ {nullptr};
  QPushButton * tracking_merge_btn_ {nullptr};
  QPushButton * joy_src_btn_ {nullptr};
  QPushButton * keyboard_src_btn_ {nullptr};
  QLabel * state_banner_ {nullptr};
  QPlainTextEdit * telemetry_log_ {nullptr};
  QLabel * status_label_ {nullptr};
  double speed_step_ {0.5};
};

}  // namespace pitwall

#endif  // PITWALL_PITWALL_PANEL_HPP_
