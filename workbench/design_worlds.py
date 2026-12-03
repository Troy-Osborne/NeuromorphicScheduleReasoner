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
    panel = comparison_panel(obj, goal["table"], worlds)
    first = panel["steps"][0] if panel["steps"] else None
    return dict(goal=goal, worlds=worlds, discriminator=first, comparison_panel=panel)


def comparison_panel(obj, target, worlds):
    """Greedily separate still-tied route pairs. Domain order breaks ties."""
    verified = [w for w in worlds if w["evidence_status"] == "verified"]
    tables = {w["id"]: w["evidence"]["result"]["observed_table"] for w in verified}
    groups = [list(tables)] if tables else []
    steps = []
    remaining = list(range(len(contract.DOMAIN)))
    while remaining:
        best_gain = 0
        for i in remaining:
            gain = 0
            for group in groups:
                ones = sum(tables[key][i] for key in group)
                gain += ones * (len(group) - ones)
            if gain > best_gain:
                choice, best_gain = i, gain
        if not best_gain:
            break
        sides = [[key for key, table in tables.items() if table[choice] == bit] for bit in (0, 1)]
        groups = [part for group in groups for bit in (0, 1)
                  if (part := [key for key in group if tables[key][choice] == bit])]
        steps.append(dict(inputs=contract.DOMAIN[choice], expected=target[choice],
                          outputs=sides, pairs=best_gain))
        remaining.remove(choice)
    return dict(schema="nsr.route_comparison/1", object=obj, scope=SCOPE,
                selection="largest_remaining_pair_split_then_domain_order",
                input_ports=contract.PORTS, steps=steps, groups=groups,
                routes=[dict(id=w["id"], name=w["name"], receipt=w["evidence"]["id"]) for w in verified],
                excluded=[dict(id=w["id"], name=w["name"], reason=w["evidence_status"])
                          for w in worlds if w["evidence_status"] != "verified"])


def desk(db):
    registry,_ = parts.check_library()
    return dict(parts={k:v["arity"] for k,v in registry.items()}, objects=[
        dict(id=k,name=json.loads(b)["name"]) for k,b in db.execute("SELECT id,body FROM wb_design_objects ORDER BY rowid DESC")])
