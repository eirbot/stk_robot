package main

// Cache navigateur des fichiers statiques, sans numéro à incrémenter à la main.
//
// Les pages sont servies avec « ?v=<empreinte du contenu> » ajouté à chaque /static/... : le navigateur
// peut alors garder le fichier un an, un fichier modifié change d'adresse. Sans empreinte (ou avec une
// ancienne), le fichier est revalidé à chaque fois (304 s'il n'a pas changé).

import (
	"crypto/sha256"
	"encoding/hex"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"sync"
	"time"

	"github.com/gofiber/fiber/v2"
)

type empreinte struct {
	modif  time.Time
	taille int64
	valeur string
}

var empreintes struct {
	sync.Mutex
	m map[string]empreinte
}

// empreinteFichier renvoie l'empreinte du contenu ("" si illisible), relue quand le fichier change.
func empreinteFichier(chemin string) string {
	info, err := os.Stat(chemin)
	if err != nil || info.IsDir() {
		return ""
	}
	empreintes.Lock()
	e, ok := empreintes.m[chemin]
	empreintes.Unlock()
	if ok && e.modif.Equal(info.ModTime()) && e.taille == info.Size() {
		return e.valeur
	}
	contenu, err := os.ReadFile(chemin)
	if err != nil {
		return ""
	}
	somme := sha256.Sum256(contenu)
	e = empreinte{info.ModTime(), info.Size(), hex.EncodeToString(somme[:5])}
	empreintes.Lock()
	if empreintes.m == nil {
		empreintes.m = map[string]empreinte{}
	}
	empreintes.m[chemin] = e
	empreintes.Unlock()
	return e.valeur
}

// Les polices sont exclues : common.css les demande sans empreinte, elles seraient chargées deux fois.
var lienStatique = regexp.MustCompile(`"(/static/[^"?#]+)(\?v=[^"#]*)?(#[^"]*)?"`)

func ajouterEmpreintes(html []byte, webDir string) []byte {
	return lienStatique.ReplaceAllFunc(html, func(lien []byte) []byte {
		p := lienStatique.FindSubmatch(lien)
		chemin := string(p[1])
		if strings.HasPrefix(chemin, "/static/fonts/") {
			return lien
		}
		v := empreinteFichier(filepath.Join(webDir, filepath.FromSlash(chemin)))
		if v == "" {
			return lien
		}
		return []byte(`"` + chemin + "?v=" + v + string(p[3]) + `"`)
	})
}

// cacheStatique règle Cache-Control selon l'empreinte demandée.
func cacheStatique(webDir string) fiber.Handler {
	return func(c *fiber.Ctx) error {
		chemin := filepath.Clean("/" + c.Path())
		v := c.Query("v")
		err := c.Next()
		if s := c.Response().StatusCode(); s != fiber.StatusOK && s != fiber.StatusNotModified && s != fiber.StatusPartialContent {
			return err
		}
		switch {
		case v != "" && v == empreinteFichier(filepath.Join(webDir, chemin)):
			c.Set("Cache-Control", "public, max-age=31536000, immutable")
		case strings.HasPrefix(chemin, "/static/fonts/"), strings.HasPrefix(chemin, "/static/icons/xp/"):
			c.Set("Cache-Control", "public, max-age=86400")
		default:
			c.Set("Cache-Control", "no-cache")
		}
		return err
	}
}
