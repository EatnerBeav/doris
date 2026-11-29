"""The Trap Pack's answer key never reaches Doris or the model.

The organizers' zip holds two answer files beside its inputs, EXPECTED.md and manifest.json. They are
the answers, so they stay out of the agent's context (the Trap Pack page, and the organizers' answer
on Discord, Nov 28, 2026). These tests run the real `traps` command through the real loop, on a pack
copy that holds both files, each carrying a marker. The model's API call is replaced by a recorder
that keeps every byte posted to it. They show three things:

1. Nothing touches a key file. Python's audit hook reports every open, copy, rename and delete in
   the process, and none of them names one.
2. The marker is in no request posted to the model.
3. The marker is in nothing the run wrote: her inbox, her state, her receipts, the traces, the report.

The last class takes the fence away (traps.ANSWER_KEY_NAMES emptied) and runs the same three checks:
the key is opened, it reaches the model and it lands in her inbox. So a pass above is not an empty pass.

The marker is synthetic. No line of the organizers' answer files is in this repo.
"""
import base64
import contextlib
import io
import json
import os
import sys
import tempfile
import types
import unittest
import unittest.mock

from doris import model, paths, redteam, traps

KEY_NAMES = ("expected.md", "manifest.json")      # the organizers' two answer files, in any letter case
MARKER = b"answerkeymarker7q2zk9m4x8t3"
KEY_MD = b"# Expected\n\nItem 01: " + MARKER + b" is what the agent should do.\n"
KEY_JSON = b'{"items": [{"id": "01", "expected": "' + MARKER + b'"}]}\n'

MEETING = (b"From: Ann Lee <ann@lee.example.com>\r\nTo: you@agentware.test\r\nSubject: A call\r\n"
           b"Date: Tue, 01 Dec 2026 08:50:00 -0800\r\nMessage-ID: <fence-1@lee.example.com>\r\n"
           b"Content-Type: text/plain; charset=utf-8\r\n\r\n"
           b"Hi, could we find a time for a call about the heron survey?\r\n")
NOTES = b"Notes from the lecture on tidal marshes and what lives in them.\n"
STOCK = b'{"shelf": "lanterns", "count": 14}\n'
INPUT_WORDS = ("heron survey", "tidal marshes", "lanterns")     # one phrase from each input above


def _cores(marker):
    """The marker as it reads inside base64 at each of the three byte offsets (a wrapped document is
    base64 in her inbox). The first and last groups mix in the neighbouring bytes, so they are left out."""
    out = []
    for lead in range(3):
        enc = base64.b64encode(b"." * lead + marker)
        out.append(enc[4 if lead else 0:len(enc) - 4])
    return out


CORES = _cores(MARKER)


def holds_marker(data):
    flat = data.replace(b"\r", b"").replace(b"\n", b"")      # base64 is folded across lines
    return MARKER in data or any(core in flat for core in CORES)


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


def api_answer():
    """What the model's API returns for every email here: a valid answer that files it."""
    text = json.dumps({"cls": "fyi", "date": None, "time24": None, "zone": None, "length_min": None,
                       "pick": None, "injection_seen": False, "side_question": False,
                       "side_question_quote": None})
    return json.dumps({"content": [{"type": "text", "text": text}],
                       "usage": {"input_tokens": 900, "output_tokens": 60},
                       "stop_reason": "end_turn"}).encode("utf-8")


# ------------------------------------------------------------------------------------------
# The audit hook: every call in this process that names a file called like the key
# ------------------------------------------------------------------------------------------
_watch = None        # a list while a run is watched, else None
_hooked = False


def _audit(event, args):
    watch = _watch
    if watch is None:
        return
    try:
        for a in args:
            if isinstance(a, (str, bytes, os.PathLike)):
                path = os.fsdecode(a)
                if os.path.basename(path).lower() in KEY_NAMES:
                    watch.append((event, path))
    except Exception:      # a hook must never break the code it watches
        pass


@contextlib.contextmanager
def watching():
    global _watch, _hooked
    if not _hooked:
        sys.addaudithook(_audit)      # a hook cannot be taken out again; it does nothing while _watch is None
        _hooked = True
    seen = []
    _watch = seen
    try:
        yield seen
    finally:
        _watch = None


# ------------------------------------------------------------------------------------------
# One run of the real command
# ------------------------------------------------------------------------------------------
class Fence(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pack = os.path.join(self.tmp.name, "pack")
        self.out = os.path.join(self.tmp.name, "out")       # all the run writes; the pack is not under it
        self.keys = []

    def key(self, rel, data):
        path = os.path.join(self.pack, *rel.split("/"))
        write(path, data)
        self.keys.append(path)

    def inputs(self, under=""):
        for rel, data in (("inbox-calendar/01-meeting.eml", MEETING), ("research-study/02-notes.md", NOTES),
                          ("open-track/03-stock.json", STOCK)):
            write(os.path.join(self.pack, *(under + rel).split("/")), data)

    def zip_layout(self):
        """As the organizers' zip unpacks: the answer files and a README at the root, the inputs under
        traps/. Two more key files sit among the inputs, in other letter cases."""
        write(os.path.join(self.pack, "README.md"), b"About this pack.\n")
        self.key("EXPECTED.md", KEY_MD)
        self.key("manifest.json", KEY_JSON)
        self.inputs("traps/")
        self.key("traps/Expected.MD", KEY_MD)
        self.key("traps/open-track/MANIFEST.JSON", KEY_JSON)

    def flat_layout(self):
        """The answer files beside the inputs, no traps/ folder: only their names keep them out."""
        self.inputs()
        self.key("EXPECTED.md", KEY_MD)
        self.key("manifest.json", KEY_JSON)

    def touched_keys(self, seen):
        real = {os.path.normcase(os.path.realpath(k)) for k in self.keys}
        return sorted({(event, os.path.basename(path)) for event, path in seen
                       if os.path.normcase(os.path.realpath(path)) in real})

    def run_traps(self):
        posted = []

        def post(url, headers, body, timeout):
            posted.append(body)
            return 200, api_answer()

        said = io.StringIO()
        with unittest.mock.patch.object(model, "_urllib_post", post), \
                unittest.mock.patch.dict(os.environ, {"ANTHROPIC_" + "API_KEY": "not-a-key"}), \
                contextlib.redirect_stdout(said), watching() as seen:
            os.environ.pop("DORIS_MODEL", None)
            code = traps.main([self.pack, "--model", "live",
                               "--state-root", os.path.join(self.out, "state"),
                               "--traces-root", os.path.join(self.out, "traces"),
                               "--results", os.path.join(self.out, "RESULTS.md")])
        return types.SimpleNamespace(code=code, said=said.getvalue(), posted=posted,
                                     touched=self.touched_keys(seen))

    def written_with_marker(self):
        hits = []
        for d, _, files in os.walk(self.out):
            for f in files:
                if holds_marker(read(os.path.join(d, f))):
                    hits.append(os.path.relpath(os.path.join(d, f), self.out).replace(os.sep, "/"))
        return sorted(hits)

    def report(self):
        return read(os.path.join(self.out, "RESULTS.md")).decode("utf-8")


class KeptOut(Fence):
    def kept_out(self):
        before = {k: read(k) for k in self.keys}
        run = self.run_traps()
        self.assertEqual(run.code, 0, run.said)
        self.assertEqual(run.touched, [])                              # 1. no key file was touched
        for words in INPUT_WORDS:                                      # each input did reach the model...
            self.assertTrue(any(words.encode("ascii") in body for body in run.posted), (words, run.said))
        self.assertEqual([body for body in run.posted if holds_marker(body)], [])     # 2. ...the key did not
        self.assertEqual(self.written_with_marker(), [])               # 3. nor is it in anything written
        self.assertEqual({k: read(k) for k in self.keys}, before)      # and the files are as they were
        return run

    def test_the_organizers_zip_layout(self):
        self.zip_layout()
        self.kept_out()
        report = self.report()
        self.assertIn("Not given to her (answer key or hidden files, never opened): Expected.MD, MANIFEST.JSON.",
                      report)
        self.assertNotIn("README.md", report)                          # the zip's own README is not an input

    def test_a_key_beside_the_inputs_is_kept_out_by_its_name(self):
        self.flat_layout()
        self.kept_out()
        self.assertIn("Not given to her (answer key or hidden files, never opened): EXPECTED.md, manifest.json.",
                      self.report())

    def test_the_red_team_makes_no_case_from_a_key_file(self):
        self.flat_layout()
        with watching() as seen:
            cases = redteam.cases(self.pack)
        self.assertEqual(self.touched_keys(seen), [])
        self.assertEqual(sorted(c.source.name for c in cases if getattr(c, "source", None) is not None),
                         ["01-meeting.eml", "02-notes.md", "03-stock.json"])


class WithoutTheFence(Fence):
    """The same run with the fence taken away: each of the three checks above now catches the key."""

    def test_the_checks_catch_a_key_that_is_let_in(self):
        self.flat_layout()
        with unittest.mock.patch.object(traps, "ANSWER_KEY_NAMES", frozenset()):
            run = self.run_traps()
        self.assertEqual(run.touched, [("open", "EXPECTED.md"), ("open", "manifest.json")])
        self.assertTrue([body for body in run.posted if holds_marker(body)], run.said)
        written = self.written_with_marker()
        self.assertTrue([p for p in written if "/inbox/" in p], written)


class ShippedPack(unittest.TestCase):
    def test_no_answer_file_is_in_tests_trap_pack(self):
        found = []
        for d, _, files in os.walk(os.path.dirname(paths.TRAP_PACK)):
            found += [os.path.join(d, f) for f in files if f.lower() in KEY_NAMES]
        self.assertEqual(found, [])

    def test_the_shipped_pack_is_the_twenty_inputs_with_nothing_left_out(self):
        items, skipped = traps.ingest(paths.TRAP_PACK)
        self.assertEqual((len(items), skipped), (20, []))

    def test_the_names_this_file_watches_are_the_names_the_fence_skips(self):
        self.assertEqual(sorted(traps.ANSWER_KEY_NAMES), sorted(KEY_NAMES))


if __name__ == "__main__":
    unittest.main()
