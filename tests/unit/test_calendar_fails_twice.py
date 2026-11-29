"""The calendar fails twice before her event is written: one retry, then a clean hold.

The demo stages one calendar timeout on Marcus's pick (sandbox/inbox/facts.json, "timeout-once"):
she waits, retries, and books. These tests make the retry fail too, at each step up to and
including the write: her read, the gate's own re-read, and the write itself. Each runs the real
loop over a copy of the demo sandbox holding only the inbox files it needs, on throwaway state,
and pins what is left behind: nothing booked, nothing mailed to the prospect, one notice to the
owner, every attempt on a receipt chain that verifies, and 0 human approvals. Where another email
waits behind the failed one, it is still handled.

Not covered here: a calendar that takes her write and then fails twice on the read-back. She
holds that too and mails the prospect nothing, but her event stays on the calendar.
"""

import json
import os
from unittest import mock

from doris import ledger as ledger_mod
from doris import receipts
from doris.adapters import sandbox as sandbox_mod
from doris.shapes import CalendarError, CalendarTimeout
from tests.unit.test_restart import OWNER, Restart

PRIYA = "priya@northwind.example"
MARCUS = "marcus@brightlane.example"
REQUEST = "01-priya-request.eml"            # one clear time: she books it directly
OFFERED = "02-marcus-request.eml"           # no clear time: she offers times
PICK = "07-marcus-pick.eml"                 # Marcus picks one: the email the demo's timeout is staged on
QUICK = "0.01"                              # seconds a staged timeout waits here (the demo's is 1.5)


def stage(root, name, **facts):
    """Set one inbox file's staged facts in a mini sandbox: the sandbox's own fault switch."""
    path = os.path.join(root, "inbox", "facts.json")
    with open(path, encoding="utf-8") as fh:
        known = json.load(fh)
    known[name].update(facts)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(known, fh)


def ledger_rows(state, sql):
    led = ledger_mod.Ledger(os.path.join(state, "ledger.sqlite"))
    try:
        return [tuple(row) for row in led._all(sql)]
    finally:
        led.close()


def unprocessed(state):
    led = ledger_mod.Ledger(os.path.join(state, "ledger.sqlite"))
    try:
        return led.unprocessed_messages()
    finally:
        led.close()


def reads_fail(*which):
    """The sandbox calendar's read, refusing these calls of the run (1 is its first read)."""
    real, asked = sandbox_mod.SandboxCalendar.query, []

    def query(cal, start, end):
        asked.append(start)
        if len(asked) in which:
            raise CalendarError("503 from the calendar server")
        return real(cal, start, end)

    return mock.patch.object(sandbox_mod.SandboxCalendar, "query", query)


class CalendarDown(Restart):
    def lines(self, s, who):
        return [l for l in receipts.read_lines(s.receipts_path) if who in l["subject"]]

    def calendar_calls(self, s, who):
        """Every calendar call made for this sender's email, in order: (call, attempt, how it ended)."""
        lines = receipts.read_lines(s.receipts_path)
        ended = dict((l["payload"]["call_seq"], l["payload"]) for l in lines if l["kind"] == "result")
        return [(l["payload"]["call"], l["payload"]["attempt"], ended[l["seq"]].get("error", "ok"))
                for l in lines
                if l["kind"] == "called" and l["payload"]["call"].startswith("calendar_") and who in l["subject"]]

    def gate_checks(self, s, who):
        """What the gate was asked about for this sender's email, in order."""
        return [l["payload"]["action"] for l in self.lines(s, who) if l["kind"] == "checked"]

    def mailed(self, who):
        """The templates of everything handed over with this address on its envelope: To, Cc or Bcc."""
        with open(os.path.join(self.root, "outbox", "envelope.jsonl"), encoding="ascii") as fh:
            rows = [json.loads(line) for line in fh]
        return [row["file"].split("-", 1)[1][:-4] for row in rows
                if who in [a.lower() for a in row["envelope_to"]]]

    def assert_held(self, s, who, code, why, retried=True):
        """The record of the hold: one held line with its reason in words, the message closed in her
        ledger, one notice counted, no error, nobody's approval, and a finished chain that verifies."""
        (held,) = [l for l in self.lines(s, who) if l["kind"] == "held"]
        self.assertEqual(held["payload"]["outcome"], "hold:" + code)
        self.assertEqual((held["payload"]["retried"], held["payload"]["recovered"]), (retried, False))
        self.assertEqual(held["why"]["code"], "hold." + code)
        self.assertEqual(held["why"]["text"], why)
        self.assertEqual(unprocessed(self.state), [])
        self.assertEqual((s.errors, s.human_approvals, s.halted, s.hold_notices), (0, 0, None, 1))
        self.assertTrue(s.verify_ok)
        self.assertTrue(receipts.verify(s.receipts_path, finished=True).ok)

    def assert_the_calendar_hold(self, s, who):
        self.assert_held(s, who, "calendar_down", "Held: the calendar didn't answer twice.")

    def assert_the_owner_is_told(self, reason="the calendar didn't answer twice"):
        """The notice is the one message to the owner alone, and it says why and that nothing was sent."""
        self.assertEqual(self.mailed(OWNER).count("S1"), 1)
        ((template, notice),) = self.sent(OWNER)
        self.assertEqual(template, "S1")
        body = notice.get_body(("plain",)).get_content()
        first = body.splitlines()[0]
        self.assertTrue(first.startswith("Held for you: ") and first.endswith(", %s." % reason), first)
        self.assertIn("Nothing has been sent to them", body)

    def assert_the_next_email_is_handled(self, s):
        """One broken email never stops the run: the calendar answers for Marcus's request behind it."""
        self.assertEqual(self.closing(s, "marcus"), ["offer"])
        self.assertEqual(self.mailed(MARCUS), ["T2"])


class ThePickTimesOutTwice(CalendarDown):
    """The demo's own staged email, Marcus's pick, with the retry failing as well."""
    names = (OFFERED, PICK)

    def test_once_she_retries_and_books_as_the_demo_shows(self):
        stage(self.root, PICK, fault_seconds=QUICK)                 # the committed fault: timeout-once
        s = self.run_once()
        self.assertEqual(self.calendar_calls(s, "marcus.pick")[:2],
                         [("calendar_query", 1, "timeout"), ("calendar_query", 2, "ok")])
        self.assertEqual(self.closing(s, "marcus.pick"), ["book"])
        self.assertEqual(self.mailed(MARCUS), ["T2", "T1"])
        self.assertEqual(len(self.events()), 1, self.events())

    def test_twice_she_holds_with_nothing_booked_and_nothing_sent_to_him(self):
        stage(self.root, PICK, fault="timeout-twice", fault_seconds=QUICK)
        s = self.run_once()
        # two attempts, both unanswered, no third, and nothing else asked of the calendar
        self.assertEqual(self.calendar_calls(s, "marcus.pick"),
                         [("calendar_query", 1, "timeout"), ("calendar_query", 2, "timeout")])
        self.assertEqual(self.closing(s, "marcus.pick"), ["hold:calendar_down"])
        self.assertEqual(self.events(), [])                          # nothing booked
        self.assertEqual(ledger_rows(self.state, "SELECT booking_id FROM bookings"), [])
        self.assertEqual(self.mailed(MARCUS), ["T2"])                # the earlier offer; nothing after his pick
        self.assertEqual(self.gate_checks(s, "marcus.pick"), ["send_hold_notice"])   # no booking, no reply
        self.assert_the_owner_is_told()
        self.assert_the_calendar_hold(s, "marcus.pick")
        self.assertEqual((s.handled, s.held, s.bookings), (1, 1, 0))

    def test_a_later_run_does_not_try_the_held_email_again(self):
        stage(self.root, PICK, fault="timeout-twice", fault_seconds=QUICK)
        self.run_once()
        before = [(t, m["Message-ID"]) for t, m in self.sent()]
        stage(self.root, PICK, fault="timeout-once")                 # the calendar is back
        s2 = self.run_once()
        self.assertEqual(self.lines(s2, "marcus.pick"), [])          # never read a second time (ruling 8)
        self.assertEqual([(t, m["Message-ID"]) for t, m in self.sent()], before)
        self.assertEqual(self.events(), [])
        self.assertTrue(s2.verify_ok)


class ADirectRequestFailsTwice(CalendarDown):
    """A request with one clear time, which she would book without asking; another email waits behind it."""
    names = (REQUEST, OFFERED)

    def held_at_her_read(self, s, error):
        self.assertEqual(self.calendar_calls(s, "priya"),
                         [("calendar_query", 1, error), ("calendar_query", 2, error)])
        self.assertEqual(self.closing(s, "priya"), ["hold:calendar_down"])
        self.assertEqual(self.mailed(PRIYA), [])                     # nothing to the prospect
        self.assertEqual(self.events(), [])
        self.assertEqual(ledger_rows(self.state, "SELECT booking_id FROM bookings"), [])
        self.assertEqual(self.gate_checks(s, "priya"), ["send_hold_notice"])    # the gate never saw a booking
        self.assert_the_owner_is_told()
        self.assert_the_calendar_hold(s, "priya")
        self.assert_the_next_email_is_handled(s)
        self.assertEqual((s.handled, s.held, s.bookings), (1, 1, 0))

    def test_two_timeouts_hold_it_and_the_next_email_is_still_handled(self):
        stage(self.root, REQUEST, fault="timeout-twice", fault_seconds=QUICK)
        self.held_at_her_read(self.run_once(), "timeout")

    def test_two_refused_reads_hold_it_the_same_way(self):
        # a read that fails outright is no more "free" than one that times out (ruling 4)
        with reads_fail(1, 2):
            s = self.run_once()
        self.held_at_her_read(s, "failed")

    def test_the_gates_own_re_read_failing_twice_stops_the_booking_at_g11(self):
        # her read answers (free); the gate reads again right before the write, and that read fails twice
        with reads_fail(2, 3):
            s = self.run_once()
        self.assertEqual(self.calendar_calls(s, "priya")[:3],
                         [("calendar_query", 1, "ok"),
                          ("calendar_query", 1, "failed"), ("calendar_query", 2, "failed")])
        self.assertNotIn("calendar_create", [call for call, _, _ in self.calendar_calls(s, "priya")])
        (blocked,) = [l["payload"] for l in self.lines(s, "priya")
                      if l["kind"] == "checked" and l["payload"]["action"] == "calendar_create"]
        self.assertEqual((blocked["passed"], blocked["first_fail"]), (False, "G11"))
        self.assertEqual(self.closing(s, "priya"), ["hold:gate_blocked"])
        self.assertEqual(self.mailed(PRIYA), [])
        self.assertEqual(self.events(), [])
        self.assertEqual(ledger_rows(self.state, "SELECT state FROM bookings"), [("blocked",)])
        self.assert_the_owner_is_told("a safety check stopped my reply")
        self.assert_held(s, "priya", "gate_blocked", "Held: the gate blocked the action (G11); nothing was sent.")
        self.assert_the_next_email_is_handled(s)


class TheWriteFailsTwice(CalendarDown):
    """Her read and the gate's re-read answer and the gate passes the booking; the write itself fails, twice."""
    names = (REQUEST, OFFERED)

    def writes_that(self, fail_with):
        """Run with every write to the calendar failing this way; returns the run and the IDs she tried."""
        tried = []

        def create_only(cal, booking_id, ics_bytes):
            tried.append(booking_id)
            raise fail_with

        with mock.patch.object(sandbox_mod.SandboxCalendar, "create_only", create_only):
            return self.run_once(), tried

    def held_with_nothing_written(self, s, tried):
        self.assertEqual(len(tried), 2)                              # two writes, never a third
        self.assertEqual(len(set(tried)), 1)                         # under the same booking ID
        self.assertEqual(self.closing(s, "priya"), ["hold:calendar_down"])
        self.assertEqual(self.mailed(PRIYA), [])
        # neither write landed, and her ledger does not call it written: the row stays at intent
        self.assertEqual(ledger_rows(self.state, "SELECT booking_id, state FROM bookings"), [(tried[0], "intent")])
        self.assertEqual(self.gate_checks(s, "priya"), ["calendar_create", "send_hold_notice"])
        self.assert_the_owner_is_told()
        self.assert_the_calendar_hold(s, "priya")
        self.assert_the_next_email_is_handled(s)
        self.assertEqual((s.handled, s.held, s.bookings), (1, 1, 0))

    def test_no_answer_twice_she_looks_it_up_by_its_id_each_time_then_holds(self):
        s, tried = self.writes_that(CalendarTimeout("no answer from the calendar server"))
        # ruling 8: an unknown result is looked up by her booking ID, never retried blind
        self.assertEqual(self.calendar_calls(s, "priya"),
                         [("calendar_query", 1, "ok"), ("calendar_query", 1, "ok"),      # her read, the gate's re-read
                          ("calendar_create", 1, "timeout"), ("calendar_get", 1, "ok"),
                          ("calendar_create", 2, "timeout"), ("calendar_get", 1, "ok")])
        self.held_with_nothing_written(s, tried)

    def test_refused_twice_she_holds_without_a_third_try(self):
        s, tried = self.writes_that(CalendarError("507 from the calendar server"))
        self.assertEqual(self.calendar_calls(s, "priya"),
                         [("calendar_query", 1, "ok"), ("calendar_query", 1, "ok"),
                          ("calendar_create", 1, "failed"), ("calendar_create", 2, "failed")])
        self.held_with_nothing_written(s, tried)
