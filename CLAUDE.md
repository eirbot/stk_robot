# stk_robot — Eurobot 2027 robot (Eirbot)

Answer in French, short: the result, not the steps. Code comments, UI text, commits and SUIVI.md in French.

## SUIVI.md (project log, huge: never read it whole)
- Session start: `sed -n '1,30p' SUIVI.md` (repo state, newest first), then `grep -n '^- \[ \]' SUIVI.md | cut -c1-160` (open tasks). Past work, trials, decisions: `grep -n -i <topic> SUIVI.md`.
- Task end (mandatory): update the date, "État du dépôt" (pushed? deployed? tried on the robot?), "Fait", "À faire". Essentials only, no git history.

## Map
- `Rasp/`: Python on the robot's Pi 4. `main_robot.py` starts everything; `hardware.py` owns the devices (`hardware.esp`, `.vision`...); `ihm/shared.py` global state; `ihm/zmq_client.py` link to the base; `strat/actions.py` goto/set_pos/symmetry; `strat/strategies/` Blockly output; `interface_deplacement/esp_motors.py` motor serial link; `LiDAR/` avoidance only.
- `Rasp/core/`: pure tested modules. `match_state.py` is the ONLY writer of the match state; `config_store.py` of the config; `frames.py` coordinates; `localisation.py` odometry + camera Kalman; `obstacles.py` LiDAR; `temps_match.py`, `preflight.py`.
- `ESP/`: PlatformIO (`pio ... -d ESP`). `src/motors/` (env `Motor`; protocol in `protocol.h`; only `steppers`, `motion_task`, `link`, `main` touch hardware, the rest is tested in env `native`), `src/actuators/` (env `Actionneurs`).
- `Base/Web/`: Go server (fiber, zmq4), binary `Base/base_stk`. `templates/*.html` + `static/js/`: classic scripts, shared global scope, order set by the template; big pages have a folder (`debug/`, `blockly/`, `controle/`, `map/`). `common.js` and `securite.js` (STOP, stale data) on every page. Themes, Windows desktop: read `docu/THEMES.md` first.
- `Base/Vision/`: `vision_deporte_worker.py` (overhead camera, port 8082), `pose_table.py` (the pose sent to the robot); `vision_deporte/` is a third-party submodule.
- `tools/`: `deploy.sh`, `run_tests.sh`, `robot_sim.py` (real robot code, fake hardware), `*_icons.py` (generate the icons: never edit the SVGs).

## Conventions
- Table frame: x 0..2000 (width), y -1500..1500 mm, theta degrees (0 = x+, 90 = y+). Strategies are written for BLEUE; JAUNE = (y, theta) negated (`actions.py::_apply_sym`). JS: only `robotToThree` / `threeToRobot`.
- The ESP keeps its own odometry frame; the Pi holds odo -> table (`shared.loc`) and converts every GoTo. `robot_pos` is the fused pose.
- STOP must always work: never behind a dialog, a PIN or an online check.
- No manual `?v=`: `assets.go` adds content hashes to `/static/` links.
- The GitHub repo is PUBLIC: no PIN, password or Microsoft asset (`xp_originaux/`).
- Robot `config.json`: change it through the web UI, never `sed` (it was wiped once). Its tuned values exist only on the robot.

## Machines (LAN, often off)
`ssh base` 192.168.10.2 (`~/Documents/stk_robot`, runs `base_stk`, DHCP) ; `ssh robot` 192.168.10.89. Go changed -> `./Base/build.sh` ON the base (glibc); never commit a binary.

## Checks, cheapest first
- `node --check f.js`, `python3 -m py_compile f.py`, `go vet ./... && go test ./...` (in `Base/Web`).
- One Python test: `uv run python -m unittest test/test_x.py`. UI in Chromium: `node --test test/interface.test.mjs` (~30 s). Firmware: `pio test -d ESP -e native`. All: `tools/run_tests.sh [--rapide]`.
- Try the UI: in `Base/`, `STK_NO_VISION=1 STK_HTTP_PORT=18080 ./base_stk`, plus `uv run python tools/robot_sim.py`. Look at it in Chrome.

## Library APIs: check the installed version, don't guess
`grep` the source, then read only the matching lines:
- Firmware: `ESP/.pio/libdeps/<env>/<lib>/` (FastAccelStepper, ESP32Servo, PCF8575); missing in a worktree: use the main checkout.
- Go: `go doc github.com/gofiber/fiber/v2.<Symbol>` (in `Base/Web`).
- Python: `uv run python -c "import cv2; help(cv2.<function>)"` (also numpy, zmq).
Not installed or unclear: official docs on the web.

## Reading cheaply
Grep first, read ranges. Never open: `static/js/vendor/`, `*_compressed.js`, `embedded/`, `compile_commands.json`, `strategies/*.xml`, PDFs, binaries, and `.pio/` or `.venv/` except as above.
