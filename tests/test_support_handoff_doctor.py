"""Tests for support-handoff-doctor."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import support_handoff_doctor as shd

EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "examples")

AS_OF = datetime(2026, 11, 17, tzinfo=timezone.utc)

HEADER = ("id,subject,created_at,resolved_at,transfer_count,agents,"
          "groups,first_agent,last_agent,first_reply_at,"
          "first_transfer_at,reopened,reopened_at,handoff_note,csat\n")


def write_csv(content):
    """Write content to a temp CSV file and return its path."""
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".csv", delete=False, encoding="utf-8")
    handle.write(content)
    handle.close()
    return handle.name


def row(ticket_id="H-1", created="2026-11-16 09:00",
        resolved="2026-11-16 10:00", count="1",
        agents="Ana;Ben", groups="Support;Billing",
        first="Ana", last="Ben", reply="2026-11-16 09:30",
        transfer="2026-11-16 09:45", reopened="no", reopened_at="",
        note="Routed to billing", csat="5"):
    """Build one CSV row with the standard columns."""
    return ",".join([ticket_id, "Subject", created, resolved, count,
                     agents, groups, first, last, reply, transfer,
                     reopened, reopened_at, note, csat]) + "\n"


def parse(content, as_of=AS_OF):
    """Parse CSV content and return (tickets, findings)."""
    return shd.parse_csv(write_csv(content), as_of)


def audit(content, **kwargs):
    """Parse CSV content and audit it, returning all findings."""
    tickets, findings = parse(content)
    findings.extend(shd.audit(tickets, as_of=AS_OF, **kwargs))
    return tickets, findings


def rules(findings):
    """Return the sorted rule names of a findings list."""
    return sorted(item.rule for item in findings)


def summary_for(content, **kwargs):
    """Parse and audit content and return the summary dict."""
    tickets, findings = audit(content, **kwargs)
    return shd.summarize(tickets, findings, AS_OF,
                          max_transfers=kwargs.get("max_transfers", 2))


def run_main(argv):
    """Run main with argv and return (exit code, stdout)."""
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = shd.main(argv)
    return code, buffer.getvalue()


class TestParseTimestamp(unittest.TestCase):
    """Timestamp parsing accepts the documented formats."""

    def test_iso_with_space(self):
        parsed = shd.parse_timestamp("2026-11-16 09:00")
        self.assertEqual(parsed, datetime(2026, 11, 16, 9, 0,
                                         tzinfo=timezone.utc))

    def test_iso_with_z(self):
        parsed = shd.parse_timestamp("2026-11-16T09:00:00Z")
        self.assertEqual(parsed, datetime(2026, 11, 16, 9, 0,
                                         tzinfo=timezone.utc))

    def test_date_only(self):
        parsed = shd.parse_timestamp("2026-11-16")
        self.assertEqual(parsed, datetime(2026, 11, 16, 0, 0,
                                         tzinfo=timezone.utc))

    def test_day_month_year(self):
        parsed = shd.parse_timestamp("16/11/2026 09:00")
        self.assertEqual(parsed, datetime(2026, 11, 16, 9, 0,
                                         tzinfo=timezone.utc))

    def test_invalid(self):
        self.assertIsNone(shd.parse_timestamp("not-a-date"))

    def test_empty(self):
        self.assertIsNone(shd.parse_timestamp(""))
        self.assertIsNone(shd.parse_timestamp(None))


class TestParseNameList(unittest.TestCase):
    """Agent and group lists split on semicolons, pipes, or commas."""

    def test_semicolons(self):
        self.assertEqual(shd.parse_name_list("Ana;Ben;Cara"),
                         ["Ana", "Ben", "Cara"])

    def test_pipes(self):
        self.assertEqual(shd.parse_name_list("Ana|Ben"),
                         ["Ana", "Ben"])

    def test_commas(self):
        self.assertEqual(shd.parse_name_list("Ana, Ben"),
                         ["Ana", "Ben"])

    def test_single(self):
        self.assertEqual(shd.parse_name_list("Ana"), ["Ana"])

    def test_empty(self):
        self.assertEqual(shd.parse_name_list(""), [])
        self.assertEqual(shd.parse_name_list(None), [])

    def test_whitespace_dropped(self):
        self.assertEqual(shd.parse_name_list("Ana; ;Ben"),
                         ["Ana", "Ben"])


class TestParseTransferCount(unittest.TestCase):
    """Transfer counts parse as whole numbers of zero or more."""

    def test_whole(self):
        self.assertEqual(shd.parse_transfer_count("3"), 3)

    def test_zero(self):
        self.assertEqual(shd.parse_transfer_count("0"), 0)

    def test_whole_decimal(self):
        self.assertEqual(shd.parse_transfer_count("3.0"), 3)

    def test_fractional(self):
        self.assertIsNone(shd.parse_transfer_count("2.5"))

    def test_text(self):
        self.assertIsNone(shd.parse_transfer_count("three"))

    def test_empty(self):
        self.assertIsNone(shd.parse_transfer_count(""))


class TestParseCsat(unittest.TestCase):
    """CSAT scores normalise from a 1 to 5 or a 0 to 100 scale."""

    def test_five_scale(self):
        self.assertEqual(shd.parse_csat("4"), 4.0)

    def test_five_is_five_scale(self):
        self.assertEqual(shd.parse_csat("5"), 5.0)

    def test_hundred_scale(self):
        self.assertEqual(shd.parse_csat("80"), 4.0)

    def test_hundred_scale_low(self):
        self.assertEqual(shd.parse_csat("30"), 1.5)

    def test_just_above_five_is_percent(self):
        self.assertAlmostEqual(shd.parse_csat("6"), 0.3)

    def test_out_of_range(self):
        self.assertIsNone(shd.parse_csat("150"))
        self.assertIsNone(shd.parse_csat("-1"))

    def test_text(self):
        self.assertIsNone(shd.parse_csat("good"))

    def test_empty(self):
        self.assertIsNone(shd.parse_csat(""))


class TestParseReopened(unittest.TestCase):
    """Reopened flags accept yes/no, true/false, 1/0, and y/n."""

    def test_yes_forms(self):
        for value in ("yes", "YES", "true", "1", "y", "t"):
            self.assertIs(shd.parse_reopened(value), True)

    def test_no_forms(self):
        for value in ("no", "false", "0", "n", "f", ""):
            self.assertIs(shd.parse_reopened(value), False)

    def test_invalid(self):
        self.assertIsNone(shd.parse_reopened("maybe"))
        self.assertIsNone(shd.parse_reopened("reopened"))


class TestBouncedGroups(unittest.TestCase):
    """A bounce is a group that returns after another group."""

    def test_simple_bounce(self):
        self.assertEqual(
            shd.bounced_groups(["Billing", "Tech", "Billing"]),
            ["Billing"])

    def test_consecutive_repeat_is_not_a_bounce(self):
        self.assertEqual(
            shd.bounced_groups(["Billing", "Billing", "Tech"]), [])

    def test_no_repeat(self):
        self.assertEqual(
            shd.bounced_groups(["Support", "Billing", "Tech"]), [])

    def test_two_bounced_groups(self):
        self.assertEqual(
            shd.bounced_groups(["Billing", "Support", "Billing",
                                "Tech", "Billing", "Support"]),
            ["Billing", "Support"])

    def test_single_group(self):
        self.assertEqual(shd.bounced_groups(["Billing"]), [])

    def test_empty(self):
        self.assertEqual(shd.bounced_groups([]), [])


class TestParseCsv(unittest.TestCase):
    """CSV parsing handles aliases, BOMs, and broken rows."""

    def test_header_aliases(self):
        content = ("ticket_id,subject,created,transfers,agent_list,"
                   "group_list,first_agent,last_agent\n"
                   "H-1,Subject,2026-11-16 09:00,1,Ana;Ben,"
                   "Support;Billing,Ana,Ben\n")
        tickets, findings = parse(content)
        self.assertEqual(len(tickets), 1)
        self.assertEqual(tickets[0]["transfer_count"], 1)
        self.assertEqual(tickets[0]["agents"], ["Ana", "Ben"])
        self.assertEqual(findings, [])

    def test_bom_header(self):
        content = ("\ufeff" + HEADER + row())
        tickets, findings = parse(content)
        self.assertEqual(len(tickets), 1)
        self.assertEqual(findings, [])

    def test_missing_id_column(self):
        content = "subject,created_at\nSubject,2026-11-16 09:00\n"
        with self.assertRaises(ValueError):
            parse(content)

    def test_missing_created_column(self):
        content = "id,subject\nH-1,Subject\n"
        with self.assertRaises(ValueError):
            parse(content)

    def test_empty_file(self):
        with self.assertRaises(ValueError):
            parse("")

    def test_malformed_row_skipped(self):
        content = HEADER + row() + row("H-2") + "extra,fields\n"
        tickets, findings = parse(content)
        self.assertEqual(len(tickets), 2)
        self.assertIn("malformed-row", rules(findings))

    def test_duplicate_ticket_id(self):
        content = HEADER + row() + row()
        tickets, findings = parse(content)
        self.assertIn("duplicate-ticket-id", rules(findings))

    def test_blank_lines_skipped(self):
        content = HEADER + "\n" + row() + "\n"
        tickets, findings = parse(content)
        self.assertEqual(len(tickets), 1)
        self.assertEqual(findings, [])

    def test_missing_created(self):
        content = HEADER + row(created="")
        tickets, findings = parse(content)
        self.assertIn("missing-timestamp", rules(findings))

    def test_invalid_created(self):
        content = HEADER + row(created="not-a-date")
        tickets, findings = parse(content)
        self.assertIn("invalid-timestamp", rules(findings))

    def test_future_created(self):
        content = HEADER + row(created="2026-12-01 09:00")
        tickets, findings = parse(content)
        self.assertIn("future-timestamp", rules(findings))

    def test_future_resolved(self):
        content = HEADER + row(resolved="2026-12-01 09:00")
        tickets, findings = parse(content)
        self.assertIn("future-timestamp", rules(findings))

    def test_invalid_transfer_count(self):
        content = HEADER + row(count="three")
        tickets, findings = parse(content)
        self.assertIn("invalid-transfer-count", rules(findings))
        self.assertIsNone(tickets[0]["transfer_count"])

    def test_negative_transfer_count(self):
        content = HEADER + row(count="-1")
        tickets, findings = parse(content)
        self.assertIn("invalid-transfer-count", rules(findings))

    def test_invalid_csat(self):
        content = HEADER + row(csat="150")
        tickets, findings = parse(content)
        self.assertIn("invalid-csat", rules(findings))
        self.assertIsNone(tickets[0]["csat"])

    def test_invalid_reopened_flag(self):
        content = HEADER + row(reopened="maybe")
        tickets, findings = parse(content)
        self.assertIn("invalid-reopened-flag", rules(findings))

    def test_extra_columns_ignored(self):
        content = HEADER.rstrip("\n") + ",extra\n" + \
            row().rstrip("\n") + ",ignored\n"
        tickets, findings = parse(content)
        self.assertEqual(len(tickets), 1)
        self.assertEqual(findings, [])


class TestDateOrdering(unittest.TestCase):
    """Impossible date orderings are errors."""

    def test_resolved_before_created(self):
        content = HEADER + row(resolved="2026-11-15 09:00")
        tickets, findings = audit(content)
        self.assertIn("resolved-before-created", rules(findings))

    def test_first_reply_before_created(self):
        content = HEADER + row(reply="2026-11-16 08:00")
        tickets, findings = audit(content)
        self.assertIn("first-reply-before-created", rules(findings))

    def test_first_transfer_before_created(self):
        content = HEADER + row(transfer="2026-11-16 08:00")
        tickets, findings = audit(content)
        self.assertIn("first-transfer-before-created", rules(findings))

    def test_reopened_before_resolved(self):
        content = HEADER + row(reopened="yes",
                               reopened_at="2026-11-15 09:00")
        tickets, findings = audit(content)
        self.assertIn("reopened-before-resolved", rules(findings))
        self.assertNotIn("reopened-after-handoff", rules(findings))

    def test_clean_ordering(self):
        content = HEADER + row()
        tickets, findings = audit(content)
        self.assertEqual(findings, [])


class TestExcessiveTransfers(unittest.TestCase):
    """Transfers over --max-transfers (default 2) are errors."""

    def test_exactly_at_limit_passes(self):
        content = HEADER + row(count="2", agents="Ana;Ben;Cara")
        tickets, findings = audit(content)
        self.assertNotIn("excessive-transfers", rules(findings))

    def test_one_over_limit_fails(self):
        content = HEADER + row(count="3", agents="Ana;Ben;Cara;Dan")
        tickets, findings = audit(content)
        self.assertIn("excessive-transfers", rules(findings))

    def test_max_transfers_flag(self):
        content = HEADER + row(count="3", agents="Ana;Ben;Cara;Dan")
        tickets, findings = audit(content, max_transfers=4)
        self.assertNotIn("excessive-transfers", rules(findings))

    def test_max_transfers_zero(self):
        content = HEADER + row(count="1")
        tickets, findings = audit(content, max_transfers=0)
        self.assertIn("excessive-transfers", rules(findings))

    def test_zero_transfers_passes(self):
        content = HEADER + row(count="0", agents="Ana", groups="Support",
                               first="Ana", last="Ana", transfer="",
                               note="")
        tickets, findings = audit(content)
        self.assertNotIn("excessive-transfers", rules(findings))


class TestGroupBounce(unittest.TestCase):
    """Tickets that return to a group they already left."""

    def test_bounce(self):
        content = HEADER + row(
            count="2", agents="Ana;Ben;Ana",
            groups="Billing;Tech;Billing")
        tickets, findings = audit(content)
        self.assertIn("group-bounce", rules(findings))

    def test_no_bounce_with_three_groups(self):
        content = HEADER + row(
            count="2", agents="Ana;Ben;Cara",
            groups="Support;Billing;Tech")
        tickets, findings = audit(content)
        self.assertNotIn("group-bounce", rules(findings))

    def test_consecutive_repeat_is_not_a_bounce(self):
        content = HEADER + row(
            count="2", agents="Ana;Ben;Cara",
            groups="Billing;Billing;Tech")
        tickets, findings = audit(content)
        self.assertNotIn("group-bounce", rules(findings))

    def test_many_groups_warning(self):
        content = HEADER + row(
            count="2", agents="Ana;Ben;Cara",
            groups="Support;Billing;Tech")
        tickets, findings = audit(content)
        self.assertIn("many-groups", rules(findings))

    def test_two_groups_no_many_groups_warning(self):
        content = HEADER + row()
        tickets, findings = audit(content)
        self.assertNotIn("many-groups", rules(findings))


class TestReopenedAfterHandoff(unittest.TestCase):
    """Reopens after a handoff, inside and outside the window."""

    def test_reopened_within_window(self):
        content = HEADER + row(reopened="yes",
                               reopened_at="2026-11-17 09:00")
        tickets, findings = audit(content)
        self.assertIn("reopened-after-handoff", rules(findings))

    def test_reopened_outside_window(self):
        content = HEADER + row(reopened="yes",
                               reopened_at="2026-11-30 09:00")
        tickets, findings = audit(content)
        self.assertIn("reopened-late", rules(findings))
        self.assertNotIn("reopened-after-handoff", rules(findings))

    def test_reopened_exactly_at_window(self):
        content = HEADER + row(reopened="yes",
                               reopened_at="2026-11-23 10:00")
        tickets, findings = audit(content)
        self.assertIn("reopened-after-handoff", rules(findings))

    def test_reopen_days_flag(self):
        content = HEADER + row(reopened="yes",
                               reopened_at="2026-11-30 09:00")
        tickets, findings = audit(content, reopen_days=30)
        self.assertIn("reopened-after-handoff", rules(findings))
        self.assertNotIn("reopened-late", rules(findings))

    def test_reopened_without_transfers_is_not_flagged(self):
        content = HEADER + row(count="0", agents="Ana", groups="Support",
                               first="Ana", last="Ana", transfer="",
                               reopened="yes",
                               reopened_at="2026-11-17 09:00", note="")
        tickets, findings = audit(content)
        self.assertNotIn("reopened-after-handoff", rules(findings))
        self.assertNotIn("reopened-late", rules(findings))

    def test_reopened_without_dates_counts(self):
        content = HEADER + row(reopened="yes", resolved="",
                               reopened_at="")
        tickets, findings = audit(content)
        self.assertIn("reopened-after-handoff", rules(findings))

    def test_not_reopened(self):
        content = HEADER + row()
        tickets, findings = audit(content)
        self.assertNotIn("reopened-after-handoff", rules(findings))


class TestNoReplyBeforeTransfer(unittest.TestCase):
    """The first agent must reply before transferring."""

    def test_no_reply_at_all(self):
        content = HEADER + row(reply="")
        tickets, findings = audit(content)
        self.assertIn("no-reply-before-transfer", rules(findings))

    def test_reply_after_transfer(self):
        content = HEADER + row(reply="2026-11-16 12:00",
                               transfer="2026-11-16 10:00")
        tickets, findings = audit(content)
        self.assertIn("no-reply-before-transfer", rules(findings))

    def test_reply_before_transfer_passes(self):
        content = HEADER + row()
        tickets, findings = audit(content)
        self.assertNotIn("no-reply-before-transfer", rules(findings))

    def test_no_transfer_time_skips_check(self):
        content = HEADER + row(reply="", transfer="")
        tickets, findings = audit(content)
        self.assertNotIn("no-reply-before-transfer", rules(findings))


class TestHandoffNote(unittest.TestCase):
    """Transferred tickets need an internal handoff note."""

    def test_missing_note(self):
        content = HEADER + row(note="")
        tickets, findings = audit(content)
        self.assertIn("no-handoff-note", rules(findings))

    def test_note_saying_no(self):
        content = HEADER + row(note="no")
        tickets, findings = audit(content)
        self.assertIn("no-handoff-note", rules(findings))

    def test_note_present(self):
        content = HEADER + row()
        tickets, findings = audit(content)
        self.assertNotIn("no-handoff-note", rules(findings))

    def test_untransferred_ticket_needs_no_note(self):
        content = HEADER + row(count="0", agents="Ana", groups="Support",
                               first="Ana", last="Ana", transfer="",
                               note="")
        tickets, findings = audit(content)
        self.assertNotIn("no-handoff-note", rules(findings))


class TestLowCsat(unittest.TestCase):
    """Low CSAT after a transfer is a warning."""

    def test_low_csat_warns(self):
        content = HEADER + row(csat="2")
        tickets, findings = audit(content)
        self.assertIn("low-csat-after-transfer", rules(findings))

    def test_csat_above_threshold_passes(self):
        content = HEADER + row(csat="3")
        tickets, findings = audit(content)
        self.assertNotIn("low-csat-after-transfer", rules(findings))

    def test_low_csat_on_hundred_scale(self):
        content = HEADER + row(csat="40")
        tickets, findings = audit(content)
        self.assertIn("low-csat-after-transfer", rules(findings))

    def test_csat_41_on_hundred_scale_passes(self):
        content = HEADER + row(csat="41")
        tickets, findings = audit(content)
        self.assertNotIn("low-csat-after-transfer", rules(findings))

    def test_low_csat_without_transfers_is_not_flagged(self):
        content = HEADER + row(count="0", agents="Ana", groups="Support",
                               first="Ana", last="Ana", transfer="",
                               csat="1", note="")
        tickets, findings = audit(content)
        self.assertNotIn("low-csat-after-transfer", rules(findings))


class TestDataConsistency(unittest.TestCase):
    """Transfer counts and agent lists must agree."""

    def test_transfer_count_mismatch(self):
        content = HEADER + row(count="4", agents="Ana;Ben")
        tickets, findings = audit(content)
        self.assertIn("transfer-count-mismatch", rules(findings))

    def test_matching_count_passes(self):
        content = HEADER + row(count="1")
        tickets, findings = audit(content)
        self.assertNotIn("transfer-count-mismatch", rules(findings))

    def test_first_agent_mismatch(self):
        content = HEADER + row(first="Ben")
        tickets, findings = audit(content)
        self.assertIn("agent-list-mismatch", rules(findings))

    def test_last_agent_mismatch(self):
        content = HEADER + row(last="Ana")
        tickets, findings = audit(content)
        self.assertIn("agent-list-mismatch", rules(findings))

    def test_missing_agent_list(self):
        content = HEADER + row(agents="", groups="")
        tickets, findings = audit(content)
        self.assertIn("missing-agent-list", rules(findings))

    def test_missing_first_agent(self):
        content = HEADER + row(first="")
        tickets, findings = audit(content)
        self.assertIn("missing-agent", rules(findings))

    def test_missing_last_agent(self):
        content = HEADER + row(last="")
        tickets, findings = audit(content)
        self.assertIn("missing-agent", rules(findings))

    def test_empty_agents_with_no_transfers_passes(self):
        content = HEADER + row(count="0", agents="", groups="",
                               first="Ana", last="Ana", transfer="",
                               note="")
        tickets, findings = audit(content)
        self.assertNotIn("missing-agent-list", rules(findings))


class TestSummary(unittest.TestCase):
    """Summary counts, CSAT by depth, and the rate tables."""

    def test_sample_summary(self):
        path = os.path.join(EXAMPLES, "handoffs.csv")
        tickets, findings = shd.parse_csv(path, AS_OF)
        findings.extend(shd.audit(tickets, as_of=AS_OF))
        summary = shd.summarize(tickets, findings, AS_OF)
        self.assertEqual(summary["tickets"], 30)
        self.assertEqual(summary["resolved"], 23)
        self.assertEqual(summary["open"], 7)
        self.assertEqual(summary["findings"], 42)
        self.assertEqual(summary["errors"], 28)
        self.assertEqual(summary["warnings"], 14)
        self.assertEqual(summary["excessive_transfers"], 5)
        self.assertEqual(summary["group_bounces"], 4)
        self.assertEqual(summary["reopened_after_handoff"], 2)
        self.assertEqual(summary["no_reply_before_transfer"], 2)
        self.assertEqual(summary["no_handoff_note"], 6)
        self.assertEqual(summary["low_csat_after_transfer"], 4)
        self.assertEqual(summary["many_groups"], 3)
        self.assertEqual(summary["reopened_late"], 1)
        self.assertEqual(summary["total_transfers"], 43)
        self.assertEqual(summary["transferred_tickets"], 22)
        self.assertEqual(summary["avg_transfers"], 1.5)
        self.assertEqual(summary["transfer_rate_pct"], 78.6)
        self.assertEqual(summary["avg_csat"], 3.7)
        self.assertEqual(summary["csat_by_depth"],
                         {"0": 4.5, "1": 3.9, "2": 3.7, "3+": 2.8})

    def test_sample_per_agent_table(self):
        path = os.path.join(EXAMPLES, "handoffs.csv")
        tickets, findings = shd.parse_csv(path, AS_OF)
        findings.extend(shd.audit(tickets, as_of=AS_OF))
        summary = shd.summarize(tickets, findings, AS_OF)
        by_agent = {item["agent"]: item
                    for item in summary["per_agent"]}
        self.assertEqual(by_agent["Ana"]["tickets"], 29)
        self.assertEqual(by_agent["Ana"]["transfers"], 43)
        self.assertEqual(by_agent["Ana"]["avg_transfers"], 1.6)
        self.assertEqual(by_agent["Ana"]["transfer_rate_pct"], 81.5)
        self.assertEqual(by_agent["Ana"]["excessive"], 5)
        self.assertEqual(by_agent["Dan"]["tickets"], 7)
        self.assertEqual(by_agent["Dan"]["transfers"], 19)
        self.assertEqual(by_agent["Dan"]["avg_transfers"], 2.7)
        self.assertEqual(by_agent["Dan"]["transfer_rate_pct"], 100.0)
        self.assertEqual(by_agent["Dan"]["excessive"], 4)

    def test_sample_per_group_table(self):
        path = os.path.join(EXAMPLES, "handoffs.csv")
        tickets, findings = shd.parse_csv(path, AS_OF)
        findings.extend(shd.audit(tickets, as_of=AS_OF))
        summary = shd.summarize(tickets, findings, AS_OF)
        by_group = {item["group"]: item
                    for item in summary["per_group"]}
        self.assertEqual(by_group["Billing"]["tickets"], 18)
        self.assertEqual(by_group["Billing"]["transfers"], 31)
        self.assertEqual(by_group["Billing"]["avg_transfers"], 1.8)
        self.assertEqual(by_group["Billing"]["transfer_rate_pct"], 82.4)
        self.assertEqual(by_group["Billing"]["excessive"], 5)
        self.assertEqual(by_group["Billing"]["bounces"], 2)
        self.assertEqual(by_group["Shipping"]["tickets"], 2)
        self.assertEqual(by_group["Shipping"]["bounces"], 1)
        self.assertEqual(by_group["Support"]["bounces"], 1)
        self.assertEqual(by_group["Tech"]["bounces"], 1)

    def test_clean_summary(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        tickets, findings = shd.parse_csv(path, AS_OF)
        findings.extend(shd.audit(tickets, as_of=AS_OF))
        summary = shd.summarize(tickets, findings, AS_OF)
        self.assertEqual(summary["tickets"], 3)
        self.assertEqual(summary["findings"], 0)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 0)
        self.assertEqual(summary["total_transfers"], 3)
        self.assertEqual(summary["avg_csat"], 4.7)

    def test_warnings_only_summary(self):
        path = os.path.join(EXAMPLES, "warnings-only.csv")
        tickets, findings = shd.parse_csv(path, AS_OF)
        findings.extend(shd.audit(tickets, as_of=AS_OF))
        summary = shd.summarize(tickets, findings, AS_OF)
        self.assertEqual(summary["tickets"], 2)
        self.assertEqual(summary["findings"], 3)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 3)

    def test_max_transfers_flag_changes_summary(self):
        summary = summary_for(HEADER + row(count="3",
                                            agents="Ana;Ben;Cara;Dan"),
                              max_transfers=4)
        self.assertEqual(summary["excessive_transfers"], 0)

    def test_agent_fallback_to_first_and_last(self):
        content = HEADER + row(agents="", groups="")
        tickets, findings = audit(content)
        summary = shd.summarize(tickets, findings, AS_OF)
        by_agent = {item["agent"]: item
                    for item in summary["per_agent"]}
        self.assertIn("Ana", by_agent)
        self.assertIn("Ben", by_agent)


class TestCli(unittest.TestCase):
    """CLI exit codes, output formats, and file output."""

    def test_sample_check_exits_1(self):
        path = os.path.join(EXAMPLES, "handoffs.csv")
        code, _ = run_main([path, "--as-of", "2026-11-17", "--check"])
        self.assertEqual(code, 1)

    def test_clean_check_exits_0(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, _ = run_main([path, "--as-of", "2026-11-17", "--check"])
        self.assertEqual(code, 0)

    def test_clean_passes_at_default_now(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, output = run_main([path])
        self.assertEqual(code, 0)
        self.assertIn("findings: 0", output)

    def test_warnings_only_check_passes(self):
        path = os.path.join(EXAMPLES, "warnings-only.csv")
        code, _ = run_main([path, "--as-of", "2026-11-17", "--check"])
        self.assertEqual(code, 0)

    def test_warnings_only_strict_fails(self):
        path = os.path.join(EXAMPLES, "warnings-only.csv")
        code, _ = run_main([path, "--as-of", "2026-11-17",
                            "--check", "--strict"])
        self.assertEqual(code, 1)

    def test_warnings_only_passes_at_default_now(self):
        path = os.path.join(EXAMPLES, "warnings-only.csv")
        code, output = run_main([path, "--check"])
        self.assertEqual(code, 0)
        self.assertIn("warnings: 3", output)

    def test_json_output(self):
        path = os.path.join(EXAMPLES, "handoffs.csv")
        code, output = run_main([path, "--as-of", "2026-11-17",
                                 "--json"])
        self.assertEqual(code, 0)
        data = json.loads(output)
        self.assertEqual(data["tickets"], 30)
        self.assertEqual(len(data["findings"]), 42)
        self.assertEqual(data["errors"], 28)
        self.assertEqual(data["csat_by_depth"]["3+"], 2.8)
        self.assertEqual(len(data["per_agent"]), 4)
        self.assertEqual(len(data["per_group"]), 6)

    def test_text_output_mentions_headlines(self):
        path = os.path.join(EXAMPLES, "handoffs.csv")
        code, output = run_main([path, "--as-of", "2026-11-17"])
        self.assertEqual(code, 0)
        self.assertIn("Tickets: 30, resolved: 23, open: 7", output)
        self.assertIn("Per-agent summary:", output)
        self.assertIn("Per-group summary:", output)
        self.assertIn("H-118", output)

    def test_out_writes_file(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".txt", delete=False, encoding="utf-8")
        handle.close()
        code, output = run_main([path, "--as-of", "2026-11-17",
                                 "--out", handle.name])
        self.assertEqual(code, 0)
        self.assertEqual(output, "")
        with open(handle.name, encoding="utf-8") as saved:
            self.assertIn("Handoffs are clean.", saved.read())

    def test_negative_max_transfers_exits_2(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, _ = run_main([path, "--max-transfers", "-1"])
        self.assertEqual(code, 2)

    def test_negative_reopen_days_exits_2(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, _ = run_main([path, "--reopen-days", "-1"])
        self.assertEqual(code, 2)

    def test_bad_as_of_exits_2(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, _ = run_main([path, "--as-of", "not-a-date"])
        self.assertEqual(code, 2)

    def test_missing_file_exits_2(self):
        code, _ = run_main(["/nonexistent.csv"])
        self.assertEqual(code, 2)

    def test_flag_variation_max_transfers_zero(self):
        path = os.path.join(EXAMPLES, "handoffs.csv")
        code, output = run_main([path, "--as-of", "2026-11-17",
                                 "--max-transfers", "0", "--json"])
        data = json.loads(output)
        self.assertEqual(len(data["findings"]), 59)
        self.assertEqual(data["errors"], 45)
        self.assertEqual(data["excessive_transfers"], 22)

    def test_flag_variation_reopen_days_thirty(self):
        path = os.path.join(EXAMPLES, "handoffs.csv")
        code, output = run_main([path, "--as-of", "2026-11-17",
                                 "--reopen-days", "30", "--json"])
        data = json.loads(output)
        self.assertEqual(data["errors"], 29)
        self.assertEqual(data["warnings"], 13)
        self.assertEqual(data["reopened_after_handoff"], 3)
        self.assertEqual(data["reopened_late"], 0)


if __name__ == "__main__":
    unittest.main()
