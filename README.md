# support-handoff-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/support-handoff-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/support-handoff-doctor/issues)

A zero-dependency Python CLI that audits a support ticket
transfer log CSV export for handoff problems: tickets
transferred more than twice, tickets that bounced back to a
group they already left, tickets reopened after a handoff,
tickets where the first agent transferred before ever
replying, and tickets with no internal handoff note. It also
reports low CSAT after a transfer, and per-agent and
per-group transfer rate tables, so a support lead can see
which agents and groups hand tickets off most and where the
bounces happen.

Every transfer risks the customer repeating their problem
and losing the thread. CSAT falls from about 94 percent
positive with no handoff to about 82 percent after one pass
and under 55 percent at depth 3 plus, and SQM Group research
finds transferred calls score lower on CSAT and first
contact resolution. Zendesk, Freshdesk, and LiveChat report
transfer counts inside paid dashboards, but no free offline
tool audits a transfer log CSV for bounce patterns and
reopen-after-handoff tickets. This tool is that audit: it
flags every problem with a rule name and a severity, and
never touches your helpdesk.

## Install

Requires Python 3.10 or newer. No dependencies beyond the
standard library.

```bash
pip install support-handoff-doctor
```

Or run it straight from the source checkout:

```bash
python3 support_handoff_doctor.py examples/handoffs.csv
```

## Input format

A CSV export with a header row. Columns used: `id` (or
`ticket_id`), `subject`, `created_at`, `resolved_at`,
`transfer_count`, `agents`, `groups`, `first_agent`,
`last_agent`, `first_reply_at`, `first_transfer_at`,
`reopened`, `reopened_at`, `handoff_note`, and `csat`.
Extra columns are ignored, so a full transfer log export
works as-is. A UTF-8 BOM header is handled. Only `id` and
`created_at` are required; the other columns are optional,
and the checks that need a missing column are skipped.

`created_at` also accepts `created` or `opened_at`,
`resolved_at` also accepts `resolved`, `solved_at`, or
`closed_at`, `transfer_count` also accepts `transfers` or
`handoffs`, `agents` also accepts `agent_list` or `handlers`,
`groups` also accepts `group_list` or `teams`, `first_agent`
also accepts `first_assignee`, `last_agent` also accepts
`last_assignee` or `current_agent`, `first_reply_at` also
accepts `first_response_at` or `first_reply`,
`first_transfer_at` also accepts `first_transfer` or
`transferred_at`, `reopened` also accepts `reopened_flag` or
`is_reopened`, `reopened_at` also accepts `reopen_date` or
`reopened_date`, `handoff_note` also accepts `internal_note`,
`note`, or `handoff_notes`, and `csat` also accepts
`csat_score`, `satisfaction`, or `satisfaction_score`.

Agent and group lists are separated by semicolons, pipes, or
commas (`Ana;Ben;Cara`). The `reopened` flag accepts yes/no,
true/false, 1/0, and y/n/t/f. CSAT accepts either scale: a
value of 5 or below is read as a 1 to 5 score, and a value
above 5 is read as a 0 to 100 score and divided by 20, so
an 85 becomes 4.25 and a 30 becomes 1.5.

Timestamps accept ISO 8601 with or without a timezone
(`2026-11-01 09:00`, `2026-11-01T09:30:00Z`,
`2026-11-01`), plus day/month/year and month/day/year
forms. A timestamp with no timezone is read as UTC.

```csv
id,subject,created_at,resolved_at,transfer_count,agents,groups,first_agent,last_agent,first_reply_at,first_transfer_at,reopened,reopened_at,handoff_note,csat
H-101,Refund not received,2026-11-13 09:00,2026-11-16 09:00,3,Ana;Ben;Cara;Dan,Billing;Billing;Tech;Billing,Ana,Dan,2026-11-13 10:00,2026-11-13 12:00,no,,Customer verified refund pending,4
H-102,Invoice is wrong,2026-11-14 08:00,2026-11-15 10:00,1,Ben;Ana,Billing;Billing,Ben,Ana,2026-11-14 09:00,2026-11-14 11:00,no,,Escalated to billing lead,5
H-103,Order never arrived,2026-11-12 09:00,2026-11-14 09:00,2,Ana;Ben;Ana,Shipping;Support;Shipping,Ana,Ana,2026-11-12 10:00,2026-11-12 12:00,yes,2026-11-15 09:00,,2
H-104,App crashes on login,2026-11-11 10:00,2026-11-16 12:00,4,Cara;Dan;Ana;Ben;Cara,Tech;Tech;Billing;Support;Tech,Cara,Cara,2026-11-11 11:00,2026-11-11 13:00,no,,Crash logs attached,3
H-105,Data export is broken,2026-11-16 09:00,,1,Dan;Ana,Tech;Billing,Dan,Ana,,2026-11-16 10:00,no,,Needs data team review,
```

## What it checks

Errors, the ones that mean a broken handoff or broken data:

* `excessive-transfers`: a ticket transferred more than
  `--max-transfers` times (default 2, so 3 or more).
* `group-bounce`: a ticket that came back to a group it
  already left, so the customer had to repeat their
  problem. A group listed twice in a row is a repeat
  handling, not a bounce.
* `reopened-after-handoff`: a transferred ticket reopened
  within `--reopen-days` days of resolution (default 7), so
  the handoff did not stick.
* `no-reply-before-transfer`: the first agent transferred
  the ticket without replying first, either with no reply at
  all or with a reply that came after the transfer.
* `duplicate-ticket-id`: the same ticket id twice in the
  export.
* `malformed-row`: a row with the wrong number of fields.
  The row is skipped and reported, never a crash.
* `invalid-timestamp`: a date field that matches no known
  format. The row is still audited on the fields that did
  parse.
* `future-timestamp`: a date after `--as-of` (default now).
* `missing-timestamp`: an empty `created_at`, so the ticket
  has no open date to measure against.
* `resolved-before-created`: `resolved_at` earlier than
  `created_at`.
* `first-reply-before-created`: `first_reply_at` earlier
  than `created_at`.
* `first-transfer-before-created`: `first_transfer_at`
  earlier than `created_at`.
* `reopened-before-resolved`: `reopened_at` earlier than
  `resolved_at`.
* `invalid-transfer-count`: a transfer count that is not a
  whole number of zero or more, such as `three` or `-1`.
* `invalid-csat`: a CSAT score that is not a number from 0
  to 5 or 0 to 100.
* `invalid-reopened-flag`: a reopened value that is not
  yes or no, such as `maybe`.
* `transfer-count-mismatch`: `transfer_count` disagrees
  with the agent list, which implies one transfer per agent
  after the first.
* `agent-list-mismatch`: `first_agent` or `last_agent`
  disagrees with the first or last entry of the agent list.
* `missing-agent-list`: a transferred ticket with an empty
  agent list, so nobody is recorded as handling it.
* `missing-agent`: a transferred ticket with an empty first
  or last agent.

Warnings, patterns worth investigating:

* `no-handoff-note`: a transferred ticket with no internal
  handoff note, so the next agent started blind. Empty,
  `no`, `false`, `none`, `n/a`, and `-` all count as no
  note.
* `low-csat-after-transfer`: CSAT of 2.0 or below out of 5
  after at least one transfer.
* `many-groups`: a ticket that passed through 3 or more
  distinct groups.
* `reopened-late`: a transferred ticket reopened after the
  `--reopen-days` window, so it may be a new issue rather
  than a failed handoff.

The summary reports the excessive transfer, group bounce,
reopen after handoff, no reply before transfer, no handoff
note, low CSAT, many groups, and reopened late counts, the
total and average transfers, the share of tickets
transferred, the average CSAT overall and by transfer depth
(0, 1, 2, 3+), and per-agent and per-group tables with
tickets, transfers, average transfers, transfer rate, and
excessive counts, plus bounce counts per group.

## Usage

```bash
python3 support_handoff_doctor.py examples/handoffs.csv --as-of 2026-11-17
```

Captured output:

```
ERROR [invalid-timestamp] H-107: created_at 'not-a-date' is not a readable date
ERROR [future-timestamp] H-108: created_at 2026-12-01 09:00 is after the as-of date 2026-11-17 00:00
ERROR [duplicate-ticket-id] H-101: ticket id appears more than once in the export
ERROR [malformed-row] row 15: row has 16 fields but the header has 15, so the row was skipped
ERROR [missing-timestamp] H-115: created_at is empty, so the ticket has no open date to measure against
ERROR [invalid-transfer-count] H-121: transfer_count 'three' is not a whole number of zero or more
ERROR [invalid-reopened-flag] H-121: reopened 'maybe' is not a yes or no value
ERROR [invalid-csat] H-121: csat '150' is not a score from 0 to 5 or 0 to 100
ERROR [invalid-transfer-count] H-126: transfer_count '-1' is not a whole number of zero or more
ERROR [excessive-transfers] H-101: ticket was transferred 3 times, over the limit of 2
ERROR [group-bounce] H-101: ticket bounced back to Billing after another group handled it, so the customer had to repeat their problem
ERROR [group-bounce] H-103: ticket bounced back to Shipping after another group handled it, so the customer had to repeat their problem
ERROR [reopened-after-handoff] H-103: ticket was reopened after being transferred 2 times, so the handoff did not stick
WARNING [no-handoff-note] H-103: ticket was transferred 2 times with no internal handoff note, so the next agent started blind
WARNING [low-csat-after-transfer] H-103: CSAT is 2.0 out of 5 after 2 transfers
ERROR [excessive-transfers] H-104: ticket was transferred 4 times, over the limit of 2
ERROR [group-bounce] H-104: ticket bounced back to Tech after another group handled it, so the customer had to repeat their problem
WARNING [many-groups] H-104: ticket passed through 3 groups (Billing, Support, Tech)
ERROR [no-reply-before-transfer] H-105: the first agent transferred the ticket at 2026-11-16 10:00 without ever replying to the customer
WARNING [no-handoff-note] H-107: ticket was transferred 1 time with no internal handoff note, so the next agent started blind
WARNING [no-handoff-note] H-109: ticket was transferred 2 times with no internal handoff note, so the next agent started blind
ERROR [excessive-transfers] H-110: ticket was transferred 3 times, over the limit of 2
WARNING [low-csat-after-transfer] H-110: CSAT is 1.0 out of 5 after 3 transfers
WARNING [reopened-late] H-111: ticket was reopened 10.0 days after resolution, outside the 7 day reopen window, so it may be a new issue rather than a failed handoff
WARNING [no-handoff-note] H-112: ticket was transferred 2 times with no internal handoff note, so the next agent started blind
ERROR [resolved-before-created] H-114: resolved_at 2026-11-12 09:00 is before created_at 2026-11-13 09:00
ERROR [first-reply-before-created] H-116: first_reply_at 2026-11-16 08:00 is before created_at 2026-11-16 09:00
ERROR [excessive-transfers] H-118: ticket was transferred 5 times, over the limit of 2
ERROR [group-bounce] H-118: ticket bounced back to Billing and Support after another group handled it, so the customer had to repeat their problem
WARNING [many-groups] H-118: ticket passed through 3 groups (Billing, Support, Tech)
ERROR [reopened-after-handoff] H-118: ticket was reopened after being transferred 5 times, so the handoff did not stick
WARNING [no-handoff-note] H-118: ticket was transferred 5 times with no internal handoff note, so the next agent started blind
WARNING [low-csat-after-transfer] H-118: CSAT is 2.0 out of 5 after 5 transfers
ERROR [transfer-count-mismatch] H-119: transfer_count is 4 but the agent list has 2 agents, which implies 1 transfer
ERROR [excessive-transfers] H-119: ticket was transferred 4 times, over the limit of 2
ERROR [agent-list-mismatch] H-120: first_agent is Ben but the agent list starts with Ana
ERROR [no-reply-before-transfer] H-122: the first agent transferred the ticket at 2026-11-15 10:00 before replying at 2026-11-15 12:00
ERROR [missing-agent-list] H-123: ticket was transferred 2 times but the agent list is empty, so nobody is recorded as handling it
WARNING [no-handoff-note] H-123: ticket was transferred 2 times with no internal handoff note, so the next agent started blind
WARNING [many-groups] H-124: ticket passed through 3 groups (Billing, Support, Tech)
WARNING [low-csat-after-transfer] H-129: CSAT is 1.5 out of 5 after 1 transfer
ERROR [missing-agent] H-130: ticket was transferred 1 time but the first or last agent is missing

Tickets: 30, resolved: 23, open: 7, findings: 42, errors: 28, warnings: 14
Excessive transfers (over 2): 5, group bounces: 4, reopened after handoff: 2, no reply before transfer: 2
No handoff note: 6, low CSAT after transfer: 4, many groups: 3, reopened late: 1
Total transfers: 43, average transfers per ticket: 1.5, tickets transferred: 22 of 28 (78.6%)
Average CSAT: 3.7 out of 5 (0 transfers: 4.5, 1 transfer: 3.9, 2 transfers: 3.7, 3+ transfers: 2.8)

Per-agent summary:
agent        tickets transfers  avg  rate% excessive
Ana               29        43  1.6   81.5         5
Ben               19        39  2.2  100.0         5
Cara              11        25  2.3   90.9         4
Dan                7        19  2.7  100.0         4

Per-group summary:
group        tickets transfers  avg  rate% excessive bounces
Billing           18        31  1.8   82.4         5       2
Product            1         1  1.0  100.0         0       0
Retention          1         1  1.0  100.0         0       0
Shipping           2         4  2.0  100.0         0       1
Support           19        28  1.6   82.4         3       1
Tech              11        25  2.3  100.0         4       1
```

The sample has 31 rows; the malformed row 15 is skipped, so
30 tickets are audited. The headline numbers are 5 excessive
transfers, 4 group bounces, 2 tickets reopened after a
handoff, 2 transfers with no reply first, and 6 transferred
tickets with no handoff note. The worst ticket is H-118:
transferred 5 times, bounced back to Billing and Support,
reopened a day after resolution, no handoff note, and CSAT
2.0. Average CSAT falls with transfer depth, from 4.5 with
no transfers to 2.8 at 3 or more. The per-agent table shows
Dan averaging 2.7 transfers per ticket, the highest of the
team, and Ana touching 29 of the 30 tickets. The per-group
table shows Billing with 2 bounces and Tech, Shipping, and
Support with 1 each. Boundary cases in the file: H-125
passes at exactly 2 transfers, H-127 is reopened but never
handed off and is not flagged, and H-128 scores 85 on the
100 scale, which normalises to 4.25 and is not low.

Use it as a CI gate: `--check` exits 1 when any error is
found, and 0 otherwise. On the sample above it exits 1:

```bash
python3 support_handoff_doctor.py examples/handoffs.csv --as-of 2026-11-17 --check
```

On `examples/clean.csv`, three clean tickets, it exits 0:

```
Tickets: 3, resolved: 2, open: 1, findings: 0, errors: 0, warnings: 0
Excessive transfers (over 2): 0, group bounces: 0, reopened after handoff: 0, no reply before transfer: 0
No handoff note: 0, low CSAT after transfer: 0, many groups: 0, reopened late: 0
Total transfers: 3, average transfers per ticket: 1.0, tickets transferred: 2 of 3 (66.7%)
Average CSAT: 4.7 out of 5 (0 transfers: 4.0, 1 transfer: 5.0, 2 transfers: 5.0, 3+ transfers: -)

Per-agent summary:
agent        tickets transfers  avg  rate% excessive
Ana                2         3  1.5  100.0         0
Ben                3         3  1.0   66.7         0
Cara               1         2  2.0  100.0         0

Per-group summary:
group        tickets transfers  avg  rate% excessive bounces
Billing            1         1  1.0  100.0         0       0
Support            3         3  1.0   66.7         0       0
Tech               1         2  2.0  100.0         0       0

Handoffs are clean.
```

With `--strict`, `--check` also fails on warnings.
`examples/warnings-only.csv` has one missing handoff note,
one many-groups ticket, and one low CSAT ticket, so it
passes `--check` (exit 0) and fails `--check --strict`
(exit 1):

```bash
python3 support_handoff_doctor.py examples/warnings-only.csv --as-of 2026-11-17 --check --strict
```

Captured output:

```
WARNING [no-handoff-note] W-301: ticket was transferred 1 time with no internal handoff note, so the next agent started blind
WARNING [many-groups] W-302: ticket passed through 3 groups (Billing, Support, Tech)
WARNING [low-csat-after-transfer] W-302: CSAT is 2.0 out of 5 after 2 transfers

Tickets: 2, resolved: 2, open: 0, findings: 3, errors: 0, warnings: 3
Excessive transfers (over 2): 0, group bounces: 0, reopened after handoff: 0, no reply before transfer: 0
No handoff note: 1, low CSAT after transfer: 1, many groups: 1, reopened late: 0
Total transfers: 3, average transfers per ticket: 1.5, tickets transferred: 2 of 2 (100.0%)
Average CSAT: 3.5 out of 5 (0 transfers: -, 1 transfer: 5.0, 2 transfers: 2.0, 3+ transfers: -)

Per-agent summary:
agent        tickets transfers  avg  rate% excessive
Ana                2         3  1.5  100.0         0
Ben                2         3  1.5  100.0         0
Cara               1         2  2.0  100.0         0

Per-group summary:
group        tickets transfers  avg  rate% excessive bounces
Billing            2         3  1.5  100.0         0       0
Support            2         3  1.5  100.0         0       0
Tech               1         2  2.0  100.0         0       0
```

With a zero transfer limit every transferred ticket is
excessive:

```bash
python3 support_handoff_doctor.py examples/handoffs.csv --as-of 2026-11-17 --max-transfers 0
```

That takes the sample to 59 findings, 45 errors, and 22
excessive transfers. With a looser limit the worst tickets
stay flagged:

```bash
python3 support_handoff_doctor.py examples/handoffs.csv --as-of 2026-11-17 --max-transfers 4
```

That leaves 38 findings, 24 errors, and 1 excessive
transfer, H-118 with 5 transfers. A wider reopen window
reclassifies the late reopen:

```bash
python3 support_handoff_doctor.py examples/handoffs.csv --as-of 2026-11-17 --reopen-days 30
```

That takes the sample to 29 errors and 13 warnings, with
3 reopened after handoff and 0 reopened late, because
H-111 reopened 10 days after resolution and now falls
inside the window. With a zero day window both same-week
reopens fall outside it:

```bash
python3 support_handoff_doctor.py examples/handoffs.csv --as-of 2026-11-17 --reopen-days 0
```

That leaves 26 errors and 16 warnings, with 0 reopened
after handoff and 3 reopened late.

`--json` emits the summary, the CSAT by depth table, the
per-agent and per-group tables, and the findings as JSON,
and `--out` writes the report to a file.

## Options

| Flag | Meaning |
| --- | --- |
| `--max-transfers` | Most transfers allowed before a ticket is flagged as excessive (default: 2) |
| `--reopen-days` | A reopen within this many days of resolution counts as a reopen after handoff (default: 7) |
| `--as-of` | Date to compare timestamps against, for example 2026-11-17 (default: now) |
| `--json` | Emit JSON instead of text |
| `--check` | Exit 1 if any error is found |
| `--strict` | With --check, also exit 1 on warnings |
| `--out` | Write the report to a file |

## Edge cases

* A row with too many or too few fields is a malformed-row
  error and is skipped; the rest of the file is still
  audited.
* A bad timestamp is an invalid-timestamp error, and the row
  is still audited on the fields that did parse, so one bad
  date never hides the other problems on the ticket.
* A ticket with an invalid or negative transfer count is
  reported and excluded from the transfer counts, averages,
  and rates, so a bad count cannot skew the tables.
* A ticket with an invalid CSAT score is reported and
  excluded from the CSAT averages; an empty CSAT is skipped
  silently.
* The no-reply-before-transfer check needs a
  `first_transfer_at` value. When the transfer time is
  missing, the check is skipped rather than guessing, even
  when no reply is recorded.
* A reopen with no `reopened_at` or no `resolved_at` counts
  as a reopen after handoff when the ticket was transferred,
  since the timing is unknown; a reopen dated before the
  resolution is a `reopened-before-resolved` error instead.
* A reopened ticket that was never transferred is not a
  handoff failure and is not flagged.
* A group listed twice in a row is a repeat handling, not a
  bounce; only a return after a different group handled the
  ticket counts.
* A ticket with an empty agent list is attributed to its
  first and last agents in the per-agent table, so it still
  counts for someone; a ticket with no agents anywhere
  appears in no per-agent row.
* A blank line in the file is skipped silently.
* `--as-of` makes runs reproducible: without it, the
  future-timestamp check compares against the current time.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

117 tests, all passing: timestamp parsing, agent and group
list parsing, transfer count and CSAT parsing and scale
normalisation, reopened flag parsing, bounce detection,
header aliases and BOM handling, malformed rows, duplicate
ids, invalid and future timestamps, date ordering checks,
excessive transfer boundaries and the --max-transfers flag,
group bounces and many-groups boundaries, reopen windows
and the --reopen-days flag, no-reply-before-transfer cases,
handoff note values, low CSAT thresholds on both scales,
transfer count and agent list consistency, missing agent
lists and agents, sample, clean, and warnings-only summary
counts, per-agent and per-group tables, CSAT by transfer
depth, text and JSON output, `--check` and `--strict` exit
codes, `--out` file output, and CLI error exits. The same
117 tests pass under pytest.

## License

MIT. See [LICENSE](LICENSE).
