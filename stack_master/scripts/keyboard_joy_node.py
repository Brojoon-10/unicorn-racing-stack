#!/usr/bin/env python3
"""keyboard_joy_node (ROS 1) — keyboard -> sensor_msgs/Joy on /joy_keyboard.

simple_mux listens to /joy (physical pad) and /joy_keyboard and honours one of
them, picked with the pitwall panel's Joy / Keyboard buttons (/ego/use_keyboard).
Run it on a machine with a display (e.g. the laptop connected to the car's
master):   rosrun stack_master keyboard_joy_node.py
Needs pynput (pip install pynput); it reads keys globally (any window).

  Up / Down     forward / reverse (while held)
  Left / Right  steer (while held)
  Space         stop
  H / A         human drive / auto drive
  Ctrl+C        quit (in this terminal)
"""
import rospy
from sensor_msgs.msg import Joy

try:
    from pynput import keyboard as kb
except Exception as e:  # noqa: BLE001 — no pynput or no display
    kb = None
    _IMPORT_ERR = e


class KeyboardJoyNode:
    def __init__(self):
        self.pub = rospy.Publisher(rospy.get_param('~joy_topic', '/joy_keyboard'), Joy, queue_size=10)
        self.speed_axis = float(rospy.get_param('~speed_axis', 0.8))
        self.mode = 'human'
        self._held = set()
        self.listener = kb.Listener(on_press=self._on_press, on_release=self._on_release)
        self.listener.start()
        rospy.Timer(rospy.Duration(0.02), self._loop)   # 50 Hz
        print(__doc__)

    def _on_press(self, key):
        self._held.add(key)
        c = getattr(key, 'char', None)
        if c:
            c = c.lower()
            if c == 'h':
                self.mode = 'human'
            elif c == 'a':
                self.mode = 'auto'

    def _on_release(self, key):
        self._held.discard(key)

    def _loop(self, _event):
        held = set(self._held)
        if kb.Key.space in held:
            speed = steer = 0.0
        else:
            speed = self.speed_axis if kb.Key.up in held else -self.speed_axis if kb.Key.down in held else 0.0
            steer = 1.0 if kb.Key.left in held else -1.0 if kb.Key.right in held else 0.0
        msg = Joy()
        msg.header.stamp = rospy.Time.now()
        msg.axes = [0.0, speed, 0.0, steer]                 # simple_mux: axes[1]=speed, axes[3]=steer
        msg.buttons = [0, 0, 0, 0,
                       1 if self.mode == 'human' else 0,    # buttons[4] = human drive
                       1 if self.mode == 'auto' else 0]     # buttons[5] = auto drive
        self.pub.publish(msg)

    def shutdown(self):
        self.listener.stop()


if __name__ == '__main__':
    rospy.init_node('keyboard_joy')
    if kb is None:
        rospy.logfatal('[keyboard_joy] pynput unavailable (%s): pip install pynput, and run with a display',
                       _IMPORT_ERR)
    else:
        node = KeyboardJoyNode()
        rospy.on_shutdown(node.shutdown)
        rospy.spin()
