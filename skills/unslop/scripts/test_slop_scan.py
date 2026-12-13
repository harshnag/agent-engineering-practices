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
    return {h.rule for h in slop_scan.scan(text, "t", False).hits}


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


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-B", os.path.join(HERE, "slop_scan.py"), *args],
                              capture_output=True, text=True, encoding="utf-8")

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
