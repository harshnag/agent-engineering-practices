#!/usr/bin/env python3
"""Tests for fidelity.py. Run: python skills/unslop/scripts/test_fidelity.py

The fixture is a fictional technical paragraph (fixtures/before.md) and a faithful rewrite
(fixtures/faithful.md). Each mutation below changes one fact in the faithful rewrite; the test
asserts the checker reports it in the right class at the right severity.
"""
import io
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

import fidelity  # noqa: E402


def read(name):
    with io.open(os.path.join(HERE, "fixtures", name), encoding="utf-8") as fh:
        return fh.read()


BEFORE, FAITHFUL = read("before.md"), read("faithful.md")

# (name, old text in the faithful rewrite, replacement, class, kind, severity)
MUTATIONS = [
    ("number", "up to 5 times", "up to 6 times", "numbers", "added", "error"),
    ("negation", "The proxy probably rejects uploads", "The proxy probably does not reject uploads",
     "negation", "changed", "error"),
    ("modal", "must not exceed", "may not exceed", "modals", "changed", "error"),
    ("quote", 'logs "payload too large" when', "logs an error when", "quotes", "dropped", "error"),
    ("invented-percent", "lowered the default batch size from 1000 records to 500.",
     "lowered the default batch size from 1000 records to 500, cutting failures by 40%.", "numbers", "added", "error"),
    ("hedge", "The proxy probably rejects", "The proxy rejects", "hedges", "dropped", "warn"),
    ("url", "; see https://docs.example.com/ingest/retries for the full reference", "", "identifiers", "dropped", "error"),
    ("date", "2026-03-14", "2026-03-15", "dates", "dropped", "error"),
]


def mutate(old, new, text=FAITHFUL):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def findings(res, cls, kind):
    return res["classes"].get(cls, {}).get(kind, [])


class FaithfulRewrite(unittest.TestCase):
    def test_no_errors(self):
        res = fidelity.compare(BEFORE, FAITHFUL)
        self.assertEqual(res["summary"]["errors"], 0, fidelity.render(res))

    def test_reordering_is_not_an_alert(self):
        paras = FAITHFUL.strip().split("\n\n")
        res = fidelity.compare(BEFORE, "\n\n".join([paras[0], paras[2], paras[1]]) + "\n")
        self.assertEqual(res["summary"]["errors"], 0, fidelity.render(res))

    def test_split_sentence_keeps_its_negation(self):
        # The second half shares too few words with the whole for Jaccard alone; the split link must hold.
        before = ("The nightly job compacts the event log, rebuilds the search index, refreshes the cached "
                  "reports and does not touch the billing tables.\n")
        after = ("The nightly job compacts the event log, rebuilds the search index and refreshes the cached "
                 "reports. It does not touch the billing tables.\n")
        res = fidelity.compare(before, after)
        self.assertEqual(res["summary"]["errors"], 0, fidelity.render(res))
        self.assertEqual(findings(res, "claims", "added"), [])


class Mutations(unittest.TestCase):
    def test_each_mutation_is_caught_at_its_severity(self):
        for name, old, new, cls, kind, sev in MUTATIONS:
            with self.subTest(mutation=name):
                res = fidelity.compare(BEFORE, mutate(old, new))
                got = findings(res, cls, kind)
                self.assertTrue(got, f"{name}: no {cls}/{kind}\n" + fidelity.render(res))
                self.assertIn(sev, {f["severity"] for f in got})
                if sev == "error":
                    self.assertGreater(res["summary"]["errors"], 0)

    def test_changed_pair_quotes_both_sentences_with_lines(self):
        res = fidelity.compare(BEFORE, mutate("must not exceed", "may not exceed"))
        f = findings(res, "modals", "changed")[0]
        self.assertIn("must not exceed", f["before"][0]["text"])
        self.assertIn("may not exceed", f["after"][0]["text"])
        self.assertEqual(f["before"][0]["line"], 3)

    def test_dropped_url_is_reported_whole(self):
        res = fidelity.compare(BEFORE, mutate("; see https://docs.example.com/ingest/retries for the full reference", ""))
        items = [f["item"] for f in findings(res, "identifiers", "dropped")]
        self.assertEqual(items, ["https://docs.example.com/ingest/retries"])


class Normalisation(unittest.TestCase):
    def kept(self, before, after, cls="numbers"):
        res = fidelity.compare(before, after)
        return findings(res, cls, "dropped") + findings(res, cls, "added") + findings(res, cls, "changed")

    def test_equivalent_number_spellings_match(self):
        self.assertEqual(self.kept("It holds 1,000 rows.\n", "It holds 1000 rows.\n"), [])
        self.assertEqual(self.kept("It holds 1k rows.\n", "It holds 1000 rows.\n"), [])
        self.assertEqual(self.kept("It took three days.\n", "It took 3 days.\n"), [])
        self.assertEqual(self.kept("Load rose 12 percent.\n", "Load rose 12%.\n"), [])
        self.assertEqual(self.kept("Wait 30 seconds.\n", "Wait a 30-second interval.\n"), [])

    def test_unit_change_is_reported(self):
        self.assertTrue(self.kept("Wait 30 seconds.\n", "Wait 30 minutes.\n"))

    def test_month_name_date_matches_iso(self):
        self.assertEqual(self.kept("Shipped on 14 March 2026.\n", "Shipped on March 14, 2026.\n", "dates"), [])

    def test_sentence_initial_multiword_name_is_an_entity(self):
        res = fidelity.compare("Brightwater Labs ran the test.\n", "Kestrel Research ran the test.\n")
        self.assertTrue(findings(res, "entities", "added"))
        self.assertEqual(findings(res, "entities", "added")[0]["severity"], "error")


class Options(unittest.TestCase):
    def test_allow_added_suppresses_user_supplied_fact(self):
        after = mutate("lowered the default batch size from 1000 records to 500.",
                       "lowered the default batch size from 1000 records to 500, cutting failures by 40%.")
        res = fidelity.compare(BEFORE, after, allowed="Failures fell by 40% after the change.\n")
        self.assertEqual(findings(res, "numbers", "added"), [])

    def test_source_mode_turns_drops_into_warnings_but_not_additions(self):
        draft = "The ingest service retries failed uploads up to 5 times, cutting failures by 40%.\n"
        res = fidelity.compare(BEFORE, draft, source_mode=True)
        self.assertTrue(all(f["severity"] == "warn" for f in findings(res, "numbers", "dropped")))
        self.assertEqual(findings(res, "numbers", "added")[0]["severity"], "error")

    def test_length_flags(self):
        cut = "# Upload retries\n\nFailed uploads are retried up to 5 times.\n"
        self.assertTrue(findings(fidelity.compare(BEFORE, cut), "length", "changed"))
        self.assertFalse(findings(fidelity.compare(BEFORE, FAITHFUL), "length", "changed"))

    def test_exit_codes(self):
        base = [os.path.join(HERE, "fixtures", "before.md"), os.path.join(HERE, "fixtures", "faithful.md")]
        devnull = open(os.devnull, "w")
        old, sys.stdout = sys.stdout, devnull
        try:
            self.assertEqual(fidelity.main(base), 0)
            self.assertEqual(fidelity.main(base + ["--strict"]), 1)      # the faithful rewrite has two warnings
            self.assertEqual(fidelity.main(base[::-1] + ["--json"]), 0)
        finally:
            sys.stdout = old
            devnull.close()


class OwnTells(unittest.TestCase):
    def test_tell_present_only_after_is_listed(self):
        before = "The cache is rebuilt nightly. Requests are faster afterwards.\n"
        after = "The cache is rebuilt nightly. This distinction matters because requests are faster afterwards.\n"
        rules = {r["rule"] for r in fidelity.compare(before, after)["own_tells"]}
        self.assertIn("importance-flag", rules)

    def test_echo_fragment_and_dash_substitution(self):
        before = ("The cache is rebuilt nightly \u2014 every night at two. Requests are faster afterwards "
                  "\u2014 about twice as fast.\n")
        after = "The cache is rebuilt nightly: every night at two. Requests are faster afterwards; twice as fast. Faster, always.\n"
        res = fidelity.compare(before, after)
        self.assertIn("echo-fragment", {r["rule"] for r in res["own_tells"]})
        self.assertTrue(any(f["item"].startswith("substitution") for f in findings(res, "own_tells", "changed")))


if __name__ == "__main__":
    unittest.main()
