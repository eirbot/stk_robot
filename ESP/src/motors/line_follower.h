// Suivi d'une ligne droite A -> B en vitesse (pure pursuit) : à chaque cycle, le robot vise un
// point de la ligne situé un peu devant lui et suit l'arc de cercle qui y mène. Un écart
// (dérive des roues, correction caméra) est donc rattrapé pendant le trajet.
// Calcul pur (ni moteurs, ni horloge), testable sur PC.
//
//        A ●━━━━━━━━┳━━━━━━━━━━━━━━●━━━━━━━━━━━● B ┄┄┄┄ (ligne prolongée après B)
//          ←── s ──→┊←──── Ld ────→ G, point visé
//                   ┊ e (> 0 : robot à gauche de la ligne, < 0 : à droite)
//                  robot
//
// Utilisation :
//   follower.start(a, b);
//   toutes les MOTION_PERIOD_MS : cmd = follower.update(tablePose(), dt_s); appliquer cmd aux roues ;
//   jusqu'à follower.done().
// Marche arrière (start(a, b, true)) : le robot suit la ligne dos à B. Le calcul est celui d'un robot
// virtuel à la même position, cap retourné de 180°, qui roule en marche avant ; la consigne du vrai robot
// est la même, v changé de signe (omega inchangé : les deux caps tournent ensemble).
// Les rotations sur place (vers la ligne avant, cap final après) se font en dehors de cette classe.
#pragma once

#include "pose.h"

// Consigne de vitesse du robot (cf. kinematics::wheelSpeedsFromTwist)
struct Twist {
  float v_mm_s = 0.0f;
  float omega_deg_s = 0.0f;  // > 0 : sens trigonométrique (vers la gauche)
};

// Position du robot par rapport à la ligne
struct LinePosition {
  float s_mm = 0.0f;  // avancement le long de la ligne depuis A (< 0 avant A, > longueur après B)
  float e_mm = 0.0f;  // écart latéral, > 0 à gauche de la ligne
};

struct LineFollowerParams {
  // Distance de visée : Ld = ld_min + ld_gain * v, plafonnée à ld_max.
  // Petite : retour rapide sur la ligne mais oscillations ; grande : retour doux et lent.
  // 2026-12-14 : 150 / 0,4 s laissait jusqu'à 14 mm d'écart latéral à l'arrivée (dérive à pleine vitesse
  // rattrapée trop lentement) ; 80 / 0,15 s choisi en simulation (dérive +-5°/m, retard fusion 0,15-0,3 s).
  float ld_min_mm = 80.0f;
  float ld_max_mm = 600.0f;
  float ld_gain_s = 0.15f;

  // Intégrale de l'écart, contre une dérive constante (roues de diamètres différents).
  // Instable au-delà de 4 / Ld^3 (3,3e-7 à Ld = 230 mm, pleine vitesse).
  float ki_per_mm3 = 3e-8f;
  float integral_max_mm2 = 20000.0f;

  float v_max_mm_s = 500.0f;  // prudent pour les premiers essais
  float accel_mm_s2 = 450.0f;
  float decel_mm_s2 = 450.0f;

  float end_tolerance_mm = 1.0f;  // ligne finie quand il reste moins que ça à parcourir
};

class LineFollower {
 public:
  explicit LineFollower(const LineFollowerParams& params = LineFollowerParams()) : p_(params) {}

  // Nouvelle ligne de a vers b (leurs caps sont ignorés), robot à l'arrêt ; dir_reversed : en marche arrière.
  // Ligne plus courte que end_tolerance_mm : finie tout de suite.
  void start(const Pose& a, const Pose& b, bool dir_reversed = false);

  // Un cycle : consigne à appliquer depuis la pose réelle (repère table), dt_s après le cycle
  // précédent. Consigne nulle une fois la ligne finie.
  Twist update(const Pose& pose, float dt_s);

  bool done() const { return done_; }

  // --- Étapes du calcul de update(), publiques pour être testées une par une ---

  // Projection du robot sur la ligne
  LinePosition locate(const Pose& pose) const;

  // Distance de visée Ld (mm) à la vitesse v
  float lookaheadMm(float v_mm_s) const;

  // Angle alpha (degrés, ]-180, 180]) entre l'avant du robot et le point visé G,
  // situé à ld_mm devant le projeté du robot. > 0 : G est à gauche.
  float targetAngleDeg(const Pose& pose, const LinePosition& pos, float ld_mm) const;

  // Courbure (1/mm, > 0 vers la gauche) de l'arc qui mène à G, sans l'intégrale
  float curvature(float alpha_deg, const LinePosition& pos, float ld_mm) const;

  // Vitesse du cycle (mm/s) : rampe d'accélération depuis v_mm_s_, v_max, freinage pour
  // s'arrêter en B, ralenti si le robot est mal orienté
  float speed(float s_mm, float alpha_deg, float dt_s) const;

 private:
  LineFollowerParams p_;

  // Ligne, calculée une fois dans start()
  Pose a_;
  float tx_ = 1.0f;  // vecteur unitaire de A vers B
  float ty_ = 0.0f;
  float length_mm_ = 0.0f;
  bool dir_reversed_ = false;  // le robot recule le long de la ligne (B derrière lui)

  // État gardé d'un cycle à l'autre
  float v_mm_s_ = 0.0f;         // vitesse du cycle précédent
  float integral_mm2_ = 0.0f;   // somme de e * distance parcourue
  bool done_ = true;
};
