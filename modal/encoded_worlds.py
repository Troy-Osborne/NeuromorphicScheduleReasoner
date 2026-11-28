"""Exact, finite Kripke experiments over typed components. Python stdlib only."""
from fractions import Fraction
from math import isqrt

WIDTH = {"real": 1, "complex": 2, "quaternion": 4, "octonion": 8, "sedenion": 16}
TASKS = (*WIDTH, "text", "bits", "graph")
OPS = ("add", "minus", "difference", "multiply", "negate", "inverse", "square")


SELECTORS = (*TASKS, *(f"{kind}.{op}" for kind in WIDTH for op in OPS))


def selected_experiment(selector, index):
    if "." not in selector:
        return experiment(selector, index)
    kind, op = selector.split(".")
    return experiment(kind, index * len(OPS) + OPS.index(op))


def prolog_model(result):
    """Export the two-successor frame to modal_logic:evaluate/4."""
    facts = [f"fact({world},equals_reference,{str(value).lower()})"
             for world, value in result["equals_reference"].items() if value is not None]
    return ("model([root,reference,variant],"
            "[edge(root,compare,reference),edge(root,compare,variant)],"
            "[closed(root,compare)],[" + ",".join(facts) + "])")


def add(x, y):
    return tuple(a + b for a, b in zip(x, y, strict=True))


def negate(x):
    return tuple(-a for a in x)


def conjugate(x):
    return (x[0], *negate(x[1:]))


def multiply(x, y):
    """Cayley–Dickson convention (a,b)(c,d)=(ac-conj(d)b, da+b conj(c))."""
    if len(x) == len(y) == 1:
        return (x[0] * y[0],)
    n = len(x) // 2
    a, b, c, d = x[:n], x[n:], y[:n], y[n:]
    return (add(multiply(a, c), negate(multiply(conjugate(d), b)))
            + add(multiply(d, a), multiply(b, conjugate(c))))


def component(op, x, y):
    if not x or len(x) != len(y) or len(x) not in WIDTH.values():
        raise ValueError("unsupported component dimensions")
    if op == "add":
        return add(x, y)
    if op in ("minus", "difference"):
        return add(x, negate(y))
    if op == "multiply":
        return multiply(x, y)
    if op == "square":
        return multiply(x, x)
    if op == "negate":
        return negate(x)
    if op == "inverse":
        norm = sum(a * a for a in x)
        return tuple(Fraction(a, norm) for a in conjugate(x)) if norm else None
    raise ValueError(op)


def from_vector(kind, coordinates):
    """Read a numeric vector as ordered coefficients in the named basis."""
    if kind not in WIDTH or len(coordinates) != WIDTH[kind]:
        raise ValueError("wrong coefficient count")
    if any(type(v) not in (int, Fraction, str) for v in coordinates):
        raise ValueError("use integers or rational strings")
    return tuple(Fraction(v) for v in coordinates)


def to_vector(value):
    return [str(v) for v in value]


def utf8_bits(text):
    return tuple(bool(byte & (1 << i)) for byte in text.encode("utf8") for i in range(7, -1, -1))


def bits_utf8(bits):
    if len(bits) % 8 or any(type(b) is not bool for b in bits):
        raise ValueError("expected whole bytes of Boolean values")
    return bytes(sum(int(v) << (7-i) for i, v in enumerate(bits[j:j+8]))
                 for j in range(0, len(bits), 8)).decode("utf8")


def rewrite(edges, before, after):
    """Replace a directed edge; canonical ordering preserves a simple graph."""
    if before not in edges:
        raise ValueError("missing edge")
    return sorted((set(edges) - {before}) | {after})


def unpack(index):
    """Diagonal enumeration of ordered natural-number pairs."""
    row = (isqrt(8 * index + 1) - 1) // 2
    b = index - row * (row + 1) // 2
    return row - b, b


def vector(code, width):
    if width == 1:
        return (-(code + 1)//2 if code % 2 else code//2,)
    left, right = unpack(code)
    return vector(left, width//2) + vector(right, width//2)


def verdict(values, closed):
    # Same partial modal convention as modal_logic.pl; None denotes unknown.
    box = False if False in values else True if closed and None not in values else None
    diamond = True if True in values else False if closed and None not in values else None
    return {"box": box, "diamond": diamond}


def experiment(task, index):
    if type(index) is not int or index < 0 or task not in TASKS:
        raise ValueError("unknown task or invalid case index")
    a, b = unpack(index)
    if task in WIDTH:
        pair, position = divmod(index, len(OPS))
        a, b = unpack(pair)
        width = WIDTH[task]
        if pair == 0:
            # An informative first cycle: two basis units (2 and 3 for reals).
            x = tuple(int(i == 1) for i in range(width)) if width > 1 else (2,)
            y = tuple(int(i == (2 if width > 2 else 0)) for i in range(width)) if width > 1 else (3,)
        else:
            a, b = unpack(pair - 1)
            x, y = vector(a, width), vector(b, width)
        op = OPS[position]
        value = component(op, x, y)
        swapped = component(op, y, x)
        inputs = [list(x), list(y)]
        original = None if value is None else to_vector(value)
        changed = None if swapped is None else to_vector(swapped)
        action = "swap_inputs"
    elif task == "graph":
        op = "edge_reversal"
        edges = [(a, b)]
        inputs, original = [edges], edges
        changed = rewrite(edges, (a, b), (b, a))
        action = "reverse_edge"
    else:
        # Two scalar Unicode characters; skip the surrogate range.
        def scalar(i):
            i %= 0x110000 - 0x800
            return chr(i if i < 0xd800 else i + 0x800)
        sample = scalar(a) + scalar(b)
        bits = utf8_bits(sample)
        inputs = [sample]
        if task == "text":
            op, action = "utf8_roundtrip", "encode_decode"
            original, changed = sample, bits_utf8(bits)
        else:
            op, action = "bit_vector", "reverse_vector"
            original, changed = list(bits), list(reversed(bits))
    worlds = {"reference": original, "variant": changed}
    facts = {w: None if original is None or v is None else original == v for w,v in worlds.items()}
    return {"scope": "exact_symbolic", "task": task, "case": index, "operation": op,
            "inputs": inputs, "intervention": action, "world_values": worlds,
            "edges": [["root", "compare", w] for w in worlds], "closed": [["root", "compare"]],
            "equals_reference": facts, **verdict(list(facts.values()), True)}
