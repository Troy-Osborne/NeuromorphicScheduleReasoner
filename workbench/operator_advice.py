"""Read-only next-action guidance, separate from scheduler authority."""

SCHEMA="nsr.operator_advice/1"


def advise(desk, pending, native_runs, auto_runs, catalog):
    """No scientific promotion, no automatic queue actions, deterministic precedence."""
    running=sum(r["status"]=="running" for r in (*native_runs,*auto_runs))
    queued=sum(r["status"]=="queued" for r in (*native_runs,*auto_runs))
    failures=sum(r["status"] in ("failed","interrupted") for r in (*native_runs,*auto_runs))
    unread=sum(r["done"]==r["budget"] and not r["reviewed"] for r in desk["runs"])
    counts=dict(running=running,queued=queued,failed_or_interrupted=failures,
                review_due=unread,symbolic_pending=pending)
    def recommendation(key,title,why,action,tab,avoid):
        return dict(schema=SCHEMA, key=key,title=title,why=why,action=action,tab=tab,
                    avoid=avoid,counts=counts,scope="local_operational_advice_only",
                    auto_execute=False,physical_readiness="unverified")
    if desk["fault"]:
        return recommendation("fault","Inspect the worker fault",
            "A recorded fault blocks symbolic work.","Read the fault and repair or explicitly retry.",
            "desk","Do not clear a fault just to make the queue look healthy.")
    if running:
        return recommendation("running","Inspect work already in progress",
            "A recorded native or Auto-work run may still own the machine.",
            "Inspect its status and logs; confirm the original process has stopped before recovery.",
            "auto_work" if any(r["status"]=="running" for r in auto_runs) else "native",
            "Do not start another heavy runner or recover an active process.")
    if failures:
        return recommendation("failure","Review failed or interrupted work",
            "A previous run needs inspection; a software failure is not a scientific counterexample.",
            "Inspect the receipt and log; recover or retry only when the cause is understood.",
            "auto_work" if any(r["status"] in ("failed","interrupted") for r in auto_runs) else "native",
            "Do not delete old receipts or rerun after a source change in the same folder.")
    if unread:
        return recommendation("review","Review completed symbolic campaigns",
            "Completed observations are waiting for a human review.",
            "Inspect outcomes, scope and counterexamples; add a review note.",
            "desk","Completion does not imply a general fact or physical validation.")
    if desk["paused"]:
        return recommendation("paused","Decide whether to resume",
            "New work is paused.","Resume only when ready, or leave it paused for inspection.",
            "desk","Pausing does not terminate an existing subprocess.")
    if not desk["online"]:
        return recommendation("offline","Check the worker",
            "The symbolic heartbeat is stale or absent.",
            "Confirm the launcher is running; use the documented worker-only option if appropriate.",
            "desk","Do not start a duplicate worker if another launcher is already running.")
    if pending or queued:
        return recommendation("queued","Follow queued work",
            "There is already work waiting.","Inspect queue order and let the existing worker proceed.",
            ("auto_work" if any(r["status"]=="queued" for r in auto_runs) else "native") if queued else "desk",
            "Do not enqueue a duplicate campaign.")
    if catalog.get("errors"):
        return recommendation("index_errors","Inspect the evidence index",
            "The last catalogue scan reported read errors.","Inspect errors, then rescan if appropriate.",
            "repository","Do not infer missing evidence from a failed scan.")
    return recommendation("preflight","Establish local readiness",
        "No higher-priority operational condition was detected.",
        "Run quick software checks, then consult G0 for the full verification sequence.",
        "test","A quiet queue or a passing quick check is not proof of scientific readiness.")


def from_state(db, state):
    # Read only status columns, not large scientific payloads or log files.
    auto=[dict(status=status) for (status,) in db.execute("SELECT status FROM wb_auto_work")]
    return advise(state["desk"],state["pending"],state["native"]["runs"],auto,state["catalog"])
