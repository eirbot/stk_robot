#include "line_follower.h"

#include "config.h"

#include <algorithm>
#include <cmath>

namespace {
constexpr float RAD_TO_DEG_F = 180.0f / config::PI_F;
constexpr float DEG_TO_RAD_F = config::PI_F / 180.0f;
}  // namespace


void LineFollower::start(const Pose& a, const Pose& b, bool dir_reversed) {
  a_ = a;
  dir_reversed_ = dir_reversed;

  const float dx = b.x_mm - a.x_mm;
  const float dy = b.y_mm - a.y_mm;
  
  length_mm_ = std::hypot(dx,dy);
  
  v_mm_s_ = 0.0f;
  integral_mm2_ = 0.0f;

  done_ = length_mm_ < p_.end_tolerance_mm;
  if (done_) return;

  tx_ = dx / length_mm_; 
  ty_ = dy / length_mm_;
}

LinePosition LineFollower::locate(const Pose& pose) const{
  LinePosition line_pose;
  
  const float dx = pose.x_mm - a_.x_mm;
  const float dy = pose.y_mm - a_.y_mm;

  line_pose.e_mm = -dx * ty_ + dy * tx_;
  line_pose.s_mm = dx * tx_ + dy * ty_;

  return line_pose;
}

float LineFollower::lookaheadMm(float v_mm_s) const{
  return std::min(p_.ld_min_mm + p_.ld_gain_s * std::fabs(v_mm_s), p_.ld_max_mm);
}

float LineFollower::targetAngleDeg(const Pose& pose, const LinePosition& pos, float ld_mm) const{
  const float x_g = a_.x_mm + (pos.s_mm + ld_mm)* tx_;
  const float y_g = a_.y_mm + (pos.s_mm + ld_mm)* ty_;

  const float heading_deg = std::atan2(y_g - pose.y_mm, x_g - pose.x_mm) * RAD_TO_DEG_F;

  return angleDiffDeg(heading_deg, pose.theta_deg);
}

float LineFollower::curvature(float alpha_deg, const LinePosition& pos, float ld_mm) const{
  const float D = std::hypot(pos.e_mm, ld_mm);
  return 2 * std::sin(alpha_deg * DEG_TO_RAD_F) / D;
}

float LineFollower::speed(float s_mm, float alpha_deg, float dt_s) const{
  const float dist_remain_mm = length_mm_ - s_mm;

  if(dist_remain_mm <= 0) return 0.0f;  

  const float rampe = v_mm_s_ + p_.accel_mm_s2 * dt_s;
  const float decel = std::sqrt(2 * p_.decel_mm_s2 * dist_remain_mm);
  const float coeff = std::max(std::cos(alpha_deg * DEG_TO_RAD_F), 0.2f);  

  return std::min({rampe, decel * coeff, p_.v_max_mm_s * coeff}) ;
}

Twist LineFollower::update(const Pose& pose, float dt_s){
  Twist cmd = {0.0f, 0.0f};
  if(done_) return cmd;

  Pose virtual_pose = pose;
  if(dir_reversed_){
    virtual_pose.theta_deg = normalizeDeg(pose.theta_deg + 180.0f);
  }

  LinePosition pos = locate(virtual_pose);

  if(length_mm_ - pos.s_mm <= p_.end_tolerance_mm){
    cmd = {0.0f, 0.0f};
    done_ = true;
    return cmd;
  }
  
  float ld_mm = lookaheadMm(v_mm_s_);
  float alpha_deg = targetAngleDeg(virtual_pose, pos, ld_mm);
  float v_mm_s = speed(pos.s_mm, alpha_deg, dt_s);
  integral_mm2_ = std::clamp(integral_mm2_ + pos.e_mm * v_mm_s * dt_s, -p_.integral_max_mm2, p_.integral_max_mm2);
  float k = curvature(alpha_deg, pos, ld_mm) - p_.ki_per_mm3 * integral_mm2_;

  v_mm_s_ = v_mm_s;
  cmd.omega_deg_s = v_mm_s_ * k * RAD_TO_DEG_F;
  cmd.v_mm_s = (dir_reversed_) ? -v_mm_s_ : v_mm_s_;

  return cmd;
}