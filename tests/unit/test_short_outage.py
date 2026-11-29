"""A short outage never costs the owner a thread (locked call 12, decision 154).

In a run until stopped (`run`), when the model gives no answer in a way that can pass (no reply at
all, 408, 429, a 5xx) or the calendar does not answer twice before anything is written, the email
that met it is not held: it stays unread, with every email behind it in the pass, one `decided`
line (step wait) says so, and her next pass reads them again in order. An email left unread
caps.OUTAGE_PASSES passes is held as before. A refused key, a finite run (demo, traps) and a
failure once her ledger holds something the message did are held at once, as before. An email
read to its closing line is never opened again by the run, whatever waits after it.

Each test runs the real loop live against the fakes (IMAP, JMAP, CalDAV, the model's HTTP call),
on a faked wall clock, and stops her on the command line once the thing it waits for has happened.
"""

import datetime as dt
import json
import os
from unittest import mock

from doris import caps, ledger as ledger_mod, livetrace, loop, receipts, replay, supervisor
from doris import model as model_mod
from doris.adapters import live
from doris.shapes import CalendarError
from tests.unit.test_live_loop import (API_KEY, ASK, FakeTime, LiveFixture, OWNER, PROSPECT, model_answer,
                                       request, u)
from tests.unit.voice_fakes import make_msg

OTHER = "marcus@brightlane.example"
SAID = ("Tue Dec 1, 8:10 AM Pacific  %s did not answer, and that can pass: %s left unread, nothing booked or sent "
        "for %s. She reads again at her next cycle; an email left unread 3 passes is held for the owner.")
WHY = ("Left unread (%s): the failure can pass, and nothing was booked or sent for this email, so she reads it "
       "again at her next pass (pass %d of 3 it may wait; then it is held).")


def tag(line_or_key):
    key = line_or_key if isinstance(line_or_key, str) else line_or_key["subject"]
    return key.split("@")[0][-6:]


def reply_to_1(n):
    """Email n from the prospect, a reply on the thread email 1 began."""
    return request(n).replace(b"MIME-Version", b"In-Reply-To: <live-1@northwind.example>\r\nMIME-Version")


class Outage(LiveFixture):
    """`run` until stopped, the model called live: self.model_fails(n) says how the n-th HTTP call to
    the model ends (None: it answers), and self.stop_when(test) stops her at the first wait of the
    faked clock where test() is true."""

    def setUp(self):
        super().setUp()
        self.model_fails = lambda n: None
        self.model_answers = lambda n: model_answer()
        patch = mock.patch.object(caps, "MODEL_RETRY_WAIT_S", 0.0)
        patch.start()
        self.addCleanup(patch.stop)

    def post(self, url, headers, body, timeout):
        self.posts.append((url, dict(headers), json.loads(body.decode("utf-8"))))
        fault = self.model_fails(len(self.posts))
        if isinstance(fault, Exception):
            raise fault
        if fault is not None:
            return fault, json.dumps({"type": "error", "error": {"type": "api_error", "message": "x"}}).encode()
        return 200, json.dumps(self.model_answers(len(self.posts))).encode("utf-8")

    def mail_in(self, *numbered):
        """(n, sender) emails in her inbox since her fresh start, read at her 8:10 AM pass."""
        self.go(fresh=True, model_source="live")
        for n, sender in numbered:
            self.inbox.add(request(n, sender="Someone <%s>" % sender), u(2026, 12, 1, 16, 2))
        self.clock = u(2026, 12, 1, 16, 10)

    def run_until(self, test, **kw):
        fake = FakeTime(1000.0, lambda: test() and supervisor.request_stop("live", "cli", state_dir=self.state))
        for patch in (mock.patch.object(loop, "_time", fake.time), mock.patch.object(loop, "_sleep", fake.sleep)):
            patch.start()
            self.addCleanup(patch.stop)
        fields = dict(cycles=None, cycle_s=600.0, model_source="live", retry_wait_s=0)
        fields.update(kw)
        return self.go(**fields)

    def lines(self, s):
        return receipts.read_lines(s.receipts_path)

    def seen(self, s):
        """The emails she opened, in order, by the number in their Message-ID."""
        return [tag(l) for l in self.lines(s) if l["kind"] == "observed" and l["payload"].get("step") != "start"]

    def calls(self, s, *names):
        return [(l["payload"]["call"], tag(l)) for l in self.lines(s)
                if l["kind"] == "called" and l["payload"]["call"] in names]

    def bookings(self):
        with ledger_mod.Ledger(self.ledger_path(), create=False) as db:
            return [(r["message_key"].split("@")[0][-6:], r["state"]) for r in db._all("SELECT * FROM bookings")]

    def waits(self, s):
        return [l for l in self.lines(s) if l["kind"] == "decided" and l["payload"].get("step") == "wait"]

    def closing(self, s):
        return [l["payload"]["outcome"] for l in self.lines(s)
                if l["kind"] in ("decided", "held") and "outcome" in l["payload"]]

    def prospect_mail(self, who=PROSPECT):
        return [data for _, rcpts, data in self.jmap.delivered if who in rcpts]

    def owner_mail(self):
        return [data for _, rcpts, data in self.jmap.delivered if rcpts == [OWNER]]

    def statuses(self):
        with ledger_mod.Ledger(self.ledger_path(), create=False) as db:
            return [(r["status"], r["outcome"]) for r in db._all("SELECT status, outcome FROM messages ORDER BY rowid")]

    def ledger_path(self):
        return os.path.join(self.state, "ledger.sqlite")


class ModelOutage(Outage):
    def test_a_model_that_times_out_leaves_the_email_unread_and_her_next_pass_answers_it(self):
        self.mail_in((1, PROSPECT))
        self.model_fails = lambda n: TimeoutError("timed out") if n <= 2 else None     # her first pass: both tries
        s = self.run_until(lambda: self.prospect_mail())
        (wait,) = self.waits(s)
        self.assertEqual({k: wait["payload"][k] for k in ("step", "action", "waits_on", "wait", "of")},
                         {"step": "wait", "action": "wait", "waits_on": "model_down", "wait": 1, "of": 3})
        self.assertEqual(wait["why"], {"code": "wait.outage", "text": WHY % ("model_down", 1)})
        # held never, answered once: the booking and its confirmation at her next pass, ten minutes on
        self.assertEqual(self.closing(s), ["book"])
        self.assertEqual((s.handled, s.held, s.bookings, s.sends, s.errors, s.human_approvals), (1, 0, 1, 1, 0, 0))
        self.assertEqual(len(self.prospect_mail()), 1)
        self.assertEqual(self.owner_mail(), [])
        self.assertEqual(self.statuses(), [("done", "book")])
        self.assertEqual(self.said[0], SAID % ("The model", "1 email", "it"))
        lines = self.lines(s)
        model_results = [r["payload"]["ok"] for r in lines if r["kind"] == "result" and "tokens_in" in r["payload"]]
        self.assertEqual(model_results, [False, True])               # one receipt for each call, the failed one too
        self.assertLess(wait["seq"], next(l["seq"] for l in lines if l["payload"].get("outcome") == "book"))
        self.assertEqual(len(self.posts), 3)                         # two tries, then the pass that answered
        self.assertTrue(s.verify_ok)

    def test_the_trace_counts_the_email_once_and_replay_steps_through_the_wait(self):
        self.mail_in((1, PROSPECT))
        self.model_fails = lambda n: TimeoutError("timed out") if n <= 2 else None
        s = self.run_until(lambda: self.prospect_mail())
        lines = self.lines(s)
        counts = livetrace.counts(lines)
        self.assertEqual((counts["messages"], counts["handled"], counts["held"], counts["errors"]), (1, 1, 0, 0))
        self.assertEqual(replay._counted(lines)["messages"], 1)
        self.assertIn("left unread (model_down): read again at her next pass (pass 1 of 3 it may wait)",
                      [livetrace._event(l) for l in lines])
        told = replay.render(lines, s.receipts_path)
        self.assertIn("Message 1 of 1", told)                        # one block: the wait and the read after it
        self.assertIn("Decided", told)
        self.assertIn(WHY % ("model_down", 1), told)
        self.assertEqual(livetrace.judge_run(s.receipts_path, 4), ("pass", None))

    def test_an_email_left_unread_three_passes_is_held_as_before(self):
        self.mail_in((1, PROSPECT))
        self.model_fails = lambda n: TimeoutError("timed out")       # it never comes back
        s = self.run_until(lambda: self.owner_mail())
        self.assertEqual([w["payload"]["wait"] for w in self.waits(s)], [1, 2, 3])
        self.assertEqual(self.closing(s), ["hold:no_model"])
        self.assertEqual((s.handled, s.held, s.bookings, s.human_approvals), (0, 1, 0, 0))
        self.assertEqual(self.prospect_mail(), [])                   # nothing to the sender, ever
        self.assertEqual(len(self.owner_mail()), 1)                  # the one notice, on her fourth pass
        self.assertEqual(len(self.posts), 8)                         # two tries a pass, four passes
        self.assertEqual(self.statuses(), [("held", "hold:no_model")])
        self.assertEqual(len([t for t in self.said if "did not answer, and that can pass" in t]), 3)
        self.assertTrue(s.verify_ok)

    def test_a_refused_key_is_held_at_once(self):
        self.mail_in((1, PROSPECT))
        self.model_fails = lambda n: 401
        s = self.run_until(lambda: self.owner_mail())
        self.assertEqual(self.waits(s), [])
        self.assertEqual(self.closing(s), ["hold:no_model"])
        self.assertEqual(len(self.posts), 2)                         # her one pass: the call and its retry
        self.assertEqual(self.prospect_mail(), [])

    def test_a_rate_limit_and_a_server_error_can_pass_and_a_refusal_cannot(self):
        for status, can_pass in ((408, True), (429, True), (500, True), (503, True), (529, True),
                                 (400, False), (401, False), (402, False), (403, False), (404, False), (413, False)):
            with self.subTest(status=status):
                m = model_mod.Model("live", model_id="claude-sonnet-5-5", sleep=lambda s: None,
                                    http_post=lambda *a: (status, b"{}"), scan=lambda msg: None,
                                    env={"ANTHROPIC_API_KEY": API_KEY})
                self.assertFalse(m.classify(make_msg()).ok)
                self.assertEqual(m.last_can_pass, can_pass)

    def test_the_second_try_says_whether_it_can_pass(self):
        for first, second, can_pass in ((500, 401, False), (401, 500, True), (429, 400, False)):
            with self.subTest(first=first, second=second):
                answers = [(first, b"{}"), (second, b"{}")]
                m = model_mod.Model("live", model_id="claude-sonnet-5-5", sleep=lambda s: None,
                                    http_post=lambda *a: answers.pop(0), scan=lambda msg: None,
                                    env={"ANTHROPIC_API_KEY": API_KEY})
                self.assertFalse(m.classify(make_msg()).ok)
                self.assertEqual(m.last_can_pass, can_pass)

    def test_a_call_that_recovers_on_its_retry_or_a_run_with_no_key_cannot_pass(self):
        def gone(*a):
            raise OSError("connection reset")
        m = model_mod.Model("live", model_id="claude-sonnet-5-5", sleep=lambda s: None, http_post=gone,
                            scan=lambda msg: None, env={"ANTHROPIC_API_KEY": API_KEY})
        self.assertFalse(m.classify(make_msg()).ok)
        self.assertTrue(m.last_can_pass)                             # no answer at all, twice
        m.http_post = lambda *a: (200, json.dumps(model_answer()).encode("utf-8"))
        self.assertTrue(m.classify(make_msg()).ok)
        self.assertFalse(m.last_can_pass)                            # each call starts clean
        m.env = {}
        self.assertFalse(m.classify(make_msg()).ok)
        self.assertFalse(m.last_can_pass)                            # no key: the next try ends the same

    def test_a_finite_run_holds_at_once_as_before(self):
        self.mail_in((1, PROSPECT))
        self.model_fails = lambda n: TimeoutError("timed out")
        fake = FakeTime(1000.0)
        for patch in (mock.patch.object(loop, "_time", fake.time), mock.patch.object(loop, "_sleep", fake.sleep)):
            patch.start()
            self.addCleanup(patch.stop)
        s = self.go(cycles=1, model_source="live", retry_wait_s=0)
        self.assertEqual(self.waits(s), [])
        self.assertEqual(self.closing(s), ["hold:no_model"])
        self.assertEqual(len(self.owner_mail()), 1)

    def test_the_email_behind_it_stays_unread_too_and_both_are_answered_in_order(self):
        self.mail_in((1, PROSPECT), (2, OTHER))
        self.model_fails = lambda n: TimeoutError("timed out") if n <= 2 else None
        s = self.run_until(lambda: self.prospect_mail() and self.prospect_mail(OTHER))
        (wait,) = self.waits(s)                                      # one line, on the email that met the outage
        self.assertIn("live-1@", wait["subject"])
        self.assertEqual(self.said[0], SAID % ("The model", "2 emails", "them"))
        lines = self.lines(s)
        seen = [l["subject"] for l in lines if l["kind"] == "observed" and l["payload"].get("step") != "start"]
        self.assertEqual([x.split("@")[0][-6:] for x in seen], ["live-1", "live-1", "live-2"])   # 2 never opened early
        self.assertEqual(len(self.posts), 4)                         # no call for the second email in the outage
        self.assertEqual((s.handled, s.held), (2, 0))
        self.assertEqual(livetrace.counts(lines)["messages"], 2)
        self.assertEqual([st for st, _ in self.statuses()], ["done", "done"])
        self.assertTrue(s.verify_ok)

    def test_a_stop_while_it_waits_names_it_as_dropped_and_the_next_run_reads_it(self):
        self.mail_in((1, PROSPECT))
        self.model_fails = lambda n: TimeoutError("timed out") if n <= 2 else None
        s = self.run_until(lambda: True)                             # stopped at her first wait, the email unread
        self.assertEqual(len(self.waits(s)), 1)
        self.assertEqual(self.closing(s), [])
        self.assertEqual(self.statuses(), [("fetched", None)])
        (halted,) = [l["payload"] for l in self.lines(s) if l["kind"] == "halted"]
        self.assertEqual([d["kind"] for d in halted["dropped"]], ["message"])
        self.assertIn("live-1@", halted["dropped"][0]["message"])
        self.assertEqual(livetrace.counts(self.lines(s))["messages"], 1)     # opened once, left unread: one message
        self.assertEqual(self.prospect_mail(), [])
        supervisor.resume("live", state_dir=self.state)
        again = self.go(model_source="live", retry_wait_s=0)         # one pass after the resume
        self.assertEqual(self.closing(again), ["book"])
        self.assertEqual(len(self.prospect_mail()), 1)
        self.assertEqual(self.statuses(), [("done", "book")])

    def test_the_days_digest_waits_with_the_email_and_goes_at_the_pass_that_reads_it(self):
        self.mail_in((1, PROSPECT))
        self.clock = u(2026, 12, 2, 1, 0)                            # 5:00 PM Pacific: the day's digest is due
        self.model_fails = lambda n: TimeoutError("timed out") if n <= 2 else None
        seen_at_first_wait = []

        def test():
            seen_at_first_wait.append(len(self.owner_mail()))
            return self.owner_mail()
        s = self.run_until(test, digest=True)
        self.assertEqual(seen_at_first_wait[0], 0)                   # the outage pass sent nothing: no digest yet
        (digest,) = self.owner_mail()
        self.assertIn(b"Subject: Handled 1, held 0, human approvals 0. Tue Dec 1", digest)
        self.assertEqual(self.closing(s), ["offer"])                 # answered at the pass after the outage

    def test_the_senders_stop_while_their_email_waits_closes_it_with_nothing_sent(self):
        self.mail_in((1, PROSPECT))
        added = []

        def test():
            if not added and any("did not answer, and that can pass" in t for t in self.said):
                self.inbox.add(reply_to_1(2).replace(ASK.encode("ascii"), b"stop"), u(2026, 12, 1, 16, 5))
                added.append(1)
            return len(self.said) >= 3                               # the outage, then a line for each of the two
        self.model_fails = lambda n: TimeoutError("timed out") if n <= 2 else None
        s = self.run_until(test)
        self.assertEqual(self.closing(s), ["suppress", "dropped"])   # their stop first, then the email that waited
        self.assertEqual(self.prospect_mail(), [])
        self.assertEqual(self.owner_mail(), [])
        self.assertEqual(len(self.posts), 2)                         # the model is not asked about it again
        self.assertEqual(len(self.waits(s)), 1)


class CalendarOutage(Outage):
    def reads_fail(self, which):
        """LiveCalendar.query, refusing these calls of the run (1 is its first)."""
        real, asked = live.LiveCalendar.query, []

        def query(cal, start, end):
            asked.append(start)
            if len(asked) in which:
                raise CalendarError("503 from the calendar server")
            return real(cal, start, end)

        patch = mock.patch.object(live.LiveCalendar, "query", query)
        patch.start()
        self.addCleanup(patch.stop)
        return asked

    def test_a_calendar_that_does_not_answer_twice_leaves_the_email_unread_and_her_next_pass_books_it(self):
        self.mail_in((1, PROSPECT))
        self.reads_fail({1, 2})                                      # her read and its retry, before any write
        s = self.run_until(lambda: self.prospect_mail())
        (wait,) = self.waits(s)
        self.assertEqual((wait["payload"]["waits_on"], wait["payload"]["wait"], wait["payload"]["retried"]),
                         ("calendar_down", 1, True))
        self.assertEqual(wait["why"]["text"], WHY % ("calendar_down", 1))
        self.assertEqual(self.said[0], SAID % ("The calendar", "1 email", "it"))
        self.assertEqual(self.closing(s), ["book"])
        self.assertEqual((s.handled, s.held, s.bookings, s.errors, s.human_approvals), (1, 0, 1, 0, 0))
        self.assertEqual(self.owner_mail(), [])
        self.assertEqual(len(self.prospect_mail()), 1)
        lines = self.lines(s)
        creates = [l for l in lines if l["kind"] == "called" and l["payload"]["call"] == "calendar_create"]
        self.assertEqual(len(creates), 1)                            # written once, on the pass that read
        self.assertLess(wait["seq"], creates[0]["seq"])
        with ledger_mod.Ledger(self.ledger_path(), create=False) as db:
            actions = [(r["kind"], r["state"], r["outcome"]) for r in db._all("SELECT * FROM actions ORDER BY id")
                       if r["kind"] == "book"]
            bookings = [r["state"] for r in db._all("SELECT state FROM bookings")]
        self.assertEqual(actions, [("book", "finished", "wait"), ("book", "finished", "book")])
        self.assertEqual(bookings, ["confirmed"])
        self.assertTrue(s.verify_ok)

    def test_a_calendar_down_three_passes_is_held_as_before(self):
        self.mail_in((1, PROSPECT))
        self.reads_fail(set(range(1, 100)))
        s = self.run_until(lambda: self.owner_mail())
        self.assertEqual([w["payload"]["wait"] for w in self.waits(s)], [1, 2, 3])
        self.assertEqual(self.closing(s), ["hold:calendar_down"])
        self.assertEqual(self.prospect_mail(), [])
        self.assertEqual(len(self.owner_mail()), 1)
        with ledger_mod.Ledger(self.ledger_path(), create=False) as db:
            self.assertEqual(db._all("SELECT state FROM bookings"), [])   # nothing was ever written down as booked
        self.assertTrue(s.verify_ok)

    def test_the_gates_own_re_read_failing_is_held_as_before(self):
        """Her read goes and the gate's re-read (G11) fails twice: her ledger holds the booking by
        then, so nothing is waited out. The gate blocks the write and the email is held, as before."""
        self.mail_in((1, PROSPECT))
        self.reads_fail({2, 3})
        s = self.run_until(lambda: self.owner_mail())
        self.assertEqual(self.waits(s), [])
        self.assertEqual(self.closing(s), ["hold:gate_blocked"])
        self.assertEqual(self.prospect_mail(), [])
        creates = [l for l in self.lines(s) if l["kind"] == "called" and l["payload"]["call"] == "calendar_create"]
        self.assertEqual(creates, [])

    def test_a_failure_after_her_event_is_written_is_never_waited_out(self):
        """Once her event is on the calendar the failure is hers to settle now, as before: held, never
        left unread (the read-back after a write is the calendar write path, not a short outage)."""
        self.mail_in((1, PROSPECT))
        self.reads_fail({3, 4})                                      # the span's re-read after her write, twice
        s = self.run_until(lambda: self.owner_mail())
        self.assertEqual(self.waits(s), [])
        self.assertEqual(self.closing(s), ["hold:calendar_down"])
        self.assertEqual(self.prospect_mail(), [])
        creates = [l for l in self.lines(s) if l["kind"] == "called" and l["payload"]["call"] == "calendar_create"]
        self.assertEqual(len(creates), 1)


class ReadOnce(Outage):
    """An email finished in a pass that then meets an outage is done: this run never opens it again.
    (Found by the review of PR #61: its entry in the unread list outlived its closing line.)"""

    def test_an_email_answered_after_its_wait_is_not_read_again_when_the_one_behind_it_waits(self):
        self.mail_in((1, PROSPECT), (2, OTHER))
        # pass 1: calls 1, 2 fail (email 1 waits, email 2 behind it). pass 2: call 3 answers email 1; calls 4, 5
        # fail (email 2 waits). pass 3: call 6 answers email 2, and email 1, finished, is not opened again.
        self.model_fails = lambda n: TimeoutError("timed out") if n in (1, 2, 4, 5) else None
        s = self.run_until(lambda: self.prospect_mail() and self.prospect_mail(OTHER))
        self.assertEqual(self.seen(s), ["live-1", "live-1", "live-2", "live-2"])
        self.assertEqual(len(self.closing(s)), 2)                    # one closing line for each email
        self.assertEqual(len(self.posts), 6)
        self.assertEqual((s.handled, s.held), (2, 0))
        self.assertEqual(livetrace.counts(self.lines(s))["messages"], 2)
        self.assertEqual(replay._counted(self.lines(s))["messages"], 2)
        self.assertEqual((len(self.prospect_mail()), len(self.prospect_mail(OTHER))), (1, 1))
        first, second = self.waits(s)
        self.assertEqual([tag(k) for k in first["payload"]["behind"]], ["live-2"])     # the one left behind, named
        self.assertEqual((tag(second), second["payload"]["wait"], second["payload"]["behind"]), ("live-2", 2, []))
        self.assertTrue(s.verify_ok)

    def test_an_email_superseded_after_its_wait_is_not_read_again_and_moves_nothing(self):
        self.mail_in((1, PROSPECT))
        added = []

        def test():
            if not added and any("did not answer, and that can pass" in t for t in self.said):
                self.inbox.add(reply_to_1(2), u(2026, 12, 1, 16, 5))             # the sender's own follow-up
                self.inbox.add(request(3, sender="Someone <%s>" % OTHER), u(2026, 12, 1, 16, 6))
                added.append(1)
            return bool(self.prospect_mail(OTHER))
        # pass 1: calls 1, 2 fail (email 1 waits). pass 2: email 1 gives way to email 2, call 3 books email 2,
        # calls 4, 5 fail (email 3 waits). pass 3: call 6 answers email 3; email 1 stays closed.
        self.model_fails = lambda n: TimeoutError("timed out") if n in (1, 2, 4, 5) else None
        s = self.run_until(test)
        self.assertEqual(self.seen(s), ["live-1", "live-1", "live-2", "live-3", "live-3"])
        closing = self.closing(s)
        self.assertEqual(closing[:2], ["superseded", "book"])
        self.assertEqual(len(closing), 3)
        self.assertEqual(self.calls(s, "calendar_delete"), [])       # the newer email's meeting stands
        self.assertIn(("live-2", "confirmed"), self.bookings())
        self.assertEqual(len(self.prospect_mail()), 1)               # its confirmation, and nothing after it
        self.assertEqual(len(self.posts), 6)

    def test_an_email_filed_after_its_wait_is_not_read_again_and_never_held(self):
        self.mail_in((1, PROSPECT), (2, OTHER))
        # pass 1: calls 1, 2 fail. pass 2: call 3 files email 1; from call 4 the model is gone for good.
        self.model_fails = lambda n: TimeoutError("timed out") if n in (1, 2) or n >= 4 else None
        self.model_answers = lambda n: model_answer("fyi")
        s = self.run_until(lambda: self.owner_mail())
        self.assertEqual(self.closing(s), ["file", "hold:no_model"])
        self.assertEqual(self.seen(s), ["live-1", "live-1", "live-2", "live-2", "live-2"])
        self.assertEqual([(tag(w), w["payload"]["wait"]) for w in self.waits(s)],
                         [("live-1", 1), ("live-2", 2), ("live-2", 3)])
        self.assertEqual(len(self.owner_mail()), 1)                  # one notice: email 2, on its fourth pass
        self.assertEqual(self.prospect_mail(), [])
        self.assertEqual(len(self.posts), 9)

    def test_a_second_copy_of_a_waiting_email_is_closed_once(self):
        self.go(fresh=True, model_source="live")
        self.inbox.add(request(1), u(2026, 12, 1, 16, 2))
        self.inbox.add(request(1), u(2026, 12, 1, 16, 3))            # the same Message-ID, delivered twice
        self.clock = u(2026, 12, 1, 16, 10)
        self.model_fails = lambda n: TimeoutError("timed out") if n <= 4 else None      # two passes of outage
        s = self.run_until(lambda: self.prospect_mail())
        self.assertEqual(self.closing(s), ["skip", "book"])
        counts = livetrace.counts(self.lines(s))
        self.assertEqual((counts["messages"], counts["handled"]), (1, 1))       # one message, one repeat of it
        self.assertEqual(len(self.prospect_mail()), 1)


class Killed(BaseException):
    pass


class CalendarPaths(CalendarOutage):
    """The other reads that can wait (an offer's, a move's), and the one that cannot: a failure once
    her ledger holds a booking row for the email."""

    def long_reads_fail(self, when):
        """LiveCalendar.query, refusing her read of the whole offer window while when() is true."""
        real = live.LiveCalendar.query

        def query(cal, start, end):
            if when(end - start > dt.timedelta(days=1)):
                raise CalendarError("503 from the calendar server")
            return real(cal, start, end)
        patch = mock.patch.object(live.LiveCalendar, "query", query)
        patch.start()
        self.addCleanup(patch.stop)

    def said_waits(self):
        return len([t for t in self.said if "did not answer, and that can pass" in t])

    def test_an_offer_whose_read_fails_twice_waits_and_goes_once(self):
        self.mail_in((1, PROSPECT), (2, OTHER))                      # both ask for the same time
        failed = []

        def when(long):
            if long and len(failed) < 2:
                failed.append(1)
                return True
            return False
        self.long_reads_fail(when)
        s = self.run_until(lambda: self.prospect_mail() and self.prospect_mail(OTHER))
        self.assertEqual(self.closing(s), ["book", "offer"])
        self.assertEqual([(tag(w), w["payload"]["waits_on"], w["payload"]["wait"]) for w in self.waits(s)],
                         [("live-2", "calendar_down", 1)])
        self.assertEqual(self.seen(s), ["live-1", "live-2", "live-2"])   # the booked one is not opened again
        self.assertEqual((len(self.prospect_mail()), len(self.prospect_mail(OTHER))), (1, 1))
        self.assertEqual(self.bookings(), [("live-1", "confirmed")])
        self.assertTrue(s.verify_ok)

    def test_a_move_waits_at_each_of_its_reads_and_then_moves_once(self):
        self.mail_in((1, PROSPECT))
        self.model_answers = lambda n: model_answer("meeting_request" if n == 1 else "move")
        on = []
        # the move's read of its new time fails on its first pass, its read of her window on its second
        self.long_reads_fail(lambda long: bool(on) and ((self.said_waits() == 0 and not long)
                                                        or (self.said_waits() == 1 and long)))

        def test():
            if not on and self.prospect_mail():
                self.inbox.add(reply_to_1(2), u(2026, 12, 1, 16, 5))
                on.append(1)
            return len(self.prospect_mail()) >= 2 or self.owner_mail()
        s = self.run_until(test)
        self.assertEqual(self.closing(s), ["book", "move"])
        self.assertEqual([(tag(w), w["payload"]["waits_on"], w["payload"]["wait"]) for w in self.waits(s)],
                         [("live-2", "calendar_down", 1), ("live-2", "calendar_down", 2)])
        self.assertEqual(self.calls(s, "calendar_create", "calendar_delete"),
                         [("calendar_create", "live-1"), ("calendar_delete", "live-2")])   # one delete, after both waits
        self.assertEqual(len(self.prospect_mail()), 2)               # the confirmation, then one answer to the move
        self.assertEqual(self.owner_mail(), [])
        self.assertEqual(self.bookings(), [("live-1", "cancelled")])
        self.assertTrue(s.verify_ok)

    def test_a_booking_written_down_before_a_kill_is_held_at_once_when_the_calendar_then_fails(self):
        """Her ledger holds a booking row for this email (a kill came at the write): a calendar read
        that then fails twice is not waited out. Held, as before, with nothing booked."""
        self.mail_in((1, PROSPECT))

        def die(cal, bid, data):
            raise Killed()
        with mock.patch.object(live.LiveCalendar, "create_only", die):
            with self.assertRaises(Killed):
                self.go(cycles=1, model_source="live", retry_wait_s=0)
        self.assertEqual(self.bookings(), [("live-1", "intent")])
        self.reads_fail(set(range(1, 100)))
        s = self.run_until(lambda: self.owner_mail())
        self.assertEqual(self.waits(s), [])
        self.assertEqual(self.closing(s), ["hold:calendar_down"])
        self.assertEqual(self.prospect_mail(), [])
        self.assertEqual(len(self.owner_mail()), 1)
        self.assertEqual(self.bookings(), [("live-1", "blocked")])
