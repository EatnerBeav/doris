"""A move to one clear time (ruling 7 as amended, decision 114): that time is booked first, then her
old booking comes off, and one reply (T5) says both. Any other move is a cancel plus a fresh offer
(T18), the sender's own time first if it is available once hers is off.

Each test runs the real loop on a small copy of the demo sandbox: Priya's request (booked, T1), then
her "could we move to Thursday December 3 at 4:00 PM Central instead?". What is checked is what the
prospect, the calendar, her ledger and her receipts end up with, and the same again after a kill at
each step of the move (ruling 8: nothing twice, never booked again blind).
"""

import contextlib
import datetime
import json
import os
import types
import unittest
from unittest import mock

from doris import compose
from doris import ledger as ledger_mod
from doris import loop, receipts
from doris.adapters import sandbox as sandbox_mod
from doris.shapes import CalendarError
from tests.unit.test_restart import DORIS, OWNER, Crash, Restart, add, edit, owner_busy

UTC = datetime.timezone.utc
PRIYA = "priya@northwind.example"
REQUEST, MOVE = "01-priya-request.eml", "08-priya-move.eml"
ROOT_KEY = "20261201.0802.priya.quick-call@northwind.example"
MOVE_KEY = "20261201.1005.priya.move@northwind.example"
ASKED = b"Could we move to Thursday December 3 at 4:00 PM Central instead?"
OLD, NEW = "20261202T190000Z", "20261203T220000Z"       # Wed 11:00 AM Pacific, then Thu 2:00 PM Pacific
FRI = "20261204T190000Z"
STAMP = "%Y%m%dT%H%M%SZ"
# the one notice phrase that names her event (decision 153)
MAY_BE_THERE = "the calendar stopped answering after I booked; my event may still be on your calendar"


def set_facts(root, name, **facts):
    """The facts of one inbox file of a mini sandbox (a staged fault, say), replaced."""
    path = os.path.join(root, "inbox", "facts.json")
    with open(path, encoding="utf-8") as fh:
        known = json.load(fh)
    known[name] = facts
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(known, fh)


def ask(root, text):
    """Priya's move mail asks for this instead."""
    edit(root, MOVE, lambda raw: raw.replace(ASKED, text))


def from_priya(mid, date, answers, text):
    """A later mail from Priya on her thread, in reply to the message named. date None: no Date header."""
    return ("From: Priya Raman <priya@northwind.example>\r\n"
            "To: Doris <doris.htm@fastmail.com>\r\n"
            "Subject: Re: Quick call this week?\r\n"
            "%s"
            "Message-ID: <%s>\r\n"
            "In-Reply-To: %s\r\n"
            "References: <%s> %s\r\n"
            "MIME-Version: 1.0\r\n"
            "Content-Type: text/plain; charset=\"utf-8\"\r\n"
            "Content-Transfer-Encoding: 7bit\r\n\r\n"
            "%s\r\n" % ("Date: %s\r\n" % date if date else "", mid, answers, ROOT_KEY, answers, text)).encode("ascii")


@contextlib.contextmanager
def the_new_events_read_back_cannot_be_finished():
    """The first time her event at the new time is written, the calendar's next two reads are
    refused: the span re-read of its read-back fails, then its one retry. Everything else answers,
    a later write of it and its read-back included."""
    real_create, real_query = sandbox_mod.SandboxCalendar.create_only, sandbox_mod.SandboxCalendar.query
    written, refused = [], []

    def create_only(cal, booking_id, ics):
        real_create(cal, booking_id, ics)
        if b"DTSTART:" + NEW.encode("ascii") in ics and not written:
            written.append(booking_id)
            refused.extend((1, 2))

    def query(cal, *args):
        if refused:
            refused.pop()
            raise CalendarError("503 from the calendar server")
        return real_query(cal, *args)

    with mock.patch.object(sandbox_mod.SandboxCalendar, "create_only", create_only), \
            mock.patch.object(sandbox_mod.SandboxCalendar, "query", query):
        yield


def her_delete_is_refused():
    def delete(cal, booking_id):
        raise CalendarError("503 from the calendar server")
    return mock.patch.object(sandbox_mod.SandboxCalendar, "delete", delete)


class Move(Restart):
    names = (REQUEST, MOVE)

    def ledger(self):
        led = ledger_mod.Ledger(os.path.join(self.state, "ledger.sqlite"))
        self.addCleanup(led.close)
        return led

    def bookings(self):
        """Every booking in her ledger, oldest first: (start, state)."""
        led = self.ledger()
        return [(b["slot"].start_utc.strftime(STAMP), b["state"])
                for b in (led._booking(r) for r in led._all("SELECT * FROM bookings ORDER BY rowid"))]

    def booking_id(self, start):
        led = self.ledger()
        (bid,) = [b["booking_id"] for b in (led._booking(r) for r in led._all("SELECT * FROM bookings"))
                  if b["slot"].start_utc.strftime(STAMP) == start]
        return bid

    def on_calendar(self):
        """The start of each of her events on the calendar, soonest first."""
        cal, out = os.path.join(self.root, "calendar"), []
        for name in self.events():
            with open(os.path.join(cal, name), "rb") as fh:
                lines = fh.read().decode("ascii").split("\r\n")
            out.append(next(l for l in lines if l.startswith("DTSTART")).split(":", 1)[1])
        return sorted(out)

    def writes(self, summary, who="priya.move"):
        """Her calendar creates and deletes for one message, in order: (call, the event's start)."""
        led = self.ledger()
        starts = dict((b["booking_id"], b["slot"].start_utc.strftime(STAMP))
                      for b in (led._booking(r) for r in led._all("SELECT * FROM bookings")))
        return [(l["payload"]["call"], starts.get(l["payload"]["target"], l["payload"]["target"]))
                for l in receipts.read_lines(summary.receipts_path)
                if l["kind"] == "called" and l["payload"]["call"] in ("calendar_create", "calendar_delete")
                and who in l["subject"]]

    def closing_line(self, summary, who="priya.move"):
        (line,) = [l for l in receipts.read_lines(summary.receipts_path)
                   if l["kind"] in ("decided", "held") and "outcome" in l["payload"] and who in l["subject"]]
        return line

    def follow_ups(self):
        """Every follow-up in her ledger, oldest first: (kind, its booking's start, state, outcome)."""
        led = self.ledger()
        starts = dict((b["booking_id"], b["slot"].start_utc.strftime(STAMP))
                      for b in (led._booking(r) for r in led._all("SELECT * FROM bookings")))
        return [(r["kind"], starts.get(r["booking_id"]), r["state"], r["outcome"])
                for r in led._all("SELECT * FROM followups ORDER BY id")]

    def owner_removes(self, start):
        """between() for crash_then_run: while she is down the owner deletes her event at this start."""
        cal = os.path.join(self.root, "calendar")

        def remove():
            for name in self.events():
                with open(os.path.join(cal, name), "rb") as fh:
                    found = b"DTSTART:" + start.encode("ascii") in fh.read()
                if found:
                    os.remove(os.path.join(cal, name))
        return remove

    def assert_moved_once(self, summary):
        """Priya has one T1 and one T5, the calendar holds the new time alone, and her ledger agrees."""
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T5"])
        self.assertEqual(self.on_calendar(), [NEW])
        self.assertEqual(self.bookings(), [(OLD, "cancelled"), (NEW, "confirmed")])
        self.assertEqual(self.closing(summary, "priya.move"), ["move"])
        self.assertEqual(self.offers(), 0)


class MoveToOneClearTime(Move):
    def test_the_new_time_is_booked_first_then_hers_comes_off_and_one_reply_says_both(self):
        s = self.run_once()
        self.assert_moved_once(s)
        self.assertEqual(self.writes(s), [("calendar_create", NEW), ("calendar_delete", OLD)])

    def test_the_reply_is_t5_with_both_times_and_the_new_times_calendar_file(self):
        self.run_once()
        (_, m) = self.sent(PRIYA)[1]
        body = m.get_body(preferencelist=("plain",)).get_content().replace("\r\n", "\n")
        self.assertTrue(body.startswith(
            "Done. Your call with Shane has moved from Wed Dec 2, 1:00 PM Central (11:00 AM Pacific) to "
            "Thu Dec 3, 4:00 PM Central (2:00 PM Pacific), 30 min.\nThe updated calendar file is attached.\n"), body)
        files = [p.get_content() for p in m.iter_attachments()]
        self.assertEqual(len(files), 1)
        ics = files[0] if isinstance(files[0], str) else files[0].decode("ascii")
        self.assertIn("METHOD:PUBLISH", ics)
        self.assertIn("UID:" + self.booking_id(NEW), ics)
        self.assertIn("DTSTART:" + NEW, ics)
        self.assertIn("STATUS:CONFIRMED", ics)
        self.assertNotIn(self.booking_id(OLD), ics)

    def test_the_closing_line_names_both_bookings_and_the_new_ones_check_is_filed(self):
        s = self.run_once()
        line = self.closing_line(s)
        p = line["payload"]
        self.assertEqual((p["outcome"], p["template"]), ("move", "T5"))
        self.assertEqual((p["booking_id"], p["moved_from"]), (self.booking_id(NEW), self.booking_id(OLD)))
        self.assertEqual(line["why"]["code"], "policy.move_book_first")
        self.assertEqual((p["follow_up"]["kind"], p["follow_up"]["booking_id"]),
                         ("booking_check", self.booking_id(NEW)))
        # the old booking's check closes at her sweep (she took it off herself); the new one's stays open
        self.assertEqual(self.follow_ups(), [("booking_check", OLD, "done", "cancelled"),
                                             ("booking_check", NEW, "open", None)])

    def test_the_gate_reads_the_move_before_the_write_and_before_the_reply(self):
        s = self.run_once()
        checked = [l["payload"] for l in receipts.read_lines(s.receipts_path)
                   if l["kind"] == "checked" and "priya.move" in l["subject"]]
        self.assertEqual([(p["action"], p["template"], p["passed"]) for p in checked],
                         [("calendar_create", "-", True), ("calendar_delete", "-", True),
                          ("send_reply", "T5", True)])
        self.assertEqual(checked[0]["checks"]["G12"], {"status": "pass", "booking": "intent", "create_only": True,
                                                       "moves": "hers"})
        self.assertEqual(checked[2]["checks"]["G15"], {"status": "pass", "readback": "clean", "booking": "confirmed",
                                                       "moved_from": "cancelled"})

    def test_a_move_keeps_the_meetings_length_and_takes_a_new_one_when_written(self):
        ask(self.root, b"Could we move to Thursday December 3 at 4:00 PM Central for 45 minutes instead?")
        self.run_once()
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T5"])
        (_, m) = self.sent(PRIYA)[1]
        self.assertIn("(2:00 PM Pacific), 45 min.", m.get_body(preferencelist=("plain",)).get_content())
        led = self.ledger()
        new = led.booking(self.booking_id(NEW))
        self.assertEqual(new["slot"].end_utc, datetime.datetime(2026, 12, 3, 22, 45, tzinfo=UTC))

    def test_a_second_move_moves_the_moved_booking(self):
        t5 = compose.new_message_id(DORIS, MOVE_KEY, "T5", 1)
        add(self.root, "08z-priya-move-again.eml", (
            "From: Priya Raman <priya@northwind.example>\r\n"
            "To: Doris <doris.htm@fastmail.com>\r\n"
            "Subject: Re: Quick call this week?\r\n"
            "Date: Tue, 01 Dec 2026 10:40:00 -0800\r\n"
            "Message-ID: <20261201.1040.priya.again@northwind.example>\r\n"
            "In-Reply-To: %s\r\n"
            "References: <%s> %s\r\n"
            "MIME-Version: 1.0\r\n"
            "Content-Type: text/plain; charset=\"utf-8\"\r\n"
            "Content-Transfer-Encoding: 7bit\r\n\r\n"
            "Sorry, one more change. Could we move to Friday December 4 at 1:00 PM Central instead?\r\n"
            % (t5, ROOT_KEY, t5)).encode("ascii"), {"forwarded": "no"})
        s = self.run_once()
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T5", "T5"])
        self.assertEqual(self.on_calendar(), [FRI])
        self.assertEqual(self.bookings(), [(OLD, "cancelled"), (NEW, "cancelled"), (FRI, "confirmed")])
        self.assertEqual(self.writes(s, "priya.again"), [("calendar_create", FRI), ("calendar_delete", NEW)])
        (_, m) = self.sent(PRIYA)[2]
        self.assertIn("has moved from Thu Dec 3, 4:00 PM Central (2:00 PM Pacific) to "
                      "Fri Dec 4, 1:00 PM Central (11:00 AM Pacific), 30 min.",
                      m.get_body(preferencelist=("plain",)).get_content())


class AChainOfMoves(Move):
    """Moves are not offers, so the two-offer limit does not bound them; the send caps do (5 replies on
    a thread in a day). The gate reads those caps before a move's new booking is written (G7), so a
    move she could not answer changes nothing: the calendar stays at her last word to the sender."""

    def test_a_move_past_the_days_replies_on_the_thread_is_held_before_the_calendar_changes(self):
        answers = MOVE_KEY
        for hhmm, day in (("1015", "Friday December 4"), ("1025", "Monday December 7"),
                          ("1035", "Tuesday December 8"), ("1045", "Wednesday December 9")):
            key = "20261201.%s.priya.again@northwind.example" % hhmm
            add(self.root, "08z-%s.eml" % hhmm, from_priya(
                key, "Tue, 01 Dec 2026 %s:%s:00 -0800" % (hhmm[:2], hhmm[2:]),
                compose.new_message_id(DORIS, answers, "T5", 1),
                "Sorry, one more change. Could we move to %s at 1:00 PM Central instead?" % day), {"forwarded": "no"})
            answers = key
        s = self.run_once()
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T5", "T5", "T5", "T5"])   # five on the thread today
        last = self.sent(PRIYA)[-1][1].get_body(preferencelist=("plain",)).get_content().splitlines()[0]
        self.assertIn("to Tue Dec 8, 1:00 PM Central", last)
        self.assertEqual(self.on_calendar(), ["20261208T190000Z"])                     # where her last word left it
        self.assertEqual(self.closing(s, "1045.priya.again"), ["hold:gate_blocked"])
        self.assertEqual(self.writes(s, "1045.priya.again"), [])
        self.assertEqual(self.bookings()[-2:], [("20261208T190000Z", "confirmed"), ("20261209T190000Z", "blocked")])
        self.assertEqual([t for t in self.templates_sent(OWNER) if t == "S1"], ["S1"])


class TheRestOfRulingSeven(Move):
    """Else cancel, then offer, their time first if free."""

    def test_a_time_another_event_holds_is_a_cancel_and_other_times(self):
        owner_busy(self.root, "owner-thu-2pm", "20261203T220000Z", "20261203T223000Z")
        s = self.run_once()
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T18"])
        self.assertEqual(self.on_calendar(), [])
        self.assertEqual(self.bookings(), [(OLD, "cancelled")])         # nothing was written down for the new time
        self.assertEqual(self.writes(s), [("calendar_delete", OLD)])
        line = self.closing_line(s)
        self.assertEqual((line["payload"]["outcome"], line["payload"]["template"]), ("move", "T18"))
        self.assertEqual(line["why"]["code"], "policy.move_conflict")
        self.assertIn("(overlap)", line["why"]["text"])
        (_, m) = self.sent(PRIYA)[1]
        self.assertNotIn("Thu Dec 3, 4:00 PM Central", m.get_body(preferencelist=("plain",)).get_content())

    def test_a_time_only_her_own_booking_is_in_the_way_of_is_offered_first(self):
        # 1:15 PM Central overlaps the meeting she is moving: not free to book first, free once hers is off
        ask(self.root, b"Could we move to Wednesday December 2 at 1:15 PM Central instead?")
        s = self.run_once()
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T18"])
        self.assertEqual(self.on_calendar(), [])
        self.assertEqual(self.writes(s), [("calendar_delete", OLD)])
        self.assertEqual(self.closing_line(s)["why"]["code"], "policy.move_conflict")
        (_, m) = self.sent(PRIYA)[1]
        self.assertIn("1. Wed Dec 2, 11:15 AM Pacific (1:15 PM Central)",
                      m.get_body(preferencelist=("plain",)).get_content())

    def test_a_move_with_no_one_clear_time_is_a_cancel_and_her_times(self):
        ask(self.root, b"Something came up. Could we move our call to another day?")
        s = self.run_once()
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T18"])
        self.assertEqual(self.on_calendar(), [])
        self.assertEqual(self.writes(s), [("calendar_delete", OLD)])
        self.assertEqual(self.closing_line(s)["why"]["code"], "policy.move_cancel_offer")

    def test_her_own_times_never_include_the_time_being_moved_away_from(self):
        # only a time the sender wrote is read as if their meeting were already off; her own times are not
        ask(self.root, b"Something came up. Could we move our call to another day?")
        self.run_once()
        (_, m) = self.sent(PRIYA)[1]
        offered = [line.split(". ", 1)[1] for line in m.get_body(preferencelist=("plain",)).get_content().splitlines()
                   if line[:3] in ("1. ", "2. ", "3. ")]
        self.assertEqual(offered, ["Wed Dec 2, 11:30 AM Pacific (19:30 UTC)", "Thu Dec 3, 9:00 AM Pacific (17:00 UTC)",
                                   "Fri Dec 4, 10:00 AM Pacific (18:00 UTC)"])

    def test_an_event_that_lands_between_her_check_and_her_write_takes_the_new_one_off_again(self):
        # rulings 4 and 7: the new event is removed first, then her old booking, then other times
        set_facts(self.root, MOVE, fault="lands-between", forwarded="no")
        s = self.run_once()
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T18"])
        self.assertEqual(self.on_calendar(), [])
        self.assertEqual(self.bookings(), [(OLD, "cancelled"), (NEW, "removed")])
        self.assertEqual(self.writes(s), [("calendar_create", NEW), ("calendar_delete", NEW),
                                          ("calendar_delete", OLD)])
        line = self.closing_line(s)
        self.assertEqual(line["why"]["code"], "policy.move_conflict")
        self.assertIn("(overlap)", line["why"]["text"])
        self.assertEqual(line["payload"]["booking_id"], self.booking_id(OLD))


class TheNewEventReadBack(Move):
    """Ruling 4: after the write her event is read back, and only one exactly as she wrote it counts.
    Any other read-back with nothing else on its span takes the new event off again (through the
    gate, confirmed by a re-read) and holds, and the meeting Priya knows about stands untouched. A
    new event she cannot show off the calendar is named in the notice (decision 153)."""

    def notices(self):
        """The first line of each hold notice to the owner."""
        return [m.get_body(("plain",)).get_content().splitlines()[0] for t, m in self.sent(OWNER) if t == "S1"]

    def assert_taken_off_and_hers_stands(self, s, hold):
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])                  # no T5: nothing says it moved
        self.assertEqual(self.closing(s, "priya.move"), [hold])
        self.assertEqual(len(self.notices()), 1)
        self.assertEqual(self.on_calendar(), [OLD])                           # the meeting Priya knows stands
        self.assertEqual(self.bookings(), [(OLD, "confirmed"), (NEW, "withdrawn")])
        self.assertEqual(self.writes(s), [("calendar_create", NEW), ("calendar_delete", NEW)])
        self.assertTrue(s.verify_ok)

    def test_a_new_event_that_reads_back_other_than_she_wrote_it_comes_off_again_and_hers_stands(self):
        real = sandbox_mod.SandboxCalendar.create_only

        def written_then_changed(cal, booking_id, ics):
            real(cal, booking_id, ics)
            if b"DTSTART:" + NEW.encode("ascii") in ics:        # something alters her event on the calendar
                with open(cal._path(booking_id), "rb") as fh:
                    stored = fh.read()
                with open(cal._path(booking_id), "wb") as fh:
                    fh.write(stored.replace(b"STATUS:CONFIRMED", b"STATUS:TENTATIVE"))

        with mock.patch.object(sandbox_mod.SandboxCalendar, "create_only", written_then_changed):
            s = self.run_once()
        self.assert_taken_off_and_hers_stands(s, "hold:internal_error")
        errors = [l["payload"] for l in receipts.read_lines(s.receipts_path) if l["kind"] == "error"]
        self.assertEqual([(x["step"], x["booking_id"]) for x in errors], [("readback", self.booking_id(NEW))])

    def test_a_new_event_that_is_not_there_at_the_read_back_is_held_and_hers_stands(self):
        real = sandbox_mod.SandboxCalendar.create_only

        def written_then_gone(cal, booking_id, ics):
            real(cal, booking_id, ics)
            if b"DTSTART:" + NEW.encode("ascii") in ics:        # the write was answered, the event is not there
                os.remove(cal._path(booking_id))

        with mock.patch.object(sandbox_mod.SandboxCalendar, "create_only", written_then_gone):
            s = self.run_once()
        # her own delete and a re-read all the same: "not there" once is not yet "off the calendar"
        self.assert_taken_off_and_hers_stands(s, "hold:unknown_result")

    def test_an_error_of_her_own_at_the_read_back_takes_the_new_event_off_again_and_hers_stands(self):
        real = loop._Run.readback

        def broken(run, e, bid, slot):
            if slot.start_utc.strftime(STAMP) == NEW:
                raise RuntimeError("a bug in the read-back")
            return real(run, e, bid, slot)

        with mock.patch.object(loop._Run, "readback", broken):
            s = self.run_once()
        self.assert_taken_off_and_hers_stands(s, "hold:internal_error")
        errors = [l["payload"]["step"] for l in receipts.read_lines(s.receipts_path) if l["kind"] == "error"]
        self.assertEqual(errors, ["handle"])

    def test_a_read_back_that_cannot_be_finished_takes_the_new_event_off_again_and_hers_stands(self):
        with the_new_events_read_back_cannot_be_finished():
            s = self.run_once()
        self.assert_taken_off_and_hers_stands(s, "hold:calendar_down")
        self.assertTrue(self.notices()[0].endswith(", the calendar didn't answer twice."), self.notices())
        s2 = self.run_once()                                                   # a later run leaves it held
        self.assertEqual(self.closing(s2, "priya.move"), [])
        self.assertEqual(self.writes(s2), [])
        self.assertEqual(self.bookings(), [(OLD, "confirmed"), (NEW, "withdrawn")])

    def test_a_new_event_she_cannot_take_off_again_is_named_in_the_notice_and_hers_stands(self):
        with the_new_events_read_back_cannot_be_finished(), her_delete_is_refused():
            s = self.run_once()
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])
        self.assertEqual(self.closing(s, "priya.move"), ["hold:event_unconfirmed"])
        self.assertEqual(len(self.notices()), 1)
        self.assertTrue(self.notices()[0].endswith(", %s." % MAY_BE_THERE), self.notices())
        self.assertEqual(self.on_calendar(), [OLD, NEW])                      # both stand; he is told of hers
        self.assertEqual(self.bookings(), [(OLD, "confirmed"), (NEW, "unconfirmed")])
        self.assertEqual(self.writes(s), [("calendar_create", NEW), ("calendar_delete", NEW),
                                          ("calendar_delete", NEW)])           # her delete, and its one retry
        self.assertTrue(s.verify_ok)
        s2 = self.run_once()                                                   # the calendar answers again
        self.assertEqual(self.closing(s2, "priya.move"), [])
        self.assertEqual(self.writes(s2), [])
        self.assertEqual(self.bookings(), [(OLD, "confirmed"), (NEW, "unconfirmed")])   # never called written
        self.assertEqual(len(self.notices()), 1)


class HerDeleteRefused(Move):
    def test_refused_once_it_is_tried_once_more_and_the_move_finishes(self):
        set_facts(self.root, MOVE, fault="remove-fails-once", forwarded="no")
        s = self.run_once()
        self.assert_moved_once(s)
        self.assertTrue(self.closing_line(s)["payload"]["retried"])

    def test_refused_twice_the_thread_is_held_and_nothing_says_the_move_is_done(self):
        set_facts(self.root, MOVE, fault="remove-fails-always", forwarded="no")
        s = self.run_once()
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])                  # no T5: the old time still stands
        self.assertEqual(self.closing(s, "priya.move"), ["hold:calendar_down"])
        self.assertEqual([t for t in self.templates_sent(OWNER) if t == "S1"], ["S1"])
        self.assertEqual(self.on_calendar(), [OLD, NEW])
        self.assertEqual(self.bookings(), [(OLD, "cancelling"), (NEW, "confirmed")])
        s2 = self.run_once()                                                   # a later run leaves it held
        self.assertEqual(self.closing(s2, "priya.move"), [])
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])


class KilledPartWay(Move):
    """Ruling 8 and A3: a kill at each step of the move, then a run on the same ledger."""

    def assert_nothing_written_again(self, s2):
        self.assertEqual(self.writes(s2), [], "the restart wrote to the calendar again")

    def test_killed_before_the_new_write_landed(self):
        s2 = self.crash_then_run(sandbox_mod.SandboxCalendar, "create_only",
                                 lambda cal, booking_id, ics: b"DTSTART:" + NEW.encode("ascii") in ics)
        self.assert_moved_once(s2)
        self.assertEqual(self.writes(s2), [("calendar_create", NEW), ("calendar_delete", OLD)])

    def test_a_create_the_kill_switch_marked_unconfirmed_is_looked_up_never_made_again(self):
        real = sandbox_mod.SandboxCalendar.create_only

        def write_then_die(cal, booking_id, ics):
            real(cal, booking_id, ics)
            if b"DTSTART:" + NEW.encode("ascii") in ics:
                raise Crash("create_only")

        with mock.patch.object(sandbox_mod.SandboxCalendar, "create_only", write_then_die):
            with self.assertRaises(Crash):
                self.run_once()
        led = ledger_mod.Ledger(os.path.join(self.state, "ledger.sqlite"))
        try:
            led.set_booking_state(self.booking_id(NEW), "unconfirmed")
        finally:
            led.close()
        s2 = self.run_once()
        self.assert_moved_once(s2)
        self.assertEqual(self.writes(s2), [("calendar_delete", OLD)])

    def test_killed_after_the_new_write_before_it_was_read_back(self):
        s2 = self.crash_then_run(loop._Run, "readback",
                                 lambda run, e, bid, slot: slot.start_utc.strftime(STAMP) == NEW)
        self.assert_moved_once(s2)
        self.assertEqual(self.writes(s2), [("calendar_delete", OLD)])

    def test_killed_while_taking_the_new_event_off_again_the_next_run_finishes_the_move(self):
        # decision 153: the read-back could not be finished, so her new event was coming off. Her
        # ledger said unconfirmed before her delete (A3); the kill came before it landed
        with the_new_events_read_back_cannot_be_finished():
            s2 = self.crash_then_run(sandbox_mod.SandboxCalendar, "delete", lambda cal, booking_id: True)
        self.assert_moved_once(s2)                                   # found by its ID, read back clean
        self.assertEqual(self.writes(s2), [("calendar_delete", OLD)])

    def test_killed_after_the_new_event_came_off_before_the_hold_was_written_down_the_move_is_made_afresh(self):
        with the_new_events_read_back_cannot_be_finished():
            s2 = self.crash_then_run(ledger_mod.Ledger, "record_hold", lambda *a, **k: True)
        self.assert_moved_once(s2)                                   # looked up first: not there, one fresh try
        self.assertEqual(self.writes(s2), [("calendar_create", NEW), ("calendar_delete", OLD)])

    def test_killed_after_the_new_write_with_the_calendar_down_at_the_restart_the_notice_names_her_event(self):
        down = mock.patch.object(sandbox_mod.SandboxCalendar, "get",
                                 mock.Mock(side_effect=CalendarError("503 from the calendar server")))

        def the_calendar_goes_down():
            down.start()
            self.addCleanup(down.stop)

        s2 = self.crash_then_run(loop._Run, "readback",
                                 lambda run, e, bid, slot: slot.start_utc.strftime(STAMP) == NEW,
                                 between=the_calendar_goes_down)
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])
        self.assertEqual(self.closing(s2, "priya.move"), ["hold:event_unconfirmed"])
        (first,) = [m.get_body(("plain",)).get_content().splitlines()[0] for t, m in self.sent(OWNER) if t == "S1"]
        self.assertTrue(first.endswith(", %s." % MAY_BE_THERE), first)
        self.assertEqual(self.on_calendar(), [OLD, NEW])
        self.assertEqual(self.bookings(), [(OLD, "confirmed"), (NEW, "unconfirmed")])
        self.assert_nothing_written_again(s2)

    def test_killed_after_the_new_time_was_confirmed_before_hers_came_off(self):
        s2 = self.crash_then_run(loop._Run, "unbook", lambda run, e, f, bid, slot: True)
        self.assert_moved_once(s2)
        self.assertEqual(self.writes(s2), [("calendar_delete", OLD)])

    def test_killed_between_her_delete_and_her_ledgers_cancelled(self):
        s2 = self.crash_then_run(ledger_mod.Ledger, "set_booking_state",
                                 lambda db, booking_id, state: state == "cancelled")
        self.assert_moved_once(s2)
        self.assertEqual(self.writes(s2), [("calendar_delete", OLD)])   # a no-op on an event already off

    def the_calendars_read_goes_down(self):
        """between() for crash_then_run: while she is down the calendar stops answering a read of a span,
        so the read-back of the run after cannot be finished."""
        down = mock.patch.object(sandbox_mod.SandboxCalendar, "query",
                                 mock.Mock(side_effect=CalendarError("503 from the calendar server")))

        def between():
            down.start()
            self.addCleanup(down.stop)
        return between

    def test_killed_with_hers_untouched_a_read_back_that_fails_at_the_restart_takes_the_new_event_off(self):
        # decision 153: the old booking still stands by her ledger, so the new event comes off again
        # and Priya keeps the meeting she knows about
        s2 = self.crash_then_run(loop._Run, "unbook", lambda run, e, f, bid, slot: True,
                                 between=self.the_calendars_read_goes_down())
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])
        self.assertEqual(self.closing(s2, "priya.move"), ["hold:calendar_down"])
        self.assertEqual(self.on_calendar(), [OLD])
        self.assertEqual(self.bookings(), [(OLD, "confirmed"), (NEW, "withdrawn")])
        self.assertEqual(self.writes(s2), [("calendar_delete", NEW)])

    def test_killed_once_hers_was_coming_off_a_read_back_that_fails_at_the_restart_leaves_the_new_event(self):
        # her delete of the old booking had landed (her ledger: cancelling), so the new event is the
        # only one left for the meeting: it is never taken off, and the notice to the owner names it
        s2 = self.crash_then_run(ledger_mod.Ledger, "set_booking_state",
                                 lambda db, booking_id, state: state == "cancelled",
                                 between=self.the_calendars_read_goes_down())
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])                  # no T5: nothing says it moved
        self.assertEqual(self.closing(s2, "priya.move"), ["hold:event_unconfirmed"])
        (first,) = [m.get_body(("plain",)).get_content().splitlines()[0] for t, m in self.sent(OWNER) if t == "S1"]
        self.assertTrue(first.endswith(", %s." % MAY_BE_THERE), first)
        self.assertEqual(self.on_calendar(), [NEW])                           # never left with no meeting
        self.assertEqual(self.bookings(), [(OLD, "cancelling"), (NEW, "unconfirmed")])
        self.assert_nothing_written_again(s2)

    def stopped_in_her_delete_of_the_old_booking(self):
        """The kill switch lands while her delete of the old booking is in flight, and the server had
        taken the delete: the supervisor marks the booking of a call in flight unconfirmed
        (supervisor.record_halt). Then a run on the same ledger."""
        real = sandbox_mod.SandboxCalendar.delete

        def delete_then_die(cal, booking_id):
            real(cal, booking_id)
            raise Crash("delete")

        with mock.patch.object(sandbox_mod.SandboxCalendar, "delete", delete_then_die):
            with self.assertRaises(Crash):
                self.run_once()
        led = ledger_mod.Ledger(os.path.join(self.state, "ledger.sqlite"))
        try:
            led.set_booking_state(self.booking_id(OLD), "unconfirmed")
        finally:
            led.close()
        return self.run_once()

    def test_a_delete_of_the_old_booking_the_kill_switch_marked_unconfirmed_still_finishes_the_move(self):
        s2 = self.stopped_in_her_delete_of_the_old_booking()
        self.assert_moved_once(s2)

    def test_the_same_delete_on_the_way_to_other_times_still_ends_in_the_cancel_and_her_times(self):
        # the time Priya names is taken, so the move is the rest of ruling 7. Her old event is off the
        # calendar when the stop lands, so the next run has to finish and say so, as a cancel does
        owner_busy(self.root, "owner-on-the-new-time", "20261203T220000Z", "20261203T223000Z")
        s2 = self.stopped_in_her_delete_of_the_old_booking()
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T18"])
        self.assertEqual(self.on_calendar(), [])
        self.assertEqual(self.bookings(), [(OLD, "cancelled")])
        self.assertEqual(self.closing(s2, "priya.move"), ["move"])

    def test_killed_after_hers_came_off_before_the_reply(self):
        s2 = self.crash_then_run(loop._Run, "reply", lambda run, e, f, template, *a, **k: template == "T5")
        self.assert_moved_once(s2)
        self.assert_nothing_written_again(s2)

    def test_killed_as_the_reply_was_about_to_go(self):
        s2 = self.crash_then_run(ledger_mod.Ledger, "set_send_state", self.at_the_sending_mark("T5"))
        self.assert_moved_once(s2)
        self.assert_nothing_written_again(s2)

    def test_killed_inside_the_transports_send_it_may_have_gone_so_it_is_held_never_sent_again(self):
        s2 = self.crash_then_run(sandbox_mod.SandboxMail, "send",
                                 lambda mail, raw, envelope, mid, template=None: template == "T5")
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])
        self.assertEqual(self.closing(s2, "priya.move"), ["hold:send_unconfirmed"])
        self.assertEqual(self.on_calendar(), [NEW])
        self.assertEqual(self.bookings(), [(OLD, "cancelled"), (NEW, "confirmed")])
        self.assert_nothing_written_again(s2)

    def test_killed_after_the_reply_before_the_closing_line(self):
        s2 = self.crash_then_run(loop._Run, "close", lambda run, e, kind, outcome, *a, **k: outcome == "move")
        self.assert_moved_once(s2)
        self.assert_nothing_written_again(s2)
        line = self.closing_line(s2)
        self.assertEqual((line["payload"]["template"], line["why"]["code"]), ("T5", "policy.resume_sent"))
        self.assertEqual(self.follow_ups(), [("booking_check", OLD, "done", "cancelled"),
                                             ("booking_check", NEW, "open", None)])

    def test_an_event_put_on_the_new_time_while_she_was_down_before_the_reply_takes_the_new_one_off(self):
        # ruling 8: nothing told Priya the new time stands yet, so an overlap found on restart removes
        # hers there; her old booking is already off, so the reply is the cancel with other times
        s2 = self.crash_then_run(
            loop._Run, "reply", lambda run, e, f, template, *a, **k: template == "T5",
            between=lambda: owner_busy(self.root, "owner-on-the-new-time", "20261203T220000Z", "20261203T223000Z"))
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T18"])
        self.assertEqual(self.on_calendar(), [])
        self.assertEqual(self.bookings(), [(OLD, "cancelled"), (NEW, "removed")])
        self.assertEqual(self.closing(s2, "priya.move"), ["move"])
        self.assertEqual(self.writes(s2), [("calendar_delete", NEW)])

    def test_killed_on_the_way_to_other_times_the_time_now_free_is_still_only_offered(self):
        # 1:15 PM Central overlapped the meeting being moved, so it was the cancel and other times; the
        # kill came once hers was off. The restart finds that time free and does not book it: it goes
        # on with the reply it owed (the plain cancel and offer), their time first
        ask(self.root, b"Could we move to Wednesday December 2 at 1:15 PM Central instead?")
        s2 = self.crash_then_run(loop._Run, "reply", lambda run, e, f, template, *a, **k: template == "T18")
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T18"])
        self.assertEqual(self.on_calendar(), [])
        self.assertEqual(self.bookings(), [(OLD, "cancelled")])
        self.assert_nothing_written_again(s2)
        self.assertEqual(self.closing_line(s2)["why"]["code"], "policy.move_cancel_offer")
        (_, m) = self.sent(PRIYA)[1]
        self.assertIn("1. Wed Dec 2, 11:15 AM Pacific (1:15 PM Central)",
                      m.get_body(preferencelist=("plain",)).get_content())

    def test_killed_on_the_way_to_other_times_between_her_delete_and_her_ledgers_cancelled(self):
        ask(self.root, b"Could we move to Wednesday December 2 at 1:15 PM Central instead?")
        s2 = self.crash_then_run(ledger_mod.Ledger, "set_booking_state",
                                 lambda db, booking_id, state: state == "cancelled")
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T18"])
        self.assertEqual(self.on_calendar(), [])
        self.assertEqual(self.bookings(), [(OLD, "cancelled")])
        self.assertEqual(self.writes(s2), [("calendar_delete", OLD)])   # a no-op on an event already off
        self.assertEqual(self.closing(s2, "priya.move"), ["move"])

    def test_a_new_time_under_a_day_away_by_the_restart_is_a_cancel_and_other_times(self):
        # rulings 3 and 7: her ledger row for the new time was written, then the kill; by the restart
        # that time is less than a day away. Looked up by its ID (not there), it is not booked, and the
        # move is the rest of the rule
        soon = "20261202T193000Z"                                         # Wed 11:30 AM Pacific
        ask(self.root, b"Could we move to Wednesday December 2 at 1:30 PM Central instead?")
        real, fired = sandbox_mod.SandboxCalendar.create_only, []

        def die_before_the_write(cal, booking_id, ics):
            if not fired and b"DTSTART:" + soon.encode("ascii") in ics:
                fired.append(True)
                raise Crash("create_only")
            return real(cal, booking_id, ics)

        with mock.patch.object(sandbox_mod.SandboxCalendar, "create_only", die_before_the_write):
            with self.assertRaises(Crash):
                self.run_once()
        self.assertEqual(self.bookings(), [(OLD, "confirmed"), (soon, "intent")])
        s2 = self.restart_at("2026-12-01T20:00:00Z")                      # 23 and a half hours before it
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T18"])
        self.assertEqual(self.on_calendar(), [])
        self.assertEqual(self.bookings(), [(OLD, "cancelled"), (soon, "blocked")])
        self.assertEqual(self.writes(s2), [("calendar_delete", OLD)])
        line = self.closing_line(s2)
        self.assertEqual(line["why"]["code"], "policy.move_conflict")
        self.assertIn("(under_24h)", line["why"]["text"])

    def test_the_old_event_removed_by_the_owner_before_the_new_write_is_held_and_nothing_is_booked(self):
        # ruling 17 first: the owner is told his removal was seen, Priya nothing. Then the move: no
        # booking of hers is left to move, so nothing is booked at the new time (the write path's own
        # check; the policy table planned this move while the booking still stood)
        s2 = self.crash_then_run(sandbox_mod.SandboxCalendar, "create_only",
                                 lambda cal, booking_id, ics: b"DTSTART:" + NEW.encode("ascii") in ics,
                                 between=self.owner_removes(OLD))
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])
        self.assertEqual(self.closing(s2, "priya.move"), ["hold:not_in_ledger"])
        self.assertEqual(self.on_calendar(), [])
        self.assertEqual(self.bookings(), [(OLD, "gone"), (NEW, "blocked")])
        self.assert_nothing_written_again(s2)

    def test_the_new_event_removed_by_the_owner_while_she_was_down_is_held_and_hers_stands(self):
        s2 = self.crash_then_run(loop._Run, "unbook", lambda run, e, f, bid, slot: True,
                                 between=self.owner_removes(NEW))
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])
        self.assertEqual(self.closing(s2, "priya.move"), ["hold:owner_removed"])
        self.assertEqual(self.on_calendar(), [OLD])                 # the meeting Priya knows about still stands
        self.assertEqual(self.bookings(), [(OLD, "confirmed"), (NEW, "gone")])
        self.assert_nothing_written_again(s2)

    def test_a_second_copy_of_the_move_that_arrives_while_she_is_down_is_a_duplicate_and_the_move_finishes(self):
        # only what a sender's stop drops is looked at again for work left part way: a second copy is no such thing
        def a_second_copy_arrives():
            inbox = os.path.join(self.root, "inbox")
            with open(os.path.join(inbox, MOVE), "rb") as fh:
                raw = fh.read()
            with open(os.path.join(inbox, "facts.json"), encoding="utf-8") as fh:
                add(self.root, "08z-priya-move-copy.eml", raw, json.load(fh)[MOVE])

        s2 = self.crash_then_run(loop._Run, "unbook", lambda run, e, f, bid, slot: True,
                                 between=a_second_copy_arrives)
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T5"])
        self.assertEqual(self.on_calendar(), [NEW])
        self.assertEqual(self.bookings(), [(OLD, "cancelled"), (NEW, "confirmed")])
        self.assertEqual(self.ledger()._all("SELECT reason_code FROM holds"), [])
        self.assertEqual(self.templates_sent(OWNER), [])
        self.assertEqual(self.writes(s2), [("calendar_delete", OLD)])


class TheSenderOptsOutWhileSheIsDownPartWay(Move):
    """A kill part way through the move, and the sender's own "stop emailing me" arrives while she is
    down. A sender's queued mail is dropped at their stop, but a message that had already written to
    the calendar is not filed away half done with nobody told: the owner gets it as a hold, with the
    calendar as the kill left it, and the sender gets nothing more."""

    def stop_arrives(self):
        add(self.root, "09-priya-stop.eml", from_priya(
            "20261201.1007.priya.stop@northwind.example", "Tue, 01 Dec 2026 10:07:00 -0800",
            compose.new_message_id(DORIS, ROOT_KEY, "T1", 1), "Please stop emailing me."), {"forwarded": "no"})

    def test_a_move_with_the_new_time_booked_and_hers_still_on_is_held_for_the_owner(self):
        s2 = self.crash_then_run(loop._Run, "unbook", lambda run, e, f, bid, slot: True, between=self.stop_arrives)
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])                  # nothing after her stop
        self.assertEqual(self.closing(s2, "priya.stop"), ["suppress"])
        self.assertEqual(self.closing(s2, "priya.move"), ["hold:internal_error"])
        self.assertEqual([t for t in self.templates_sent(OWNER) if t == "S1"], ["S1"])
        self.assertEqual(self.on_calendar(), [OLD, NEW])
        self.assertEqual(self.bookings(), [(OLD, "confirmed"), (NEW, "confirmed")])
        self.assertEqual(self.writes(s2), [])                                 # as the kill left it
        errors = [l["payload"] for l in receipts.read_lines(s2.receipts_path) if l["kind"] == "error"]
        self.assertEqual([p["step"] for p in errors], ["stop_scan"])          # the hold's error line says why
        # the stop's own line counts it once among the requests the stop ended
        self.assertEqual(self.closing_line(s2, "priya.stop")["payload"]["dropped"], 1)

    def test_a_move_already_answered_is_filed_at_the_stop_with_no_hold(self):
        # killed after T5 went and before the closing line: nothing is half done, so there is nothing to hold
        s2 = self.crash_then_run(loop._Run, "close", lambda run, e, kind, outcome, *a, **k: outcome == "move",
                                 between=self.stop_arrives)
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T5"])
        self.assertEqual(self.closing(s2, "priya.move"), ["dropped"])
        self.assertEqual(self.templates_sent(OWNER), [])
        self.assertEqual(self.on_calendar(), [NEW])

    def test_a_message_already_held_before_the_kill_keeps_its_one_hold(self):
        # two hours is longer than she books: held, nothing cancelled; the kill comes as the notice is to go
        ask(self.root, b"Could we move to Thursday December 3 at 4:00 PM Central for two hours instead?")
        s2 = self.crash_then_run(loop._Run, "notice", lambda run, e, code, mid, f: True, between=self.stop_arrives)
        self.assertEqual(self.closing(s2, "priya.move"), ["dropped"])
        self.assertEqual([r["reason_code"] for r in self.ledger()._all("SELECT reason_code FROM holds")],
                         ["hold.longer_than_hour"])
        self.assertEqual(self.on_calendar(), [OLD])

    def test_a_move_not_yet_begun_is_dropped_at_the_stop_as_any_queued_mail(self):
        # killed before the move wrote anything down: nothing is half done, so it is filed as dropped
        s2 = self.crash_then_run(loop._Run, "move_fresh", lambda run, e, f, plan, bid: True,
                                 between=self.stop_arrives)
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])
        self.assertEqual(self.closing(s2, "priya.move"), ["dropped"])
        self.assertEqual(self.templates_sent(OWNER), [])
        self.assertEqual(self.on_calendar(), [OLD])
        self.assertEqual(self.closing_line(s2, "priya.stop")["payload"]["dropped"], 1)


class AfterTheMeetingBegan(Move):
    """A mail that reaches her once the meeting has begun moves nothing: "your call has moved from
    [a call that took place]" would not be true, and the event of a meeting that happened stays."""
    names = (REQUEST,)

    def test_a_request_on_the_thread_after_the_meeting_is_held_and_the_meeting_stays(self):
        self.run_once()
        t1 = compose.new_message_id(DORIS, ROOT_KEY, "T1", 1)
        add(self.root, "09-priya-follow-up.eml", from_priya(
            "20261203.0900.priya.followup@northwind.example", "Thu, 03 Dec 2026 09:00:00 -0800", t1,
            "Great talking yesterday. Could we do a follow-up on Thursday December 10 at 4:00 PM Central?"),
            {"forwarded": "no"})
        s2 = self.restart_at("2026-12-03T17:05:00Z")                # the day after the meeting
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])
        self.assertEqual(self.closing(s2, "priya.followup"), ["hold:outside_classes"])
        notice = self.sent(OWNER)[-1][1].get_body(preferencelist=("plain",)).get_content()
        self.assertIn("not something I handle, or I wasn't sure", " ".join(notice.split()))
        self.assertEqual([t for t in self.templates_sent(OWNER) if t == "S1"], ["S1"])
        self.assertEqual(self.on_calendar(), [OLD])
        self.assertEqual(self.bookings(), [(OLD, "confirmed")])
        self.assertEqual(self.writes(s2, "priya.followup"), [])


    def test_a_mail_with_no_date_reached_her_when_she_first_read_it_on_every_later_reading(self):
        # the sandbox gives a mail with no Date header her clock as its arrival. Its cancel takes her
        # event off, then a kill; the next run starts after the meeting's time. The mail still reached
        # her before the meeting began (her ledger wrote that down), so the cancel is finished
        self.run_once()
        add(self.root, "08-priya-nodate.eml", from_priya(
            "20261201.1005.priya.nodate@northwind.example", None, compose.new_message_id(DORIS, ROOT_KEY, "T1", 1),
            "Something came up, please cancel our call."), {"forwarded": "no"})
        real, fired = loop._Run.reply, []

        def die_at_the_reply(run, e, f, template, *a, **k):
            if template == "T10" and not fired:
                fired.append(True)
                raise Crash("reply")
            return real(run, e, f, template, *a, **k)

        with mock.patch.object(loop._Run, "reply", die_at_the_reply):
            with self.assertRaises(Crash):
                self.run_once()
        self.assertEqual((self.on_calendar(), self.bookings()), ([], [(OLD, "cancelled")]))     # T10 is owed
        s2 = self.restart_at("2026-12-03T17:05:00Z")                # the day after the meeting's time
        self.assertEqual(self.templates_sent(PRIYA), ["T1", "T10"])
        self.assertEqual(self.closing(s2, "priya.nodate"), ["cancel"])


class TheBookingAMoveTakesThePlaceOf(unittest.TestCase):
    """loop.moved_by reads which booking a message's move was written down to take off. It is never the
    message's own new booking: that one must not be removed by its own move."""

    @staticmethod
    def run_with(actions, known):
        led = types.SimpleNamespace(actions_for_message=lambda key: actions,
                                    booking=lambda bid: {"booking_id": bid} if bid in known else None)
        return types.SimpleNamespace(ledger=led)

    def moved_by(self, actions, known, own):
        return loop._Run.moved_by(self.run_with(actions, known), types.SimpleNamespace(key="m"), own)

    def test_it_is_the_booking_the_move_action_named(self):
        actions = [{"kind": "move", "detail": {"booking_id": "doris-old"}}]
        self.assertEqual(self.moved_by(actions, {"doris-old", "doris-new"}, "doris-new"), "doris-old")

    def test_it_is_never_the_messages_own_booking(self):
        actions = [{"kind": "move", "detail": {"booking_id": "doris-new"}}]
        self.assertIsNone(self.moved_by(actions, {"doris-new"}, "doris-new"))

    def test_a_booking_her_ledger_does_not_hold_or_an_action_that_is_no_move_is_none(self):
        self.assertIsNone(self.moved_by([{"kind": "move", "detail": {"booking_id": "doris-old"}}], set(), "doris-new"))
        self.assertIsNone(self.moved_by([{"kind": "book", "detail": {"booking_id": "doris-old"}}],
                                        {"doris-old"}, "doris-new"))
