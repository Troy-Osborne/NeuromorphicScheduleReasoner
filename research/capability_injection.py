"""Resolve explicit, revision-pinned capability dependencies without executing code."""
from research import adapter_contract as A


def resolve(manifests, grants, requested, dependencies):
    """Manifests are declarations; grants and dependencies are trusted operator inputs.

    A capability reference is (manifest SHA256, capability ID). Dependencies
    are explicit references, never paths, commands or automatically discovered code.
    Returns dependency-first order, not a runtime authorization token.
    """
    A.require(type(manifests) is list and len(manifests)<=32,"manifest limit")
    known={}
    for m in manifests:
        caps=A.manifest(m)
        digest=A.content_id(m)
        A.require(digest not in known,"duplicate manifest")
        known[digest]=(m,caps)
    A.require(type(grants) is set and len(grants)<=128 and type(dependencies) is dict
              and len(dependencies)<=128,"invalid operator policy")
    def ref(value):
        A.require(type(value) is tuple and len(value)==2 and A.digest(value[0])
                  and A.identifier(value[1]),"invalid capability reference")
        A.require(value[0] in known and value[1] in known[value[0]][1],"unavailable capability")
        return value
    for k in grants: ref(k)
    for k,values in dependencies.items():
        ref(k)
        A.require(type(values) is list and len(values)<=32,"invalid dependency list")
        for value in values: ref(value)
        A.require(len(set(values))==len(values),"duplicate dependency")
    order=[]; active=set(); done=set()
    def visit(k):
        ref(k)
        A.require(k in grants,"capability not granted")
        A.require(k not in active,"cyclic capability dependency")
        if k in done: return
        active.add(k)
        for d in dependencies.get(k,[]): visit(d)
        active.remove(k);done.add(k);order.append(k)
    visit(requested)
    return dict(schema="nsr.capability_plan/1",order=[dict(manifest_sha256=h,capability=c,
                project=known[h][0]["project"],revision=known[h][0]["revision"]) for h,c in order],
                execution_authority="none",status="resolved_declarations_only")


def bind_ports(source, target):
    """Explicit producer/consumer port type match, never an implicit unit conversion."""
    A.require(source["direction"]=="output" and target["direction"]=="input","wrong direction")
    for field in ("encoding","shape","unit","clock","missing"):
        A.require(source[field]==target[field],"incompatible port "+field)
    return dict(source=source["id"],target=target["id"],status="compatible_declarations_only")
