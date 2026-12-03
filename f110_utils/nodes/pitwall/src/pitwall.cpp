#include "pitwall/pitwall.hpp"

#include <cctype>
#include <cstdlib>
#include <memory>
#include <mutex>
#include <unordered_map>

#include <ros/ros.h>
#include <std_msgs/Float64.h>
#include <std_msgs/String.h>

namespace pitwall
{
namespace
{

struct Impl
{
  std::unique_ptr<ros::NodeHandle> nh;
  std::unordered_map<std::string, ros::Publisher> scalar_pubs;
  ros::Publisher event_pub;
  bool event_pub_ready = false;
  std::mutex mtx;

  ros::NodeHandle * handle()
  {
    if (!ros::isInitialized() || ros::isShuttingDown()) {
      return nullptr;
    }
    if (!nh) {
      nh.reset(new ros::NodeHandle);
    }
    return nh.get();
  }
};

Impl & impl()
{
  static Impl instance;
  return instance;
}

// Topic prefix; override with env PITWALL_TOPIC_PREFIX (e.g. "/_pitwall").
const std::string & prefix()
{
  static const std::string p = [] {
      const char * e = std::getenv("PITWALL_TOPIC_PREFIX");
      std::string v = (e && *e) ? e : "/pitwall";
      while (v.size() > 1 && v.back() == '/') {
        v.pop_back();
      }
      return v;
    }();
  return p;
}

// ROS names allow only [A-Za-z0-9_/]; map everything else (e.g. '.') to '_'.
std::string sanitize(const std::string & key)
{
  std::string s = key;
  for (auto & c : s) {
    if (!(std::isalnum(static_cast<unsigned char>(c)) || c == '_' || c == '/')) {
      c = '_';
    }
  }
  return s;
}

}  // namespace

void log(const std::string & key, double value)
{
  auto & I = impl();
  std::lock_guard<std::mutex> lk(I.mtx);
  ros::NodeHandle * nh = I.handle();
  if (!nh) {
    return;
  }
  auto it = I.scalar_pubs.find(key);
  if (it == I.scalar_pubs.end()) {
    it = I.scalar_pubs.emplace(
      key, nh->advertise<std_msgs::Float64>(prefix() + "/" + sanitize(key), 50)).first;
  }
  if (it->second.getNumSubscribers() == 0) {
    return;
  }
  std_msgs::Float64 m;
  m.data = value;
  it->second.publish(m);
}

void event(const std::string & name)
{
  auto & I = impl();
  std::lock_guard<std::mutex> lk(I.mtx);
  ros::NodeHandle * nh = I.handle();
  if (!nh) {
    return;
  }
  if (!I.event_pub_ready) {
    I.event_pub = nh->advertise<std_msgs::String>(prefix() + "/events", 50);
    I.event_pub_ready = true;
  }
  if (I.event_pub.getNumSubscribers() == 0) {
    return;
  }
  std_msgs::String m;
  m.data = name;
  I.event_pub.publish(m);
}

}  // namespace pitwall
