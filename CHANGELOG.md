# Changelog

## 1.0.0 - 2026-12-01

Initial release.

* Support ticket transfer log audit over a ticket CSV
  export: tickets transferred more than twice, tickets that
  bounced back to a group they already left, tickets
  reopened after a handoff, tickets where the first agent
  transferred before ever replying, and tickets with no
  internal handoff note.
* Low CSAT after a transfer, many-groups, and reopened-late
  warnings; average CSAT overall and by transfer depth
  (0, 1, 2, 3+), so the CSAT cost of each extra handoff is
  visible.
* Per-agent and per-group transfer rate tables: tickets,
  transfers, average transfers, transfer rate, and
  excessive counts, plus bounce counts per group.
* Data quality checks: duplicate ticket ids, malformed rows,
  invalid or future timestamps, missing created dates,
  impossible date orderings (resolved before created, first
  reply or first transfer before created, reopened before
  resolved), invalid transfer counts, invalid CSAT scores,
  invalid reopened flags, transfer count and agent list
  mismatches, and missing agent lists or agents.
* CSAT read on either scale: 5 or below is a 1 to 5 score,
  above 5 is a 0 to 100 score divided by 20. Agent and group
  lists split on semicolons, pipes, or commas.
* Defensive timestamp parsing (ISO 8601 with or without a
  timezone, plus common day/month/year forms); a bad row is
  reported as a finding and never crashes the run. UTF-8 BOM
  headers and extra columns handled.
* Findings carry a ticket id, a rule name, a severity (error
  or warning), and a message; errors and warnings are counted
  in the summary.
* Text and --json output, --out file output, --max-transfers,
  --reopen-days, and --as-of thresholds, and a --check CI gate
  that exits 1 on errors (and on warnings with --strict).
* Zero dependencies, Python 3.10 or newer.
