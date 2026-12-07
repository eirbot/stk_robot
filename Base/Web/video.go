package main

// Vidéos du match par la caméra zénithale (Base/Vision/video_match.py) : si la case « Vidéo du match » de
// Debug est cochée (config du robot : video_match), le worker vision enregistre deux vidéos (brute et avec
// l'interface) du début du match à videoApresMatch après sa fin. Fichiers : Base/Vision/videos/.

import (
	"fmt"
	"io"
	"net/http"
	"net/url"
	"time"
)

const videoApresMatch = 3 * time.Second

// decisionVideo : que faire maintenant (pur, testé) : "start", "stop" ou "".
func decisionVideo(enCours, matchEnCours, caseCochee bool, finMatch time.Time, maintenant time.Time) string {
	switch {
	case !enCours && matchEnCours && caseCochee:
		return "start"
	case enCours && !matchEnCours && !finMatch.IsZero() && maintenant.Sub(finMatch) >= videoApresMatch:
		return "stop"
	}
	return ""
}

func commandeVideo(cmd, nom string) error {
	client := http.Client{Timeout: 25 * time.Second} // l'arrêt attend la fin de l'écriture
	q := url.Values{"cmd": {cmd}, "nom": {nom}}
	r, err := client.Get("http://127.0.0.1:8082/api/record?" + q.Encode())
	if err != nil {
		return err
	}
	defer r.Body.Close()
	b, _ := io.ReadAll(r.Body)
	if r.StatusCode != http.StatusOK {
		return fmt.Errorf("worker vision : %d %s", r.StatusCode, b)
	}
	return nil
}

func surveillerVideoMatch() {
	enCours := false
	var finMatch time.Time
	for range time.Tick(250 * time.Millisecond) {
		globalState.Lock()
		match := globalState.MatchRunning
		coche, _ := globalState.Config["video_match"].(bool)
		globalState.Unlock()
		now := time.Now()
		if match || !enCours {
			finMatch = time.Time{}
		} else if finMatch.IsZero() {
			finMatch = now
		}
		switch decisionVideo(enCours, match, coche, finMatch, now) {
		case "start":
			nom := "match_" + now.Format("2006-01-02_15-04-05")
			if err := commandeVideo("start", nom); err != nil {
				fmt.Printf("[VIDEO] Enregistrement impossible : %v\n", err)
				continue
			}
			enCours = true
			fmt.Printf("[VIDEO] Enregistrement du match : %s\n", nom)
		case "stop":
			if err := commandeVideo("stop", ""); err != nil {
				fmt.Printf("[VIDEO] Arrêt : %v\n", err)
			}
			enCours = false
			fmt.Println("[VIDEO] Vidéos du match enregistrées (Base/Vision/videos)")
		}
	}
}
