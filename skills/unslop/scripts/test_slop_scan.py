#!/usr/bin/env python3
"""Tests for slop_scan.py. Run: python skills/unslop/scripts/test_slop_scan.py

Each new rule has a positive example and a near miss that must not fire.
"""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

import slop_scan  # noqa: E402


def rules(text):
    rep = slop_scan.scan(text, "t", False)
    return {h.rule for h in rep.hits + rep.advice}


L = "Steps:\n\n"    # a lead-in, so the bullets after it can be steps


# rule id: (fires on, must not fire on)
CASES = {
    "corrective-frame": [("It is less like a library and more like a framework.", "It uses less memory and more disk."),
                         ("A lease should not be confused with a lock.", "A lease should not be configured with a lock.")],
    "importance-flag": [("This distinction matters for billing.", "What matters is the total."),
                        ("The order matters because writes race.", "The matter was closed in March."),
                        ("Backups are absolutely essential here.", "Backups are essential here.")],
    "contrast-frame": [("The value is computed rather than being stored.", "We chose a queue rather than a cron job."),
                       ("This is not simply a bug.", "This is not a bug.")],
    "tradeoff-dodge": [("It scales without sacrificing latency.", "It starts without a key.")],
    "participial-tail": [("The cache was rebuilt overnight, making every request faster.",
                          "The job ran, including the cleanup step at the end."),
                         ("The service restarted, leaving the queue intact for now.",
                          "Use these flags for reading, writing and deleting files."),
                         ("The team shipped the fix, reducing errors across the fleet.", "He paused, thinking."),
                         ("The proxy refused it, logging the size of the payload.",
                          "If the trunk auto-deploys, merging is the deployment."),
                         ("Retries stopped at ten, hiding the outage from the dashboard.",
                          "A timestamp cannot authorize dispatch, reclaiming work, or retirement."),
                         ("The index was rebuilt, doubling its size on disk.",
                          "Cheap work suits it: summarising tests, reading logs, mechanical edits."),
                         ("The backup ran late, delaying the morning report again.",
                          "The approval, review, publishing and admission gates remain unchanged.")],
    "wh-heading": [("# Why Caching Matters\n\nText.", "# How to install\n\nText."),
                   ("## What We Found\n\nText.", "Why does it fail? Nobody knows.")],
    "announce-list": [("Here are three things to know.", "There are three files in the folder.")],
    "ai-vocab-era": [("We delve into the logs.", "We dig into the logs.")],
    # Steps: the near miss is either not a step or a step that keeps the rule. A bullet is a step only
    # under a lead-in ending in ":", so bullet cases carry one (L).
    "step-too-long": [("1. Open the settings page and change the retry limit to five before you save the form and wait "
                       "for the banner to appear.\n",
                       # Exactly 20 words when the code span, parenthetical, quote and "30 seconds" count as one each.
                       "1. Run `npm run build --workspace site` (it takes about a minute on a laptop) and wait 30 "
                       "seconds before you read the \"build finished with no errors\" line in the output of the "
                       "terminal window again.\n"),
                      (L + "- Open the settings page and change the retry limit to five before you save the form and "
                       "wait for the banner to appear.\n",
                       "1. Check these files before you start the deploy, in this order: the config file, the lock "
                       "file, the env file and the build log.\n"),
                      ("1. Open the settings page and change the retry limit to five before you save the form and wait "
                       "for the banner to appear.\n",
                       "Open the settings page and change the retry limit to five before you save the form and wait "
                       "for the banner to appear.\n")],
    "step-semicolon": [(L + "- Stop the server; it holds the lock.\n", L + "- Stop the server with `kill -s TERM; wait`.\n"),
                       ("- [ ] notes drafted; reviewed\n", "The server stopped; the lock was released.\n"),
                       ("1. If the queue is empty, restart the worker; it holds the lock.\n",
                        "1. The result is stored; nobody reads it.\n"),
                       ("1. If the build fails, then rerun it; it is safe.\n",
                        L + "- Test results are stored; nobody reads them.\n"),
                       ("Steps:\n\n1. Drain it.\n2. Stop it; wait.\n", "The limit is\n3. Stop it; then wait.\n"),
                       (L + "- Stop the server; it holds the lock.\n",
                        "Before a merge:\n\n- record the file;\n- run the tests; and\n- ask for review.\n"),
                       (L + "- Stop the server; it holds the lock.\n", "## Changes\n\n- Stop the server; it holds the lock.\n"),
                       ("**To stop it:**\n\n- Drain the queue.\n- Stop the server; it holds the lock.\n",
                        "To stop it, drain the queue.\n\n- Stop the server; it holds the lock.\n"),
                       (L + "- Run it.\n- Stop the server; it holds the lock.\n",
                        L + "- Run it.\n\nThat is all.\n\n- Stop the server; it holds the lock.\n"),
                       ("Notes\n\n1. Stop the worker:\n   - Drain the queue; then wait.\n",
                        "Notes\n\n1. Stop the worker.\n   - Drain the queue; then wait.\n"),
                       (L + "- Test the parser; nobody checked.\n", L + "- Test coverage went up; nobody checked.\n")],
    "step-two-instructions": [("1. Stop the server and then delete the cache.\n", "1. If the build fails, then rerun it.\n"),
                              (L + "- Run the tests, then push the branch.\n", L + "- Run the tests, then the linter.\n")],
    "step-condition-last": [("1. Restart the worker if the queue is empty.\n", "1. If the queue is empty, restart the worker.\n"),
                            (L + "- Stop the server when the queue drains.\n", L + "- Check if the port is open.\n"),
                            (L + "- Do not push unless the build is green.\n", L + "- Restart the worker if needed.\n"),
                            ("1. Restart the worker if the queue is empty.\n", "The worker restarts if the queue is empty.\n"),
                            ("2. Restart the worker if the queue is empty.\n", "1. The worker restarts if the queue is empty.\n"),
                            ("- [ ] Restart the worker if the queue is empty.\n",
                             "- [ ] The worker restarts if the queue is empty.\n"),
                            (L + "- Write the tests if the behavior changed.\n",
                             L + "- Write tests that would fail if the behavior broke.\n"),
                            # A changelog: bullets without a lead-in are not steps.
                            (L + "- Fix a crash when the config file is empty.\n",
                             "## 2.4.0\n\n- Fix a crash when the config file is empty.\n")],
}


class NewRules(unittest.TestCase):
    def test_positive_and_near_miss(self):
        for rid, pairs in CASES.items():
            for pos, neg in pairs:
                with self.subTest(rule=rid, text=pos):
                    self.assertIn(rid, rules(pos))
                with self.subTest(rule=rid, near_miss=neg):
                    self.assertNotIn(rid, rules(neg))

    def test_stronger_rule_suppresses_weaker_on_same_words(self):
        got = rules("It is not just a tool but a platform.")
        self.assertIn("not-x-but-y", got)
        self.assertNotIn("contrast-frame", got)
        got = rules("The update shipped, highlighting the team's focus on speed.")
        self.assertIn("ing-rider", got)
        self.assertNotIn("participial-tail", got)

    def test_era_words_do_not_promote_to_tier_2(self):
        rep = slop_scan.scan("We delve into a tapestry of pivotal, intricate testament.", "t", False)
        summ = slop_scan.summarize(rep)
        self.assertEqual(summ["by_rule"]["ai-vocab-era"]["tier"], 3)
        self.assertNotIn("ai-vocab", summ["by_rule"])

    def test_dash_flags_density_not_every_dash(self):
        filler = " ".join(["The service reads the queue and writes the result to disk."] * 60)
        self.assertNotIn("dash", rules(filler + " One aside \u2014 here."))
        dense = "The cache \u2014 the new one \u2014 is fast. The queue \u2014 the old one \u2014 is slow. " * 3
        self.assertIn("dash", rules(dense))

    def test_uniform_rhythm(self):
        flat = "The service reads the queue every single minute. " * 16
        self.assertIn("uniform-rhythm", rules(flat))
        varied = " ".join("The service reads the queue." if i % 2 else
                          "When the queue is empty the service sleeps for a while, then wakes, checks the "
                          "lease, renews it if another worker has not taken it, and reads again." for i in range(16))
        self.assertNotIn("uniform-rhythm", rules(varied))

    def test_echo_fragment_is_a_function_not_a_scan_rule(self):
        text = "The cache is slow on cold starts. Slow, always. The queue is fine."
        self.assertEqual([h.rule for h in slop_scan.echo_fragments(text)], ["echo-fragment"])
        self.assertNotIn("echo-fragment", rules(text))
        self.assertEqual(slop_scan.echo_fragments("The cache is slow on cold starts. Restart it."), [])


class Stats(unittest.TestCase):
    def test_new_stats_and_reference(self):
        text = ("The cache (the new one) isn't slow. Why would it be? It reads from memory and it does not "
                "touch the disk at all during a normal request. It's fast. The queue is separate. "
                "It runs on another host and nobody has measured it this year.")
        st = slop_scan.scan(text, "t", False).stats
        for key in ("mean_word_letters", "sentence_sd", "sentence_skew", "longest_sentence_words",
                    "parens_per_1k", "contractions_per_1k", "questions_per_1k", "dashes_per_1k"):
            self.assertIn(key, st)
        self.assertGreater(st["parens_per_1k"], 0)
        self.assertGreater(st["contractions_per_1k"], 0)
        self.assertGreater(st["questions_per_1k"], 0)
        self.assertEqual(st["reference"]["sentence_sd"]["human"], 17.0)
        self.assertIn("Graphite 2026", st["reference"]["label"])

    def test_passive_voice_is_not_a_tell(self):
        self.assertEqual(rules("The report was written in March. The file was deleted by the job."), set())

    def test_long_sentences_and_semicolons_are_stats_only(self):
        long = ("The worker reads every message from the queue and writes each result to the shared disk before it "
                "checks the lease and sleeps for a short while")
        text = f"{long}; then it wakes. The queue is short. It runs on one host. Nobody watches it. It is fine.\n"
        rep = slop_scan.scan(text, "t", False)
        self.assertEqual(rep.stats["sentences_over_25_words"], 1)
        self.assertEqual(rep.stats["sentences_over_25_share"], 0.2)
        self.assertGreater(rep.stats["longest_sentence_words"], 25)
        self.assertGreater(rep.stats["semicolons_per_1k"], 0)
        self.assertEqual({h.rule for h in rep.hits}, set())
        self.assertEqual(slop_scan.scan("The queue is short.\n", "t", False).stats["sentences_over_25_words"], 0)

    def test_spec_keywords_counted_case_sensitively(self):
        st = slop_scan.scan("Clients MUST NOT retry. Servers SHOULD log it and MAY drop it.\n", "t", False).stats
        self.assertEqual((st["spec_keywords"], st["spec_keywords_present"]), (3, True))
        for text in ("Clients must not retry and may drop it.\n", "Set `MUST` in the file.\n",
                     "## OPTIONAL SETTINGS\n\nSet it.\n", "OPTIONAL SETTINGS\n=================\n\nSet it.\n",
                     "OPTIONAL\n---\n\nSet it.\n"):
            with self.subTest(text=text):
                st = slop_scan.scan(text, "t", False).stats
                self.assertEqual((st["spec_keywords"], st["spec_keywords_present"]), (0, False))

    def test_requirement_tables_and_lists_are_not_headings(self):
        for text in ("| ID | Level |\n|---|---|\n| R1 | SHALL |\n", "- R1: MUST\n", "1. R1: SHOULD NOT\n", "- R1: MUST\n---\n"):
            with self.subTest(text=text):
                self.assertEqual(slop_scan.scan(text, "t", False).stats["spec_keywords"], 1)

    def test_lowercase_modals_are_never_flagged(self):
        self.assertEqual(rules("1. You should restart it. It may fail and could hang.\n"), set())

    def test_step_count(self):
        text = ("1. Drain it.\n2. Stop it.\n3. If it hangs, kill it.\n4. The job then exits.\n\nThen:\n\n"
                "- Run the tests.\n- Runs nightly.\n- Test results are kept.\n- [x] notes drafted\n\n"
                "The limit is\n3. Then it stops.\n")
        self.assertEqual(slop_scan.scan(text, "t", False).stats["steps"], 5)

    def test_numbered_descriptions_are_not_steps(self):
        history = ("1. The first fix moved the lock into the database, because the file lock was lost on every "
                   "restart; it held for a week.\n")
        self.assertEqual(rules(history), set())
        self.assertEqual(slop_scan.scan(history, "t", False).stats["steps"], 0)
        self.assertEqual(slop_scan.scan("- [ ] notes drafted; reviewed\n", "t", False).advice[0].tier, 3)

    def test_step_checks_never_change_the_verdict(self):
        changelog = ("## 2.4.0\n\n- Fix a crash when the config file is empty.\n- Add a retry flag to the upload "
                     "command.\n- Test coverage went up for the parser module.\n- Fix a leak when the socket closes.\n")
        rep = slop_scan.scan(changelog, "t", False)
        self.assertEqual((rep.stats["steps"], rep.advice), (0, []))
        self.assertEqual(slop_scan.summarize(rep)["verdict"], "clean")
        steps = (L + "- Restart the worker if the queue is empty; it holds the lock and then wait.\n"
                 "- Stop the server and then delete the cache when the disk fills up again.\n")
        rep = slop_scan.scan(steps, "t", False)
        self.assertGreaterEqual(len(rep.advice), 4)
        self.assertEqual([h for h in rep.hits if h.rule.startswith("step-")], [])
        self.assertEqual(slop_scan.summarize(rep)["weighted"], 0)


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-B", os.path.join(HERE, "slop_scan.py"), *args],
                              capture_output=True, text=True, encoding="utf-8")

    def test_instruction_checks_have_their_own_section(self):
        text = L + "- Restart the worker if the queue is empty.\n"
        run = lambda *a: subprocess.run([sys.executable, "-B", os.path.join(HERE, "slop_scan.py"), *a], input=text,
                                        capture_output=True, text=True, encoding="utf-8")
        out = json.loads(run("--json").stdout)
        self.assertEqual(out["hits"], [])
        self.assertEqual(out["weighted"], 0)
        checks = out["instruction_checks"]
        self.assertEqual(checks["label"], "instruction checks (advice, not AI tells)")
        self.assertEqual(checks["counts"], {"step-condition-last": 1})
        self.assertEqual(checks["hits"][0]["line"], 3)
        p = run()
        self.assertIn("instruction checks (advice, not AI tells)", p.stdout)
        self.assertIn("step-condition-last x1", p.stdout)
        self.assertIn("| clean", p.stdout)

    def test_before_runs_fidelity(self):
        before = os.path.join(HERE, "fixtures", "before.md")
        faithful = os.path.join(HERE, "fixtures", "faithful.md")
        p = self.run_cli("--before", before, faithful, "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        for key in ("source", "words", "weighted", "per_1k_words", "verdict", "by_rule", "warnings", "stats", "hits"):
            self.assertIn(key, out)
        self.assertEqual(out["fidelity"]["summary"]["errors"], 0)
        p = self.run_cli("--before", faithful, before)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("fidelity", p.stdout)

    def test_before_exits_2_on_fidelity_error(self):
        before = os.path.join(HERE, "fixtures", "before.md")
        p = self.run_cli("--before", before, os.path.join(HERE, "fixtures", "before.md"))
        self.assertEqual(p.returncode, 0)
        p = subprocess.run([sys.executable, "-B", os.path.join(HERE, "slop_scan.py"), "--before", before],
                           input="# Upload retries\n\nUploads are retried 9 times.\n", capture_output=True,
                           text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
