package main

// Vidéos des matchs (Base/Vision/video_match.py) pour la page Replay : liste avec l'heure de la première
// image (<nom>.json) et service des fichiers (Range : la page avance dans la vidéo sans tout télécharger).

import (
	"encoding/json"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"

	"github.com/gofiber/fiber/v2"
)

var nomVideoValide = regexp.MustCompile(`^match_[0-9_-]+_(brut|ui)\.mp4$`)

type infosVideo struct {
	Nom   string  `json:"nom"`
	Debut float64 `json:"debut"` // heure (epoch, s) de la première image
	Web   bool    `json:"web"`   // réencodée en H.264 (lisible par le navigateur)
}

func dossierVideos() string {
	return filepath.Join(findProjectRoot(), "Base", "Vision", "videos")
}

// listerVideos : une entrée par match (<nom>.json), les plus récentes d'abord.
func listerVideos(dossier string) []infosVideo {
	fichiers, _ := filepath.Glob(filepath.Join(dossier, "match_*.json"))
	out := []infosVideo{}
	for _, f := range fichiers {
		b, err := os.ReadFile(f)
		if err != nil {
			continue
		}
		var v infosVideo
		if json.Unmarshal(b, &v) != nil {
			continue
		}
		v.Nom = strings.TrimSuffix(filepath.Base(f), ".json")
		out = append(out, v)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Debut > out[j].Debut })
	return out
}

func setupVideoRoutes(app *fiber.App) {
	app.Get("/api/videos", func(c *fiber.Ctx) error {
		return c.JSON(listerVideos(dossierVideos()))
	})
	app.Get("/api/videos/:nom", func(c *fiber.Ctx) error {
		nom := c.Params("nom")
		if !nomVideoValide.MatchString(nom) {
			return c.Status(400).SendString("nom de vidéo invalide")
		}
		chemin := filepath.Join(dossierVideos(), nom)
		if _, err := os.Stat(chemin); err != nil {
			return c.Status(404).SendString("vidéo introuvable")
		}
		c.Set("Content-Type", "video/mp4")
		return c.SendFile(chemin, false)
	})
}
