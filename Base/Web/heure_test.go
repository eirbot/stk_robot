package main

import (
	"testing"
	"time"
)

func TestEcartHeure(t *testing.T) {
	now := time.Date(2026, 12, 7, 20, 0, 0, 0, time.UTC)
	cas := []struct {
		decalage time.Duration
		corriger bool
	}{{0, false}, {29 * time.Second, false}, {-29 * time.Second, false},
		{31 * time.Second, true}, {-31 * time.Second, true}, {48 * time.Hour, true}}
	for _, c := range cas {
		ecart, corr := ecartHeure(now.Add(c.decalage).UnixMilli(), now)
		if corr != c.corriger || ecart != c.decalage {
			t.Errorf("décalage %v : écart %v, corriger %v", c.decalage, ecart, corr)
		}
	}
}

func TestSourceHeure(t *testing.T) {
	if sourceHeureValide("127.0.0.1") || sourceHeureValide("") {
		t.Error("la base elle-même ne doit pas servir de source")
	}
	if !sourceHeureValide("192.168.10.50") {
		t.Error("un PC du LAN doit servir de source")
	}
}
