---
name: running-unattended
description: Keeping an agent-built service, scheduled worker or bot working while nobody is watching, over nights, weekends and holidays. Use before leaving a service unattended, when setting up restart-on-failure, a watchdog, alerts or an external heartbeat, when a worker can sit in a not-ready or waiting state, when disk use grows with each deploy, when the host restarts on its own schedule, or when a startup task or scheduled job points at a runtime that gets updated.
license: MIT
metadata:
  provenance: Extracted from a private production codebase, 2026
  author: harshnag
  version: "1.0"
---

# Running unattended

A service an agent builds is usually watched by the session that built it. That
session ends. Over a night or a holiday, a failure that neither repairs itself
nor reaches a person stays broken until somebody happens to look.

> **Unattended means every failure either recovers or alerts, and you have
> watched both happen.**

## A dead process restarts on its own

Use the host's scheduler, not the process, to keep the process alive. For
example, schedule a recurring start and skip it if an instance is running.

Verify by killing the process and timing the recovery. A restart policy you have
not watched restart anything is a claim, and `measured-changes` covers what an
unexercised gate is worth.

## Every waiting state has a re-check and an alarm

A worker that waits for something (a dependency to become ready, a model to load,
a lock to clear) can wait forever without failing. If the worker checks only
at startup, it can miss a dependency's recovery until someone restarts it.

Every not-ready state needs both:

- a trigger that re-checks it, so it can recover without a person;
- a visible alert after a threshold, so a person hears when it does not.

## The watchdog

A separate watchdog checks liveness (is the process running and responding) and
the outcome of each scheduled run: did it finish, did it publish, was anything
left undone. It must also:

- alert through a channel that actually reaches the owner. Prove delivery with
  one real test message that the owner confirms they received;
- stay quiet when everything is healthy, so an alert means something;
- never repeat the same alert. Alert on a change of state, not on every check;
- be shown to go red on an injected failure before it is trusted. A watchdog
  that has never fired is decoration under `measured-changes`.

## Resource use grows with every deploy

Staged releases and backups can fill the disk even when each deploy succeeds.

Prune to the newest N after every deploy, as a step of the deploy itself. A
clean-up job that runs separately is one more thing to keep alive.

## The host has its own schedule

- Forced operating-system restarts happen. Move the maintenance window away from
  the times scheduled runs happen.
- After a reboot, an interactive session may not come back. Services bound to
  that session stop, and so does a watchdog running in it.
- Only an external heartbeat survives losing the host: something off the host
  expects a regular signal and alerts when it stops.

If there is no external heartbeat, say so in writing. Losing the host then means
losing every alert at once, and that residual risk belongs in the note below.

## Startup definitions must survive updates

A startup task, service definition or scheduled job must not point at a
versioned runtime folder that an updater deletes. In the origin project, a
startup task was pinned to an interpreter's versioned install folder, and the
next interpreter upgrade broke it.

Point at the stable launcher path the runtime provides. After a runtime update,
re-run the startup definition once to prove it still resolves.

## Before you leave it

Write down, where the owner will look:

- what runs when;
- what an alert looks like and where it arrives;
- what is **not** covered, including the host-loss risk above.

[`assets/unattended-checklist.md`](assets/unattended-checklist.md) is a template.
A note that lists only what is covered reads as full coverage, so the last
section is not optional.

`writing-to-shared-systems` covers what such a worker may do to systems people
use. `shipping-changes` covers deploying it.
