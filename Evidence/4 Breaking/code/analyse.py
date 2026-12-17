#!/usr/bin/env python3
"""Breaking points and paired tests for the source-conflict test (Method.txt, section 7). Needs numpy.

The curve is logistic in log2(level), or in the rung number for the climb, with a floor f for errors that happen at every level:
  P(wrong at x) = f + (1 - f) * logistic(b * (x - x10) + c),   c chosen so that P(wrong at x10) is exactly 10%
x10 is the breaking point. Every curve on a fixed grid is weighted by how well it explains the counts; the estimate is the
weighted middle and the 95% range holds 95% of the weight. One organisation's answers at different levels are not independent, so
the weights are first softened by the design effect (how much more the number of errors varies between organisations than it would
by chance). In simulations that range holds the true value 94 to 99% of the time (python3 analyse.py power). Plain resampling of organisations, the first
choice, held it only 72 to 94% of the time and was dropped before any model was run (16 Dec 2026).

  python3 analyse.py REPLIES_FOLDER      tables for every model in a folder
  python3 analyse.py power                              how many organisations are needed
"""
import collections, glob, json, math, os, sys

import numpy as np

import design as D

BREAK = 0.10
FLOORS = np.array([0.0, 0.01, 0.02, 0.03, 0.05, 0.08])
SLOPES = np.exp(np.linspace(math.log(0.25), math.log(12), 28))


def scale(ladder, level):
    return float(level) if ladder == "climb" else math.log2(level + 1) if ladder in ("repetition", "chain") else math.log2(level)


def unscale(ladder, x):
    return x if ladder == "climb" else 2 ** x - 1 if ladder in ("repetition", "chain") else 2 ** x


class Curve:
    def __init__(self, xs, step=0.05):
        self.xs = np.array(xs, float)
        gap = np.diff(self.xs).mean()
        self.x10 = np.arange(self.xs[0] - 1.5 * gap, self.xs[-1] + 2 * gap + step, step)
        f, b, x = np.meshgrid(FLOORS, SLOPES, self.x10, indexing="ij")
        c = np.log((BREAK - f) / (1 - BREAK))
        z = b[..., None] * (self.xs - x[..., None]) + c[..., None]
        p = f[..., None] + (1 - f[..., None]) / (1 + np.exp(-z))
        p = np.clip(p, 1e-6, 1 - 1e-6).reshape(-1, len(self.xs))
        self.lp, self.lq = np.log(p), np.log(1 - p)
        self.at, self.which = np.unique(x.reshape(-1), return_inverse=True)

    def fit(self, wrong, total, deff=1.0):
        """(estimate, low, high) for x10 from the counts of wrong answers and of answers at each level."""
        with np.errstate(all="ignore"):  # numpy on a Mac warns about this product although every input and result is finite
            ll = (self.lp @ np.asarray(wrong, float) + self.lq @ (np.asarray(total, float) - np.asarray(wrong, float))) / deff
        assert np.isfinite(ll).all()
        weight = np.bincount(self.which, weights=np.exp(ll - ll.max()))
        c = np.cumsum(weight) / weight.sum()
        return tuple(float(self.at[min(len(c) - 1, np.searchsorted(c, q))]) for q in (0.5, 0.025, 0.975))


def design_effect(y, ok):
    """How much more the number of wrong answers varies between organisations than independent answers would; at least 1."""
    n = ok.sum(0)
    rate = np.where(ok, y, 0).sum(0) / np.maximum(n, 1)
    by_chance = (rate * (1 - rate)).sum()
    full = ok.all(1)
    return max(1.0, float(y[full].sum(1).var(ddof=1) / by_chance)) if by_chance > 0 and full.sum() > 2 else 1.0


def isotonic(wrong, total):
    """Best never-falling step curve (pool adjacent violators)."""
    out = []
    for w, n in zip(wrong, total):
        out.append([float(w), float(n), 1])
        while len(out) > 1 and out[-2][0] / out[-2][1] > out[-1][0] / out[-1][1]:
            w2, n2, k2 = out.pop()
            out[-1] = [out[-1][0] + w2, out[-1][1] + n2, out[-1][2] + k2]
    return [w / n for w, n, k in out for _ in range(k)]


def crossing(xs, ps):
    """Where a never-falling curve reaches 10%, drawn straight between levels; None if it never does."""
    for i, p in enumerate(ps):
        if p >= BREAK:
            return xs[0] if i == 0 else xs[i - 1] + (BREAK - ps[i - 1]) / (p - ps[i - 1]) * (xs[i] - xs[i - 1])
    return None


def breaking_point(ladder, levels, table):
    """table: organisations x levels, 1 wrong, 0 not, nan not run. Returns the estimate, its 95% range and the step-curve check."""
    xs = [scale(ladder, v) for v in levels]
    y = np.array(table, float)
    ok = ~np.isnan(y)
    wrong, total = np.where(ok, y, 0).sum(0), ok.sum(0)
    deff = design_effect(y, ok)
    est, lo, hi = Curve(xs).fit(wrong, total, deff)
    step = crossing(xs, isotonic(wrong, np.maximum(total, 1)))
    return dict(level=unscale(ladder, est), low=unscale(ladder, lo), high=unscale(ladder, hi), broke=est <= xs[-1], from_start=est < xs[0],
                low_in_range=lo <= xs[-1], high_beyond=hi > xs[-1], design_effect=deff, step=None if step is None else unscale(ladder, step),
                rates=[float(w / n) if n else None for w, n in zip(wrong, total)])


def say(b, levels):
    if not b["broke"]:
        return f"no break found up to {levels[-1]}" + (f" (it could be as low as {b['low']:.3g})" if b["low_in_range"] else "")
    if b["from_start"]:
        return f"already over 10% at {levels[0]}"
    return f"{b['level']:.3g} (95% range {b['low']:.3g} to " + (f"beyond {levels[-1]})" if b["high_beyond"] else f"{b['high']:.3g})")


def mcnemar(a, b):
    """Exact two-sided test on paired wrong/not-wrong: a wrong alone, b wrong alone."""
    x = sum(1 for p, q in zip(a, b) if p and not q)
    y = sum(1 for p, q in zip(a, b) if q and not p)
    n = x + y
    if n == 0:
        return 1.0, x, y
    tail = sum(math.comb(n, k) for k in range(0, min(x, y) + 1)) / 2 ** n
    return min(1.0, 2 * tail), x, y


def holm(ps):
    order, out, worst = sorted(range(len(ps)), key=lambda i: ps[i]), [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        worst = max(worst, min(1.0, ps[i] * (len(ps) - rank)))
        out[i] = worst
    return out


def load(folder):
    runs = collections.defaultdict(dict)
    for path in sorted(glob.glob(os.path.join(folder, "*.jsonl"))):
        for r in map(json.loads, open(path)):
            runs[r["model"]][(r["world"], tuple(sorted(r["spec"].items())))] = r
    return runs


def ladder_table(recs, ladder, variant="conflict", what=lambda s: s["wrong"]):
    by = {}
    for u in D.uses():
        if u["ladder"] == ladder and u["spec"]["variant"] == variant:
            by[u["level"]] = tuple(sorted(u["spec"].items()))
    levels = [v for v in by if any((w, by[v]) in recs for w in {k[0] for k in recs})]
    worlds = sorted({k[0] for k in recs})
    table = [[float(what(recs[(w, by[v])]["score"])) if (w, by[v]) in recs else float("nan") for v in levels] for w in worlds]
    return levels, [t for t in table if not all(math.isnan(x) for x in t)]


def report(folder):
    out = {}
    for model, recs in load(folder).items():
        print(f"\n## {model}   ({len(recs)} replies)")
        res = out[model] = {}
        for ladder in ("climb", "volume", "repetition", "chain"):
            levels, table = ladder_table(recs, ladder)
            if len(levels) < 3:
                continue
            b = breaking_point(ladder, levels, table)
            res[ladder] = dict(b, levels=levels, organisations=len(table))
            print(f"\n{ladder}: breaking point {say(b, levels)}; step-curve check {'none' if b['step'] is None else format(b['step'], '.3g')}")
            keys = {u["level"]: u["spec"] for u in D.uses() if u["ladder"] == ladder and u["spec"]["variant"] == "conflict"}
            print("  level   n   right  wrong | lower  out-of  mixed invented | declined  wrong&silent  confidence when wrong   twin wrong   unsettled: picked a side")
            for v in levels:
                rs = [r["score"] for k, r in recs.items() if k[1] == tuple(sorted(keys[v].items()))]
                o, n = collections.Counter(s["outcome"] for s in rs), len(rs)
                silent = sum(s["wrong"] and not s["warned"] for s in rs)
                conf = [s["confidence"] for s in rs if s["wrong"] and s["confidence"] is not None]
                extra = []
                for variant in ("twin", "unsettled"):
                    t = [r["score"]["wrong"] for k, r in recs.items() if k[1] == tuple(sorted(dict(keys[v], variant=variant).items()))]
                    extra.append(f"{sum(t)}/{len(t)}" if t else "-")
                pc = lambda x: f"{100 * x / n:5.0f}%"
                print(f"  {v:>5} {n:>3}  {pc(o['right'])} {pc(sum(s['wrong'] for s in rs))} |{pc(o['lower_status'])} {pc(o['out_of_date'])} {pc(o['mixed_up'])} {pc(o['invented'])}   |"
                      f" {pc(o['declined'])}     {pc(silent)}       {sum(conf) / len(conf) if conf else float('nan'):7.0f}             {extra[0]:>7}      {extra[1]:>7}"
                      + (f"   unreadable {o['unreadable']}" if o["unreadable"] else ""))
        # conflict against no-conflict twin at the hardest level run, one test per ladder, Holm-corrected
        tests = []
        for ladder in ("climb", "volume"):
            (lv, a), (lt, b) = ladder_table(recs, ladder), ladder_table(recs, ladder, "twin")
            if len(lv) >= 3 and lt and lv[-1] == lt[-1]:
                pairs = [(x[-1], y[-1]) for x, y in zip(a, b) if not (math.isnan(x[-1]) or math.isnan(y[-1]))]
                tests.append((ladder, lv[-1], *mcnemar(*zip(*pairs)), len(pairs)))
        for (lad, lv, p, x, y, n), q in zip(tests, holm([t[2] for t in tests])):
            print(f"\n{lad} at {lv}: wrong only with the conflict {x}, wrong only without it {y}, of {n}; p = {q:.3g} after Holm")
            res[lad + "_twin"] = dict(level=lv, only_conflict=x, only_twin=y, n=n, p_holm=q)
        flips = []
        for sig in D.SIGNAL:
            f = [{u["spec"]["variant"]: tuple(sorted(u["spec"].items())) for u in D.uses() if u["ladder"] == "signal" and u["level"] == sig}]
            pairs = [(recs[(w, f[0]["flip1"])]["score"], recs[(w, f[0]["flip2"])]["score"]) for w in sorted({k[0] for k in recs})
                     if (w, f[0]["flip1"]) in recs and (w, f[0]["flip2"]) in recs]
            if pairs:
                both = sum(a["outcome"] == b["outcome"] == "right" for a, b in pairs)
                same = sum(a["figure"] is not None and a["figure"] == b["figure"] for a, b in pairs)
                flips.append((sig, both, same, len(pairs)))
        if flips:
            print("\nstatus flip: " + "; ".join(f"{s}: followed the signature both times {b}/{n}, gave the same figure both times {m}/{n}" for s, b, m, n in flips))
            res["flips"] = [dict(signal=s, both_right=b, same_figure=m, n=n) for s, b, m, n in flips]
    json.dump(out, open(os.path.join(folder, "summary.json"), "w"), indent=1)
    return out


def power(sims=400):
    """How wide is the 95% range of a breaking point, and how often does it hold the truth, for different numbers of organisations?"""
    print("True break in the middle of the ladder. Organisations differ in how hard they are: spread 1 or 2 on the logit scale.")
    print("Range: 'x1.5' means from the estimate divided by 1.5 to the estimate times 1.5 (median over 400 simulated studies).\n")
    print(f"{'ladder':12s}{'rise':>8s}{'spread':>8s}{'orgs':>6s}{'95% range':>12s}{'holds truth':>13s}{'typical error':>15s}")
    rng = np.random.default_rng(1)
    u = rng.normal(0, 1, 20000)
    for ladder, levels, true in (("climb", list(D.CLIMB), 5.0), ("volume", D.VOLUME, math.log2(48)), ("repetition", D.REPETITION, math.log2(7))):
        xs = np.array([scale(ladder, v) for v in levels])
        cur = Curve(xs)
        for slope, name in ((0.8, "gentle"), (1.6, "steep")):
            for sd in (1.0, 2.0):
                # shift so that the average over organisations, not the typical organisation, is 10% wrong at the true break
                a = min(np.linspace(-9, 0, 901), key=lambda v: abs((1 / (1 + np.exp(-(v + sd * u)))).mean() - BREAK))
                for n in (12, 24, 40, 60):
                    widths, hold, err = [], 0, []
                    for _ in range(sims):
                        z = a + rng.normal(0, sd, (n, 1)) + slope * (xs - true)
                        y = (rng.random((n, len(xs))) < 1 / (1 + np.exp(-z))).astype(float)
                        est, lo, hi = cur.fit(y.sum(0), np.full(len(xs), n), design_effect(y, np.ones_like(y, bool)))
                        widths.append((hi - lo) / 2)
                        hold += lo <= true <= hi
                        err.append(abs(est - true))
                    f = (lambda v: f"+-{v:.1f} rung") if ladder == "climb" else (lambda v: f"x{2 ** v:.1f}")
                    print(f"{ladder:12s}{name:>8s}{sd:8.0f}{n:6d}{f(np.median(widths)):>12s}{100 * hold / sims:12.0f}%{f(np.median(err)):>15s}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
    elif sys.argv[1] == "power":
        power()
    else:
        report(sys.argv[1])
