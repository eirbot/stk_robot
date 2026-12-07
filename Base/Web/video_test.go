package main

import (
	"testing"
	"time"
)

func TestDecisionVideo(t *testing.T) {
	t0 := time.Date(2026, 12, 7, 22, 0, 0, 0, time.UTC)
	cas := []struct {
		enCours, match, coche bool
		fin                   time.Time
		now                   time.Time
		attendu               string
	}{
		{false, true, true, time.Time{}, t0, "start"},
		{false, true, false, time.Time{}, t0, ""}, // case décochée
		{false, false, true, time.Time{}, t0, ""}, // pas de match
		{true, true, false, time.Time{}, t0, ""},  // décochée en plein match : on continue
		{true, false, true, t0, t0.Add(time.Second), ""},
		{true, false, true, t0, t0.Add(3 * time.Second), "stop"},
	}
	for i, c := range cas {
		if got := decisionVideo(c.enCours, c.match, c.coche, c.fin, c.now); got != c.attendu {
			t.Errorf("cas %d : %q, attendu %q", i, got, c.attendu)
		}
	}
}
