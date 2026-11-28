"""Start a disposable Prolog server and exercise its actual HTTP forms API."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)/"workbench"
    folder.mkdir()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    host=f"http://127.0.0.1:{port}"
    proc=subprocess.Popen(["swipl","-q","-s","workbench/workbench.pl","-g",f"workbench:serve({port}),thread_get_message(_)"],
                          cwd=ROOT,env=dict(os.environ,NSR_PYTHON=sys.executable,NSR_WORKBENCH_DB=str(folder/"test.sqlite")))
    try:
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError("SWI-Prolog stopped during startup")
            try:
                with urllib.request.urlopen(host,timeout=2) as response:
                    assert b"Experiment workbench" in response.read()
                break
            except OSError:
                time.sleep(0.1)
        def post(action, **fields):
            req=urllib.request.Request(host+"/api",data=json.dumps(dict(action=action,**fields)).encode(),
                        headers={"Content-Type":"application/json","X-NSR-Workbench":"1"})
            with urllib.request.urlopen(req,timeout=30) as response:
                return json.load(response)
        assert {"native","builder","patterns","frontier"} <= {t["key"] for t in post("state")["tabs"]}
        leaf=dict(kind="leaf",name="relay",neurons=32,input="spike",output="spike")
        pattern=dict(kind="repeat",mode="bank",count=1000000,child=leaf)
        assert post("pattern_preview",pattern=pattern)["nodes"]==32000000
        saved=post("pattern_save",pattern=pattern)
        assert saved["summary"]["physical"]=="unknown"
        assert post("state")["state"]["native"]["patterns"][0]["id"]==saved["pattern_id"]
        post("scan_repository")
        assert "catalog" in post("state")["state"]
        post("structure",name="squared",first="identity",second="square")
        assert "probe" in next(t for t in post("state")["tabs"] if t["key"]=="composites")["actions"]
        post("probe",name="squared")
        post("class",name="even_at_origin",first="even",second="zero_preserving")
        assert post("state")["state"]["probes"][0]["matches"]==["even_at_origin"]
        post("campaign")
        assert "campaign" not in next(t for t in post("state")["tabs"] if t["key"]=="experiments")["actions"]
        assert post("test")["ok"]
        print("HTTP smoke passed")
    finally:
        proc.terminate()
        proc.wait(timeout=10)
