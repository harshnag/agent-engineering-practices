#!/usr/bin/env python3
"""Scan prose for AI-writing tells and report weighted density.

Usage:
  python slop_scan.py FILE [FILE ...]
  cat draft.md | python slop_scan.py
  python slop_scan.py draft.md --json
  python slop_scan.py draft.md --max 8      # exit 1 if weighted density > 8 per 1k words
  python slop_scan.py story.txt --fiction   # also check fiction slop lists
  python slop_scan.py --before draft_v1.md draft_v2.md   # also check what the rewrite dropped or added

Code blocks, inline code, URLs, and front matter are ignored. Results are evidence
for a human-quality review, not proof of AI authorship. The stats block, including
the Graphite reference values, is reported for comparison and never changes the verdict,
except the tier-3 uniform-rhythm hit (sentence-length SD < 6 over 15+ sentences).

Steps get four extra checks (step-too-long, step-semicolon, step-two-instructions,
step-condition-last), from ASD-STE100 rules on procedures. There is no option for them:
they run on every item that is a step and on nothing else. They are advice on how to
write instructions, not AI tells, so they are reported in their own "instruction checks"
section and never change the weighted density or the verdict. A step is a task-list item
("- [ ] ..."); a numbered item whose first word, after any leading "If/When/Unless ...,"
clause, is a bare imperative verb from STEP_VERBS; or a bullet that passes the same test
and sits in a list after a lead-in line ending with ":". Long sentences, semicolons and
uppercase BCP 14 keywords (MUST, SHOULD, MAY, ...) across the whole text are counted in
the stats only.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from dataclasses import dataclass, field

WEIGHTS = {1: 3.0, 2: 1.5, 3: 0.5}

def words(*items: str) -> str:
    return r"\b(?:" + "|".join(items) + r")\b"

# (id, tier, description, regex, flags)
RULES: list[tuple[str, int, str, str, int]] = [
    # Tier 1
    ("not-x-but-y", 1, "Not X but Y / not just X but Y",
     r"\bnot\s+(?:just|only|merely|simply|about)\b[^.!?\n]{0,80}?\bbut\b", re.I),
    ("its-not-x-its-y", 1, "It's not X, it's Y (incl. split across sentences)",
     r"\b(?:is|are|was|were|it's|that's)(?: not|n't)\s+(?:just |only |merely |simply |about )?[^.!?\n]{1,60}?[.;,:\u2014\u2013-]+\s*(?:it|this|that|they|he|she|we|you)(?:'s| is| are|'re| was| were)\b", re.I),
    ("not-because", 1, "Not because X, but because Y",
     r"\bnot because\b[^.!?\n]{1,80}[.,;]?\s*(?:but\s+)?because\b", re.I),
    ("countdown", 1, "Countdown negation (Not X. Not Y. Z.)",
     r"(?:^|[.!?]\s+)Not (?:a |an |the )?[^.!?\n]{1,30}\.\s+Not (?:a |an |the )?[^.!?\n]{1,30}\.", 0),
    ("self-answered-q", 1, "Self-answered question (The result? X.)",
     r"(?:^|[.!?]\s+)(?:The|And the|But the|So the)\s+(?:\w+\s){0,3}\w+\?\s+[A-Z]", 0),
    ("chatbot-residue", 1, "Chatbot residue",
     words(r"great question", r"certainly!", r"of course!", r"absolutely!", r"I hope this helps",
           r"I hope this clarifies", r"let me know if", r"feel free to", r"don't hesitate to",
           r"would you like me to", r"happy to help", r"I'd be happy to", r"as an AI",
           r"as a large language model", r"you're absolutely right", r"is there anything else"), re.I),
    ("chat-artifact", 1, "Chat tool artifact",
     r"citeturn\d|\[oaicite:\d+\]|contentReference\[|utm_source=chatgpt\.com|\u3010\d+\u2020", 0),
    ("knowledge-hedge", 1, "Knowledge-limit hedge / guessed gap",
     words(r"as of my (?:last|latest) (?:update|training)", r"my knowledge cutoff", r"while specific details (?:are|remain) (?:limited|scarce)",
           r"not (?:widely|publicly|extensively) (?:documented|available|disclosed)", r"based on (?:the )?available information",
           r"maintains a low profile"), re.I),
    ("closer", 1, "Emphasis closer",
     words(r"let that sink in", r"read that again", r"full stop\.", r"that's the (?:real )?(?:win|point|lesson|secret)",
           r"and that's okay", r"make no mistake"), re.I),
    ("run-up", 1, "Staged run-up / false suspense",
     words(r"here's the (?:thing|kicker|catch|deal|truth|problem)", r"here's (?:what|why|where|how) (?:it gets|most people|you need|that matters|this matters)",
           r"let's (?:dive|delve|break (?:this|it) down|unpack|explore)", r"without further ado", r"the (?:uncomfortable |simple |hard )?truth is",
           r"the reality is", r"it turns out", r"let me be clear", r"real talk", r"buckle up"), re.I),
    ("significance", 1, "Inflated significance / legacy",
     words(r"(?:stands|serves) as a (?:testament|reminder)", r"a testament to", r"(?:pivotal|crucial|vital|key|significant) (?:moment|role|turning point)",
           r"marking a (?:pivotal|significant|new)", r"reflect(?:s|ing)? (?:a )?broader", r"(?:enduring|lasting) legacy", r"indelible mark",
           r"setting the stage for", r"(?:ever-)?evolving landscape", r"despite these challenges", r"the future looks bright",
           r"exciting times (?:lie )?ahead", r"paving the way for", r"deeply rooted"), re.I),
    ("ing-rider", 1, "Shallow -ing rider",
     r",\s+(?:thereby\s+|further\s+)?(?:highlighting|underscoring|emphasizing|showcasing|reflecting|symbolizing|cementing|solidifying|fostering|cultivating|contributing to|paving the way)\b", re.I),
    ("saying", 1, "Deep-sounding saying / invented label",
     words(r"at its core", r"the real question is", r"what really matters", r"the heart of the matter",
           r"is the (?:language|currency|architecture) of", r"\w+ (?:paradox|trap)\b"), re.I),
    ("strawman", 1, "Arguing with no one",
     words(r"I'm not saying", r"to be clear,", r"don't get me wrong", r"this is not to say", r"a tempting approach would be",
           r"one might be tempted", r"some might (?:say|argue)"), re.I),
    ("borrowed-authority", 1, "Vague attribution",
     words(r"experts (?:say|argue|believe|agree|note)", r"studies (?:show|suggest)", r"research (?:shows|suggests)", r"observers (?:have )?(?:noted|cited)",
           r"industry reports", r"(?:critics|many) (?:have )?(?:argued|noted|say)", r"active social media presence"), re.I),
    ("signpost", 1, "Signposted structure / recap",
     words(r"in conclusion", r"to sum up", r"in summary", r"in this (?:article|post|section|guide),? (?:we|I)(?:'ll| will)",
           r"as we(?:'ve| have) seen", r"key takeaways?"), re.I),
    # Definition by contrast (Graphite 2026: 105-576x human). Tier 1 only where the clause both denies
    # and asserts, i.e. reframes ("less like X and more like Y", "should not be confused with"); "is not
    # just X, it is Y" is already its-not-x-its-y. A bare contrast that may be doing honest work is tier 2.
    ("corrective-frame", 1, "Corrective framing / definition by contrast",
     r"\bless (?:like )?(?:a|an) [^.!?\n]{1,40}?,? (?:and )?more (?:like )?|\bshould not be confused with\b", re.I),
    ("importance-flag", 1, "Announcing importance instead of showing it",
     r"\bmatters because\b|\b(?:this|the|that) (?:distinction|difference) matters\b|\bthis is (?:why|where)\b[^.!?\n]{0,60}?\bmatters\b"
     r"|\babsolutely (?:essential|critical)\b", re.I),
    # Tier 2
    ("contrast-frame", 2, "Contrast frame (rather than being..., not simply a...)",
     r"\brather than (?:being|treated|treating|relying)\b|\bnot (?:simply|just|merely) (?:a|an)\b", re.I),
    ("tradeoff-dodge", 2, "Benefit with no stated cost (without sacrificing...)",
     r"\bwithout (?:sacrificing|compromising|losing|requiring)\b", re.I),
    # Sentence-final ", <verb>ing ..." of 3+ words (Reinhart 2025: participial clauses 2-5x human). The
    # named riders above are tier 1; this is the general shape. Prepositions ending in -ing, "using" and
    # "depending" (instrumental, common in human technical prose), -ing nouns, lists ("reading, writing")
    # and gerund subjects after an introductory clause are excluded in is_participial_tail().
    ("participial-tail", 2, "Sentence-final participial tail",
     r",\s+(?:thereby\s+|thus\s+)?([a-z]{3,}ing)\b([^.!?\n;:]*)[.!?](?=[\s\"')\]]|$)", 0),
    # "How to" is excluded: it is common in human instructions.
    ("wh-heading", 2, "Wh-heading (Why X Matters, What We Found)",
     r"(?m)^#{1,6}[ \t]+\**(?:Why|What|How|When|Where)\b(?![ \t]+to\b)", 0),
    ("announce-list", 2, "Compulsive counting / announce-then-list",
     r"\b(?:here are|there are) (?:the )?(?:two|three|four|five) (?:\w+ )?(?:things|reasons|ways|keys?|lessons|takeaways)\b", re.I),
    # Reported as density, flagged only above DASH_PER_1K (see scan()); the writer's own rate wins.
    ("dash", 2, "Em/en dash density", r"\u2014|(?<=\w)\s?\u2013\s?(?=[a-z])|\s--\s", 0),
    ("triad", 3, "X, Y, and Z triad", r"(?<!, )\b\w+(?: \w+)?, \w+(?: \w+)?,? and \w+\b", 0),
    ("false-range", 2, "From X to Y (false range)", r"\bfrom [a-z]+(?: [a-z]+)? to [a-z]+(?: [a-z]+)?(?:,| and)", re.I),
    ("copula-dodge", 2, "Avoiding is/has (serves as, boasts)", words(r"serves as", r"stands as", r"functions as", r"acts as a", r"boasts"), re.I),
    ("sales", 2, "Sales / brochure language",
     words(r"nestled", r"in the heart of", r"breathtaking", r"must-visit", r"rich (?:cultural )?(?:heritage|history|tapestry)", r"renowned",
           r"groundbreaking", r"world-class", r"unparalleled", r"game-changer", r"cutting-edge", r"unlock the (?:full )?(?:power|potential)",
           r"elevate your", r"take \w+ to the next level"), re.I),
    ("teacher", 2, "Teacher / pitch voice", words(r"think of it (?:as|like)", r"imagine a world", r"put simply", r"simply put", r"in simple terms"), re.I),
    ("candor", 2, "Performed candor", words(r"I'm going to be honest", r"since we're being honest", r"and yes, I", r"this (?:isn't|is not) a rant", r"I promise"), re.I),
    ("stakes", 2, "Stakes inflation",
     words(r"fundamentally (?:reshape|change|transform)", r"define the next era", r"something entirely new", r"change everything", r"revolutioni[sz]e"), re.I),
    ("listicle-prose", 2, "Listicle in a trench coat", r"(?m)^(?:The|My) (?:first|second|third|fourth|fifth) (?:\w+ )?(?:is|was|takeaway|lesson|reason|wall|step)\b", 0),
    ("bold-bullet", 2, "Bold-first bullet", r"(?m)^\s*(?:[-*+]|\d+[.)])\s+\*\*[^*\n]{1,60}\*\*\s*:?", 0),
    ("emoji-deco", 2, "Emoji/arrow decoration",
     r"[\u2192\u21d2\u2705\u2728\u274c\u26a1\u2b50]|[\U0001F300-\U0001FAFF]", 0),
    # Tier 3
    ("magic-adverb", 3, "Magic adverb",
     words(r"quietly", r"deeply", r"fundamentally", r"truly", r"genuinely", r"remarkably", r"incredibly", r"profoundly",
           r"seamlessly", r"effortlessly", r"inherently", r"arguably"), re.I),
    ("filler-transition", 3, "Filler transition",
     r"(?:^|[.!?]\s+)(?:Moreover|Furthermore|Additionally|Notably|Importantly|Interestingly|Crucially|Ultimately),|\bit(?:'s| is) worth noting\b|\bit bears mentioning\b", re.I | re.M),
    ("hedge-stack", 3, "Stacked hedges", words(r"could potentially", r"might potentially", r"may potentially", r"could arguably", r"might arguably", r"possibly could"), re.I),
    ("false-agency", 3, "False agency", words(r"the data (?:tells|shows) us", r"the (?:decision|answer|pattern) emerge[sd]", r"the market rewards", r"the culture shift(?:s|ed)"), re.I),
    ("vague-declarative", 3, "Vague declarative",
     words(r"the (?:implications|stakes|consequences) are (?:significant|high|real|profound)", r"the reasons are (?:structural|complex)"), re.I),
    ("curly-quote", 3, "Curly quotes", r"[\u201c\u201d\u2018\u2019]", 0),
]
RULE_BY_ID = {r[0]: r for r in RULES}
# A weaker rule does not fire where a stronger rule already matched the same words.
SUPPRESSED_BY = {"contrast-frame": ("not-x-but-y", "its-not-x-its-y", "corrective-frame"),
                 "participial-tail": ("ing-rider",)}

VOCAB_A = [
    "garner", "garnered", "foster", "fosters", "fostering", "interplay", "realm", "multifaceted",
    "meticulous", "meticulously", "showcase", "showcases", "showcasing",
    "commendable", "noteworthy", "invaluable", "embark", "embarking", "beacon", "enduring", "vibrant", "bustling",
    "ever-evolving", "landscape", "navigate", "navigating", "unwavering", "profound", "resonate", "resonates",
    "elevate", "harness", "unleash", "seamless", "robust", "leverage", "leveraging", "streamline", "holistic",
    "paramount", "symphony", "mosaic", "cornerstone", "linchpin",
]
# 2023-24 era words (GPT-4 / GPT-4o). Newer models have largely abandoned them: "delve" fell from 0.35%
# to 0.02% of arXiv abstracts by 2026. Still reported, at tier 3, but they never count towards the
# dense-cluster promotion, because their absence is no longer evidence of anything.
VOCAB_ERA = [
    "delve", "delves", "delving", "tapestry", "testament", "intricate", "intricacies", "pivotal",
    "underscores", "underscore", "underscoring", "bolster", "bolstered",
]
DASH_PER_1K = 3.0       # Graphite 2026 human web-article rate is about 3.1 per 1k words
UNIFORM_SD = 6.0        # sentence-length SD below this over UNIFORM_MIN sentences is a tier-3 hit
UNIFORM_MIN = 15
# Graphite "AI Tells" 2026, web articles. Shown for comparison only; never used for the verdict.
REFERENCE = {
    "label": "web-article baseline, Graphite 2026; genre-dependent",
    "mean_word_letters": {"human": 4.9, "current_models": "5.2-5.7"},
    "sentence_sd": {"human": 17.0, "current_models": "5.8-8.4"},
    "sentence_skew": {"human": 1.10, "current_models": "0.24-0.45"},
    "longest_sentence_words": {"human": 73.6, "current_models": "32-40"},
    "parens_per_1k": {"human": 7.7, "current_models": "0.04-0.9"},
}
ING_EXCLUDE = set("""
including according following regarding concerning considering excluding using depending assuming
starting beginning ranging during nothing something anything everything thing string king ring spring
bring morning evening ceiling building meeting setting heading pending remaining existing
""".split())
INTRO_WORDS = set("""
if when whenever once because although though while after before unless since until as with without
for in on at by from during given
""".split())
STOPWORDS = set("""
a an the and or but of in on at to from by with for as is are was were be been being it its this that
these those you your we our they their he she his her i my me not no if then than so do does did can
will would should could may might must have has had just also very more most some any all each there
here what which who when where why how into out up about over again too only own same such
""".split())
FICTION_WORDS = [
    "elara", "kael", "elias", "silas", "thorne", "lyra", "seraphina", "whispered", "murmured", "gaze", "flickered",
    "flickering", "shimmering", "etched", "crimson", "obsidian", "palpable", "unease", "newfound",
]
FICTION_PHRASES = [
    r"took a deep breath", r"voice (?:barely )?(?:above )?a whisper", r"voice barely audible", r"couldn't help but (?:feel|wonder|notice)",
    r"couldn't shake the feeling", r"(?:shiver|chill) (?:ran |run |down )", r"heart (?:pounding|hammered|hammering)",
    r"air was thick with", r"hung (?:heavy )?in the air", r"casting long shadows", r"dipped below the horizon",
    r"a mixture of", r"smile playing on", r"brow furrowed", r"breath (?:she|he|they) didn't know", r"something akin to",
    r"days turned into weeks", r"whatever challenges lay ahead", r"renewed sense of purpose", r"dust motes danced",
    r"mind rac(?:ed|ing)",
]

# Steps. The idea of sorting procedure text from description before applying sentence caps, and the
# trailing-condition check, are adapted from evals/ste_lint.py in AminBlg/SimpleEnglish, MIT licence,
# (c) 2026 AminBlg. The rules themselves are ASD-STE100 Issue 9 (5.1-5.4, 8.1, 8.4-8.7), paraphrased;
# no word from the ASD dictionary is shipped here. STEP_VERBS is an ordinary list of instruction verbs.
STEP_VERBS = set("""
run add set open close install uninstall create delete remove restart reboot check make use copy paste
click select enter type send record ask keep start stop deploy push pull merge update upgrade read write
test confirm verify go sign build commit review save edit change replace rename move list find search
fetch clone tag note mark enable disable configure call reply report tell wait retry rerun restore
revert apply approve publish release upload download attach drop kill schedule submit sync watch look
leave put give take choose pick skip print export import load reload refresh clear reset rebase squash
fix define pin unpin grant revoke rotate generate compile lint follow repeat compare ensure avoid prefer
drain
do don't never always
""".split())
# "Test results are stored", "Test coverage went up": a noun, not a verb, when one of these comes next.
NOT_AFTER_VERB = set("""
is are was were be been being am has have had will can must should may might would could does did of
went goes got gets became becomes grew grows fell falls rose rises stayed stays remained remains seems
seemed now
""".split())
ADVICE_LABEL = "instruction checks (advice, not AI tells)"
STEP_MAX_WORDS = 20     # ASD-STE100 rule 5.1, procedures
LONG_SENTENCE = 25      # rule 6.3, descriptions; whole-text stats only
SUBORDINATORS = r"(?:if|when|whenever|once|after|before|while|until|unless|as soon as)\b"
# "If the build fails, then rerun it": a numbered item is tested for its verb after this lead-in.
LEAD_CONDITION = re.compile(r"^(?:if|when|unless)\b[^,]*,\s*(?:then\s+)?", re.I)
# "Check if the port is open" asks whether; "Restart it if needed" is a stock tail, not a condition to read first.
COND_NOT_AFTER = set("check ask confirm verify test record note see know decide say tell find learn show log report".split())
COND_STOCK_TAIL = re.compile(r"(?:if|when) (?:needed|necessary|required|any|so|not|possible|applicable|present)\W*$", re.I)
STEP_UNIT = (r"(?:%|ms|s|secs?|seconds?|mins?|minutes?|h|hrs?|hours?|days?|weeks?|months?|years?|[kKMGT]i?B|bytes?|"
             r"px|em|rem|V|A|W|Hz|[kMG]Hz)")
SPEC_KEYWORD_RE = re.compile(r"\b(?:MUST\s+NOT|MUST|SHALL\s+NOT|SHALL|SHOULD\s+NOT|SHOULD|NOT\s+RECOMMENDED|RECOMMENDED|"
                             r"REQUIRED|MAY|OPTIONAL)\b")


@dataclass
class Hit:
    rule: str
    tier: int
    desc: str
    line: int
    text: str


@dataclass
class Report:
    source: str
    words: int
    hits: list[Hit] = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    # Step checks: STE conformance is advice for instructions, not evidence of AI writing, so these
    # never enter the weighted density or the verdict.
    advice: list[Hit] = field(default_factory=list)


def clean(text: str) -> str:
    """Blank out code, URLs and front matter but keep line numbers stable."""
    def blank(m: re.Match) -> str:
        return re.sub(r"[^\n]", " ", m.group(0))
    text = re.sub(r"\A---\n.*?\n---\n", blank, text, flags=re.S)
    text = re.sub(r"```.*?```|~~~.*?~~~", blank, text, flags=re.S)
    text = re.sub(r"`[^`\n]+`", blank, text)
    # Link targets before bare URLs: a URL match that swallows the closing ")"
    # would otherwise let the link pattern run on and blank whole paragraphs.
    text = re.sub(r"\]\([^)\n]*\)", blank, text)
    text = re.sub(r"https?://[^\s)>\]]+|www\.[^\s)>\]]+", blank, text)
    comments = [m.span() for m in re.finditer(r"<!--.*?-->", text, flags=re.S)]
    def blank_code(m: re.Match) -> str:
        if any(s <= m.start() < e for s, e in comments):
            return m.group(0)
        return blank(m)
    # Indented code block: 4+ spaces after a blank line, outside HTML comments.
    text = re.sub(r"(?m)(?<=\n\n)(?:(?: {4}|\t).*(?:\n|$)|[ \t]*\n(?=(?: {4}|\t)))+", blank_code, text)
    return text


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def snippet(text: str, start: int, end: int) -> str:
    s = max(0, text.rfind("\n", 0, start) + 1)
    e = text.find("\n", end)
    e = len(text) if e == -1 else e
    line = text[s:e].strip()
    return line if len(line) <= 140 else line[:137] + "..."


def prose_lines(text: str) -> str:
    """Blank headings, list items, tables and quotes, keeping line numbers."""
    return "\n".join("" if re.match(r"\s*(?:#|[-*+]\s|\d+[.)]\s|\||>)", l) else l for l in text.splitlines())


def sentences(text: str) -> list[tuple[str, int]]:
    """(sentence, line) pairs from running prose only."""
    prose = prose_lines(text)
    out = []
    for m in re.finditer(r"\S(?:[^.!?]|[.!?]+(?!\s|$))*?(?:[.!?]+(?=\s|$)|(?=\n[ \t]*\n)|\Z)", prose, re.S):
        s = " ".join(m.group(0).split())
        if s:
            out.append((s, line_of(prose, m.start())))
    return out


def skewness(xs: list[int]) -> float:
    m, sd = statistics.mean(xs), statistics.pstdev(xs)
    return round(sum((x - m) ** 3 for x in xs) / len(xs) / sd ** 3, 2) if sd else 0.0


def rhythm(text: str) -> dict:
    prose = prose_lines(text)
    lens = [len(s.split()) for s, _ in sentences(text)]
    paras = [p for p in re.split(r"\n\s*\n", prose) if p.strip()]
    one_line = sum(1 for p in paras if len(re.findall(r"[.!?](?:\s|$)", p.strip())) <= 1 and len(p.split()) < 20)
    toks = re.findall(r"[A-Za-z][A-Za-z'\u2019-]*", text)
    n = len(toks)
    per1k = (lambda c: round(c / n * 1000, 1)) if n else (lambda c: 0.0)
    out = {"sentences": len(lens), "paragraphs": len(paras)}
    if lens:
        over = sum(1 for x in lens if x > LONG_SENTENCE)
        out.update(sentences_over_25_words=over, sentences_over_25_share=round(over / len(lens), 2))
    if len(lens) >= 5:
        mean = statistics.mean(lens)
        sd = statistics.pstdev(lens)
        out.update(mean_sentence_words=round(mean, 1), sentence_length_cv=round(sd / mean, 2) if mean else 0,
                   sentence_sd=round(sd, 1), sentence_skew=skewness(lens), longest_sentence_words=max(lens))
    if paras:
        out["short_single_sentence_paragraph_ratio"] = round(one_line / len(paras), 2)
    if n:
        out["mean_word_letters"] = round(sum(len(re.sub(r"[^A-Za-z]", "", t)) for t in toks) / n, 2)
        out["parens_per_1k"] = per1k(text.count("("))
        out["contractions_per_1k"] = per1k(sum(1 for t in toks if re.search(r"[a-z]['\u2019](?:t|s|re|ve|ll|d|m)$", t, re.I)))
        out["questions_per_1k"] = per1k(len(re.findall(r"\?(?=\s|$)", prose)))
        out["dashes_per_1k"] = per1k(len(re.findall(RULE_BY_ID["dash"][3], text)))
        out["semicolons_per_1k"] = per1k(re.sub(r"&#?\w+;", "", text).count(";"))
    out["reference"] = REFERENCE
    return out


def is_participial_tail(text: str, m: re.Match) -> bool:
    """Keep a ", <verb>ing ..." match only when it is a tail on a finished clause, not a list or a subject."""
    word, tail = m.group(1), m.group(2)
    if word in ING_EXCLUDE or len(word) < 5 or len((word + tail).split()) < 3:
        return False
    if re.search(r",\s*(?:and|or)\b", tail):            # "dispatch, reclaiming work, or retirement"
        return False
    start = max(text.rfind(". ", 0, m.start()), text.rfind("? ", 0, m.start()), text.rfind("! ", 0, m.start()),
                text.rfind("\n\n", 0, m.start()), text.rfind(": ", 0, m.start()))
    sentence = text[start + 2 if start >= 0 else 0:m.start()]
    segment = sentence.split(",")[-1].split()
    ing = lambda w: w.lower().endswith("ing") and w.lower() not in ING_EXCLUDE
    if len(segment) <= 1 or ing(segment[0]) or ing(segment[-1]):
        return False    # lists: "reading, writing", "approval, review, publishing", "summarising tests, reading"
    first = re.sub(r"\W", "", sentence.split()[0]).lower()
    # "If the trunk auto-deploys, merging is the deployment": the -ing word starts the main clause.
    return not ("," not in sentence and first in INTRO_WORDS)


def echo_fragments(text: str) -> list[Hit]:
    """Sentences of four words or fewer that repeat a content word of the sentence before.

    An overcorrection signal ("The cache is slow. Slow, always."): rhythm without information.
    Reported only by fidelity.py, on rewrites, not by the plain scan."""
    def stems(s: str) -> set[str]:
        ws = [w for w in re.findall(r"[a-z][a-z'-]+", s.lower()) if w not in STOPWORDS and len(w) >= 3]
        return {re.sub(r"(?:ing|ed|es|s)$", "", w) if len(w) > 5 else w for w in ws}
    hits, sents = [], sentences(clean(text.replace("\r\n", "\n")))
    for (prev, _), (s, line) in zip(sents, sents[1:]):
        if len(s.split()) <= 4 and not s.endswith(("?", ":")) and stems(s) & stems(prev):
            hits.append(Hit("echo-fragment", 2, "Echo fragment (short sentence repeating the last one)", line, s))
    return hits


def spec_keywords(text: str, lines_from: str | None = None) -> list[tuple[str, int]]:
    """Uppercase BCP 14 keywords (RFC 2119, RFC 8174) and where they are.

    Case-sensitive: under RFC 8174 a lowercase "must" is ordinary English. A Markdown heading with no
    lowercase letter ("## OPTIONAL SETTINGS") is shouted, not a requirement. Table rows and list items
    are never exempt: "| R1 | SHALL |" is a requirement. lines_from is a same-length copy of text that
    still has its line breaks, for callers that folded them."""
    src = text if lines_from is None else lines_from
    out = []
    for m in SPEC_KEYWORD_RE.finditer(text):
        s, e = src.rfind("\n", 0, m.start()) + 1, src.find("\n", m.start())
        e = e if e >= 0 else len(src)
        line, below = src[s:e], src[e + 1:].split("\n", 1)[0]
        heading = re.match(r"[ \t]{0,3}#{1,6}(?:[ \t]|$)", line) or (
            line.strip() and re.fullmatch(r"[ \t]{0,3}(?:=+|-+)[ \t]*", below)
            and not re.match(r"[ \t]*(?:[-*+]|\d+[.)]|\||>)", line))
        if not heading or re.search(r"[a-z]", line):
            out.append((" ".join(m.group(0).split()), m.start()))
    return out


def list_items(cleaned: str) -> list[tuple[str, int, int, bool]]:
    """(kind, start, end, led_in) of each list item, wrapped continuation lines included.

    led_in: the list follows a lead-in line that ends with a colon ("To deploy:"), or the item sits
    under a parent item that does."""
    items: list[list] = []
    cur, pos, prev_blank, in_list, led_in, last = None, 0, True, False, False, ""
    for line in cleaned.split("\n"):
        start, pos = pos, pos + len(line) + 1
        m = re.match(r"[ \t]*(?:(\d+)[.)]|[-*+])[ \t]+(\[[ xX]\][ \t]+)?", line)
        # A wrapped prose line that happens to begin "3. " is not a list item.
        if m and (not m.group(1) or m.group(1) == "1" or prev_blank or cur):
            colon = re.sub(r"[*_\s]+$", "", last).endswith(":")
            if not in_list:
                led_in = colon
            in_list = True
            cur = ["task" if m.group(2) else "ordered" if m.group(1) else "bullet", start, start + len(line),
                   led_in or colon]
            items.append(cur)
        elif cur and line.strip() and not re.match(r"[ \t]*(?:#|\||>)", line):
            cur[2] = start + len(line)
        else:
            cur = None
            if line.strip() and not line[:1] in " \t":
                in_list = False     # an unindented paragraph ends the list
        prev_blank = not line.strip()
        if line.strip():
            last = line
    return [(k, s, e, led) for k, s, e, led in items]


def step_text(raw: str) -> str:
    """A step as countable text. A code span, URL, parenthetical, quoted string, or number with its
    unit becomes one word, X (ASD-STE100 rules 8.5-8.7); link text stays and its target goes."""
    s = re.sub(r"^[ \t]*(?:\d+[.)]|[-*+])[ \t]+(?:\[[ xX]\][ \t]+)?", "", raw)
    s = s.replace("\u2019", "'").replace("\u2018", "'")
    s = re.sub(r"`[^`\n]*`", "X", s)
    s = re.sub(r"!?\[([^\]\n]*)\]\([^)\n]*\)", r"\1", s)
    s = re.sub(r"(?:https?://|www\.)\S+", "X", s)
    while re.search(r"\([^()]*\)", s):
        s = re.sub(r"\([^()]*\)", "X", s)
    s = re.sub(r"\"[^\"\n]*\"|\u201c[^\u201d\n]*\u201d", "X", s)
    s = re.sub(rf"(?<![\w.])\d[\d.,]*\s?{STEP_UNIT}(?!\w)", "X", s)
    s = re.sub(r"\*\*|__|(?<!\w)[*_]|[*_](?!\w)", "", s)
    return " ".join(s.split())


def step_sentences(step: str) -> list[str]:
    """Sentences of a step; a colon that ends a lead-in ends a sentence (rule 8.4)."""
    step = re.sub(r"\b(?:e\.g|i\.e|etc|vs|cf)\.", "X", step, flags=re.I)
    return [p for p in re.split(r"(?<=[.!?:])\s+", step) if p.strip()]


def count_words(sentence: str) -> int:
    return sum(1 for t in sentence.split() if re.search(r"[A-Za-z0-9]", t))


def imperative(step: str) -> bool:
    """The step opens with a bare instruction verb: "Run the tests", not "Runs", "Run:" or "Test results are"."""
    ws = step.split()
    if not ws or ws[0].lower() not in STEP_VERBS:
        return False
    following = {re.sub(r"[^a-z']", "", w.lower()) for w in ws[1:3]}
    return not following & NOT_AFTER_VERB and not (len(ws) > 1 and ws[1][:1] in ":-\u2014\u2013")


def step_hits(src: str, cleaned: str) -> tuple[list[Hit], int]:
    """Hits for every step, and how many steps there were. Only steps are checked; prose never is."""
    hits, steps = [], 0
    for kind, start, end, led_in in list_items(cleaned):
        st = step_text(src[start:end])
        # Task items are always steps. A numbered item is one only when it gives an instruction, so a
        # numbered list of descriptions or history is not held to the step rules. A bullet must also
        # sit under a lead-in ending in ":", so changelog and PR bullets ("- Fix a crash when ...") are not steps.
        if kind == "bullet" and not led_in:
            continue
        if kind != "task" and not imperative(LEAD_CONDITION.sub("", st, count=1)):
            continue
        steps += 1
        line, shown = line_of(src, start), " ".join(src[start:end].split())
        shown = shown if len(shown) <= 140 else shown[:137] + "..."
        sents = step_sentences(st)
        longest = max((count_words(p) for p in sents), default=0)
        if longest > STEP_MAX_WORDS:
            hits.append(Hit("step-too-long", 2, f"Step sentence over {STEP_MAX_WORDS} words ({longest})", line, shown))
        # A semicolon that ends the item ("- record the file;") is list punctuation, not a joined sentence.
        if ";" in re.sub(r"&#?\w+;|;\s*(?:(?:and|or)\s*)?$", "", st):
            hits.append(Hit("step-semicolon", 3, "Semicolon in a step", line, shown))
        for m in re.finditer(r"(?:\band then|,\s*then|;)\s+([A-Za-z']+)", st, re.I):
            clause = re.split(r"(?<=[.!?:])\s+", st[:m.start()])[-1]
            in_condition = re.match(SUBORDINATORS, clause, re.I) and "," not in clause   # "If it fails, then rerun"
            if m.group(1).lower() in STEP_VERBS and not in_condition:
                hits.append(Hit("step-two-instructions", 3, "Two instructions in one step", line, shown))
                break
        first = sents[0] if sents else ""
        if imperative(first):
            for m in re.finditer(r"(\S+)\s+(?:if|unless|when)\b", first, re.I):
                if m.group(1).lower().strip(",") in COND_NOT_AFTER or COND_STOCK_TAIL.match(first[m.end(1):].strip()):
                    continue
                if re.search(r"\b(?:that|which|who|whose)\b", first[:m.end(1)], re.I):
                    break   # "Write tests that would fail if it broke": the condition is inside a relative clause
                hits.append(Hit("step-condition-last", 3, "Condition after the instruction (put it first)", line, shown))
                break
    return hits, steps


def scan(text: str, source: str, fiction: bool) -> Report:
    src = text.lstrip("\ufeff").replace("\r\n", "\n")
    cleaned = clean(src)
    norm = cleaned.replace("\u2019", "'").replace("\u2018", "'")
    rep = Report(source=source, words=len(re.findall(r"[A-Za-z][A-Za-z'-]*", cleaned)))
    spans: dict[str, list[tuple[int, int]]] = {}
    for rid, tier, desc, pattern, flags in RULES:
        target = cleaned if rid in ("curly-quote",) else norm
        for m in re.finditer(pattern, target, flags):
            if rid == "triad" and target[target.rfind("\n", 0, m.start()) + 1:].lstrip().startswith("|"):
                continue
            if rid == "participial-tail" and not is_participial_tail(target, m):
                continue
            if any(s <= m.start() < e or m.start() <= s < m.end()
                   for other in SUPPRESSED_BY.get(rid, ()) for s, e in spans.get(other, ())):
                continue
            spans.setdefault(rid, []).append(m.span())
            s = m.start() + len(m.group(0)) - len(m.group(0).lstrip(".!?\n\t "))
            rep.hits.append(Hit(rid, tier, desc, line_of(target, s), snippet(target, s, m.end())))
    for rid, vocab, label in (("ai-vocab", VOCAB_A, "AI vocabulary"),
                              ("ai-vocab-era", VOCAB_ERA, "AI vocabulary, 2023-24 era (historical signal)")):
        for m in re.finditer(words(*[re.escape(w) for w in vocab]), norm, re.I):
            rep.hits.append(Hit(rid, 3, f"{label}: {m.group(0).lower()}", line_of(norm, m.start()), snippet(norm, m.start(), m.end())))
    if fiction:
        for m in re.finditer(words(*FICTION_WORDS), norm, re.I):
            rep.hits.append(Hit("fiction-word", 3, f"Fiction slop word: {m.group(0).lower()}", line_of(norm, m.start()), snippet(norm, m.start(), m.end())))
        for m in re.finditer(words(*FICTION_PHRASES), norm, re.I):
            rep.hits.append(Hit("fiction-phrase", 2, f"Fiction slop phrase: {m.group(0).lower()}", line_of(norm, m.start()), snippet(norm, m.start(), m.end())))
    rep.stats = rhythm(cleaned)
    step_found, rep.stats["steps"] = step_hits(src, cleaned)
    rep.advice = sorted(step_found, key=lambda h: (h.line, h.tier))
    kws = spec_keywords(cleaned)
    rep.stats["spec_keywords"] = len(kws)
    rep.stats["spec_keywords_present"] = bool(kws)
    if rep.stats.get("dashes_per_1k", 0) <= DASH_PER_1K or len(spans.get("dash", ())) < 2:
        rep.hits = [h for h in rep.hits if h.rule != "dash"]
    else:
        desc = f"Em/en dash density {rep.stats['dashes_per_1k']}/1k (>{DASH_PER_1K:g}; the writer's own rate wins)"
        rep.hits = [Hit(h.rule, h.tier, desc, h.line, h.text) if h.rule == "dash" else h for h in rep.hits]
    sd = rep.stats.get("sentence_sd")
    if sd is not None and sd < UNIFORM_SD and rep.stats["sentences"] >= UNIFORM_MIN:
        rep.hits.append(Hit("uniform-rhythm", 3, "Uniform rhythm (sentence-length SD < 6)", 1,
                            f"sentence-length SD {sd} over {rep.stats['sentences']} sentences"))
    rep.hits.sort(key=lambda h: (h.line, h.tier))
    return rep


def summarize(rep: Report) -> dict:
    by_rule: dict[str, dict] = {}
    for h in rep.hits:
        key = h.rule
        desc = h.desc.split(":")[0] if key.startswith("ai-vocab") else h.desc
        d = by_rule.setdefault(key, {"tier": h.tier, "desc": desc, "count": 0})
        d["count"] += 1
    vocab = by_rule.get("ai-vocab")
    if vocab and rep.words and vocab["count"] / rep.words * 1000 >= 6:
        vocab["tier"] = 2  # a dense cluster is stronger evidence than scattered words; era words never promote
    weighted = sum(WEIGHTS[d["tier"]] * d["count"] for d in by_rule.values())
    density = weighted / rep.words * 1000 if rep.words else 0.0
    if density < 4:
        verdict = "clean"
    elif density < 10:
        verdict = "some tells: review flagged lines"
    elif density < 20:
        verdict = "sloppy: rewrite recommended"
    else:
        verdict = "heavy slop: rewrite"
    warnings = []
    cv = rep.stats.get("sentence_length_cv")
    if cv is not None and rep.stats.get("sentences", 0) >= 12 and cv < 0.35:
        warnings.append(f"flat rhythm: sentence-length CV {cv} (<0.35)")
    ratio = rep.stats.get("short_single_sentence_paragraph_ratio")
    if ratio is not None and rep.stats.get("paragraphs", 0) >= 6 and ratio > 0.4:
        warnings.append(f"fragmented: {int(ratio * 100)}% of paragraphs are one short sentence")
    return {"weighted": round(weighted, 1), "per_1k_words": round(density, 1), "verdict": verdict,
            "by_rule": dict(sorted(by_rule.items(), key=lambda kv: (kv[1]["tier"], -kv[1]["count"]))), "warnings": warnings}


def print_report(rep: Report, summ: dict, limit: int) -> None:
    print(f"== {rep.source}: {rep.words} words | weighted tells {summ['weighted']} | "
          f"{summ['per_1k_words']}/1k words | {summ['verdict']}")
    for w in summ["warnings"]:
        print(f"   ! {w}")
    if rep.stats:
        print("   rhythm: " + ", ".join(f"{k}={v}" for k, v in rep.stats.items() if k != "reference"))
        ref = rep.stats["reference"]
        print(f"   reference ({ref['label']}; report only): " + ", ".join(
            f"{k} human {v['human']} vs models {v['current_models']}" for k, v in ref.items() if k != "label"))
    if rep.hits:
        print("   counts: " + "; ".join(f"T{d['tier']} {k} x{d['count']}" for k, d in summ["by_rule"].items()))
        print_hits(rep.hits, limit, tiered=True)
    if rep.advice:
        counts = advice_counts(rep)
        print(f"   {ADVICE_LABEL}, not in the verdict: " + "; ".join(f"{k} x{n}" for k, n in counts.items()))
        print_hits(rep.advice, limit, tiered=False)


def advice_counts(rep: Report) -> dict:
    counts: dict[str, int] = {}
    for h in rep.advice:
        counts[h.rule] = counts.get(h.rule, 0) + 1
    return counts


def print_hits(hits: list[Hit], limit: int, tiered: bool) -> None:
    ordered = sorted(hits, key=lambda h: h.tier) if tiered else hits
    for shown, h in enumerate(ordered):
        if shown >= limit:
            print(f"   ... {len(hits) - shown} more (use --limit)")
            return
        print(f"   {f'T{h.tier} ' if tiered else ''}L{h.line:<4} {h.desc}: {h.text}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Scan prose for AI-writing tells.")
    ap.add_argument("files", nargs="*", help="files to scan (default: stdin)")
    ap.add_argument("--json", action="store_true", help="emit JSON")
    ap.add_argument("--fiction", action="store_true", help="include fiction slop words/phrases")
    ap.add_argument("--limit", type=int, default=60, help="max hits to print per file")
    ap.add_argument("--max", type=float, default=None, help="exit 1 if any file exceeds this weighted density per 1k words")
    ap.add_argument("--before", metavar="FILE", help="earlier draft: also run the fidelity check (fidelity.py) "
                    "against each scanned file; exit 2 if it finds errors")
    args = ap.parse_args()

    inputs: list[tuple[str, str]] = []
    if args.files:
        for f in args.files:
            with open(f, encoding="utf-8", errors="replace") as fh:
                inputs.append((f, fh.read()))
    else:
        if hasattr(sys.stdin, "reconfigure"):
            sys.stdin.reconfigure(encoding="utf-8", errors="replace")
        inputs.append(("<stdin>", sys.stdin.read()))
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    failed = False
    fidelity_errors = False
    before_text = None
    if args.before:
        import fidelity  # lives beside this script
        with open(args.before, encoding="utf-8", errors="replace") as fh:
            before_text = fh.read()
    results = []
    for name, text in inputs:
        rep = scan(text, name, args.fiction)
        summ = summarize(rep)
        if args.max is not None and summ["per_1k_words"] > args.max:
            failed = True
        fid = fidelity.compare(before_text, text) if before_text is not None else None
        if fid and fid["summary"]["errors"]:
            fidelity_errors = True
        if args.json:
            results.append({"source": name, "words": rep.words, **summ, "stats": rep.stats,
                            "hits": [h.__dict__ for h in rep.hits],
                            "instruction_checks": {"label": ADVICE_LABEL, "counts": advice_counts(rep),
                                                   "hits": [h.__dict__ for h in rep.advice]},
                            **({"fidelity": fid} if fid else {})})
        else:
            print_report(rep, summ, args.limit)
            if fid:
                print(fidelity.render(fid, args.before, name))
    if args.json:
        print(json.dumps(results if len(results) > 1 else results[0], indent=2, ensure_ascii=False))
    return 2 if fidelity_errors else 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
