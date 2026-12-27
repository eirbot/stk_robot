package main

// Fichiers du thème Windows XP. Les originaux de Microsoft ne sont pas dans le dépôt (public) :
// tools/xp_originaux.py les met dans Base/Web/xp_originaux/ (ignoré par git). Servis s'ils sont là,
// sinon le dessin maison (icônes, fond) ou 404 (sons : le navigateur joue alors les siens, clippy.js).

import (
	"os"
	"path/filepath"
	"regexp"

	"github.com/gofiber/fiber/v2"
)

var nomXP = regexp.MustCompile(`^[a-z]+$`)

func setupXPRoutes(app *fiber.App, webDir string) {
	envoyer := func(c *fiber.Ctx, chemins ...string) error {
		for _, p := range chemins {
			if _, err := os.Stat(p); err == nil {
				c.Set("Cache-Control", "public, max-age=3600")
				return c.SendFile(p)
			}
		}
		return c.SendStatus(fiber.StatusNotFound)
	}
	orig, img := filepath.Join(webDir, "xp_originaux"), filepath.Join(webDir, "static")

	app.Get("/xp/icone/:nom", func(c *fiber.Ctx) error {
		nom := c.Params("nom")
		if !nomXP.MatchString(nom) {
			return c.SendStatus(fiber.StatusNotFound)
		}
		return envoyer(c, filepath.Join(orig, "icones", nom+".png"), filepath.Join(img, "icons", "xp", nom+".svg"))
	})
	app.Get("/xp/son/:nom", func(c *fiber.Ctx) error {
		nom := c.Params("nom")
		if !nomXP.MatchString(nom) {
			return c.SendStatus(fiber.StatusNotFound)
		}
		return envoyer(c, filepath.Join(orig, "sons", nom+".wav"))
	})
	app.Get("/xp/fond", func(c *fiber.Ctx) error {
		return envoyer(c, filepath.Join(orig, "fond.jpg"), filepath.Join(img, "img", "xp", "colline.svg"))
	})
}
