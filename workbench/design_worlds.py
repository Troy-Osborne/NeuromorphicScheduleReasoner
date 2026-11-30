"""Human-proposed alternative constructions of a finite Boolean object."""
import hashlib
import json
from pathlib import Path

from modal import boolean_composites as parts, composite_contract as contract
from workbench.property_lab import canonical, digest
from workbench import design_followup

SCOPE = "exact_boolean_reference_only"


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS wb_design_objects(id TEXT PRIMARY KEY, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS wb_design_worlds(id TEXT PRIMARY KEY, object_id TEXT NOT NULL,
            parent TEXT, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS wb_design_checks(id TEXT PRIMARY KEY, world TEXT NOT NULL, body TEXT NOT NULL);
    """)


def label(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 240:
        raise ValueError("Use 1–240 characters for each name or rationale")
    return value.strip()


def declare(db, name, table):
    if not contract.bits(table, 16):
        raise ValueError("Declare one output bit for each of the 16 inputs")
    body = dict(name=label(name), ports=contract.PORTS, table=table)
    key = digest(body)
    db.execute("INSERT OR IGNORE INTO wb_design_objects VALUES(?,?)", (key, canonical(body)))
    return {"id": key}


def one(db, sql, key):
    row = db.execute(sql, (key,)).fetchone()
    if not row:
        raise ValueError("The selected object or route is unavailable")
    return json.loads(row[0])


def propose(db, obj, parent, name, why, steps):
    goal = one(db, "SELECT body FROM wb_design_objects WHERE id=?", obj)
    if parent is not None and not db.execute("SELECT 1 FROM wb_design_worlds WHERE object_id=? AND id=?",
                                              (obj,parent)).fetchone():
        raise ValueError("Choose a parent route for this object")
    if not isinstance(steps,list) or not 1 <= len(steps) <= 16:
        raise ValueError("Build a route with 1–16 connected stages")
    registry, _ = parts.check_library()
    nodes, used = [], {}
    for i,step in enumerate(steps):
        part = step["part"]
        if part not in registry or not isinstance(step["inputs"],list):
            raise ValueError("Choose a registered component and input wires")
        used[part] = registry[part]
        nodes.append(dict(id=f"s{i+1}",key=part,args=[parts.wire(w) for w in step["inputs"]]))
    request = dict(schema=contract.SCHEMA, id=label(name), registry=list(used.values()),nodes=nodes,
                   output={"out":nodes[-1]["id"]},expected_table=goal["table"],context=SCOPE,physical_obligations=[])
    contract.validate(request)
    body = dict(name=request["id"],why=label(why),steps=steps,request=request)
    key = digest([obj,parent,body])
    db.execute("INSERT OR IGNORE INTO wb_design_worlds VALUES(?,?,?,?)",(key,obj,parent,canonical(body)))
    return {"id":key}


def check(db, world):
    path = one(db, "SELECT body FROM wb_design_worlds WHERE id=?", world)
    result = contract.execute(path["request"])
    body = dict(world=world,scope=SCOPE,source_sha256=hashlib.sha256(Path(contract.__file__).read_bytes()).hexdigest(),
                request_sha256=digest(path["request"]),result=result)
    key = digest(body)
    db.execute("INSERT OR IGNORE INTO wb_design_checks VALUES(?,?,?)",(key,world,canonical(body)))
    return {"id":key}


def inspect(db, obj):
    goal = one(db,"SELECT body FROM wb_design_objects WHERE id=?",obj)
    worlds = []
    for key,parent,raw in db.execute("SELECT id,parent,body FROM wb_design_worlds WHERE object_id=? ORDER BY rowid",(obj,)):
        body = json.loads(raw)
        checkrow = db.execute("SELECT id,body FROM wb_design_checks WHERE world=? ORDER BY rowid DESC LIMIT 1",(key,)).fetchone()
        evidence = dict(id=checkrow[0],**json.loads(checkrow[1])) if checkrow else None
        status = design_followup.receipt_status(key, body['request'], evidence)
        followup = (design_followup.build(key, body['request'], evidence)
                    if status == 'verified' and evidence['result']['prediction_matches'] else None)
        worlds.append(dict(id=key,parent=parent,**body,evidence=evidence,
                           evidence_status=status,followup=followup))
    # Pick an input with maximal disagreement across measured routes; ties use domain order.
    measured = [w for w in worlds if w["evidence_status"] == "verified"]
    separating = []
    for i,row in enumerate(contract.DOMAIN):
        sides = [[],[]]
        for w in measured:
            sides[w["evidence"]["result"]["observed_table"][i]].append(w["id"])
        if all(sides):
            separating.append(dict(inputs=row,expected=goal["table"][i],outputs=sides,pairs=len(sides[0])*len(sides[1])))
    best = max(separating,key=lambda r:r["pairs"],default=None)
    return dict(goal=goal,worlds=worlds,discriminator=best)


def desk(db):
    registry,_ = parts.check_library()
    return dict(parts={k:v["arity"] for k,v in registry.items()}, objects=[
        dict(id=k,name=json.loads(b)["name"]) for k,b in db.execute("SELECT id,body FROM wb_design_objects ORDER BY rowid DESC")])
