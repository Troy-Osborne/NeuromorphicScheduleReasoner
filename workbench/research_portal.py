"""Authenticated WSGI views over the local research fleet. See docs/VPS_FLEET_V1.md."""
import base64
import binascii
from collections import Counter
import hashlib
import hmac
import json
import os
from pathlib import Path
import time
from urllib.parse import parse_qs

from research import circuit_lab, vps_fleet as fleet

LABELS = {"off": "Manual campaigns only", "balanced": "Compare all three graph sizes",
          **{f"size-{n}": f"Investigate {n}-component graphs" for n in fleet.episodes.SIZES}}
TERMINALS = {"entailed": "Prediction entailed", "contradicted": "Prediction contradicted",
             "unknown": "Still unknown"}
STAGES = {"working", "idle", "paused", "disk_space_low", "stopped"}


STYLE = """
body{margin:0;background:#edf3f4;color:#153644;font:1rem/1.6 system-ui,sans-serif}
main{margin:4vh auto;max-width:46rem;padding:clamp(1rem,4vw,3rem);background:white;border-top:5px solid #147a68}
h1,h2{line-height:1.2;letter-spacing:-.035em}h1{font-size:clamp(1.8rem,5vw,2.6rem)}
h2{margin:1.6em 0 .6em;font-size:1.35rem}a,caption{color:#116b62}
meter{width:36%;height:1.4rem;vertical-align:middle;margin:0 .6rem}
table{width:100%;border-collapse:collapse}caption,th,td{text-align:left;padding:.5rem}
th,td{border-bottom:1px solid #d9e3e5}tr:first-child{background:#edf3f4}
select,button{display:block;margin:1rem 0;font:inherit;padding:.6rem;max-width:100%}
button{background:#126859;color:white;border:0;border-radius:.3rem;cursor:pointer}
"""
STYLE_HASH = base64.b64encode(hashlib.sha256(STYLE.encode()).digest()).decode()


def role_for(header, accounts):
    try:
        scheme, encoded = header.split(" ", 1)
        if scheme.lower() != "basic":
            return None
        name, password = base64.b64decode(encoded, validate=True).decode().split(":", 1)
    except (ValueError, UnicodeError, binascii.Error):
        return None
    role, expected = accounts.get(name, (None, "0" * 64))
    digest = hashlib.sha256(password.encode()).hexdigest()
    return role if hmac.compare_digest(expected, digest) else None


def observer(view, now):
    stage = view.get("state")
    stage = stage if stage in STAGES else "unknown"
    age = max(0, int(now - view["updated_at"]))
    status = f"Last checkpoint · {age} seconds old" if age > 15 else "Current checkpoint"
    body = [f"<h1>Research in progress</h1><p>{status} · {stage}</p>",
            "<p>Idle research goal · " + LABELS.get(view.get("practice_goal"), LABELS["off"]) + "</p>"]
    for worker in view["workers"]:
        if worker["state"] == "running":
            size, policy = worker.get("size"), worker.get("policy")
            if size in fleet.episodes.SIZES and policy in fleet.episodes.POLICIES:
                body.append(f"<p>Testing a {size}-component Boolean graph with the {policy} probe policy.</p>")
    counts = view["counts"]
    body.append("<h2>Fleet ledger</h2><p>" + " · ".join(
        f"{int(counts.get(key, 0))} {key}" for key in ("queued", "running", "verified", "failed")) + "</p>")
    recent = [r["terminal"] for r in view["recent_jobs"]
              if r["state"] == "verified" and r.get("terminal") in TERMINALS]
    totals = Counter(recent)
    body.append(f"<h2>Recent verified predictions</h2><p>{len(recent)} replayed results among up to 16 recently active jobs.</p>")
    for key, label in TERMINALS.items():
        body.append(f"<p>{label} <meter min='0' max='{max(1,len(recent))}' value='{totals[key]}'></meter> {totals[key]}</p>")
    body.append("<h2>Resolution over time</h2><table><caption>Goals resolved within five probes, "
                "grouped by graph size</caption><tr><th>Components</th><th>Previous 8</th><th>Latest 8</th></tr>")
    for size in fleet.episodes.SIZES:
        windows = view.get("resolution_history", {}).get(str(size), [])
        cells = []
        for window in windows:
            resolved, cases = int(window["resolved"]), int(window["cases"])
            cells.append(f"<td>{resolved} of {cases}</td>" if cases else "<td>Awaiting cases</td>")
        if cells:
            body.append(f"<tr><th>{size}</th>" + "".join(cells) + "</tr>")
    body.append("</table><p>Windows contain different seeded cases. Resolution frequency measures "
                "how often a goal can be decided under the budget. It does not estimate prediction accuracy.</p>")
    body.append("<p>Each result compares a predicted target with a synthetic Boolean composite. "
                "An unknown target stayed unresolved within its probe budget. "
                "Physical transfer and confidence on unseen neural circuits require separate experiments.</p>")
    return "".join(body)


def lab_panel(state):
    try:
        board = circuit_lab.board(state)
    except (OSError, ValueError):
        return "<p>Circuit records unavailable. Check local storage and circuit replay.</p>"
    tasks = board["tasks"]
    parts = [f"<h2>Circuit lab · {board['completed']} of {len(tasks)} complete</h2>",
             "<p>Run any synthetic check immediately, independently of fleet pause and scheduling. "
             "Suggested order starts with single gates. Completion means replay matched, "
             "even when a trained model fails on withheld examples.</p><ol>"]
    for row in tasks:
        task = row["task"]
        parts.append(f"<li>{circuit_lab.TASKS[task]}")
        if row["status"] == "conflict":
            parts.append(" · Receipt mismatch. Inspect locally.")
        elif row["status"] == "complete":
            parts.append(" · Replayed")
            if "train" in row:
                parts.append(f" · Training {row['train']}/12 · Held out {row['held_out']}/4")
            else:
                parts.append(" · 16/16 rows")
        else:
            label = "Run next" if task == board["next_task"] else "Run"
            parts.append(f"<form method=post><button name=task value='{task}'>{label}</button></form>")
        parts.append("</li>")
    return "".join(parts) + "</ol>"


def make_app(state, credential_file, origin):
    if not origin.startswith("https://") or origin.endswith("/"):
        raise ValueError("Set an exact public HTTPS origin without a trailing slash")

    def app(env, start_response):
        def reply(status, body, extra=()):
            data = ("<!doctype html><html lang=en><meta charset=utf-8>"
                    "<meta name=viewport content='width=device-width, initial-scale=1'>"
                    f"<title>NSR research</title><style>{STYLE}</style><main>" + body + "</main></html>").encode()
            headers = [("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(data))),
                       ("Cache-Control", "no-store"), ("Referrer-Policy", "same-origin"),
                       ("Content-Security-Policy", f"default-src 'none'; style-src 'sha256-{STYLE_HASH}'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")]
            start_response(status, headers + list(extra))
            return [data]

        path, method = env["PATH_INFO"], env["REQUEST_METHOD"]
        if path not in ("/research", "/director"):
            return reply("404 Not Found", "Unknown page")
        accounts = json.loads(credential_file.read_text(encoding="utf-8"))
        role = role_for(env.get("HTTP_AUTHORIZATION", ""), accounts)
        if role not in ("observer", "owner"):
            return reply("401 Unauthorized", "Sign in to continue.", [("WWW-Authenticate", 'Basic realm="NSR research"')])
        if path == "/director" and role != "owner":
            return reply("403 Forbidden", "Owner sign-in required.")
        if method == "GET" and path == "/research":
            try:
                view = fleet.read_json(state / "status.json", fleet.MAX_RESULT)
                return reply("200 OK", observer(view, time.time()), [("Refresh", "15")])
            except (OSError, ValueError, KeyError, TypeError):
                return reply("503 Service Unavailable", "Waiting for a fleet checkpoint.", [("Refresh", "15")])
        if path == "/director" and method == "GET":
            goal = fleet.practice_goal(state)
            options = "".join(f"<option value='{k}'{' selected' if k == goal else ''}>{v}</option>"
                              for k, v in LABELS.items())
            return reply("200 OK", "<h1>Direct idle research</h1><p>Choose which fresh composites to "
                         "investigate when the fleet is idle. Queued work runs first.</p>"
                         f"<form method=post><label>Research goal <select name=goal>{options}</select></label> "
                         "<button>Save goal</button></form><p><a href='/research'>View research</a></p>" + lab_panel(state))
        if path == "/director" and method == "POST":
            if env.get("HTTP_ORIGIN") != origin:
                return reply("403 Forbidden", "Open the director page to change the goal.")
            length = env.get("CONTENT_LENGTH", "")
            if (env.get("CONTENT_TYPE") != "application/x-www-form-urlencoded" or
                    not length.isascii() or not length.isdigit() or len(length) > 3 or int(length) > 128):
                return reply("400 Bad Request", "Invalid goal form.")
            try:
                fields = parse_qs(env["wsgi.input"].read(int(length)).decode("ascii"), strict_parsing=True, keep_blank_values=True, errors="strict")
                if set(fields) == {"task"} and len(fields["task"]) == 1 and fields["task"][0] in circuit_lab.TASKS:
                    try:
                        circuit_lab.run(state, fields["task"][0])
                    except ValueError:
                        return reply("409 Conflict", "Circuit replay failed. Check local records.")
                    except OSError:
                        return reply("503 Service Unavailable", "Circuit storage unavailable.")
                    return reply("303 See Other", "Circuit checked.", [("Location", "/director")])
                if set(fields) != {"goal"} or len(fields["goal"]) != 1:
                    raise ValueError()
                fleet.set_practice_goal(state, fields["goal"][0])
            except ValueError:
                return reply("400 Bad Request", "Unknown director request.")
            return reply("303 See Other", "Goal saved.", [("Location", "/director")])
        return reply("405 Method Not Allowed", "Unsupported method.",
                     [("Allow", "GET" if path == "/research" else "GET, POST")])
    return app


def application():
    return make_app(Path(os.environ["NSR_FLEET_STATE"]), Path(os.environ["NSR_PORTAL_ACCOUNTS"]),
                    os.environ["NSR_PORTAL_ORIGIN"])
