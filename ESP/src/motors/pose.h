// Pose du robot et calculs d'angles, partagés par l'odométrie, le GoTo et le protocole.
// Repère table (cf. CLAUDE.md) : x, y en mm ; theta en degrés, sens trigonométrique,
// normalisé dans ]-180, 180].
#pragma once

#include <cmath>

struct Pose {
  float x_mm = 0.0f;
  float y_mm = 0.0f;
  float theta_deg = 0.0f;
};

// Angle ramené dans ]-180, 180]
inline float normalizeDeg(float deg) {
  float d = std::fmod(deg, 360.0f);
  if (d <= -180.0f) d += 360.0f;
  else if (d > 180.0f) d -= 360.0f;
  return d;
}

// Plus petit angle pour aller de `from` à `to` (to - from ramené dans ]-180, 180])
inline float angleDiffDeg(float to, float from) { return normalizeDeg(to - from); }

// Transformation rigide repère odométrie -> repère table, tenue par la Rasp (Rasp/core/localisation.py,
// « C ») et corrigée par la caméra : rotation de dtheta autour de l'origine, puis translation (dx, dy).
// Identité tant que la Rasp n'a rien envoyé, et après un S (odométrie remise sur la table).
struct Transform {
  float dx_mm = 0.0f;
  float dy_mm = 0.0f;
  float dtheta_deg = 0.0f;
};

// pose_table = t(pose_odo)
inline Pose applyTransform(const Transform& t, const Pose& p) {
  const float r = t.dtheta_deg * 0.017453292519943295f;
  const float c = std::cos(r), s = std::sin(r);
  return {t.dx_mm + c * p.x_mm - s * p.y_mm, t.dy_mm + s * p.x_mm + c * p.y_mm,
          normalizeDeg(p.theta_deg + t.dtheta_deg)};
}
