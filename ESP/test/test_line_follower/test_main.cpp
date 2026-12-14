// Tests sur PC de src/motors/line_follower : pio test -e native
// Chaque étape du calcul séparément (valeurs vérifiées à la main), puis le suivi complet sur un robot
// simulé (commande (v, omega) intégrée, dérive des roues en option).
#include <unity.h>

#include <algorithm>
#include <cmath>

#include "motors/config.h"
#include "motors/line_follower.h"

void setUp() {}
void tearDown() {}

static constexpr float DT_S = config::MOTION_PERIOD_MS / 1000.0f;
static constexpr float DEG = config::PI_F / 180.0f;

static Pose pose(float x, float y, float theta = 0.0f) {
  Pose p;
  p.x_mm = x;
  p.y_mm = y;
  p.theta_deg = theta;
  return p;
}

// Réglage du TD (Ld 150 + 0,4 s, plafond 600, sans intégrale) : valeurs attendues calculées avec
static LineFollowerParams paramsTd() {
  LineFollowerParams p;
  p.ld_min_mm = 150.0f;
  p.ld_max_mm = 600.0f;
  p.ld_gain_s = 0.4f;
  p.ki_per_mm3 = 0.0f;
  return p;
}

static LinePosition position(float s, float e) {
  LinePosition p;
  p.s_mm = s;
  p.e_mm = e;
  return p;
}

// Robot simulé : applique la consigne pendant DT_S. derive_deg_par_m : le robot vire tout seul
// (roues de diamètres différents), sans que la pose qu'il donne au suivi le sache d'avance.
struct Robot {
  Pose p;
  float derive_deg_par_m = 0.0f;
  float max_ecart_mm = 0.0f;   // |e| max (ligne horizontale y = y_ligne)
  float y_ligne = 0.0f;

  void step(const Twist& c) {
    const float d = c.v_mm_s * DT_S;   // < 0 en marche arrière
    p.theta_deg = normalizeDeg(p.theta_deg + c.omega_deg_s * DT_S + derive_deg_par_m * std::fabs(d) / 1000.0f);
    p.x_mm += d * std::cos(p.theta_deg * DEG);
    p.y_mm += d * std::sin(p.theta_deg * DEG);
    max_ecart_mm = std::max(max_ecart_mm, std::fabs(p.y_mm - y_ligne));
  }
};

// Suit la ligne jusqu'à done() ; renvoie le temps (s), ou -1 si pas fini en max_s
static float run(LineFollower& f, Robot& r, float max_s = 20.0f) {
  float t = 0.0f;
  while (!f.done() && t < max_s) {
    r.step(f.update(r.p, DT_S));
    t += DT_S;
  }
  return f.done() ? t : -1.0f;
}

// --- start ------------------------------------------------------------------------------

void test_avant_start_rien_ne_bouge() {
  LineFollower f;
  TEST_ASSERT_TRUE(f.done());
  const Twist c = f.update(pose(0, 0), DT_S);
  TEST_ASSERT_EQUAL_FLOAT(0.0f, c.v_mm_s);
  TEST_ASSERT_EQUAL_FLOAT(0.0f, c.omega_deg_s);
}

void test_ligne_trop_courte_finie_tout_de_suite() {
  LineFollower f;
  f.start(pose(100, 100), pose(100, 100));   // A = B : pas de division par zéro
  TEST_ASSERT_TRUE(f.done());
  f.start(pose(0, 0), pose(0.5f, 0));         // < end_tolerance_mm (1)
  TEST_ASSERT_TRUE(f.done());
  f.start(pose(0, 0), pose(2, 0));            // petite correction du recalage fin : suivie
  TEST_ASSERT_FALSE(f.done());
  f.start(pose(0, 0), pose(1000, 0));
  TEST_ASSERT_FALSE(f.done());
}

// --- locate -----------------------------------------------------------------------------

void test_locate() {
  LineFollower f;
  f.start(pose(0, 0), pose(1000, 0));
  LinePosition p = f.locate(pose(200, 50));
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 200.0f, p.s_mm);
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 50.0f, p.e_mm);     // à gauche : e > 0
  p = f.locate(pose(200, -50));
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, -50.0f, p.e_mm);    // à droite : e < 0
  p = f.locate(pose(-30, 0));
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, -30.0f, p.s_mm);    // avant A
}

void test_locate_arrivee_du_match() {
  // 1er GoTo du match du 2026-12-08 : vers Y-, arrivé 122 mm à côté
  LineFollower f;
  f.start(pose(1000, 1300), pose(1000, -250));
  const LinePosition p = f.locate(pose(1122, -247));
  TEST_ASSERT_FLOAT_WITHIN(1e-2f, 1547.0f, p.s_mm);
  TEST_ASSERT_FLOAT_WITHIN(1e-2f, 122.0f, p.e_mm);    // vers Y-, la gauche est X+
}

void test_locate_diagonale() {
  LineFollower f;
  f.start(pose(100, 100), pose(400, 500));            // direction (0,6 ; 0,8)
  const LinePosition p = f.locate(pose(100, 200));
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 80.0f, p.s_mm);
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 60.0f, p.e_mm);
}

// --- lookaheadMm ------------------------------------------------------------------------

void test_lookahead() {
  LineFollower f(paramsTd());
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 150.0f, f.lookaheadMm(0));
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 350.0f, f.lookaheadMm(500));
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 350.0f, f.lookaheadMm(-500));
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 600.0f, f.lookaheadMm(2000));   // plafond
}

// --- targetAngleDeg ---------------------------------------------------------------------

void test_angle_vers_le_point_vise() {
  LineFollower f;
  f.start(pose(0, 0), pose(1000, 0));
  const Pose gauche = pose(200, 50), droite = pose(200, -50), tourne = pose(200, 0, 10);
  TEST_ASSERT_FLOAT_WITHIN(0.01f, -18.43f, f.targetAngleDeg(gauche, f.locate(gauche), 150));
  TEST_ASSERT_FLOAT_WITHIN(0.01f, 18.43f, f.targetAngleDeg(droite, f.locate(droite), 150));
  TEST_ASSERT_FLOAT_WITHIN(0.01f, -10.0f, f.targetAngleDeg(tourne, f.locate(tourne), 150));
}

void test_angle_passe_par_180() {
  // Ligne vers X- : caps autour de ±180°, l'écart doit rester petit
  LineFollower f;
  f.start(pose(1000, 0), pose(0, 0));
  const Pose a = pose(800, 0, -170), b = pose(800, 0, 170);
  TEST_ASSERT_FLOAT_WITHIN(0.01f, -10.0f, f.targetAngleDeg(a, f.locate(a), 150));
  TEST_ASSERT_FLOAT_WITHIN(0.01f, 10.0f, f.targetAngleDeg(b, f.locate(b), 150));
}

void test_point_vise_au_dela_de_b() {
  // À 10 mm de B, sur la ligne et dans l'axe : le robot ne pivote pas vers B
  LineFollower f;
  f.start(pose(0, 0), pose(1000, 0));
  const Pose p = pose(990, 0);
  TEST_ASSERT_FLOAT_WITHIN(0.01f, 0.0f, f.targetAngleDeg(p, f.locate(p), 150));
}

// --- curvature --------------------------------------------------------------------------

void test_courbure() {
  LineFollower f;
  TEST_ASSERT_FLOAT_WITHIN(1e-6f, -0.004f, f.curvature(-18.4349f, position(200, 50), 150));  // rayon 250 mm
  TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.004f, f.curvature(18.4349f, position(200, -50), 150));
  TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.0f, f.curvature(0, position(200, 0), 150));
  TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.01f, f.curvature(90, position(200, 0), 200));
}

// --- speed ------------------------------------------------------------------------------

void test_vitesse() {
  LineFollower f;
  f.start(pose(0, 0), pose(1000, 0));   // vitesse précédente 0
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 2.25f, f.speed(200, 0, DT_S));      // rampe
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 2.25f, f.speed(200, 60, DT_S));     // rampe, non réduite par cos
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 2.25f, f.speed(0, 0, DT_S));        // démarre pile sur A
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 2.25f, f.speed(-5, 0, DT_S));       // ou un peu derrière
  TEST_ASSERT_FLOAT_WITHIN(1e-2f, 500.0f, f.speed(200, 0, 10));       // v_max (dt grand : pas de rampe)
  TEST_ASSERT_FLOAT_WITHIN(1e-2f, 250.0f, f.speed(200, 60, 10));      // v_max x cos 60°
  TEST_ASSERT_FLOAT_WITHIN(1e-2f, 100.0f, f.speed(200, 120, 10));     // v_max x 0,2 (plancher)
  TEST_ASSERT_FLOAT_WITHIN(1e-2f, 300.0f, f.speed(900, 0, 10));       // freinage : 100 mm avant B
  TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.0f, f.speed(1100, 0, 10));        // B dépassé
}

// --- update -----------------------------------------------------------------------------

void test_premier_cycle() {
  LineFollower f(paramsTd());
  f.start(pose(0, 0), pose(1000, 0));
  const Twist c = f.update(pose(200, 50), DT_S);
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 2.25f, c.v_mm_s);
  TEST_ASSERT_FLOAT_WITHIN(0.01f, -0.516f, c.omega_deg_s);   // à gauche de la ligne : tourne à droite
}

void test_ligne_droite_parfaite() {
  LineFollower f;
  f.start(pose(0, 0), pose(1000, 0));
  Robot r{pose(0, 0)};
  TEST_ASSERT_TRUE(run(f, r) > 0);
  TEST_ASSERT_FLOAT_WITHIN(5.0f, 1000.0f, r.p.x_mm);   // arrêt à end_tolerance + freinage près
  TEST_ASSERT_FLOAT_WITHIN(0.5f, 0.0f, r.p.y_mm);
  TEST_ASSERT_FLOAT_WITHIN(0.1f, 0.0f, r.p.theta_deg);
  const Twist c = f.update(r.p, DT_S);                 // fini : consigne nulle
  TEST_ASSERT_EQUAL_FLOAT(0.0f, c.v_mm_s);
}

void test_rattrape_la_derive_des_roues() {
  // Trajet du match (1,55 m) à 1 m/s avec 3°/m de dérive : le GoTo arrivait 122 mm à côté
  LineFollowerParams params;
  params.v_max_mm_s = 1000.0f;
  LineFollower f(params);
  f.start(pose(0, 0), pose(1550, 0));
  Robot r{pose(0, 0)};
  r.derive_deg_par_m = 3.0f;
  const float t = run(f, r);
  TEST_ASSERT_TRUE(t > 0 && t < 5.0f);
  TEST_ASSERT_TRUE(r.max_ecart_mm < 8.0f);
  TEST_ASSERT_FLOAT_WITHIN(8.0f, 0.0f, r.p.y_mm);
  TEST_ASSERT_FLOAT_WITHIN(1.0f, 0.0f, r.p.theta_deg);
}

void test_depart_de_travers() {
  // 100 mm à gauche de la ligne, cap +20° : revient sur la ligne sans se traîner
  LineFollower f;
  f.start(pose(0, 0), pose(1500, 0));
  Robot r{pose(0, 100, 20)};
  const float t = run(f, r);
  TEST_ASSERT_TRUE(t > 0 && t < 6.0f);
  TEST_ASSERT_FLOAT_WITHIN(5.0f, 0.0f, r.p.y_mm);
  TEST_ASSERT_FLOAT_WITHIN(1.0f, 0.0f, r.p.theta_deg);
}

void test_integrale_cumulee_puis_bornee() {
  // Écart qu'on ne rattrape pas (le robot ne bouge pas) : l'intégrale s'accumule cycle après cycle, puis
  // plafonne à integral_max_mm2 (sinon elle grandirait sans fin)
  LineFollowerParams params;
  params.ki_per_mm3 = 1e-8f;
  LineFollower f(params);
  f.start(pose(0, 0), pose(10000, 0));
  const Pose p = pose(100, 300);   // 300 mm à gauche
  Twist c;
  for (int i = 0; i < 20000; i++) c = f.update(p, DT_S);
  const LinePosition pos = f.locate(p);
  const float ld = f.lookaheadMm(c.v_mm_s);
  const float k_pure_pursuit = f.curvature(f.targetAngleDeg(p, pos, ld), pos, ld);
  const float k = c.omega_deg_s * DEG / c.v_mm_s;
  // Robot à gauche : intégrale > 0, au plafond -> courbure diminuée de ki x integral_max = 2e-4 /mm
  TEST_ASSERT_FLOAT_WITHIN(1e-6f, k_pure_pursuit - params.ki_per_mm3 * params.integral_max_mm2, k);
}

void test_fin_mesuree_le_long_de_la_ligne() {
  // 100 mm avant B mais très à côté : la distance à A (hypot) vaut presque la longueur, pas l'avancement
  LineFollower f;
  f.start(pose(0, 0), pose(1000, 0));
  f.update(pose(900, 436), DT_S);
  TEST_ASSERT_FALSE(f.done());
  f.update(pose(999.5f, 436), DT_S);  // 0,5 mm avant B le long de la ligne : fini, même à côté
  TEST_ASSERT_TRUE(f.done());
}

void test_petite_correction_au_mm() {
  // Correction de 5 mm du recalage fin, facteur de vitesse 0,5 : finit à moins de 1 mm de B
  LineFollowerParams params;
  params.v_max_mm_s *= 0.5f;
  params.accel_mm_s2 *= 0.5f;
  params.decel_mm_s2 *= 0.5f;
  LineFollower f(params);
  f.start(pose(0, 0), pose(5, 0));
  Robot r{pose(0, 0)};
  TEST_ASSERT_TRUE(run(f, r) > 0);
  TEST_ASSERT_FLOAT_WITHIN(1.0f, 5.0f, r.p.x_mm);
}

void test_enchainement_de_lignes() {
  // L'objet sert pour plusieurs lignes : start() remet vitesse et intégrale à zéro
  LineFollower f;
  f.start(pose(0, 0), pose(500, 0));
  Robot r{pose(0, 0)};
  TEST_ASSERT_TRUE(run(f, r) > 0);
  f.start(pose(500, 0), pose(1000, 0));
  TEST_ASSERT_FALSE(f.done());
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 2.25f, f.update(r.p, DT_S).v_mm_s);   // repart de 0
}

// --- Marche arrière ------------------------------------------------------------------------

void test_marche_arriere_premier_cycle() {
  // Même situation que test_premier_cycle, robot retourné (dos à B) : v change de signe, omega non
  LineFollower f(paramsTd());
  f.start(pose(0, 0), pose(1000, 0), true);
  const Twist c = f.update(pose(200, 50, 180), DT_S);
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, -2.25f, c.v_mm_s);
  TEST_ASSERT_FLOAT_WITHIN(0.01f, -0.516f, c.omega_deg_s);
}

void test_marche_arriere_rattrape_la_derive() {
  LineFollowerParams params;
  params.v_max_mm_s = 1000.0f;
  LineFollower f(params);
  f.start(pose(0, 0), pose(1550, 0), true);
  Robot r{pose(0, 0, 180)};
  r.derive_deg_par_m = 3.0f;
  const float t = run(f, r);
  TEST_ASSERT_TRUE(t > 0 && t < 5.0f);          // pas bloqué : la rampe repart bien de la vitesse positive
  TEST_ASSERT_TRUE(r.max_ecart_mm < 8.0f);
  TEST_ASSERT_FLOAT_WITHIN(5.0f, 1550.0f, r.p.x_mm);
  TEST_ASSERT_FLOAT_WITHIN(1.0f, 0.0f, angleDiffDeg(180.0f, r.p.theta_deg));   // toujours dos à B
}

void test_marche_arriere_depart_de_travers() {
  // 100 mm à gauche, l'arrière tourné de 20° vers la gauche : revient sur la ligne
  LineFollower f;
  f.start(pose(0, 0), pose(1500, 0), true);
  Robot r{pose(0, 100, -160)};
  const float t = run(f, r);
  TEST_ASSERT_TRUE(t > 0 && t < 6.0f);
  TEST_ASSERT_FLOAT_WITHIN(5.0f, 0.0f, r.p.y_mm);
  TEST_ASSERT_FLOAT_WITHIN(1.0f, 0.0f, angleDiffDeg(180.0f, r.p.theta_deg));
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_avant_start_rien_ne_bouge);
  RUN_TEST(test_ligne_trop_courte_finie_tout_de_suite);
  RUN_TEST(test_locate);
  RUN_TEST(test_locate_arrivee_du_match);
  RUN_TEST(test_locate_diagonale);
  RUN_TEST(test_lookahead);
  RUN_TEST(test_angle_vers_le_point_vise);
  RUN_TEST(test_angle_passe_par_180);
  RUN_TEST(test_point_vise_au_dela_de_b);
  RUN_TEST(test_courbure);
  RUN_TEST(test_vitesse);
  RUN_TEST(test_premier_cycle);
  RUN_TEST(test_ligne_droite_parfaite);
  RUN_TEST(test_rattrape_la_derive_des_roues);
  RUN_TEST(test_depart_de_travers);
  RUN_TEST(test_integrale_cumulee_puis_bornee);
  RUN_TEST(test_fin_mesuree_le_long_de_la_ligne);
  RUN_TEST(test_petite_correction_au_mm);
  RUN_TEST(test_enchainement_de_lignes);
  RUN_TEST(test_marche_arriere_premier_cycle);
  RUN_TEST(test_marche_arriere_rattrape_la_derive);
  RUN_TEST(test_marche_arriere_depart_de_travers);
  return UNITY_END();
}
