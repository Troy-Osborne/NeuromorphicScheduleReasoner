"""Local SQLite adapter for the Prolog workbench. All requests are data."""
import hashlib
import os
import json
from pathlib import Path
import sqlite3
import sys

from workbench import auto_work, design_worlds, paths, sprint, operations, property_lab, typed_graph
from modal import encoded_worlds as W
from workbench import symbolic_queue as Q

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.environ.get("NSR_WORKBENCH_DB", paths.data_root(ROOT) / ".nsr" / "workbench.sqlite")).resolve()
OPS = {"identity": lambda x: x, "negate": lambda x: -x, "square": lambda x: x*x,
       "double": lambda x: 2*x, "absolute": abs}
PROPERTIES = ("even", "odd", "nonnegative", "zero_preserving")
DOMAIN = tuple(range(-4, 5))


def open_db(path=None):
    path = Path(path).resolve() if path is not None else DB
    # Startup precedes HTTP listening. A second server reuses the same stream.
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        try:
            Q.initialize(path, ["real", "complex", "quaternion.multiply", "graph"], True, 17)
        except FileExistsError:
            pass
    db = Q.connect(path)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS structures(name TEXT PRIMARY KEY, ops TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS classes(name TEXT PRIMARY KEY, criteria TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS probes(id INTEGER PRIMARY KEY, name TEXT UNIQUE, record TEXT NOT NULL);
    """)
    from workbench import catalog
    design_worlds.initialize(db)
    sprint.initialize(db)
    property_lab.initialize(db)
    db.execute("CREATE TABLE IF NOT EXISTS wb_typed_graphs(id TEXT PRIMARY KEY, record TEXT NOT NULL)")
    catalog.initialize(db)
    from workbench import native
    native.initialize(db)
    return db


def check_name(name):
    if not isinstance(name, str) or not name.strip() or len(name) > 64:
        raise ValueError("Enter a name of 1 to 64 characters")
    return name.strip()


def analyze(stages):
    rows = []
    for x in DOMAIN:
        value = x
        for stage in stages:
            value = OPS[stage](value)
        rows.append([x, value])
    lookup = dict(rows)
    checks = {"even": lambda x: lookup[x] == lookup[-x],
              "odd": lambda x: lookup[x] == -lookup[-x],
              "nonnegative": lambda x: lookup[x] >= 0,
              "zero_preserving": lambda x: x != 0 or lookup[x] == 0}
    properties = {k: {"holds": all(f(x) for x in DOMAIN),
                      "counterexamples": [x for x in DOMAIN if not f(x)]} for k,f in checks.items()}
    return {"scope": "exact_integer_domain_-4_to_4", "stages": stages, "rows": rows,
            "properties": properties, "processor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


def state(db):
    structures = [r[0] for r in db.execute("SELECT name FROM structures ORDER BY name")]
    classes = {k: json.loads(v) for k,v in db.execute("SELECT name,criteria FROM classes ORDER BY name")}
    probes = []
    for ident,name,raw in db.execute("SELECT id,name,record FROM probes ORDER BY id DESC"):
        rec = json.loads(raw)
        matches = [k for k,criteria in classes.items() if all(rec["properties"][p]["holds"] for p in criteria)]
        probes.append(dict(id=ident, name=name, matches=matches, **rec))
    recent = [dict(id=i, selector=t, **json.loads(e)) for i,t,e in db.execute(
        "SELECT id,task,evidence FROM results ORDER BY id DESC LIMIT 6")]
    has_submissions = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='submissions'").fetchone()
    published = []
    if has_submissions:
        published = [digest for (digest,) in db.execute("SELECT digest FROM submissions")]
    demo = json.loads((Path(__file__).parent/"plans"/"swap_order.json").read_text())
    digest = hashlib.sha256(json.dumps(demo, sort_keys=True, separators=(",",":")).encode()).hexdigest()
    from workbench import native
    from workbench import queue_pack, studio_layout
    return dict(packs=queue_pack.snapshot(db), layouts=studio_layout.snapshot(db), native=native.snapshot(db, ROOT), catalog=catalog_state(db), desk=operations.dashboard(db), campaign_available=digest not in published, selectors=W.SELECTORS, operations=list(OPS), properties=PROPERTIES, structures=structures,
                classes=classes, probes=probes, unprobed=[s for s in structures if s not in {p["name"] for p in probes}],
                completed=db.execute("SELECT COUNT(*) FROM results").fetchone()[0],
                pending=db.execute("SELECT COUNT(*) FROM pending").fetchone()[0], recent=recent)


def catalog_state(db):
    from workbench import catalog
    return catalog.snapshot(db)


def apply(db, action, data):
    from workbench import catalog
    from workbench import native
    from workbench import queue_pack, studio_layout
    if action in ("strategy_tournament_example","strategy_tournament_validate","strategy_tournament_run"):
        from workbench import strategy_tournament as T
        from workbench import strategy_pool as P
        if action == "strategy_tournament_example":
            return T.example(P.validate(data["pool"]) if "pool" in data else None)
        study=T.validate(data["study"])
        ident=P.digest(study)
        if action == "strategy_tournament_validate":
            return dict(id=ident,study=study,trials=T.trial_budget(study))
        if data.get("id")!=ident:
            raise ValueError("Study changed; validate again")
        if T.trial_budget(study)>1024:
            raise ValueError("Use the CLI for more than 1024 synthetic trials")
        return T.experiment(study)
    if action in ("strategy_pool_example","strategy_pool_validate","strategy_pool_run"):
        from workbench import strategy_pool as P
        if action == "strategy_pool_example":
            return P.example()
        pool=P.validate(data["pool"])
        ident=P.digest(pool)
        if action == "strategy_pool_validate":
            return dict(id=ident,pool=pool,trials=(len(pool["candidates"])+pool["search"]["limit"])*len(pool["benchmarks"])*len(pool["dev_seeds"]))
        if data.get("id")!=ident:
            raise ValueError("Pool changed; validate again")
        # Browser requests are more tightly bounded than CLI; response includes traces.
        if (len(pool["candidates"])+pool["search"]["limit"])*len(pool["benchmarks"])*len(pool["dev_seeds"])>256:
            raise ValueError("Use the CLI for more than 256 synthetic trials")
        return P.experiment(pool)
    if action == "design_desk": return design_worlds.desk(db)
    if action == "design_declare": return design_worlds.declare(db,data["name"],data["table"])
    if action == "design_propose": return design_worlds.propose(db,data["object"],data.get("parent"),data["name"],data["why"],data["steps"])
    if action == "design_check": return design_worlds.check(db,data["world"])
    if action == "design_inspect": return design_worlds.inspect(db,data["object"])
    if action == "storage_info": return paths.describe(db)
    if action == "storage_save": return paths.save(data["scope"], data["path"], data.get("category"))
    if action == "storage_archive": return paths.archive(db, data["category"], data["id"], data.get("destination"))
    if action == "auto_work_status": return auto_work.snapshot(db)
    if action == "auto_work_start": return auto_work.start(db, data["selection"], data["profile"])
    if action == "auto_work_retry": return auto_work.retry(db, data["id"])
    if action == "auto_work_download": return auto_work.download(db, data["id"])
    if action == "sprint_desk": return sprint.desk(db)
    if action == "sprint_start": return sprint.start(db)
    if action == "sprint_report": return sprint.report(db, data["id"], data.get("evidence") is True)
    if action == "sprint_review": return sprint.review(db, data["id"], data["note"])
    if action == "property_catalog":
        return dict(**property_lab.catalog(db), ports=typed_graph.PORTS, graphs=typed_graph.graph_list(db))
    if action == "script_submit":
        return property_lab.run_batch(db, data["scripts"], data.get("parent"))
    if action == "property_run":
        return property_lab.read_run(db, data["id"])
    if action == "property_followup":
        return property_lab.followup(db, data["id"])
    if action == "graph_save":
        return typed_graph.save(db, data["nodes"], data["operands"], data["algebra"])
    if action in ("pack_preview", "pack_import"):
        if type(data.get("text")) is not str: raise ValueError("Expected queue pack JSON text")
        pack=queue_pack.decode(data["text"].encode("utf-8"))
        if action=="pack_preview": return queue_pack.preview(ROOT,pack)
        return queue_pack.enqueue(db,ROOT,pack,data.get("priority",0))
    if action == "pack_report": return queue_pack.consistent_report(db,data["pack_id"])
    if action == "layout_save": return studio_layout.save(db,{k:v for k,v in data.items() if k!="action"})
    if action == "layout_history": return {"revisions":studio_layout.history(db,data["name"])}
    if action in ("component_list", "component_check"):
        from modal import boolean_composites
        if action == "component_list":
            registry, _ = boolean_composites.check_library()
            return {"components": list(registry.values())}
        return boolean_composites.inspect_component(data["name"])
    if action == "native_load": return {"plan": native.load(ROOT, data["name"])}
    if action == "native_make": return native.save(db, ROOT, data["plan"])
    if action == "native_preview": return {"jobs":native.validate(ROOT, data["plan"])}
    if action == "native_queue": return native.enqueue(db,data["plan_id"],data.get("priority",0))
    if action == "native_change": return native.change(db,data["run_id"],data["transition"],data.get("priority",0))
    if action == "native_recover": return native.recover(db,data["run_id"],data.get("confirmed"))
    if action == "native_attempts": return native.inspect_attempts(db, ROOT, data["run_id"])
    if action == "native_list": return native.snapshot(db,ROOT)
    if action == "pattern_save": return native.save_pattern(db,data)
    if action == "save_view": return native.save_view(db,data)
    if action == "scan_repository":
        return catalog.scan(db, ROOT)
    if action == "inspect_artifact":
        return catalog.inspect_version(db, ROOT, data["artifact_id"])
    if action == "annotate_artifact":
        return catalog.annotate(db, data["artifact_id"], data["grade"], data["validity"], data["note"])
    if action == "state":
        db.execute("BEGIN")
        try:
            return state(db)
        finally:
            db.rollback()
    if action in ("pause","resume","enable_refill","disable_refill","retry"):
        statements = {"pause":"SET paused=1", "resume":"SET paused=0", "enable_refill":"SET refill=1",
                      "disable_refill":"SET refill=0", "retry":"SET fault=NULL"}
        db.execute("UPDATE operator "+statements[action])
    elif action == "brief":
        return operations.brief(db,data["campaign_id"])
    elif action == "review":
        operations.review(db,data["campaign_id"],data.get("note",""))
    elif action == "new_campaign":
        from workbench.campaign import submit
        selectors = data["selectors"]
        if not isinstance(selectors, list) or not selectors:
            raise ValueError("Select at least one task")
        return submit(db, {"schema":"nsr.workbench.mix/1","question":data["question"],
                           "selectors":selectors,"rounds":int(data["rounds"]),"shuffle_seed":int(data["seed"])})
    elif action == "push":
        selector = data["selector"]
        count = int(data["count"])
        if selector not in W.SELECTORS or not 1 <= count <= 10000:
            raise ValueError("Choose a selector and 1–10000 cases")
        Q.push(db, [selector]*count)
    elif action == "campaign":
        from workbench.campaign import submit
        plan = json.loads((Path(__file__).parent/"plans"/"swap_order.json").read_text())
        return submit(db, plan)
    elif action == "step":
        if Q.step(db) is None:
            raise ValueError("Execution is paused or blocked")
    elif action in ("structure", "class"):
        name = check_name(data["name"])
        pair = [data["first"], data["second"]]
        valid = OPS if action == "structure" else PROPERTIES
        if any(p not in valid for p in pair) or (action == "class" and pair[0] == pair[1]):
            raise ValueError("Select two valid stages or two distinct properties")
        with Q.transaction(db):
            if action == "structure":
                db.execute("INSERT INTO structures VALUES(?,?)", (name,json.dumps(pair)))
            else:
                db.execute("INSERT INTO classes VALUES(?,?)", (name,json.dumps(pair)))
    elif action == "probe":
        with Q.transaction(db):
            name = data["name"]
            row = db.execute("SELECT ops FROM structures WHERE name=?", (name,)).fetchone()
            if row is None:
                raise ValueError("Unknown structure")
            db.execute("INSERT INTO probes(name,record) VALUES(?,?)", (name,json.dumps(analyze(json.loads(row[0])))))
    elif action == "test":
        import unittest
        import io
        suite = unittest.defaultTestLoader.loadTestsFromNames(["workbench.test_symbolic_queue", "workbench.test_native", "workbench.test_apparatus", "workbench.test_passive", "workbench.test_catalog", "workbench.test_queue_pack", "workbench.test_studio_layout", "workbench.test_property_lab", "workbench.test_sprint", "workbench.test_storage", "workbench.test_auto_work"])
        output = io.StringIO()
        result = unittest.TextTestRunner(stream=output).run(suite)
        return dict(ok=result.wasSuccessful(), tests=result.testsRun, log=output.getvalue())
    else:
        raise ValueError("Unknown action")
    return {"ok": True}


if __name__ == "__main__":
    db = open_db()
    try:
        print(json.dumps(apply(db, sys.argv[1], json.load(sys.stdin))))
    except (ValueError, KeyError, TypeError, sqlite3.IntegrityError) as exc:
        print(json.dumps({"error": str(exc)}))
    finally:
        db.close()
