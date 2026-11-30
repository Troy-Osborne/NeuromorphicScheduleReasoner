"""Browse, queue and review NSR experiments from the terminal."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

from workbench import apparatus, campaign, native, queue_pack, studio_layout


QUICK_CHECK = Path(__file__).parent / "queue_packs" / "quick_check_v1.json"


def json_file(path):
    return json.loads(path.read_text(encoding="utf-8"))


def status(db, _args):
    state = apparatus.apply(db, "state", {})
    desk = state["desk"]
    return {
        "worker": {
            "online": desk["online"], "paused": desk["paused"],
            "refill": desk["refill"], "fault": desk["fault"],
        },
        "symbolic": {"pending": state["pending"], "completed": state["completed"]},
        "native_runs": state["native"]["runs"],
        "packs": state["packs"],
    }


def pattern(args):
    swipl = shutil.which("swipl")
    if swipl is None:
        raise ValueError("Install SWI-Prolog to check network patterns")
    design = json_file(args.file)
    if args.task in ("compile","probe") and (not isinstance(design,dict) or design.get("kind") != "reduction"):
        raise ValueError("Choose a reduction design for compile or probe; use check for repeat trees.")
    child = subprocess.run(
        [swipl, "-q", "-s", "workbench/workbench.pl", "-g", "workbench:pattern_cli",
         "-t", "halt", "--", args.task],
        cwd=apparatus.ROOT,
        input=json.dumps(design, allow_nan=False),
        capture_output=True,
        text=True,
    )
    if child.returncode:
        raise ValueError(child.stderr.strip() or "Prolog could not analyze the pattern")
    return json.loads(child.stdout)


def guide():
    path = "workbench/queue_packs/quick_check_v1.json"
    return (
        "1. Validate the bundled four-job pack and check its source pins.\n"
        f"   python -m workbench pack preview {path}\n"
        "2. Import the pack and copy the pack_id.\n"
        f"   python -m workbench pack import {path}\n"
        "3. Start the worker in another terminal.\n"
        "   python -m workbench launch --worker-only\n"
        "4. Inspect stage status and receipts.\n"
        "   python -m workbench pack report PACK_ID\n"
        "   python -m workbench queue list"
    )


def parser_for_cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, help="Use a specific local workbench SQLite file")
    main = parser.add_subparsers(dest="area", required=True)

    start = main.add_parser("launch", help="start the browser interface and worker")
    start.add_argument("--port", type=int, default=8080)
    start.add_argument("--stop-file", type=Path, help="Exit when this file appears")
    start.add_argument("--worker-only", action="store_true")
    main.add_parser("guide", help="show the quick-check walkthrough")
    main.add_parser("status", help="summarize worker, queues and packs").set_defaults(run=status)

    categories = {}
    for area, help_text in (
        ("sprint", "start the current sprint or export its evidence"),
        ("pack", "preview, import and inspect experiment packs"),
        ("plan", "preview and save native batch plans"),
        ("queue", "inspect or change native runs"),
        ("worker", "pause or resume claiming local work"),
        ("evidence", "browse or rescan evidence"),
        ("campaign", "submit or review symbolic campaigns"),
        ("workspace", "manage revisioned workspace layouts"),
        ("pattern", "check patterns and run exact symbolic screens"),
        ("composite", "inspect exact Boolean gates and nested composites"),
        ("issues", "list or run the rapid research issue sweep"),
    ):
        categories[area] = main.add_parser(area, help=help_text).add_subparsers(dest="task", required=True)

    def command(area, task, help_text, run=None, arguments=()):
        sub = categories[area].add_parser(task, help=help_text)
        for name, kind in arguments:
            sub.add_argument(name, type=kind)
        if run is not None:
            sub.set_defaults(run=run)
        return sub

    command("pack", "preview", "check plan pins and list jobs",
            arguments=(("file", Path),)).set_defaults(
        stateless=lambda a: queue_pack.preview(apparatus.ROOT, queue_pack.read(a.file)))
    quick = command("pack", "quick-check", "preview the bundled quick-check pack")
    quick.set_defaults(stateless=lambda _a: queue_pack.preview(apparatus.ROOT, queue_pack.read(QUICK_CHECK)))
    add = command("pack", "import", "queue a pack once",
                  lambda db, a: queue_pack.enqueue(db, apparatus.ROOT, queue_pack.read(a.file), a.priority),
                  (("file", Path),))
    add.add_argument("--priority", type=int, default=0)
    command("pack", "list", "list imported packs", lambda db, _a: queue_pack.snapshot(db))
    command("pack", "report", "show one pack's stage history",
            lambda db, a: queue_pack.consistent_report(db, a.id), (("id", str),))
    command("pack", "export", "export receipts and raw terminal-stage artifacts",
            lambda db, a: queue_pack.export(db, apparatus.ROOT, a.id, a.file), (("id", str), ("file", Path)))

    command("plan", "preview", "compile a batch job matrix", arguments=(("file", Path),)).set_defaults(
        stateless=lambda a: {"jobs": native.validate(apparatus.ROOT, json_file(a.file))})
    command("plan", "save", "save an immutable plan version",
            lambda db, a: apparatus.apply(db, "native_make", {"plan": json_file(a.file)}), (("file", Path),))

    command("queue", "list", "list native runs, saved plans and events",
            lambda db, _a: apparatus.apply(db, "native_list", {}))
    add = command("queue", "add", "queue a saved plan ID",
                  lambda db, a: apparatus.apply(db, "native_queue", {"plan_id": a.id, "priority": a.priority}),
                  (("id", str),))
    add.add_argument("--priority", type=int, default=0)
    for task, help_text in (("cancel", "cancel a waiting run"), ("retry", "retry the same native run"),
                            ("priority", "change a waiting run's priority")):
        args = (("id", str), ("priority", int)) if task == "priority" else (("id", str),)
        command("queue", task, help_text, change_run, args)

    for task in ("pause", "resume"):
        command("worker", task, f"{task} claiming new work",
                lambda db, a: apparatus.apply(db, a.task, {}))

    command("evidence", "list", "list indexed evidence", lambda db, _a: apparatus.catalog_state(db))
    command("evidence", "inspect", "read an indexed JSON artifact by ID",
            lambda db, a: apparatus.apply(db, "inspect_artifact", {"artifact_id": a.id}), (("id", int),))
    command("evidence", "scan", "index repository evidence",
            lambda db, _a: apparatus.apply(db, "scan_repository", {}))
    from workbench import sprint
    command("sprint", "start", "queue the current frozen revision", lambda db, _: sprint.start(db))
    command("sprint", "list", "list sprint revisions and local runs", lambda db, _: sprint.desk(db))
    command("sprint", "report", "export all stage evidence", lambda db, a: sprint.report(db, a.id, True), (("id", str),))
    command("campaign", "list", "list symbolic campaigns",
            lambda db, _a: apparatus.operations.dashboard(db)["runs"])
    command("campaign", "submit", "queue a symbolic campaign JSON plan",
            lambda db, a: campaign.submit(db, json_file(a.file)), (("file", Path),))
    command("campaign", "report", "show a campaign's data and cases",
            lambda db, a: apparatus.apply(db, "brief", {"campaign_id": a.id}), (("id", str),))
    command("workspace", "list", "list saved workspace layouts", lambda db, _a: studio_layout.snapshot(db))
    command("workspace", "save", "save a layout revision",
            lambda db, a: studio_layout.save(db, json_file(a.file)), (("file", Path),))
    command("workspace", "history", "show revisions for one layout",
            lambda db, a: studio_layout.history(db, a.name), (("name", str),))

    for task, help_text in (("check", "validate a network pattern"), ("compile", "compile a reduction graph"),
                            ("probe", "run an exact symbolic cut screen")):
        command("pattern", task, help_text, arguments=(("file", Path),)).set_defaults(stateless=pattern)
    command("issues", "list", "list issue checks and their scope")
    sweep = command("issues", "run", "run checks into a fresh output directory",
                    arguments=(("directory", Path),))
    sweep.add_argument("--issues", type=int, nargs="+")
    sweep.add_argument("--timeout", type=int, default=120, help="seconds per check command")
    from modal import boolean_composites
    command("composite", "list", "list primitive and composite truth tables").set_defaults(
        stateless=lambda _a: list(boolean_composites.check_library()[0].values()))
    command("composite", "check", "show a component's instances and all reference rows",
            arguments=(("name", str),)).set_defaults(
        stateless=lambda a: boolean_composites.inspect_component(a.name))
    return parser


def change_run(db, args):
    return apparatus.apply(db, "native_change", {
        "run_id": args.id, "transition": args.task, "priority": getattr(args, "priority", 0)
    })


def main(argv=None):
    parser = parser_for_cli()
    args = parser.parse_args(argv)
    try:
        if args.area == "guide":
            print(guide())
            return 0
        if args.area == "launch":
            from workbench import launch
            options = ["--worker-only"] if args.worker_only else ["--port", str(args.port)]
            if args.stop_file:
                options.extend(["--stop-file", str(args.stop_file)])
            return launch.main(options, database=args.db)
        if args.area == "issues":
            from experiments import rapid_issue_sweep
            if args.task == "list":
                return rapid_issue_sweep.main(["--list"])
            options = [str(args.directory), "--timeout", str(args.timeout)]
            if args.issues:
                options.extend(["--issues", *map(str, args.issues)])
            return rapid_issue_sweep.main(options)
        if hasattr(args, "stateless"):
            result = args.stateless(args)
        else:
            with closing(apparatus.open_db(args.db)) as db:
                result = args.run(db, args)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, sqlite3.Error) as exc:
        parser.exit(2, f"workbench: {exc}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
