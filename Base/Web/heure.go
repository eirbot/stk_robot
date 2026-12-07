package main

// Horloge de la base et du robot : ni internet ni pile RTC valable sur la base (RTC en 2023 au démarrage).
// Chaque page de l'IHM (theme.js) envoie l'heure du navigateur : POST /api/heure {"ms": epoch ms}.
// Écart > 30 s : la base se remet à l'heure par sudo /usr/local/sbin/stk_heure (installé par
// install_service.sh), puis l'envoie au robot (message "heure", Rasp/ihm/zmq_client.py), qui fait
// pareil hors match ; renvoyée toutes les 30 s (le robot ignore un écart <= 30 s).
// L'écran du robot n'est pas pris comme source (son horloge est celle du robot).
// POST sans PIN (cf. pinFreeRoutes) : la page n'est pas encore connectée au moment de l'envoi.

import (
	"fmt"
	"net"
	"os/exec"
	"strconv"
	"sync"
	"time"

	"github.com/gofiber/fiber/v2"
)

const (
	heureEcartMax   = 30 * time.Second
	heureScript     = "/usr/local/sbin/stk_heure"
	heureMinimaleMs = 1767225600000 // 2026-01-01 : en dessous, l'horloge du navigateur est fausse
)

var heureEtat struct {
	sync.Mutex
	fiable       bool      // l'heure de la base vient d'un navigateur depuis le démarrage
	dernierEssai time.Time // une remise à l'heure par 10 s au plus
}

// ecartHeure : écart navigateur - base, et s'il faut corriger. Pur, testé.
func ecartHeure(msNavigateur int64, maintenant time.Time) (time.Duration, bool) {
	ecart := time.UnixMilli(msNavigateur).Sub(maintenant)
	return ecart, ecart > heureEcartMax || ecart < -heureEcartMax
}

func sourceHeureValide(ip string) bool {
	p := net.ParseIP(ip)
	return p != nil && !p.IsLoopback() && ip != resolveRaspIP()
}

// envoyerHeureAuRobot : le robot se remet à l'heure de la base (si elle est fiable).
func envoyerHeureAuRobot() {
	heureEtat.Lock()
	ok := heureEtat.fiable
	heureEtat.Unlock()
	if ok {
		envoyerAuRobot("heure", map[string]int64{"ms": time.Now().UnixMilli()})
	}
}

func setupHeureRoutes(app *fiber.App) {
	// Renvoi périodique : le message envoyé quand le robot revient en ligne peut se perdre (abonnement ZMQ
	// pas encore établi au redémarrage du robot : 3 min d'écart constatées le 2026-12-07)
	go func() {
		for range time.Tick(30 * time.Second) {
			if robotIsOnline() {
				envoyerHeureAuRobot()
			}
		}
	}()
	app.Post("/api/heure", func(c *fiber.Ctx) error {
		var body struct {
			Ms int64 `json:"ms"`
		}
		if err := c.BodyParser(&body); err != nil || body.Ms < heureMinimaleMs {
			return c.Status(400).JSON(fiber.Map{"status": "error"})
		}
		if !sourceHeureValide(c.IP()) {
			return c.JSON(fiber.Map{"status": "ignore"})
		}
		ecart, corriger := ecartHeure(body.Ms, time.Now())
		heureEtat.Lock()
		if corriger && time.Since(heureEtat.dernierEssai) < 10*time.Second {
			heureEtat.Unlock()
			return c.JSON(fiber.Map{"status": "attente"})
		}
		heureEtat.dernierEssai = time.Now()
		heureEtat.Unlock()

		if corriger {
			// le navigateur a mesuré body.Ms un peu avant : la requête prend quelques ms, négligeable
			sec := strconv.FormatInt(body.Ms/1000, 10)
			out, err := exec.Command("sudo", "-n", heureScript, sec).CombinedOutput()
			if err != nil {
				fmt.Printf("[HEURE] Remise à l'heure impossible (%v) : %s\n", err, out)
				return c.JSON(fiber.Map{"status": "error", "ecart_s": ecart.Seconds()})
			}
			fmt.Printf("[HEURE] Base remise à l'heure (écart %.0f s, source %s)\n", ecart.Seconds(), c.IP())
		}
		heureEtat.Lock()
		dejaFiable := heureEtat.fiable
		heureEtat.fiable = true
		heureEtat.Unlock()
		if corriger || !dejaFiable {
			envoyerHeureAuRobot()
		}
		return c.JSON(fiber.Map{"status": "ok", "ecart_s": ecart.Seconds(), "corrige": corriger})
	})
}
