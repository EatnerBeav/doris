"""The calendar fails twice: one retry, then a clean hold (Reliability: a failed call, a timeout).

The demo stages one calendar timeout on Marcus's pick (sandbox/inbox/facts.json, "timeout-once"):
she waits, retries, and books. These tests make the retry fail too. Each runs the real loop over a
copy of the demo sandbox holding only the inbox files it needs, on throwaway state, and pins what
is left behind: nothing booked, nothing sent to the prospect, one notice to the owner, every
attempt on a receipt chain that verifies, 0 human approvals, and the run going on to the next email.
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
        return [l["payload"]["action"] for l in self.lines(s, who) if l["kind"] == "checked"]

    def assert_a_clean_hold(self, s, who):
        """The record of a hold on the calendar: one held line that says a retry was made and did not
        recover, the reason in words, the gate asked about the owner's notice alone, the message
        closed in her ledger, and a finished chain that verifies with nobody having approved anything."""
        (held,) = [l for l in self.lines(s, who) if l["kind"] == "held"]
        self.assertEqual(held["payload"]["outcome"], "hold:calendar_down")
        self.assertEqual((held["payload"]["retried"], held["payload"]["recovered"]), (True, False))
        self.assertEqual(held["why"], {"code": "hold.calendar_down", "text": "Held: the calendar didn't answer twice."})
        self.assertEqual([a for a in self.gate_checks(s, who) if a != "calendar_create"], ["send_hold_notice"])
        self.assertEqual(unprocessed(self.state), [])
        self.assertEqual((s.errors, s.human_approvals, s.halted, s.hold_notices), (0, 0, None, 1))
        self.assertTrue(s.verify_ok)
        self.assertTrue(receipts.verify(s.receipts_path, finished=True).ok)

    def assert_the_owner_is_told_why(self):
        """Her one message after the failure is the notice to the owner, and it says why and what was sent."""
        ((template, notice),) = self.sent(OWNER)
        self.assertEqual(template, "S1")
        body = notice.get_body(("plain",)).get_content()
        self.assertRegex(body.splitlines()[0], r"\AHeld for you: .+, the calendar didn't answer twice\.\Z")
        self.assertIn("Nothing has been sent to them", body)


class ThePickTimesOutTwice(CalendarDown):
    """The demo's own staged email, Marcus's pick, with the retry failing as well."""
    names = (OFFERED, PICK)

    def test_once_she_retries_and_books_as_the_demo_shows(self):
        stage(self.root, PICK, fault_seconds=QUICK)                 # the committed fault: timeout-once
        s = self.run_once()
        self.assertEqual(self.calendar_calls(s, "marcus.pick")[:2],
                         [("calendar_query", 1, "timeout"), ("calendar_query", 2, "ok")])
        self.assertEqual(self.closing(s, "marcus.pick"), ["book"])
        self.assertEqual(self.templates_sent(MARCUS), ["T2", "T1"])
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
        self.assertEqual(self.templates_sent(MARCUS), ["T2"])        # the earlier offer; nothing after his pick
        self.assertEqual(self.gate_checks(s, "marcus.pick"), ["send_hold_notice"])
        self.assert_the_owner_is_told_why()
        self.assert_a_clean_hold(s, "marcus.pick")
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

    def held_and_the_next_email_handled(self, s, error):
        self.assertEqual(self.calendar_calls(s, "priya"),
                         [("calendar_query", 1, error), ("calendar_query", 2, error)])
        self.assertEqual(self.closing(s, "priya"), ["hold:calendar_down"])
        self.assertEqual(self.sent(PRIYA), [])                       # nothing to the prospect
        self.assertEqual(self.events(), [])
        self.assertEqual(ledger_rows(self.state, "SELECT booking_id FROM bookings"), [])
        self.assert_the_owner_is_told_why()
        self.assert_a_clean_hold(s, "priya")
        # one broken email never stops the run: the calendar answers for the next one
        self.assertEqual(self.closing(s, "marcus"), ["offer"])
        self.assertEqual(self.templates_sent(MARCUS), ["T2"])
        self.assertEqual((s.handled, s.held, s.bookings), (1, 1, 0))

    def test_two_timeouts_hold_it_and_the_next_email_is_still_handled(self):
        stage(self.root, REQUEST, fault="timeout-twice", fault_seconds=QUICK)
        self.held_and_the_next_email_handled(self.run_once(), "timeout")

    def test_two_refused_reads_hold_it_the_same_way(self):
        # a read that fails outright is no more "free" than one that times out (ruling 4)
        real, asked = sandbox_mod.SandboxCalendar.query, []

        def query(cal, start, end):
            asked.append(start)
            if len(asked) <= 2:
                raise CalendarError("503 from the calendar server")
            return real(cal, start, end)

        with mock.patch.object(sandbox_mod.SandboxCalendar, "query", query):
            s = self.run_once()
        self.held_and_the_next_email_handled(s, "failed")


class TheWriteGetsNoAnswerTwice(CalendarDown):
    """The reads answer and the gate passes the booking; the write itself gets no answer, twice."""
    names = (REQUEST,)

    def test_she_looks_it_up_by_its_id_after_each_write_then_holds(self):
        writes = []

        def no_answer(cal, booking_id, ics_bytes):
            writes.append(booking_id)
            raise CalendarTimeout("no answer from the calendar server")

        with mock.patch.object(sandbox_mod.SandboxCalendar, "create_only", no_answer):
            s = self.run_once()
        # ruling 8: an unknown result is looked up by her booking ID, never retried blind; two writes, no third
        self.assertEqual(self.calendar_calls(s, "priya"),
                         [("calendar_query", 1, "ok"), ("calendar_query", 1, "ok"),      # her read, the gate's re-read
                          ("calendar_create", 1, "timeout"), ("calendar_get", 1, "ok"),
                          ("calendar_create", 2, "timeout"), ("calendar_get", 1, "ok")])
        self.assertEqual(len(writes), 2)
        self.assertEqual(len(set(writes)), 1)                        # the same booking ID both times
        self.assertEqual(self.closing(s, "priya"), ["hold:calendar_down"])
        self.assertEqual(self.events(), [])
        self.assertEqual(self.sent(PRIYA), [])
        # her ledger never calls it written, so the booking check (ruling 17) never reads it as hers on the calendar
        self.assertEqual(ledger_rows(self.state, "SELECT booking_id, state FROM bookings"), [(writes[0], "intent")])
        self.assertEqual(self.gate_checks(s, "priya"), ["calendar_create", "send_hold_notice"])
        self.assert_the_owner_is_told_why()
        self.assert_a_clean_hold(s, "priya")
        self.assertEqual((s.handled, s.held, s.bookings), (0, 1, 0))
