# Instructions and specifications

Read this file when the text tells someone what to do or states what a system must do: steps, runbooks, setup guides, error messages, UI copy, tool descriptions, prompts and other instructions for agents, requirements, and specifications. The rules apply automatically to those passages. Descriptive and personal writing in the same document keeps the ordinary rules in `SKILL.md`.

Most of these rules come from ASD-STE100 Simplified Technical English (Issue 9, 2025), the controlled language the aerospace industry uses for maintenance manuals, as adapted for software by AminBlg/SimpleEnglish and danyuchn/asd-ste100-skill. The rules are paraphrased. The standard does not allow its text, dictionary or word lists to be reproduced, and none are here. The standard itself is free from asd-ste100.org.

## Evidence

Two studies of aircraft maintenance cards found Simplified English improved comprehension for difficult procedures and for non-native readers, and made little difference on easy ones (Shubert et al. 1995; Chervak, Drury and Ouellette 1996). O'Brien (2003) compared eight controlled-English rule sets and found only one rule they all share: short sentences. A 2019 study found controlled-language rules helped older machine translation but not neural translation. No study has tested STE on specifications or on LLM-written text for real readers; the skills that apply it measure whether a model obeys the rules, not whether people understand the result better. So use these rules where a misreading has a cost, not as a style for everything.

## Steps and instructions

- Write each step in the imperative, one instruction per sentence. Two actions share a sentence only when they happen together.
- Put a condition before the command, with a comma: "If the build fails, read the log." A condition at the end is the one a reader or a model skips.
- Put a warning before the step it applies to: the command or condition first, then the risk. "Do not run this against production. It deletes rows."
- Keep a step to about 20 words and a sentence of description to about 25. These are limits, not targets. A code span, a path, a quoted string, a number with its unit, or a parenthesis counts as one word. Don't chop every sentence short to stay far under the limit. Uniform short sentences are a model habit too.
- Keep the grammar whole. Keep articles and "that", and don't drop words to save space ("Ensure file exists before running" becomes "Make sure that the file exists before you run the command").
- Break noun stacks longer than three words with a preposition: "the timeout value for the connection pool", not "the connection pool timeout value".
- Use one name for one thing through the whole document. If it is "configuration" in step 2, it is not "settings" in step 5.
- Name what a step depends on: the host, the flag, the account, or the earlier step. "Restart the service" becomes "Restart the `sync` service on the host that runs the job."
- Prefer a one-word verb to a phrasal verb with the same meaning: "install", not "set up". Prefer a verb to a noun: "compress the file", not "perform compression of the file".
- Use simple tenses. "The job completed" is clearer than "the job has completed", unless the present state is the point.
- No semicolons in steps. Write two sentences.
- An error message says what happened, why if known, and what to do: "Connection to the database failed. The password for user `app` was wrong. Set `DB_PASSWORD` and connect again." Don't invent a cause the source doesn't give.
- For instructions an agent will read, condition-first and one-instruction-per-sentence matter more, because a model follows the parts it parses cleanly. Write "must" for a requirement. A bare "should" reads as optional to a model, so if the source means a requirement, ask or say so; don't silently upgrade it.

## Modal verbs: keep their strength

Never change how strong a modal verb is. "May have failed" does not become "failed", "should" does not become "must", and "may" (permission) does not become "can" (ability). STE's own word list maps "should" and "shall" to "must" and "may" to "can"; that is right for a maintenance manual and wrong for anything that carries obligations. If a rule here seems to require a change in strength, leave the verb and mention it.

The fidelity check (`scripts/fidelity.py`, or `slop_scan.py --before`) reports a modal whose strength changed as an error.

## Specifications and requirements

A specification's verbal forms are part of its meaning, and several standards fix them:

- RFC 2119 and RFC 8174 (BCP 14): MUST, MUST NOT, SHALL, SHALL NOT, SHOULD, SHOULD NOT, REQUIRED, RECOMMENDED, NOT RECOMMENDED, MAY and OPTIONAL have their defined meanings only in capitals. Lowercase forms have their ordinary English meaning. SHOULD means there may be valid reasons to ignore the requirement in particular circumstances. MAY means truly optional.
- ISO/IEC Directives Part 2: "shall" is a requirement, "should" a recommendation, "may" a permission, and "can" a possibility or capability. Don't use "must" in place of "shall", "can" in place of "may", or "may not" for a prohibition.
- EARS (Mavin et al., 2009) writes each requirement as one sentence with the condition first: "While <state>, when <trigger>, the <system> shall <response>."
- The INCOSE guide to writing requirements separates verification (did we build it right) from validation (did we build the right thing). Don't merge "verify", "validate", "check" and "confirm" into one word in a specification.

In a specification, leave every keyword exactly as written, case included. You may split a compound requirement into one requirement per sentence, move a condition to the front, name the actor, unstack nouns, and cut decoration. Don't rename defined terms. Requirement IDs, tables and numbered clauses stay as they are.

## Text for readers outside the field

Documents for clients, customers, non-specialist staff or non-native readers:

- Define a technical term or acronym the first time it appears, in a few words: "an SLA (the contract that says how much downtime is allowed)". Don't define product names or common standards.
- Prefer short sentences and common words where a choice exists, but keep the facts and the caveats. Plain does not mean vague.
- Contractions are fine for native readers and worth avoiding for non-native readers and text that will be translated.

## Out of scope

Essays, opinion, posts, marketing, fiction and chat keep the writer's voice and the ordinary rhythm rules. Quotations, legal text, form wording copied from a source, code, commands and identifiers stay exactly as they are.
