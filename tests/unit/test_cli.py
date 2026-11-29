"""The command line: python -m doris demo, run, stop, resume, verify, traps.

The demo and `run` start the real worker as a child process under the kill switch, on a copy of the
sandbox and a throwaway state folder, so the repository's own sandbox/ and state/ are never touched.
`run --live` is tested against fake servers in test_live_loop.
"""

import contextlib
import email
import email.policy
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import threading
import time
import unittest
from unittest import mock

from doris import __main__ as cli
from doris import caps, paths, receipts, supervisor
from tests.unit import demo_sandbox
from tests.unit.test_restart import mini_sandbox

# How every sandbox banner opens: the services that are not real, said before anything else, in the same
# words as the watch page's header (watch.MODE_WORDS). Then what reads the mail; these tests run with no
# key and, unless one copies them in, no recorded answers, so that is the keyword stand-in.
SIMULATED = ("Sandbox run: her inbox, her sent mail and the calendar are files, not real accounts, and the clock "
             "is simulated.")
STAND_IN = (SIMULATED + " No key and no recorded answers, so a built-in keyword stand-in (stub) reads the mail; "
            "every receipt says stub. Put ANTHROPIC_API_KEY in .env or the environment to call the model.")


def fresh_sandbox(tmp):
    return demo_sandbox.copy_committed(os.path.join(tmp, "sandbox"))


def run_cli(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(argv)
    return code, out.getvalue()


def summary_of(receipts_path):
    (line,) = [l for l in receipts.read_lines(receipts_path) if l["kind"] == "summary"]
    return line["payload"]


class Isolated(unittest.TestCase):
    """paths.SANDBOX and paths.STATE point at a temp copy for the whole test; the staged calendar
    timeout and the retry wait are short, so the demo day runs in seconds."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="doris-cli-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.sandbox = fresh_sandbox(self.tmp)
        self.state = os.path.join(self.tmp, "state")
        for target, name, value in ((paths, "SANDBOX", self.sandbox), (paths, "STATE", self.state),
                                    (caps, "CALENDAR_TIMEOUT_S", 0.3), (caps, "CALENDAR_RETRY_WAIT_S", 0.0)):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        env = mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "", "DORIS_MODEL": ""})
        env.start()
        self.addCleanup(env.stop)

    def runs(self):
        runs = os.path.join(self.state, "sandbox", "runs")
        return [os.path.join(runs, n) for n in sorted(os.listdir(runs))]


class ModelSource(unittest.TestCase):
    def test_a_key_means_live(self):
        self.assertEqual(cli.demo_source({"ANTHROPIC_API_KEY": "sk-test"}, answers_exist=True), "live")

    def test_recorded_answers_without_a_key_are_replayed(self):
        self.assertEqual(cli.demo_source({"ANTHROPIC_API_KEY": " "}, answers_exist=True), "replayed")

    def test_neither_means_the_stub(self):
        self.assertEqual(cli.demo_source({}, answers_exist=False), "stub")

    def test_the_run_name_starts_with_the_source_then_the_mode(self):
        self.assertRegex(cli.run_name("stub", "sandbox"), r"^model-stub-sandbox-\d{8}T\d{6}Z$")


class TheEnvironmentStaysOut(Isolated):
    """A judge may have a key and a model exported. Inside these tests neither is seen, so the demo
    reads the mail with the stub, as the tests here expect, and never calls the API."""

    def test_no_key_or_model_from_the_environment_reaches_the_demo(self):
        from doris import model
        self.assertEqual(cli.demo_source(os.environ, answers_exist=False), "stub")
        self.assertEqual(model.default_model_id(), model.DEFAULT_MODEL)


class RecordedAnswers(Isolated):
    """The committed sandbox/answers.jsonl answers every model call of the demo day. A change to the
    request (the system prompt, the model, the fields sent) or to the day's mail would turn the
    zero-key demo's calls into no-model holds; this fails first. Re-record with a keyed `demo`."""

    def recorded(self):
        path = os.path.join(demo_sandbox.SANDBOX, "answers.jsonl")
        self.assertTrue(os.path.isfile(path), "sandbox/answers.jsonl is missing: the zero-key demo would run the stub")
        with open(path, encoding="utf-8") as fh:
            lines = [json.loads(l) for l in fh if l.strip()]
        shutil.copyfile(path, os.path.join(self.sandbox, "answers.jsonl"))
        return lines

    def test_the_file_is_one_run_with_one_answer_per_call_of_the_day(self):
        lines = self.recorded()
        self.assertEqual(len(lines), 9)
        self.assertEqual(len({l["request_sha256"] for l in lines}), 9)
        self.assertEqual(len({l["run_id"] for l in lines}), 1)
        self.assertEqual(len({l["model_id"] for l in lines}), 1)

    def test_a_doris_model_setting_does_not_change_what_is_replayed(self):
        self.recorded()
        with mock.patch.dict(os.environ, {"DORIS_MODEL": "claude-some-other-model"}):
            code, out = run_cli(["demo"])
        self.assertEqual(code, 0, out)
        (run,) = self.runs()
        s = summary_of(os.path.join(run, "receipts.jsonl"))
        self.assertEqual((s["handled"], s["held"], s["model_calls"]), (13, 2, 9))

    def test_an_email_with_no_recorded_answer_is_held_unread_and_the_demo_says_once_how_to_have_it_read(self):
        """A judge's own email with no key (sandbox/README.md): the recorded answers hold none for it, so
        she holds it unread. The demo says so once after the story, with the file to put a key in, the
        command to run again and the page with the steps; its last line is still the chain's head."""
        self.recorded()
        shutil.copyfile(os.path.join(demo_sandbox.SANDBOX, "your-email.eml"),
                        os.path.join(self.sandbox, "inbox", "14-yourname.eml"))
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0, out)
        (run,) = self.runs()
        s = summary_of(os.path.join(run, "receipts.jsonl"))
        self.assertEqual((s["handled"], s["held"]), (13, 3))
        # nine answers were replayed; the tenth email had none, so nothing ran for it and it is not a call
        self.assertEqual(s["model_calls"], 9)
        # the story's line; the worker's own Done line is not in this capture, and prints the summary above
        self.assertEqual(out.count("Model calls 9, cost $"), 1, out)
        self.assertNotIn("Model calls 10", out)
        said = [l for l in out.splitlines() if "had no recorded answer" in l]
        self.assertEqual(len(said), 1, out)                                 # said once
        after_story = out.partition("See for yourself:")[2].partition(".\n")[2]
        # These tests export the key empty (Isolated), and an exported name wins over .env even when
        # empty, so a key put in .env would not be read: the line says where one will be.
        self.assertEqual(" ".join(after_story.partition("Chain head: line ")[0].split()),
                         "1 email had no recorded answer, so she held it unread. To have the model read it, set "
                         "ANTHROPIC_API_KEY in your shell (it is set there now, but empty, and the shell wins over "
                         ".env) and run `%s` again; %s has the steps, and a way with no key."
                         % (paths.command("demo"), paths.shown(os.path.join(self.sandbox, "README.md"))))
        self.assertTrue(out.splitlines()[-2].startswith("Chain head: line "), out.splitlines()[-2])

    def test_the_day_as_shipped_has_an_answer_for_every_email_so_nothing_is_said_about_it(self):
        self.recorded()
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0, out)
        self.assertNotIn("had no recorded answer", out)
        self.assertEqual(cli.held_unread(receipts.read_lines(os.path.join(self.runs()[0], "receipts.jsonl"))), 0)

    def test_the_zero_key_demo_replays_the_recorded_run_and_every_call_is_answered(self):
        self.recorded()
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0, out)
        first = out.splitlines()[0]                     # what is simulated first, then what reads the mail
        self.assertTrue(first.startswith(SIMULATED + " Model answers replayed from recorded run "), first)
        self.assertRegex(first, r" recorded run model-live-sandbox-\S+; no model is called now\. "
                                r"No key in \.env or the environment\.$")
        (run,) = self.runs()
        self.assertTrue(os.path.basename(run).startswith("model-replayed-sandbox-"), run)
        receipts_path = os.path.join(run, "receipts.jsonl")
        self.assertTrue(receipts.verify(receipts_path).ok)
        lines = receipts.read_lines(receipts_path)
        classified = [l["payload"] for l in lines if l["kind"] == "classified"]
        self.assertEqual(len(classified), 9)
        self.assertEqual([(c["source"], c["ok"]) for c in classified], [("replayed", True)] * 9)
        s = summary_of(receipts_path)
        self.assertEqual((s["handled"], s["held"], s["human_approvals"], s["model_calls"], s["errors"]), (13, 2, 0, 9, 0))


class Demo(Isolated):
    def test_the_demo_day_runs_under_the_kill_switch_and_says_where_answers_come_from(self):
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0, out)
        self.assertEqual(out.splitlines()[0], STAND_IN)
        (run,) = self.runs()
        self.assertTrue(os.path.basename(run).startswith("model-stub-sandbox-"), run)
        receipts_path = os.path.join(run, "receipts.jsonl")
        self.assertTrue(receipts.verify(receipts_path).ok)
        s = summary_of(receipts_path)
        self.assertEqual((s["handled"], s["held"], s["human_approvals"]), (13, 2, 0))
        with open(os.path.join(run, "config.json"), encoding="utf-8") as fh:
            config = json.load(fh)
        self.assertEqual((config["model_source"], config["calendar_timeout_s"]), ("stub", 0.3))

    def test_the_demos_last_line_is_the_chains_head_and_verify_prints_the_same_one(self):
        """A copy of the head kept anywhere else proves the receipts later (SAFETY.md, the audit trail):
        the demo's last line gives it, the last receipt line's number and hash, and `verify` prints the
        same one for as long as no line has changed."""
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0, out)
        m = re.match(r"Chain head: line (\d+), ([0-9a-f]{64})\.\Z", out.splitlines()[-2])
        self.assertIsNotNone(m, out.splitlines()[-2])
        self.assertEqual(out.splitlines()[-1], "Keep a copy: `%s` prints this run's head again; a match means no "
                                               "line changed." % paths.command("verify"))
        (run,) = self.runs()
        last = receipts.read_lines(os.path.join(run, "receipts.jsonl"))[-1]
        self.assertEqual((int(m.group(1)), m.group(2)), (last["seq"], last["hash"]))
        self.assertEqual(last["kind"], "summary")
        code, verified = run_cli(["verify"])
        self.assertEqual(code, 0, verified)
        self.assertIn("Chain head: line %s, %s.\n" % m.group(1, 2), verified)
        self.assertNotIn("had no recorded answer", out)    # the stand-in read every email of the day

    def test_the_demo_ends_with_the_owners_story_from_her_receipts(self):
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0, out)
        # Her worker's own lines go to the terminal; the story wraps at its width, so compare it unwrapped.
        story_lines = " ".join(out.partition("What Doris did for Shane")[2].split())
        self.assertIn("15 emails came in: 13 handled by her", story_lines)
        self.assertIn("2 held for Shane", story_lines)
        self.assertIn("0 human approvals", story_lines)
        self.assertRegex(story_lines, r"Receipts: \d+ lines, chain verified\.")

    def old_days(self):
        old = os.path.join(self.state, "old")
        return [os.path.join(old, n) for n in sorted(os.listdir(old))] if os.path.isdir(old) else []

    def her_outputs(self):
        """What a run wrote into the sandbox: her sends, and her bookings and staged events."""
        return (sorted(n for n in os.listdir(os.path.join(self.sandbox, "outbox")) if n != ".gitkeep"),
                sorted(n for n in os.listdir(os.path.join(self.sandbox, "calendar")) if demo_sandbox.is_run_event(n)))

    def test_a_second_demo_is_a_fresh_day_and_the_last_one_is_kept_in_state_old(self):
        code, first_out = run_cli(["demo"])
        self.assertEqual(code, 0, first_out)
        self.assertNotIn("A fresh sandbox day", first_out)
        (first_run,) = self.runs()
        sent, booked = self.her_outputs()
        self.assertTrue(sent and booked)
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0, out)
        (run,) = self.runs()                             # the new day's state holds only its own run
        s = summary_of(os.path.join(run, "receipts.jsonl"))
        self.assertEqual((s["handled"], s["held"], s["human_approvals"], s["bookings"]), (13, 2, 0, 3))
        self.assertEqual(self.her_outputs(), (sent, booked))      # the same day's sends and bookings, once
        (old,) = self.old_days()
        self.assertTrue(os.path.basename(old).startswith("sandbox-"), old)
        self.assertTrue(os.path.isfile(os.path.join(old, "ledger.sqlite")))
        kept = os.path.join(old, "runs", os.path.basename(first_run), "receipts.jsonl")
        self.assertTrue(receipts.verify(kept, finished=True).ok)
        self.assertEqual(sorted(os.listdir(os.path.join(old, "outbox"))), sent)
        self.assertEqual(sorted(os.listdir(os.path.join(old, "calendar"))), booked)
        self.assertTrue(os.path.isfile(os.path.join(self.sandbox, "outbox", ".gitkeep")))
        self.assertIn("A fresh sandbox day: the last demo's state and her sends and bookings are kept in ", out)
        self.assertIn(os.path.basename(old), out)

    def test_after_a_halted_run_the_demo_moves_nothing_and_reads_the_dropped_mail_again(self):
        def stop_after_the_first_message():
            deadline = time.time() + 60
            while time.time() < deadline:
                runs = os.path.join(self.state, "sandbox", "runs")
                names = sorted(os.listdir(runs)) if os.path.isdir(runs) else []
                if names and closed(whole_lines(os.path.join(runs, names[-1], "receipts.jsonl"))):
                    break
                time.sleep(0.02)
            supervisor.request_stop("sandbox", "cli")

        stopper = threading.Thread(target=stop_after_the_first_message)
        stopper.start()
        code, out = run_cli(["demo"])
        stopper.join()
        self.assertEqual(code, supervisor.EXIT_HALTED, out)           # the story never changes the exit code
        said = " ".join(out.split())        # the story wraps at the terminal's width, and where depends on the clock
        self.assertIn("up to the stop, from her receipts.", said)
        self.assertIn("Nothing more goes out until %s." % paths.command("resume"), said)
        (halted_run,) = self.runs()
        self.assertEqual(run_cli(["resume"])[0], 0)
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0, out)
        self.assertNotIn("A fresh sandbox day", out)
        self.assertEqual(self.old_days(), [])
        self.assertEqual(self.runs()[0], halted_run)
        self.assertEqual(len(self.runs()), 2)
        sent, _ = self.her_outputs()
        self.assertEqual(len([n for n in sent if n.endswith("-S2.eml")]), 1, sent)

    def test_a_day_that_closed_after_a_halted_line_or_never_closed_is_not_finished(self):
        def last_run(*kinds):
            run = os.path.join(self.state, "sandbox", "runs", "run-%d" % len(kinds))
            os.makedirs(run)
            with open(os.path.join(run, "receipts.jsonl"), "w", encoding="utf-8") as fh:
                fh.write("".join(json.dumps({"kind": k, "payload": {}}) + "\n" for k in kinds))

        self.assertFalse(cli.last_day_finished())                 # no run yet
        last_run("run_start", "summary")
        self.assertTrue(cli.last_day_finished())
        last_run("run_start", "halted", "summary")                # her supervisor gone: she closed it herself
        self.assertFalse(cli.last_day_finished())
        last_run("run_start", "fetched", "decided", "called")     # a crash, or a run still going
        self.assertFalse(cli.last_day_finished())

    def test_a_move_that_fails_refuses_the_demo_and_loses_nothing(self):
        run_cli(["demo"])
        (first_run,) = self.runs()
        before = self.her_outputs()
        real = cli._move

        def refuses_one_send(src, dst):
            if os.path.dirname(src) == os.path.join(self.sandbox, "outbox") and src.endswith("-S2.eml"):
                raise PermissionError(13, "The process cannot access the file", src)
            real(src, dst)

        with mock.patch.object(cli, "_move", refuses_one_send):
            code, out = run_cli(["demo"])
        self.assertNotEqual(code, 0, out)
        self.assertIn("Not started", out)
        self.assertIn("-S2.eml", out)
        self.assertIn("PermissionError", out)
        self.assertEqual(self.runs(), [first_run])                # no new run, and the last one is where it was
        self.assertTrue(os.path.isfile(os.path.join(self.state, "sandbox", "ledger.sqlite")))
        self.assertEqual(self.her_outputs(), before)
        self.assertEqual(self.old_days(), [])
        self.assertFalse({"outbox", "calendar"} & set(os.listdir(os.path.join(self.state, "sandbox"))))

    def test_a_move_that_cannot_be_undone_says_what_moved_where(self):
        run_cli(["demo"])
        real, calls = cli._move, []

        def refuses_from_the_third(src, dst):
            calls.append(src)
            if len(calls) >= 3:
                raise PermissionError(13, "The process cannot access the file", src)
            real(src, dst)

        with mock.patch.object(cli, "_move", refuses_from_the_third):
            code, out = run_cli(["demo"])
        self.assertNotEqual(code, 0, out)
        (old,) = self.old_days()
        self.assertIn("could not be put back", out)
        self.assertIn(os.path.basename(old), out)
        self.assertTrue(os.path.isfile(os.path.join(old, "ledger.sqlite")))    # moved, kept, and said so
        self.assertEqual(os.listdir(os.path.join(old, "outbox")), [os.path.basename(calls[1])])
        self.assertIn("%s is now at " % cli._display(calls[1]), out)
        self.assertIn("%s is now at " % cli._display(os.path.join(self.state, "sandbox")), out)
        self.assertNotIn("run the demo again", out)
        self.assertFalse(os.path.exists(os.path.join(self.state, "sandbox")))
        left = self.her_outputs()
        code, out = run_cli(["demo"])           # a demo now is refused, never a second day sent beside the first
        self.assertEqual(code, 1, out)
        self.assertIn("still in the sandbox", out)
        self.assertEqual(self.her_outputs(), left)
        self.assertFalse(os.path.exists(os.path.join(self.state, "sandbox")))

    def test_a_kept_days_folder_that_cannot_be_made_refuses_the_demo_and_moves_nothing(self):
        run_cli(["demo"])
        (first_run,) = self.runs()
        before = self.her_outputs()
        with open(os.path.join(self.state, "old"), "w", encoding="utf-8"):
            pass                                # state/old is a file, so no folder can be made there
        code, out = run_cli(["demo"])
        self.assertEqual(code, 1, out)
        self.assertIn("Not started: the last demo day could not be moved aside.", out)
        self.assertIn("Nothing was moved", out)
        self.assertEqual(self.runs(), [first_run])
        self.assertEqual(self.her_outputs(), before)

    def test_her_sends_left_in_the_sandbox_without_their_state_refuse_the_demo(self):
        run_cli(["demo"])
        before = self.her_outputs()
        os.rename(os.path.join(self.state, "sandbox"), os.path.join(self.tmp, "elsewhere"))   # state gone, sends not
        code, out = run_cli(["demo"])
        self.assertEqual(code, 1, out)
        self.assertIn("a demo now would send and book them all again", out)
        self.assertIn(before[0][0], out)
        self.assertEqual(self.her_outputs(), before)
        self.assertFalse(os.path.exists(os.path.join(self.state, "sandbox")))

    def test_a_halt_in_force_refuses_the_demo(self):
        supervisor.request_stop("sandbox", "cli")
        code, out = run_cli(["demo"])
        self.assertEqual(code, supervisor.EXIT_REFUSED_HALT, out)
        self.assertFalse(os.path.exists(os.path.join(self.state, "sandbox", "runs")))


MISS = ("result", {"call_seq": None, "ok": False, "source": "replayed", "error": cli.NO_RECORDED_ANSWER})
SUMMARY = ("summary", {"handled": 0, "held": 1, "human_approvals": 0})


class ClosingLines(unittest.TestCase):
    """The demo's last lines (cli.closing_lines), from receipts written by hand with the real writer: what
    they claim comes only from lines that verified, the how-to only at the end of a day, the head always
    from this run's own file."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="doris-closing-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("ANTHROPIC_API_KEY", None)          # no key anywhere, as on a judge's fresh clone

    def run_file(self, name, specs):
        """runs/<name>/receipts.jsonl: one line per (kind, payload[, subject]), in sandbox mode."""
        path = os.path.join(self.tmp, "runs", name, "receipts.jsonl")
        writer = receipts.ReceiptWriter(path, name, "sandbox")
        for spec in specs:
            writer.write(spec[0], spec[1], subject=spec[2] if len(spec) > 2 else "",
                         why={"code": "hold.no_model", "text": "Held."} if spec[0] in receipts.WHY_KINDS else None)
        return path

    def held(self, mid):
        """One email held unread for want of a recorded answer: the miss, then the hold."""
        return [("called", {"call": "model", "source": "replayed", "target": "a-model"}, mid), MISS + (mid,),
                ("held", {"outcome": "hold:no_model"}, mid)]

    HEAD = r"Chain head: line (\d+), ([0-9a-f]{64})\.\Z"

    def test_a_finished_day_says_how_and_ends_on_this_runs_head(self):
        path = self.run_file("model-replayed-sandbox-20261128T010000Z", self.held("a@x.example") + [SUMMARY])
        out = cli.closing_lines(path, width=400)
        self.assertEqual(out[0], "1 email had no recorded answer, so she held it unread. To have the model read "
                                 "it, put ANTHROPIC_API_KEY in %s and run `%s` again; %s has the steps, and a way "
                                 "with no key." % (paths.shown(os.path.join(paths.REPO, ".env")), paths.command("demo"),
                                                   paths.shown(os.path.join(paths.SANDBOX, "README.md"))))
        last = receipts.read_lines(path)[-1]
        self.assertEqual(out[1], "Chain head: line %d, %s." % (last["seq"], last["hash"]))
        self.assertEqual(out[2:], ["Keep a copy: `%s` prints this run's head again; a match means no line changed."
                                   % paths.command("verify")])

    def test_two_emails_are_them(self):
        path = self.run_file("model-replayed-sandbox-20261128T010000Z",
                             self.held("a@x.example") + self.held("b@x.example") + [SUMMARY])
        self.assertTrue(cli.closing_lines(path, width=400)[0].startswith(
            "2 emails had no recorded answer, so she held them unread. To have the model read them, put "))

    def test_a_key_exported_empty_is_named_because_the_shell_wins_over_dot_env(self):
        path = self.run_file("model-replayed-sandbox-20261128T010000Z", self.held("a@x.example") + [SUMMARY])
        os.environ["ANTHROPIC_API_KEY"] = ""
        said = cli.closing_lines(path, width=400)[0]
        self.assertIn("set ANTHROPIC_API_KEY in your shell (it is set there now, but empty, and the shell wins "
                      "over .env) and run `%s` again" % paths.command("demo"), said)
        self.assertNotIn("put ANTHROPIC_API_KEY in", said)

    def test_a_stopped_run_gets_its_head_and_no_how_to(self):
        """After a stop the next `demo` is refused, and after `resume` it goes on with the same day and
        never reads the held email again: "run demo again" would be untrue, so it is not said."""
        path = self.run_file("model-replayed-sandbox-20261128T010000Z",
                             self.held("a@x.example") + [("halted", {"cause": "cli"})])
        out = cli.closing_lines(path, width=400)
        self.assertEqual(len(out), 2, out)
        self.assertRegex(out[0], self.HEAD)
        self.assertNotIn("recorded answer", " ".join(out))

    def test_the_run_that_finishes_a_stopped_day_counts_the_whole_day_and_gives_its_own_head(self):
        self.run_file("model-replayed-sandbox-20261128T010000Z",
                      self.held("a@x.example") + [("halted", {"cause": "cli"})])
        second = self.run_file("model-replayed-sandbox-20261128T020000Z", self.held("b@x.example") + [SUMMARY])
        out = cli.closing_lines(second, width=400)
        self.assertTrue(out[0].startswith("2 emails had no recorded answer"), out[0])    # one in each run
        last = receipts.read_lines(second)[-1]
        self.assertEqual(out[1], "Chain head: line %d, %s." % (last["seq"], last["hash"]))
        self.assertIn("this run's head", out[2])

    def test_a_chain_that_does_not_verify_gets_no_line_at_all(self):
        path = self.run_file("model-replayed-sandbox-20261128T010000Z", self.held("a@x.example") + [SUMMARY])
        with open(path, "rb") as fh:
            data = fh.read()
        for name, changed in (("one byte", data.replace(b"hold:no_model", b"hold:no_modeL", 1)),
                              ("CRLF", data.replace(b"\n", b"\r\n")),
                              ("a torn tail", data + b'{"torn')):
            with self.subTest(name), open(path, "wb") as fh:
                fh.write(changed)
            self.assertEqual(cli.closing_lines(path, width=400), [], name)
        self.assertEqual(cli.closing_lines(os.path.join(self.tmp, "no-such-run", "receipts.jsonl")), [])

    def test_only_a_replayed_miss_that_ended_as_a_no_model_hold_is_counted(self):
        def lines(*specs):
            return [{"kind": kind, "payload": payload, "subject": subject} for kind, payload, subject in specs]
        miss = ("result", MISS[1], "a")
        self.assertEqual(cli.held_unread(lines(miss, ("held", {"outcome": "hold:no_model"}, "a"))), 1)
        self.assertEqual(cli.held_unread(lines(miss, miss, ("held", {"outcome": "hold:no_model"}, "a"))), 1)
        # a miss whose email closed another way is not "held unread"
        self.assertEqual(cli.held_unread(lines(miss, ("decided", {"outcome": "file"}, "a"))), 0)
        self.assertEqual(cli.held_unread(lines(miss, ("held", {"outcome": "hold:money"}, "a"))), 0)
        # a no-model hold from a live call that failed is not a missing recording
        live = ("result", {"ok": False, "source": "live", "error": cli.NO_RECORDED_ANSWER}, "a")
        refused = ("result", {"ok": False, "source": "replayed", "error": "HTTP 401"}, "a")
        self.assertEqual(cli.held_unread(lines(live, ("held", {"outcome": "hold:no_model"}, "a"))), 0)
        self.assertEqual(cli.held_unread(lines(refused, ("held", {"outcome": "hold:no_model"}, "a"))), 0)
        # the hold has to be the same email's
        self.assertEqual(cli.held_unread(lines(miss, ("held", {"outcome": "hold:no_model"}, "b"))), 0)

    def test_a_wrap_never_cuts_a_command_and_follows_the_width_given(self):
        text = "aaaa bbbb `one two three four` cccc"
        self.assertEqual(cli._wrapped(text, 14), ["aaaa bbbb", "`one two three four`", "cccc"])
        self.assertEqual(cli._wrapped(text, 400), [text])
        path = self.run_file("model-replayed-sandbox-20261128T010000Z", self.held("a@x.example") + [SUMMARY])
        narrow = cli.closing_lines(path, width=72)
        self.assertTrue(all(len(line) <= 72 for line in narrow if not line.startswith("Chain head: ")), narrow)
        self.assertIn("`%s`" % paths.command("demo"), "\n".join(narrow))
        self.assertIn("`%s`" % paths.command("verify"), "\n".join(narrow))


class KeyFromDotEnv(Isolated):
    """Brief row 1.2 and the law: with a key in .env the same commands call the model. demo, the
    sandbox run and traps read ANTHROPIC_API_KEY and DORIS_MODEL from .env at the repo root, else
    src/.env; a name in the environment wins, even empty (so every other test here, which sets both
    empty, never reads a developer's own .env). The worker inherits the key; no value is printed.
    The spawn is faked: a keyed demo would call the API."""

    KEY = "judge-key-" + "not-a-real-one-0123"      # not key-shaped; built at runtime anyway

    def setUp(self):
        super().setUp()
        for name in cli.DOTENV_NAMES:
            os.environ.pop(name, None)       # Isolated's patch.dict puts them back
        self.root_env = os.path.join(self.tmp, "root.env")
        self.src_env = os.path.join(self.tmp, "src.env")
        patcher = mock.patch.object(cli, "dotenv_files", lambda: [self.root_env, self.src_env])
        patcher.start()
        self.addCleanup(patcher.stop)
        self.spawned = []

        def fake_supervise(mode, state, name, run_dir, config, say=None):
            self.spawned.append({"config": config, "env": {n: os.environ.get(n) for n in cli.DOTENV_NAMES}})
            return 0
        for target, name, value in ((cli, "supervise", fake_supervise), (cli.story, "lines", lambda path: [])):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def write(self, path, text):
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)

    def example_filled(self, key):
        """The judge's step: .env.example copied as it ships, the key filled in."""
        with open(os.path.join(paths.REPO, ".env.example"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("\nANTHROPIC_API_KEY=\n", text)
        return text.replace("\nANTHROPIC_API_KEY=\n", "\nANTHROPIC_API_KEY=%s\n" % (key,), 1)

    def test_the_example_copied_to_dotenv_with_a_key_makes_demo_call_the_model(self):
        from doris import model
        self.write(self.root_env, self.example_filled(self.KEY))
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0, out)
        self.assertEqual(out.splitlines()[0], "%s Model called live (%s, key from %s); its answers are recorded "
                                              "with this run." % (SIMULATED, model.DEFAULT_MODEL,
                                                                  paths.shown(self.root_env)))
        (spawn,) = self.spawned
        self.assertEqual(spawn["config"]["model_source"], "live")
        self.assertEqual(spawn["env"]["ANTHROPIC_API_KEY"], self.KEY)         # her worker inherits it
        self.assertNotIn(self.KEY, out)

    def test_only_the_key_and_the_model_are_taken(self):
        self.write(self.root_env, "ANTHROPIC_API_KEY=%s\nDORIS_MODEL=claude-sonnet-5-5\n"
                                  "DORIS_APP_PASSWORD=never-taken\nDORIS_MEETING_LINK=https://meet.example/x\n" % self.KEY)
        with mock.patch.dict(os.environ):
            os.environ.pop("DORIS_APP_PASSWORD", None)
            os.environ.pop("DORIS_MEETING_LINK", None)
            came = cli.load_dotenv()
            self.assertEqual(sorted(came), ["ANTHROPIC_API_KEY", "DORIS_MODEL"])
            self.assertNotIn("DORIS_APP_PASSWORD", os.environ)
            self.assertNotIn("DORIS_MEETING_LINK", os.environ)

    def test_doris_model_in_dotenv_names_the_model(self):
        self.write(self.root_env, "ANTHROPIC_API_KEY=%s\nDORIS_MODEL=claude-other-model\n" % self.KEY)
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.spawned[0]["config"]["model_id"], "claude-other-model")
        self.assertIn("(claude-other-model, key from", out.splitlines()[0])

    def test_src_dotenv_is_read_when_the_root_has_none(self):
        self.write(self.src_env, "ANTHROPIC_API_KEY=%s\n" % self.KEY)
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0, out)
        self.assertIn("key from %s)" % paths.shown(self.src_env), out.splitlines()[0])

    def test_the_root_comes_first_and_an_empty_value_there_gives_way(self):
        self.write(self.root_env, "ANTHROPIC_API_KEY=\n")
        self.write(self.src_env, "ANTHROPIC_API_KEY=%s\n" % self.KEY)
        self.assertEqual(cli.load_dotenv(environ={}), {"ANTHROPIC_API_KEY": self.src_env})
        self.write(self.root_env, "ANTHROPIC_API_KEY=root-one\n")
        env = {}
        self.assertEqual(cli.load_dotenv(environ=env), {"ANTHROPIC_API_KEY": self.root_env})
        self.assertEqual(env["ANTHROPIC_API_KEY"], "root-one")

    def test_the_environment_wins_even_empty(self):
        self.write(self.root_env, "ANTHROPIC_API_KEY=%s\n" % self.KEY)
        env = {"ANTHROPIC_API_KEY": "from-the-shell"}
        self.assertEqual(cli.load_dotenv(environ=env), {})
        self.assertEqual(env["ANTHROPIC_API_KEY"], "from-the-shell")
        env = {"ANTHROPIC_API_KEY": ""}
        self.assertEqual(cli.load_dotenv(environ=env), {})
        self.assertEqual(env["ANTHROPIC_API_KEY"], "")
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "from-the-shell"}):
            code, out = run_cli(["demo"])
        self.assertEqual(code, 0, out)
        self.assertIn("key from the environment)", out.splitlines()[0])
        self.assertEqual(self.spawned[0]["env"]["ANTHROPIC_API_KEY"], "from-the-shell")

    def test_no_key_anywhere_replays_and_the_first_line_names_both_places(self):
        self.write(self.root_env, "ANTHROPIC_API_KEY=\n")
        shutil.copyfile(os.path.join(demo_sandbox.SANDBOX, "answers.jsonl"), os.path.join(self.sandbox, "answers.jsonl"))
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0, out)
        self.assertTrue(out.splitlines()[0].endswith("No key in .env or the environment."), out)
        self.assertEqual(self.spawned[0]["config"]["model_source"], "replayed")

    def test_a_broken_dotenv_is_said_with_its_line_and_nothing_starts(self):
        self.write(self.root_env, "export ANTHROPIC_API_KEY=%s\n" % self.KEY)
        code, out = run_cli(["demo"])
        self.assertEqual(code, 2)
        self.assertTrue(out.startswith("Not started: %s: line 1: export" % paths.shown(self.root_env)), out)
        self.assertNotIn(self.KEY, out)
        self.assertEqual(self.spawned, [])
        self.assertFalse(os.path.isdir(os.path.join(self.state, "sandbox", "runs")))

    def test_a_value_the_environment_cannot_take_is_said_not_a_traceback(self):
        self.write(self.root_env, "ANTHROPIC_API_KEY=bad\x00key\n")
        code, out = run_cli(["demo"])
        self.assertEqual(code, 2)
        self.assertIn("ANTHROPIC_API_KEY holds a character the environment cannot take", out)
        self.assertNotIn("bad", out)
        self.assertEqual(self.spawned, [])

    def test_the_sandbox_run_reads_it_too(self):
        self.write(self.root_env, "ANTHROPIC_API_KEY=%s\n" % self.KEY)
        code, out = run_cli(["run"])
        self.assertEqual(code, 0, out)
        self.assertIn("Model called live", out.splitlines()[0])
        self.assertEqual(self.spawned[0]["env"]["ANTHROPIC_API_KEY"], self.KEY)

    def test_a_live_run_never_reads_it(self):
        """--live takes every setting from its own env file (--env), nothing from .env or the shell."""
        self.write(self.root_env, "export broken\n")
        code, out = run_cli(["run", "--live", "--env", os.path.join(self.tmp, "absent.env")])
        self.assertNotEqual(code, 0)
        self.assertNotIn("line 1", out)
        self.assertNotIn("ANTHROPIC_API_KEY", os.environ)

    def test_traps_reads_it_and_says_a_refused_call_once(self):
        from doris import model, traps
        self.write(self.root_env, "ANTHROPIC_API_KEY=%s\nDORIS_MODEL=claude-other-model\n" % self.KEY)
        seen = {}

        def fake_main(argv):
            seen["key"], seen["model"] = os.environ.get("ANTHROPIC_API_KEY"), os.environ.get("DORIS_MODEL")
            model.NOTICE("first")
            model.NOTICE("second")
            return 0
        with mock.patch.object(traps, "main", fake_main):
            code, out = run_cli(["traps", "--model", "live"])
        self.assertEqual(code, 0)
        self.assertEqual((seen["key"], seen["model"]), (self.KEY, "claude-other-model"))
        self.assertEqual(out.splitlines(), ["first"])
        self.assertIsNone(model.NOTICE)                     # put back as it was


class PrintedPaths(unittest.TestCase):
    """A judge runs from src/, so a printed path is one they can paste from where they stand."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="doris-cli-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.repo = os.path.join(self.tmp, "doris")
        os.makedirs(os.path.join(self.repo, "src"))
        patcher = mock.patch.object(paths, "REPO", self.repo)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.receipts = os.path.join(self.repo, "state", "sandbox", "runs", "r1", "receipts.jsonl")

    def from_folder(self, folder, path):
        with mock.patch.object(os, "getcwd", lambda: folder):
            return cli._display(path)

    def test_a_path_in_the_repository_is_shown_from_the_working_folder(self):
        self.assertEqual(self.from_folder(os.path.join(self.repo, "src"), self.receipts),
                         os.path.join("..", "state", "sandbox", "runs", "r1", "receipts.jsonl"))
        self.assertEqual(self.from_folder(self.repo, self.receipts),
                         os.path.join("state", "sandbox", "runs", "r1", "receipts.jsonl"))

    def test_her_worker_runs_in_src_and_still_shows_paths_from_the_folder_the_command_was_run_in(self):
        seen = {}
        run_dir = os.path.join(self.repo, "state", "sandbox", "runs", "r1")
        os.makedirs(run_dir)

        def started(*args, **kwargs):
            seen["from"] = os.environ.get(cli.SHOWN_FROM)
            with mock.patch.object(os, "getcwd", lambda: os.path.join(self.repo, "src")):   # the worker's own
                seen["shown"] = cli._display(self.receipts)
            return 0

        with mock.patch.object(supervisor, "run_supervised", started), \
                mock.patch.object(os, "getcwd", lambda: self.repo):
            cli.supervise("sandbox", os.path.dirname(os.path.dirname(run_dir)), "r1", run_dir, {})
        self.assertEqual(seen["from"], self.repo)
        self.assertEqual(seen["shown"], os.path.join("state", "sandbox", "runs", "r1", "receipts.jsonl"))
        self.assertNotIn(cli.SHOWN_FROM, os.environ)

    def test_a_path_outside_the_repository_is_shown_whole(self):
        outside = os.path.join(self.tmp, "elsewhere", "receipts.jsonl")
        self.assertEqual(self.from_folder(os.path.join(self.repo, "src"), outside), outside)

    def test_a_path_on_another_drive_is_shown_whole(self):
        with mock.patch.object(os.path, "relpath", side_effect=ValueError("path is on mount 'D:'")):
            self.assertEqual(cli._display(self.receipts), self.receipts)


class StopAndResume(Isolated):
    def test_stop_halts_sandbox_and_live_and_resume_clears_both(self):
        code, out = run_cli(["stop"])
        self.assertEqual(code, 0, out)
        self.assertEqual(supervisor.halt_cause("sandbox"), "cli")
        self.assertEqual(supervisor.halt_cause("live"), "cli")
        code, out = run_cli(["resume"])
        self.assertEqual(code, 0, out)
        self.assertIsNone(supervisor.halt_cause("sandbox"))
        self.assertIsNone(supervisor.halt_cause("live"))

    def refusing(self, *modes):
        real = supervisor.request_stop

        def request_stop(mode, cause="cli", state_dir=None):
            if mode in modes:
                raise supervisor.HaltWriteError("HALT could not be written (PermissionError, 5 tries): "
                                                "the stop is NOT in force")
            return real(mode, cause, state_dir=state_dir)

        return mock.patch.object(supervisor, "request_stop", request_stop)

    def test_a_stop_the_sandbox_refuses_still_halts_live_and_says_which_did_not_land(self):
        with self.refusing("sandbox"):
            code, out = run_cli(["stop"])
        self.assertNotEqual(code, 0, out)
        self.assertEqual(supervisor.halt_cause("live"), "cli")          # the live stop was not lost
        self.assertIsNone(supervisor.halt_cause("sandbox"))
        self.assertIn("NOT halted in the sandbox: HaltWriteError: HALT could not be written", out)
        self.assertIn("Halted live.", out)
        self.assertNotIn("Stopped: Doris is halted in the sandbox and live", out)

    def test_a_stop_live_refuses_still_halts_the_sandbox_and_exits_non_zero(self):
        with self.refusing("live"):
            code, out = run_cli(["stop"])
        self.assertNotEqual(code, 0, out)
        self.assertEqual(supervisor.halt_cause("sandbox"), "cli")
        self.assertIsNone(supervisor.halt_cause("live"))
        self.assertIn("NOT halted live: HaltWriteError", out)
        self.assertIn("Halted in the sandbox.", out)

    def test_a_stop_that_lands_nowhere_says_so_for_each_and_claims_no_halt(self):
        with self.refusing("sandbox", "live"):
            code, out = run_cli(["stop"])
        self.assertNotEqual(code, 0, out)
        self.assertIn("NOT halted in the sandbox", out)
        self.assertIn("NOT halted live", out)
        self.assertNotIn("Halted", out.replace("NOT halted", ""))
        self.assertNotIn("Stopped:", out)

    def test_resume_with_nothing_halted_says_so(self):
        code, out = run_cli(["resume"])
        self.assertEqual(code, 0, out)
        self.assertIn("nothing", out.lower())


class Verify(Isolated):
    def setUp(self):
        super().setUp()
        run_cli(["demo"])
        runs = os.path.join(self.state, "sandbox", "runs")
        self.path = os.path.join(runs, os.listdir(runs)[0], "receipts.jsonl")

    def test_verify_checks_the_latest_run_by_default(self):
        code, out = run_cli(["verify"])
        self.assertEqual(code, 0, out)
        self.assertIn("ok", out)

    def test_one_changed_character_fails_at_that_line(self):
        copy = os.path.join(self.tmp, "copy.jsonl")
        with open(self.path, "rb") as fh:
            lines = fh.read().split(b"\n")
        self.assertIn(b'"ts":"2026-', lines[4])
        lines[4] = lines[4].replace(b'"ts":"2026-', b'"ts":"2027-', 1)     # one character, seq 5
        with open(copy, "wb") as fh:
            fh.write(b"\n".join(lines))
        code, out = run_cli(["verify", copy])
        self.assertEqual(code, 1, out)
        self.assertIn("seq 5", out)


    def changed_copy(self, name, ending=b"\n", change=5, tail=b""):
        """A copy of the run's receipts with one character of seq `change` changed and every line ending `ending`."""
        copy = os.path.join(self.tmp, name)
        with open(self.path, "rb") as fh:
            lines = fh.read().split(b"\n")[:-1]
        if change:
            self.assertIn(b'"ts":"2026-', lines[change - 1])
            lines[change - 1] = lines[change - 1].replace(b'"ts":"2026-', b'"ts":"2027-', 1)
        with open(copy, "wb") as fh:
            fh.write(b"".join(l + ending for l in lines) + tail)
        return copy, len(lines)

    def test_ok_is_said_once(self):
        code, out = run_cli(["verify"])
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"\Aok: \d+ lines, every hash matches the line before it \([^()]*receipts\.jsonl\)\.\n"
                              + self.HEAD + r"\Z")

    HEAD = (r"Chain head: line (\d+), ([0-9a-f]{64})\.\nA match with a copy kept earlier, such as the one `[^`]+` "
            r"printed, means no line has changed since\.\n")

    def head(self, out):
        """(line, hash) from verify's output."""
        m = re.search(self.HEAD, out)
        self.assertIsNotNone(m, out)
        return int(m.group(1)), m.group(2)

    def test_the_head_is_the_last_lines_number_and_hash(self):
        code, out = run_cli(["verify"])
        self.assertEqual(code, 0, out)
        last = receipts.read_lines(self.path)[-1]
        self.assertEqual(self.head(out), (last["seq"], last["hash"]))
        result, lines = receipts.verified_lines(self.path, finished=True)
        self.assertTrue(result.ok)
        self.assertEqual(lines, receipts.read_lines(self.path))
        self.assertEqual(receipts.head_of(lines), (last["seq"], last["hash"]))
        self.assertIn("the one `%s` printed" % paths.command("demo"), out)

    def test_a_file_rewritten_whole_and_rehashed_verifies_but_its_head_is_no_longer_the_one_printed(self):
        """The chain's limit, as SAFETY.md states it: it has no key and no anchor outside the file. Change
        one send, work out every hash after it again, and `verify` says ok. What gives the rewrite away
        is the head: it is not the one the run printed."""
        _code, before = run_cli(["verify"])
        lines = receipts.read_lines(self.path)
        at = next(i for i, l in enumerate(lines) if l["kind"] == "called" and l["payload"].get("call") == "send")
        lines[at]["payload"]["message_id"] = "<rewritten@elsewhere.example>"
        prev = lines[at]["prev"]
        for line in lines[at:]:
            line["prev"] = prev
            line.pop("hash")
            line["hash"] = prev = hashlib.sha256(prev.encode("ascii") + receipts.canonical(line)).hexdigest()
        copy = os.path.join(self.tmp, "rewritten.jsonl")
        with open(copy, "wb") as fh:
            fh.write(b"".join(receipts.canonical(l) + b"\n" for l in lines))
        code, after = run_cli(["verify", copy])
        self.assertEqual(code, 0, after)
        self.assertEqual(self.head(after)[0], self.head(before)[0])         # the same number of lines
        self.assertNotEqual(self.head(after)[1], self.head(before)[1])      # and another head

    def test_a_chain_that_does_not_verify_prints_no_head(self):
        copy, _n = self.changed_copy("copy.jsonl")
        code, out = run_cli(["verify", copy])
        self.assertEqual(code, 1, out)
        self.assertNotIn("Chain head", out)
        result, lines = receipts.verified_lines(copy, finished=True)
        self.assertFalse(result.ok)
        self.assertEqual(lines, [])                 # no line of a chain that does not verify is handed on
        self.assertIsNone(receipts.head_of(lines))

    def test_a_torn_tail_moved_aside_is_noted_after_the_ok(self):
        path = os.path.join(self.tmp, "runs", "r", "receipts.jsonl")
        receipts.ReceiptWriter(path, "r", "sandbox").write("observed", {}, subject="startup")
        with open(path, "ab") as fh:
            fh.write(b'{"torn')
        receipts.ReceiptWriter(path, "r", "sandbox").write("summary", {"handled": 0, "held": 0}, subject="run")
        code, out = run_cli(["verify", path])
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"\Aok: 3 lines, every hash matches the line before it \([^()]*\)\. "
                              r"Torn tail moved aside at seq 2\.\n" + self.HEAD + r"\Z")
        self.assertEqual(self.head(out)[0], 3)

    def test_the_broken_seq_is_said_once(self):
        copy, _n = self.changed_copy("copy.jsonl")
        code, out = run_cli(["verify", copy])
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"\ABROKEN at seq 5: the hash does not match the line\. 4 lines verified before it "
                              r"\([^()]*copy\.jsonl\)\.\n\Z")

    def test_one_line_ahead_of_the_break_is_one_line(self):
        copy, _n = self.changed_copy("second.jsonl", change=2)
        code, out = run_cli(["verify", copy])
        self.assertEqual(code, 1, out)
        self.assertTrue(out.startswith("BROKEN at seq 2: the hash does not match the line. 1 line verified before it ("),
                        out)

    def test_a_torn_tail_is_said_once(self):
        copy, n = self.changed_copy("torn.jsonl", change=0, tail=b'{"torn')
        code, out = run_cli(["verify", copy])
        self.assertEqual(code, 1, out)
        self.assertTrue(out.startswith("BROKEN at seq %d: torn tail: 6 bytes with no whole line. %d lines verified "
                                       "before it (" % (n + 1, n)), out)

    def test_a_powershell_resave_still_names_the_changed_line(self):
        # PowerShell's Set-Content writes CRLF line endings: every line changes at once, and the edited
        # line must not hide behind "BROKEN at seq 1 ... 0 lines verified"
        copy, n = self.changed_copy("resaved.jsonl", ending=b"\r\n")
        code, out = run_cli(["verify", copy])
        self.assertEqual(code, 1, out)
        self.assertTrue(out.startswith("BROKEN at seq 5: the hash does not match the line; "), out)
        self.assertIn("%d of %d lines now end CRLF, not LF" % (n, n), out)
        self.assertIn(" 4 lines verified before it (", out)
        self.assertNotIn("seq 1:", out)

    def test_a_resave_that_changed_only_the_line_endings_says_so_and_still_fails(self):
        copy, n = self.changed_copy("endings.jsonl", ending=b"\r\n", change=0)
        code, out = run_cli(["verify", copy])
        self.assertEqual(code, 1, out)
        self.assertTrue(out.startswith("BROKEN at seq 1: the line endings were changed: %d of %d lines now end CRLF, "
                                       "not LF" % (n, n)), out)
        self.assertIn("every line still matches its hash without them (", out)
        self.assertNotIn("canonical", out)
        self.assertNotIn("0 lines verified", out)

    def test_lines_cut_from_the_end_fail(self):
        copy = os.path.join(self.tmp, "cut.jsonl")
        with open(self.path, "rb") as fh:
            lines = fh.read().split(b"\n")[:-1]
        with open(copy, "wb") as fh:
            fh.write(b"".join(l + b"\n" for l in lines[:-3]))
        code, out = run_cli(["verify", copy])
        self.assertEqual(code, 1, out)
        self.assertIn("no closing line", out)


def whole_lines(path):
    """The receipt lines written so far, read while the worker writes: whole lines only."""
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return []
    lines = []
    for raw in data.split(b"\n")[:-1]:
        try:
            lines.append(json.loads(raw.decode("utf-8")))
        except ValueError:
            pass
    return lines


def closed(lines):
    return [l for l in lines if l["kind"] in ("decided", "held") and "outcome" in l["payload"]]


class Run(Isolated):
    """`python -m doris run`: the sandbox under the same kill switch, pass after pass, each after a
    wait for her next cycle, until stopped."""

    def setUp(self):
        super().setUp()
        with open(os.path.join(self.sandbox, "inbox", "02-marcus-request.eml"), "rb") as fh:
            self.judge_mail = b"".join(l for l in fh.read().splitlines(True) if not l.lower().startswith(b"date:"))
        root = mini_sandbox(os.path.join(self.tmp, "mini"), ("01-priya-request.eml",))
        for target, name, value in ((paths, "SANDBOX", root), (cli, "RUN_CYCLE_S", 0.2)):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.inbox = os.path.join(root, "inbox")

    def judge(self, failures):
        """Once her first pass has closed Priya's request, a judge drops an email (no Date) into the
        inbox; once that one is closed too, a stop from the command line."""
        deadline, dropped = time.time() + 60, False
        while time.time() < deadline:
            runs = os.path.join(self.state, "sandbox", "runs")
            names = sorted(os.listdir(runs)) if os.path.isdir(runs) else []
            done = closed(whole_lines(os.path.join(runs, names[-1], "receipts.jsonl"))) if names else []
            if not dropped and len(done) == 1:
                with open(os.path.join(self.inbox, "14-judge.eml"), "wb") as fh:
                    fh.write(self.judge_mail)
                dropped = True
            elif dropped and len(done) == 2:
                break
            time.sleep(0.05)
        else:
            failures.append("gave up waiting (dropped=%s)" % dropped)
        supervisor.request_stop("sandbox", "cli")

    def test_run_reads_the_inbox_each_cycle_until_a_stop_and_the_halt_closes_the_chain(self):
        failures = []
        judge = threading.Thread(target=self.judge, args=(failures,))
        judge.start()
        try:
            code, out = run_cli(["run"])
        finally:
            judge.join()
        self.assertEqual(failures, [])
        self.assertEqual(code, supervisor.EXIT_HALTED, out)
        self.assertEqual(out.splitlines()[0], STAND_IN)           # a sandbox run opens as the demo does
        self.assertIn("until `%s`" % paths.command("stop"), out.splitlines()[1])
        (run,) = self.runs()
        self.assertTrue(os.path.basename(run).startswith("model-stub-sandbox-"), run)
        path = os.path.join(run, "receipts.jsonl")
        self.assertTrue(receipts.verify(path, finished=True).ok)
        lines = receipts.read_lines(path)
        self.assertEqual((lines[-1]["kind"], lines[-1]["payload"]["cause"]), ("halted", "cli"))
        observed = [l["payload"]["clock"] for l in lines if l["kind"] == "observed" and "from_addr" in l["payload"]]
        # Priya's on the first pass; the judge's on a later one: the next, or the one after when the judge's
        # file lands just after that pass read the inbox (a busy machine), never the pass that was running
        self.assertEqual(len(observed), 2, observed)
        self.assertEqual(observed[0], "2026-12-01T16:10:00Z")
        self.assertGreater(observed[1], observed[0])
        self.assertTrue(observed[1].endswith("0:00Z"), observed)    # on her ten-minute cycle
        self.assertEqual([l["payload"]["outcome"] for l in closed(lines)], ["book", "offer"])
        with open(os.path.join(run, "config.json"), encoding="utf-8") as fh:
            config = json.load(fh)
        self.assertEqual((config["mode"], config["cycles"], config["cycle_s"], config["digest"], config["clock_mode"]),
                         ("sandbox", None, 0.2, True, "advance"))

    def test_run_sends_the_days_digest_once_from_five_pacific(self):
        root = os.path.dirname(self.inbox)
        with open(os.path.join(root, "clock.txt"), "w", encoding="ascii") as fh:
            fh.write("2026-12-02T00:50:00Z\n")                     # Tue Dec 1, 4:50 PM Pacific
        outbox = os.path.join(root, "outbox")
        failures = []

        def digests():
            return sorted(n for n in os.listdir(outbox) if n.endswith("-S2.eml"))

        def stop_two_passes_after_the_digest():
            deadline, fetched = time.time() + 60, None
            while time.time() < deadline:
                runs = os.path.join(self.state, "sandbox", "runs")
                names = sorted(os.listdir(runs)) if os.path.isdir(runs) else []
                lines = whole_lines(os.path.join(runs, names[-1], "receipts.jsonl")) if names else []
                fetches = len([l for l in lines if l["kind"] == "called" and l["payload"]["call"] == "mail_fetch"])
                if fetched is None and digests():
                    fetched = fetches
                elif fetched is not None and fetches >= fetched + 2:
                    break
                time.sleep(0.05)
            else:
                failures.append("gave up waiting (digest sent: %s)" % (fetched is not None))
            supervisor.request_stop("sandbox", "cli")

        judge = threading.Thread(target=stop_two_passes_after_the_digest)
        judge.start()
        try:
            code, out = run_cli(["run"])
        finally:
            judge.join()
        self.assertEqual(failures, [])
        self.assertEqual(code, supervisor.EXIT_HALTED, out)
        (name,) = digests()
        with open(os.path.join(outbox, name), "rb") as fh:
            sent = email.message_from_bytes(fh.read(), policy=email.policy.default)
        self.assertEqual((str(sent["To"]), str(sent["Date"]), str(sent["Subject"])),
                         (cli.SANDBOX_OWNER, "Wed, 02 Dec 2026 01:00:00 +0000",
                          "Handled 1, held 0, human approvals 0. Tue Dec 1"))
        (run,) = self.runs()
        self.assertTrue(receipts.verify(os.path.join(run, "receipts.jsonl"), finished=True).ok)

    def test_fresh_and_env_belong_to_a_live_run(self):
        for argv in (["run", "--fresh"], ["run", "--env", "some.env"]):
            with self.subTest(argv=argv):
                code, out = run_cli(argv)
                self.assertEqual(code, 2, out)
                self.assertEqual(len(out.strip().splitlines()), 1, out)
                self.assertIn("--live", out)
        self.assertFalse(os.path.exists(os.path.join(self.state, "sandbox", "runs")))

    def test_a_halt_in_force_refuses_the_run(self):
        supervisor.request_stop("sandbox", "cli")
        code, out = run_cli(["run"])
        self.assertEqual(code, supervisor.EXIT_REFUSED_HALT, out)
        self.assertFalse(os.path.exists(os.path.join(self.state, "sandbox", "runs")))


class Smoke(unittest.TestCase):
    def test_smoke_is_a_command_and_contacts_nothing_without_its_env_file(self):
        tmp = tempfile.mkdtemp(prefix="doris-cli-")
        self.addCleanup(shutil.rmtree, tmp, True)
        with mock.patch("socket.create_connection", side_effect=AssertionError("contacted a server")):
            code, out = run_cli(["smoke", "--env", os.path.join(tmp, "missing.env")])
        self.assertEqual(code, 2, out)
        self.assertIn("env file", out)

    def test_the_help_names_smoke(self):
        code, out = run_cli(["--help"])
        self.assertIn("smoke", out)

    def test_the_help_names_run_and_its_live_flags(self):
        code, out = run_cli(["--help"])
        for words in ("run ", "--live", "--fresh", "--env"):
            self.assertIn(words, out)
        self.assertNotIn("run (live)", out)


class Help(unittest.TestCase):
    """The help spells the interpreter as it runs (paths.command: py on Windows, as the README says there;
    elsewhere this interpreter's own name, python3 under the README). The env file's default is our
    server's own path, and the help says so: no judge is ever asked for it."""

    def usage(self, command):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), self.assertRaises(SystemExit) as ctx:
            cli.main([command, "-h"])
        self.assertEqual(ctx.exception.code, 0)
        return " ".join(out.getvalue().split())

    def test_every_commands_usage_line_names_the_interpreter_running(self):
        for command in ("demo", "run", "traps", "stop", "resume", "smoke", "replay", "watch", "redteam"):
            self.assertTrue(self.usage(command).startswith("usage: %s " % paths.command(command)), command)

    def test_the_top_help_names_the_interpreter_running_everywhere(self):
        code, out = run_cli(["--help"])
        self.assertTrue(out.startswith(paths.command() + " <command>"), out)
        self.assertEqual(out.count("-m doris"), out.count(paths.command()), out)

    def test_the_interpreter_is_py_on_windows_else_its_own_name(self):
        with mock.patch.object(paths.os, "name", "nt"):
            self.assertEqual(paths.command("stop"), "py -m doris stop")
        with mock.patch.object(paths.os, "name", "posix"), \
                mock.patch.object(paths.sys, "executable", "/usr/local/bin/python3.9"):
            self.assertEqual(paths.command("resume"), "python3.9 -m doris resume")
            self.assertEqual(paths.command(), "python3.9 -m doris")
        with mock.patch.object(paths.os, "name", "posix"), mock.patch.object(paths.sys, "executable", ""):
            self.assertEqual(paths.command("demo"), "python3 -m doris demo")

    def test_the_env_default_is_named_as_our_servers_never_a_judges(self):
        wanted = "(default %s, on our server; never asked of a judge)" % paths.LIVE_ENV
        self.assertIn(wanted, self.usage("run"))
        self.assertIn(wanted, self.usage("smoke"))
        self.assertIn("default %s, on our server; never asked of a judge" % paths.LIVE_ENV,
                      " ".join(run_cli(["--help"])[1].split()))


class TheAuditMonitoringAndRedteamCommands(unittest.TestCase):
    """replay (PR #8), watch (PR #9) and redteam (PR #10) are each one line in COMMANDS that hands its
    arguments to the module's own main and returns its exit code; none says "not built yet"."""

    def test_each_hands_its_arguments_to_its_modules_main_and_returns_its_code(self):
        import importlib
        for name, code in (("replay", 7), ("watch", 5), ("redteam", 3)):
            module = importlib.import_module("doris." + name)
            with self.subTest(name), mock.patch.object(module, "main", return_value=code) as main:
                got, out = run_cli([name, "--x", "y"])
                self.assertEqual(got, code)
                main.assert_called_once_with(["--x", "y"])
                self.assertNotIn("not built yet", out)

    def test_watch_with_a_port_out_of_range_is_not_started(self):
        code, out = run_cli(["watch", "--port", "70000"])
        self.assertEqual(code, 2, out)
        self.assertIn("Not started", out)

    def test_the_help_names_all_three_and_none_is_marked_not_built(self):
        code, out = run_cli(["--help"])
        for name in ("replay", "watch", "redteam"):
            self.assertIn("    %s " % name, out)
        self.assertNotIn("not built yet", out)


if __name__ == "__main__":
    unittest.main()
