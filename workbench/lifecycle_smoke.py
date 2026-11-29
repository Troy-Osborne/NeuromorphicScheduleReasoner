"""Exercise the public launcher, worker, HTTP bridge, shutdown and restart."""
import json
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import Request, urlopen


def main():
    with tempfile.TemporaryDirectory(prefix="nsr lifecycle ") as tmp:
        db, stop = Path(tmp) / "persistent store.sqlite", Path(tmp) / "stop"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        def post(action, **fields):
            req = Request(f"http://127.0.0.1:{port}/api", json.dumps(dict(action=action, **fields)).encode(),
                          {"Content-Type": "application/json", "X-NSR-Workbench": "1"})
            with urlopen(req, timeout=5) as response:
                return json.load(response)
        for launch in range(2):
            proc = subprocess.Popen([sys.executable, "-m", "workbench", "--db", str(db), "launch",
                                     "--port", str(port), "--stop-file", str(stop)])
            try:
                deadline = time.monotonic() + 45
                while time.monotonic() < deadline:
                    if proc.poll() is not None:
                        raise RuntimeError(f"Premature exit {proc.returncode}")
                    try:
                        if post("state")["state"]["desk"]["online"]:
                            break
                    except OSError:
                        pass
                    time.sleep(.1)
                else:
                    raise RuntimeError("Server/worker startup timed out")
                if launch == 0:
                    script = post("property_catalog")["templates"]["octonion"]
                    ident = post("script_submit", scripts=[script])["run_ids"][0]
                else:
                    assert post("property_run", id=ident)["script"] == script
            finally:
                stop.touch()
                try:
                    code = proc.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                    raise
                stop.unlink()
            assert code == 0
            with socket.socket() as probe:
                assert probe.connect_ex(("127.0.0.1", port)) != 0, "HTTP listener survived launcher shutdown"
    print("Launcher lifecycle passed")


if __name__ == "__main__":
    main()
