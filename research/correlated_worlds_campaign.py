"""Matched bounded comparison of legacy row bounds and correlated-world reasoning."""
import argparse
import json
import time
from pathlib import Path

from modal import correlated_worlds as W
from research import adaptive_partial_campaign as A


def run(folder, smoke=False):
    folder.mkdir(parents=True, exist_ok=False)
    seeds=list(range(240, 241 if smoke else 252))
    sizes=[6] if smoke else list(A.SIZES)
    manifest=dict(schema="nsr.correlated_worlds_campaign/1", seeds=seeds, sizes=sizes,
                  source_hashes={p.name:__import__("hashlib").sha256(p.read_bytes()).hexdigest()
                                 for p in (Path(__file__),Path(W.__file__),*A.SOURCES)},
                  scope="synthetic_development_only")
    A.atomic(folder/"manifest.json",manifest)
    totals=dict(cases=0,legacy_decided=0,correlated_decided=0,joint_improvements=0,
                bounded_fallbacks=0,legacy_cpu_seconds=0.,correlated_cpu_seconds=0.)
    for size in sizes:
        for seed in seeds:
            oracle,model,rows=A.fixture(seed,size)
            start=time.process_time()
            old=A.verdict(model,rows)
            old_time=time.process_time()-start
            start=time.process_time()
            new=W.assess(model,rows)
            new_time=time.process_time()-start
            expected=oracle["expected_table"]
            actual=A.C.execute(oracle)["observed_table"]
            matches=all(expected[i]==actual[i] for i in rows)
            if (new["verdict"]=="guaranteed" and not matches or
                    new["verdict"]=="impossible" and matches):
                raise AssertionError("unsound correlated verdict")
            if old["verdict"]!="unknown" and new["verdict"] != {
                    "entailed":"guaranteed","contradicted":"impossible"}[old["verdict"]]:
                raise AssertionError("legacy definitive result lost")
            decided=new["verdict"] in ("guaranteed","impossible")
            record=dict(seed=seed,size=size,model=model,legacy=old,correlated=new,
                        oracle_goal_matches=matches,legacy_cpu_seconds=old_time,
                        correlated_cpu_seconds=new_time)
            A.atomic(folder/f"case-{size}-{seed}.json",record)
            totals["cases"]+=1
            totals["legacy_decided"]+=int(old["verdict"]!="unknown")
            totals["correlated_decided"]+=int(decided)
            totals["joint_improvements"]+=int(decided and old["verdict"]=="unknown")
            totals["bounded_fallbacks"]+=int(new["method"]!="exact_correlated_bdd")
            totals["legacy_cpu_seconds"]+=old_time
            totals["correlated_cpu_seconds"]+=new_time
            A.atomic(folder/"progress.json",totals)
    summary=dict(**totals,manifest_sha256=A.digest(manifest),scope=manifest["scope"],
                 physical_status="unknown",execution_authority="none")
    A.atomic(folder/"summary.json",summary)
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--smoke",action="store_true")
    args=parser.parse_args()
    print(json.dumps(run(args.folder,args.smoke),indent=2))
