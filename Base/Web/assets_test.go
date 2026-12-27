package main

import (
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/gofiber/fiber/v2"
)

func TestEmpreintesEtCache(t *testing.T) {
	dir := t.TempDir()
	js := filepath.Join(dir, "static", "js")
	if err := os.MkdirAll(js, 0o755); err != nil {
		t.Fatal(err)
	}
	os.WriteFile(filepath.Join(js, "a.js"), []byte("un"), 0o644)
	page := []byte(`<script src="/static/js/a.js"></script><use href="/static/js/a.js?v=7#x"/><link href="/static/fonts/f.woff2"><img src="/static/absent.png">`)
	html := string(ajouterEmpreintes(page, dir))
	v1 := empreinteFichier(filepath.Join(js, "a.js"))
	for _, attendu := range []string{`"/static/js/a.js?v=` + v1 + `"`, `"/static/js/a.js?v=` + v1 + `#x"`, `"/static/fonts/f.woff2"`, `"/static/absent.png"`} {
		if !strings.Contains(html, attendu) {
			t.Errorf("%s absent de %s", attendu, html)
		}
	}

	app := fiber.New()
	app.Use("/static", cacheStatique(dir))
	app.Static("/static", filepath.Join(dir, "static"))
	cache := func(url string) string {
		r, err := app.Test(httptest.NewRequest("GET", url, nil))
		if err != nil {
			t.Fatal(err)
		}
		return r.Header.Get("Cache-Control")
	}
	if c := cache("/static/js/a.js?v=" + v1); !strings.Contains(c, "immutable") {
		t.Errorf("empreinte juste : %q", c)
	}
	if c := cache("/static/js/a.js?v=7"); c != "no-cache" {
		t.Errorf("ancienne empreinte : %q", c)
	}
	if c := cache("/static/js/a.js"); c != "no-cache" {
		t.Errorf("sans empreinte : %q", c)
	}

	os.WriteFile(filepath.Join(js, "a.js"), []byte("deux !"), 0o644)
	if v2 := empreinteFichier(filepath.Join(js, "a.js")); v2 == v1 || v2 == "" {
		t.Errorf("empreinte inchangée après modification : %q", v2)
	}
}

// Chaque fichier /static cité par une page existe (sinon la page s'affiche à moitié, sans erreur visible).
func TestFichiersDesPages(t *testing.T) {
	pages, _ := filepath.Glob("templates/*.html")
	if len(pages) < 11 {
		t.Fatalf("%d pages", len(pages))
	}
	for _, p := range pages {
		html, _ := os.ReadFile(p)
		for _, m := range lienStatique.FindAllSubmatch(html, -1) {
			if _, err := os.Stat("." + string(m[1])); err != nil {
				t.Errorf("%s : %s introuvable", p, m[1])
			}
		}
	}
}
