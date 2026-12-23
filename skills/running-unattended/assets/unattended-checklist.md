# Unattended run note

Copy this next to the service, fill it in before leaving it unattended, and keep
it where the owner will look first. Delete any line you cannot fill in honestly
and add it to *Not covered* instead.

## Schedule

| Job | Schedule | Host | Done looks like |
|---|---|---|---|
| [name] | [cron or interval, with time zone] | [host] | [the output or post it produces] |

## Recovery, verified

| Failure | Recovers by | Verified on | Measured recovery time |
|---|---|---|---|
| Process killed | [scheduler trigger and interval] | [date] | [minutes] |
| Not-ready state held | [re-check trigger] | [date] | [minutes] |

## Alerts

- Channel: [where alerts arrive]. Test message received on [date].
- Watchdog shown red on an injected failure on [date]: [which failure].
- What an alert looks like: [paste one].
- Repeats: [how a repeated alert is suppressed].

## Housekeeping

- Pruning: keeps the newest [N] releases and backups, run by [deploy step].
- Free disk at handover: [value], measured on [date].
- Host maintenance window: [time], away from run times.
- Startup definitions point at: [stable launcher path].

## Not covered

- Loss of the host: [external heartbeat, or "no external heartbeat; every
  alert stops with the host"].
- [anything else that fails silently]
