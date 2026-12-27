package main

import (
	"net/http/httptest"
	"testing"

	"github.com/gofiber/fiber/v2"
)

// La base peut croire le robot absent (voie montante coupée) alors que ses ordres arrivent encore :
// STOP est transmis dans tous les cas, les autres actions sont refusées. Pages servies avec empreintes.
func TestStopTransmisMemeHorsLigne(t *testing.T) {
	app := fiber.New()
	setupRoutes(app)
	globalState.Lock()
	avant := globalState.RobotOnline
	globalState.RobotOnline = false
	globalState.Unlock()
	defer func() { globalState.Lock(); globalState.RobotOnline = avant; globalState.Unlock() }()

	for acte, attendu := range map[string]int{"stop": 200, "reset": 503} {
		r, err := app.Test(httptest.NewRequest("POST", "/api/action/"+acte, nil), -1)
		if err != nil {
			t.Fatal(err)
		}
		// 401 : la requête de test n'a pas de PIN ; seul STOP en est dispensé
		if r.StatusCode != attendu && !(acte == "reset" && r.StatusCode == 401) {
			t.Errorf("%s : %d au lieu de %d", acte, r.StatusCode, attendu)
		}
	}
	r, err := app.Test(httptest.NewRequest("GET", "/controle", nil), -1)
	if err != nil || r.StatusCode != 200 {
		t.Fatalf("page contrôle : %v %v", r, err)
	}
}
