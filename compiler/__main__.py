"""Compile and verify finite temporal reference manifests."""
import argparse
import json
from pathlib import Path
from compiler import planner, verifier
from modal.composite_contract import read


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    c=sub.add_parser("compile");c.add_argument("request",type=Path);c.add_argument("output",type=Path)
    v=sub.add_parser("verify");v.add_argument("manifest",type=Path)
    a=p.parse_args()
    try:
        if a.action=="compile":
            m=planner.compile_schedule(read(a.request))
            with a.output.open("x",encoding="utf-8") as out:
                json.dump(m,out,indent=2,allow_nan=False);out.write("\n")
        else:m=read(a.manifest)
        print(json.dumps(verifier.verify(m),indent=2,allow_nan=False))
    except (ValueError,TypeError,KeyError,OSError,OverflowError) as e:
        p.exit(1,"Temporal reference rejected: "+str(e)+"\n")


if __name__=="__main__":
    main()
