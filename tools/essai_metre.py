#!/usr/bin/env python3
"""Essai d'un mètre : odométrie brute (journal du robot) contre caméra (pose_table, base 8082).
La caméra sert de référence (validée au réglet à 0,1 % près le 2026-12-05). Hors match, PIN 2023.
usage : tools/essai_metre.py x0 y0 th x1 y1 th vitesse [--recaler]
    ex. tools/essai_metre.py 1000 -600 90 1000 400 90 0.5 --recaler"""
import json, math, statistics as st, subprocess, sys, time, urllib.request, http.cookiejar

B = "http://stk.eirbot:8080"
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))


def post(path, data):
    req = urllib.request.Request(B + path, json.dumps(data).encode(), {"Content-Type": "application/json"})
    return op.open(req, timeout=5).read().decode()


def state():
    return json.loads(op.open(B + "/api/state", timeout=5).read())


def ssh(host, cmd):
    return subprocess.run(["ssh", host, cmd], capture_output=True, text=True, timeout=30).stdout


def camera():
    out = ssh("base", "for i in $(seq 15); do curl -s -m 2 localhost:8082/api/status; echo; sleep 0.12; done")
    poses = [json.loads(l)["table"] for l in out.splitlines() if l.strip()]
    poses = [p for p in poses if p]
    return tuple(st.median(c) for c in zip(*poses)), len(poses)


def odo():
    l = ssh("robot", 'cd ~/Documents/robot_stk/logs/localisation && grep "^o" $(ls -t | head -1) | tail -1')
    _, t, x, y, th = l.strip().split(",")
    return float(x), float(y), float(th)


def attendre_arret(t_max=30):
    time.sleep(1.0)
    prev, stable = None, 0
    t0 = time.time()
    while time.time() - t0 < t_max:
        t = state()["telemetry"]
        cur = (round(t["x"]), round(t["y"]), round(t["theta"], 1))
        stable = stable + 1 if cur == prev else 0
        prev = cur
        if stable >= 4:
            return
        time.sleep(0.3)


def goto(x, y, th, v):
    post("/api/goto", {"x": x, "y": y, "theta": th, "vitesse": v})
    attendre_arret()
    time.sleep(1.5)


def main():
    a = sys.argv[1:]
    x0, y0, t0, x1, y1, t1, v = map(float, a[:7])
    post("/api/login", {"pin": "2023"})
    if "--recaler" in a:
        post("/api/robot/hardware", {"action": "recalage_camera", "data": {}})
        time.sleep(4)
    goto(x0, y0, t0, v)
    c0, n0 = camera(); o0 = odo()
    goto(x1, y1, t1, v)
    c1, n1 = camera(); o1 = odo()
    dc = math.hypot(c1[0] - c0[0], c1[1] - c0[1]); do = math.hypot(o1[0] - o0[0], o1[1] - o0[1])
    print(f"vitesse {v}  caméra {n0}/{n1} images")
    print(f"caméra  départ {[round(v,1) for v in c0]}  arrivée {[round(v,1) for v in c1]}  dist {dc:.1f}  cap {c1[2]-c0[2]:+.2f}°")
    print(f"odo     départ {[round(v,1) for v in o0]}  arrivée {[round(v,1) for v in o1]}  dist {do:.1f}  cap {o1[2]-o0[2]:+.2f}°")
    print(f"odo/caméra {100*(do/dc-1):+.2f} %   écart de cap odo-caméra {(o1[2]-o0[2])-(c1[2]-c0[2]):+.2f}°")


if __name__ == "__main__":
    main()
