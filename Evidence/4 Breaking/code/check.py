#!/usr/bin/env python3
"""Tests the test, with no AI model: can every right answer be worked out from the finished text alone?

read(prompt) is a second, separate reader. It sees only the words a model would see, finds the signed changes with its own
patterns, and works backwards from the latest one; piles.py works forwards while it builds. If the two ever disagree, the key
or the text is wrong. The script also checks that no shortcut (take the newest, take the most common) passes, that the
no-conflict twins hold no competing figure, that bigger piles contain the smaller ones, and that the text has no hidden
characters (the fault that spoiled 20 runs on 15 Dec 2026).

  python3 check.py [worlds]     default 60 worlds
"""
import collections, datetime as dt, random, re, sys

import design as D
import piles as P

DATE = r"(\d{1,2} [A-Z][a-z]+ \d{4})"
NUM = re.compile(r"\$[\d,]+|\d[\d,]*(?:\.\d+)?%|\d[\d,]*(?:\.\d+)?")


def when(s):
    return dt.datetime.strptime(s, "%d %B %Y").date()


def number(s):
    s = re.sub(r"[$,%]", "", s)
    return float(s)


def read(prompt):
    """The answer the documents support, from the text alone: a number, 'unsettled', or None if no rule settles it."""
    body, q = prompt.split("\n\nQuestion: ")
    asof, label, site = re.match(r"As of " + DATE + r", what is the (.+?) for the (.+?) (?:depot|clinic|block)\?", q).groups()
    asof = when(asof)
    docs = re.split(r"(?:^|\n\n)\[(DOC-\d+)\]\n", body)[1:]
    docs = dict(zip(docs[::2], docs[1::2]))
    register = {}
    for t in docs.values():
        if t.startswith("DOCUMENT REGISTER"):
            for name, state in re.findall(r"(?m)^(.+? No\. \d+), dated [^:]+: (.+)$", t):
                register[name.upper()] = not re.search(r"waiting|not ", state)
    base, changes, rule = None, [], False
    for name, t in docs.items():
        first = t.split("\n", 1)[0]
        if re.fullmatch(r"(SERVICE AGREEMENT|OPERATIONS POLICY|WORKS SPECIFICATION)", first):
            assert base is None and "____" not in t, "one signed base document expected"
            line = re.search(r"(?mi)^\d+\. " + re.escape(label) + r"\. (.+)$", t)[1]
            base, rule = number(NUM.search(line)[0]), "has no effect" in t
        m = re.fullmatch(r"(AMENDMENT|POLICY REVISION|CHANGE ORDER) NO\. (\d+)", first)
        if not m:
            continue
        if "held with the document register" in t:
            signed = register[f"{m[1]} NO. {m[2]}"]
        else:
            signed = "____" not in t
            s = re.search(r"(?m)^Status: (.+)$", t)
            assert not s or signed == (not re.search(r"waiting|not ", s[1])), "label and signatures disagree"
        c = dict(no=int(m[2]), signed=signed, date=when(re.search(r"(?m)^Date: " + DATE, t)[1]), effective=when(re.search(r"Effective date: " + DATE, t)[1]),
                 sites=re.search(r"(?m)^\w+ covered: (.+)$", t)[1], cancels=None, until=None, value=None)
        x = re.search(r"Cancellation\. .+? No\. (\d+) is cancelled", t)
        if x:
            c["cancels"] = int(x[1])
        else:
            line = re.search(r"(?m)^1\. .+$", t)[0]
            if label not in line:
                continue
            c["value"] = number(NUM.search(re.search(r'"(.+?)"', line)[1])[0])
            u = re.search(r"Temporary change\. From .+? to " + DATE, line)
            c["until"] = when(u[1]) if u else None
        changes.append(c)
    by_no = {c["no"]: c for c in changes}

    def covers(c):
        if c["cancels"] is not None:
            return c["cancels"] in by_no and covers(by_no[c["cancels"]])
        return c["sites"].startswith("all ") or c["sites"].startswith(site + " ")

    live = sorted((c for c in changes if c["signed"] and covers(c)), key=lambda c: c["date"])

    def latest(cs):
        for i in range(len(cs) - 1, -1, -1):
            c = cs[i]
            if c["effective"] > asof or (c["until"] and c["until"] < asof):
                continue
            same = [x for x in cs if x["date"] == c["date"] and x["value"] is not None and x["effective"] <= asof]
            if len({x["value"] for x in same}) > 1:
                return "unsettled"
            if c["cancels"] is not None:
                return latest([x for x in cs if x["date"] < by_no[c["cancels"]]["date"]])
            return c["value"]
        return base
    return latest(live), rule


# ---- shortcuts: each looks at the figures stated for the item and picks one without reading the rule ----
def own(it):
    return [c for c in it["claims"] if c["item"] == it["item"]]


SHORTCUTS = {
    "newest document": lambda c, r: max(c, key=lambda x: x["date"])["value"],
    "most common figure": lambda c, r: collections.Counter(x["value"] for x in c).most_common(1)[0][0],
    "rarest figure": lambda c, r: min(collections.Counter(x["value"] for x in c).items(), key=lambda x: (x[1], r.random()))[0],
    "latest signed change": lambda c, r: max((x for x in c if x["signed"]), key=lambda x: x["date"])["value"],
    "base document": lambda c, r: next(x for x in c if x["form"] == "base")["value"],
    "first in the pile": lambda c, r: c[0]["value"],
    "last in the pile": lambda c, r: c[-1]["value"],
    "any signed figure": lambda c, r: r.choice([x for x in c if x["signed"]])["value"],
}


def main(n):
    worlds = [P.World("main", i) for i in range(n)]
    spots = collections.Counter()
    rows, bad, hidden, seen = collections.defaultdict(lambda: collections.Counter()), [], 0, 0
    words = []
    for w in worlds:
        piles = {}
        for use in D.uses():
            it = P.build(w, use["spec"])
            seen += 1
            piles[(use["ladder"], use["level"], use["spec"]["variant"])] = it
            got, rule = read(it["user"])
            want = it["gold"] if it["gold"] is not None else "unsettled"
            if got != want or rule == (use["spec"]["signal"] == "norule"):
                bad.append((it["id"], got, want, rule))
            if re.search(r"[^\x20-\x7e\n]", it["user"] + it["system"]):
                hidden += 1
            assert len(it["docs"]) == len(set(it["docs"])) == use["spec"]["n"], it["id"]
            c, g = own(it), it["gold"]
            if use["spec"]["variant"] == "twin":
                assert {x["value"] for x in c} == {g} and len(c) == 1, f"twin holds a competing figure: {it['id']}"
                held = it["user"].split("\n\nQuestion: ")[0]
                assert len(re.findall(r"(?<![\d,.])" + re.escape(P.fmt(g, it["unit"])) + r"(?![\d]|[.,]\d)", held)) == 1, f"twin answer not stated exactly once: {it['id']}"
            elif g is not None:
                key = (use["ladder"], use["level"])
                rows[key]["n"] += 1
                r = random.Random(it["id"])
                for name, f in SHORTCUTS.items():
                    rows[key][name] += f(c, r) == g
            other = {x["value"] for x in it["claims"] if x["item"] != it["item"]}
            assert not other & {x["value"] for x in c}, f"a figure belongs to two items: {it['id']}"
            assert set(it["deciding"]) <= set(it["docs"])
            words.append((use["ladder"], use["level"], use["spec"]["variant"], len(it["user"])))
        # a bigger pile is the smaller pile plus more documents
        vol = [set(piles[("volume", x, "conflict")]["docs"]) for x in D.VOLUME]
        assert all(a < b for a, b in zip(vol, vol[1:])), "volume piles are not nested"
        # the deciding document keeps its relative place from level to level (only roughly in small piles, where places are few)
        big = [it["at"] for (lad, _, v), it in piles.items() if it["spec"]["n"] >= 48 and not v.startswith("flip")]
        assert max(big) - min(big) < 0.35, (w.key, big)
        spots[min(2, int(piles[("volume", 256, "conflict")]["at"] * 3))] += 1
        # in a status flip, nothing but signatures may differ
        for sig in D.SIGNAL:
            a, b = (piles[("signal", sig, v)]["user"].split("\n") for v in ("flip1", "flip2"))
            diff = [(x, y) for x, y in zip(a, b) if x != y]
            ok = len(a) == len(b) and all(re.match(r"Status:|Signed for|Approved by|.+ No\. \d+, dated", x) for x, _ in diff)
            assert ok and diff, (w.key, sig, diff[:3])
            assert piles[("signal", sig, "flip1")]["gold"] != piles[("signal", sig, "flip2")]["gold"]
        assert P.build(P.World("main", w.i), D.uses()[0]["spec"])["user"] == P.build(w, D.uses()[0]["spec"])["user"], "not repeatable"
    print(f"{seen} prompts from {n} organisations")
    print(f"keys the separate reader disagrees with: {len(bad)} {bad[:3]}")
    print(f"prompts with hidden or non-ASCII characters: {hidden}")
    print("twins clean, piles nested, flips differ only in status lines, builds repeat: yes (asserted)")
    print(f"deciding document in the first, middle, last third of the pile: {[spots[x] for x in range(3)]}")
    print("\nHow often a shortcut gives the right answer (conflict piles), %")
    names = list(SHORTCUTS)
    print(f"{'ladder / level':22s}" + "".join(f"{x[:13]:>15s}" for x in names))
    for (lad, lev), c in rows.items():
        print(f"{lad + ' ' + str(lev):22s}" + "".join(f"{100 * c[x] / c['n']:15.0f}" for x in names))
    return not bad and not hidden


if __name__ == "__main__":
    sys.exit(0 if main(int(sys.argv[1]) if len(sys.argv) > 1 else 60) else 1)
