package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestListerVideos(t *testing.T) {
	d := t.TempDir()
	os.WriteFile(filepath.Join(d, "match_2026-12-07_22-16-14.json"), []byte(`{"debut": 100.5, "web": true}`), 0o644)
	os.WriteFile(filepath.Join(d, "match_2026-12-08_00-49-46.json"), []byte(`{"debut": 200}`), 0o644)
	os.WriteFile(filepath.Join(d, "autre.json"), []byte(`{}`), 0o644)
	v := listerVideos(d)
	if len(v) != 2 || v[0].Nom != "match_2026-12-08_00-49-46" || v[1].Debut != 100.5 || !v[1].Web {
		t.Fatalf("liste inattendue : %+v", v)
	}
	for nom, ok := range map[string]bool{"match_2026-12-07_22-16-14_ui.mp4": true, "match_x_ui.mp4": false,
		"../match_1_ui.mp4": false, "match_1_brut.mp4": true} {
		if nomVideoValide.MatchString(nom) != ok {
			t.Errorf("%s : %v attendu", nom, ok)
		}
	}
}
