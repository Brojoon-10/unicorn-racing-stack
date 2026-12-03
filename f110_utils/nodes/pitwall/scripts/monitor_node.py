#!/usr/bin/env python3
"""pitwall recorder monitor (ROS 1).

Samples the CPU% / RSS of the `rosbag record` process started by record.launch
once a second and logs them through pitwall itself (/pitwall/monitor/*), so the
recorder's cost lands in the same bag as the data. Finds the process by
command-line match via /proc (no psutil dependency).
"""
import glob
import os
import time

import rospy

import pitwall

_CLK = os.sysconf("SC_CLK_TCK")
_PAGE_MB = os.sysconf("SC_PAGE_SIZE") / (1024.0 * 1024.0)


def _find_pids(needle):
    pids = []
    for d in glob.glob("/proc/[0-9]*"):
        try:
            with open(os.path.join(d, "cmdline"), "rb") as f:
                cmd = f.read().replace(b"\x00", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        if needle in cmd and "monitor_node" not in cmd:
            pids.append(int(os.path.basename(d)))
    return pids


def _proc_cpu_rss(pid):
    try:
        with open("/proc/{}/stat".format(pid)) as f:
            parts = f.read().split()
        cpu = int(parts[13]) + int(parts[14])  # utime + stime (ticks)
        with open("/proc/{}/statm".format(pid)) as f:
            rss = int(f.read().split()[1]) * _PAGE_MB
        return cpu, rss
    except (OSError, IndexError, ValueError):
        return None, None


class MonitorNode:
    def __init__(self):
        self._needle = rospy.get_param("~watch_cmdline", "rosbag/record")
        self._last = {}
        rospy.Timer(rospy.Duration(1.0), self._tick)
        rospy.loginfo("pitwall_monitor: watching processes matching '%s'", self._needle)

    def _tick(self, _event):
        now = time.monotonic()
        total_cpu, total_rss = 0.0, 0.0
        for pid in _find_pids(self._needle):
            cpu, rss = _proc_cpu_rss(pid)
            if cpu is None:
                continue
            prev = self._last.get(pid)
            self._last[pid] = (cpu, now)
            if prev and now > prev[1]:
                total_cpu += 100.0 * (cpu - prev[0]) / _CLK / (now - prev[1])
            total_rss += rss
        pitwall.log("monitor/recorder_cpu_percent", total_cpu)
        pitwall.log("monitor/recorder_rss_mb", total_rss)
        pitwall.log("monitor/system_load1", os.getloadavg()[0])


if __name__ == "__main__":
    rospy.init_node("pitwall_monitor")
    MonitorNode()
    rospy.spin()
