"""Start a disposable Prolog server and exercise its actual HTTP forms API."""
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

from workbench import auto_work

ROOT = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp).resolve()/"workbench"
    folder.mkdir()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    host=f"http://127.0.0.1:{port}"
    proc=subprocess.Popen(["swipl","-q","-s","workbench/workbench.pl","-g",f"workbench:serve({port}),thread_get_message(_)"],
                          cwd=ROOT,env=dict(os.environ,NSR_DATA_ROOT=str(folder),NSR_PYTHON=sys.executable,NSR_WORKBENCH_DB=str(folder/"test.sqlite")))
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
        else:
            raise RuntimeError("Server did not accept HTTP requests")
        for asset, marker in (("capabilities", b"What would you like NSR to do?"),
                              ("switchboard", b"Signal switchboard"),
                              ("capability_catalog.js", b"NSRLauncher"),
                              ("switchboard_core.js", b"NSRSwitchboard"),
                              ("switchboard_ui.js", b"Preview calculated"),
                              ("capability_ui.js", b"Show me how"),
                              ("capability.css", b"color-scheme")):
            with urllib.request.urlopen(host+"/"+asset,timeout=5) as response:
                assert marker in response.read(), asset
        with urllib.request.urlopen(host+"/query",timeout=5) as response:
            assert b"SWI-Prolog query console" in response.read()
        for asset,marker in (("userbench",b"Network training userbench"),("userbench_core.js",b"NSRUserbench"),("userbench_ui.js",b"Frozen weights restored")):
            with urllib.request.urlopen(host+"/"+asset,timeout=5) as response:
                assert marker in response.read(),asset
        def ask(q, offset=0, header=True):
            headers={"Content-Type":"application/json"}
            if header: headers["X-NSR-Workbench"]="1"
            req=urllib.request.Request(host+"/api/query",data=json.dumps(dict(query=q,offset=offset)).encode(),headers=headers)
            with urllib.request.urlopen(req,timeout=5) as response: return json.load(response)
        assert ask("or_summary(16,G,D,S).")["answers"][0][0]["value"]=="15"
        assert ask("between(1,45,X).",20)["answers"][0][0]["value"]=="21"
        for q, header, code in (("halt.",True,400),("system:halt.",True,400),("true.",False,403)):
            try: ask(q,header=header)
            except urllib.error.HTTPError as exc: assert exc.code==code,(q,exc.code)
            else: raise AssertionError("Unsafe query accepted: "+q)
        def post(action, *, timeout=30, **fields):
            req=urllib.request.Request(host+"/api",data=json.dumps(dict(action=action,**fields)).encode(),
                        headers={"Content-Type":"application/json","X-NSR-Workbench":"1"})
            with urllib.request.urlopen(req,timeout=timeout) as response:
                return json.load(response)
        assert {"native","builder","patterns","frontier","packs","studio"} <= {t["key"] for t in post("state")["tabs"]}
        assert "strategy_pool" in {t["key"] for t in post("state")["tabs"]}
        advice=post("state")["state"]["operator_advice"]
        assert advice["schema"]=="nsr.operator_advice/1" and advice["auto_execute"] is False
        assert advice["physical_readiness"]=="unverified" and advice["key"]=="offline"
        pool=post("strategy_pool_example")
        pool["search"]["limit"]=2
        frozen=post("strategy_pool_validate",pool=pool)
        report=post("strategy_pool_run",pool=pool,id=frozen["id"])
        assert report["scope"]=="synthetic_development_only" and report["pool_sha256"]==frozen["id"]
        assert len(report["paired"])>=2
        study=post("strategy_tournament_example",pool=pool)
        study["methods"]=["random","pso"];study["evaluations"]=1
        checked=post("strategy_tournament_validate",study=study)
        tournament=post("strategy_tournament_run",study=study,id=checked["id"])
        assert tournament["study_sha256"]==checked["id"] and len(tournament["arms"])==4
        obj=post("design_declare",name="Coincidence",table=[int(i>=12) for i in range(16)])["id"]
        w=post("design_propose",object=obj,name="AND",why="Require both inputs",steps=[dict(part="and",inputs=["a","b"])])["id"]
        assert post("design_inspect",object=obj)["worlds"][0]["triage"]["verdict"]=="awaiting_test"
        post("design_check",world=w)
        fork=post("design_propose",object=obj,parent=w,name="XOR",why="Test disagreement",steps=[dict(part="xor",inputs=["a","b"])])["id"]
        post("design_check",world=fork)
        review=post("design_inspect",object=obj)
        assert [r["triage"]["verdict"] for r in review["worlds"]]==["meets_symbolic_target","counterexample"]
        assert review["worlds"][1]["parent"]==w and review["discriminator"]["pairs"]==1
        proposal=review["worlds"][0]["followup"]
        assert proposal["execution_status"]=="design_only" and proposal["physical_status"]=="unknown"
        assert proposal["expected_live_table"]==[int(i>=12) for i in range(16)]
        assert len(proposal["binding_interventions"])==2
        assert all(c["changed_rows"]==[12,13,14,15] for c in proposal["binding_interventions"])
        assert review["worlds"][1]["followup"] is None
        catalog = post("property_catalog")
        scripts = [catalog["templates"][k] for k in ("quaternion", "octonion")]
        result = post("script_submit", scripts=scripts)
        assert result["comparisons"] == 12
        parent = result["run_ids"][1]
        followup = post("property_followup", id=parent)
        child = post("script_submit", scripts=followup["scripts"], parent=parent)
        assert child["comparisons"] == 2
        assert post("property_run", id=child["run_ids"][0])["parent"] == parent
        assert post("property_run", id=parent)["rows"][0]["equal"] is False
        graph = post("graph_save", nodes=[dict(op="x",inputs=[])], operands=scripts[0]["operands"][0], algebra="quaternion")
        assert graph["type"] == "vector"
        storage=post("storage_info")
        assert Path(storage["data"]) == folder, (storage, str(folder))
        repeat = dict(kind="repeat",mode="chain",count=2,child=dict(kind="leaf",name="relay",neurons=2,input="spike",output="spike"))
        try:
            post("reduction_probe",pattern=repeat)
        except urllib.error.HTTPError as exc:
            assert exc.code == 400 and "Check and estimate" in json.load(exc)["error"]
        else:
            raise AssertionError("Repeat tree reached reduction probe")
        levels=[dict(op="or",fanin=2),dict(op="and",fanin=2),dict(op="majority",fanin=3)]
        probe=post("reduction_probe",pattern=dict(kind="reduction",levels=levels))
        assert probe["verified"] and probe["cut_sensitive_inputs"] >= 1
        goals=post("state")["goals"]
        assert [g["id"] for g in goals]==["G"+str(i) for i in range(8)]
        assert all(g["question"] and g["acceptance"] and g["next"] for g in goals)
        for asset,jobs in (("discovery-goal.json",7),("cascade-goal.json",4)):
            with urllib.request.urlopen(host+"/"+asset,timeout=5) as response:
                assert post("pack_preview",text=response.read().decode("utf-8"))["jobs"]==jobs
        assert "auto_work" in {tab["key"] for tab in post("state")["tabs"]}
        auto_id = post("auto_work_start", selection="both", profile="smoke")["id"]
        assert post("auto_work_status")["runs"][0]["status"] == "queued"
        run_folder = folder / ".nsr" / "auto-work" / auto_id
        run_folder.mkdir(parents=True)
        auto_work.package(run_folder, {"attempt": 1, "status": "completed"})
        connection = sqlite3.connect(folder / "test.sqlite")
        with connection:
            connection.execute("UPDATE wb_auto_work SET status='completed', attempt=1 WHERE id=?", (auto_id,))
        connection.close()
        download_url = host + "/auto-work-evidence/" + auto_id
        with urllib.request.urlopen(urllib.request.Request(download_url, headers={"X-NSR-Workbench": "1"}),
                                    timeout=5) as response:
            assert response.read() == (run_folder / "auto-work.zip").read_bytes()
        try:
            urllib.request.urlopen(download_url, timeout=5)
        except urllib.error.HTTPError as exc:
            assert exc.code == 403
        else:
            raise AssertionError("Evidence ZIP did not require the Workbench header")
        with urllib.request.urlopen(host+"/studio.js",timeout=5) as response:
            assert b"function studioLab" in response.read()
        for asset, marker in (("instrument",b"Signal instrument / output laboratory"),
                              ("instrument_core.js",b"NSRInstrument"),
                              ("instrument_ui.js",b"instrumentUI"),
                              ("instrument-guide.md",b"NSR signal instrument V1")):
            with urllib.request.urlopen(host+"/"+asset,timeout=5) as response:
                assert marker in response.read(), asset
        for asset in ("guide.js", "navigation.css", "property_lab.js"):
            with urllib.request.urlopen(host+"/"+asset,timeout=5) as response:
                assert response.read()
        with urllib.request.urlopen(host+"/quick-check.json",timeout=5) as response:
            quick = response.read().decode("utf-8")
        assert len(post("component_list")["components"]) == 15
        assert post("component_check", name="full_adder_carry")["prediction_matches"]
        assert post("pack_preview",text=quick)["jobs"]==4
        pack=post("pack_import",text=quick)
        assert not pack["already_imported"] and post("pack_import",text=quick)["already_imported"]
        assert post("pack_report",pack_id=pack["pack_id"])["stages"][0]["status"]=="queued"
        pending=post("pack_report",pack_id=pack["pack_id"])["stages"][0]["run_id"]
        jobdir=folder/"batches"/("workbench-"+pending)/"fixture-job"/"attempt-0001"
        jobdir.mkdir(parents=True)
        (jobdir/"intent.json").write_text("{}")
        assert post("native_attempts",run_id=pending)["jobs"][0]["state"]=="No completion receipt"
        (jobdir/"receipt.json").write_text(json.dumps(dict(job_id="fixture-job",status="complete")))
        assert post("native_attempts",run_id=pending)["jobs"][0]["state"]=="Receipt: complete"
        archive=Path(post("storage_archive",category="pack",id=pack["pack_id"])["path"])
        assert archive.is_file() and archive.parent == folder/"exports"/"packs"
        layout=dict(name="smoke_lab",title="Smoke laboratory",widgets=["packs","worker"],enabled=True,author="human",expected_revision=0)
        assert post("layout_save",**layout)["revision"]==1
        tab=next(t for t in post("state")["tabs"] if t["key"]=="layout:smoke_lab")
        assert [w["id"] for w in tab["widgets"]]==["packs","worker"]
        layout.update(author="system",widgets=["worker","packs"],expected_revision=1)
        assert post("layout_save",**layout)["revision"]==2
        assert len(post("layout_history",name="smoke_lab")["revisions"])==2
        leaf=dict(kind="leaf",name="relay",neurons=32,input="spike",output="spike")
        pattern=dict(kind="repeat",mode="bank",count=1000000,child=leaf)
        assert post("pattern_preview",pattern=pattern)["nodes"]==32000000
        saved=post("pattern_save",pattern=pattern)
        assert saved["summary"]["physical"]=="unknown"
        assert post("state")["state"]["native"]["patterns"][0]["id"]==saved["pattern_id"]
        post("scan_repository")
        catalog = post("state")["state"]["catalog"]
        evidence = next(a for a in catalog["artifacts"] if a["path"].endswith("rapid_issue_evidence_v1.json"))
        assert evidence["previewable"]
        preview = post("inspect_artifact", artifact_id=evidence["id"])
        assert preview["sha256"] == evidence["sha256"] and preview["content"]["physical_boolean_candidates"]
        post("structure",name="squared",first="identity",second="square")
        assert "probe" in next(t for t in post("state")["tabs"] if t["key"]=="composites")["actions"]
        post("probe",name="squared")
        post("class",name="even_at_origin",first="even",second="zero_preserving")
        assert post("state")["state"]["probes"][0]["matches"]==["even_at_origin"]
        post("campaign")
        assert "campaign" not in next(t for t in post("state")["tabs"] if t["key"]=="experiments")["actions"]
        suite = post("test", timeout=120)
        assert suite["ok"], suite["log"]
        print("HTTP smoke passed")
    finally:
        proc.terminate()
        proc.wait(timeout=10)
