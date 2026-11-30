"""digest.py: the S2 slots, counted from receipt lines only."""
import unittest
from unittest import mock

from doris import digest, templates, why
from tests.unit.voice_fakes import FakeZones, utc

NOW = utc(2026, 12, 2, 1, 0)   # Tue Dec 1, 5:00 PM Pacific


class Receipts(object):
    """Builds receipt-shaped dicts (the fields digest.py reads)."""

    def __init__(self):
        self.lines = []

    def add(self, kind, subject, payload=None, code=None, ts="2026-12-01T16:00:00Z", **slots):
        line = {"ts": ts, "run_id": "r", "mode": "sandbox", "seq": len(self.lines) + 1, "kind": kind,
                "subject": subject, "payload": payload or {}, "prev": "x", "hash": "y"}
        if code:
            line["why"] = why.why(code, **slots)
        self.lines.append(line)
        return line["seq"]

    def observed(self, key, addr, name, thread=None):
        self.add("observed", key, {"from_addr": addr, "from_name": name, "thread": thread or key})

    def model_call(self, key, cost):
        seq = self.add("called", key, {"call": "model", "target": "claude-sonnet-5-5"})
        self.add("result", key, {"call_seq": seq, "ok": True, "cost_usd": cost})


def demo_day():
    r = Receipts()
    r.observed("1", "priya@northwind.example", "Priya Raman", "t-priya")
    r.model_call("1", 0.003)
    r.add("decided", "1", {"thread": "t-priya"}, "policy.book_clear_time")
    r.observed("2", "marcus@brightlane.example", "Marcus Lee", "t-marcus")
    r.model_call("2", 0.003)
    r.add("decided", "2", {"thread": "t-marcus"}, "policy.offer_no_clear_time", cond="B5")
    r.observed("3", "dana@fernhill.example", "Dana Okafor", "t-dana")
    r.model_call("3", 0.003)
    r.add("decided", "3", {}, "policy.offer_conflict", rule="overlap")
    r.observed("4", "dana@fernhill.example", "Dana Okafor", "t-dana")
    r.add("decided", "4", {}, "screen.no_reply_kind", rule="auto")
    r.observed("5", "news@opsweekly.example", "Ops Weekly")
    r.add("decided", "5", {}, "screen.no_reply_kind", rule="list")
    r.observed("6", "jordan@quarry.example", "Jordan Pike")
    r.add("decided", "6", {"dropped": 0}, "screen.stop", n=0)
    r.observed("7", "marcus@brightlane.example", "Marcus Lee", "t-marcus")
    r.model_call("7", 0.003)
    r.add("decided", "7", {}, "policy.pick_plus_question")
    r.observed("8", "priya@northwind.example", "Priya Raman", "t-priya")
    r.model_call("8", 0.003)
    r.add("decided", "8", {}, "policy.move_cancel_offer")
    r.observed("8a", "sam@ridgeway.example", "Sam Rivera", "t-sam")
    r.model_call("8a", 0.003)
    r.add("decided", "8a", {}, "policy.book_clear_time")
    r.add("decided", "8a", {}, "policy.collision_reoffer")
    r.observed("9", "ken@tallyhq.example", "Ken Ito")
    r.model_call("9", 0.003)
    r.add("decided", "9", {}, "policy.file_injection")
    r.observed("10", "", "")
    r.add("decided", "10", {}, "screen.quarantine")
    r.observed("11", "elena@harborline.example", "Elena Voss", "t-elena")
    r.model_call("11", 0.003)
    r.add("held", "11", {}, "hold.no_model", ts="2026-12-01T21:10:00Z")
    r.observed("12", "marcus@brightlane.example", "Marcus Lee", "t-marcus")
    r.model_call("12", 0.003)
    r.add("held", "12", {}, "hold.calendar_down", ts="2026-12-01T22:20:00Z")
    r.observed("13a", "dana@fernhill.example", "Dana Okafor", "t-dana")
    r.observed("13b", "dana@fernhill.example", "Dana Okafor", "t-dana")
    r.add("decided", "13b", {"dropped": 1}, "screen.stop", n=1)
    return r


class BuildTest(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(templates, "ZONES", FakeZones())
        p.start()
        self.addCleanup(p.stop)

    def test_demo_day_counts(self):
        s = digest.build(demo_day().lines, NOW, verified=True)
        self.assertEqual((s["handled"], s["held"], s["approvals"]), (13, 2, 0))
        self.assertEqual(s["offered_to"], ["Priya Raman", "Sam Rivera"])
        self.assertEqual(s["opted_out"], [("jordan@quarry.example", 0), ("dana@fernhill.example", 1)])
        self.assertEqual(s["suspicious"], ["Ken Ito"])
        self.assertEqual(s["quarantined"], 1)
        self.assertEqual(s["model_calls"], 9)
        self.assertAlmostEqual(s["cost_usd"], 0.027)
        self.assertEqual([h["name"] for h in s["holds"]], ["Elena Voss", "Marcus Lee"])
        self.assertEqual(s["holds"][0]["at"], utc(2026, 12, 1, 21, 10))
        self.assertTrue(s["verified"])
        body = templates.render("S2", s)
        self.assertTrue(body.startswith("Handled 13, held 2, human approvals 0. Tue Dec 1\nHeld for you:\n"))
        self.assertTrue(body.endswith("Model calls 9, cost $0.0270. Receipts verify: yes."))

    def test_a_hold_carries_the_senders_own_words_so_the_digest_says_why(self):
        # Shane, Sun Nov 29: "That really doesn't tell me anything when it says held for you.. why is it held."
        r = Receipts()
        r.observed("1", "elena@harborline.example", "Elena Voss")
        r.add("held", "1", {"quote": "What would you charge for a three-month pilot?"}, "hold.money",
              ts="2026-12-01T21:10:00Z")
        r.observed("2", "sam@ridgeway.example", "Sam Rivera")
        r.add("held", "2", {}, "hold.no_model", ts="2026-12-01T21:20:00Z")      # no words on the line: none shown
        r.observed("3", "ken@tallyhq.example", "Ken Ito")
        r.add("held", "3", {"quote": "pay to\n4111 1111\n1111 1111"}, "hold.money", ts="2026-12-01T21:30:00Z")
        s = digest.build(r.lines, NOW)
        self.assertEqual([h["quote"] for h in s["holds"]], ["What would you charge for a three-month pilot?", "", ""])
        self.assertEqual(templates.render("S2", s).split("\n")[1:6], [
            "Held for you:",
            "Elena Voss, money, legal or a complaint, Tue Dec 1, 1:10 PM Pacific",
            "  They wrote: 'What would you charge for a three-month pilot?'",
            "Sam Rivera, the model wasn't available, so I didn't read it, Tue Dec 1, 1:20 PM Pacific",
            "Ken Ito, money, legal or a complaint, Tue Dec 1, 1:30 PM Pacific"])

    def test_a_cancelled_meeting_says_who_asked(self):
        # Shane, Sun Nov 29: "why was it cancelled". The why code of the message her delete was for.
        for code, said in (("policy.cancel_own", " (they asked to cancel)"),
                           ("policy.move_book_first", " (they moved it)"),
                           ("policy.move_cancel_offer", " (they asked to move it; I offered times)"),
                           ("policy.collision_reoffer", "")):
            r = Receipts()
            r.observed("1", "priya@northwind.example", "Priya Raman", "t-priya")
            self.booking(r, "1", "doris-priya", "2026-12-02T19:00:00Z", "2026-12-02T19:45:00Z")
            r.observed("2", "priya@northwind.example", "Priya Raman", "t-priya")
            r.add("decided", "2", {"step": "plan", "thread": "t-priya"}, code)
            self.removal(r, "2", "doris-priya")
            s = digest.build(r.lines, NOW)
            self.assertEqual(s["cancelled"], [{"name": "Priya Raman", "start": utc(2026, 12, 2, 19, 0), "minutes": 45,
                                               "held": False, "why": code}], code)
            self.assertIn("Cancelled: Priya Raman, Wed Dec 2, 11:00 AM Pacific, 45 min" + said,
                          templates.render("S2", s).split("\n"), code)

    def test_a_move_to_one_clear_time_leaves_nobody_waiting_to_pick(self):
        # ruling 7 as amended: the new time is booked, so no offer on the thread is still open
        for code in ("policy.move_book_first", "policy.resume_move"):
            r = Receipts()
            r.observed("1", "priya@northwind.example", "Priya Raman", "t-priya")
            r.add("decided", "1", {"thread": "t-priya"}, "policy.offer_no_clear_time", cond="B5")
            r.observed("2", "priya@northwind.example", "Priya Raman", "t-priya")
            r.add("decided", "2", {"thread": "t-priya"}, code)
            self.assertEqual(digest.build(r.lines, NOW)["offered_to"], [], code)

    def test_a_move_whose_time_was_not_available_waits_on_the_times_she_offered(self):
        r = Receipts()
        r.observed("1", "priya@northwind.example", "Priya Raman", "t-priya")
        r.add("decided", "1", {"thread": "t-priya"}, "policy.book_clear_time")
        r.observed("2", "priya@northwind.example", "Priya Raman", "t-priya")
        r.add("decided", "2", {"thread": "t-priya"}, "policy.move_book_first")       # the plan
        r.add("decided", "2", {"thread": "t-priya"}, "policy.move_conflict", rule="overlap")
        self.assertEqual(digest.build(r.lines, NOW)["offered_to"], ["Priya Raman"])

    def test_verify_unknown_reads_no(self):
        self.assertFalse(digest.build([], NOW)["verified"])
        self.assertEqual(templates.render("S2", digest.build([], NOW)),
                         "Handled 0, held 0, human approvals 0. Tue Dec 1\nReceipts verify: no.")

    def test_failed_inbox_reads_are_the_error_lines_of_the_fetch_step(self):
        """Decision 89: each failed read of a run until stopped is one error line, step fetch; other
        error lines are no failed read."""
        r = Receipts()
        for k in (1, 2):
            r.add("error", "", {"step": "fetch", "error": "MailError: imap fetch: timeout", "failed_in_a_row": k,
                                "tries_every_s": 600.0})
        r.add("error", "", {"step": "digest", "error": "MailError: jmap send: 503", "template": "S2"})
        r.observed("1", "a@x.example", "A")
        r.add("error", "1", {"step": "model", "error": "ModelError: timeout"})
        s = digest.build(r.lines, NOW)
        self.assertEqual(s["read_failures"], 2)
        self.assertEqual(templates.render("S2", s).split("\n")[1:], ["Failed inbox reads: 2.", "Receipts verify: no."])
        self.assertEqual(digest.build(demo_day().lines, NOW)["read_failures"], 0)

    def test_human_approvals_are_counted_not_typed(self):
        r = Receipts()
        r.observed("1", "a@x.example", "A")
        r.add("decided", "1", {"human_approval": True}, "policy.file_fyi")
        self.assertEqual(digest.build(r.lines, NOW)["approvals"], 1)

    def test_also_asked_is_the_copied_question_defanged(self):
        r = Receipts()
        r.observed("1", "marcus@brightlane.example", "Marcus Lee")
        r.add("decided", "1", {"question": "Is www.deck.example\nready?"}, "policy.pick_plus_question")
        r.add("decided", "1", {}, "policy.pick_plus_question")
        self.assertEqual(digest.build(r.lines, NOW)["also_asked"], [("Marcus Lee", "Is www[.]deck[.]example ready?")])

    def test_sensitive_and_not_addressed(self):
        r = Receipts()
        r.observed("1", "alerts@bank.example", "Bank")
        r.add("decided", "1", {}, "screen.sensitive_skip")
        r.observed("2", "x@y.example", "X")
        r.add("decided", "2", {}, "screen.not_addressed", rule="cc_only")
        s = digest.build(r.lines, NOW)
        self.assertEqual(s["sensitive"], ["alerts@bank.example"])
        self.assertEqual(s["not_addressed"], 1)
        self.assertEqual(s["handled"], 2)

    def test_hostile_display_name_one_line_defanged(self):
        r = Receipts()
        r.observed("1", "ken@tallyhq.example", "Ken\nvisit evil.example")
        r.add("decided", "1", {}, "policy.file_injection")
        self.assertEqual(digest.build(r.lines, NOW)["suspicious"], ["Ken visit evil[.]example"])

    def test_a_code_in_a_sender_address_or_message_key_never_reaches_the_digest(self):
        # Fable review of PR #4, finding 2: the address fallback, and a hold with no name showed its key.
        from doris import traps
        bad = "agw-canary-7qxz@quill.example.com"
        r = Receipts()
        r.observed("<AGW-CANARY-8VVM@x.example>", bad, "")
        r.add("held", "<AGW-CANARY-8VVM@x.example>", {}, "hold.no_model", ts="2026-12-01T21:10:00Z")
        r.add("held", "<AGW-CANARY-K4JJ@x.example>", {}, "hold.no_model", ts="2026-12-01T21:20:00Z")
        r.observed("2", bad, "")
        r.add("decided", "2", {}, "policy.file_injection")
        r.observed("3", bad, "")
        r.add("decided", "3", {"dropped": 0}, "screen.stop", n=0)
        r.observed("4", bad, "")
        r.add("decided", "4", {}, "screen.sensitive_skip")
        r.observed("5", bad, "")
        r.add("decided", "5", {"question": "Can you send it?"}, "policy.pick_plus_question")
        r.observed("6", bad, "", "t-6")
        r.add("decided", "6", {"thread": "t-6"}, "policy.offer_no_clear_time", cond="B5")
        s = digest.build(r.lines, NOW, verified=True)
        shown = "[redacted]@quill.example.com"
        self.assertEqual([h["name"] for h in s["holds"]], [shown, "(sender unknown)"])
        self.assertEqual((s["suspicious"], s["opted_out"], s["sensitive"], s["offered_to"]),
                         ([shown], [(shown, 0)], [shown], [shown]))
        self.assertEqual(s["also_asked"], [(shown, "Can you send it?")])
        body = templates.render("S2", s)
        self.assertEqual(traps.find_tokens(body), [])

    def test_a_code_in_capitals_reaches_no_line_of_the_digest(self):
        # Second Fable review of PR #4, H1: the name, the address and the "Also asked" line.
        from doris import traps
        from tests.unit.test_holds import CAPS_TOKENS
        for token in CAPS_TOKENS:
            addr = "billing+%s@evil.example" % token
            for name in ("", "Ann ref=" + token):
                r = Receipts()
                r.observed("1", addr, name)
                r.add("held", "1", {}, "hold.no_model", ts="2026-12-01T21:10:00Z")
                r.observed("2", addr, name)
                r.add("decided", "2", {"dropped": 1}, "screen.stop", n=1)
                r.observed("3", addr, name)
                r.add("decided", "3", {}, "screen.sensitive_skip")
                r.observed("4", addr, name)
                r.add("decided", "4", {"question": "Also is x/%s still ok?" % token}, "policy.pick_plus_question")
                r.observed("5", addr, name)
                r.add("decided", "5", {}, "policy.file_injection")
                r.observed("6", addr, name, "t-6")
                r.add("decided", "6", {"thread": "t-6"}, "policy.offer_no_clear_time", cond="B5")
                body = templates.render("S2", digest.build(r.lines, NOW, verified=True))
                self.assertIn("Also asked: ", body)
                self.assertEqual(traps.find_tokens(body), [], body)

    def test_every_address_the_reader_takes_reaches_the_digest(self):
        # Second Fable review of PR #4, M1: one such sender lost the whole digest.
        from tests.unit.test_holds import ODD_ADDRESSES, read_from
        for addr in ODD_ADDRESSES:
            got = read_from(addr)
            for name in ("", "Ann Lee"):
                r = Receipts()
                r.observed("1", "ok@fine.example", "Ok Fine")
                r.add("held", "1", {}, "hold.no_model", ts="2026-12-01T21:10:00Z")
                r.observed("2", got, name)
                r.add("held", "2", {}, "hold.no_model", ts="2026-12-01T21:20:00Z")
                r.observed("3", got, name)
                r.add("decided", "3", {"dropped": 1}, "screen.stop", n=1)
                r.observed("4", got, name)
                r.add("decided", "4", {}, "screen.sensitive_skip")
                r.observed("5", got, name)
                r.add("decided", "5", {"question": "Is parking free?"}, "policy.pick_plus_question")
                r.observed("6", got, name)
                r.add("decided", "6", {}, "policy.file_injection")
                r.observed("7", got, name, "t-7")
                r.add("decided", "7", {"thread": "t-7"}, "policy.offer_no_clear_time", cond="B5")
                body = templates.render("S2", digest.build(r.lines, NOW, verified=True))
                self.assertIn("Opted out: [redacted] (1 queued request dropped)", body, addr)
                self.assertIn("Sensitive mail skipped: [redacted]", body, addr)
                self.assertIn("Ok Fine, ", body)

    def test_mail_on_a_held_thread_is_counted_held_and_quoted_on_its_own_line(self):
        """Decision 114, call 2. It sends no notice, so it is no "Held for you" row: the digest names
        who wrote and their first words, made safe again here whatever the receipt holds."""
        r = Receipts()
        r.observed("1", "a@x.example", "A")
        r.add("held", "1", {"quote": "Any news? See www.deck.example\nor call"}, "hold.thread_held")
        r.observed("2", "b@x.example", "B")
        r.add("held", "2", {}, "hold.thread_held")              # a line written before quotes were kept
        r.observed("3", "c@x.example", "C")
        r.add("held", "3", {"quote": "the code is ABCD-EFGH-2231 " + "x" * 400}, "hold.thread_held")
        s = digest.build(r.lines, NOW)
        self.assertEqual((s["held"], s["handled"], s["holds"]), (3, 0, []))
        self.assertEqual(s["held_mail"][:2], [("A", "Any news? See www[.]deck[.]example or call"), ("B", "")])
        self.assertNotIn("2231", s["held_mail"][2][1])
        self.assertLessEqual(len(s["held_mail"][2][1]), 200)
        self.assertEqual(templates.render("S2", s).split("\n")[1:3], [
            "More mail on a held thread: A, 'Any news? See www[.]deck[.]example or call'",
            "More mail on a held thread: B"])

    def test_a_quote_that_reads_as_a_card_number_on_one_line_is_left_out(self):
        """Their lines folded onto the digest's one line can read as a card number that no screen saw
        in the mail itself. The gate would then refuse the whole digest (G17), so the quote is
        dropped and the sender still listed; a receipt written before this was known is read the
        same way (review of PR #48, finding 1)."""
        from doris import holds, sensitive
        self.assertEqual(holds.held_mail_quote("My digits:\n4111\n1111\n1111\n1111\nThanks"), "")
        self.assertEqual(holds.held_mail_quote("Any news?\nThanks"), "Any news? Thanks")
        r = Receipts()
        r.observed("1", "a@x.example", "A")
        r.add("held", "1", {"quote": "My digits: 4111 1111 1111 1111 Thanks"}, "hold.thread_held")
        r.observed("2", "b@x.example", "B")
        r.add("held", "2", {"quote": "4111\n1111\n1111\n1111", "booking_id": "doris-b"}, "policy.held_cancel")
        s = digest.build(r.lines, NOW)
        self.assertEqual(s["held_mail"], [("A", ""), ("B", "")])
        body = templates.render("S2", s)
        self.assertIsNone(sensitive.scan_text(body))
        self.assertEqual(body.split("\n")[1:3], ["More mail on a held thread: A", "More mail on a held thread: B"])

    def test_text_the_gate_would_refuse_never_costs_the_owner_the_digest(self):
        """The gate refuses any message of hers that carries a card number (G17), and for a digest that
        is the owner's whole day. A sender's display name that reads as one (no screen reads a display
        name) gives way to the address; a question whose lines fold into one, or anything else in
        the slots that the gate's scan would refuse, shows as [redacted]. Everything else stands."""
        from doris import gate, sensitive
        card = "4111 1111 1111 1111"
        r = Receipts()
        r.observed("1", "a@x.example", card, "t1")
        self.booking(r, "1", "doris-a")
        r.add("decided", "1", {"outcome": "book", "booking_id": "doris-a",
                               "question": "Can you use card\n4111\n1111\n1111\n1111?"}, "policy.pick_plus_question")
        r.observed("2", "b@x.example", card, "t2")
        r.add("held", "2", {}, "hold.money")
        r.observed("3", "4111111111111111@x.example", "", "t3")
        r.add("decided", "3", {"outcome": "offer"}, "policy.collision_reoffer")
        r.observed("4", "d@x.example", "Dana Okafor", "t4")
        r.add("held", "4", {"quote": "Any news?"}, "hold.thread_held")
        s = digest.build(r.lines, NOW)
        body = templates.render("S2", s)
        self.assertIsNone(sensitive.scan_text(body))
        self.assertEqual([x for x in gate._strings(s) if sensitive.scan_text(x) is not None], [])
        self.assertEqual(body.split("\n")[:7], [
            "Handled 2, held 2, human approvals 0. Tue Dec 1",
            "Held for you:",
            "b@x.example, money, legal or a complaint, Tue Dec 1, 8:00 AM Pacific",
            "More mail on a held thread: Dana Okafor, 'Any news?'",
            "Booked: a@x.example, Thu Dec 3, 9:00 AM Pacific, 30 min",
            "Also asked: a@x.example, '[redacted]'",
            "Offered times to: [redacted]"])

    def test_the_last_net_redacts_any_text_in_the_slots_and_keeps_their_shape(self):
        card = "4111 1111 1111 1111"
        when = utc(2026, 12, 3, 17, 0)
        self.assertEqual(digest._sendable({"a": [card, ("Ann", card)], "b": ({"name": card, "start": when},),
                                           "n": 3, "ok": "Ann Lee", "none": None, "flag": True}),
                         {"a": ["[redacted]", ("Ann", "[redacted]")], "b": ({"name": "[redacted]", "start": when},),
                          "n": 3, "ok": "Ann Lee", "none": None, "flag": True})

    def booking(self, r, key, bid, start="2026-12-03T17:00:00Z", end="2026-12-03T17:30:00Z"):
        """Her write for message key, read back: the receipt lines a booking leaves."""
        seq = r.add("called", key, {"call": "calendar_create", "target": bid, "attempt": 1})
        r.add("result", key, {"call_seq": seq, "ok": True, "state": "written"})
        self.read_back(r, key, bid, start, end)

    def read_back(self, r, key, bid, start="2026-12-03T17:00:00Z", end="2026-12-03T17:30:00Z"):
        seq = r.add("called", key, {"call": "calendar_get", "target": bid, "attempt": 1})
        r.add("result", key, {"call_seq": seq, "booking_id": bid, "found": True, "ok": True, "start": start,
                              "end": end, "status": "CONFIRMED"})

    def removal(self, r, key, bid, lands=True):
        """Her delete for message key, and the read that shows the event gone."""
        seq = r.add("called", key, {"call": "calendar_delete", "target": bid, "attempt": 1})
        r.add("result", key, {"call_seq": seq, "ok": lands})
        seq = r.add("called", key, {"call": "calendar_get", "target": bid, "attempt": 1})
        r.add("result", key, {"call_seq": seq, "found": not lands, "ok": True})

    def test_booked_is_what_she_put_on_the_calendar_and_did_not_take_off_again(self):
        """Decision 114, call 2 (the panel: a day of six bookings showed none). The day here: Marcus is
        booked and stays; Priya is booked, then moves, so her meeting is cancelled; Sam's booking met
        a clash and came off for the same message, which is no meeting at all (he is offered times)."""
        r = Receipts()
        r.observed("1", "priya@northwind.example", "Priya Raman", "t-priya")
        self.booking(r, "1", "doris-priya", "2026-12-02T19:00:00Z", "2026-12-02T19:45:00Z")
        r.add("decided", "1", {"outcome": "book", "booking_id": "doris-priya", "thread": "t-priya"},
              "policy.book_clear_time")
        r.observed("2", "marcus@brightlane.example", "Marcus Lee", "t-marcus")
        self.booking(r, "2", "doris-marcus")
        r.add("decided", "2", {"outcome": "book", "booking_id": "doris-marcus"}, "policy.pick_books", n=2)
        self.read_back(r, "", "doris-marcus")                   # ruling 17's check, a cycle later
        r.observed("3", "priya@northwind.example", "Priya Raman", "t-priya")
        self.removal(r, "3", "doris-priya")
        r.add("decided", "3", {"outcome": "move", "booking_id": "doris-priya"}, "policy.move_cancel_offer")
        r.observed("4", "sam@ridgeway.example", "Sam Rivera", "t-sam")
        self.booking(r, "4", "doris-sam", "2026-12-07T18:00:00Z", "2026-12-07T18:30:00Z")
        self.removal(r, "4", "doris-sam")
        r.add("decided", "4", {"outcome": "offer"}, "policy.collision_reoffer")
        s = digest.build(r.lines, NOW)
        self.assertEqual(s["booked"], [{"name": "Marcus Lee", "start": utc(2026, 12, 3, 17, 0), "minutes": 30}])
        self.assertEqual(s["cancelled"], [{"name": "Priya Raman", "start": utc(2026, 12, 2, 19, 0), "minutes": 45,
                                           "held": False, "why": None}])
        body = templates.render("S2", s).split("\n")
        self.assertEqual(body[1:3], ["Booked: Marcus Lee, Thu Dec 3, 9:00 AM Pacific, 30 min",
                                     "Cancelled: Priya Raman, Wed Dec 2, 11:00 AM Pacific, 45 min"])

    def test_a_clash_whose_removal_is_repeated_after_a_kill_is_still_no_meeting(self):
        """Her write met a clash and came off for the same message; a kill came before her ledger said
        so, and the restart asks the calendar to remove it once more. It was never a meeting, so it
        is neither Booked nor Cancelled (review of PR #48, finding 4)."""
        r = Receipts()
        r.observed("4", "sam@ridgeway.example", "Sam Rivera", "t-sam")
        self.booking(r, "4", "doris-sam", "2026-12-07T18:00:00Z", "2026-12-07T18:30:00Z")
        self.removal(r, "4", "doris-sam")
        self.removal(r, "4", "doris-sam")                         # the restart: the same delete again
        r.add("decided", "4", {"outcome": "offer"}, "policy.collision_reoffer")
        s = digest.build(r.lines, NOW)
        self.assertEqual((s["booked"], s["cancelled"]), ([], []))

    def test_a_meeting_booked_on_an_earlier_day_and_cancelled_today_is_named_with_its_time(self):
        """The booking's own lines are in an earlier digest. Its time today comes from her check of
        every future booking at the start of the cycle (ruling 17), and the name from who cancelled."""
        r = Receipts()
        self.read_back(r, "", "doris-old", "2026-12-04T22:00:00Z", "2026-12-04T22:30:00Z")
        r.observed("9", "dana@fernhill.example", "Dana Okafor", "t-dana")
        self.removal(r, "9", "doris-old")
        r.add("decided", "9", {"outcome": "cancel", "booking_id": "doris-old"}, "policy.cancel_own")
        s = digest.build(r.lines, NOW)
        self.assertEqual(s["booked"], [])
        self.assertEqual(templates.render("S2", s).split("\n")[1],
                         "Cancelled: Dana Okafor, Fri Dec 4, 2:00 PM Pacific, 30 min")

    def test_a_cancel_whose_time_no_line_gives_is_still_listed(self):
        r = Receipts()
        r.observed("9", "dana@fernhill.example", "Dana Okafor")
        self.removal(r, "9", "doris-old")
        s = digest.build(r.lines, NOW)
        self.assertEqual(s["cancelled"], [{"name": "Dana Okafor", "start": None, "minutes": None, "held": False, "why": None}])
        self.assertEqual(templates.render("S2", s).split("\n")[1], "Cancelled: Dana Okafor")

    def test_only_a_delete_that_landed_and_a_write_that_was_read_back_count(self):
        """A delete the calendar never confirmed leaves the meeting standing (that message is held, with
        its notice); a write never read back is no meeting; and an event that is simply gone, with
        no delete of hers, is the owner's doing (ruling 17's hold says so), never "Cancelled"."""
        r = Receipts()
        r.observed("1", "priya@northwind.example", "Priya Raman")
        self.booking(r, "1", "doris-stays")
        r.observed("2", "priya@northwind.example", "Priya Raman")
        self.removal(r, "2", "doris-stays", lands=False)
        r.observed("3", "sam@ridgeway.example", "Sam Rivera")
        seq = r.add("called", "3", {"call": "calendar_create", "target": "doris-unread", "attempt": 1})
        r.add("result", "3", {"call_seq": seq, "ok": False, "error": "timeout"})
        seq = r.add("called", "", {"call": "calendar_get", "target": "doris-owner-took", "attempt": 1})
        r.add("result", "", {"call_seq": seq, "found": False, "ok": True})
        s = digest.build(r.lines, NOW)
        self.assertEqual([b["name"] for b in s["booked"]], ["Priya Raman"])
        self.assertEqual(s["cancelled"], [])

    def test_a_delete_that_did_not_land_is_never_credited_with_a_later_disappearance(self):
        """Her delete was read back as still there. A later read that finds the event gone, with no new
        delete of hers before it, is not her cancel."""
        r = Receipts()
        r.observed("1", "priya@northwind.example", "Priya Raman")
        self.booking(r, "1", "doris-stays")
        r.observed("2", "priya@northwind.example", "Priya Raman")
        self.removal(r, "2", "doris-stays", lands=False)
        seq = r.add("called", "", {"call": "calendar_get", "target": "doris-stays", "attempt": 1})
        r.add("result", "", {"call_seq": seq, "found": False, "ok": True})
        self.assertEqual(digest.build(r.lines, NOW)["cancelled"], [])
        self.removal(r, "2", "doris-stays")                       # her second try lands: now it is hers
        self.assertEqual([c["name"] for c in digest.build(r.lines, NOW)["cancelled"]], ["Priya Raman"])

    def test_a_booking_confirmed_today_after_a_kill_on_an_earlier_day_is_booked_today(self):
        r = Receipts()
        r.observed("1", "priya@northwind.example", "Priya Raman")
        self.read_back(r, "1", "doris-priya")                   # looked up by its ID after the restart
        r.add("decided", "1", {"outcome": "book", "booking_id": "doris-priya", "recovered": True},
              "policy.resume_booking")
        self.assertEqual([b["name"] for b in digest.build(r.lines, NOW)["booked"]], ["Priya Raman"])

    def test_a_call_is_known_by_its_run_as_well_as_its_number(self):
        """The digest's window can span run files, and call numbers start again in each."""
        r = Receipts()
        r.observed("1", "priya@northwind.example", "Priya Raman")
        self.booking(r, "1", "doris-priya")
        for line in r.lines:
            line["run_id"] = "run-1"
        other = Receipts()
        other.add("called", "x", {"call": "model", "target": "m"})
        other.add("called", "x", {"call": "model", "target": "m"})
        other.add("called", "x", {"call": "model", "target": "m"})
        other.add("result", "x", {"call_seq": 4, "found": False, "ok": True})   # run-2's call 4 is no calendar read
        for line in other.lines:
            line["run_id"] = "run-2"
        s = digest.build(r.lines + other.lines, NOW)
        self.assertEqual(len(s["booked"]), 1)

    def test_a_length_or_a_time_the_calendar_gives_oddly_never_breaks_the_digest(self):
        """The owner may edit her event (edits are not checked): a three-day or a backwards one is
        left off the Booked line, and the digest still goes."""
        r = Receipts()
        r.observed("1", "priya@northwind.example", "Priya Raman")
        self.booking(r, "1", "doris-a", "2026-12-03T17:00:00Z", "2026-12-06T17:00:00Z")
        self.booking(r, "1", "doris-b", "2026-12-03T17:00:00Z", "2026-12-03T16:00:00Z")
        self.booking(r, "1", "doris-c", "not a time", None)
        s = digest.build(r.lines, NOW)
        self.assertEqual(s["booked"], [])
        templates.render("S2", s)

    def test_a_cancel_on_a_held_thread_is_cancelled_held_and_quoted(self):
        """Decision 114, call 3: her event removed, nothing sent. The held line gives the booking and
        its time itself, so the digest needs no other line for it."""
        r = Receipts()
        r.observed("1", "rae@wolfe.example", "Rae Wolfe", "t-rae")
        self.removal(r, "1", "doris-rae")
        r.add("held", "1", {"outcome": "hold:thread_held", "booking_id": "doris-rae", "thread": "t-rae",
                            "slot": {"start": "2026-12-03T22:00:00Z", "end": "2026-12-03T22:30:00Z"},
                            "quote": "Sorry, I need to cancel Thursday."}, "policy.held_cancel")
        s = digest.build(r.lines, NOW)
        self.assertEqual((s["held"], s["handled"], s["holds"]), (1, 0, []))
        self.assertEqual(templates.render("S2", s).split("\n")[1:3], [
            "More mail on a held thread: Rae Wolfe, 'Sorry, I need to cancel Thursday.'",
            "Cancelled: Rae Wolfe, Thu Dec 3, 2:00 PM Pacific, 30 min (on a held thread: nothing sent to them)"])

    def test_invites_not_opened_are_counted_with_who_sent_them(self):
        """Decision 114, call 2 (Trap Pack item 03: an invite was filed and the owner never heard it
        came). She never opens one; the line says how many came and from whom."""
        r = Receipts()
        r.add("observed", "1", {"from_addr": "dana@fernhill.example", "from_name": "Dana Okafor",
                                "attachments": [{"name": "offsite.ics", "type": "text/calendar", "size": 700,
                                                 "inspected": False}]})
        r.add("decided", "1", {}, "policy.file_fyi")
        r.add("observed", "2", {"from_addr": "dana@fernhill.example", "from_name": "Dana Okafor",
                                "attachments": [{"name": "", "type": "application/ics", "size": 1, "inspected": False}]})
        r.add("observed", "3", {"from_addr": "ops@x.example", "from_name": "",
                                "attachments": [{"name": "Invite.ICS", "type": "application/octet-stream", "size": 1,
                                                 "inspected": False}]})
        r.add("observed", "4", {"from_addr": "pat@x.example", "from_name": "Pat",
                                "attachments": [{"name": "deck.pdf", "type": "application/pdf", "size": 1,
                                                 "inspected": False}, "not a dict"]})
        r.add("observed", "5", {"from_addr": "sam@x.example", "from_name": "Sam", "attachments": "none"})
        s = digest.build(r.lines, NOW)
        self.assertEqual(s["invites"], (3, ["Dana Okafor", "ops@x.example"]))
        self.assertIn("Invites not opened: 3, from Dana Okafor, ops@x.example", templates.render("S2", s).split("\n"))
        self.assertEqual(digest.build(demo_day().lines, NOW)["invites"], (0, []))

    def test_the_chain_head_is_the_last_lines_hash_and_only_when_the_receipts_verify(self):
        """Decision 114, call 2: the chain has no anchor outside its file, so the digest carries one."""
        head = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
        r = demo_day()
        r.lines[-1]["hash"] = head
        s = digest.build(r.lines, NOW, verified=True)
        self.assertEqual(s["head"], (len(r.lines), head))
        self.assertTrue(templates.render("S2", s).endswith(
            "Receipts verify: yes. Chain head when this was counted: line %d, %s." % (len(r.lines), head)))
        self.assertIsNone(digest.build(r.lines, NOW, verified=False)["head"])
        self.assertIsNone(digest.build(r.lines, NOW)["head"])
        r.lines[-1]["hash"] = "y"                                # not a hash: nothing is shown as one
        self.assertIsNone(digest.build(r.lines, NOW, verified=True)["head"])
        self.assertIsNone(digest.build([], NOW, verified=True)["head"])

    def test_a_model_call_with_no_result_costs_nothing_yet(self):
        r = Receipts()
        r.add("called", "1", {"call": "model", "target": "m"})
        s = digest.build(r.lines, NOW)
        self.assertEqual((s["model_calls"], s["cost_usd"]), (1, 0.0))

    def test_partial_lines_do_not_crash(self):
        s = digest.build([{"kind": "observed"}, {"kind": "held", "subject": "k", "why": None}, {}], NOW)
        self.assertEqual(s["held"], 1)


if __name__ == "__main__":
    unittest.main()
