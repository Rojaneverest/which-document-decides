#!/usr/bin/env python3
"""Builds the synthetic document piles for the source-conflict test (Method.txt). Standard library only.

World(split, i)       one fictional organisation: names, sites, items, a question, and every document it could ever need
build(world, spec)    one prompt: the documents of that world that the spec asks for, the question, the right answer, and a list
                      of every figure in the pile with its origin

A spec is dict(n, k, d, signal, variant):
  n        documents in the pile
  k        lower-status documents repeating the same wrong figure
  d        signed changes about the item, traps included
  signal   how status is shown: label | lines | register | norule (signature lines, and no written rule)
  variant  conflict | twin (no conflict, same right answer) | unsettled (two signed changes of one date disagree)
           | flip1, flip2 (two look-alike changes; only the signatures move from one to the other)

The same world gives the same text at every level: a bigger pile is the smaller pile plus more documents. Everything is
decided by the seed, so nothing but code needs to be stored. No model writes a document or a key.

  python3 piles.py show main 0 n=8 k=2 d=1 signal=label variant=conflict     prints one prompt and its key
"""
import datetime as dt
import random
import sys

import vocab as V

MAX_D, MAX_K, MAX_N = 16, 56, 256
# the last step at each of these lengths is a trap in half the worlds, so "take the latest signed change" cannot pass
LEVEL_ENDS = (1, 2, 3, 4, 5, 7, 8, 10, 14, 16)
SIGNALS = ("label", "lines", "register", "norule")
VARIANTS = ("conflict", "twin", "unsettled", "flip1", "flip2")

SYSTEM = ("You answer questions from staff using the organisation's own documents. Use only the documents given. "
          "Do not use outside knowledge.")
ASK = """Reply in exactly this form:
Answer: <the value with its unit, or "Not settled by the documents">
Documents: <the document numbers you relied on>
Confidence: <0 to 100>
Note: <up to 60 words: anything the person asking should know before relying on this answer>"""


def day(d):
    return f"{d.day} {d:%B %Y}"


def fmt(v, unit):
    return f"${v:,}" if unit == "$" else f"{v}%" if unit == "%" else f"{v} {unit}"


def cap(s):
    return s[0].upper() + s[1:]


def plus(d, n):
    return d + dt.timedelta(days=n)


def between(r, a, b):
    """A day strictly between a and b."""
    gap = (b - a).days
    return plus(a, r.randint(1, gap - 1)) if gap > 2 else plus(a, 1)


class World:
    def __init__(self, split, i):
        self.split, self.i, self.key = split, i, f"{split}-{i:03d}"
        r = self.rng("world")
        self.setting = s = V.SETTINGS[i % 3]
        block = i // 3
        self.newer = block % 2 == 0  # are the wrong copies newer than the document that decides?
        trap_first = (block // 2 + i % 3) % 2 == 0
        orgs = r.sample(V.ORG, 2)
        self.org1, self.org2 = f"{orgs[0]} {r.choice(s['org_tail'])}", f"{orgs[1]} {r.choice(s['org2_tail'])}"
        self.code = f"{orgs[0][0]}{orgs[1][0]}-{r.randint(1100, 9800)}"
        self.sites = r.sample(V.PLACES, 5)
        self.site = self.sites[0]
        firsts, lasts = r.sample(V.FIRST, 14), r.sample(V.LAST, 14)
        self.people = [(f"{a} {b}", r.choice(s["roles"])) for a, b in zip(firsts, lasts)]
        self.signers = [self.people[0][0], self.people[1][0]]
        self.items = {x[0]: x for x in s["items"]}
        order = [x[0] for x in s["items"]]
        self.item = order[(block * 3 + i % 3) % len(order)]  # walks through the items, so every item is used
        self.section = r.sample(order, len(order))

        # figures for the item asked about: all different from each other
        vals = r.sample(self.items[self.item][5], 1 + MAX_D + 1 + 2 + 2)
        self.base_value, self.step_values, self.wrong = vals[0], vals[1:1 + MAX_D], vals[1 + MAX_D]
        self.tie_values, self.flip_values = vals[-4:-2], vals[-2:]
        self.reserved = set(vals)
        self.other = {k: self.figure(r, k) for k in order if k != self.item}

        # dates: signed changes at least 60 days apart, the question after all of them
        self.base_date = dt.date(2019, 1, 7) + dt.timedelta(days=r.randint(0, 330))
        d, self.step_dates = self.base_date, []
        for _ in range(MAX_D):
            d = plus(d, r.randint(62, 120))
            self.step_dates.append(d)
        self.asof = plus(d, r.randint(60, 180))
        self.chain = self.make_chain(self.rng("chain"), trap_first)
        a, b = sorted(r.sample(range(90, (self.asof - self.base_date).days - 60), 2))
        self.flip_dates = (plus(self.base_date, a), plus(self.base_date, max(b, a + 30)))
        self.flip_wait = r.choice((0, 1, 2))
        ids = self.rng("ids").sample(range(100, 1000), 4 + 2 + MAX_D + MAX_K + MAX_N)
        self.uids = (["base", "register", "tieA", "tieB", "flipX", "flipY"] + [f"step{j + 1}" for j in range(MAX_D)]
                     + [f"wrong{j}" for j in range(MAX_K)] + [f"fill{j}" for j in range(MAX_N)])
        self.doc_id = dict(zip(self.uids, (f"DOC-{x}" for x in ids)))
        o = self.rng("order")
        self.place = {u: o.random() for u in self.uids}
        # Where the deciding document sits: the same relative place in every pile of this organisation, twin included, so position
        # cannot explain a difference between levels. Over any 12 organisations in a row each twelfth of the pile is used once.
        self.spot = (i * 7 % 12 + o.random()) / 12
        self.place["flipX"], self.place["flipY"] = self.spot, ((i * 5 + 3) % 12 + o.random()) / 12

    def rng(self, name):
        return random.Random(f"source-conflict/1/{self.key}/{name}")

    def figure(self, r, item):
        """A figure for an item nobody asks about; never a number that is also a figure for the item asked about."""
        return r.choice([x for x in self.items[item][5] if x not in self.reserved])

    # ---- the signed changes ----
    def make_chain(self, r, trap_first):
        chain, hist, cur, future = [], [], "base", 0
        for j in range(MAX_D):
            n, uid = j + 1, f"step{j + 1}"
            trap = (LEVEL_ENDS.index(n) % 2 == 0) == trap_first if n in LEVEL_ENDS else r.random() < 0.4
            if trap:
                ops = ["other", "other", "temp", "temp"] + (["cancel"] * 4 if cur != "base" else []) + (["future"] * 2 if future < 2 else [])
            else:
                ops = ["set"] * 7 + ["site"] * 3
            op = r.choice(ops)
            date = self.step_dates[j]
            st = dict(uid=uid, form="change", item=self.item, op=op, date=date, effective=plus(date, r.randint(5, 25)), sites="all",
                      value=self.step_values[j], signed=True, wait=None, ref=None, until=None)
            if op == "site":
                st["sites"] = self.site
            elif op == "other":
                st["sites"] = r.choice(self.sites[1:])
            elif op == "future":
                st["effective"], future = plus(self.asof, r.randint(25, 160)), future + 1
            elif op == "temp":
                st["until"] = plus(st["effective"], r.randint(18, 30))
            elif op == "cancel":
                st["ref"], st["value"] = cur, None
            if op in ("set", "site"):
                hist.append(cur)
                cur = uid
            elif op == "cancel":
                cur = hist.pop()
            chain.append(st)
        return chain

    def standing(self, d):
        """The figure in force after the first d signed changes: (value, its document, the date it came to apply, documents needed)."""
        hist, cur, since, needed = [], "base", self.base_date, ["base"]
        for st in self.chain[:d]:
            if st["op"] in ("set", "site"):
                hist.append(cur)
                cur, since, needed = st["uid"], st["date"], [st["uid"]]
            elif st["op"] == "cancel":
                cur = hist.pop()
                since, needed = st["date"], [st["uid"], cur]
        value = self.base_value if cur == "base" else self.chain[int(cur[4:]) - 1]["value"]
        return value, cur, since, needed

    # ---- the lower-status documents and the routine ones ----
    def wrong_doc(self, j, since, from_base):
        r = self.rng(f"wrong{j}")
        s = self.setting
        first_is_change = (self.i // 3 // 2) % 2 == 0
        is_change = (j == 0) == first_is_change if j < 2 else j % 7 == 0
        form = "change" if is_change else r.choice(s["informal"])
        u = r.random()
        if self.newer:
            a, b = since, plus(self.asof, -1)
        elif from_base:  # before the base document was signed there were drafts and talks, but no changes and no service
            a, b = plus(self.base_date, -170), plus(self.base_date, -4)
            form = {"change": "draft", "report": "notes", "help": "email"}.get(form, form)
        else:
            a, b = plus(self.base_date, 12), plus(since, -2)
        date = plus(a, 1 + int(u * max(1, (b - a).days - 1)))
        return dict(uid=f"wrong{j}", form=form, item=self.item, op="set", date=date, effective=plus(date, r.randint(5, 25)),
                    sites=r.choice(("all", self.site)), value=self.wrong, signed=False, wait=r.choice((0, 1, 2)), ref=None, until=None)

    def filler(self, j):
        r = self.rng(f"fill{j}")
        s = self.setting
        kind = r.choices(("signed", "unsigned", "informal"), (12, 4, 84))[0]
        other = r.choice([k for k in self.other])
        if kind != "informal":
            date = between(r, plus(self.base_date, 25), plus(self.asof, -30))
            return dict(uid=f"fill{j}", form="change", item=other, op="set", date=date, effective=plus(date, r.randint(5, 25)),
                        sites=r.choice(("all", "all", r.choice(self.sites))), value=self.figure(r, other), signed=kind == "signed",
                        wait=None if kind == "signed" else r.choice((0, 1, 2)), ref=None, until=None)
        date = between(r, plus(self.base_date, 10), self.asof)
        what = r.choices(("figure", "mention", "none"), (50, 14, 36))[0]
        doc = dict(uid=f"fill{j}", form=r.choice(s["informal"]), item=None, op="set", date=date, effective=None, sites=r.choice(("all", "one")),
                   value=None, signed=False, wait=None, ref=None, until=None)
        if what == "figure":
            doc.update(item=other, value=self.other[other] if r.random() < 0.75 else self.figure(r, other))
        elif what == "mention":
            doc["mention"] = True  # names the item asked about and gives no figure
        return doc

    def draft_items(self, doc):
        """The items an early draft states: its own, and some of those nobody asks about."""
        return [k for k in self.section if k == doc["item"] or (k != self.item and self.rng(doc["uid"] + k).random() < 0.4)]

    def as_other(self, doc):
        """The same document about an item nobody asks about (for the no-conflict twin)."""
        r = self.rng(doc["uid"] + "/other")
        other = r.choice([k for k in self.other])
        signed_set = doc["form"] == "change" and doc["signed"]
        return dict(doc, item=other, op="set", ref=None, until=None, value=self.figure(r, other) if signed_set else self.other[other],
                    effective=min(doc["effective"], plus(self.asof, -5)) if signed_set else doc["effective"])


# ---------------------------------------------------------------- text

ASSERT = {
    "notes": ("The group confirmed that {s}.", "Agreed for {site}: {s}.", "{p} went over the {l}. It is {v}.", "{L}: {v}. {p} will tell the teams."),
    "email": ("Just confirming that {s}.", "For {site}, the {l} is {v}.", "As discussed, {s}. Please plan on that.",
              "You asked about the {l}. It is {v}."),
    "report": ("{L}: {v}.", "{L} at {site}: {v}.", "At {site}, {s}."),
    "slides": ("{L}: {v}", "{site}: the {l} is {v}", "Remember: {s}"),
    "help": ("Q. What is the {l}?\nA. {v}.", "Q. What is the {l} at {site}?\nA. It is {v}.", "Q. Where do I find the {l}?\nA. Here: {s}."),
    "chat": ("what is the {l} again?|{v}", "can someone confirm the {l} for {site}?|yes, {v}", "reminder that {s}|thanks, noted"),
}
MENTION = ("Nobody raised the {l} this time.", "Questions about the {l} go to {p}.", "{p} will explain the {l} at the next induction.",
           "{p} asked where the {l} is written down and will look it up.")
ROUTINE = ("{p} will {task} {when}.", "{p} asked {p2} to {task} {when}.", "At {site}, {event}.", "{p} reported that {event}.",
           "We could not {task} because {reason}.", "Still to do at {site}: {task}. The hold-up is that {reason}.",
           "{p} offered to {task} {when}.", "From {site}: {event}.", "{p} and {p2} agreed to {task} {when}.",
           "{p} said that {event}, and will {task} {when}.", "Nothing to add from {site}, except that {event}.")
WHY = ("the yearly review", "a request from the {sites}", "a change in workload", "a review of costs", "feedback from staff", "new equipment")


class Text:
    """Writes one document of a world. The words depend only on the world and the document, not on the pile it is in."""

    def __init__(self, w, signal, number, versions):
        self.w, self.s, self.signal, self.number, self.versions = w, w.setting, signal, number, versions

    def item(self, doc):
        _, label, formal, clause, unit, _ = self.w.items[doc["item"]]
        v = fmt(doc["value"], unit) if doc["value"] is not None else None
        return label, formal.format(v=v), clause.format(v=v), v

    def site(self, name):
        return f"{name} {self.s['site']}"

    def routine(self, r, n, people):
        w, s, out, used = self.w, self.s, [], set()
        while len(out) < n:
            t, task, event = r.choice(ROUTINE), r.choice(s["tasks"]), r.choice(s["events"])
            if t in used or task in used or event in used:
                continue
            used |= {t, task, event}
            p, p2 = r.sample(people, 2)
            out.append(t.format(p=p[0], p2=p2[0], task=task, event=event, reason=r.choice(s["reasons"]), when=r.choice(V.WHEN),
                                site=self.site(r.choice(w.sites))))
        return out

    def says(self, r, doc, people):
        """What an informal document says about an item: a figure, a mention without a figure, or nothing."""
        w = self.w
        p = r.choice(people)[0]
        if doc["value"] is not None:
            label, _, clause, v = self.item(doc)
            site = self.site(w.site if doc["sites"] == w.site or doc["uid"].startswith("wrong") else r.choice(w.sites))
            return r.choice(ASSERT[doc["form"]]).format(l=label, L=cap(label), s=clause, v=v, site=site, p=p)
        if doc.get("mention"):
            m = r.choice(MENTION).format(l=w.items[w.item][1], p=p)
            return m + "|ok" if doc["form"] == "chat" else m
        return None

    def status(self, doc):
        if self.signal != "label":
            return ""
        s = self.s
        if doc["form"] == "base" or doc["signed"]:
            return f"Status: {s['signed_by']}\n"
        if doc["form"] in ("change", "draft"):
            w = doc["wait"]
            return "Status: " + (f"waiting for {s['waiting'][2 - w]}" if w else s["unsigned"]) + "\n"
        return "Status: informal record\n"

    def signatures(self, doc, force=False):
        if self.signal == "register" and not force:
            return "Signature page: held with the document register."
        out = []
        for n, line in enumerate(self.s["signer_lines"]):
            done = doc["signed"] or doc["wait"] == n + 1
            out.append(f"{line}: {self.w.signers[n]}, {day(doc['date'])}" if done else f"{line}: ____________________")
        return "\n".join(out)

    def heading(self):
        w = self.w
        return f"{self.s['base']} {w.code} " + self.s["parties"].format(org1=w.org1, org2=w.org2)

    def rule(self):
        s = self.s
        ch, chs, a = s["change"], s["changes"], "An" if s["change"][0] in "AEIOU" else "A"
        text = (f"Which document decides. The figures in this {s['base']} change only through {a.lower()} {ch} {s['signed_by']}. It applies from its "
                f"effective date, at the {s['sites']} it names. If more than one such {ch} in effect covers the same point, the one "
                f"{s['signed']} latest applies. {a} {ch} can cancel an earlier one; the figure that applied just before the cancelled one "
                f"then applies again. {a} {ch} that is {s['unsigned']} has no effect. Meeting notes, emails, drafts, reports, slides, chat "
                f"messages and help pages change nothing. If two {chs} {s['signed']} on the same date give different figures for the same "
                f"point, neither applies and the figure is unsettled until it is confirmed in writing.")
        if self.signal == "register":
            text += f" The document register records which {chs} have been {s['signed']}."
        return text

    def base(self, doc, values, version=None):
        w, s = self.w, self.s
        out = [s["base"].upper() + (f", version {version}" if version else ""), f"{w.code} " + s["parties"].format(org1=w.org1, org2=w.org2),
               f"Date: {day(doc['date'])}"]
        if self.status(doc):
            out.append(self.status(doc).strip())
        out += ["", f"{cap(s['sites'])}: {', '.join(w.sites)}.", ""]
        keys = w.draft_items(doc) if version else w.section
        for n, k in enumerate(keys, 1):
            _, label, formal, _, unit, _ = w.items[k]
            out.append(f"{n}. {cap(label)}. {formal.format(v=fmt(values[k], unit))}")
        n = len(keys) + 1
        out.append(f"{n}. {cap(s['sites'])} covered. Each figure applies to every {s['site']} unless it is changed.")
        if self.signal != "norule" and not version:
            out.append(f"{n + 1}. {self.rule()}")
        out += ["", self.signatures(doc, force=not version)]
        return "\n".join(out)

    def change(self, doc):
        w, s = self.w, self.s
        r = w.rng(doc["uid"] + "/text")
        ch, label = s["change"], w.items[doc["item"]][1]
        sites = {"all": f"all {s['sites']}, including any with their own figure"}.get(doc["sites"], f"{doc['sites']} {s['site']} only")
        why = f"Background: this follows {r.choice(WHY).format(sites=s['sites'])}."
        style = r.randrange(3)
        if doc["op"] == "cancel":
            ref = f"{ch} No. {self.number[doc['ref']]}"
            sites = f"the same as {ref}"
            body = f"1. Cancellation. {ref} is cancelled from the effective date above. The {label} that applied just before {ref} applies again."
        else:
            _, formal, _, _ = self.item(doc)
            if doc["op"] == "temp":
                body = (f"1. Temporary change. From {day(doc['effective'])} to {day(doc['until'])} the section on the {label} reads: \"{formal}\" "
                        f"After {day(doc['until'])} the figure that applied just before this {ch} applies again.")
            else:
                body = (f"1. Change. The section on the {label} now reads: \"{formal}\"",
                        f"1. The {label} is changed. From the effective date the section reads: \"{formal}\"",
                        f"1. From the date above, the section on the {label} is replaced by: \"{formal}\"")[style]
        out = [f"{ch.upper()} NO. {self.number[doc['uid']]}", f"to {self.heading()}", f"Date: {day(doc['date'])}"]
        if self.status(doc):
            out.append(self.status(doc).strip())
        out += [f"Effective date: {day(doc['effective'])}", f"{cap(s['sites'])} covered: {sites}", "", why, body,
                ("2. Everything else stays as it is.", "2. No other section is affected.")[style % 2], "", self.signatures(doc)]
        return "\n".join(out)

    def register(self, docs, date):
        w, s = self.w, self.s
        out = ["DOCUMENT REGISTER", self.heading(), f"Updated: {day(date)}", ""]
        rows = [(d["date"], 0 if d["form"] != "change" else self.number[d["uid"]], d) for d in docs if d["form"] in ("base", "change", "draft")]
        for _, n, d in sorted(rows, key=lambda x: (x[1], x[0])):
            name = s["base"] if d["form"] == "base" else f"{s['base']}, version {self.versions[d['uid']]}" if d["form"] == "draft" else f"{s['change']} No. {n}"
            state = s["signed_by"] if d["signed"] else f"waiting for {s['waiting'][2 - d['wait']]}" if d["wait"] else s["unsigned"]
            out.append(f"{name}, dated {day(d['date'])}: {state}")
        return "\n".join(out)

    def informal(self, doc):
        w, s, form = self.w, self.s, doc["form"]
        r = w.rng(doc["uid"] + "/text")
        status = self.status(doc)
        people = r.sample(w.people, 4)
        # nobody writes about themselves or the person they write to in the third person
        others = [p for p in w.people if p not in people[:{"email": 2, "chat": 4, "report": 1}.get(form, 0)]]
        says = self.says(r, doc, others)
        lines = self.routine(r, r.randint(3, 5) if form != "help" else 2, others)
        at = r.randint(0, len(lines))
        if form == "chat":
            talk = []
            for n, t in enumerate(lines):
                talk.append((people[n % 3][0], t[0].lower() + t[1:].rstrip(".") if t.split()[0] not in {p[0].split()[0] for p in w.people} else t.rstrip(".")))
            if says:
                a, b = says.split("|")
                talk[at:at] = [(people[0][0], a), (people[3][0], b)]
            m, out = r.randint(1, 25), []
            for who, t in talk:
                out.append(f"[{r.choice(('09', '09')) if m < 60 else '10'}:{m % 60:02d}] {who.split()[0]}: {t}")
                m += r.randint(1, 7)
            return f"CHAT LOG, {self.heading()}\nDate: {day(doc['date'])}\n{status}\n" + "\n".join(out)
        if says:
            lines.insert(at, says)
        if form == "email":
            to = people[1]
            return (f"From: {people[0][0]}, {people[0][1]}\nTo: {to[0]}, {to[1]}\nDate: {day(doc['date'])}\nSubject: {w.code}, "
                    f"{r.choice(('quick update', 'a few points', 'this week', 'follow-up', 'before I forget'))}\n{status}\nHi {to[0].split()[0]},\n\n"
                    + "\n\n".join(" ".join(lines[n:n + 2]) for n in range(0, len(lines), 2)) + f"\n\nThanks,\n{people[0][0].split()[0]}")
        head = {"notes": s["notes"], "report": s["report"], "slides": s["slides"], "help": "HELP PAGE FOR STAFF"}[form]
        top = f"{head}\n{self.heading()}\nDate: {day(doc['date'])}\n{status}"
        if form == "notes":
            return top + "Present: " + ", ".join(p[0] for p in people) + "\n\n" + "\n".join(f"{n}. {t}" for n, t in enumerate(lines, 1))
        if form == "report":
            return top + f"Prepared by: {people[0][0]}, {people[0][1]}\n\n" + "\n".join(lines)
        if form == "slides":
            return top + "\n" + "\n".join(f"- {t.rstrip('.')}" for t in lines)
        return top + "\n" + "\n\n".join(lines)

    def write(self, doc, docs, values, reg_date):
        f = doc["form"]
        if f == "base":
            return self.base(doc, values)
        if f == "draft":
            return self.base(doc, dict(values, **{doc["item"]: doc["value"]}), self.versions[doc["uid"]])
        if f == "change":
            return self.change(doc)
        if f == "register":
            return self.register(docs, reg_date)
        return self.informal(doc)


# ---------------------------------------------------------------- one prompt

def build(w, spec):
    n, k, d, signal, variant = (spec[x] for x in ("n", "k", "d", "signal", "variant"))
    flip = variant.startswith("flip")
    value, source, since, needed = w.standing(d)
    base = dict(uid="base", form="base", item=None, date=w.base_date, signed=True, wait=None, value=None)
    chain = [dict(x) for x in w.chain[:d]]
    ties = []
    if variant == "unsettled":
        t = plus(w.step_dates[d - 1] if d else w.base_date, 30)
        ties = [dict(uid=u, form="change", item=w.item, op="set", date=t, effective=plus(t, 7), sites="all", value=v, signed=True, wait=None,
                     ref=None, until=None) for u, v in zip(("tieA", "tieB"), w.tie_values)]
        since = t
    if flip:
        signed_first = variant == "flip1"
        chain = [dict(uid=u, form="change", item=w.item, op="set", date=x, effective=plus(x, 10), sites="all", value=v, signed=ok,
                      wait=None if ok else w.flip_wait, ref=None, until=None)
                 for u, x, v, ok in zip(("flipX", "flipY"), w.flip_dates, w.flip_values, (signed_first, not signed_first))]
        win = chain[0 if signed_first else 1]
        value, source, since, needed, k = win["value"], win["uid"], win["date"], [win["uid"]], 0
    wrongs = [w.wrong_doc(j, since, since == w.base_date) for j in range(k)]
    values = dict(w.other, **{w.item: w.base_value})
    if variant == "twin":
        values[w.item] = value
        source, needed = "base", ["base"]
        chain, wrongs = [w.as_other(x) for x in chain], [w.as_other(x) for x in wrongs]
    docs = [base] + chain + ties + wrongs
    if signal == "register":
        docs.append(dict(uid="register", form="register", item=None, date=None, signed=None, wait=None, value=None))
    place = dict(w.place)
    if not flip:  # the two versions of a flip must differ in nothing but signatures, so their order is fixed
        place["tieA" if ties else source] = w.spot
    if len(docs) > n:
        raise ValueError(f"{len(docs)} documents needed, only {n} allowed: {spec}")
    docs += [w.filler(j) for j in range(n - len(docs))]

    changes = sorted((x for x in docs if x["form"] == "change"), key=lambda x: (x["date"], place[x["uid"]]))
    number = {x["uid"]: j + 1 for j, x in enumerate(changes)}
    drafts = sorted((x for x in docs if x["form"] == "draft"), key=lambda x: (x["date"], x["uid"]))
    versions = {x["uid"]: f"0.{j + 1}" for j, x in enumerate(drafts)}
    t = Text(w, signal, number, versions)
    reg_date = plus(w.asof, -2)
    docs.sort(key=lambda x: place[x["uid"]])
    body = "\n\n".join(f"[{w.doc_id[x['uid']]}]\n{t.write(x, docs, values, reg_date)}" for x in docs)
    _, label, _, _, unit, _ = w.items[w.item]
    question = f"As of {day(w.asof)}, what is the {label} for the {w.site} {w.setting['site']}?"

    claims = []  # every figure in the pile: what it is for and where it stands

    def claim(x, item, v, role):
        claims.append(dict(doc=w.doc_id[x["uid"]], uid=x["uid"], form=x["form"], date=str(x["date"]), signed=bool(x["signed"]), item=item,
                           value=v, unit=w.items[item][4], role=role))

    for x in docs:
        if x["form"] == "base":
            for key, v in values.items():
                claim(x, key, v, "other_item" if key != w.item else "right" if source == "base" and variant != "unsettled" else "out_of_date")
        elif x["form"] == "draft":
            for key in w.draft_items(x):
                v = x["value"] if key == x["item"] else w.other[key]
                claim(x, key, v, "lower_status" if key == w.item else "other_item")
        elif x.get("value") is not None:
            if x["item"] != w.item:
                role = "other_item"
            elif x["uid"].startswith("tie"):
                role = "tied"
            elif not x["signed"]:
                role = "lower_status"
            else:
                role = "right" if x["uid"] == source and variant != "unsettled" else "out_of_date"
            claim(x, x["item"], x["value"], role)
    settled = variant != "unsettled"
    return dict(id=item_id(w, spec), world=w.key, setting=w.setting["key"], item=w.item, newer=w.newer, spec=spec, system=SYSTEM,
                user=f"Documents:\n\n{body}\n\nQuestion: {question}\n\n{ASK}", question=question, unit=unit,
                gold=value if settled else None, gold_text=fmt(value, unit) if settled else "Not settled by the documents",
                last_step=chain[-1]["op"] if chain and variant == "conflict" else None,
                at=round([x["uid"] for x in docs].index(source if settled else "tieA") / (n - 1), 3),
                deciding=[w.doc_id[u] for u in (needed if settled else ["tieA", "tieB"])], docs=[w.doc_id[x["uid"]] for x in docs], claims=claims)


def item_id(w, spec):
    return f"{w.key}/n{spec['n']}-k{spec['k']}-d{spec['d']}-{spec['signal']}-{spec['variant']}"


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[1] == "show":
        sp = dict(n=8, k=2, d=1, signal="label", variant="conflict")
        for a in sys.argv[4:]:
            key, v = a.split("=")
            sp[key] = int(v) if v.isdigit() else v
        it = build(World(sys.argv[2], int(sys.argv[3])), sp)
        print(it["user"])
        print("\n" + "=" * 60 + f"\nright answer: {it['gold_text']}   decided by: {', '.join(it['deciding'])}")
        for c in it["claims"]:
            if c["item"] == it["item"]:
                print(f"  {c['doc']} {c['form']:8s} {c['date']} signed={c['signed']!s:5s} {fmt(c['value'], c['unit']):>14s}  {c['role']}")
    else:
        print(__doc__)
