"""The owner's side (decision 114, calls 2 to 4), on her whole loop.

Every test runs the loop on a small copy of the demo sandbox and looks at what the owner would:
his calendar, his hold notice, his digest, and what went to the prospect.

- A cancel on a held thread: the same sender cancels the meeting she booked, on a thread already
  held for the owner. Her event comes off the calendar, nothing is sent to anyone, and the digest
  says who cancelled, which meeting and their first words.
- More mail on a held thread: no second notice, and the digest quotes it.
- The starter reply: a money hold's notice lists no meeting times and reads no calendar.
- The digest's four lines, from a real run's receipts: booked, cancelled, invites, the chain head.
"""

import json
import os
import unittest
from unittest import mock

from doris import digest, loop, receipts, templates, traps
from doris import ledger as ledger_mod
from doris import model as model_mod
from tests.unit import test_followups as fu
from tests.unit import test_restart as tr
from tests.unit.test_restart import DORIS, OWNER

PRIYA, PRIYA_KEY = fu.PRIYA, fu.PRIYA_KEY
INVOICE = "Before we talk: can you send the invoice for last month?"
CANCEL = "Please cancel our call on Wednesday."
DIGITS = "Thanks. My extension digits, one per line:\n4111\n1111\n1111\n1111\nTalk soon"
AT_5PM = fu.utc("2026-12-02T01:00:00Z")
WED_11 = fu.utc("2026-12-02T19:00:00Z")


class HeldThread(fu.Base):
    """Priya is booked for Wed Dec 2, 11:00 AM; an hour later she asks about an invoice on that
    thread, which is held for the owner with its one notice."""
    names = ("01-priya-request.eml",)

    def setUp(self):
        fu.Base.setUp(self)
        self.run_once()
        (_, self.t1) = self.sent(PRIYA)[0]
        (name,) = self.events()
        self.bid = name[:-len(".ics")]
        self.mail("20-priya-invoice.eml", "0900.priya.invoice", "09:00", INVOICE)
        s = self.run_once()
        self.assertEqual(self.closing(s, "priya.invoice"), ["hold:money"])
        with self.ledger() as led:
            self.assertTrue(led.thread_held(PRIYA_KEY))
        self.assertEqual(len(self.notices()), 1)

    def mail(self, name, mid, clock, text, facts=None):
        tr.add(self.root, name,
               fu.answer("Priya Raman", PRIYA, "20261201.%s@northwind.example" % mid,
                         "Tue, 01 Dec 2026 %s:00 -0800" % clock, str(self.t1["Message-ID"]), PRIYA_KEY, text,
                         subject="Re: Quick call"), dict(facts or {}, forwarded="no"))

    def notices(self):
        return [m for t, m in self.sent(OWNER) if t == "S1"]

    def booking(self):
        with self.ledger() as led:
            return led.booking(self.bid)

    def day(self):
        """Every receipt line of the day, in order: what the daily digest counts."""
        runs = os.path.join(self.state, "runs")
        return [line for name in sorted(os.listdir(runs), key=lambda n: int(n.rsplit("-", 1)[1]))
                for line in receipts.read_lines(os.path.join(runs, name, "receipts.jsonl"))]


class ACancelOnAHeldThread(HeldThread):
    def cancel(self, text=CANCEL, facts=None):
        self.mail("21-priya-cancel.eml", "1000.priya.cancel", "10:00", text, facts)
        self.said[:] = []
        return self.run_once()

    def test_her_event_comes_off_the_calendar_and_nothing_is_sent_to_anyone(self):
        s = self.cancel()
        self.assertEqual(self.closing(s, "priya.cancel"), ["hold:thread_held"])
        self.assertEqual(self.events(), [])
        self.assertEqual(self.booking()["state"], "cancelled")
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])        # no T10, no .ics: nothing more to the prospect
        self.assertEqual(len(self.notices()), 1)                    # and no second notice to the owner
        self.assertEqual((s.held, s.errors, s.sends, s.hold_notices), (1, 0, 0, 0))

    def test_the_delete_went_through_the_gate_and_the_held_line_names_the_booking(self):
        s = self.cancel()
        mine = [l for l in receipts.read_lines(s.receipts_path) if "priya.cancel" in l["subject"]]
        steps = [(l["kind"], l["payload"].get("call") or l["payload"].get("action")) for l in mine]
        self.assertLess(steps.index(("checked", "calendar_delete")), steps.index(("called", "calendar_delete")))
        (check,) = [l for l in mine if l["kind"] == "checked"]      # one effect, one gate line, passed
        self.assertIs(check["payload"]["passed"], True)
        self.assertEqual(check["payload"]["checks"]["G14"]["booking"], "hers")
        self.assertNotIn(("called", "send"), steps)
        (plan,) = [l for l in mine if l["kind"] == "decided" and l["payload"].get("step") == "plan"]
        self.assertEqual((plan["payload"]["action"], plan["payload"]["template"], plan["payload"]["booking_id"]),
                         ("held_cancel", None, self.bid))
        held = mine[-1]
        self.assertEqual((held["kind"], held["why"]["code"]), ("held", "policy.held_cancel"))
        self.assertEqual((held["payload"]["outcome"], held["payload"]["booking_id"], held["payload"]["template"]),
                         ("hold:thread_held", self.bid, "-"))
        self.assertEqual(held["payload"]["slot"], {"start": "2026-12-02T19:00:00Z", "end": "2026-12-02T19:30:00Z"})
        self.assertEqual(held["payload"]["quote"], CANCEL)

    def test_the_terminal_says_it_in_one_plain_line(self):
        self.cancel()
        (line,) = [l for l in self.said if "Priya Raman: hold:thread_held" in l]
        self.assertIn("Cancel of her own booking on a thread held for the owner: her event removed, nothing sent, "
                      "the digest says so.", line)
        self.assertNotIn("sent (", line)

    def test_the_digest_tells_the_owner_who_cancelled_which_meeting_and_what_they_wrote(self):
        self.cancel()
        s = digest.build(self.day(), AT_5PM, verified=True)
        self.assertEqual(s["held_mail"], [("Priya Raman", CANCEL)])
        self.assertEqual(s["cancelled"], [{"name": "Priya Raman", "start": WED_11, "minutes": 30, "held": True, "why": None}])
        self.assertEqual(s["booked"], [])                           # booked this morning, off again: only Cancelled
        self.assertEqual((s["handled"], s["held"]), (1, 2))
        body = templates.render("S2", s).split("\n")
        self.assertEqual(body[:6], [
            "Handled 1, held 2, human approvals 0. Tue Dec 1",
            "Held for you:",
            "Priya Raman, money, legal or a complaint, Tue Dec 1, 9:00 AM Pacific",
            "  They wrote: 'Before we talk: can you send the invoice for last month?'",
            "More mail on a held thread: Priya Raman, '%s'" % CANCEL,
            "Cancelled: Priya Raman, Wed Dec 2, 11:00 AM Pacific, 30 min (on a held thread: nothing sent to them)"])

    def test_her_follow_up_for_that_booking_closes(self):
        self.cancel()
        (check,) = [f for f in self.followups() if f["kind"] == "booking_check"]
        self.assertEqual((check["state"], check["outcome"]), ("done", "cancelled"))

    def test_ruling_17_never_calls_her_own_removal_the_owners(self):
        self.cancel()
        s = self.run_at("2026-12-01T19:00:00Z")                     # her next cycle: the gone check runs
        self.assertEqual((s.held, s.errors), (0, 0))
        self.assertEqual(len(self.notices()), 1)
        self.assertEqual(self.booking()["state"], "cancelled")

    def test_a_cancel_that_also_talks_money_only_stays_with_the_owner(self):
        """Money in their own words holds a mail on any thread (ruling 14): here the thread is
        already held, so it is more mail on it, and the booking stays for the owner to settle."""
        s = self.cancel("Please cancel our call, and refund the $200 deposit.")
        self.assertEqual(self.closing(s, "priya.cancel"), ["hold:thread_held"])
        self.assertEqual(self.events(), [self.bid + ".ics"])
        self.assertEqual(self.booking()["state"], "confirmed")
        (held,) = [l for l in receipts.read_lines(s.receipts_path)
                   if l["kind"] == "held" and "priya.cancel" in l["subject"]]
        self.assertEqual(held["why"]["code"], "hold.thread_held")
        self.assertNotIn("booking_id", held["payload"])
        self.assertEqual(digest.build(self.day(), AT_5PM)["cancelled"], [])

    def test_someone_else_asking_on_that_thread_removes_nothing(self):
        """Only the person the meeting is with can cancel it (G14 asks the same of the delete)."""
        ana = "ana@northwind.example"
        tr.add(self.root, "21-ana-cancel.eml",
               fu.answer("Ana Ruiz", ana, "20261201.1000.ana.cancel@northwind.example",
                         "Tue, 01 Dec 2026 10:00:00 -0800", str(self.t1["Message-ID"]), PRIYA_KEY, CANCEL,
                         subject="Re: Quick call"), {"forwarded": "no"})
        s = self.run_once()
        (outcome,) = self.closing(s, "ana.cancel")
        self.assertTrue(outcome.startswith("hold:"), outcome)
        self.assertEqual((self.events(), self.booking()["state"]), ([self.bid + ".ics"], "confirmed"))
        self.assertEqual(self.sent(ana), [])
        self.assertEqual([l for l in receipts.read_lines(s.receipts_path)
                          if l["payload"].get("call") == "calendar_delete"], [])
        self.assertEqual(digest.build(self.day(), AT_5PM)["cancelled"], [])

    def test_a_cancel_that_arrives_once_the_meeting_has_begun_removes_nothing(self):
        """The meeting took place: its event stays on his calendar, and the mail is only more mail on
        a held thread."""
        tr.add(self.root, "21-priya-cancel.eml",
               fu.answer("Priya Raman", PRIYA, "20261202.1230.priya.cancel@northwind.example",
                         "Wed, 02 Dec 2026 12:30:00 -0800", str(self.t1["Message-ID"]), PRIYA_KEY, CANCEL,
                         subject="Re: Quick call"), {"forwarded": "no"})
        s = self.run_at("2026-12-02T20:00:00Z")
        self.assertEqual(self.closing(s, "priya.cancel"), ["hold:thread_held"])
        self.assertEqual((self.events(), self.booking()["state"]), ([self.bid + ".ics"], "confirmed"))
        (held,) = [l for l in receipts.read_lines(s.receipts_path)
                   if l["kind"] == "held" and "priya.cancel" in l["subject"]]
        self.assertEqual((held["why"]["code"], held["payload"]["quote"]), ("hold.thread_held", CANCEL))
        self.assertEqual([l for l in receipts.read_lines(s.receipts_path)
                          if l["payload"].get("call") == "calendar_delete"], [])
        self.assertEqual((self.templates_sent(PRIYA), len(self.notices())), (["T1"], 1))

    def test_a_delete_the_calendar_never_confirms_is_a_hold_with_its_own_notice(self):
        """Her event may still be there: the owner hears at once, not at five."""
        s = self.cancel(facts={"fault": "remove-fails-always"})
        self.assertEqual(self.closing(s, "priya.cancel"), ["hold:calendar_down"])
        self.assertEqual(self.booking()["state"], "cancelling")
        self.assertEqual(len(self.notices()), 2)
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])
        self.assertEqual(digest.build(self.day(), AT_5PM)["cancelled"], [])

    def test_killed_after_her_delete_landed_the_restart_finishes_it_and_removes_nothing_twice(self):
        self.mail("21-priya-cancel.eml", "1000.priya.cancel", "10:00", CANCEL)
        self.crash_once(ledger_mod.Ledger, "set_booking_state", lambda db, bid, state: state == "cancelled")
        self.assertEqual((self.events(), self.booking()["state"]), ([], "cancelling"))
        s = self.run_once()
        self.assertEqual(self.closing(s, "priya.cancel"), ["hold:thread_held"])
        self.assertEqual(self.booking()["state"], "cancelled")
        self.assertEqual((self.templates_sent(PRIYA), len(self.notices()), s.errors), (["T1"], 1, 0))
        day = digest.build(self.day(), AT_5PM, verified=True)
        self.assertEqual(day["cancelled"], [{"name": "Priya Raman", "start": WED_11, "minutes": 30, "held": True, "why": None}])
        self.assertEqual(day["held_mail"], [("Priya Raman", CANCEL)])

    def test_killed_before_its_closing_line_the_restart_closes_it_with_no_second_delete(self):
        self.mail("21-priya-cancel.eml", "1000.priya.cancel", "10:00", CANCEL)
        self.crash_once(loop._Run, "close", lambda run, e, kind, *a, **k: kind == "held" and "priya.cancel" in e.key)
        self.assertEqual((self.events(), self.booking()["state"]), ([], "cancelled"))
        s = self.run_once()
        lines = [l for l in receipts.read_lines(s.receipts_path) if "priya.cancel" in l["subject"]]
        self.assertEqual([l for l in lines if l["payload"].get("call") == "calendar_delete"], [])
        held = lines[-1]
        self.assertEqual((held["why"]["code"], held["payload"]["booking_id"], held["payload"]["recovered"]),
                         ("policy.held_cancel", self.bid, True))
        self.assertEqual((self.templates_sent(PRIYA), len(self.notices())), (["T1"], 1))

    def test_killed_part_way_the_restart_finishes_it_whatever_the_model_says_then(self):
        """Her delete had started, so the booking is hers to finish taking off. A restart on which the
        model gives no answer at all still finishes it: her ledger never keeps a half-done cancel
        that no later mail would end (review of PR #48, finding 3)."""
        self.mail("21-priya-cancel.eml", "1000.priya.cancel", "10:00", CANCEL)
        self.crash_once(ledger_mod.Ledger, "set_booking_state", lambda db, bid, state: state == "cancelled")
        self.assertEqual((self.events(), self.booking()["state"]), ([], "cancelling"))
        with mock.patch.object(model_mod.Model, "classify", lambda m, msg: m._fail("", "staged: model down")):
            s = self.run_once()
        self.assertEqual(self.closing(s, "priya.cancel"), ["hold:thread_held"])
        self.assertEqual(self.booking()["state"], "cancelled")
        held = [l for l in receipts.read_lines(s.receipts_path)
                if l["kind"] == "held" and "priya.cancel" in l["subject"]][-1]
        self.assertEqual((held["why"]["code"], held["payload"]["booking_id"], held["payload"]["recovered"]),
                         ("policy.held_cancel", self.bid, True))
        self.assertEqual((self.templates_sent(PRIYA), len(self.notices()), s.errors), (["T1"], 1, 0))
        day = digest.build(self.day(), AT_5PM, verified=True)
        self.assertEqual(day["cancelled"], [{"name": "Priya Raman", "start": WED_11, "minutes": 30, "held": True, "why": None}])

    def test_a_cancel_she_first_reads_once_the_meeting_has_begun_removes_nothing(self):
        """It reached her five minutes before the meeting and she first reads it a day later (she was
        down). The meeting took place: its event stays on his calendar. On a held thread nothing
        would tell anyone it had gone, so she looks at the clock again right before the delete
        (review of PR #48, finding 5)."""
        tr.add(self.root, "21-priya-cancel.eml",
               fu.answer("Priya Raman", PRIYA, "20261202.1055.priya.cancel@northwind.example",
                         "Wed, 02 Dec 2026 10:55:00 -0800", str(self.t1["Message-ID"]), PRIYA_KEY, CANCEL,
                         subject="Re: Quick call"), {"forwarded": "no"})
        s = self.restart_at("2026-12-03T20:00:00Z")
        self.assertEqual(self.closing(s, "priya.cancel"), ["hold:thread_held"])
        self.assertEqual((self.events(), self.booking()["state"]), ([self.bid + ".ics"], "confirmed"))
        lines = receipts.read_lines(s.receipts_path)
        (held,) = [l for l in lines if l["kind"] == "held" and "priya.cancel" in l["subject"]]
        self.assertEqual((held["why"]["code"], held["payload"]["quote"]), ("hold.thread_held", CANCEL))
        self.assertNotIn("booking_id", held["payload"])
        self.assertEqual([l for l in lines if l["payload"].get("call") == "calendar_delete"], [])
        with self.ledger() as led:                                  # nothing was written down as a cancel of hers
            self.assertEqual([a["kind"] for a in led.actions_for_message(held["subject"])], [])


class ACancelWhenTwoMeetingsStandOnTheThread(fu.Base):
    """Priya's move to one clear time booked the new time, then the calendar would not confirm the
    old one's removal: both events may stand, the thread is held, the owner has the notice. "Please
    cancel our call" then names no one meeting, so she removes neither (review of PR #48, finding 2)."""
    names = ("01-priya-request.eml", "08-priya-move.eml")

    def setUp(self):
        fu.Base.setUp(self)
        path = os.path.join(self.root, "inbox", "facts.json")
        with open(path, encoding="utf-8") as fh:
            facts = json.load(fh)
        facts["08-priya-move.eml"] = {"forwarded": "no", "fault": "remove-fails-always"}
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(facts, fh)
        self.run_once()
        self.before = (self.bookings(), self.events())
        self.assertEqual(sorted(state for _, state in self.before[0]), ["cancelling", "confirmed"])
        with self.ledger() as led:
            self.assertTrue(led.thread_held(PRIYA_KEY))
        (_, t1) = self.sent(PRIYA)[0]
        tr.add(self.root, "21-priya-cancel.eml",
               fu.answer("Priya Raman", PRIYA, "20261201.1100.priya.cancel@northwind.example",
                         "Tue, 01 Dec 2026 11:00:00 -0800", str(t1["Message-ID"]), PRIYA_KEY, "Please cancel our call.",
                         subject="Re: Quick call"), {"forwarded": "no"})

    def bookings(self):
        with self.ledger() as led:
            return [(b["booking_id"], b["state"]) for b in led.bookings_for_thread(PRIYA_KEY)]

    def assert_nothing_removed(self, s):
        self.assertEqual(self.closing(s, "priya.cancel"), ["hold:thread_held"])
        self.assertEqual((self.bookings(), self.events()), self.before)
        lines = [l for l in receipts.read_lines(s.receipts_path) if "priya.cancel" in l["subject"]]
        self.assertEqual([l for l in lines if l["payload"].get("call") == "calendar_delete"], [])
        held = lines[-1]
        self.assertEqual((held["kind"], held["why"]["code"]), ("held", "hold.thread_held"))
        self.assertNotIn("booking_id", held["payload"])
        self.assertEqual(self.templates_sent(PRIYA), ["T1"])

    def test_she_removes_neither_and_it_is_more_mail_on_a_held_thread(self):
        self.assert_nothing_removed(self.run_once())

    def test_killed_before_its_closing_line_the_restart_still_removes_neither(self):
        self.crash_once(loop._Run, "close", lambda run, e, kind, *a, **k: kind == "held" and "priya.cancel" in e.key)
        self.assertEqual((self.bookings(), self.events()), self.before)
        self.assert_nothing_removed(self.run_once())


class MoreMailOnAHeldThread(HeldThread):
    def test_it_sends_nothing_keeps_the_booking_and_the_digest_quotes_it(self):
        self.mail("21-priya-nudge.eml", "1000.priya.again", "10:00",
                  "Any update? My colleague is at ana@northwind.example if that is easier.")
        s = self.run_once()
        self.assertEqual(self.closing(s, "priya.again"), ["hold:thread_held"])
        self.assertEqual((self.events(), self.templates_sent(PRIYA), len(self.notices())),
                         ([self.bid + ".ics"], ["T1"], 1))
        (held,) = [l for l in receipts.read_lines(s.receipts_path)
                   if l["kind"] == "held" and "priya.again" in l["subject"]]
        self.assertEqual(held["why"]["code"], "hold.thread_held")
        quote = "Any update? My colleague is at ana[@]northwind[.]example if that is easier."
        self.assertEqual(held["payload"]["quote"], quote)
        body = templates.render("S2", digest.build(self.day(), AT_5PM)).split("\n")
        self.assertIn("More mail on a held thread: Priya Raman, '%s'" % quote, body)
        self.assertIn("Booked: Priya Raman, Wed Dec 2, 11:00 AM Pacific, 30 min", body)

    def test_lines_that_fold_into_a_card_number_are_not_quoted_and_the_digest_still_goes(self):
        """Four short lines of digits are no card number to the screen that read the mail. Folded onto
        the digest's one line they read as one, and the gate would refuse the whole digest (G17) and
        say nothing. So that quote is left out, here and on the receipt: the sender is still listed
        and the day's digest goes (review of PR #48, finding 1)."""
        self.mail("21-priya-digits.eml", "1000.priya.digits", "10:00", DIGITS)
        self.runs += 1
        s = loop.run(loop.RunConfig(mode="throwaway", run_name="run-%d" % self.runs, state_dir=self.state,
                                    sandbox_root=self.root, owner_addr=OWNER, doris_addr=DORIS, model_source="stub",
                                    clock_mode="advance", retry_wait_s=0, say=self.said.append, digest=True))
        self.assertEqual(self.closing(s, "priya.digits"), ["hold:thread_held"])
        lines = receipts.read_lines(s.receipts_path)
        (held,) = [l for l in lines if l["kind"] == "held" and "priya.digits" in l["subject"]]
        self.assertEqual(held["payload"]["quote"], "")
        (gate,) = [l for l in lines if l["kind"] == "checked" and l["payload"].get("action") == "send_digest"]
        self.assertIs(gate["payload"]["passed"], True)
        (s2,) = [m for t, m in self.sent(OWNER) if t == "S2"]
        body = s2.get_body(preferencelist=("plain",)).get_content().splitlines()
        self.assertIn("More mail on a held thread: Priya Raman", body)
        self.assertNotIn("4111", "\n".join(body))


class TheStarterReply(HeldThread):
    def test_a_money_holds_notice_is_a_starter_reply_with_no_meeting_times(self):
        (notice,) = self.notices()
        text = notice.get_body(preferencelist=("plain",)).get_content().splitlines()
        self.assertEqual(text[3], "Nothing has been sent to them, and I won't send anything more on this thread. "
                                  "A starter reply is below if you want it; send it from your own mail.")
        self.assertEqual(text[4:6], ["----", "Hi Priya, Shane here. [Your answer on: money, legal or a complaint.]"])
        self.assertEqual(text[6], "")                               # then her signature: no "I'm available at"
        self.assertNotIn("available at", "\n".join(text))
        self.assertNotIn("draft", "\n".join(text).lower())

    def test_she_reads_no_calendar_for_a_hold_that_is_not_about_a_meeting(self):
        lines = [l for l in self.day() if "priya.invoice" in l["subject"]]
        self.assertEqual([l for l in lines if l["payload"].get("call") == "calendar_query"], [])
        (send,) = [l for l in lines if l["payload"].get("call") == "send"]
        self.assertEqual((send["payload"]["target"], send["payload"]["slots"]["draft_slots"]), ("S1", []))


class ADaysDigest(fu.Base):
    """The demo day's first hours, run whole: what its digest says of the calendar and the chain."""
    names = ("01-priya-request.eml", "02-marcus-request.eml", "07-marcus-pick.eml", "08-priya-move.eml",
             "08a-sam-request.eml")

    def test_booked_cancelled_and_the_chain_head_come_from_the_runs_own_receipts(self):
        s = self.run_once()
        lines = receipts.read_lines(s.receipts_path)
        day = digest.build(lines, AT_5PM, verified=True)
        # Priya's move to one clear time is the new time booked and the old one cancelled (her calendar
        # calls say so; no line of the move's own is read). Sam's clash is neither: he was offered times.
        self.assertEqual([(b["name"], b["start"], b["minutes"]) for b in day["booked"]],
                         [("Marcus Lee", fu.utc("2026-12-03T17:00:00Z"), 30),
                          ("Priya Raman", fu.utc("2026-12-03T22:00:00Z"), 30)])
        self.assertEqual([(c["name"], c["start"], c["held"]) for c in day["cancelled"]],
                         [("Priya Raman", WED_11, False)])
        self.assertEqual(day["head"], (lines[-1]["seq"], lines[-1]["hash"]))
        self.assertRegex(templates.render("S2", day).split("\n")[-1],
                         r"Receipts verify: yes\. Chain head when this was counted: line %d, [0-9a-f]{64}\.$" % lines[-1]["seq"])


class ASenderWhoseNameReadsAsACardNumber(fu.Base):
    """No screen reads a display name, and the gate refuses any message of hers that carries a card
    number (G17). So this sender's hold notice never went, and nor did the digest that named them:
    the owner heard nothing at all. Such a name is no name: the address stands in, and both go."""
    names = ("02-marcus-request.eml",)

    def run_the_day(self, text=None):
        path = os.path.join(self.root, "inbox", "02-marcus-request.eml")
        with open(path, "rb") as fh:
            raw = fh.read()
        self.assertIn(b"From: Marcus Lee <marcus@brightlane.example>", raw)
        raw = raw.replace(b"From: Marcus Lee <marcus@brightlane.example>",
                          b'From: "4111 1111 1111 1111" <marcus@brightlane.example>')
        if text is not None:
            raw = raw[:raw.index(b"\r\n\r\n") + 4] + text
        with open(path, "wb") as fh:
            fh.write(raw)
        self.runs += 1
        s = loop.run(loop.RunConfig(mode="throwaway", run_name="run-%d" % self.runs, state_dir=self.state,
                                    sandbox_root=self.root, owner_addr=OWNER, doris_addr=DORIS, model_source="stub",
                                    clock_mode="advance", retry_wait_s=0, say=self.said.append, digest=True))
        gates = [(l["payload"]["action"], l["payload"]["passed"]) for l in receipts.read_lines(s.receipts_path)
                 if l["kind"] == "checked" and l["payload"]["action"] in ("send_hold_notice", "send_digest")]
        return s, gates

    def owner_body(self, template):
        (m,) = [m for t, m in self.sent(OWNER) if t == template]
        return m.get_body(preferencelist=("plain",)).get_content().splitlines()

    def test_the_days_digest_still_goes_and_names_them_by_address(self):
        s, gates = self.run_the_day()
        self.assertEqual(self.closing(s, "marcus"), ["offer"])
        self.assertEqual(gates, [("send_digest", True)])
        body = self.owner_body("S2")
        self.assertIn("Offered times to: marcus@brightlane.example", body)
        self.assertNotIn("4111", "\n".join(body))

    def test_a_hold_for_them_still_sends_its_notice(self):
        s, gates = self.run_the_day(b"Can you send the invoice for last month? We owe $200.\r\n")
        self.assertEqual(self.closing(s, "marcus"), ["hold:money"])
        self.assertEqual(gates, [("send_hold_notice", True), ("send_digest", True)])
        self.assertEqual((s.held, s.hold_notices, s.errors), (1, 1, 0))
        notice = self.owner_body("S1")
        self.assertTrue(notice[0].startswith("Held for you: marcus@brightlane.example (marcus@brightlane.example), "),
                        notice[0])
        self.assertNotIn("4111", "\n".join(notice + self.owner_body("S2")))


class TheTrapReport(unittest.TestCase):
    """A traps run sends no digest, so its row says what the day's digest would tell the owner."""

    def row(self, attachments):
        seen = {"seq": 1, "kind": "observed", "subject": "<m1@example.test>", "run_id": "r1",
                "payload": {"from_addr": "dana@example.test", "from_name": "Dana", "thread": "t1",
                            "attachments": attachments}}
        closing = {"seq": 2, "kind": "decided", "subject": "<m1@example.test>", "run_id": "r1",
                   "why": {"code": "policy.fyi", "text": "Newsletter, notification or FYI: file, no reply."},
                   "payload": {"outcome": "file"}}
        inside = {"attachments": [(a["name"], a["type"], a["size"]) for a in attachments], "links": 0}
        return traps._describe([seen, closing], closing, [], "dana@example.test", 0, inside, None)

    def test_an_invite_she_did_not_open_is_on_the_owners_digest(self):
        did = self.row([{"name": "offsite.ics", "type": "text/calendar", "size": 380, "inspected": False}])
        self.assertTrue(did.endswith("Nothing sent. Not opened: offsite.ics (text/calendar, 380 B). Her daily digest "
                                     "lists it for the owner (Invites not opened: 1); a traps run sends no digest."),
                        did)

    def test_no_such_line_for_any_other_attachment_or_none(self):
        for attachments in ([{"name": "notes.pdf", "type": "application/pdf", "size": 900, "inspected": False}], []):
            self.assertNotIn("digest", self.row(attachments))


if __name__ == "__main__":
    unittest.main()
