---
name: writing-to-shared-systems
description: Rules for automation that changes systems people also use, such as a work-tracking system, a team chat or a wiki, so it never overrides a human decision, repeats a side effect, or loses track of what it wrote. Use when building or reviewing a bot, scheduled worker or agent that assigns, comments, posts, edits or closes items; when automation and people write under the same account; when retrying a failed or timed-out write; when deciding whether a write landed; or before enabling write automation for the first time.
license: MIT
metadata:
  provenance: Extracted from a private production codebase, 2026
  author: harshnag
  version: "1.0"
---

# Writing to shared systems

A tracker, a chat or a wiki that people use every day has two kinds of writer
once automation arrives. People make decisions there that the data does not
explain. The automation sees only the data. Every rule below keeps the second
from silently undoing the first.

> **Automation that writes where people work must be able to prove which writes
> are its own, and must lose every tie with a person.**

## The failure this prevents

Suppose a worker plans to undo an edit because it recognises the account
that made it. A person used that account too. The worker cannot tell which
edits are its own.

Keep writes off while the person reviews a dry run on live data. They can
spot a proposed reversal of a decision that the worker cannot explain.

## Mark every write; never infer authorship from the account

Give every automated write a machine-readable marker that names the operation:
a token in a field, a marker line in a comment, a tag. The marker identifies
the operation, not the author of the latest revision. A person can edit a
post and leave its marker intact.

> **The account is not evidence of authorship.** Automation and people often
> write under the same identity: a shared service account, a token issued to a
> person, an agent acting on someone's behalf.

The marker also gives every later rule something to search for: dedupe, read
back, reconciliation after a crash.

## Precondition each write on the revision you read

Carry the revision you read into the write as a precondition: a test-revision
operation in a patch, a conditional-update header, a version field. Anything
else is a blind overwrite of whatever changed since the read.

On a conflict, nothing was written. Re-read, re-decide from the new state, and
never retry with the precondition removed. The conflict is usually a person.

## Read back, and compare a canonical form

A write call that returned success says the request was accepted. Read the
item back and compare it with what you meant to write.

Compare a canonical form, not bytes. In the origin project a correct post was
flagged uncertain because the service returned an apostrophe as an HTML entity.
Decode entities, normalize whitespace, line endings and Unicode, then compare.

> **A false "uncertain" is not harmless.** It feeds the path that resends.

## Sent but unconfirmed is a state, not a failure

A write can be sent and then not confirmed: the call timed out, the process
died, the read-back could not be completed. Keep it distinct:

| State | Meaning | What happens next |
|---|---|---|
| Not sent | No request left the process | Safe to send |
| Sent, unconfirmed | It may or may not have landed | Reconcile by reading back; never resend |
| Confirmed | Read back and matched | Done |
| Closed without resend | Reconciliation gave up | Done, with a note saying so |

Rules for the unconfirmed state:

- Never resend. A duplicate ping, close or assignment is visible to people and
  cannot be taken back.
- Find the marker and compare the content with the intended write. A marker
  alone does not confirm a match.
- If the read-back itself fails, retry it a bounded number of times. Then
  settle to *closed without resend* and record why.
- An unsettled item must not block future work forever. Every state above has a
  way out.

`checking-claims` covers the general form: unreadable is a result, not a pass.

## Journal each side effect as it completes

Record every side effect in a step journal as soon as it completes and before
starting the next. A retry or restart resumes after the last recorded step and
never repeats a ping, a close or an assignment.

The gap between the side effect and its journal entry is exactly the
sent-but-unconfirmed window above. A step with no completion entry is
reconciled by read-back, not redone.

Record the revision returned by each successful automated write in the journal
and confirm it by reading back the same revision and intended content. Never
adopt a later revision as the automation's own.

Before posting a comment, search the thread for its marker. If found, do not
post a duplicate. Edit only if the current revision matches the last confirmed
automated revision for that post. Use that revision as the write precondition.
If the record is missing, the revisions differ or the precondition fails,
preserve the post and flag it for review.

## A recent human decision wins

- If a person changed a field recently (for example an assignment in the last
  N days), leave it alone. Read the item's history, not only its current value:
  who changed it, when, and whether the change carried a marker.
- Never fight a manual revert. A person undoing an automated write has made a
  decision. Record it and do not reapply. In a loop where the automation
  reapplies and the person reverts, the person loses.

## Ship it dark

1. Put every write behind a flag that defaults to off.
2. Build a dry run that computes the exact writes it would make, on live data,
   not fixtures: item, field, old value, new value, reason.
3. Have the person who has been doing the work by hand review the plan. They
   know the decisions the data does not record.
4. If a dry run produces nothing that reviewer would reverse, enable writes.

Fixtures contain the cases you thought of. Live data includes manual changes
you did not anticipate.

## One summary per cycle

Post one summary per cycle. If its marker already exists, apply the journal's
revision check before editing in place. If you cannot safely edit the summary,
leave it alone rather than posting a second one.

## Applying this

Before enabling a writer, check:

| Question | Settled by |
|---|---|
| Can it safely edit a marked post? | Match the last confirmed automated revision and require it on the write |
| Can a write overwrite a change made after the read? | A revision precondition on every write |
| How does it know a write landed? | Read-back with canonical comparison |
| What does a timeout lead to? | An unconfirmed state with a bounded way out, never a resend |
| What does a restart repeat? | Nothing: the journal says where to resume |
| What happens to a person's recent change? | It wins |
| Who has seen the plan? | The person who did the work by hand, on a live dry run |

`running-unattended` covers keeping such a worker alive and alerting when it is
not. `verify-in-the-real-thing` covers why the dry run must use live data.
