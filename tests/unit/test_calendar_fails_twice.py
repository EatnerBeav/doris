"""The calendar fails twice: one retry, then a hold that leaves nothing of hers unsaid.

The demo stages one calendar timeout on Marcus's pick (sandbox/inbox/facts.json, "timeout-once"):
she waits, retries, and books. These tests make the retry fail too, at each step up to and
including the write: her read, the gate's own re-read, and the write itself. Each runs the real
loop over a copy of the demo sandbox holding only the inbox files it needs, on throwaway state,
and pins what is left behind: nothing booked, nothing mailed to the prospect, one notice to the
owner, every attempt on a receipt chain that verifies, and 0 human approvals. Where another email
waits behind the failed one, it is still handled.

The second half is the calendar failing once her write has gone out. A read-back that cannot be
finished, or is not clean, takes her event off again (through the gate, confirmed by a re-read)
and holds as before, so "nothing booked" stays true. When she cannot show her event off the
calendar, or her write got no answer at all, the hold is the one whose notice tells the owner her
event may still be on his calendar; her ledger says unconfirmed, and no later run calls it
written or reports it as removed by him. A kill part way is picked up by its booking ID.
"""

import json
import os
from unittest import mock

from doris import ledger as ledger_mod
from doris import loop, receipts
from doris.adapters import sandbox as sandbox_mod
from doris.shapes import CalendarError, CalendarTimeout
from tests.unit.test_restart import OWNER, Restart

PRIYA = "priya@northwind.example"
MARCUS = "marcus@brightlane.example"
REQUEST = "01-priya-request.eml"            # one clear time: she books it directly
OFFERED = "02-marcus-request.eml"           # no clear time: she offers times
PICK = "07-marcus-pick.eml"                 # Marcus picks one: the email the demo's timeout is staged on
QUICK = "0.01"                              # seconds a staged timeout waits here (the demo's is 1.5)
# the one notice phrase that names her event (decision 153), and the reason on its held line
MAY_BE_THERE = "the calendar stopped answering after I booked; my event may still be on your calendar"
UNCONFIRMED = ("Held: her write went to the calendar and she could not confirm her event is off it; "
               "the notice says it may still be there.")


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


def fails(method, *which):
    """One call of the sandbox calendar (query, get or delete), refusing these calls of the test
    (1 is its first); with none named, every call."""
    real, asked = getattr(sandbox_mod.SandboxCalendar, method), []

    def call(cal, *args):
        asked.append(args)
        if not which or len(asked) in which:
            raise CalendarError("503 from the calendar server")
        return real(cal, *args)

    return mock.patch.object(sandbox_mod.SandboxCalendar, method, call)


def reads_fail(*which):
    """The sandbox calendar's read, refusing these calls of the run (1 is its first read)."""
    return fails("query", *which)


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

    def assert_held(self, s, who, code, why, retried=True, recovered=False, errors=0):
        """The record of the hold: one held line with its reason in words, the message closed in her
        ledger, one notice counted, no error, nobody's approval, and a finished chain that verifies."""
        (held,) = [l for l in self.lines(s, who) if l["kind"] == "held"]
        self.assertEqual(held["payload"]["outcome"], "hold:" + code)
        self.assertEqual((held["payload"]["retried"], held["payload"]["recovered"]), (retried, recovered))
        self.assertEqual(held["why"]["code"], "hold." + code)
        self.assertEqual(held["why"]["text"], why)
        self.assertEqual(unprocessed(self.state), [])
        self.assertEqual((s.errors, s.human_approvals, s.halted, s.hold_notices), (errors, 0, None, 1))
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

    def booking(self):
        """Her one booking in her ledger: (booking ID, state)."""
        ((bid, state),) = ledger_rows(self.state, "SELECT booking_id, state FROM bookings")
        return bid, state

    def asked_about(self, s, bid):
        """Every calendar call of the run that names this booking ID, whatever it was made for."""
        return [l["payload"]["call"] for l in receipts.read_lines(s.receipts_path)
                if l["kind"] == "called" and l["payload"].get("target") == bid]

    def assert_her_event_may_be_there(self, s, who):
        """The hold for an event she cannot show off the calendar: her ledger says unconfirmed, the
        prospect gets nothing, and the one notice tells the owner the event may still be there."""
        self.assertEqual(self.closing(s, who), ["hold:event_unconfirmed"])
        self.assertEqual(self.booking()[1], "unconfirmed")
        self.assertEqual(self.mailed(PRIYA), [])
        self.assert_the_owner_is_told(MAY_BE_THERE)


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
        self.assertEqual((len(tried), len(set(tried))), (2, 1))      # two writes under one booking ID, never a third
        # Neither was found when she looked, but a write with no answer can still land. So her
        # ledger says unconfirmed, not "never written", and the notice tells the owner.
        self.assertEqual(self.events(), [])
        self.assertEqual(self.booking(), (tried[0], "unconfirmed"))
        self.assertEqual(self.gate_checks(s, "priya"), ["calendar_create", "send_hold_notice"])
        self.assert_her_event_may_be_there(s, "priya")
        self.assert_held(s, "priya", "event_unconfirmed", UNCONFIRMED)
        self.assert_the_next_email_is_handled(s)
        self.assertEqual((s.handled, s.held, s.bookings), (1, 1, 0))

    def test_a_write_that_lands_after_she_looked_is_what_the_notice_said_and_stays_so(self):
        landed = {}

        def no_answer(cal, booking_id, ics_bytes):
            landed[booking_id] = ics_bytes
            raise CalendarTimeout("no answer from the calendar server")

        with mock.patch.object(sandbox_mod.SandboxCalendar, "create_only", no_answer):
            s = self.run_once()
        self.assert_her_event_may_be_there(s, "priya")
        ((bid, ics_bytes),) = landed.items()
        with open(os.path.join(self.root, "calendar", bid + ".ics"), "wb") as fh:
            fh.write(ics_bytes)                                      # the write she gave up on lands now
        before = [(t, m["Message-ID"]) for t, m in self.sent()]
        s2 = self.run_once()
        # the owner was told it might be there; her ledger never calls it written behind his back
        self.assertEqual(self.booking(), (bid, "unconfirmed"))
        self.assertEqual(self.asked_about(s2, bid), [])
        self.assertEqual(self.lines(s2, "priya"), [])
        self.assertEqual([(t, m["Message-ID"]) for t, m in self.sent()], before)
        self.assertTrue(s2.verify_ok)

    def test_the_sandboxs_own_lookup_fault_leaves_her_event_and_the_notice_says_so(self):
        # "lookup-fails", one of the sandbox calendar's staged faults (adapters/sandbox.py, set per email
        # in inbox/facts.json): her write lands, its answer is lost, and the lookup by her booking ID
        # then fails twice.
        stage(self.root, REQUEST, fault="lookup-fails", fault_seconds=QUICK)
        s = self.run_once()
        self.assertEqual(self.calendar_calls(s, "priya"),
                         [("calendar_query", 1, "ok"), ("calendar_query", 1, "ok"),
                          ("calendar_create", 1, "timeout"),
                          ("calendar_get", 1, "failed"), ("calendar_get", 2, "failed")])
        self.assertEqual(len(self.events()), 1, self.events())       # her event is on the calendar
        self.assert_her_event_may_be_there(s, "priya")
        self.assert_held(s, "priya", "event_unconfirmed", UNCONFIRMED)
        self.assert_the_next_email_is_handled(s)
        bid = self.booking()[0]
        s2 = self.run_once()                                         # a later run, the calendar answering
        self.assertEqual(self.booking(), (bid, "unconfirmed"))       # before this rule: "written", with no word
        self.assertEqual(self.asked_about(s2, bid), [])
        self.assertEqual(self.mailed(OWNER).count("S1"), 1)

    def test_refused_twice_she_holds_without_a_third_try(self):
        s, tried = self.writes_that(CalendarError("507 from the calendar server"))
        self.assertEqual(self.calendar_calls(s, "priya"),
                         [("calendar_query", 1, "ok"), ("calendar_query", 1, "ok"),
                          ("calendar_create", 1, "failed"), ("calendar_create", 2, "failed")])
        self.held_with_nothing_written(s, tried)


class TheReadBackCannotBeFinished(CalendarDown):
    """The calendar takes her write and then stops answering: the read-back fails twice. Her event
    comes off again, through the gate, and the hold is the one it always was, now with nothing of
    hers left on the calendar. When she cannot show it off, the notice says it may still be there."""
    names = (REQUEST, OFFERED)
    WRITTEN = [("calendar_query", 1, "ok"), ("calendar_query", 1, "ok"),      # her read, the gate's re-read
               ("calendar_create", 1, "ok")]                                   # the calendar takes her write

    def assert_taken_off_through_the_gate(self, s):
        """Her delete was a gate decision of its own, for her own booking, and it left nothing behind."""
        self.assertEqual(self.gate_checks(s, "priya"), ["calendar_create", "calendar_delete", "send_hold_notice"])
        (delete,) = [l["payload"] for l in self.lines(s, "priya")
                     if l["kind"] == "checked" and l["payload"]["action"] == "calendar_delete"]
        self.assertEqual((delete["passed"], delete["booking_id"]), (True, self.booking()[0]))
        self.assertEqual(self.events(), [])
        self.assertEqual(self.booking()[1], "withdrawn")
        self.assertEqual(self.mailed(PRIYA), [])
        self.assertEqual((s.handled, s.held, s.bookings), (1, 1, 0))

    def test_her_event_comes_off_again_and_nothing_is_left_booked(self):
        with reads_fail(3, 4):                  # the read-back's re-read of her span, and its one retry
            s = self.run_once()
        self.assertEqual(self.calendar_calls(s, "priya"), self.WRITTEN + [
            ("calendar_get", 1, "ok"),                                         # her event, as she wrote it
            ("calendar_query", 1, "failed"), ("calendar_query", 2, "failed"),  # its span: refused twice
            ("calendar_delete", 1, "ok"), ("calendar_get", 1, "ok")])          # hers comes off; a re-read shows it gone
        self.assert_taken_off_through_the_gate(s)
        self.assertEqual(self.closing(s, "priya"), ["hold:calendar_down"])
        self.assert_the_owner_is_told()
        self.assert_the_calendar_hold(s, "priya")
        self.assert_the_next_email_is_handled(s)

    def test_her_own_lookup_failing_twice_ends_the_same_way(self):
        with fails("get", 1, 2):                # the read-back's lookup by her booking ID, and its one retry
            s = self.run_once()
        self.assertEqual(self.calendar_calls(s, "priya"), self.WRITTEN + [
            ("calendar_get", 1, "failed"), ("calendar_get", 2, "failed"),
            ("calendar_delete", 1, "ok"), ("calendar_get", 1, "ok")])
        self.assert_taken_off_through_the_gate(s)
        self.assertEqual(self.closing(s, "priya"), ["hold:unknown_result"])
        self.assert_the_owner_is_told()
        self.assert_held(s, "priya", "unknown_result", "Held: a write's result is unknown and the lookup failed.")
        self.assert_the_next_email_is_handled(s)

    def test_a_delete_the_calendar_refuses_twice_is_held_with_the_notice_that_names_her_event(self):
        with reads_fail(3, 4), fails("delete"):
            s = self.run_once()
        self.assertEqual(self.calendar_calls(s, "priya"), self.WRITTEN + [
            ("calendar_get", 1, "ok"),
            ("calendar_query", 1, "failed"), ("calendar_query", 2, "failed"),
            ("calendar_delete", 1, "failed"), ("calendar_delete", 2, "failed")])   # one retry, never a third
        self.assertEqual(len(self.events()), 1, self.events())       # her event is still on the calendar
        self.assert_her_event_may_be_there(s, "priya")
        self.assert_held(s, "priya", "event_unconfirmed", UNCONFIRMED)
        self.assert_the_next_email_is_handled(s)
        self.assertEqual((s.handled, s.held, s.bookings), (1, 1, 0))

    def test_a_delete_she_cannot_confirm_is_held_the_same_way(self):
        # her delete is answered, but the re-read that would show her event gone fails twice
        with reads_fail(3, 4), fails("get", 2, 3):
            s = self.run_once()
        self.assertEqual(self.calendar_calls(s, "priya"), self.WRITTEN + [
            ("calendar_get", 1, "ok"),
            ("calendar_query", 1, "failed"), ("calendar_query", 2, "failed"),
            ("calendar_delete", 1, "ok"), ("calendar_get", 1, "failed"), ("calendar_get", 2, "failed")])
        self.assert_her_event_may_be_there(s, "priya")               # "may": she never saw it gone
        self.assert_held(s, "priya", "event_unconfirmed", UNCONFIRMED)
        self.assert_the_next_email_is_handled(s)

    def test_later_runs_leave_it_as_the_notice_said_and_never_call_it_his_doing(self):
        with reads_fail(3, 4), fails("delete"):
            self.run_once()
        bid = self.booking()[0]
        before = [(t, m["Message-ID"]) for t, m in self.sent()]
        s2 = self.run_once()                                         # the calendar is back
        self.assertEqual(self.lines(s2, "priya"), [])                # a held email is never read again (ruling 8)
        self.assertEqual(self.asked_about(s2, bid), [])              # nor is her event looked up and called written
        self.assertEqual(self.booking(), (bid, "unconfirmed"))
        self.assertEqual(len(self.events()), 1)
        # the owner, told it may be there, takes it off himself: ruling 17 never reads an event she
        # was not sure of, so no second notice says "you removed this booking"
        os.remove(os.path.join(self.root, "calendar", bid + ".ics"))
        s3 = self.restart_at("2026-12-02T00:00:00Z")
        self.assertEqual([l for l in receipts.read_lines(s3.receipts_path) if bid in l["subject"]], [])
        self.assertEqual(self.booking(), (bid, "unconfirmed"))
        self.assertEqual([(t, m["Message-ID"]) for t, m in self.sent()], before)
        self.assertTrue(s2.verify_ok and s3.verify_ok)


class TheReadBackIsNotClean(CalendarDown):
    """The calendar answers the read-back, and what it shows is not her event as she wrote it. The
    same rule: nothing is confirmed, her event comes off again, the email is held."""
    names = (REQUEST, OFFERED)

    def run_with_her_event(self, changed):
        """Run with the calendar taking her write and then changing it: changed(path of her event)."""
        real = sandbox_mod.SandboxCalendar.create_only

        def create_only(cal, booking_id, ics_bytes):
            real(cal, booking_id, ics_bytes)
            changed(cal._path(booking_id))

        with mock.patch.object(sandbox_mod.SandboxCalendar, "create_only", create_only):
            return self.run_once()

    def test_an_event_that_comes_back_other_than_she_wrote_it_is_taken_off_and_held(self):
        def tentative(path):
            with open(path, "rb") as fh:
                stored = fh.read()
            with open(path, "wb") as fh:
                fh.write(stored.replace(b"STATUS:CONFIRMED", b"STATUS:TENTATIVE"))

        s = self.run_with_her_event(tentative)
        self.assertEqual(self.calendar_calls(s, "priya")[3:],
                         [("calendar_get", 1, "ok"), ("calendar_query", 1, "ok"),   # read back: not as she wrote it
                          ("calendar_delete", 1, "ok"), ("calendar_get", 1, "ok")])
        self.assertEqual(self.events(), [])
        self.assertEqual(self.booking()[1], "withdrawn")
        self.assertEqual(self.closing(s, "priya"), ["hold:internal_error"])
        self.assertEqual(self.mailed(PRIYA), [])
        errors = [l["payload"] for l in receipts.read_lines(s.receipts_path) if l["kind"] == "error"]
        self.assertEqual([(x["step"], x["booking_id"]) for x in errors], [("readback", self.booking()[0])])
        self.assert_the_owner_is_told("not something I handle, or I wasn't sure")
        self.assert_held(s, "priya", "internal_error",
                         "Held: an unexpected error stopped her part way; the error line before this names it.",
                         retried=False, errors=1)
        self.assert_the_next_email_is_handled(s)

    def test_an_event_that_is_not_there_is_held_and_never_reported_as_removed_by_the_owner(self):
        s = self.run_with_her_event(os.remove)
        self.assertEqual(self.calendar_calls(s, "priya")[3:],
                         [("calendar_get", 1, "ok"), ("calendar_query", 1, "ok"),   # read back: not there
                          ("calendar_delete", 1, "ok"), ("calendar_get", 1, "ok")])
        self.assertEqual(self.events(), [])
        self.assertEqual(self.booking()[1], "withdrawn")             # not "written": ruling 17 never reads it
        self.assertEqual(self.closing(s, "priya"), ["hold:unknown_result"])
        self.assertEqual(self.mailed(PRIYA), [])
        # her clock steps on to Marcus's email, and ruling 17 runs in that cycle: still one notice
        self.assert_the_owner_is_told()
        self.assert_held(s, "priya", "unknown_result", "Held: a write's result is unknown and the lookup failed.",
                         retried=False)
        self.assert_the_next_email_is_handled(s)


class AnErrorAfterHerWrite(CalendarDown):
    """Not the calendar failing: a bug of her own part way, after her write. The message is held as
    any unexpected error is (Contract 7), and the same rule covers her event: nothing ahead will read
    it back, so it comes off again first, or the notice names it."""
    names = (REQUEST, OFFERED)
    ERROR = "Held: an unexpected error stopped her part way; the error line before this names it."

    def the_read_back_breaks(self):
        def broken(run, e, bid, slot):
            raise RuntimeError("a bug in the read-back")
        return mock.patch.object(loop._Run, "readback", broken)

    def error_steps(self, s):
        return [l["payload"]["step"] for l in receipts.read_lines(s.receipts_path) if l["kind"] == "error"]

    def test_her_event_comes_off_again_and_the_message_is_held_as_the_error_it_was(self):
        with self.the_read_back_breaks():
            s = self.run_once()
        self.assertEqual(self.error_steps(s), ["handle"])
        self.assertEqual(self.calendar_calls(s, "priya")[2:],
                         [("calendar_create", 1, "ok"), ("calendar_delete", 1, "ok"), ("calendar_get", 1, "ok")])
        self.assertEqual(self.gate_checks(s, "priya"), ["calendar_create", "calendar_delete", "send_hold_notice"])
        self.assertEqual(self.events(), [])
        self.assertEqual(self.booking()[1], "withdrawn")
        self.assertEqual(self.closing(s, "priya"), ["hold:internal_error"])
        self.assertEqual(self.mailed(PRIYA), [])
        self.assert_the_owner_is_told("not something I handle, or I wasn't sure")
        self.assert_held(s, "priya", "internal_error", self.ERROR, retried=False, errors=1)
        self.assert_the_next_email_is_handled(s)

    def test_a_delete_the_calendar_refuses_then_is_held_with_the_notice_that_names_her_event(self):
        with self.the_read_back_breaks(), fails("delete"):
            s = self.run_once()
        self.assertEqual(self.error_steps(s), ["handle"])
        self.assertEqual(len(self.events()), 1, self.events())
        self.assert_her_event_may_be_there(s, "priya")
        self.assert_held(s, "priya", "event_unconfirmed", UNCONFIRMED, errors=1)
        self.assert_the_next_email_is_handled(s)

    def test_a_second_error_while_taking_it_off_still_names_her_event(self):
        def broken(run, e, bid):
            raise RuntimeError("a bug in the removal")

        with reads_fail(3, 4), mock.patch.object(loop._Run, "remove", broken):
            s = self.run_once()
        # the read-back could not be finished, her removal broke, and the try after that broke too
        self.assertEqual(self.error_steps(s), ["handle", "handle"])
        self.assertEqual(len(self.events()), 1, self.events())
        self.assert_her_event_may_be_there(s, "priya")
        self.assert_held(s, "priya", "event_unconfirmed", UNCONFIRMED, errors=2)
        self.assert_the_next_email_is_handled(s)

    def test_an_error_inside_her_write_once_it_landed_takes_her_event_off_again(self):
        real = sandbox_mod.SandboxCalendar.create_only

        def lands_then_breaks(cal, booking_id, ics_bytes):
            real(cal, booking_id, ics_bytes)
            raise RuntimeError("a bug in the adapter")

        with mock.patch.object(sandbox_mod.SandboxCalendar, "create_only", lands_then_breaks):
            s = self.run_once()
        self.assertEqual(self.error_steps(s), ["handle"])
        self.assertEqual(self.events(), [])
        self.assertEqual(self.booking()[1], "withdrawn")
        self.assertEqual(self.closing(s, "priya"), ["hold:internal_error"])
        self.assertEqual(self.mailed(PRIYA), [])
        self.assert_held(s, "priya", "internal_error", self.ERROR, retried=False, errors=1)

    def test_an_error_before_any_write_is_held_as_before_with_nothing_asked_of_the_calendar_again(self):
        def broken(run, e, bid, event):
            raise RuntimeError("a bug before the write")

        with mock.patch.object(loop._Run, "create", broken):
            s = self.run_once()
        self.assertEqual(self.error_steps(s), ["handle"])
        self.assertEqual(self.calendar_calls(s, "priya"), [("calendar_query", 1, "ok"), ("calendar_query", 1, "ok")])
        self.assertEqual(self.events(), [])
        self.assertEqual(self.booking()[1], "intent")
        self.assertEqual(self.closing(s, "priya"), ["hold:internal_error"])
        self.assert_held(s, "priya", "internal_error", self.ERROR, retried=False, errors=1)


class AKillPartWay(CalendarDown):
    """Ruling 8: a kill once her write is on its way, then a run on the same ledger. Her booking is
    looked up by its ID first, never made twice, and never left standing unsaid: when that lookup
    fails twice too, the notice says her event may be there unless her ledger shows it was off."""
    names = (REQUEST,)

    def state_is(self, state):
        return lambda: self.assertEqual(self.booking()[1], state)

    def goes_down(self, method, first=None):
        """between() for crash_then_run: while she is down the calendar stops answering this call
        ("get": a lookup by booking ID; "query": a read of a span). first, if given, is checked
        before that."""
        down = fails(method)

        def between():
            if first is not None:
                first()
            down.start()
            self.addCleanup(down.stop)
        return between

    def the_lookup_goes_down(self, first=None):
        return self.goes_down("get", first)

    def assert_booked_once(self, s2):
        self.assertEqual(self.closing(s2, "priya"), ["book"])
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])
        self.assertEqual(len(self.events()), 1, self.events())
        self.assertEqual(self.booking()[1], "confirmed")
        self.assertEqual(self.mailed(OWNER), ["T1"])                 # his blind copy; no hold notice
        self.assertTrue(s2.verify_ok)

    def test_killed_in_her_delete_the_next_run_reads_her_event_back_and_confirms_it(self):
        with reads_fail(3, 4):
            s2 = self.crash_then_run(sandbox_mod.SandboxCalendar, "delete", lambda *a, **k: True,
                                     between=self.state_is("unconfirmed"))    # her ledger first (A3)
        # the kill came before her delete landed and the calendar answers now: read back clean, T1 once
        self.assertEqual([c for c in self.asked_about(s2, self.booking()[0]) if c != "calendar_get"], [])
        self.assert_booked_once(s2)

    def test_killed_after_it_came_off_before_the_hold_was_written_down_the_next_run_books_it_afresh(self):
        with reads_fail(3, 4):
            s2 = self.crash_then_run(ledger_mod.Ledger, "record_hold", lambda *a, **k: True,
                                     between=self.state_is("withdrawn"))
        self.assertEqual(self.asked_about(s2, self.booking()[0]),
                         ["calendar_get", "calendar_create", "calendar_get"])  # looked up, written once, read back
        self.assert_booked_once(s2)

    def test_killed_after_it_was_confirmed_a_read_back_that_fails_at_the_restart_takes_it_off_again(self):
        # read back clean, then the kill before her reply: nobody was told, and the run after has to
        # read it back itself (G15) before any confirmation. It cannot, so her event comes off
        s2 = self.crash_then_run(loop._Run, "reply", lambda *a, **k: True,
                                 between=self.goes_down("query", self.state_is("confirmed")))
        self.assertEqual(self.events(), [])
        self.assertEqual(self.booking()[1], "withdrawn")
        self.assertEqual(self.closing(s2, "priya"), ["hold:calendar_down"])
        self.assertEqual(self.mailed(PRIYA), [])
        self.assert_the_owner_is_told()
        self.assert_held(s2, "priya", "calendar_down", "Held: the calendar didn't answer twice.", recovered=True)

    def test_killed_after_her_write_an_error_at_the_restart_before_anything_is_read_takes_it_off(self):
        def broken(run, e):
            raise RuntimeError("a bug in the classifier")

        breaks = mock.patch.object(loop._Run, "classify", broken)

        def between():
            self.state_is("written")()
            breaks.start()
            self.addCleanup(breaks.stop)

        s2 = self.crash_then_run(loop._Run, "readback", lambda *a, **k: True, between=between)
        # no facts were worked out for this reading, and the gate still passes her own delete (G14)
        self.assertEqual(self.gate_checks(s2, "priya"), ["calendar_delete", "send_hold_notice"])
        self.assertEqual(self.events(), [])
        self.assertEqual(self.booking()[1], "withdrawn")
        self.assertEqual(self.closing(s2, "priya"), ["hold:internal_error"])
        self.assertEqual(self.mailed(PRIYA), [])
        self.assert_the_owner_is_told("not something I handle, or I wasn't sure")

    def test_killed_after_her_write_with_the_calendar_down_at_the_restart_the_notice_names_her_event(self):
        s2 = self.crash_then_run(loop._Run, "readback", lambda *a, **k: True,
                                 between=self.the_lookup_goes_down(self.state_is("written")))
        self.assertEqual(len(self.events()), 1, self.events())       # written before the kill, never read back
        self.assert_her_event_may_be_there(s2, "priya")
        self.assert_held(s2, "priya", "event_unconfirmed", UNCONFIRMED, recovered=True)

    def test_killed_inside_her_write_with_the_calendar_down_at_the_restart_the_notice_says_it_may_be_there(self):
        s2 = self.crash_then_run(sandbox_mod.SandboxCalendar, "create_only", lambda *a, **k: True,
                                 between=self.the_lookup_goes_down(self.state_is("intent")))
        # here the kill came before her write landed, but she cannot look it up to know that: "may"
        self.assertEqual(self.events(), [])
        self.assert_her_event_may_be_there(s2, "priya")
        self.assert_held(s2, "priya", "event_unconfirmed", UNCONFIRMED, recovered=True)

    def test_killed_after_it_came_off_with_the_calendar_down_at_the_restart_it_is_the_plain_calendar_hold(self):
        with reads_fail(3, 4):
            s2 = self.crash_then_run(ledger_mod.Ledger, "record_hold", lambda *a, **k: True,
                                     between=self.the_lookup_goes_down(self.state_is("withdrawn")))
        # her ledger shows a re-read found her event gone before the kill: nothing of hers to name
        self.assertEqual(self.events(), [])
        self.assertEqual(self.booking()[1], "withdrawn")
        self.assertEqual(self.closing(s2, "priya"), ["hold:unknown_result"])
        self.assertEqual(self.mailed(PRIYA), [])
        self.assert_the_owner_is_told()
        self.assert_held(s2, "priya", "unknown_result", "Held: a write's result is unknown and the lookup failed.",
                         recovered=True)
