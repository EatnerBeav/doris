"""One count for every screen (perfection.md item 5).

counts.sort and counts.tally are the only place "handled" and "held" are counted. The first class
holds the rules on small hand-built days. The second runs the committed demo day twice, once as it is
and once with every email delivered a second time under another file name (what a judge does who
copies a demo email to make a test of their own), and holds the story, the watch page, replay and a
live trace's manifest to the same numbers on both.
"""

import os
import shutil
import tempfile
import unittest

from doris import counts, livetrace, loop, receipts, replay, story, watch
from tests.unit import demo_sandbox
from tests.unit.test_story import Day

OWNER = "whizz@fastmail.com"
DORIS = "doris.htm@fastmail.com"
DUP = {"code": "screen.duplicate", "text": "A repeat of a message already handled: dropped."}


def line(kind, payload=None, subject="", why=None, seq=None):
    out = {"kind": kind, "subject": subject, "payload": payload or {}}
    if why is not None:
        out["why"] = why
    if seq is not None:
        out["seq"] = seq
    return out


def seen(subject, **payload):
    return line("observed", payload, subject)


def closed(subject, outcome="file", why=None):
    return line("decided", {"outcome": outcome}, subject, why)


def held(subject, reason="money"):
    return line("held", {"outcome": "hold:" + reason}, subject, {"code": "hold." + reason, "text": "Held."})


def repeat(subject):
    return [seen(subject), closed(subject, "skip", DUP)]


START = line("observed", {"step": "start", "mode": "sandbox", "model_source": "replayed"})


class TheRules(unittest.TestCase):

    def numbers(self, lines, *keys):
        t = counts.tally(lines)
        return tuple(t[k] for k in keys)

    def test_handled_held_and_unfinished_add_up_to_the_emails(self):
        day = [START, seen("a"), closed("a"), seen("b"), held("b"), seen("c")]
        self.assertEqual(counts.sort(day), {"a": "handled", "b": "held", "c": "unfinished"})
        self.assertEqual(self.numbers(day, "emails", "handled", "held", "unfinished", "repeats"), (3, 1, 1, 1, 0))
        self.assertEqual(counts.tally(day)["steps"], len(day))

    def test_a_repeat_is_never_a_second_message(self):
        # the loop closes a repeat in the same batch before the message itself
        day = [START] + repeat("a") + [seen("a"), closed("a", "book")]
        self.assertEqual(counts.sort(day), {"a": "handled"})
        self.assertEqual(self.numbers(day, "emails", "handled", "held", "repeats"), (1, 1, 0, 1))

    def test_a_repeat_after_a_hold_leaves_the_hold_standing(self):
        day = [START, seen("a"), held("a")] + repeat("a")
        self.assertEqual(counts.sort(day), {"a": "held"})
        self.assertEqual(self.numbers(day, "emails", "handled", "held", "repeats"), (1, 0, 1, 1))

    def test_a_repeat_alone_is_no_message(self):
        # its first delivery is in an earlier run's file: this file holds the repeat only
        day = [START] + repeat("a")
        self.assertEqual(counts.sort(day), {})
        self.assertEqual(self.numbers(day, "emails", "handled", "held", "unfinished", "repeats"), (0, 0, 0, 0, 1))

    def test_a_repeat_closed_before_its_message_finished_leaves_it_unfinished(self):
        day = [START] + repeat("a") + [seen("a")]
        self.assertEqual(counts.sort(day), {"a": "unfinished"})

    def test_once_held_a_message_stays_held(self):
        day = [START, seen("a"), held("a"), seen("a"), closed("a", "dropped")]
        self.assertEqual(counts.sort(day), {"a": "held"})
        self.assertEqual(self.numbers(day, "handled", "held"), (0, 1))

    def test_a_hold_is_read_from_the_kind_or_the_outcome(self):
        day = [START, seen("a"), line("decided", {"outcome": "hold:unsure"}, "a")]
        self.assertEqual(counts.sort(day), {"a": "held"})

    def test_a_held_check_of_her_own_booking_is_held_and_is_not_an_email(self):
        day = [START, seen("a"), closed("a", "book"), seen("booking:doris-1", step="booking_check"),
               held("booking:doris-1", "owner_removed")]
        self.assertEqual(self.numbers(day, "emails", "handled", "held", "held_bookings"), (1, 1, 1, 1))
        self.assertEqual(counts.sort(day), {"a": "handled", "booking:doris-1": "held"})

    def test_a_sender_cannot_name_a_message_into_a_booking_check(self):
        # the subject is a sender's Message-ID: only her own check line makes a booking check
        day = [START, seen("booking:doris-1"), closed("booking:doris-1")]
        self.assertEqual(self.numbers(day, "emails", "handled", "held_bookings"), (1, 1, 0))

    def test_a_closing_line_that_names_no_message_is_one_message(self):
        day = [START, closed(""), held("")]
        self.assertEqual(self.numbers(day, "handled", "held"), (1, 1))

    def test_human_approvals_are_counted_from_the_kind_and_from_the_payload(self):
        day = [START, line("approved"), line("decided", {"human_approval": True, "step": "x"}),
               line("decided", {"human_approval": "yes"})]
        self.assertEqual(counts.tally(day)["human_approvals"], 2)
        self.assertEqual(counts.tally([START, seen("a"), closed("a")])["human_approvals"], 0)

    def test_a_replayed_call_with_no_recorded_answer_is_not_a_model_call(self):
        day = [START,
               line("called", {"call": "model", "source": "replayed"}, "a", seq=2),
               line("result", {"call_seq": 2, "ok": True, "cost_usd": 0.004}, "a", seq=3),
               line("called", {"call": "model", "source": "replayed"}, "b", seq=4),
               line("result", {"call_seq": 4, "ok": False, "error": "no recorded answer for this request"}, "b",
                    seq=5),
               line("called", {"call": "model", "source": "replayed"}, "c", seq=6)]      # cut off: no result
        self.assertEqual(self.numbers(day, "model_calls", "model_unanswered"), (1, 1))

    def test_a_live_call_is_a_call_whether_or_not_it_was_answered(self):
        day = [line("observed", {"step": "start", "model_source": "live"}),
               line("called", {"call": "model", "source": "live"}, "a", seq=2),
               line("result", {"call_seq": 2, "ok": False, "error": "timeout"}, "a", seq=3),
               line("called", {"call": "model"}, "b", seq=4),           # an older line: the run's start says live
               line("called", {"call": "send"}, "b", seq=5)]
        self.assertEqual(self.numbers(day, "model_calls", "model_unanswered"), (2, 0))

    def test_each_run_of_a_day_numbers_its_lines_from_one(self):
        run = [START, line("called", {"call": "model", "source": "replayed"}, "a", seq=2),
               line("result", {"call_seq": 2, "ok": True}, "a", seq=3)]
        self.assertEqual(counts.tally(run + run)["model_calls"], 2)

    def test_odd_values_are_counted_as_nothing_and_never_raise(self):
        odd = [None, 7, "x", {}, {"kind": []}, line("called", {"call": "model"}, seq=[2]),
               line("result", {"call_seq": {}, "ok": []}), {"kind": "decided", "subject": [], "payload": []},
               {"kind": "held", "subject": {}, "payload": {"outcome": []}, "why": []},
               {"kind": "observed", "subject": 5, "payload": {"step": []}}]
        t = counts.tally(odd)
        self.assertEqual((t["emails"], t["handled"], t["held"], t["model_calls"], t["human_approvals"]),
                         (1, 0, 1, 0, 0))
        self.assertEqual(counts.sort(odd), {("", 8): "held"})


class TheStoryOfARepeat(unittest.TestCase):
    """What a judge saw: a copied email took the hold off "Needs Shane" and added an email to the day."""

    def held_day(self):
        d = Day()
        d.mail("m1", "Elena Voss", "elena@harborline.example")
        d.send("m1", "S1", {}, to="owner")
        d.close("m1", "hold:money", "hold.money", held=True)
        return d

    def again(self, d, subject="m1"):
        d.mail(subject, "Elena Voss", "elena@harborline.example")
        d.close(subject, "skip", "screen.duplicate")

    def test_a_repeat_after_a_hold_keeps_the_hold_on_the_owners_list(self):
        d = self.held_day()
        before = story.build(d.lines)
        self.again(d)
        s = story.build(d.lines)
        self.assertEqual(s["needs"], before["needs"])
        self.assertEqual(s["needs"]["rows"][0][1:], ["Elena Voss", "money, legal or a complaint"])
        self.assertEqual(s["threads"], before["threads"])
        self.assertEqual(s["headline"], "1 email came in: 0 handled by her (0 answered, 0 needed no reply), 1 held for "
                                        "Shane. 0 meetings on his calendar. 1 repeat of mail she already had was "
                                        "dropped. 0 human approvals.")

    def test_a_day_of_nothing_but_a_repeat_is_no_new_mail(self):
        d = Day()
        d.call("", "mail_fetch", "inbox", {"ok": True, "count": 1})
        self.again(d)
        s = story.build(d.lines)
        self.assertEqual(s["headline"], "No new mail: the inbox held 1 message, none of them new to her. 1 repeat of "
                                        "mail she already had was dropped. 0 human approvals.")
        self.assertEqual((s["needs"]["rows"], s["threads"]["rows"], s["quiet"]), ([], [], True))

    def test_a_message_once_held_is_told_as_held_whatever_a_later_line_says(self):
        d = self.held_day()
        d.mail("m1", "Elena Voss", "elena@harborline.example")
        d.close("m1", "dropped", "screen.silenced_sender")
        s = story.build(d.lines)
        self.assertEqual(s["needs"]["title"].split(":")[0], "Needs Shane (1)")
        self.assertIn("0 handled by her", s["headline"])
        self.assertIn("1 held for Shane", s["headline"])


class EveryDemoEmailDeliveredTwice(unittest.TestCase):
    """The committed demo day, and the same day with a second copy of every email in the inbox."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="doris-counts-")
        cls.plain = cls.day("plain", twice=False)
        cls.twice = cls.day("twice", twice=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def day(cls, name, twice):
        sandbox = demo_sandbox.copy_committed(os.path.join(cls.tmp, name, "sandbox"))
        inbox = os.path.join(sandbox, "inbox")
        mail = demo_sandbox.mail_names(inbox)
        if twice:
            for eml in mail:
                shutil.copyfile(os.path.join(inbox, eml), os.path.join(inbox, "zz-again-" + eml))
        cfg = loop.RunConfig(mode="throwaway", run_name="model-stub-sandbox-test",
                             state_dir=os.path.join(cls.tmp, name, "state"), sandbox_root=sandbox,
                             owner_addr=OWNER, doris_addr=DORIS, model_source="stub", clock_mode="advance",
                             digest=True)
        summary = loop.run(cfg)
        return {"mail": len(mail), "summary": summary, "lines": receipts.read_lines(summary.receipts_path)}

    def test_the_plain_day_is_thirteen_handled_and_two_held(self):
        t = counts.tally(self.plain["lines"])
        self.assertEqual((t["emails"], t["handled"], t["held"], t["unfinished"], t["repeats"], t["human_approvals"]),
                         (15, 13, 2, 0, 0, 0))
        self.assertEqual(self.plain["mail"], 15)

    def test_a_second_copy_of_every_email_changes_no_count(self):
        plain, twice = counts.tally(self.plain["lines"]), counts.tally(self.twice["lines"])
        # 14 of the 15: the unreadable email has no duplicate screen before it, so its copy is quarantined
        # again under the same subject, which is still one message
        self.assertEqual(twice["repeats"], self.plain["mail"] - 1)
        for key in ("emails", "handled", "held", "held_bookings", "unfinished", "human_approvals", "model_calls"):
            self.assertEqual(twice[key], plain[key], key)
        self.assertEqual(counts.sort(self.twice["lines"]), counts.sort(self.plain["lines"]))

    def test_the_story_states_the_same_numbers_and_says_the_repeats_once(self):
        for day in (self.plain, self.twice):
            t = counts.tally(day["lines"])
            headline = story.build(day["lines"])["headline"]
            self.assertTrue(headline.startswith("%d emails came in: %d handled by her (" % (t["emails"], t["handled"])),
                            headline)
            self.assertIn("), %d held for Shane. " % t["held"], headline)
            self.assertIn(" %d human approvals." % t["human_approvals"], headline)
        self.assertNotIn("repeat", story.build(self.plain["lines"])["headline"])
        self.assertIn(" 14 repeats of mail she already had were dropped.",
                      story.build(self.twice["lines"])["headline"])

    def test_the_story_tells_the_same_day_with_or_without_the_copies(self):
        plain, twice = story.build(self.plain["lines"]), story.build(self.twice["lines"])
        for part in ("needs", "calendar", "threads", "waiting", "cost"):
            self.assertEqual(twice[part], plain[part], part)

    def test_replay_and_a_live_traces_manifest_count_the_same(self):
        for day in (self.plain, self.twice):
            t = counts.tally(day["lines"])
            for counted in (replay._counted(day["lines"]), livetrace.counts(day["lines"])):   # noqa: SLF001
                self.assertEqual((counted["handled"], counted["held"], counted["human_approvals"],
                                  counted["model_calls"]),
                                 (t["handled"], t["held"], t["human_approvals"], t["model_calls"]))

    def test_the_watch_page_states_the_same_numbers(self):
        for day in (self.plain, self.twice):
            t = counts.tally(day["lines"])
            folder = os.path.dirname(day["summary"].receipts_path)
            snap = watch.snapshot(watch.Run(os.path.basename(folder), folder, "throwaway", 0, True, False, True))
            self.assertIn("%d handled, %d held, 0 human approvals." % (t["handled"], t["held"]), snap["status"])
            self.assertIn("%d steps, 0 waited on a human." % t["steps"], snap["status"])


if __name__ == "__main__":
    unittest.main()
