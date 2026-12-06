"""Start the local workbench and its unattended worker together."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from workbench import apparatus as A, auto_work


def tick(db):
    try:
        return A.Q.step(db, passive=True)
    except (ValueError, RuntimeError, ArithmeticError) as exc:
        db.execute("UPDATE operator SET fault=?, heartbeat=?", (f"{type(exc).__name__}: {exc}",time.time()))
        return None


def main(argv=None, *, database=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker-only", action="store_true")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--stop-file", type=Path, help="Exit when this file appears")
    args = parser.parse_args(argv)
    stop_file = args.stop_file.resolve() if args.stop_file else None
    database = Path(database).resolve() if database is not None else A.DB
    os.chdir(A.ROOT)
    db = A.open_db(database)
    from workbench import catalog
    catalog.scan(db, A.ROOT)
    from workbench.native import Worker
    worker = Worker(db, A.ROOT)
    server = auto_process = None
    try:
        if not args.worker_only:
            if not shutil.which("swipl"):
                parser.error("Install SWI-Prolog or use --worker-only with a CLI campaign")
            if not 1 <= args.port <= 65535:
                parser.error("invalid port")
            server = subprocess.Popen(["swipl","-q","-s","workbench/workbench.pl","-g",
                f"workbench:serve({args.port}),thread_get_message(_)"],env=dict(os.environ,NSR_DATA_ROOT=str(A.paths.ACTIVE),NSR_PYTHON=sys.executable,NSR_WORKBENCH_DB=str(database)))
            print(f"Local desk: http://127.0.0.1:{args.port}/",flush=True)
        while server is None or server.poll() is None:
            if stop_file and stop_file.exists():
                return 0
            if (auto_process is None or auto_process.poll() is not None) and auto_work.waiting(db):
                auto_process = subprocess.Popen([sys.executable, "-m", "workbench.auto_work",
                                                 "--db", str(database)])
            worker.tick()
            A.sprint.tick(db)
            result = tick(db)
            time.sleep(.25 if result else 1)
        return server.returncode
    except KeyboardInterrupt:
        return 0
    finally:
        if server is not None and server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
        worker.close()
        db.close()


if __name__ == "__main__":
    sys.exit(main())
