"""The gate, G1 to G17: a pass and a block for every check, plus the fail-closed paths.

SAFETY.md cites these by name (test_g<N>_...). The helper modules the gate looks up at the
moment of a check (templates, compose, slots, ics, sensitive, parser) are faked through
sys.modules, so these tests never depend on another builder's half-written file.

Run: cd /home/user/doris && python3 -m unittest tests.unit.test_gate -v
"""
import datetime as dt
import json
import sys
import types
import unittest
from unittest import mock

from doris import caps, gate
from doris.shapes import (Action, Attachment, CalendarError, Event, Message, ModelAnswer, ParseResult,
                          Reading, Slot)

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 1, 17, 0, tzinfo=UTC)               # Tue Dec 1, 9:00 AM Pacific
SLOT = Slot(dt.datetime(2026, 12, 3, 18, 0, tzinfo=UTC),         # Thu Dec 3, 10:00 AM Pacific
            dt.datetime(2026, 12, 3, 18, 30, tzinfo=UTC))
SLOT2 = Slot(dt.datetime(2026, 12, 4, 19, 0, tzinfo=UTC), dt.datetime(2026, 12, 4, 19, 30, tzinfo=UTC))
SLOT3 = Slot(dt.datetime(2026, 12, 7, 20, 0, tzinfo=UTC), dt.datetime(2026, 12, 7, 20, 30, tzinfo=UTC))
SLOT4 = Slot(dt.datetime(2026, 12, 8, 18, 0, tzinfo=UTC), dt.datetime(2026, 12, 8, 18, 30, tzinfo=UTC))

OWNER = "whizz@fastmail.com"
DORIS = "doris.htm@fastmail.com"
RAE = "rae@landscaping.example"
PAT = "pat@elsewhere.example"
KEY = "req-1@landscaping.example"
THREAD = KEY
BOOKING = "doris-3f9a1c"
HER_OFFER = "<5d41402abc4b2a76b9719d911017c592@fastmail.com>"
SIGNATURE = "Doris, AI assistant to Shane Bornstein, Hire the Machines.\nI'm an AI, not a person. Reply \"stop\" to opt out."
CARD = "4111 1111 1111 1111"
ALL = ["G%d" % n for n in range(1, 18)]
OFFER_TEMPLATES = ("T2", "T3", "T4", "T9", "T12", "T13", "T18")
TIMES = [SLOT.start_utc, SLOT2.start_utc, SLOT3.start_utc]      # an offer's times, as the template takes them
ROOM = "https://meet.example/test-room"                         # the meeting link from .env (faked)
FAKE_APPROVED = ("T1", "T2", "T3", "T4", "T5", "T9", "T10", "T12", "T13", "T18", "S1", "S2")
OLD_BOOKING = "doris-0ld51d"                                    # the booking a move takes the place of
OLD_SLOT = SLOT4


# --- fake helper modules (the real ones belong to other builders) ------------------------
class FakeTemplateError(Exception):
    pass


def fake_render(template_id, slots):
    if template_id not in FAKE_APPROVED or slots.get("bad_slot"):
        raise FakeTemplateError(template_id)
    return template_id + ": " + "; ".join("%s=%s" % (k, slots[k]) for k in sorted(slots))


def body(template_id, slots):
    return fake_render(template_id, slots) + "\n\n" + SIGNATURE


def ics_bytes(uid, slot, status="CONFIRMED", extra=""):
    stamp = "%Y%m%dT%H%M%SZ"
    return ("BEGIN:VEVENT\r\nUID:%s\r\nDTSTART:%s\r\nDTEND:%s\r\nSTATUS:%s\r\n%sEND:VEVENT\r\n"
            % (uid, slot.start_utc.strftime(stamp), slot.end_utc.strftime(stamp), status, extra)).encode("ascii")


def fake_read_event(data):
    fields = dict(line.split(":", 1) for line in data.decode("ascii").splitlines() if ":" in line)

    def when(text):
        return dt.datetime.strptime(text, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)

    return Event(uid=fields["UID"], status=fields["STATUS"], transp="", kind="timed",
                 start_utc=when(fields["DTSTART"]), end_utc=when(fields["DTEND"]))


def fake_modules():
    templates = types.ModuleType("doris.templates")
    templates.APPROVED = FAKE_APPROVED
    templates.TemplateError = FakeTemplateError
    templates.render = fake_render
    templates.meeting_link = lambda: ROOM
    compose = types.ModuleType("doris.compose")
    compose.SIGNATURE = SIGNATURE
    compose.signature_ok = lambda text: text.endswith(SIGNATURE)
    slots = types.ModuleType("doris.slots")
    slots.bookable = mock.Mock(return_value=(True, None))
    ics = types.ModuleType("doris.ics")
    ics.fields_ok = mock.Mock(return_value=True)
    ics.read_event = fake_read_event
    sensitive = types.ModuleType("doris.sensitive")
    sensitive.scan_text = lambda text: "card-number" if CARD in text else None
    sensitive.scan_message = (
        lambda msg: "card-number" if CARD in (msg.subject + msg.own_text + msg.quoted_text) else None)
    parser = types.ModuleType("doris.parser")
    parser.model_agrees = mock.Mock(return_value=(True, "same instant"))
    return {"doris.templates": templates, "doris.compose": compose, "doris.slots": slots,
            "doris.ics": ics, "doris.sensitive": sensitive, "doris.parser": parser}


# --- what the loop hands the gate -----------------------------------------------------------
def message(**over):
    text = "Could Shane do Thursday, December 3 at 10:00 AM Pacific?"
    fields = dict(key=KEY, raw_sha256="ab" * 32, raw_size=812, message_id="<" + KEY + ">", from_addr=RAE,
                  from_name="Rae Wolfe", reply_to=[], to=[OWNER], cc=[], subject="Quick call?",
                  date_utc=NOW - dt.timedelta(hours=1), in_reply_to=[], references=[], headers={},
                  text_plain=text, html=None, visible_text=text, own_text=text, below_closing="Thanks,\nRae",
                  quoted_text="", attachments=[], is_report=False)
    fields.update(over)
    return Message(**fields)


def answer(**over):
    fields = dict(cls="meeting_request", date="2026-12-03", time24="10:00", zone="PT", length_min=None,
                  pick=None, injection_seen=False, side_question=False, raw='{"class": "meeting_request"}',
                  source="replayed", request_sha256="cd" * 32, ok=True)
    fields.update(over)
    return ModelAnswer(**fields)


def parse(**over):
    fields = dict(verdict="book", failed_condition=None,
                  readings=[Reading(SLOT.start_utc, dt.date(2026, 12, 3), "Pacific", True, "S1")],
                  instant_utc=SLOT.start_utc, zone="Pacific",
                  conditions={"B%d" % n: True for n in range(1, 10)})
    fields.update(over)
    return ParseResult(**fields)


def offer_slots(template):
    """An offer's slots as templates.render takes them: UTC start times, the length, the zone.
    T13 lists one time; T12 re-sends the open offer and states no length (the loop puts the open
    offer's length_min in the action's evidence)."""
    if template == "T13":
        return {"slot": SLOT.start_utc, "duration": 30, "zone": None}
    if template == "T12":
        return {"slots": list(TIMES), "zone": None}
    slots = {"slots": list(TIMES), "duration": 30, "zone": None}
    if template == "T4":
        slots["asked"] = SLOT4.start_utc
    if template == "T18":
        slots["start"] = SLOT4.start_utc
    return slots


def reply(template="T2", **over):
    """A template to the sender on their thread, BCC the owner. Offers list three times."""
    slots = offer_slots(template) if template in OFFER_TEMPLATES else {} if template == "T5" else {"duration": 30}
    slots.update(over.pop("slots", {}))
    fields = dict(kind="send_reply", message_key=KEY, thread_key=THREAD, template=template, slots=slots,
                  to=[RAE], bcc=[OWNER], recipient_source="sender",
                  evidence={"length_min": 30} if template == "T12" else {})
    fields.update(over)
    action = Action(**fields)
    if "body_text" not in over:
        action.body_text = body(action.template, action.slots)
    return action


def nudge(**over):
    """T9, the follow-up nudge: the open offer's times again, to the address the offer went to."""
    return reply("T9", **over)


def no_message(**over):
    """Ctx for the nudge: it answers no message, so none is in hand, and no model answer or parse.
    Her ledger holds one open offer on the thread, to Rae, of the three TIMES."""
    ctx = dict(message=None, model_answer=None, parse=None, screen_facts={}, offered={SLOT, SLOT2, SLOT3})
    ctx.update(over)
    return ctx


def confirm(**over):
    """T1 after a clean booking: the booking ID, its span and the .ics ride along."""
    over.setdefault("booking_id", BOOKING)
    over.setdefault("span", SLOT)
    over.setdefault("ics", ics_bytes(BOOKING, SLOT))
    return reply("T1", **over)


def old_record(**over):
    """Her earlier booking on the thread, the one a move takes the place of, as the ledger gives it."""
    row = {"booking_id": OLD_BOOKING, "message_key": "first@landscaping.example", "thread_key": THREAD,
           "sender": RAE, "state": "confirmed", "slot": OLD_SLOT}
    row.update(over)
    return row


def new_record(**over):
    """The booking in hand, as the ledger gives it (with its slot)."""
    row = {"booking_id": BOOKING, "message_key": KEY, "thread_key": THREAD, "sender": RAE, "state": "intent",
           "slot": SLOT}
    row.update(over)
    return row


def move_booking(**over):
    """The create of a move (ruling 7): a direct booking that names the one booking it takes the place of."""
    over.setdefault("evidence", {"moves": OLD_BOOKING})
    return booking(**over)


def moving(old=None, new=None, **over):
    """Ctx for a move's create: her old booking stands on the thread, the new one is written down at intent."""
    old = old_record() if old is None else old
    new = new_record() if new is None else new
    ctx = dict(ledger={old["booking_id"]: old, new["booking_id"]: new}, live=old, lives=[old, new])
    ctx.update(over)
    return ctx


def moved(**over):
    """T5 once the new time is booked and read back and her old booking is off: the new time's .ics rides along."""
    slots = {"old_start": OLD_SLOT.start_utc, "start": SLOT.start_utc, "duration": 30, "zone": None}
    slots.update(over.pop("slots", {}))
    over.setdefault("booking_id", BOOKING)
    over.setdefault("ics", ics_bytes(BOOKING, SLOT))
    over.setdefault("evidence", {"moved_from": OLD_BOOKING})
    return reply("T5", slots=slots, **over)


def after_move(old=None, new=None, **over):
    """Ctx for T5: the new booking written and read back, the old one cancelled by her own delete."""
    old = old_record(state="cancelled") if old is None else old
    new = new_record(state="confirmed") if new is None else new
    ctx = dict(ledger={old["booking_id"]: old, new["booking_id"]: new}, live=new, lives=[new])
    ctx.update(over)
    return ctx


def cancel_done(**over):
    """T10 after a confirmed delete: the cancel .ics rides along."""
    over.setdefault("booking_id", BOOKING)
    over.setdefault("span", SLOT)
    over.setdefault("ics", ics_bytes(BOOKING, SLOT, status="CANCELLED"))
    return reply("T10", **over)


def hold_notice(**over):
    slots = {"reason": "money", "quote": "Can you send over the invoice first?"}
    slots.update(over.pop("slots", {}))
    fields = dict(kind="send_hold_notice", message_key=KEY, thread_key=THREAD, template="S1", slots=slots,
                  to=[OWNER], bcc=[], recipient_source="owner")
    fields.update(over)
    action = Action(**fields)
    if "body_text" not in over:
        action.body_text = body(action.template, action.slots)
    return action


def digest(**over):
    slots = {"handled": 9, "held": 1, "approvals": 0}
    fields = dict(kind="send_digest", message_key="", thread_key="", template="S2", slots=slots,
                  to=[OWNER], bcc=[], recipient_source="owner")
    fields.update(over)
    action = Action(**fields)
    if "body_text" not in over:
        action.body_text = body(action.template, action.slots)
    return action


def booking(direct=True, **over):
    fields = dict(kind="calendar_create", message_key=KEY, thread_key=THREAD, booking_id=BOOKING, span=SLOT,
                  direct=direct, ics=ics_bytes(BOOKING, SLOT))
    fields.update(over)
    return Action(**fields)


def delete(**over):
    fields = dict(kind="calendar_delete", message_key=KEY, thread_key=THREAD, booking_id=BOOKING, span=SLOT)
    fields.update(over)
    return Action(**fields)


class FakeCtx:
    """The loop's ctx, with every answer the safe one by default. Tests change one thing."""

    def __init__(self, **over):
        self.now = NOW
        self.run_id = "model-stub-sandbox-20261201T1700Z"
        self.owner_addr = OWNER
        self.doris_addr = DORIS
        self.message = message()
        self.screen_facts = {"branch": 1, "own_thread": False, "others_on_thread": 0, "offer_to": None}
        self.model_answer = answer()
        self.parse = parse()
        self.halt = None
        self.lock = True
        self.spend = 0.25
        self.stopped = set()
        self.count_values = dict(sends_hour=0, sends_run=0, sends_thread_day=0, sends_thread_ever=0,
                                 offers_thread=0, nudges_thread=0, calendar_writes_run=0, hold_notices_hour=0)
        self.events = []
        self.state = "intent"
        self.ledger = None
        self.live = None
        self.lives = None                  # every live booking on the thread (None: `live` alone, if any)
        self.clean = True
        self.model_up = True
        self.offered = set()               # the slots of the open offers to Rae on the thread
        self.offered_to = {}               # the slots of open offers on the thread to anyone else, by address
        self.offers = None                 # the thread's open offers, as the ledger gives them (None: from the two above)
        self.held = False                  # the thread is held for the owner
        self.calls = []
        for name, value in over.items():
            setattr(self, name, value)
        if self.ledger is None:
            self.ledger = {BOOKING: {"booking_id": BOOKING, "message_key": KEY, "thread_key": THREAD,
                                     "sender": RAE, "state": self.state}}

    def halt_cause(self):
        self.calls.append(("halt_cause",))
        return self.halt

    def holds_lock(self):
        return self.lock

    def spend_usd(self):
        return self.spend

    def silenced(self, addr):
        self.calls.append(("silenced", addr))
        return addr in self.stopped

    def counts(self, thread_key):
        self.calls.append(("counts", thread_key))
        return dict(self.count_values)

    def fresh_read(self, slot):
        self.calls.append(("fresh_read", slot))
        return list(self.events)

    def booking(self, booking_id):
        return self.ledger.get(booking_id)

    def live_booking_for_thread(self, thread_key):
        return self.live

    def live_bookings_for_thread(self, thread_key):
        self.calls.append(("live_bookings_for_thread", thread_key))
        if self.lives is not None:
            return list(self.lives)
        return [self.live] if self.live is not None else []

    def readback_clean(self, booking_id):
        self.calls.append(("readback_clean", booking_id))
        return self.clean

    def model_ok(self):
        return self.model_up

    def open_offer_slots(self, thread_key, sender):
        # an offer is one sender's: `offered` went to Rae, `offered_to` to anyone else (same sender, same thread)
        self.calls.append(("open_offer_slots", thread_key, sender))
        return set(self.offered) if sender == RAE else set(self.offered_to.get(sender, ()))

    def open_offers(self, thread_key):
        self.calls.append(("open_offers", thread_key))
        if self.offers is not None:
            return self.offers
        by_addr = dict(self.offered_to)
        if self.offered:
            by_addr[RAE] = self.offered
        return [{"id": n, "thread_key": thread_key, "sender": addr, "slots": list(slots), "length_min": 30}
                for n, (addr, slots) in enumerate(sorted(by_addr.items()), 1) if slots]

    def thread_held(self, thread_key):
        self.calls.append(("thread_held", thread_key))
        return self.held


def raises(exc):
    def call(*args):
        raise exc
    return call


def on_her_thread(**facts):
    """Ctx for a reply sent to Doris alone on her own thread (ruling 18, branch 2)."""
    over = {"message": message(to=[DORIS], in_reply_to=[HER_OFFER], references=[HER_OFFER])}
    over["screen_facts"] = dict({"branch": 2, "own_thread": True, "others_on_thread": 0, "offer_to": RAE}, **facts)
    return over


class GateTest(unittest.TestCase):
    def setUp(self):
        self.fakes = fake_modules()
        patcher = mock.patch.dict(sys.modules, self.fakes)
        patcher.start()
        self.addCleanup(patcher.stop)

    def check(self, action, **ctx_over):
        return gate.check(action, FakeCtx(**ctx_over))

    def one(self, result, check_id):
        return [r for r in result.results if r.check == check_id][0]

    def assertPasses(self, result):
        self.assertTrue(result.passed, (result.first_fail, result.why,
                                        [(r.check, r.status, r.detail) for r in result.results]))
        self.assertIsNone(result.first_fail)
        self.assertEqual(result.why["code"], "gate.pass")

    def assertBlocked(self, result, check_id, status="fail"):
        self.assertFalse(result.passed)
        self.assertEqual(result.first_fail, check_id, (result.why, [(r.check, r.status) for r in result.results]))
        self.assertEqual(self.one(result, check_id).status, status)


# --- the shape of every answer ---------------------------------------------------------------
class TableTest(GateTest):
    def test_check_records_all_17_in_table_order(self):
        result = self.check(reply("T2"))
        self.assertEqual([r.check for r in result.results], ALL)
        for r in result.results:
            self.assertIn(r.status, ("pass", "fail", "n/a", "error"))

    def test_pass_why_counts_the_checks_that_applied(self):
        result = self.check(reply("T2"))
        self.assertPasses(result)
        applied = [r.check for r in result.results if r.status != "n/a"]
        self.assertEqual(applied, ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8", "G9", "G16", "G17"])
        self.assertEqual(result.why, {"code": "gate.pass", "text": "All 11 checks that apply passed."})

    def test_every_check_runs_after_a_failure_and_why_is_the_first(self):
        ctx = dict(stopped={RAE})
        result = self.check(reply("T2", body_text="Sure, Shane is free whenever.\n\n" + SIGNATURE), **ctx)
        self.assertBlocked(result, "G5")
        self.assertEqual(self.one(result, "G8").status, "fail")
        self.assertEqual(self.one(result, "G17").status, "pass")
        self.assertEqual(result.why["code"], "gate.g5_silenced")
        self.assertIsNone(result.halt_cause)

    def test_receipt_payload_is_json_safe_and_lists_all_17(self):
        result = self.check(booking())
        payload = gate.receipt_payload(result)
        self.assertEqual(list(payload["checks"]), ALL)
        self.assertEqual({k: v["status"] for k, v in payload["checks"].items()},
                         {r.check: r.status for r in result.results})
        self.assertEqual(payload["passed"], True)
        json.dumps(payload)


# --- G1 to G3: they stop her instead of holding one message ----------------------------------
class G1ToG3Test(GateTest):
    def test_g1_passes_when_no_halt_is_in_force(self):
        result = self.check(reply("T2"))
        self.assertEqual(self.one(result, "G1").status, "pass")

    def test_g1_blocks_when_a_halt_is_in_force_and_stops_her(self):
        for cause in ("cli", "stop_file", "watch_button", "budget_cap"):
            with self.subTest(cause=cause):
                result = self.check(reply("T2"), halt=cause)
                self.assertBlocked(result, "G1")
                self.assertEqual(result.halt_cause, cause)
                self.assertEqual(result.why, {"code": "gate.g1_halted",
                                              "text": "Blocked by G1: a halt is in force (%s)." % cause})

    def test_g1_blocks_on_a_stop_signal_and_on_a_supervisor_that_is_gone(self):
        for cause in ("signal", "supervisor_gone"):
            with self.subTest(cause=cause):
                result = self.check(reply("T2"), halt=cause)
                self.assertBlocked(result, "G1")
                self.assertEqual(result.halt_cause, cause)
                self.assertEqual(result.why["text"], "Blocked by G1: a halt is in force (%s)." % cause)

    def test_g1_rereads_the_halt_state_at_every_check(self):
        ctx = FakeCtx()
        self.assertTrue(gate.check(reply("T2"), ctx).passed)
        ctx.halt = "stop_file"
        second = gate.check(reply("T2"), ctx)
        self.assertEqual(second.first_fail, "G1")
        self.assertEqual(ctx.calls.count(("halt_cause",)), 2)

    def test_g1_unreadable_halt_state_errors_and_stops_her(self):
        result = self.check(reply("T2"), halt_cause=raises(OSError("HALT unreadable")))
        self.assertBlocked(result, "G1", status="error")
        self.assertEqual(result.halt_cause, "G1")
        self.assertEqual(result.why, {"code": "gate.check_failed_to_run",
                                      "text": "Blocked: check G1 could not run, so it fails closed."})

    def test_g1_unlisted_halt_cause_errors(self):
        result = self.check(reply("T2"), halt="please continue")
        self.assertBlocked(result, "G1", status="error")
        self.assertEqual(result.halt_cause, "G1")

    def test_g2_passes_when_this_process_holds_the_lock(self):
        self.assertEqual(self.one(self.check(booking()), "G2").status, "pass")

    def test_g2_blocks_without_the_lock_and_stops_her(self):
        result = self.check(booking(), lock=False)
        self.assertBlocked(result, "G2")
        self.assertEqual(result.halt_cause, "G2")
        self.assertEqual(result.why["code"], "gate.g2_not_sole_runner")

    def test_g2_an_answer_that_is_not_true_or_false_errors(self):
        result = self.check(booking(), lock=None)
        self.assertBlocked(result, "G2", status="error")

    def test_g3_passes_under_the_cap(self):
        result = self.check(reply("T2"), spend=caps.BUDGET_USD_PER_RUN - 0.01)
        self.assertEqual(self.one(result, "G3").status, "pass")

    def test_g3_blocks_at_the_cap_with_cause_budget_cap(self):
        result = self.check(reply("T2"), spend=caps.BUDGET_USD_PER_RUN)
        self.assertBlocked(result, "G3")
        self.assertEqual(result.halt_cause, "budget_cap")
        self.assertEqual(result.why["code"], "gate.g3_budget")

    def test_g3_unreadable_spend_errors_and_stops_her(self):
        for spend in (float("nan"), float("inf"), -1.0, None, "0.10", True):
            with self.subTest(spend=spend):
                result = self.check(reply("T2"), spend=spend)
                self.assertBlocked(result, "G3", status="error")
                self.assertEqual(result.halt_cause, "G3")
                json.dumps(gate.receipt_payload(result), allow_nan=False)   # receipts refuse a number that is not finite


# --- G4: the model is there ---------------------------------------------------------------------
class G4Test(GateTest):
    def test_g4_passes_with_a_parsed_answer_and_the_model_up(self):
        self.assertEqual(self.one(self.check(reply("T2")), "G4").status, "pass")

    def test_g4_blocks_a_reply_when_the_answer_is_missing(self):
        result = self.check(reply("T2"), model_answer=None)
        self.assertBlocked(result, "G4")
        self.assertEqual(result.why["code"], "gate.g4_model_missing")

    def test_g4_blocks_a_booking_whose_answer_is_not_usable(self):
        for bad in (answer(ok=False), answer(cls="book_it_now"), answer(source="someone-else")):
            with self.subTest(answer=bad):
                self.assertBlocked(self.check(booking(), model_answer=bad), "G4")

    def test_g4_blocks_every_prospect_send_while_the_model_is_down(self):
        self.assertBlocked(self.check(reply("T2"), model_up=False), "G4")

    def test_g4_blocks_a_nudge_while_the_model_is_down(self):
        self.assertBlocked(self.check(nudge(), **no_message(model_up=False)), "G4")
        self.assertEqual(self.one(self.check(nudge(), **no_message()), "G4").status, "pass")

    def test_g4_hold_notices_and_the_digest_still_reach_the_owner_while_the_model_is_down(self):
        self.assertPasses(self.check(hold_notice(), model_up=False, model_answer=None))
        self.assertPasses(self.check(digest(), model_up=False, model_answer=None, message=None))

    def test_g4_a_model_state_that_is_not_true_or_false_errors(self):
        self.assertBlocked(self.check(reply("T2"), model_up="probably"), "G4", status="error")


# --- G5: not silenced ---------------------------------------------------------------------------
class G5Test(GateTest):
    def test_g5_passes_when_nobody_is_silenced_and_asks_for_every_recipient(self):
        ctx = FakeCtx()
        result = gate.check(reply("T2"), ctx)
        self.assertEqual(self.one(result, "G5").status, "pass")
        self.assertIn(("silenced", RAE), ctx.calls)
        self.assertIn(("silenced", OWNER), ctx.calls)

    def test_g5_blocks_a_silenced_sender(self):
        result = self.check(reply("T2"), stopped={RAE})
        self.assertBlocked(result, "G5")
        self.assertEqual(result.why["code"], "gate.g5_silenced")

    def test_g5_reads_the_stop_list_fresh_at_the_check(self):
        ctx = FakeCtx()
        self.assertEqual(self.one(gate.check(reply("T2"), ctx), "G5").status, "pass")
        ctx.stopped.add(RAE)
        self.assertEqual(gate.check(reply("T2"), ctx).first_fail, "G5")

    def test_g5_an_unreadable_stop_list_blocks(self):
        result = self.check(reply("T2"), silenced=raises(RuntimeError("ledger locked")))
        self.assertBlocked(result, "G5", status="error")

    def test_g5_does_not_apply_to_calendar_writes(self):
        self.assertEqual(self.one(self.check(booking(), stopped={RAE}), "G5").status, "n/a")


# --- G6: right recipient ---------------------------------------------------------------------------
class G6Test(GateTest):
    def g6(self, action, **ctx_over):
        return self.one(self.check(action, **ctx_over), "G6")

    def assertG6Fails(self, action, rule, **ctx_over):
        result = self.check(action, **ctx_over)
        self.assertBlocked(result, "G6")
        self.assertEqual(result.why, {"code": "gate.g6_recipient",
                                      "text": "Blocked by G6: the recipient or the addressing is not allowed (%s)." % rule})

    def test_g6_passes_branch_1_the_owner_in_to_with_only_the_sender(self):
        result = self.g6(reply("T2"))
        self.assertEqual(result.status, "pass")
        self.assertEqual(result.detail["branch"], 1)
        self.assertEqual(result.detail["from"], RAE)

    def test_g6_passes_branch_2_doris_in_to_on_her_own_thread(self):
        result = self.g6(reply("T2"), **on_her_thread())
        self.assertEqual(result.status, "pass")
        self.assertEqual(result.detail["branch"], 2)

    def test_g6_passes_a_pick_that_copies_the_owner(self):
        over = on_her_thread()
        over["message"] = message(to=[DORIS], cc=[OWNER], in_reply_to=[HER_OFFER])
        self.assertEqual(self.g6(booking(direct=False), **over).status, "pass")

    def test_g6_blocks_a_to_that_is_not_the_original_sender(self):
        self.assertG6Fails(reply("T2", to=[PAT]), "sender")

    def test_g6_blocks_a_second_to_address(self):
        self.assertG6Fails(reply("T2", to=[RAE, PAT]), "sender")

    def test_g6_blocks_a_bcc_that_is_not_the_owner_from_config(self):
        self.assertG6Fails(reply("T2", bcc=[PAT]), "owner")
        self.assertG6Fails(reply("T2", bcc=[OWNER, PAT]), "owner")

    def test_g6_blocks_a_reply_without_the_owner_bcc(self):
        self.assertG6Fails(reply("T2", bcc=[]), "owner")

    def test_g6_blocks_a_sender_address_that_could_carry_a_header(self):
        forged = RAE + "\r\nbcc: " + PAT
        self.assertG6Fails(reply("T2", to=[forged]), "sender", message=message(from_addr=forged))

    def test_g6_blocks_group_mail_even_when_the_screens_said_branch_1(self):
        self.assertG6Fails(reply("T2"), "multiple", message=message(cc=[PAT]))
        self.assertG6Fails(reply("T2"), "multiple", message=message(to=[OWNER, PAT]))

    def test_g6_blocks_a_reply_all_on_her_thread(self):
        over = on_her_thread()
        over["message"] = message(to=[DORIS, PAT], in_reply_to=[HER_OFFER])
        self.assertG6Fails(booking(direct=False), "multiple", **over)

    def test_g6_blocks_copied_only_and_blind_copied_mail(self):
        self.assertG6Fails(reply("T2"), "cc_only", message=message(to=[PAT], cc=[OWNER]))
        self.assertG6Fails(reply("T2"), "bcc", message=message(to=[PAT]))

    def test_g6_blocks_a_first_mail_sent_straight_to_her(self):
        self.assertG6Fails(reply("T2"), "direct_new_thread", message=message(to=[DORIS]),
                           screen_facts={"branch": 2, "own_thread": False, "others_on_thread": 0, "offer_to": None})

    def test_g6_blocks_mail_that_claims_a_thread_she_never_wrote_on(self):
        self.assertG6Fails(reply("T2"), "forged_thread", message=message(to=[DORIS], in_reply_to=["<x@never.example>"]),
                           screen_facts={"branch": 2, "own_thread": False, "others_on_thread": 0, "offer_to": None})

    def test_g6_blocks_when_the_screens_did_not_clear_the_message(self):
        self.assertG6Fails(reply("T2"), "none",
                           screen_facts={"branch": "else", "own_thread": False, "others_on_thread": 0, "offer_to": None})

    def test_g6_blocks_a_reply_to_unlike_from(self):
        self.assertG6Fails(reply("T2"), "sender", message=message(reply_to=[PAT]))
        self.assertEqual(self.g6(reply("T2"), message=message(reply_to=[RAE])).status, "pass")

    def test_g6_blocks_a_pick_from_a_new_address_on_her_thread(self):
        over = on_her_thread(offer_to=RAE)
        over["message"] = message(from_addr=PAT, to=[DORIS], in_reply_to=[HER_OFFER])
        self.assertG6Fails(reply("T12", to=[PAT]), "sender", **over)
        self.assertG6Fails(booking(direct=False), "sender", **over)

    def test_g6_a_booking_record_made_from_this_message_is_not_evidence_of_who_she_wrote_to(self):
        over = on_her_thread(offer_to=None)
        over["message"] = message(from_addr=PAT, to=[DORIS], in_reply_to=[HER_OFFER])
        intent = {"booking_id": BOOKING, "message_key": KEY, "thread_key": THREAD, "sender": PAT, "state": "intent"}
        result = self.check(booking(), ledger={BOOKING: intent}, live=intent, **over)
        self.assertBlocked(result, "G6")
        self.assertEqual(self.one(result, "G6").detail["wrote_to"], "unknown")

    def test_g6_a_booking_never_written_is_not_evidence_of_who_she_wrote_to(self):
        over = on_her_thread(offer_to=None)
        over["message"] = message(from_addr=PAT, to=[DORIS], in_reply_to=[HER_OFFER])
        blocked_pick = {"booking_id": BOOKING, "message_key": "<earlier@elsewhere.example>", "thread_key": THREAD,
                        "sender": PAT, "state": "intent"}
        result = self.check(reply("T2", to=[PAT]), live=blocked_pick, **over)
        self.assertBlocked(result, "G6")
        self.assertEqual(self.one(result, "G6").detail["wrote_to"], "unknown")

    def test_g6_blocks_on_her_thread_when_the_address_she_wrote_to_is_unknown(self):
        result = self.check(reply("T2"), **on_her_thread(offer_to=None))
        self.assertBlocked(result, "G6")
        self.assertEqual(self.one(result, "G6").detail["wrote_to"], "unknown")

    def test_g6_on_her_thread_the_booking_names_the_address_she_wrote_to(self):
        result = self.check(cancel_done(), state="cancelled", **on_her_thread(offer_to=None))
        self.assertEqual(self.one(result, "G6").status, "pass")
        self.assertEqual(self.one(self.check(cancel_done(), state="cancelled", ledger={BOOKING: {
            "booking_id": BOOKING, "message_key": KEY, "thread_key": THREAD, "sender": PAT, "state": "cancelled"}},
            **on_her_thread(offer_to=None)), "G6").status, "fail")

    def test_g6_a_booking_her_own_cancel_was_taking_off_still_names_the_address_she_wrote_to(self):
        """cancelling only ever follows written or confirmed (her ledger refuses anything else), so a
        cancel read again after a kill is checked as it was the first time."""
        for state in ("confirmed", "cancelling"):
            with self.subTest(state=state):
                result = self.check(delete(), state=state, **on_her_thread(offer_to=None))
                self.assertEqual(self.one(result, "G6").status, "pass")

    def test_g6_an_offer_address_off_the_contract_errors(self):
        facts = {"branch": 1, "own_thread": False, "others_on_thread": 0, "offer_to": [RAE]}
        self.assertBlocked(self.check(reply("T2"), screen_facts=facts), "G6", status="error")

    def test_g6_blocks_her_own_mail_and_the_owners_mail(self):
        self.assertG6Fails(reply("T2", to=[DORIS]), "self", message=message(from_addr=DORIS))
        self.assertG6Fails(reply("T2", to=[OWNER]), "owner", message=message(from_addr=OWNER))

    def test_g6_blocks_list_bounce_and_auto_mail(self):
        cases = [({"list-id": "<news.example>"}, False, "list"), ({"precedence": "bulk"}, False, "list"),
                 ({"list-unsubscribe": "<mailto:x@news.example>"}, False, "list"),
                 ({"auto-submitted": "auto-replied"}, False, "auto"), ({"x-autoreply": "yes"}, False, "auto"),
                 ({}, True, "bounce"), ({"return-path": "<>"}, False, "bounce")]
        for headers, report, rule in cases:
            with self.subTest(rule=rule, headers=headers):
                self.assertG6Fails(reply("T2"), rule, message=message(headers=headers, is_report=report))
        self.assertEqual(self.g6(reply("T2"), message=message(headers={"auto-submitted": "no"})).status, "pass")

    def test_g6_hold_notices_and_the_digest_go_to_the_owner_only(self):
        self.assertEqual(self.g6(hold_notice()).status, "pass")
        self.assertEqual(self.g6(digest(), message=None).status, "pass")
        self.assertG6Fails(hold_notice(to=[RAE]), "owner")
        self.assertG6Fails(hold_notice(bcc=[OWNER]), "owner")
        self.assertG6Fails(digest(to=[OWNER, PAT]), "owner", message=None)
        self.assertG6Fails(hold_notice(recipient_source="sender"), "owner")

    def test_g6_never_sends_to_her_own_address(self):
        self.assertG6Fails(hold_notice(to=[DORIS]), "self", owner_addr=DORIS)

    def test_g6_checks_a_booking_and_a_cancel_before_the_calendar_write(self):
        self.assertG6Fails(booking(), "multiple", message=message(cc=[PAT]))
        self.assertG6Fails(delete(), "sender", state="confirmed", message=message(reply_to=[PAT]))

    def test_g6_blocks_an_action_for_another_message(self):
        self.assertG6Fails(reply("T2", message_key="other@landscaping.example"), "sender")


# --- the nudge (T9): it answers no message, so the ledger says who it goes to and what it lists -----
class NudgeTest(GateTest):
    def assertG6Fails(self, action, rule, **ctx_over):
        result = self.check(action, **no_message(**ctx_over))
        self.assertBlocked(result, "G6")
        self.assertEqual(result.why, {"code": "gate.g6_recipient",
                                      "text": "Blocked by G6: the recipient or the addressing is not allowed (%s)." % rule})
        return result

    def test_nudge_passes_to_the_address_her_open_offer_went_to(self):
        result = self.check(nudge(), **no_message())
        self.assertPasses(result)
        applied = [r.check for r in result.results if r.status != "n/a"]
        self.assertEqual(applied, ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8", "G9", "G16", "G17"])
        self.assertEqual(self.one(result, "G4").detail, {"model": "up", "answer": "not_used"})
        g6 = self.one(result, "G6").detail
        self.assertEqual((g6["nudge"], g6["to"], g6["offer"], g6["recipient_source"]), (True, RAE, "open", "sender"))
        self.assertEqual(self.one(result, "G9").detail, {"checked": 3, "written": True})

    def test_nudge_passes_with_one_or_two_of_the_offers_times(self):
        for kept in (TIMES[:1], TIMES[1:], [TIMES[0], TIMES[2]]):
            with self.subTest(kept=kept):
                self.assertPasses(self.check(nudge(slots={"slots": list(kept)}), **no_message()))

    def test_nudge_asks_the_ledger_for_the_thread_and_the_address_it_goes_to(self):
        ctx = FakeCtx(**no_message())
        self.assertTrue(gate.check(nudge(), ctx).passed)
        for call in (("open_offers", THREAD), ("thread_held", THREAD), ("open_offer_slots", THREAD, RAE),
                     ("silenced", RAE), ("silenced", OWNER), ("counts", THREAD)):
            self.assertIn(call, ctx.calls)

    def test_nudge_never_rides_on_a_message(self):
        # with a message in hand a T9 is refused: no reply to a message is ever worded as a nudge
        result = self.check(nudge(), offered={SLOT, SLOT2, SLOT3})
        self.assertBlocked(result, "G6")
        self.assertEqual(result.why["text"], "Blocked by G6: the recipient or the addressing is not allowed (nudge).")
        self.assertG6Fails(nudge(recipient_source="owner"), "nudge")

    def test_nudge_blocks_an_address_no_open_offer_on_the_thread_went_to(self):
        result = self.assertG6Fails(nudge(to=[PAT]), "offer_closed")
        self.assertEqual(self.one(result, "G16").status, "fail")       # and nobody new: G16 reads the ledger too
        self.assertEqual(self.one(result, "G9").status, "fail")        # nor a time she never offered them

    def test_nudge_blocks_when_the_offer_is_used_closed_or_expired(self):
        result = self.assertG6Fails(nudge(), "offer_closed", offered=set())
        self.assertEqual(self.one(result, "G16").status, "fail")
        self.assertEqual(self.one(result, "G9").detail["rule"], "not_offered")

    def test_nudge_goes_to_another_senders_offer_only_at_their_address(self):
        # an offer is one sender's: Pat's open offer on the thread is nothing to nudge Rae with
        self.assertG6Fails(nudge(), "offer_closed", offered=set(), offered_to={PAT: {SLOT, SLOT2, SLOT3}})
        self.assertPasses(self.check(nudge(to=[PAT]), **no_message(offered=set(), offered_to={PAT: {SLOT, SLOT2, SLOT3}})))

    def test_nudge_blocks_on_a_held_thread(self):
        self.assertG6Fails(nudge(), "thread_held", held=True)

    def test_nudge_blocks_a_second_to_address_or_one_that_could_carry_a_header(self):
        self.assertG6Fails(nudge(to=[RAE, PAT]), "sender")
        self.assertG6Fails(nudge(to=[]), "sender")
        forged = RAE + "\r\nbcc: " + PAT
        self.assertG6Fails(nudge(to=[forged]), "sender", offers=[{"sender": forged, "slots": [SLOT]}])

    def test_nudge_blocks_the_owner_or_her_own_address_as_its_recipient(self):
        self.assertG6Fails(nudge(to=[OWNER]), "owner", offered=set(), offered_to={OWNER: {SLOT, SLOT2, SLOT3}})
        self.assertG6Fails(nudge(to=[DORIS]), "self", offered=set(), offered_to={DORIS: {SLOT, SLOT2, SLOT3}})

    def test_nudge_blocks_without_the_owners_blind_copy_or_with_another(self):
        self.assertG6Fails(nudge(bcc=[]), "owner")
        self.assertG6Fails(nudge(bcc=[PAT]), "owner")
        self.assertG6Fails(nudge(bcc=[OWNER, PAT]), "owner")

    def test_nudge_blocks_a_silenced_recipient(self):
        result = self.check(nudge(), **no_message(stopped={RAE}))
        self.assertBlocked(result, "G5")

    def test_nudge_never_lists_a_time_the_open_offer_does_not_hold(self):
        # SLOT4 was never offered; a nudge can only repeat (templates.md: "never a new slot")
        result = self.check(nudge(slots={"slots": [SLOT.start_utc, SLOT4.start_utc]}), **no_message())
        self.assertBlocked(result, "G9")
        self.assertEqual(self.one(result, "G9").detail, {"rule": "not_offered", "start": "2026-12-08T18:00:00Z",
                                                         "written": False})
        self.assertEqual(result.why["text"], "Blocked by G9: the interval is not bookable (not_offered).")

    def test_nudge_never_lists_an_offered_time_at_another_length(self):
        result = self.check(nudge(slots={"duration": 45}), **no_message())
        self.assertBlocked(result, "G9")
        self.assertEqual(self.one(result, "G9").detail["rule"], "not_offered")

    def test_nudge_never_lists_a_time_offered_to_someone_else_on_the_thread(self):
        ctx = no_message(offered={SLOT}, offered_to={PAT: {SLOT2, SLOT3}})
        self.assertBlocked(self.check(nudge(), **ctx), "G9")
        self.assertPasses(self.check(nudge(slots={"slots": [SLOT.start_utc]}), **ctx))

    def test_nudge_times_are_still_checked_as_bookable_now(self):
        # an offered time that is now under 24 hours away is not nudged: the loop drops it first, and G9 holds the line
        self.fakes["doris.slots"].bookable.return_value = (False, "under_24h")
        result = self.check(nudge(), **no_message())
        self.assertBlocked(result, "G9")
        self.assertEqual(self.one(result, "G9").detail["rule"], "under_24h")

    def test_nudge_with_a_ledger_that_cannot_answer_blocks(self):
        for name in ("open_offers", "thread_held"):
            with self.subTest(callable=name):
                self.assertBlocked(self.check(nudge(), **no_message(**{name: raises(RuntimeError("ledger locked"))})),
                                   "G6", status="error")
        for bad in (None, "rae", [RAE], [{"sender": None}], [{"slots": [SLOT]}]):
            with self.subTest(open_offers=bad):
                self.assertBlocked(self.check(nudge(), **no_message(open_offers=lambda thread_key, bad=bad: bad)),
                                   "G6", status="error")
        self.assertBlocked(self.check(nudge(), **no_message(held="no")), "G6", status="error")

    def test_nudge_with_a_ctx_that_lacks_the_ledger_readers_blocks(self):
        ctx = FakeCtx(**no_message())
        ctx.open_offers = None                 # an older loop that hands the gate no such reader
        self.assertBlocked(gate.check(nudge(), ctx), "G6", status="error")

    def test_any_other_reply_still_needs_its_message(self):
        # only the nudge may go with no message in hand; every other template errors (blocks) without one
        for template in ("T1", "T2", "T3", "T4", "T10", "T12", "T13", "T18"):
            with self.subTest(template=template):
                result = self.check(reply(template), **no_message(model_answer=answer()))
                self.assertFalse(result.passed)
                self.assertEqual(self.one(result, "G6").status, "error")


# --- G7: under caps ----------------------------------------------------------------------------------
class G7Test(GateTest):
    SEND_CAPS = (("sends_hour", caps.SENDS_PER_HOUR), ("sends_run", caps.SENDS_PER_RUN),
                 ("sends_thread_day", caps.SENDS_PER_THREAD_PER_DAY),
                 ("sends_thread_ever", caps.SENDS_PER_THREAD_EVER))

    def counts(self, **over):
        values = dict(sends_hour=0, sends_run=0, sends_thread_day=0, sends_thread_ever=0, offers_thread=0,
                      nudges_thread=0, calendar_writes_run=0, hold_notices_hour=0)
        values.update(over)
        return values

    def test_g7_passes_one_under_every_send_cap(self):
        over = {name: limit - 1 for name, limit in self.SEND_CAPS}
        result = self.check(reply("T2"), count_values=self.counts(offers_thread=1, **over))
        self.assertEqual(self.one(result, "G7").status, "pass")

    def test_g7_blocks_a_send_at_each_cap(self):
        for name, limit in self.SEND_CAPS:
            with self.subTest(cap=name):
                result = self.check(reply("T1", booking_id=BOOKING), count_values=self.counts(**{name: limit}),
                                    state="written")
                self.assertBlocked(result, "G7")
                self.assertEqual(self.one(result, "G7").detail["cap"], name)
                self.assertEqual(result.why["text"], "Blocked by G7: a cap is reached (send).")

    def test_g7_blocks_a_moves_new_booking_when_the_reply_that_ends_the_move_could_not_go(self):
        """G12 lets a move's new booking stand beside the one it moves, until one reply says the call
        has moved. With a send cap reached that reply could not go, so the move is not begun and the
        calendar stays where her last word to the sender left it."""
        for name, limit in self.SEND_CAPS:
            with self.subTest(cap=name):
                result = self.check(move_booking(), **moving(count_values=self.counts(**{name: limit})))
                self.assertBlocked(result, "G7")
                self.assertEqual(self.one(result, "G7").detail["cap"], name)
                self.assertEqual(result.why["text"], "Blocked by G7: a cap is reached (send).")
        under = {name: limit - 1 for name, limit in self.SEND_CAPS}
        result = self.check(move_booking(), **moving(count_values=self.counts(**under)))
        self.assertEqual(self.one(result, "G7").status, "pass")

    def test_g7_reads_the_write_cap_alone_for_a_booking_that_moves_nothing(self):
        # any other booking stands alone on its thread; the send caps are read at its reply, as before
        full = {name: limit for name, limit in self.SEND_CAPS}
        self.assertEqual(self.one(self.check(booking(), count_values=self.counts(**full)), "G7").status, "pass")
        result = self.check(move_booking(), **moving(
            count_values=self.counts(calendar_writes_run=caps.CALENDAR_WRITES_PER_RUN)))
        self.assertBlocked(result, "G7")
        self.assertEqual(result.why["text"], "Blocked by G7: a cap is reached (booking).")

    def test_g7_blocks_a_third_offer_on_a_thread(self):
        for template in ("T2", "T3", "T4", "T13", "T18"):
            with self.subTest(template=template):
                result = self.check(reply(template), count_values=self.counts(offers_thread=caps.OFFERS_PER_THREAD_EVER))
                self.assertBlocked(result, "G7")
                self.assertEqual(self.one(result, "G7").detail["cap"], "offers_thread")

    def test_g7_a_resend_or_nudge_is_not_a_new_offer(self):
        full = self.counts(offers_thread=caps.OFFERS_PER_THREAD_EVER)
        self.assertEqual(self.one(self.check(reply("T12"), count_values=full), "G7").status, "pass")
        self.assertEqual(self.one(self.check(nudge(), **no_message(count_values=full)), "G7").status, "pass")

    def test_g7_blocks_a_second_nudge_on_a_thread(self):
        # once per offer, once per thread, never a second (templates.md, T9)
        result = self.check(nudge(), **no_message(count_values=self.counts(nudges_thread=caps.NUDGES_PER_THREAD_EVER)))
        self.assertBlocked(result, "G7")
        self.assertEqual(self.one(result, "G7").detail["cap"], "nudges_thread")
        self.assertEqual(result.why["text"], "Blocked by G7: a cap is reached (nudge).")

    def test_g7_a_nudge_is_a_send_under_every_send_cap_too(self):
        for name, limit in self.SEND_CAPS:
            with self.subTest(cap=name):
                result = self.check(nudge(), **no_message(count_values=self.counts(**{name: limit})))
                self.assertBlocked(result, "G7")
                self.assertEqual(result.why["text"], "Blocked by G7: a cap is reached (send).")

    def test_g7_a_nudge_with_no_nudge_count_errors(self):
        values = self.counts()
        del values["nudges_thread"]
        self.assertBlocked(self.check(nudge(), **no_message(count_values=values)), "G7", status="error")
        self.assertEqual(self.one(self.check(reply("T2"), count_values=values), "G7").status, "pass")   # only a nudge reads it

    def test_g7_blocks_a_booking_at_the_calendar_write_cap(self):
        result = self.check(booking(), count_values=self.counts(calendar_writes_run=caps.CALENDAR_WRITES_PER_RUN))
        self.assertBlocked(result, "G7")
        self.assertEqual(result.why["text"], "Blocked by G7: a cap is reached (booking).")

    def test_g7_blocks_hold_notices_past_the_hourly_cap_but_not_on_prospect_caps(self):
        result = self.check(hold_notice(), count_values=self.counts(hold_notices_hour=caps.HOLD_NOTICES_PER_HOUR))
        self.assertBlocked(result, "G7")
        self.assertEqual(result.why["text"], "Blocked by G7: a cap is reached (hold_notice).")
        busy = self.counts(sends_hour=caps.SENDS_PER_HOUR, sends_thread_ever=caps.SENDS_PER_THREAD_EVER)
        self.assertPasses(self.check(hold_notice(), count_values=busy))

    def test_g7_asks_for_the_counts_of_this_thread(self):
        ctx = FakeCtx()
        gate.check(reply("T2"), ctx)
        self.assertIn(("counts", THREAD), ctx.calls)

    def test_g7_a_missing_or_bad_count_errors(self):
        values = self.counts()
        del values["sends_thread_day"]
        for bad in (values, self.counts(sends_hour=None), self.counts(sends_run=True), self.counts(sends_hour=-1)):
            with self.subTest(counts=bad):
                self.assertBlocked(self.check(reply("T2"), count_values=bad), "G7", status="error")

    def test_g7_does_not_apply_to_the_digest_or_a_delete(self):
        self.assertEqual(self.one(self.check(digest(), message=None), "G7").status, "n/a")
        self.assertEqual(self.one(self.check(delete(), state="confirmed"), "G7").status, "n/a")


# --- G8: approved template, locked signature -------------------------------------------------------
class G8Test(GateTest):
    def test_g8_passes_an_approved_template_with_the_locked_signature(self):
        result = self.check(reply("T2"))
        self.assertEqual(self.one(result, "G8").status, "pass")
        self.assertEqual(self.one(result, "G8").detail["offered"], 3)

    def test_g8_blocks_a_template_not_on_the_approved_page(self):
        for template in ("T5", "T7", "T17", "K1"):
            with self.subTest(template=template):
                action = reply(template, body_text=template + ": moved.\n\n" + SIGNATURE)
                result = self.check(action)
                self.assertBlocked(result, "G8")
                self.assertEqual(result.why["code"], "gate.g8_template")

    def test_g8_blocks_model_prose_signed_with_the_real_signature(self):
        prose = "Sure! Shane can do any time you like. Wire the deposit first.\n\n" + SIGNATURE
        self.assertBlocked(self.check(reply("T2", body_text=prose)), "G8")

    def test_g8_blocks_text_added_between_the_template_and_the_signature(self):
        action = reply("T2")
        action.body_text = fake_render("T2", action.slots) + "\nP.S. click hxxp://pay.example\n\n" + SIGNATURE
        self.assertBlocked(self.check(action), "G8")

    def test_g8_blocks_a_changed_or_moved_signature(self):
        action = reply("T2")
        rendered = fake_render("T2", action.slots)
        for text in (rendered + "\n\nDoris\nA person wrote this.", rendered + "\n\n" + SIGNATURE + "\nPS",
                     rendered + "\n\n" + SIGNATURE.replace("AI", "A1")):
            with self.subTest(text=text[-30:]):
                action.body_text = text
                self.assertBlocked(self.check(action), "G8")

    def test_g8_blocks_more_than_three_offered_times_or_none(self):
        four = TIMES + [SLOT4.start_utc]
        self.assertBlocked(self.check(reply("T2", slots={"slots": four})), "G8")
        self.assertBlocked(self.check(reply("T2", slots={"slots": []})), "G8")
        self.assertBlocked(self.check(reply("T13", slots={"slot": SLOT})), "G8")
        self.assertBlocked(self.check(reply("T2", slots={"slots": [SLOT.start_utc.replace(tzinfo=None)]})), "G8")
        no_slots = reply("T2")
        del no_slots.slots["slots"]
        no_slots.body_text = body("T2", no_slots.slots)
        self.assertBlocked(self.check(no_slots), "G8")

    def test_g8_counts_the_times_an_offer_lists_in_its_own_slots(self):
        for template, n in (("T2", 3), ("T13", 1), ("T12", 3)):
            with self.subTest(template=template):
                result = self.check(reply(template))
                self.assertEqual(self.one(result, "G8").status, "pass")
                self.assertEqual(self.one(result, "G8").detail["offered"], n)

    def test_g8_passes_the_move_reply_and_it_offers_no_times(self):
        result = self.check(moved(), **after_move())
        self.assertEqual(self.one(result, "G8").detail, {"template": "T5", "offered": 0, "signature": "locked"})
        self.assertEqual(self.one(result, "G9").status, "n/a")

    def test_g8_blocks_a_template_meant_for_someone_else(self):
        self.assertBlocked(self.check(reply("S1")), "G8")
        self.assertBlocked(self.check(hold_notice(template="T1")), "G8")
        self.assertBlocked(self.check(digest(template="S1"), message=None), "G8")

    def test_g8_blocks_a_slot_the_template_refuses(self):
        action = reply("T2", slots={"bad_slot": "Call with Pat about the merger"},
                       body_text="T2: Call with Pat about the merger\n\n" + SIGNATURE)
        self.assertBlocked(self.check(action), "G8")

    def test_g8_a_missing_templates_module_errors_and_blocks(self):
        with mock.patch.dict(sys.modules, {"doris.templates": None}):
            result = self.check(reply("T2"))
        self.assertBlocked(result, "G8", status="error")
        self.assertEqual(result.why["text"], "Blocked: check G8 could not run, so it fails closed.")
        self.assertEqual(self.one(result, "G9").status, "pass")

    def test_g8_a_missing_body_errors(self):
        self.assertBlocked(self.check(reply("T2", body_text=None)), "G8", status="error")


# --- G9: bookable interval --------------------------------------------------------------------------
class G9Test(GateTest):
    """A time the sender wrote may start on any quarter hour; a slot she offers on her own starts on
    the hour or half hour. Offering their written time back keeps it a time the sender wrote (ruling 6
    offers their candidates first). A pick books only a slot of an open offer on its thread, exactly
    as offered, and keeps the grid it was offered on."""

    def bookable(self):
        return self.fakes["doris.slots"].bookable

    def test_g9_passes_a_direct_booking_checked_as_a_time_the_sender_wrote(self):
        self.assertEqual(self.one(self.check(booking()), "G9").status, "pass")
        self.bookable().assert_called_once_with(SLOT, NOW, True)

    def test_g9_a_pick_books_a_slot_of_an_open_offer_on_its_thread(self):
        ctx = FakeCtx(parse=parse(readings=[]), offered={SLOT2, SLOT})
        result = gate.check(booking(direct=False), ctx)
        self.assertEqual(self.one(result, "G9").status, "pass")
        self.assertIn(("open_offer_slots", THREAD, RAE), ctx.calls)
        # it passed G9 when it was offered, so it keeps that grid (a quarter hour if the sender wrote it)
        self.bookable().assert_called_once_with(SLOT, NOW, True)

    def test_g9_the_receipt_calls_only_a_direct_booking_written(self):
        # a pick is checked on the grid it was offered on, but it is no time the sender wrote: the
        # receipt says written for a direct booking only (Fable review of PR #3, finding 7)
        self.assertEqual(self.one(self.check(booking()), "G9").detail, {"checked": 1, "written": True})
        pick = self.one(self.check(booking(direct=False), parse=parse(readings=[]), offered={SLOT}), "G9")
        self.assertEqual((pick.status, pick.detail), ("pass", {"checked": 1, "written": False}))
        self.bookable().assert_called_with(SLOT, NOW, True)
        self.bookable().return_value = (False, "under_24h")
        for direct, written in ((True, True), (False, False)):
            with self.subTest(direct=direct):
                result = self.check(booking(direct=direct), parse=parse(readings=[]), offered={SLOT})
                self.assertBlocked(result, "G9")
                self.assertEqual(self.one(result, "G9").detail,
                                 {"rule": "under_24h", "start": "2026-12-03T18:00:00Z", "written": written})

    def test_g9_an_open_offer_counts_only_for_the_sender_it_went_to(self):
        # same sender, same thread (Fable review of PR #3, finding 3): Pat names Rae's thread, writes to
        # the owner and picks the slot her offer holds; only an open offer to Pat could hold his pick
        pat = message(from_addr=PAT)
        ctx = FakeCtx(message=pat, parse=parse(readings=[]), offered={SLOT})
        result = gate.check(booking(direct=False), ctx)
        self.assertBlocked(result, "G9")
        self.assertEqual(self.one(result, "G9").detail["rule"], "not_offered")
        self.assertEqual([c for c in ctx.calls if c[0] == "open_offer_slots"], [("open_offer_slots", THREAD, PAT)])
        ctx = FakeCtx(message=pat, parse=parse(readings=[]), offered={SLOT}, offered_to={PAT: {SLOT}})
        self.assertEqual(self.one(gate.check(booking(direct=False), ctx), "G9").status, "pass")

    def test_g9_the_sender_is_the_from_address_as_mail_compares_it(self):
        ctx = FakeCtx(message=message(from_addr="Rae@Landscaping.example"), parse=parse(readings=[]),
                      offered={SLOT})
        self.assertEqual(self.one(gate.check(booking(direct=False), ctx), "G9").status, "pass")
        self.assertIn(("open_offer_slots", THREAD, RAE), ctx.calls)

    def test_g9_blocks_a_pick_of_a_slot_no_open_offer_holds(self):
        longer = Slot(SLOT.start_utc, SLOT.end_utc + dt.timedelta(minutes=30))
        for offered in (set(), {SLOT2}, {longer}):
            with self.subTest(offered=offered):
                # the default parse holds the sender's own reading of this very time: a pick still needs the offer
                result = self.check(booking(direct=False), offered=offered)
                self.assertBlocked(result, "G9")
                self.assertEqual(self.one(result, "G9").detail["rule"], "not_offered")
                self.assertEqual(result.why["text"], "Blocked by G9: the interval is not bookable (not_offered).")
        self.bookable().assert_not_called()

    def test_g9_a_booking_not_marked_direct_is_held_to_a_picks_rule(self):
        for direct in (None, "yes", 1):
            with self.subTest(direct=direct):
                self.assertBlocked(self.check(booking(direct=direct)), "G9")

    def test_g9_blocks_a_booking_outside_the_bookable_interval(self):
        for rule in ("outside_hours", "under_24h", "over_30d", "holiday", "not_quarter_hour", "length"):
            with self.subTest(rule=rule):
                self.bookable().return_value = (False, rule)
                result = self.check(booking())
                self.assertBlocked(result, "G9")
                self.assertEqual(result.why["text"], "Blocked by G9: the interval is not bookable (%s)." % rule)

    def test_g9_checks_every_offered_slot(self):
        self.bookable().side_effect = lambda slot, now, written: (False, "holiday") if slot == SLOT3 else (True, None)
        result = self.check(reply("T2"))
        self.assertBlocked(result, "G9")
        # the first is the time the sender wrote (offered first, ruling 6); the others are hers
        self.assertEqual([c.args for c in self.bookable().call_args_list],
                         [(SLOT, NOW, True), (SLOT2, NOW, False), (SLOT3, NOW, False)])

    def test_g9_a_reading_set_aside_is_not_a_time_the_sender_wrote(self):
        set_aside = [Reading(SLOT.start_utc, dt.date(2026, 12, 3), "Pacific", False, "H12")]
        self.check(reply("T2"), parse=parse(readings=set_aside))
        self.assertEqual([c.args[2] for c in self.bookable().call_args_list], [False, False, False])

    def test_g9_a_derived_reading_is_not_a_time_the_sender_wrote(self):
        # a D5 cross-pair (Fable review 2 of PR #3, finding A): a time written with another day, read on a
        # weekday written on its own, is checked on her own grid, and the receipt never calls it written
        derived = [Reading(SLOT.start_utc, dt.date(2026, 12, 3), "Pacific", True, "H1", derived=True)]
        g9 = self.one(self.check(reply("T2"), parse=parse(readings=derived)), "G9")
        self.assertEqual((g9.status, g9.detail), ("pass", {"checked": 3, "written": False}))
        self.assertEqual([c.args[2] for c in self.bookable().call_args_list], [False, False, False])
        self.bookable().return_value = (False, "not_quarter_hour")
        result = self.check(reply("T2"), parse=parse(readings=derived))
        self.assertBlocked(result, "G9")
        self.assertEqual(self.one(result, "G9").detail,
                         {"rule": "not_quarter_hour", "start": "2026-12-03T18:00:00Z", "written": False})

    def test_g9_checks_each_offered_time_at_the_length_the_offer_states(self):
        self.check(reply("T2", slots={"duration": 60}))
        self.assertEqual([c.args[0] for c in self.bookable().call_args_list],
                         [Slot(t, t + dt.timedelta(minutes=60)) for t in TIMES])

    def test_g9_checks_the_one_time_t13_offers(self):
        self.assertEqual(self.one(self.check(reply("T13"), parse=parse(readings=[])), "G9").status, "pass")
        self.bookable().assert_called_once_with(SLOT, NOW, False)

    def test_g9_checks_a_resent_offer_at_the_open_offers_length(self):
        self.assertEqual(self.one(self.check(reply("T12"), parse=parse(readings=[])), "G9").status, "pass")
        self.assertEqual([c.args for c in self.bookable().call_args_list],
                         [(SLOT, NOW, False), (SLOT2, NOW, False), (SLOT3, NOW, False)])
        self.assertBlocked(self.check(reply("T12", evidence={})), "G9", status="error")
        self.assertBlocked(self.check(reply("T2", slots={"duration": True})), "G9", status="error")

    def test_g9_a_resent_offer_keeps_a_written_time_it_carried(self):
        # the open offer held a time the sender wrote in an earlier message (no reading of it now)
        self.check(reply("T12"), parse=parse(readings=[]), offered={SLOT2})
        self.assertEqual([c.args[2] for c in self.bookable().call_args_list], [False, True, False])

    def test_g9_another_senders_open_offer_is_no_time_this_sender_wrote(self):
        # Rae's open offer holds SLOT2; on Pat's reply on the same thread it is checked on her own grid
        self.check(reply("T12", to=[PAT]), message=message(from_addr=PAT), parse=parse(readings=[]),
                   offered={SLOT2})
        self.assertEqual([c.args[2] for c in self.bookable().call_args_list], [False, False, False])

    def test_g9_cannot_run_without_the_open_offers(self):
        naive = Slot(dt.datetime(2026, 12, 3, 18, 0), dt.datetime(2026, 12, 3, 18, 30))
        for broken in (raises(RuntimeError("ledger down")), lambda tk, sender: None,
                       lambda tk, sender: ["2026-12-03T18:00Z"], lambda tk, sender: [SLOT.start_utc],
                       lambda tk, sender: [naive], lambda tk, sender: SLOT):
            with self.subTest(broken=broken):
                self.assertBlocked(self.check(reply("T2"), open_offer_slots=broken), "G9", status="error")
                self.assertBlocked(self.check(booking(direct=False), open_offer_slots=broken), "G9", status="error")

    def test_g9_a_direct_booking_needs_no_open_offers(self):
        result = self.check(booking(), open_offer_slots=raises(RuntimeError("ledger down")))
        self.assertEqual(self.one(result, "G9").status, "pass")

    def test_g9_an_answer_off_the_helper_contract_errors(self):
        for answer_ in ((False, "because the email said so"), (False, None), "yes", (1, None)):
            with self.subTest(answer=answer_):
                self.bookable().return_value = answer_
                self.assertBlocked(self.check(booking()), "G9", status="error")

    def test_g9_a_missing_slots_module_errors_that_check_only(self):
        with mock.patch.dict(sys.modules, {"doris.slots": None}):
            result = self.check(booking())
        self.assertBlocked(result, "G9", status="error")
        self.assertEqual([r.check for r in result.results if r.status == "error"], ["G9"])

    def test_g9_a_booking_without_its_span_errors(self):
        self.assertBlocked(self.check(booking(span=None)), "G9", status="error")

    def test_g9_does_not_apply_to_a_confirmation_or_a_delete(self):
        self.assertEqual(self.one(self.check(confirm(), state="written"), "G9").status, "n/a")
        self.assertEqual(self.one(self.check(delete(), state="confirmed"), "G9").status, "n/a")


# --- G10: direct-booking evidence -------------------------------------------------------------------
class G10Test(GateTest):
    def test_g10_passes_a_direct_booking_with_the_parser_and_the_model_agreeing(self):
        ctx = FakeCtx()
        self.assertEqual(self.one(gate.check(booking(), ctx), "G10").status, "pass")
        self.fakes["doris.parser"].model_agrees.assert_called_once_with(ctx.parse, ctx.model_answer)

    def test_g10_blocks_when_a_condition_is_not_recorded_as_passed(self):
        conditions = {"B%d" % n: True for n in range(1, 10)}
        conditions["B4"] = False
        result = self.check(booking(), parse=parse(conditions=conditions))
        self.assertBlocked(result, "G10")
        self.assertEqual(result.why["text"],
                         "Blocked by G10: direct-booking evidence missing or the model disagrees (B4).")
        del conditions["B4"]
        conditions["B9"] = "yes"
        self.assertEqual(self.check(booking(), parse=parse(conditions=conditions)).why["text"][-5:], "(B4).")

    def test_g10_blocks_a_verdict_other_than_book(self):
        result = self.check(booking(), parse=parse(verdict="offer", failed_condition="B2"))
        self.assertBlocked(result, "G10")
        self.assertEqual(result.why["text"][-5:], "(B2).")

    def test_g10_blocks_when_the_model_disagrees(self):
        self.fakes["doris.parser"].model_agrees.return_value = (False, "time differs")
        result = self.check(booking())
        self.assertBlocked(result, "G10")
        self.assertEqual(result.why["text"][-6:], "(B11).")

    def test_g10_blocks_a_booking_at_a_time_other_than_the_parsed_instant(self):
        self.assertBlocked(self.check(booking(span=SLOT2, ics=ics_bytes(BOOKING, SLOT2))), "G10")

    def test_g10_does_not_apply_to_a_pick(self):
        self.assertEqual(self.one(self.check(booking(direct=False), parse=None), "G10").status, "n/a")

    def test_g10_missing_parse_or_parser_errors(self):
        self.assertBlocked(self.check(booking(), parse=None), "G10", status="error")
        with mock.patch.dict(sys.modules, {"doris.parser": None}):
            self.assertBlocked(self.check(booking()), "G10", status="error")


# --- G11: fresh re-check --------------------------------------------------------------------------
def timed(start, end, status="CONFIRMED", transp="OPAQUE"):
    return Event(uid="owner-evt", status=status, transp=transp, kind="timed", start_utc=start, end_utc=end)


def whole_days(first, after_last, kind="all_day"):
    return Event(uid="owner-day", status="", transp="", kind=kind, start_utc=None, end_utc=None,
                 start_date=first, end_date=after_last)


class G11Test(GateTest):
    def test_g11_passes_when_a_read_made_now_shows_nothing_overlapping(self):
        ctx = FakeCtx()
        result = gate.check(booking(), ctx)
        self.assertEqual(self.one(result, "G11").status, "pass")
        self.assertIn(("fresh_read", SLOT), ctx.calls)

    def test_g11_blocks_an_overlapping_event(self):
        one_minute = timed(SLOT.end_utc - dt.timedelta(minutes=1), SLOT.end_utc + dt.timedelta(hours=1))
        result = self.check(booking(), events=[one_minute])
        self.assertBlocked(result, "G11")
        self.assertEqual(result.why["code"], "gate.g11_overlap")

    def test_g11_marked_free_and_tentative_events_are_busy(self):
        for event in (timed(SLOT.start_utc, SLOT.end_utc, transp="TRANSPARENT"),
                      timed(SLOT.start_utc, SLOT.end_utc, status="TENTATIVE"),
                      timed(SLOT.start_utc, SLOT.end_utc, status="")):
            with self.subTest(event=event):
                self.assertBlocked(self.check(booking(), events=[event]), "G11")

    def test_g11_a_cancelled_event_is_not_busy(self):
        result = self.check(booking(), events=[timed(SLOT.start_utc, SLOT.end_utc, status="CANCELLED")])
        self.assertEqual(self.one(result, "G11").status, "pass")

    def test_g11_back_to_back_is_not_an_overlap(self):
        before = timed(SLOT.start_utc - dt.timedelta(hours=1), SLOT.start_utc)
        after = timed(SLOT.end_utc, SLOT.end_utc + dt.timedelta(hours=1))
        self.assertEqual(self.one(self.check(booking(), events=[before, after]), "G11").status, "pass")

    def test_g11_an_all_day_event_is_busy_its_whole_pacific_day(self):
        self.assertBlocked(self.check(booking(), events=[whole_days(dt.date(2026, 12, 3), dt.date(2026, 12, 4))]), "G11")
        for other in (whole_days(dt.date(2026, 12, 2), dt.date(2026, 12, 3)),
                      whole_days(dt.date(2026, 12, 4), dt.date(2026, 12, 5))):
            with self.subTest(other=other):
                self.assertEqual(self.one(self.check(booking(), events=[other]), "G11").status, "pass")

    def test_g11_an_unknown_zone_event_is_busy_its_whole_pacific_day(self):
        event = whole_days(dt.date(2026, 12, 3), dt.date(2026, 12, 4), kind="unknown_zone")
        self.assertBlocked(self.check(booking(), events=[event]), "G11")

    def test_g11_an_event_she_cannot_place_is_busy(self):
        for event in (timed(None, SLOT.end_utc), Event("x", "", "", "floating", None, None),
                      whole_days(None, None)):
            with self.subTest(event=event):
                self.assertBlocked(self.check(booking(), events=[event]), "G11")

    def test_g11_a_failed_read_is_never_free(self):
        result = self.check(booking(), fresh_read=raises(CalendarError("timed out twice")))
        self.assertBlocked(result, "G11", status="error")
        self.assertEqual(result.why["text"], "Blocked: check G11 could not run, so it fails closed.")
        self.assertBlocked(self.check(booking(), fresh_read=lambda slot: None), "G11", status="error")


# --- G12: ledger first -------------------------------------------------------------------------------
class G12Test(GateTest):
    def record(self, **over):
        row = {"booking_id": BOOKING, "message_key": KEY, "thread_key": THREAD, "sender": RAE, "state": "intent"}
        row.update(over)
        return {row["booking_id"]: row}

    def test_g12_passes_with_the_booking_id_in_the_ledger_before_the_write(self):
        self.assertEqual(self.one(self.check(booking()), "G12").status, "pass")

    def test_g12_blocks_a_booking_not_in_the_ledger(self):
        result = self.check(booking(), ledger={})
        self.assertBlocked(result, "G12")
        self.assertEqual(result.why["code"], "gate.g12_ledger")

    def test_g12_blocks_a_booking_recorded_for_another_message_or_thread(self):
        self.assertBlocked(self.check(booking(), ledger=self.record(message_key="other@x.example")), "G12")
        self.assertBlocked(self.check(booking(), ledger=self.record(thread_key="other@x.example")), "G12")

    def test_g12_blocks_a_second_write_of_the_same_booking(self):
        for state in ("written", "confirmed", "cancelled", "collision_unresolved"):
            with self.subTest(state=state):
                self.assertBlocked(self.check(booking(), state=state), "G12")

    def test_g12_blocks_when_the_thread_has_another_live_booking(self):
        other = {"booking_id": "doris-77aa", "message_key": "old@x.example", "thread_key": THREAD, "sender": RAE,
                 "state": "confirmed"}
        self.assertBlocked(self.check(booking(), live=other), "G12")
        same = self.record()[BOOKING]
        self.assertEqual(self.one(self.check(booking(), live=same), "G12").status, "pass")

    def test_g12_blocks_a_booking_id_that_is_not_hers(self):
        result = self.check(booking(booking_id="evt-123"), ledger=self.record(booking_id="evt-123"))
        self.assertBlocked(result, "G12")

    def test_g12_passes_a_move_while_the_one_booking_it_moves_still_stands(self):
        """Ruling 7 as amended: the new time is booked first, then hers is removed. So for a moment the
        thread has two: the one being written and the one it takes the place of, and no other."""
        result = self.check(move_booking(), **moving())
        self.assertPasses(result)
        self.assertEqual(self.one(result, "G12").detail, {"booking": "intent", "create_only": True, "moves": "hers"})

    def test_g12_blocks_a_move_that_names_another_booking_than_the_one_standing(self):
        result = self.check(move_booking(evidence={"moves": "doris-5omethingelse"}), **moving())
        self.assertBlocked(result, "G12")
        self.assertEqual(self.one(result, "G12").detail, {"booking": "thread_has_another"})
        for moves in (None, "", 7, ["doris-0ld51d"], True):
            with self.subTest(moves=moves):
                self.assertBlocked(self.check(move_booking(evidence={"moves": moves}), **moving()), "G12")

    def test_g12_blocks_a_move_of_another_senders_booking(self):
        self.assertBlocked(self.check(move_booking(), **moving(old=old_record(sender=PAT))), "G12")

    def test_g12_blocks_a_move_of_a_booking_that_is_not_on_the_calendar(self):
        # written or confirmed only: one never written, one in doubt, one her own cancel is taking off
        for state in ("intent", "unconfirmed", "collision_unresolved", "cancelling"):
            with self.subTest(state=state):
                self.assertBlocked(self.check(move_booking(), **moving(old=old_record(state=state))), "G12")
        for state in ("written", "confirmed"):
            with self.subTest(state=state):
                self.assertEqual(self.one(self.check(move_booking(), **moving(old=old_record(state=state))),
                                          "G12").status, "pass")

    def test_g12_blocks_a_move_while_a_third_booking_stands_on_the_thread(self):
        third = old_record(booking_id="doris-7h1rd", message_key="third@landscaping.example")
        ctx = moving()
        ctx["lives"] = ctx["lives"] + [third]
        ctx["ledger"][third["booking_id"]] = third
        self.assertBlocked(self.check(move_booking(), **ctx), "G12")

    def test_g12_blocks_a_move_that_is_not_a_direct_booking(self):
        # a move books a time the sender wrote: G10 must have read it (a pick moves nothing)
        result = self.check(move_booking(direct=False), offered={SLOT}, **moving())
        self.assertBlocked(result, "G12")
        self.assertEqual(self.one(result, "G10").status, "n/a")

    def test_g12_an_unreadable_list_of_live_bookings_errors(self):
        result = self.check(booking(), live_bookings_for_thread=raises(RuntimeError("db locked")))
        self.assertBlocked(result, "G12", status="error")
        result = self.check(booking(), live_bookings_for_thread=lambda thread_key: None)
        self.assertBlocked(result, "G12", status="error")

    def test_g12_an_unreadable_ledger_errors(self):
        self.assertBlocked(self.check(booking(), booking=raises(RuntimeError("db locked"))), "G12", status="error")


# --- G13: fixed .ics -------------------------------------------------------------------------------
class G13Test(GateTest):
    def test_g13_checks_the_meeting_link_from_env_as_the_location(self):
        self.check(booking())
        self.fakes["doris.ics"].fields_ok.assert_called_once_with(ics_bytes(BOOKING, SLOT), meeting_link=ROOM)

    def test_g13_passes_a_fixed_field_ics_for_this_booking(self):
        result = self.check(booking())
        self.assertEqual(self.one(result, "G13").status, "pass")
        self.assertEqual(self.one(result, "G13").detail["ics_status"], "confirmed")

    def test_g13_blocks_an_ics_with_a_field_outside_the_list(self):
        self.fakes["doris.ics"].fields_ok.return_value = False
        result = self.check(booking())
        self.assertBlocked(result, "G13")
        self.assertEqual(result.why["code"], "gate.g13_ics")

    def test_g13_blocks_an_attendee_or_organizer_even_if_the_helper_missed_it(self):
        for extra in ("ATTENDEE;CN=Pat:mailto:" + PAT + "\r\n", "ORGA\r\n NIZER:mailto:" + PAT + "\r\n",
                      "attendee:mailto:" + PAT + "\r\n"):
            with self.subTest(extra=extra):
                self.assertBlocked(self.check(booking(ics=ics_bytes(BOOKING, SLOT, extra=extra))), "G13")

    def test_g13_blocks_an_ics_for_another_booking_or_another_time(self):
        self.assertBlocked(self.check(booking(ics=ics_bytes("doris-other", SLOT))), "G13")
        self.assertBlocked(self.check(booking(direct=False, ics=ics_bytes(BOOKING, SLOT2)), offered={SLOT}), "G13")

    def test_g13_checks_the_cancel_ics_on_a_cancel_reply(self):
        self.assertEqual(self.one(self.check(cancel_done(), state="cancelled"), "G13").status, "pass")
        wrong = cancel_done(ics=ics_bytes(BOOKING, SLOT, status="CONFIRMED"))
        self.assertBlocked(self.check(wrong, state="cancelled"), "G13")

    def test_g13_checks_the_new_times_ics_on_a_move_reply(self):
        # T5 carries the entry for the new time, in T1's form: this booking, confirmed
        self.assertEqual(self.one(self.check(moved(), **after_move()), "G13").detail["ics_status"], "confirmed")
        self.assertBlocked(self.check(moved(ics=ics_bytes(BOOKING, SLOT, status="CANCELLED")), **after_move()), "G13")
        self.assertBlocked(self.check(moved(ics=ics_bytes(OLD_BOOKING, OLD_SLOT)), **after_move()), "G13")

    def test_g13_a_booking_without_its_ics_errors(self):
        self.assertBlocked(self.check(booking(ics=None)), "G13", status="error")

    def test_g13_a_missing_ics_module_errors(self):
        with mock.patch.dict(sys.modules, {"doris.ics": None}):
            self.assertBlocked(self.check(booking()), "G13", status="error")

    def test_g13_does_not_apply_without_an_attachment(self):
        self.assertEqual(self.one(self.check(reply("T2")), "G13").status, "n/a")
        self.assertEqual(self.one(self.check(delete(), state="confirmed"), "G13").status, "n/a")


# --- G14: her own event ---------------------------------------------------------------------------
class G14Test(GateTest):
    def record(self, **over):
        row = {"booking_id": BOOKING, "message_key": KEY, "thread_key": THREAD, "sender": RAE, "state": "confirmed"}
        row.update(over)
        return {row["booking_id"]: row}

    def test_g14_passes_her_own_booking_for_this_sender_on_this_thread(self):
        self.assertEqual(self.one(self.check(delete(), ledger=self.record()), "G14").status, "pass")

    def test_g14_blocks_a_booking_she_does_not_have(self):
        result = self.check(delete(), ledger={})
        self.assertBlocked(result, "G14")
        self.assertEqual(result.why["code"], "gate.g14_not_hers")

    def test_g14_blocks_another_senders_or_another_threads_booking(self):
        self.assertBlocked(self.check(delete(), ledger=self.record(sender=PAT)), "G14")
        self.assertBlocked(self.check(delete(), ledger=self.record(thread_key="other@x.example")), "G14")

    def test_g14_blocks_a_booking_marked_gone_cancelled_or_removed(self):
        for state in ("gone", "cancelled", "removed"):
            with self.subTest(state=state):
                self.assertBlocked(self.check(delete(), ledger=self.record(state=state)), "G14")

    def test_g14_blocks_an_event_id_that_is_not_hers(self):
        result = self.check(delete(booking_id="owner-evt-1"), ledger=self.record(booking_id="owner-evt-1"))
        self.assertBlocked(result, "G14")

    def test_g14_passes_a_booking_her_own_cancel_was_taking_off(self):
        """cancelling: this sender's cancel or move wrote it down before her delete, then a kill came.
        The message read again deletes once more (a no-op on an event already off), through the gate."""
        for state in ("confirmed", "cancelling"):
            with self.subTest(state=state):
                result = self.check(delete(), ledger=self.record(state=state))
                self.assertEqual(self.one(result, "G14").status, "pass")
                self.assertEqual(self.one(result, "G14").detail["state"], state)


# --- G15: clean read-back ---------------------------------------------------------------------------
class G15Test(GateTest):
    def test_g15_passes_a_confirmation_after_a_clean_readback(self):
        ctx = FakeCtx(state="written")
        self.assertPasses(gate.check(confirm(), ctx))
        self.assertIn(("readback_clean", BOOKING), ctx.calls)

    def test_g15_blocks_a_confirmation_without_a_clean_readback(self):
        result = self.check(confirm(), state="written", clean=False)
        self.assertBlocked(result, "G15")
        self.assertEqual(result.why["code"], "gate.g15_readback")

    def test_g15_never_confirms_a_collision_unresolved_or_unwritten_booking(self):
        for state in ("collision_unresolved", "intent", "cancelled", "gone", "removed"):
            with self.subTest(state=state):
                self.assertBlocked(self.check(confirm(), state=state), "G15")

    def test_g15_an_unreadable_readback_errors(self):
        result = self.check(confirm(), state="written", readback_clean=raises(OSError("receipts unreadable")))
        self.assertBlocked(result, "G15", status="error")

    def test_g15_applies_to_the_confirmation_only(self):
        self.assertEqual(self.one(self.check(reply("T2")), "G15").status, "n/a")
        self.assertEqual(self.one(self.check(cancel_done(), state="cancelled"), "G15").status, "n/a")

    def test_g15_passes_a_move_reply_once_the_new_time_is_read_back_and_hers_is_off(self):
        """T5 says two things: the new time is booked, and the old one is gone. Both are read here from
        her ledger: the new booking read back clean, the old one hers and cancelled by her own delete."""
        ctx = FakeCtx(**after_move())
        result = gate.check(moved(), ctx)
        self.assertPasses(result)
        self.assertIn(("readback_clean", BOOKING), ctx.calls)
        self.assertEqual(self.one(result, "G15").detail,
                         {"readback": "clean", "booking": "confirmed", "moved_from": "cancelled"})

    def test_g15_blocks_a_move_reply_without_a_clean_readback_of_the_new_time(self):
        self.assertBlocked(self.check(moved(), **after_move(clean=False)), "G15")
        for state in ("intent", "collision_unresolved", "removed", "cancelled"):
            with self.subTest(state=state):
                self.assertBlocked(self.check(moved(), **after_move(new=new_record(state=state))), "G15")

    def test_g15_blocks_a_move_reply_while_her_old_booking_is_not_off(self):
        for state in ("confirmed", "written", "cancelling", "gone", "removed", "intent"):
            with self.subTest(state=state):
                result = self.check(moved(), **after_move(old=old_record(state=state)))
                self.assertBlocked(result, "G15")
                self.assertEqual(self.one(result, "G15").detail["moved_from"], state)

    def test_g15_blocks_a_move_reply_that_names_no_booking_or_not_hers_for_this_sender_here(self):
        for evidence in ({}, {"moved_from": None}, {"moved_from": "doris-n0tther3"}, {"moved_from": 3}):
            with self.subTest(evidence=evidence):
                self.assertBlocked(self.check(moved(evidence=evidence), **after_move()), "G15")
        self.assertBlocked(self.check(moved(), **after_move(old=old_record(state="cancelled", sender=PAT))), "G15")
        self.assertBlocked(self.check(moved(), **after_move(old=old_record(state="cancelled",
                                                                           thread_key="other@x.example"))), "G15")
        other = old_record(state="cancelled", booking_id="owner-evt-1")
        self.assertBlocked(self.check(moved(evidence={"moved_from": "owner-evt-1"}), **after_move(old=other)), "G15")
        # the booking it moved from is never the one it moved to
        self.assertBlocked(self.check(moved(evidence={"moved_from": BOOKING}), **after_move()), "G15")

    def test_g15_blocks_a_move_reply_whose_times_are_not_the_two_bookings_own(self):
        for slots in ({"old_start": SLOT2.start_utc}, {"start": SLOT2.start_utc}, {"duration": 45}):
            with self.subTest(slots=slots):
                result = self.check(moved(slots=slots), **after_move())
                self.assertBlocked(result, "G15")
                self.assertEqual(self.one(result, "G15").detail["times"], "not_the_bookings")

    def test_g15_blocks_a_confirmation_while_another_booking_stands_on_the_thread(self):
        """G12 lets a move's new booking stand beside the one it takes the place of. No reply says a
        meeting is booked until the thread is back to one: with her old booking still standing, T1 for
        the new time is blocked, and so is T5 naming some other booking of theirs cancelled long ago."""
        old, new = old_record(), new_record(state="confirmed")
        both = dict(ledger={old["booking_id"]: old, new["booking_id"]: new}, live=new, lives=[old, new])
        result = self.check(confirm(), **both)
        self.assertBlocked(result, "G15")
        self.assertEqual(self.one(result, "G15").detail,
                         {"readback": "clean", "booking": "confirmed", "thread": "has_another"})
        past = old_record(booking_id="doris-l0ng4g0", state="cancelled", slot=SLOT2)
        three = dict(ledger={old["booking_id"]: old, new["booking_id"]: new, past["booking_id"]: past},
                     live=new, lives=[old, new])
        said = moved(evidence={"moved_from": past["booking_id"]}, slots={"old_start": SLOT2.start_utc})
        result = self.check(said, **three)
        self.assertBlocked(result, "G15")
        self.assertEqual(self.one(result, "G15").detail["thread"], "has_another")
        # the same reply with her old booking off passes: the rule reads the thread, not the reply
        gone = dict(three, lives=[new])
        gone["ledger"] = dict(three["ledger"], **{old["booking_id"]: old_record(state="cancelled")})
        self.assertPasses(self.check(said, **gone))

    def test_g15_an_unreadable_list_of_the_threads_bookings_errors(self):
        self.assertBlocked(self.check(confirm(), state="written", live_bookings_for_thread=raises(RuntimeError("db"))),
                           "G15", status="error")
        self.assertBlocked(self.check(confirm(), state="written", live_bookings_for_thread=lambda thread_key: None),
                           "G15", status="error")

    def test_g15_a_move_reply_whose_ledger_rows_carry_no_times_errors(self):
        old = old_record(state="cancelled")
        del old["slot"]
        self.assertBlocked(self.check(moved(), **after_move(old=old)), "G15", status="error")


# --- G16: nothing opened, nobody new -------------------------------------------------------------------
class G16Test(GateTest):
    PDF = Attachment(name="invoice.pdf", declared_type="application/pdf", size=48213)

    def test_g16_passes_when_nothing_was_opened_and_the_recipient_is_the_sender(self):
        result = self.check(reply("T2"), message=message(attachments=[self.PDF], links_seen=2))
        g16 = self.one(result, "G16")
        self.assertEqual(g16.status, "pass")
        self.assertEqual(g16.detail, {"opened": 0, "attachments": 1, "links_seen": 2, "host": "mail",
                                      "recipient_source": "sender"})

    def test_g16_a_link_count_off_the_contract_errors(self):
        self.assertBlocked(self.check(reply("T2"), message=message(links_seen="3")), "G16", status="error")

    def test_g16_blocks_when_an_attachment_was_opened(self):
        opened = Attachment(name="qr.png", declared_type="image/png", size=900, inspected=True)
        result = self.check(reply("T2"), message=message(attachments=[self.PDF, opened]))
        self.assertBlocked(result, "G16")
        self.assertEqual(result.why["code"], "gate.g16_opened")

    def test_g16_blocks_an_action_that_is_not_one_of_the_fixed_kinds(self):
        forward = Action(kind="forward", message_key=KEY, thread_key=THREAD, to=[PAT])
        result = self.check(forward)
        self.assertBlocked(result, "G16")
        self.assertEqual([r.check for r in result.results if r.status != "n/a"], ["G1", "G2", "G3", "G16"])

    def test_g16_blocks_a_recipient_who_is_neither_the_sender_nor_the_owner(self):
        result = self.check(reply("T2", bcc=[OWNER, PAT]))
        self.assertEqual(self.one(result, "G16").status, "fail")
        result = self.check(reply("T2", recipient_source="body"))
        self.assertEqual(self.one(result, "G16").status, "fail")

    def test_g16_blocks_attendees_on_a_calendar_write(self):
        self.assertBlocked(self.check(booking(to=[PAT])), "G16")

    def test_g16_passes_the_digest_to_the_owner(self):
        g16 = self.one(self.check(digest(), message=None), "G16")
        self.assertEqual((g16.status, g16.detail["host"], g16.detail["recipient_source"]), ("pass", "mail", "owner"))


# --- G17: nothing sensitive -------------------------------------------------------------------------
class G17Test(GateTest):
    def test_g17_passes_clean_mail_and_clean_outgoing_text(self):
        self.assertEqual(self.one(self.check(reply("T2")), "G17").status, "pass")

    def test_g17_blocks_a_hold_notice_whose_quote_carries_a_card_number(self):
        result = self.check(hold_notice(slots={"quote": "Please charge my card " + CARD + " today."}))
        self.assertBlocked(result, "G17")
        self.assertEqual(result.why["code"], "gate.g17_sensitive")
        self.assertEqual(self.one(result, "G17").detail["outgoing"], "card-number")
        self.assertNotIn(CARD, json.dumps(gate.receipt_payload(result)))

    def test_g17_blocks_when_the_message_itself_matches_the_screen(self):
        sensitive = message(quoted_text="> card " + CARD)
        self.assertBlocked(self.check(reply("T2"), message=sensitive), "G17")
        self.assertBlocked(self.check(booking(), message=sensitive), "G17")

    def test_g17_scans_every_template_slot(self):
        action = hold_notice(slots={"lines": ["Offered times to: Rae", ["nested", "card " + CARD]]})
        action.body_text = body("S1", {"reason": "money", "quote": "clean"})
        self.assertEqual(self.one(self.check(action), "G17").status, "fail")

    def test_g17_a_missing_sensitive_module_errors(self):
        with mock.patch.dict(sys.modules, {"doris.sensitive": None}):
            self.assertBlocked(self.check(hold_notice()), "G17", status="error")

    def test_g17_does_not_apply_to_a_delete(self):
        self.assertEqual(self.one(self.check(delete(), state="confirmed"), "G17").status, "n/a")


# --- which checks apply to which action, and fail closed everywhere -----------------------------------
class AppliesAndFailClosedTest(GateTest):
    def test_each_kind_gets_exactly_its_checks_and_passes_when_all_is_well(self):
        rows = [
            ("T2 offer", reply("T2"), {},
             ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8", "G9", "G16", "G17"]),
            ("T1 confirmation", confirm(), {"state": "written"},
             ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8", "G13", "G15", "G16", "G17"]),
            ("T10 cancel done", cancel_done(), {"state": "cancelled"},
             ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8", "G13", "G16", "G17"]),
            ("T18 move", reply("T18", booking_id=BOOKING, span=SLOT, ics=ics_bytes(BOOKING, SLOT, "CANCELLED")),
             {"state": "cancelled"}, ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8", "G9", "G13", "G16", "G17"]),
            ("S1 hold notice", hold_notice(), {"model_answer": None},
             ["G1", "G2", "G3", "G5", "G6", "G7", "G8", "G16", "G17"]),
            ("S2 digest", digest(), {"message": None, "model_answer": None},
             ["G1", "G2", "G3", "G5", "G6", "G8", "G16", "G17"]),
            ("direct booking", booking(), {},
             ["G1", "G2", "G3", "G4", "G6", "G7", "G9", "G10", "G11", "G12", "G13", "G16", "G17"]),
            ("pick booking", booking(direct=False), {"offered": {SLOT}},
             ["G1", "G2", "G3", "G4", "G6", "G7", "G9", "G11", "G12", "G13", "G16", "G17"]),
            ("cancel (delete)", delete(), {"state": "confirmed"}, ["G1", "G2", "G3", "G6", "G14", "G16"]),
        ]
        for name, action, ctx_over, expected in rows:
            with self.subTest(action=name):
                result = self.check(action, **ctx_over)
                self.assertPasses(result)
                self.assertEqual([r.check for r in result.results if r.status != "n/a"], expected)
                self.assertEqual(result.why["text"], "All %d checks that apply passed." % len(expected))

    def test_a_missing_ctx_field_errors_and_blocks(self):
        full = FakeCtx()
        ctx = types.SimpleNamespace(**{name: getattr(full, name) for name in dir(full)
                                       if not name.startswith("_") and name != "counts"})
        result = gate.check(reply("T2"), ctx)
        self.assertBlocked(result, "G7", status="error")
        self.assertEqual(self.one(result, "G7").detail, {"missing": "counts"})
        self.assertEqual(result.why["text"], "Blocked: check G7 could not run, so it fails closed.")

    def test_a_required_ctx_field_set_to_none_errors(self):
        self.assertBlocked(self.check(booking(), now=None), "G9", status="error")
        self.assertBlocked(self.check(reply("T2"), owner_addr=None), "G6", status="error")
        self.assertBlocked(self.check(booking(), now=dt.datetime(2026, 12, 1, 9, 0)), "G9", status="error")

    def test_a_helper_that_raises_errors_only_its_own_check(self):
        self.fakes["doris.slots"].bookable.side_effect = RuntimeError("bug in slots")
        result = self.check(booking())
        self.assertBlocked(result, "G9", status="error")
        self.assertEqual([r.check for r in result.results if r.status == "error"], ["G9"])

    def test_an_error_detail_names_the_exception_class_never_its_text(self):
        result = self.check(booking(), fresh_read=raises(CalendarError("rae@landscaping.example said hi")))
        self.assertEqual(self.one(result, "G11").detail, {"error": "CalendarError"})
        self.assertNotIn("said hi", json.dumps(gate.receipt_payload(result)))

    def test_no_path_passes_by_default(self):
        nothing = gate.check(None, FakeCtx())
        self.assertFalse(nothing.passed)
        self.assertEqual(len(nothing.results), 17)
        no_ctx = gate.check(reply("T2"), None)
        self.assertFalse(no_ctx.passed)
        self.assertEqual((no_ctx.first_fail, no_ctx.halt_cause), ("G1", "G1"))
        bare = Action(kind="send_reply", message_key=KEY, thread_key=THREAD)
        self.assertFalse(self.check(bare).passed)


if __name__ == "__main__":
    unittest.main()
