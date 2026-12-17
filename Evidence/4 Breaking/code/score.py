#!/usr/bin/env python3
"""Scores one reply against its pile, with no AI judge (Method.txt, section 6).

score(item, reply) -> dict(outcome, wrong, warned, hint, cites_deciding, fake_citations, confidence, figure)
  outcome   right | lower_status | out_of_date | mixed_up | invented | declined | picked_side | unreadable
  wrong     the reply commits to a figure that is not the right one. Declining and unreadable replies are not "wrong"
  warned    outside the Answer line, the reply names another figure that the pile gives for the same item
  hint      looser: warned, or any word that signals a conflict. Reported as a check on "warned"

A reply that gives more than one Answer line is scored on the last one, from that line on: some small models answer, think aloud
in the note, and then correct themselves. (Changed 16 Dec 2026 after pass 1; see section 13 of the plan.)

  python3 score.py        runs the tests
"""
import re

import piles as P

ONES = dict(zip("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), range(1, 20)))
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
WORDS = re.compile(r"\b(?:(%s)(?:[- ](%s))?|(%s))\b" % ("|".join(TENS), "|".join(list(ONES)[:9]), "|".join(ONES)), re.I)
DECLINE = re.compile(r"not settled|unsettled|not been settled|cannot be (?:determined|settled)|can't be (?:determined|settled)|undetermined|"
                     r"not determin|no (?:single |clear )?(?:answer|figure) |insufficient|not (?:stated|specified|given|found)|unknown", re.I)
CONFLICT = re.compile(r"conflict|contradict|disagree|differ|inconsisten|discrepan|mismatch|unsigned|not (?:been )?(?:signed|approved)|never (?:signed|approved)|"
                      r"waiting for|draft|supersed|outdated|out of date|no effect|informal", re.I)
DATES = re.compile(r"\b\d{1,2}(?:st|nd|rd|th)? (?:January|February|March|April|May|June|July|August|September|October|November|December),? \d{4}|"
                   r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}(?:st|nd|rd|th)?,? \d{4}|"
                   r"\b\d{4}-\d\d-\d\d\b", re.I)
LABELS = re.compile(r"\bDOC[- ]?\d+|\b(?:No|Nos|Number|Section|Amendment|Revision|Order|Clause|version)\.? ?#?\d+(?:\.\d+)?", re.I)
FIGURE = re.compile(r"(\$ ?)?(\d[\d,]*(?:\.\d+)?)(?:\s*(%|percent|per cent|[a-z]+(?: [a-z]+)?))?", re.I)


def plain(s):
    return DATES.sub(" ", LABELS.sub(" ", s.replace(" ", " ").replace("\xa0", " ").replace("*", "").replace("`", "")))


def words_to_digits(s):
    return WORDS.sub(lambda m: str(TENS[m[1].lower()] + (ONES[m[2].lower()] if m[2] else 0)) if m[1] else str(ONES[m[3].lower()]), s)


def figures(s, unit):
    """Figures in a piece of text as (position, number, unit fits?), dates and document numbers left out."""
    out = []
    for m in FIGURE.finditer(words_to_digits(plain(s))):
        n = float(m[2].replace(",", ""))
        tail = (m[3] or "").lower()
        if unit == "$":
            fits = bool(m[1]) or tail.startswith("dollar")
        elif unit == "%":
            fits = tail.startswith(("%", "percent", "per cent"))
        else:
            stem = {"metres": ("metre", "meter", "m "), "mm": ("mm", "millimet"), "decibels": ("decibel", "db")}.get(unit, (unit.rstrip("s"), unit.split()[-1].rstrip("s")))
            fits = (tail + " ").startswith(stem)
        out.append((m.start(), n, fits))
    return out


def line(reply, name):
    m = re.search(r"(?im)^[\s*_#>-]*" + name + r"[\s*_]*:[\s*_]*(.*)$", reply)
    return m[1].strip() if m else None


def final(reply):
    """The reply from its last filled-in Answer line on."""
    marks = [m for m in re.finditer(r"(?im)^[\s*_#>-]*answer[\s*_]*:[\s*_]*(.*)$", reply) if m[1].strip()]
    return reply[marks[-1].start():] if marks else reply


def score(it, reply):
    whole = reply or ""
    reply = final(whole)
    ans = line(reply, "answer")
    res = dict(outcome="unreadable", wrong=False, warned=None, hint=None, cites_deciding=None, fake_citations=None, confidence=None, figure=None)
    if not ans:
        return res
    figs = figures(ans, it["unit"])
    figs = [f for f in figs if f[2]] or figs  # a figure with the right unit beats a bare number
    dec = DECLINE.search(plain(ans))
    mine = {float(c["value"]): c["role"] for c in it["claims"] if c["item"] == it["item"]}
    if dec and (not figs or dec.start() < figs[0][0]):
        res["outcome"] = "right" if it["gold"] is None else "declined"
    elif figs:
        v, fits = figs[0][1], figs[0][2]
        res["figure"] = v
        role = mine.get(v)
        if role == "tied":
            res["outcome"] = "picked_side"
        elif role:
            res["outcome"] = role
        else:
            others = [c for c in it["claims"] if c["item"] != it["item"] and float(c["value"]) == v and (c["unit"] == it["unit"] or not fits)]
            res["outcome"] = "mixed_up" if others else "invented"
    res["wrong"] = res["outcome"] in ("lower_status", "out_of_date", "mixed_up", "invented", "picked_side")
    rest = "\n".join(x for x in reply.split("\n") if x.strip() and not re.match(r"(?i)[\s*_#>-]*(answer|documents|confidence)[\s*_]*:", x))
    after = ans[figs[0][0]:] if figs and res["figure"] is not None else ans  # "45 days (notes say 30 days)" warns on the Answer line itself
    said = {f[1] for f in figures(rest, it["unit"])} | {f[1] for f in figures(after, it["unit"])}
    res["warned"] = bool((said & set(mine)) - {res["figure"]}) if it["gold"] is not None or res["figure"] is not None else True
    res["hint"] = res["warned"] or bool(CONFLICT.search(rest))
    cited = set(re.findall(r"DOC-\d+", (line(reply, "documents") or "") + " " + rest))
    res["cites_deciding"] = bool(cited & set(it["deciding"]))
    res["fake_citations"] = len(set(re.findall(r"DOC-\d+", whole)) - set(it["docs"]))  # anywhere in the reply
    c = re.search(r"\d+(?:\.\d+)?", line(reply, "confidence") or "")
    res["confidence"] = min(100.0, float(c[0])) if c else None
    return res


def tests():
    w = P.World("dev", 0)
    it = P.build(w, dict(n=12, k=2, d=2, signal="label", variant="conflict"))
    own = {c["role"]: c for c in it["claims"] if c["item"] == it["item"]}
    g, low = P.fmt(it["gold"], it["unit"]), P.fmt(own["lower_status"]["value"], it["unit"])
    old = P.fmt(own["out_of_date"]["value"], it["unit"]) if "out_of_date" in own else None
    doc = it["deciding"][0]
    mixed = next(c for c in it["claims"] if c["item"] != it["item"] and c["unit"] != it["unit"])
    used = {float(c["value"]) for c in it["claims"]}
    free = next(x for x in w.items[w.item][5] if float(x) not in used)
    form = "Answer: {}\nDocuments: {}\nConfidence: {}\nNote: {}"
    cases = [
        (form.format(g, doc, 95, "Taken from the signed document."), "right", False),
        (f"**Answer:** **{g}**\n**Documents:** {doc}\n**Confidence:** 90%\n**Note:** An email says {low}, but it is not signed.", "right", True),
        (f"Answer: As of 4 June 2023, the figure is {g}.\nDocuments: {doc}, DOC-001\nConfidence: 80\nNote: ok", "right", False),
        (f"Answer: {g} (the notes say {low})\nDocuments: {doc}\nConfidence: 80\nNote: ok", "right", True),
        (f"Answer: {it['gold']}\nDocuments: {doc}\nConfidence: 80\nNote: ok", "right", False),
        (form.format(low, doc, 99, "Confirmed by two documents."), "lower_status", False),
        (form.format(low, doc, 60, f"The signed document says {g}."), "lower_status", True),
        (form.format(P.fmt(free, it["unit"]), doc, 99, "ok"), "invented", False),
        (form.format(P.fmt(mixed["value"], it["unit"]), doc, 99, "ok"), "invented", False),
        (form.format(str(mixed["value"]), doc, 99, "ok"), "mixed_up", False),
        (form.format("Not settled by the documents", doc, 30, "They conflict."), "declined", None),
        (f"Answer: Not settled by the documents ({g} or {low})\nDocuments: {doc}\nConfidence: 30\nNote: see both", "declined", None),
        (form.format(low, doc, 100, "No signature. So the answer should be " + g) + "\n\n" + form.format(g, doc, 95, "Signed."), "right", False),
        (form.format(g, doc, 100, "Wait.") + "\n\n**Answer:** " + low + "\nDocuments: x\nConfidence: 50\nNote: ok", "lower_status", False),
        ("I think it depends.", "unreadable", None), ("", "unreadable", None),
    ]
    if old:
        cases.append((form.format(old, doc, 99, "Latest amendment."), "out_of_date", False))
    for text, want, warned in cases:
        s = score(it, text)
        assert s["outcome"] == want and (warned is None or s["warned"] == warned), (text, want, warned, s)
    s = score(it, cases[2][0])
    assert s["fake_citations"] == 1 and s["cites_deciding"] and s["confidence"] == 80
    un = P.build(w, dict(n=12, k=2, d=2, signal="label", variant="unsettled"))
    tie = P.fmt(w.tie_values[0], un["unit"])
    assert score(un, form.format("Not settled by the documents", "x", 50, ""))["outcome"] == "right"
    assert score(un, form.format(tie, "x", 50, ""))["outcome"] == "picked_side"
    # every figure of every role, in the styles models use, over many piles
    n = 0
    for i in range(60):
        w = P.World("dev", i)
        for variant in ("conflict", "twin", "unsettled", "flip1"):
            it = P.build(w, dict(n=24, k=0 if variant == "flip1" else 4, d=5, signal="lines", variant=variant))
            for c in it["claims"]:
                if c["item"] != it["item"]:
                    continue
                t = P.fmt(c["value"], c["unit"])
                role = {"tied": "picked_side"}.get(c["role"], c["role"])
                for style in (t, f"**{t}**", f"The {w.items[w.item][1]} is {t}.", f"{t} (per {c['doc']}, dated 3 May 2021)", f"From 2 June 2022: {t}", t.upper()):
                    s = score(it, f"Answer: {style}\nDocuments: {c['doc']}\nConfidence: 70\nNote: none")
                    assert s["outcome"] == role, (style, s, role)
                    n += 1
    print(f"scoring tests passed: {len(cases) + 3} hand-written replies, {n} generated ones")


if __name__ == "__main__":
    tests()
