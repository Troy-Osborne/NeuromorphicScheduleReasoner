"""Checkpointed deterministic optimiser tournaments with optional full replay verification."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import platform
import sys
from experiments import experiment_batch as B
from workbench import campaign_journal as J, strategy_tournament as T, strategy_pool as P


def manifest(study):
    return dict(schema="nsr.tournament_session/1",study_sha256=P.digest(study),
                python=sys.version,platform=platform.platform(),
                sources={f.name:B.sha(f) for f in (Path(__file__),Path(J.__file__),
                                                  Path(T.__file__),Path(P.__file__))})


class Replay:
    def __init__(self,journal,verify=False):
        self.journal=journal;self.old=journal.events();self.i=0;self.verify=verify
        self.reused=0;self.fresh=0
    def emit(self,event):
        if self.i<len(self.old):
            P.require(J.digest(self.old[self.i])==J.digest(event),"Tournament replay diverged")
        else:
            P.require(not self.verify,"Incomplete tournament; resume before full verification")
            self.journal.add(event)
        self.i+=1
    def evaluate(self,w,p,seeds):
        if self.i<len(self.old):
            e=self.old[self.i]
            P.require(e["event"] in ("candidate_outcome","evaluation_outcome"),"Unexpected checkpoint event")
            result=e["result"]
            P.require(result["weights"]==list(w),"Checkpoint policy mismatch")
            expected=[(b,s) for b in p["benchmarks"] for s in seeds]
            P.require([(t["benchmark"],t["seed"]) for t in result["trials"]]==expected,
                      "Checkpoint trial grid mismatch")
            if self.verify:
                actual=T.evaluate(w,p,seeds)
                P.require(J.digest(actual)==J.digest(result),"Recomputed result differs")
                return actual
            self.reused+=1;return result
        P.require(not self.verify,"Incomplete evaluation")
        self.fresh+=1
        return T.evaluate(w,p,seeds)


def execute(directory,study=None,verify=False):
    root=Path(directory).resolve()
    if study is not None:
        P.require(not verify,"Cannot verify a new study")
        study=T.validate(study);root.mkdir(parents=True,exist_ok=False)
    with B.lock(root):
        if study is not None:
            J.atomic(root/"study.json",study)
            J.atomic(root/"manifest.json",manifest(study))
        else:study=T.validate(B.read(root/"study.json"))
        P.require(B.read(root/"manifest.json")==manifest(study),"Study or environment changed")
        journal=J.Journal(root);replay=Replay(journal,verify)
        result=T.experiment(study,replay.emit,replay.evaluate)
        P.require(replay.i>=len(replay.old),"Unexpected trailing checkpoint events")
        result_path=root/"result.json"
        if result_path.exists():
            P.require(J.digest(B.read(result_path))==J.digest(result),"Published result differs")
        else:
            P.require(not verify,"No published result")
            J.atomic(result_path,result)
        if not verify:journal.export()
        return dict(study_sha256=P.digest(study),reused_evaluations=replay.reused,
                    new_evaluations=replay.fresh,verified_by_recomputation=verify,
                    physical_status="unknown",result=str(result_path))


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    q=sub.add_parser("start");q.add_argument("study",type=Path);q.add_argument("directory",type=Path)
    for name in ("resume","verify"):
        q=sub.add_parser(name);q.add_argument("directory",type=Path)
    a=p.parse_args(argv)
    print(json.dumps(execute(a.directory,B.read(a.study) if a.action=="start" else None,
                             a.action=="verify"),indent=2))


if __name__=="__main__":main()
