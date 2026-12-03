#!/usr/bin/env python3
"""Virtual opponent driver with the speed set as a RATIO of the raceline speed.

Extends virtual_perception's OpponentController (submodule race_utils/unicorn_gym,
left untouched) and is launched in its place by sim_low_level.launch.xml.

  speed_mode = ratio (default): in Path mode the opponent drives
                                raceline vx (= the ego's target speed) x speed_ratio
  speed_mode = abs            : original behaviour, min(raceline vx, max_speed cap)

The pitwall panel's "Opp speed - / +" buttons (/sim/opp_speed_delta) change the
ratio by +-ratio_step in ratio mode, and the m/s cap in abs mode. Every change is
shown next to the buttons (/sim/opp_speed_setting, latched) and in the Telemetry
box. Manual / FTG modes are unchanged.
"""
import rclpy
from rclpy.qos import QoSProfile, DurabilityPolicy
from std_msgs.msg import String
import pitwall
from virtual_perception.opponent_controller import OpponentController


class RatioOpponentController(OpponentController):
    def __init__(self):
        super().__init__()
        self.declare_parameter('speed_mode', 'ratio')    # ratio | abs
        self.declare_parameter('speed_ratio', 0.6)       # x raceline speed
        self.declare_parameter('ratio_step', 0.05)       # per panel +/- click
        self.speed_mode = str(self.get_parameter('speed_mode').value)
        self.speed_ratio = float(self.get_parameter('speed_ratio').value)
        self.ratio_step = float(self.get_parameter('ratio_step').value)
        if self.speed_mode not in ('ratio', 'abs'):
            self.get_logger().warn(f"speed_mode '{self.speed_mode}' unknown -> ratio")
            self.speed_mode = 'ratio'
        pitwall.init(self)
        # current setting for the pitwall panel ("x0.80" / "2.0 m/s"); latched so a
        # panel that starts later still gets it
        qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self._setting_pub = self.create_publisher(String, '/sim/opp_speed_setting', qos)
        self._publish_setting()
        self.get_logger().info(f'[OpponentController] speed: {self._speed_text()}')

    def _speed_text(self):
        if self.speed_mode == 'ratio':
            return f'x{self.speed_ratio:.2f} of raceline speed'
        return f'cap {self.max_speed:.1f} m/s'

    def _publish_setting(self):
        short = (f'x{self.speed_ratio:.2f}' if self.speed_mode == 'ratio'
                 else f'{self.max_speed:.1f} m/s')
        self._setting_pub.publish(String(data=short))

    # panel "Opp speed - / +"
    def _speed_cb(self, msg):
        if self.speed_mode == 'ratio':
            step = self.ratio_step if msg.data > 0 else -self.ratio_step
            self.speed_ratio = round(min(1.5, max(0.05, self.speed_ratio + step)), 2)
        else:
            super()._speed_cb(msg)
        self._publish_setting()
        self.get_logger().info(f'[OpponentController] speed: {self._speed_text()}')
        pitwall.event(f'opp speed {self._speed_text()}')

    # Path mode: same pure pursuit, speed = raceline speed x ratio
    def _pure_pursuit(self):
        if self.speed_mode != 'ratio' or self.path_speeds is None:
            return super()._pure_pursuit()
        cap = self.max_speed
        self.max_speed = float('inf')       # take the raw raceline speed from the parent
        try:
            speed, steer = super()._pure_pursuit()
        finally:
            self.max_speed = cap
        return speed * self.speed_ratio, steer


def main(args=None):
    rclpy.init(args=args)
    node = RatioOpponentController()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
