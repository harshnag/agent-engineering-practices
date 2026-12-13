#!/usr/bin/env python3
"""Say what a rewrite dropped, added or changed among the facts a style pass must keep.

Usage:
  python fidelity.py BEFORE AFTER
  python fidelity.py BEFORE AFTER --json
  python fidelity.py BEFORE AFTER --strict              # exit 1 on warnings too
  python fidelity.py --source NOTES.md DRAFT.md         # draft written from notes: drops are only warnings
  python fidelity.py BEFORE AFTER --allow-added facts.txt   # one user-supplied fact per line
  python slop_scan.py --before BEFORE AFTER             # the same check, after a slop scan of AFTER

Exit 0 when clean, 2 on errors, 1 on warnings only with --strict.

It checks surface facts, not meaning. Standard library only, deterministic, no network.
Uppercase BCP 14 keywords (MUST, SHOULD, MAY, ...) must survive exactly, case and count included,
and a lowercase modal must not be swapped for one that says something else (may -> can,
should -> must, or should dropped): both are errors.
"""
# The overall shape (extract invariants from both drafts, compare, report dropped and added) and the
# starting negation and hedge word lists are adapted from scripts/check_invariants.py (extract,
# compare, NEG, HEDGE) in etodanik/deslop, MIT licence, (c) 2026 Danny Povolotski.
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections import Counter

import slop_scan

LIMIT = ("Limit: this checks surface facts, not meaning. A sentence can keep every number and still say "
         "something different; have a fresh-context reader compare the changed pairs listed here.")
ERR, WARN = "error", "warn"
ALIGN_MIN = 0.3     # content-word Jaccard for a sentence's best partner
SPLIT_MIN = 0.7     # overlap coefficient for the extra partners of a merge or split
CUT, GROWTH = 0.6, 1.2
# class: (severity if dropped, severity if added); order is the report order
CLASSES = {
    "numbers": (ERR, ERR), "dates": (ERR, ERR), "identifiers": (ERR, WARN), "entities": (WARN, ERR),
    "quotes": (ERR, ERR), "attribution": (ERR, ERR), "negation": (ERR, ERR), "modals": (WARN, WARN),
    "spec_keywords": (ERR, ERR),
    "quantifiers": (WARN, WARN), "hedges": (WARN, WARN), "connectives": (WARN, ERR),
    "claims": (WARN, ERR), "length": (WARN, WARN), "own_tells": (WARN, WARN),
}
# An added connective is an error only when its family grows: "so" rewritten as "because" is a warning.
CONNECTIVE_FAMILY = {"if": "conditional", "unless": "conditional", "when": "conditional", "whenever": "conditional",
                     "otherwise": "conditional"}
STOP = slop_scan.STOPWORDS
MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
NUM_WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve "
                                         "thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
NUM_WORDS.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90})
MULT = {"k": 1e3, "thousand": 1e3, "million": 1e6, "bn": 1e9, "billion": 1e9}
UNIT_ALIAS = {"millisecond": "ms", "sec": "s", "second": "s", "minute": "min", "mins": "min", "hr": "h", "hrs": "h",
              "hour": "h", "percent": "%", "per cent": "%", "x": "times", "time": "times"}
UNITS = (r"%|percent\b|per cent\b|ms\b|milliseconds?|secs?\b|seconds?|s\b|mins?\b|minutes?|hrs?\b|hours?|h\b|days?|"
         r"weeks?|months?|years?|[kmgt]i?b\b|bytes?|records?|rows?|requests?|users?|attempts?|retries|times\b|x\b|"
         r"items?|lines?|words?|files?|nodes?|servers?|connections?|tokens?|steps?|people|percentage points?")
NUM_RE = re.compile(
    rf"(?<![\w.,/])(?:(?P<sign>(?<![\w)])[-+\u2212](?=\d))?(?P<int>\d{{1,3}}(?:,\d{{3}})+|\d+)(?P<frac>\.\d+)?"
    rf"(?P<ord>st|nd|rd|th)?|(?P<word>{'|'.join(NUM_WORDS)}))"
    rf"(?:\s?(?P<mult>k|bn|thousand|million|billion)\b)?(?:\s?-?\s?(?P<unit>{UNITS}))?(?![\w])", re.I)
MONTH_RE = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|"
            r"Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)")
NEG_RE = re.compile(r"\b(?:not|never|no|none|nothing|nobody|neither|nor|without|cannot|unless)\b|n't\b|\bfail(?:s|ed)? to\b", re.I)
MODAL_RE = {3: re.compile(r"\b(?:must|shall|required|mandatory|never)\b", re.I),
            2: re.compile(r"\b(?:should|will|won't|ought to)\b", re.I),
            1: re.compile(r"\b(?:may|might|could|can|cannot|can't|optional|optionally)\b", re.I)}
STRENGTH = {3: "strong", 2: "medium", 1: "weak", 0: "none"}
# Same-tier swaps the strength check cannot see. "may", "might" and "could" say something is possible or
# permitted; "can" says it is able to happen, "will" that it does, "must" that it has to. "should" is a
# recommendation; "must", "will" or no modal at all turns it into an order or a fact. Lowercase or
# sentence-initial only: uppercase keywords are BCP 14 and are compared on their own, exactly.
LOOSE_MODAL_RE = re.compile(r"\b(?:[Mm]ay|[Mm]ight|[Cc]ould|[Cc]an(?:not|'t)?|[Ww]ill|[Mm]ust|[Ss]hould|[Ss]hall)\b")
# "If the build should fail" and "Should the build fail, ..." are conditions, not recommendations.
CONDITIONAL_SHOULD = re.compile(r"\b(?:if|unless|in case)\b(?:\s+[^\s,;:.]+){0,4}\s+$", re.I)
# "We recommend that you restart it" keeps the strength of "You should restart it".
KEEPS_SHOULD = re.compile(r"\brecommend(?:s|ed)?\b|\badvise[sd]?\b|\bwe suggest\b", re.I)
MODAL_SHIFTS = {"may": {"can", "will", "must"}, "might": {"can", "will", "must"}, "could": {"can", "will", "must"},
                "should": {"must", "will", "shall", None}}
KINDS = ("changed", "dropped", "fewer", "added")
MARKERS = {
    "quantifiers": re.compile(r"\b(?:all|every|each|most|some|few|many|only|always|at least|at most|more than|"
                              r"fewer than|less than|up to)\b", re.I),
    "hedges": re.compile(r"\b(?:probably|likely|unlikely|often|usually|typically|generally|sometimes|perhaps|"
                         r"possibly|presumably|apparently|roughly|approximately|nearly|almost|seems?|appears?|"
                         r"tends? to|clearly|obviously|definitely|certainly|undoubtedly)\b", re.I),
    "connectives": re.compile(r"\b(?:because|therefore|thus|hence|since|so that|as a result|consequently|due to|"
                              r"if|unless|when|whenever|otherwise)\b|, so\b", re.I),
}
ATTR_VERB = (r"says|said|reports?|reported|found|finds|argues?|argued|notes?|noted|writes?|wrote|claims?|claimed|"
             r"states?|stated|recommends?|recommended|warns?|warned|estimates?|estimated")
FENCE = r"(?ms)^[ \t]*(```|~~~)[^\n]*\n(.*?)^[ \t]*\1"
NOT_ENTITY = {"I", "OK", "GB", "MB", "KB", "TB", "AM", "PM",
              "MUST", "SHALL", "SHOULD", "MAY", "NOT", "REQUIRED", "RECOMMENDED", "OPTIONAL"}   # BCP 14: own class


def blank(s: str) -> str:
    return re.sub(r"[^\n]", " ", s)


def stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4 and not w.endswith("ss"):
            return w[: -len(suf)]
    return w


def content_words(s: str) -> set[str]:
    ws = {stem(w) for w in re.findall(r"[a-z][a-z'-]{2,}", s.lower()) if w not in STOP}
    return ws | {n.replace(",", "") for n in re.findall(r"\d[\d,.]*\d|\d", s)}


def number_key(m: re.Match) -> tuple[str, str]:
    """('value', 'unit') with "1,000", "1000" and "1k" equal and units in one spelling."""
    if m.group("word"):
        val = float(NUM_WORDS[m.group("word").lower()])
    else:
        val = float(m.group("int").replace(",", "") + (m.group("frac") or ""))
    if m.group("mult"):
        val *= MULT[m.group("mult").lower()]
    unit = (m.group("unit") or "").lower()
    unit = UNIT_ALIAS.get(unit, UNIT_ALIAS.get(unit.rstrip("s"), unit if len(unit) <= 2 else unit.rstrip("s")))
    v = str(int(val)) if val == int(val) else repr(round(val, 6))
    sign = (m.group("sign") or "").replace("\u2212", "-")
    return sign + v + ((m.group("ord") or "").lower()), unit


def starts_block(line: str, prev: str) -> bool:
    """A Markdown line that cannot continue the paragraph above it."""
    if re.match(r"[ \t]*(?:#|[-*+]\s|\||>)", line):
        return True
    m = re.match(r"[ \t]*(\d+)[.)]\s", line)
    # An ordered-list marker only starts a block after a list line or indent, or when it is "1."; a
    # wrapped line of prose that happens to begin "3. " is still prose.
    return bool(m and (m.group(1) == "1" or prev[:1] in " \t" or re.match(r"[ \t]*(?:[-*+]|\d+[.)])\s", prev)))


def blocks(text: str) -> list[tuple[int, int]]:
    """(start, end) of each paragraph, heading, list item, table row or quote line."""
    out, cur, pos, prev = [], None, 0, ""
    for line in text.split("\n"):
        start, pos = pos, pos + len(line) + 1
        if not line.strip():
            cur, prev = None, line
            continue
        if cur is None or starts_block(line, prev):
            cur = [start, start + len(line)]
            out.append(cur)
        else:
            cur[1] = start + len(line)
        prev = line
    return [tuple(b) for b in out]


class Doc:
    """One draft: raw text, a same-length copy with code and links blanked, extracted items and sentences."""

    def __init__(self, text: str):
        self.raw = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\u2019", "'").replace("\u2018", "'")
        self.work = re.sub(r"\A---\n.*?\n---\n", lambda m: blank(m.group(0)), self.raw, flags=re.S)
        # Sentence boundaries come from a skeleton where only code is masked, so a blanked URL or
        # version number cannot swallow the full stop that ends its sentence.
        self.skel = re.sub(FENCE, lambda m: blank(m.group(0)), self.work)
        self.skel = re.sub(r"`[^`\n]+`", lambda m: "x" * len(m.group(0)), self.skel)
        self.blocks = blocks(self.skel)
        self.heads = {s + len(self.skel[s:e]) - len(self.skel[s:e].lstrip()) for s, e in self.blocks}
        self.items: dict[str, list[tuple[str, str, int]]] = {c: [] for c in CLASSES}
        self.nums: list[tuple[int, str, str]] = []     # (pos, key, the word the number counts)
        self.units = self._units()
        self._extract()
        self.sents = self._sentences()

    def add(self, cls: str, key: str, shown: str, pos: int) -> None:
        self.items[cls].append((key, shown, pos))

    def take(self, cls: str, pattern: str, key=lambda m: m.group(0), flags: int = 0, keep: bool = False) -> None:
        for m in list(re.finditer(pattern, self.work, flags)):
            k = key(m)
            if k:
                self.add(cls, k, m.group(0).strip(), m.start())
            if not keep:
                self.work = self.work[:m.start()] + blank(m.group(0)) + self.work[m.end():]

    def _extract(self) -> None:
        ident = "identifiers"
        self.take(ident, FENCE, key=lambda m: "code:" + m.group(2).strip())
        # Fold hard-wrapped lines inside each block so a quote, name or date can cross a line break.
        w = list(self.work)
        for s, e in self.blocks:
            for i in range(s, e):
                if w[i] == "\n":
                    w[i] = " "
        self.work = "".join(w)
        self.take(ident, r"`([^`\n]+)`", key=lambda m: m.group(1))
        self.take(ident, r"\]\(\s*<?([^)\s>]+)[^)]*\)", key=lambda m: m.group(1).rstrip("/"))
        self.take(ident, r"(?:https?://|www\.)[^\s)>\]\"']*[^\s)>\]\"'.,;:]", key=lambda m: m.group(0).rstrip("/"))
        self.take(ident, r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
        self.take(ident, r"(?<![\w/])(?:~?/|\.{1,2}/|[A-Za-z]:\\)?(?:[\w.-]+[/\\])+[\w.-]*\w|"
                         r"\b[\w-]+\.(?:py|md|json|ya?ml|toml|txt|js|ts|sh|ps1|cfg|ini|csv|html|go|rs|sql|lock)\b")
        self.take(ident, r"(?<![\w-])(?:--[A-Za-z][\w-]+|-[A-Za-z])(?![\w-])")
        self.take(ident, r"\b[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b|\b[a-z]+[A-Z][A-Za-z0-9]*\b")
        self.take(ident, r"\b[A-Za-z]+\d+[A-Za-z0-9]*\b")      # v2, p99, H1
        self.take("attribution", r"\[\d+(?:[,\u2013-]\s?\d+)*\]|\[\^[\w-]+\]")
        self.take("attribution", r"\(([A-Z][\w'-]+(?: et al\.)?(?: (?:and|&) [A-Z][\w'-]+)?),? (\d{4}[a-z]?)\)",
                  key=lambda m: f"{m.group(1)} {m.group(2)}".lower())
        self.take("attribution", r"\b[Aa]ccording to (?:the )?((?:[A-Z][\w'&-]*(?: of)?\s?)+|[a-z]+(?: [a-z]+)?)",
                  key=lambda m: m.group(1).strip().lower(), keep=True)
        self.take("attribution", rf"\b((?:[A-Z][\w'&-]+ )*[A-Z][\w'&-]+) (?:{ATTR_VERB})\b",
                  key=lambda m: re.sub(r"^(?:the|a|an) ", "", m.group(1).lower()) if m.group(1) not in ("It", "This", "That", "He", "She", "They", "We", "I") else "",
                  keep=True)
        self.take("dates", r"\b\d{4}-\d{2}-\d{2}\b")
        self.take("dates", r"\b(?:v|version |release )(\d+(?:\.\d+)+)\b|\b(\d+\.\d+\.\d+)(?:[-+][\w.]+)?\b",
                  key=lambda m: "v" + (m.group(1) or m.group(2)), flags=re.I)
        self.take("dates", rf"\b(?:(\d{{1,2}}) )?({MONTH_RE})\.?(?: (\d{{1,2}})(?:st|nd|rd|th)?)?,? (\d{{4}})\b",
                  key=lambda m: f"{m.group(4)}-{MONTHS[m.group(2)[:3].lower()]:02d}"
                                + (f"-{int(m.group(1) or m.group(3)):02d}" if (m.group(1) or m.group(3)) else ""))
        self.take("dates", rf"\b(?:1[6-9]|20)\d{{2}}s?\b(?!\s?(?:{UNITS}))", flags=re.I)
        for m in NUM_RE.finditer(self.work):
            word = m.group("word")
            if word and (word.lower() in ("one", "zero") and not m.group("unit")):
                continue
            if m.start() in self.heads and self.work[m.end():m.end() + 1] in ".)":
                continue    # an ordered-list marker, not a fact
            v, unit = number_key(m)
            key = f"{v} {unit}".strip()
            self.add("numbers", key, m.group(0).strip(), m.start())
            after = re.split(r"[.!?;:,()]", self.work[m.end():m.end() + 40], maxsplit=1)[0].split()[:2]
            counted = next((stem(x.lower()) for x in after if x.isalpha() and x.lower() not in STOP), "")
            self.nums.append((m.start(), key, counted))
        self.take("quotes", r"\"([^\"\n]{2,200})\"|\u201c([^\u201d\n]{2,200})\u201d",
                  key=lambda m: " ".join((m.group(1) or m.group(2)).split()).strip(".,"), keep=True)
        for kw, pos in slop_scan.spec_keywords(self.work, self.raw):
            self.add("spec_keywords", kw, kw, pos)
        self._entities()

    def _entities(self) -> None:
        runs = []   # (text, pos, weak, n): weak = sentence-initial or in a heading
        cap = lambda t: t.group(0)[0].isupper() and t.group(0) not in NOT_ENTITY
        for start, end, heading in self.units:
            seg = self.work[start:end]
            toks = list(re.finditer(r"[A-Za-z][\w'&]*(?:[.-][A-Za-z]\w*)*", seg))
            i = 0
            while i < len(toks):
                if not cap(toks[i]):
                    i += 1
                    continue
                j = i + 1
                while j < len(toks) and cap(toks[j]) and seg[toks[j - 1].end():toks[j].start()] == " ":
                    j += 1
                run, initial = toks[i:j], i == 0
                while run and run[0].group(0).lower() in STOP:
                    run, initial = run[1:], False
                if run:
                    runs.append((" ".join(t.group(0) for t in run), start + run[0].start(), heading or initial, len(run)))
                i = j
        strong = {r[0] for r in runs if not r[2]}
        for text, pos, weak, n in runs:
            acronym = re.fullmatch(r"[A-Z][A-Z0-9]+s?", text)
            if not weak or acronym or text in strong or (n > 1 and not self._is_heading(pos)):
                self.add("entities", text, text, pos)

    def _is_heading(self, pos: int) -> bool:
        return bool(re.match(r"[ \t]*#", self.raw[self.raw.rfind("\n", 0, pos) + 1:]))

    def _units(self):
        """(start, end, is_heading) for each sentence-sized unit of the text."""
        out = []
        for start, end in self.blocks:
            text, base = self.skel[start:end], start
            heading = bool(re.match(r"[ \t]*#", text))
            mk = re.match(r"[ \t]*(?:#{1,6}|[-*+]|\d+[.)]|>|\|)?[ \t]*", text)
            s = mk.end()
            for b in re.finditer(r"[.!?]+[\"')\]*]*\s+(?=[\"'(\[*]*[A-Z0-9])", text):
                prev = re.search(r"(\S+)$", text[s:b.start() + 1])
                if prev and re.fullmatch(r"(?:e\.g|i\.e|etc|vs|cf|al|Dr|Mr|Ms|Mrs|No|approx)\.", prev.group(1), re.I):
                    continue
                out.append((base + s, base + b.end(), heading))
                s = b.end()
            if text[s:].strip():
                out.append((base + s, base + len(text), heading))
        return [(a, b, h) for a, b, h in out if re.search(r"[A-Za-z0-9]", self.skel[a:b])]   # not "|---|" or "***"

    def _sentences(self) -> list[dict]:
        sents = []
        for a, b, _ in self.units:
            w = self.work[a:b]
            modal = Counter(STRENGTH[k] for k, rx in MODAL_RE.items() for _ in rx.finditer(w))
            text = " ".join(self.raw[a:b].replace("**", "").split())
            sents.append({"start": a, "end": b, "line": self.raw.count("\n", 0, a) + 1, "text": text,
                          "key": text.lower(), "nums": [(k, c) for p, k, c in self.nums if a <= p < b],
                          "cw": content_words(w), "negation": len(NEG_RE.findall(w)), "modals": modal,
                          "modal_words": modal_words(w),
                          "spec": Counter(k for k, _, p in self.items["spec_keywords"] if a <= p < b),
                          **{c: Counter(x.lower() for x in rx.findall(w)) for c, rx in MARKERS.items()}})
        return sents

    def sentence_at(self, pos: int) -> dict | None:
        return next((s for s in self.sents if s["start"] <= pos < s["end"]), None)

    def where(self, pos: int) -> dict:
        s = self.sentence_at(pos)
        if s:
            return {"line": s["line"], "text": s["text"]}
        return {"line": self.raw.count("\n", 0, pos) + 1, "text": self.raw[pos:].split("\n", 1)[0].strip()}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def align(bs: list[dict], as_: list[dict]) -> list[tuple[list[int], list[int]]]:
    """Groups of before and after sentences, in four passes.

    1. Identical sentences pair first, in order, wherever they are, so a moved sentence is kept.
    2. Edited sentences pair by content words; merges and splits give one-to-many groups.
    3. What is left pairs by position inside each changed stretch, so "It has not." against "It has."
       is still compared even though neither has a content word.
    4. Anything still alone is a dropped or an added claim.
    """
    pb, pa, groups = set(), set(), []

    def pair(bi, ai):
        groups.append((sorted(bi), sorted(ai)))
        pb.update(bi), pa.update(ai)
    ops = difflib.SequenceMatcher(None, [s["key"] for s in bs], [s["key"] for s in as_], autojunk=False).get_opcodes()
    waiting: dict = {}
    for j, s in enumerate(as_):
        if j not in pa:
            waiting.setdefault(s["key"], []).append(j)
    for i, s in enumerate(bs):
        if i not in pb and waiting.get(s["key"]):
            pair([i], [waiting[s["key"]].pop(0)])
    ub = [i for i in range(len(bs)) if i not in pb]
    ua = [j for j in range(len(as_)) if j not in pa]
    parent = {("b", i): ("b", i) for i in ub}
    parent.update({("a", j): ("a", j) for j in ua})

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for i in ub:
        for j in ua:
            small = min(len(bs[i]["cw"]), len(as_[j]["cw"]))
            if small >= 3 and len(bs[i]["cw"] & as_[j]["cw"]) / small >= SPLIT_MIN:
                parent[find(("b", i))] = find(("a", j))
    for side, xs, ys, other in (("b", ub, ua, "a"), ("a", ua, ub, "b")):
        mine, theirs = (bs, as_) if side == "b" else (as_, bs)
        for i in xs:
            if ys:
                score, j = max((jaccard(mine[i]["cw"], theirs[y]["cw"]), -y) for y in ys)
                if score >= ALIGN_MIN:
                    parent[find((side, i))] = find((other, -j))
    comps: dict = {}
    for node in parent:
        comps.setdefault(find(node), ([], []))[0 if node[0] == "b" else 1].append(node[1])
    for bi, ai in comps.values():
        if bi and ai:
            pair(bi, ai)
    for tag, i1, i2, j1, j2 in ops:
        if tag == "replace":
            for i, j in zip([i for i in range(i1, i2) if i not in pb], [j for j in range(j1, j2) if j not in pa]):
                pair([i], [j])
    groups += [([i], []) for i in range(len(bs)) if i not in pb] + [([], [j]) for j in range(len(as_)) if j not in pa]
    return sorted(groups, key=lambda g: (g[0] or [1e9], g[1]))


def finding(cls, kind, sev, item, before=None, after=None) -> dict:
    return {"class": cls, "kind": kind, "severity": sev, "item": item, "before": before or [], "after": after or []}


def ref(doc: Doc, idxs) -> list[dict]:
    return [{"line": doc.sents[i]["line"], "text": doc.sents[i]["text"]} for i in idxs]


def present(text: str, raw: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(text.lower()) + r"(?!\w)", raw.lower()))


def unmatched(bc: Counter, ac: Counter) -> tuple[list[str], list[str]]:
    """Number keys on each side without a partner; a unit on one side only still matches ("500" and "500 record")."""
    lost, gained = sorted((bc - ac).elements()), sorted((ac - bc).elements())
    for k in list(lost):
        v, unit = (k.split(" ", 1) + [""])[:2]
        for k2 in gained:
            v2, unit2 = (k2.split(" ", 1) + [""])[:2]
            if v == v2 and (not unit or not unit2 or unit == unit2):
                lost.remove(k), gained.remove(k2)
                break
    return lost, gained


def compare_items(cls: str, b: Doc, a: Doc, out: list, kept: dict) -> set:
    drop_sev, add_sev = CLASSES[cls]
    bc = Counter(k for k, _, _ in b.items[cls])
    ac = Counter(k for k, _, _ in a.items[cls])
    first = lambda d, k: next((s, p) for kk, s, p in d.items[cls] if kk == k)
    kept[cls] = sorted(k for k in bc if k in ac)
    dropped = [k for k in sorted(bc) if k not in ac]
    added = [k for k in sorted(ac) if k not in bc]
    if cls in ("identifiers", "entities", "attribution"):   # still there, just not in the same form
        dropped = [k for k in dropped if not present(first(b, k)[0], a.raw) and not present(k.split("code:")[-1], a.raw)]
        added = [k for k in added if not present(first(a, k)[0], b.raw) and not present(k.split("code:")[-1], b.raw)]
    if cls == "numbers":   # "200-500 ms" against "200 ms to 500 ms"
        lost, gained = unmatched(Counter(set(bc)), Counter(set(ac)))
        kept[cls] = sorted(set(kept[cls]) | (set(dropped) - set(lost)))
        dropped, added = lost, gained
    for k in dropped:
        shown, pos = first(b, k)
        out.append(finding(cls, "dropped", drop_sev, shown, [b.where(pos)]))
    for k in added:
        shown, pos = first(a, k)
        out.append(finding(cls, "added", add_sev, shown, after=[a.where(pos)]))
    if cls in ("numbers", "dates"):
        for k in kept[cls]:
            if k in ac and ac[k] < bc[k]:
                shown, pos = first(b, k)
                out.append(finding(cls, "fewer", WARN, f"{shown} ({bc[k]} -> {ac[k]} mentions)", [b.where(pos)]))
    return set(dropped) | set(added)


def compare_numbers(nb: list, na: list, reported: set, pair: tuple, out: list) -> bool:
    """The numbers of one aligned group: a changed value or two values that swapped what they count."""
    show = lambda ns: ", ".join(f"{k} {c}".strip() for k, c in ns) or "none"
    lost, gained = unmatched(Counter(k for k, _ in nb), Counter(k for k, _ in na))
    if (lost or gained) and not set(lost + gained) <= reported:
        out.append(finding("numbers", "changed", ERR, f"{show(nb)} -> {show(na)}", *pair))
        return False
    counts_b = {k: c for k, c in nb if c}
    counts_a = {k: c for k, c in na if c}
    for k, c in counts_b.items():
        if counts_a.get(k) and counts_a[k] != c and c in counts_a.values():
            out.append(finding("numbers", "changed", ERR, f"swapped: {show(nb)} -> {show(na)}", *pair))
            return False
    return True


def show_counts(c: Counter) -> str:
    return ", ".join(f"{k} x{n}" for k, n in sorted(c.items())) or "none"


def modal_words(w: str) -> Counter:
    """Lowercase modals of one sentence; "cannot" and "can't" count as "can", a conditional "should" not at all."""
    out: Counter = Counter()
    for m in LOOSE_MODAL_RE.finditer(w):
        word = m.group(0).lower()
        if word == "should" and (CONDITIONAL_SHOULD.search(w[:m.start()]) or
                                 (m.group(0) == "Should" and not w[:m.start()].strip() and not w.rstrip().endswith("?"))):
            continue
        out["can" if word.startswith("can") else word] += 1
    return out


def modal_shift(wb: Counter, wa: Counter, mb: Counter, ma: Counter, after: str = "") -> str | None:
    """A modal swapped for one that says something else, inside one strength tier or out of it."""
    lost, gained = wb - wa, wa - wb
    for word in sorted(lost):
        to = sorted(t for t in gained if t in MODAL_SHIFTS.get(word, ()))
        if to:
            return f"{word} -> {to[0]}"
        # "You should run it" -> "Run it": a recommendation became an order. "ought to" keeps the count,
        # and "we recommend" keeps the recommendation.
        if None in MODAL_SHIFTS.get(word, ()) and sum(ma.values()) < sum(mb.values()) and not KEEPS_SHOULD.search(after):
            return f"{word} dropped"
    return None


def compare_spec_keywords(b: Doc, a: Doc, out: list, kept: dict) -> None:
    """Uppercase BCP 14 keywords as an exact, case-sensitive multiset: any change is an error."""
    bc = Counter(k for k, _, _ in b.items["spec_keywords"])
    ac = Counter(k for k, _, _ in a.items["spec_keywords"])
    if not bc and not ac:
        return
    kept["spec_keywords"] = 0
    for kind, doc, mine, theirs in (("dropped", b, bc, ac), ("added", a, ac, bc)):
        for k in sorted(mine - theirs):
            pos = next(p for kk, _, p in doc.items["spec_keywords"] if kk == k)
            where = [doc.where(pos)]
            out.append(finding("spec_keywords", kind, ERR, f"{k} ({bc[k]} -> {ac[k]})",
                               *((where, None) if kind == "dropped" else (None, where))))


def compare_sentences(b: Doc, a: Doc, out: list, kept: dict, reported: set) -> None:
    for cls in ("negation", "modals", "quantifiers", "hedges", "connectives", "claims"):
        kept[cls] = 0
    for bi, ai in align(b.sents, a.sents):
        if not ai:
            out.append(finding("claims", "dropped", CLASSES["claims"][0], b.sents[bi[0]]["text"][:80], ref(b, bi)))
            continue
        if not bi:
            out.append(finding("claims", "added", CLASSES["claims"][1], a.sents[ai[0]]["text"][:80], after=ref(a, ai)))
            continue
        kept["claims"] += 1
        pair = (ref(b, bi), ref(a, ai))
        if compare_numbers([n for i in bi for n in b.sents[i]["nums"]], [n for j in ai for n in a.sents[j]["nums"]],
                           reported, pair, out):
            pass
        nb = sum(b.sents[i]["negation"] for i in bi)
        na = sum(a.sents[j]["negation"] for j in ai)
        if (nb > 0) != (na > 0):
            out.append(finding("negation", "changed", ERR, f"polarity flipped ({nb} -> {na} negations)", *pair))
        elif nb != na:
            out.append(finding("negation", "changed", WARN, f"negation count {nb} -> {na}", *pair))
        else:
            kept["negation"] += 1
        mb = sum((b.sents[i]["modals"] for i in bi), Counter())
        ma = sum((a.sents[j]["modals"] for j in ai), Counter())
        rank = {v: k for k, v in STRENGTH.items()}
        sb = max((rank[k] for k in mb), default=0)
        sa = max((rank[k] for k in ma), default=0)
        if sb and sa and sb != sa:
            out.append(finding("modals", "changed", ERR, f"strength {STRENGTH[sb]} -> {STRENGTH[sa]}", *pair))
        elif shift := modal_shift(sum((b.sents[i]["modal_words"] for i in bi), Counter()),
                                  sum((a.sents[j]["modal_words"] for j in ai), Counter()), mb, ma,
                                  " ".join(a.sents[j]["text"] for j in ai)):
            out.append(finding("modals", "changed", ERR, shift, *pair))
        elif mb != ma:
            kind = "dropped" if sum(mb.values()) > sum(ma.values()) else "added"
            out.append(finding("modals", kind, WARN, f"modals {dict(sorted(mb.items()))} -> {dict(sorted(ma.items()))}", *pair))
        else:
            kept["modals"] += 1
        kb = sum((b.sents[i]["spec"] for i in bi), Counter())
        ka = sum((a.sents[j]["spec"] for j in ai), Counter())
        if kb != ka:
            out.append(finding("spec_keywords", "changed", ERR, f"{show_counts(kb)} -> {show_counts(ka)}", *pair))
        elif kb:
            kept["spec_keywords"] = kept.get("spec_keywords", 0) + 1
        for cls in ("quantifiers", "hedges", "connectives"):
            cb = sum((b.sents[i][cls] for i in bi), Counter())
            ca = sum((a.sents[j][cls] for j in ai), Counter())
            for word in sorted(cb - ca):
                out.append(finding(cls, "dropped", WARN, word, *pair))
            family = lambda c: Counter(CONNECTIVE_FAMILY.get(w.strip(", "), "causal") for w in c.elements())
            grew = family(ca) - family(cb) if cls == "connectives" else Counter()
            for word in sorted(ca - cb):
                fam = CONNECTIVE_FAMILY.get(word.strip(", "), "causal")
                sev = CLASSES[cls][1] if grew[fam] > 0 else WARN
                grew[fam] -= 1
                out.append(finding(cls, "added", sev, word, *pair))
            if cb == ca:
                kept[cls] += 1


def own_tells(before: str, after: str) -> tuple[list[dict], list[dict], int, int]:
    rb, ra = slop_scan.scan(before, "before", False), slop_scan.scan(after, "after", False)
    rb.hits += slop_scan.echo_fragments(before)
    ra.hits += slop_scan.echo_fragments(after)
    cb, ca = Counter(h.rule for h in rb.hits), Counter(h.rule for h in ra.hits)
    tier = {h.rule: h.tier for h in ra.hits}
    per1k = lambda c, n: round(c / n * 1000, 1) if n else 0.0
    rows, notes = [], []
    for rule in sorted(ca):
        pb, pa = per1k(cb[rule], rb.words), per1k(ca[rule], ra.words)
        if not cb[rule] or pa > pb:
            rows.append({"rule": rule, "tier": tier[rule], "before": cb[rule], "after": ca[rule],
                         "before_per_1k": pb, "after_per_1k": pa, "delta_per_1k": round(pa - pb, 1)})
            first = next(h for h in ra.hits if h.rule == rule)
            notes.append(finding("own_tells", "added", WARN, f"{rule} (T{tier[rule]}) {cb[rule]} -> {ca[rule]}, "
                                 f"{pb} -> {pa} per 1k", after=[{"line": first.line, "text": first.text}]))
    punct = []
    for text in (before, after):
        c = slop_scan.clean(text.replace("\r\n", "\n"))
        punct.append((len(re.findall(slop_scan.RULE_BY_ID["dash"][3], c)), len(re.findall(r";|(?<!\d):(?!\d)", c))))
    (db, sb), (da, sa) = punct
    if da < db and sa > sb:
        notes.append(finding("own_tells", "changed", WARN, f"substitution: dashes {db} -> {da} while semicolons "
                             f"and colons {sb} -> {sa}; the dash was replaced, not the sentence rewritten"))
    return rows, notes, rb.words, ra.words


def compare(before: str, after: str, source_mode: bool = False, allowed: str | None = None) -> dict:
    b, a = Doc(before), Doc(after)
    out: list[dict] = []
    kept: dict = {}
    reported = set()
    for cls in ("numbers", "dates", "identifiers", "entities", "quotes", "attribution"):
        found = compare_items(cls, b, a, out, kept)
        if cls == "numbers":
            reported = found
    compare_spec_keywords(b, a, out, kept)
    compare_sentences(b, a, out, kept, reported)
    tells, notes, wb, wa = own_tells(before, after)
    ratio = round(wa / wb, 2) if wb else None
    if ratio is not None and not source_mode and (ratio < CUT or ratio > GROWTH):
        what = f"cut {round((1 - ratio) * 100)}%" if ratio < CUT else f"grew {round((ratio - 1) * 100)}%"
        out.append(finding("length", "changed", WARN, f"words {wb} -> {wa}: {what}"))
    out += notes
    if source_mode:
        out = [dict(f, severity=WARN) if f["kind"] in ("dropped", "fewer") else f for f in out]
    if allowed:
        out = [f for f in out if not (f["kind"] == "added" and is_allowed(f, allowed))]
    line = lambda f: (f["before"] or f["after"] or [{"line": 0}])[0]["line"]
    out.sort(key=lambda f: (line(f), f["item"]))
    classes = {}
    for cls in CLASSES:
        fs = [f for f in out if f["class"] == cls]
        if cls not in kept and not fs:
            continue
        k = kept.get(cls, 0)
        entry = {"kept": k if isinstance(k, int) else len(k)}
        if not isinstance(k, int):
            entry["kept_items"] = k
        for kind in KINDS:
            entry[kind] = [{x: f[x] for x in ("severity", "item", "before", "after")} for f in fs if f["kind"] == kind]
        classes[cls] = entry
    errors = sum(f["severity"] == ERR for f in out)
    return {"words": {"before": wb, "after": wa, "ratio": ratio, "source_mode": source_mode},
            "summary": {"errors": errors, "warnings": len(out) - errors},
            "classes": classes, "own_tells": tells, "limit": LIMIT}


def is_allowed(f: dict, allowed: str) -> bool:
    if f["class"] == "claims":
        cw = content_words(f["after"][0]["text"])
        return any(jaccard(cw, content_words(l)) >= 0.4 for l in allowed.splitlines() if l.strip())
    if f["class"] not in ("numbers", "dates", "identifiers", "entities", "quotes", "attribution"):
        return False
    keys = {k for k, _, _ in Doc(allowed).items[f["class"]]}
    return bool({k for k, _, _ in Doc(f["item"]).items[f["class"]]} & keys) or present(f["item"], allowed)


def render(res: dict, before_name: str = "BEFORE", after_name: str = "AFTER") -> str:
    w, s = res["words"], res["summary"]
    lines = [f"== fidelity: {before_name} -> {after_name}: words {w['before']} -> {w['after']} (ratio {w['ratio']}) | "
             f"{s['errors']} errors, {s['warnings']} warnings", "   " + res["limit"]]
    for cls, entry in res["classes"].items():
        lines.append(f"   [{cls}] kept {entry['kept']}" + "".join(f", {k} {len(entry[k])}" for k in KINDS if entry[k]))
        for kind in KINDS:
            for f in entry[kind]:
                lines.append(f"     {f['severity'].upper():5} {kind}: {f['item']}")
                for side in ("before", "after"):
                    for r in f[side]:
                        t = r["text"] if len(r["text"]) <= 160 else r["text"][:157] + "..."
                        lines.append(f"           {side:6} L{r['line']}: \"{t}\"")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", metavar="FILE", help="BEFORE AFTER, or just AFTER with --source")
    ap.add_argument("--source", metavar="FILE", help="compare a draft against the notes or document it was written "
                    "from: anything added is still reported, anything left out only warns")
    ap.add_argument("--allow-added", metavar="FILE", help="facts the user supplied, one per line; not reported as added")
    ap.add_argument("--json", action="store_true", help="emit JSON")
    ap.add_argument("--strict", action="store_true", help="exit 1 when there are warnings but no errors")
    args = ap.parse_args(argv)
    paths = ([args.source] if args.source else []) + args.files
    if len(paths) != 2:
        ap.error("give BEFORE and AFTER, or --source FILE and AFTER")
    texts = []
    for p in paths + ([args.allow_added] if args.allow_added else []):
        with open(p, encoding="utf-8", errors="replace") as fh:
            texts.append(fh.read())
    res = compare(texts[0], texts[1], source_mode=bool(args.source), allowed=texts[2] if args.allow_added else None)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(json.dumps(res, indent=2, ensure_ascii=False) if args.json else render(res, paths[0], paths[1]))
    if res["summary"]["errors"]:
        return 2
    return 1 if args.strict and res["summary"]["warnings"] else 0


if __name__ == "__main__":
    sys.exit(main())
