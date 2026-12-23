---
name: using-model-output-in-code
description: Rules for code that calls a language model and parses, trusts or post-processes its reply. Use when writing a parser for model output, switching the model or prompt behind a pipeline, debugging parse or validation failures from model replies, choosing a fallback when a model is unavailable, checking whether a model is ready before work runs, or adding an automated rewrite or clean-up pass over generated text.
license: MIT
metadata:
  provenance: Extracted from a private production codebase, 2026
  author: harshnag
  version: "1.0"
---

# Using model output in code

A model's reply is an interface with no version number. Its format, its
availability and its habits change underneath code that was tested against one
model on one day.

> **A model swap is a behaviour change.** Treat it like a dependency upgrade,
> not like a configuration tweak.

## The failure this prevents

Suppose a new model wraps its JSON reply in a Markdown code fence. A strict
parser rejects the reply, but tests that feed it canned replies in the old
format still pass.

## Parse tolerantly, repair once, then fail loudly

1. Try a strict parse.
2. If it fails, extract the first balanced top-level object. Match braces with
   awareness of strings, so a brace inside a quoted value or after an escaped
   quote does not count. Not a regex, and not "first `{` to last `}`".
3. If that fails, make **one** repair call: send the reply back and ask for the
   same content as valid JSON only.
4. If that fails, fail loudly, with the raw reply preserved where it is safe to
   keep.

Tolerance applies to the envelope, never to the content. Schema validation runs
after parsing exactly as before. A reply that parses but violates the schema is
still a failure.

End every prompt with the exact output contract as its last line, for example
`Reply with one JSON object matching the schema above and nothing else.` The
last thing the model reads is then the thing the code depends on.

## Logs can hide the error you need

Redacted or structured logs can replace quoted spans with `...`. When the error
is about the shape of the output, the quoted span is the shape, and the
placeholder is where the answer was.

- Reproduce in a safe setting with non-sensitive input and capture the raw
  reply.
- Where raw text cannot be kept, compare hashes of the error codes across runs,
  so you can tell one failure repeated many times from many different ones.

## Watch the next real run

After any model or prompt change, watch the next real run end to end. Tests that
use fake model output test the parser against your own beliefs about the
format, which is exactly what changed.

`verify-in-the-real-thing` covers the general rule.

## A model can disappear

- Resolve a fallback when it is needed, from the platform's managed default at
  that moment. A hard-coded list of model names rots as models are retired.
- Check readiness lazily, when work is about to run, rather than by background
  polling. A poller can stop or hang without anyone noticing; a check at the
  point of use cannot be skipped.
- Never let "not ready" become a silent permanent state. If preparation stalls,
  the service may wait for a restart without reporting a failure. Re-check
  readiness and alert after a threshold. `running-unattended` covers the alert.

## Post-processing model text

A style clean-up pass over generated text is a second model call that can
change meaning. Gate it:

1. Scan the text deterministically.
2. Only if the scan flags it, run one rewrite pass.
3. Accept the rewrite only if a fidelity gate passes **and** the scan score
   improves. The gate checks that numbers, identifiers, links, code spans,
   names, negations and modal verbs are unchanged, and that length stays within
   bounds.
4. For factual text, independently verify that the rewrite preserves meaning.
   For example, compare each claim against the source records, including who
   did what to whom. Swapping sender and recipient can pass a surface check.
5. Keep the original if any check fails, is unavailable or leaves doubt.

The clean-up never blocks or delays the pipeline. On an error, a timeout or a
failed gate, the original ships. `unslop` provides a scanner and a fidelity
check that fit steps 1 and 3. Neither verifies meaning.

## Applying this

| Change | Before it ships |
|---|---|
| New parser | Strict, then balanced extraction, then one repair, then a loud failure; schema validation unchanged |
| New model or prompt | Watch the next real run, not only the tests |
| New prompt | Output contract on the last line |
| Parse failures in production | Raw reply from a safe repro, or error hashes |
| Model selection | Fallback resolved from the platform default at the time of use |
| Readiness | Checked at the point of use, with an alert on a stuck state |
| Clean-up pass | Scan, one rewrite, fidelity gate, independent meaning check for facts; keep the original on any doubt |
