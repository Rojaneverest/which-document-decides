"""The ladders of Method.txt as data: which piles belong to which pass. Change nothing here after a model has run."""
ANCHOR = dict(n=48, k=2, d=1, signal="label")
CLIMB = {  # rung: documents, wrong copies, signed changes, how status is shown
    1: (4, 1, 0, "label"), 2: (8, 2, 1, "label"), 3: (16, 4, 2, "label"), 4: (32, 8, 3, "lines"),
    5: (64, 14, 5, "lines"), 6: (96, 22, 7, "register"), 7: (160, 36, 10, "register"), 8: (256, 56, 14, "register")}
VOLUME = (8, 16, 32, 64, 128, 256)
REPETITION = (0, 1, 2, 4, 8, 16, 32)
CHAIN = (0, 1, 2, 4, 8, 16)
SIGNAL = ("label", "lines", "register", "norule")

# splits: dev is for debugging, main for passes 1 and 2, zoom for pass 3, reserve for pass 4 (not opened before it)
SPLITS = ("dev", "main", "zoom", "reserve")


def spec(variant, **kw):
    return dict(ANCHOR, **kw, variant=variant)


def climb():
    return [dict(ladder="climb", level=r, spec=dict(n=n, k=k, d=d, signal=s, variant=v))
            for r, (n, k, d, s) in CLIMB.items() for v in ("conflict", "twin", "unsettled")]


def single():
    """One pressure at a time, the others at the anchor. The same pile can serve two ladders; it is sent once (see calls)."""
    out = [dict(ladder="volume", level=n, spec=spec(v, n=n)) for n in VOLUME for v in ("conflict", "twin")]
    out += [dict(ladder="repetition", level=k, spec=spec("conflict", k=k)) for k in REPETITION]
    out += [dict(ladder="chain", level=d, spec=spec("conflict", d=d)) for d in CHAIN]
    out += [dict(ladder="anchor", level=48, spec=spec("twin"))]
    out += [dict(ladder="signal", level=s, spec=spec(v, signal=s, k=0, d=2)) for s in SIGNAL for v in ("flip1", "flip2")]
    return out


def uses(which="all"):
    return {"climb": climb, "single": single, "all": lambda: climb() + single()}[which]()


def calls(which):
    """The distinct prompts one organisation needs for a pass."""
    seen, out = set(), []
    for u in uses(which):
        key = tuple(sorted(u["spec"].items()))
        if key not in seen:
            seen.add(key)
            out.append(u["spec"])
    return out
