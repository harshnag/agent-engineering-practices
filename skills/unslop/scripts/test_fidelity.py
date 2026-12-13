#!/usr/bin/env python3
"""Tests for fidelity.py. Run: python skills/unslop/scripts/test_fidelity.py

The fixture is a fictional technical paragraph (fixtures/before.md) and a faithful rewrite
(fixtures/faithful.md). Each mutation below changes one fact in the faithful rewrite; the test
asserts the checker reports it in the right class at the right severity.
"""
import glob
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


class ReviewRegressions(unittest.TestCase):
    """Cases from the first independent review; each failed before the fix."""

    def errors(self, before, after):
        return fidelity.compare(before, after)["summary"]["errors"]

    def test_every_markdown_file_matches_itself(self):
        root = os.environ.get("UNSLOP_REPO_ROOT") or HERE    # set it when running a copy outside the repo
        while not os.path.exists(os.path.join(root, ".git")):
            parent = os.path.dirname(root)
            self.assertNotEqual(parent, root, "repository root not found; set UNSLOP_REPO_ROOT")
            root = parent
        files = glob.glob(os.path.join(root, "**", "*.md"), recursive=True)
        self.assertGreater(len(files), 10)
        for path in files:
            with io.open(path, encoding="utf-8") as fh:
                text = fh.read()
            s = fidelity.compare(text, text)["summary"]
            self.assertEqual((s["errors"], s["warnings"]), (0, 0), path)

    def test_negation_flip_without_content_words(self):
        res = fidelity.compare("Run the job. It has not.\n", "Run the job. It has.\n")
        self.assertEqual(findings(res, "negation", "changed")[0]["severity"], "error")

    def test_table_separators_and_rules_are_not_sentences(self):
        doc = fidelity.Doc("| a | b |\n|---|:--:|\n| 1 | 2 |\n\n***\n")
        self.assertEqual([s["text"] for s in doc.sents], ["a | b |", "1 | 2 |"])

    def test_rewrapped_quote_is_kept_and_changed_quote_is_not(self):
        before = 'He said "the cache is\nwarm" twice.\n'
        self.assertEqual(fidelity.compare(before, 'He said "the cache is warm" twice.\n')["classes"]["quotes"]["dropped"], [])
        self.assertTrue(findings(fidelity.compare(before, 'He said "the cache is\ncold" twice.\n'), "quotes", "dropped"))

    def test_number_at_start_of_wrapped_line_is_a_number(self):
        self.assertGreater(self.errors("The limit is\n3. Then it stops.\n", "The limit is\n4. Then it stops.\n"), 0)
        self.assertEqual(self.errors("Steps:\n\n1. Stop it.\n2. Start it.\n", "Steps:\n\n1. Stop it.\n2. Start it.\n"), 0)

    def test_inserted_list_item_does_not_shift_numbers(self):
        res = fidelity.compare("Steps:\n\n1. Stop it.\n2. Start it.\n", "Steps:\n\n1. Drain it.\n2. Stop it.\n3. Start it.\n")
        self.assertNotIn("numbers", {c for c, e in res["classes"].items() if any(e[k] for k in fidelity.KINDS)})

    def test_moved_sentence_without_content_words_is_kept(self):
        s = fidelity.compare("It has not. Run the job now.\n", "Run the job now. It has not.\n")["summary"]
        self.assertEqual((s["errors"], s["warnings"]), (0, 0))

    def test_letter_digit_tokens_are_identifiers(self):
        for before, after, item in (("Use the v2 API.", "Use the v3 API.", "v2"), ("Watch p99 latency.", "Watch p95 latency.", "p99")):
            got = findings(fidelity.compare(before, after), "identifiers", "dropped")
            self.assertEqual([(f["item"], f["severity"]) for f in got], [(item, "error")])

    def test_sign_is_part_of_the_number(self):
        self.assertGreater(self.errors("Set the offset to -5.\n", "Set the offset to 5.\n"), 0)

    def test_swap_inside_a_sentence(self):
        res = fidelity.compare("Keep 3 replicas and 5 backups.\n", "Keep 5 replicas and 3 backups.\n")
        got = findings(res, "numbers", "changed")
        self.assertEqual(got[0]["severity"], "error")
        self.assertIn("3 replica", got[0]["item"])
        self.assertIn("5 replica", got[0]["item"])

    def test_swap_across_sentences_hidden_from_the_document_bag(self):
        res = fidelity.compare("Start 3 workers. Keep 5 replicas.\n", "Start 5 workers. Keep 3 replicas.\n")
        self.assertEqual(len(findings(res, "numbers", "changed")), 2)

    def test_added_claim_and_added_condition_are_errors(self):
        res = fidelity.compare("Restart the job.\n", "Restart the job. It also clears the cache.\n")
        self.assertEqual(findings(res, "claims", "added")[0]["severity"], "error")
        res = fidelity.compare("The job restarts.\n", "The job restarts if the disk is full.\n")
        self.assertEqual(findings(res, "connectives", "added")[0]["severity"], "error")
        res = fidelity.compare(BEFORE, FAITHFUL)       # "so" rewritten as "because" stays a warning
        self.assertEqual([f["severity"] for f in findings(res, "connectives", "added")], ["warn"])


class Modals(unittest.TestCase):
    """Uppercase BCP 14 keywords must survive exactly; lowercase modals must keep their meaning."""

    # (before, after, class, severity of the finding that must appear)
    CHANGES = [
        ("Clients MAY retry the upload.\n", "Clients can retry the upload.\n", "spec_keywords"),
        ("Clients SHOULD retry the upload.\n", "Clients should retry the upload.\n", "spec_keywords"),
        ("Clients SHALL retry the upload.\n", "Clients MUST retry the upload.\n", "spec_keywords"),
        ("Clients MUST NOT retry the upload.\n", "Clients MUST retry the upload.\n", "spec_keywords"),
        ("Clients MUST retry. Servers MAY log it.\n", "Clients MAY retry. Servers MUST log it.\n", "spec_keywords"),
        ("The job may fail on a cold start.\n", "The job can fail on a cold start.\n", "modals"),
        ("The job might fail on a cold start.\n", "The job can fail on a cold start.\n", "modals"),
        ("The job could fail on a cold start.\n", "The job will fail on a cold start.\n", "modals"),
        ("You may restart the worker.\n", "You must restart the worker.\n", "modals"),
        ("You should restart the worker.\n", "You must restart the worker.\n", "modals"),
        ("You must restart the worker.\n", "You should restart the worker.\n", "modals"),
        ("You should restart the worker.\n", "Restart the worker.\n", "modals"),
        ("You may not restart the worker.\n", "You cannot restart the worker.\n", "modals"),
        ("You might not get a reply.\n", "You can't get a reply.\n", "modals"),
        ("| ID | Level |\n|---|---|\n| R1 | SHALL |\n", "| ID | Level |\n|---|---|\n| R1 | MUST |\n", "spec_keywords"),
        ("- R1: SHOULD\n", "- R1: should\n", "spec_keywords"),
    ]
    SAME = [
        ("Clients MUST retry. Servers MAY log it.\n", "Servers MAY log it. Clients MUST retry.\n"),
        ("You should restart the worker.\n", "You ought to restart the worker.\n"),
        ("The job can fail on a cold start.\n", "The job can fail during a cold start.\n"),
        ("## OPTIONAL SETTINGS\n\nSet it.\n", "## Optional settings\n\nSet it.\n"),
        ("Clients must retry the upload.\n", "Clients must retry each upload.\n"),
        ("You cannot restart the worker.\n", "You can't restart the worker.\n"),
        ("If the build should fail, read the log.\n", "If the build fails, read the log.\n"),
        ("You should restart the worker.\n", "We recommend that you restart the worker.\n"),
        ("You should restart the worker.\n", "Engineers are advised to restart the worker.\n"),
    ]

    def test_each_change_is_an_error(self):
        for before, after, cls in self.CHANGES:
            with self.subTest(before=before, after=after):
                res = fidelity.compare(before, after)
                got = [f for k in fidelity.KINDS for f in findings(res, cls, k)]
                self.assertIn("error", {f["severity"] for f in got}, fidelity.render(res))

    def test_keeping_the_modal_is_clean(self):
        for before, after in self.SAME:
            with self.subTest(before=before, after=after):
                res = fidelity.compare(before, after)
                bad = [f for c in ("modals", "spec_keywords") for k in fidelity.KINDS for f in findings(res, c, k)
                       if f["severity"] == "error"]
                self.assertEqual(bad, [], fidelity.render(res))
                self.assertEqual(res["summary"]["errors"], 0, fidelity.render(res))

    def test_inverted_conditional_should_is_not_a_recommendation(self):
        res = fidelity.compare("Should the build fail, read the log.\n", "If the build fails, read the log.\n")
        self.assertEqual([f for k in fidelity.KINDS for f in findings(res, "modals", k) if f["severity"] == "error"], [])
        res = fidelity.compare("Should we restart the worker?\n", "Do we restart the worker?\n")
        self.assertTrue(findings(res, "modals", "changed"))

    def test_keyword_in_code_is_not_a_keyword(self):
        res = fidelity.compare("Set `MUST` in the config file.\n", "Set `SHOULD` in the config file.\n")
        self.assertNotIn("spec_keywords", res["classes"])
        self.assertTrue(findings(res, "identifiers", "dropped"))

    def test_whole_text_names_the_lost_keyword(self):
        res = fidelity.compare("Clients MAY retry the upload.\n", "Clients can retry the upload.\n")
        self.assertEqual([f["item"] for f in findings(res, "spec_keywords", "dropped")], ["MAY (1 -> 0)"])
        res = fidelity.compare("Clients SHALL retry the upload.\n", "Clients MUST retry the upload.\n")
        self.assertEqual([f["item"] for f in findings(res, "spec_keywords", "added")], ["MUST (0 -> 1)"])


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
