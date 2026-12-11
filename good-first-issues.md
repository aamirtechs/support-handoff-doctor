# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add a worst tickets table

Title: List the five most transferred tickets

Description: After the per-group summary, print a short table
of the five tickets with the highest transfer counts (ticket
id, transfer count, groups, CSAT), so a support lead can work
the worst handoffs first without sorting the export by hand.
Ties break by ticket id. Tickets with no known transfer count
are skipped.

Difficulty: Easy

Acceptance criteria: the table appears in text output with
the correct top five for the sample file (H-118 with 5
transfers, H-104 with 4, H-119 with 4, H-101 with 3, H-110
with 3); JSON output is unchanged; a test checks the table
rows.

## 2. Make the low CSAT threshold configurable

Title: Add a --min-csat flag

Description: The low CSAT threshold is currently fixed at 2.0
out of 5. Add a --min-csat flag that takes a score on the 1
to 5 scale, and use it for the low-csat-after-transfer check.
The default stays 2.0, so existing output is unchanged
without the flag. Scores already normalised from the 0 to 100
scale are compared against the flag value as-is.

Difficulty: Easy

Acceptance criteria: with --min-csat 3 the sample flags 7
low CSAT tickets (H-103, H-104, H-110, H-112, H-116, H-118,
H-129) and the summary shows 7 low CSAT after transfer;
without the flag the sample output is unchanged; a test
covers both cases; README documents the flag.

## 3. Add a bounce rate to the per-group table

Title: Show each group's share of tickets that bounced

Description: The per-group table already counts bounces. Add
a bounces column as a rate: bounces divided by the group's
ticket count, shown as a percentage with one decimal, so a
group that bounces half its tickets stands out from one that
bounces one ticket in twenty. The JSON per-group rows gain
the same `bounce_rate_pct` field.

Difficulty: Easy

Acceptance criteria: the sample per-group table shows Billing
at 11.1 percent (2 bounces of 18 tickets), Shipping at 50.0
percent (1 of 2), Support at 5.3 percent (1 of 19), and Tech
at 9.1 percent (1 of 11); JSON carries the same values; a
test checks the table rows.

## 4. Add average CSAT to the per-agent table

Title: Show each agent's average CSAT

Description: The per-agent table shows transfer volume but
not outcome. Add an average CSAT column: the mean of the
normalised CSAT scores on the tickets the agent handled,
rounded to one decimal, or `-` when the agent handled no
ticket with a CSAT score. The JSON per-agent rows gain the
same `avg_csat` field.

Difficulty: Easy

Acceptance criteria: the sample per-agent table shows Ana at
3.7 (26 scored tickets), Ben at 3.6 (18), Cara at 3.2 (10),
and Dan at 2.8 (6); JSON carries the same values; a test
checks the table rows.
