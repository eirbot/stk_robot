package main

import (
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"

	"github.com/gofiber/fiber/v2"
)

func TestFichiersXP(t *testing.T) {
	dir := t.TempDir()
	ecrire := func(chemin, contenu string) {
		p := filepath.Join(dir, filepath.FromSlash(chemin))
		os.MkdirAll(filepath.Dir(p), 0o755)
		os.WriteFile(p, []byte(contenu), 0o644)
	}
	ecrire("static/icons/xp/ie.svg", "<svg/>")
	ecrire("static/icons/xp/robot.svg", "<svg/>")
	ecrire("static/img/xp/colline.svg", "<svg/>")
	ecrire("secret.png", "x")
	ecrire("xp_originaux/icones/ie.png", "png")

	app := fiber.New()
	setupXPRoutes(app, dir)
	for url, attendu := range map[string]string{
		"/xp/icone/ie": "image/png", "/xp/icone/robot": "image/svg+xml", "/xp/fond": "image/svg+xml",
		"/xp/icone/absent": "", "/xp/son/ding": "", "/xp/icone/..%2f..%2fsecret": "", "/xp/icone/ie.png": "",
	} {
		r, err := app.Test(httptest.NewRequest("GET", url, nil))
		if err != nil {
			t.Fatal(err)
		}
		if attendu == "" && r.StatusCode != 404 || attendu != "" && (r.StatusCode != 200 || r.Header.Get("Content-Type") != attendu) {
			t.Errorf("%s : %d %s", url, r.StatusCode, r.Header.Get("Content-Type"))
		}
	}
}
