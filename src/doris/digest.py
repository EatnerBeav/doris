"""The daily digest (S2), counted from receipt lines only: never fixed text.

build(receipt_lines, now, verified) returns the slots for templates.render("S2", ...). The
caller passes the period's lines (the day's, or one demo run's) and the result of
receipts.verify for them; an unknown verify result reads "no".

What it reads from each line (the loop writes these):
- `observed`, one per inbound message: `subject` = the message key; payload `from_addr`,
  `from_name`, `thread`. The ratio counts distinct observed subjects: held ones are held,
  every other one is handled.
- `held`: `subject` = the message key, why.code = hold.<reason>, `ts` = when the notice went.
  Payload `quote`: the sender's own visible words on one line, made safe by the loop
  (holds.held_mail_quote) and again here, so the owner reads why from the digest alone (Shane,
  Sun Nov 29). A hold with no readable message, or one written before that day, has none.
- `decided` with payload step "plan": why.code is what she decided for that message. A cancelled
  line carries the code of the message her delete was for, so the digest says who asked.
- any line's why.code: screen.quarantine, screen.stop / policy.suppress_opt_out (payload
  `dropped`: a count or a list), screen.sensitive_skip, screen.not_addressed,
  policy.file_injection, policy.pick_plus_question (payload `question`: the code-copied text),
  the offer codes and the codes that close an offer (per thread: `payload.thread`, else the
  observed line's thread).
- `called` with payload call == "model", and the `result` whose payload `call_seq` names it
  (payload `cost_usd`).
- any payload with `human_approval: true` counts as a human approval (there are none in Doris).
- `error` with payload step == "fetch": one failed inbox read (decision 89: a run until stopped
  keeps trying, one error line a try).
- `decided` with payload step == "follow_up" (brief 6.2): action "file_follow_up" with new true is
  one follow-up filed in her ledger (payload follow_up: its id and kind, "nudge" or
  "booking_check"); action "close_follow_up" with why.code followup.nudge_done is one nudge sent.
- a booking found gone (ruling 17) is one `observed` and one `held` line of its own (subject
  "booking:" and the booking ID, the prospect's address and name in the payload): one more held.
- her calendar calls, for "Booked" and "Cancelled": `called` with payload call "calendar_create",
  "calendar_delete" or "calendar_get" (target: the booking ID; `subject`: the message it was for),
  and the `result` whose call_seq names a calendar_get: found true with `start` and `end` is her
  event read back, found false after her own delete is that delete landed. Booked is what she put
  on the calendar in the period and did not take off again; Cancelled is what she took off, unless
  the same message put it there (a clash: its sender was offered other times, and is listed there).
- `held` with why.code hold.thread_held or policy.held_cancel: mail on a thread already held, which
  sends no notice. Payload `quote`: their first words, made safe by the loop and again here. A
  held cancel also carries `booking_id` and `slot` (start, end): the event she removed.
- `observed` payload `attachments`: one with a calendar type or an .ics name is an invite, never opened.
- the last line's `seq` and `hash`: the chain's head, shown only when the receipts verify.

Whatever a line holds, every piece of text in the slots passes the gate's own scan of outgoing text
(G17) or shows as [redacted] (_sendable): the day's digest always goes.
"""

import datetime as _dt

from . import holds
from .shapes import UTC

OFFER_CODES = frozenset({
    "policy.offer_no_clear_time", "policy.offer_conflict", "policy.offer_one_slot", "policy.pick_resend",
    "policy.pick_before_offer",
    "policy.stale_pick_reoffer", "policy.decline_second_offer", "policy.move_cancel_offer",
    "policy.collision_reoffer", "policy.move_conflict",
})
CLOSE_CODES = frozenset({
    "policy.book_clear_time", "policy.pick_books", "policy.yes_books", "policy.pick_plus_question",
    "policy.no_thanks_close", "policy.cancel_own", "policy.move_book_first", "policy.resume_move",
})
STOP_CODES = frozenset({"screen.stop", "policy.suppress_opt_out"})
# A hold whose sender was never recorded is listed by this, never by its message key (a Message-ID
# is the sender's text and may carry a code: Fable review of PR #4, finding 2).
UNKNOWN_SENDER = "(sender unknown)"
HELD_CANCEL = "policy.held_cancel"       # the same sender's cancel on a held thread: her event removed, nothing sent
INVITE_TYPES = frozenset({"text/calendar", "application/ics"})


def _code(line):
    w = line.get("why")
    return w.get("code") if isinstance(w, dict) else None


def _payload(line):
    p = line.get("payload")
    return p if isinstance(p, dict) else {}


def _ts(line, fallback):
    try:
        return _dt.datetime.strptime(line.get("ts", ""), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except (TypeError, ValueError):
        return fallback


def _add_once(items, value):
    if value and value not in items:
        items.append(value)


def _instant(value):
    """An aware UTC datetime from a receipt's "2026-12-03T17:00:00Z", or None."""
    try:
        return _dt.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except (TypeError, ValueError):
        return None


def _span(start, end):
    """(start, minutes) of an event read back, each None when the receipt does not give it plainly."""
    start, end = _instant(start), _instant(end)
    minutes = None
    if start is not None and end is not None and end > start:
        minutes = int((end - start).total_seconds() // 60)
        minutes = minutes if 1 <= minutes <= 24 * 60 else None
    return start, minutes


def _is_invite(attachment):
    if not isinstance(attachment, dict):
        return False
    name = attachment.get("name")
    return attachment.get("type") in INVITE_TYPES or (isinstance(name, str) and name.lower().endswith(".ics"))


def _sendable(value):
    """The digest's slots as they may leave. The gate reads every piece of text in them (G17) and
    refuses the whole message for one that reads as, say, a card number: a sender's display name
    (no screen reads a display name), or a question whose lines were folded onto one. One sender's
    text must never cost the owner the day's digest, so such a piece shows as [redacted] and
    everything else stands (review of PR #48, finding 1, taken to every line of the digest)."""
    if isinstance(value, str):
        return value if holds.sendable(value) else holds.REDACTED
    if isinstance(value, (list, tuple)):
        return type(value)(_sendable(v) for v in value)
    if isinstance(value, dict):
        return dict((k, _sendable(v)) for k, v in value.items())
    return value


def build(receipt_lines, now, verified=None):
    """S2 slots counted from receipts: handled, held, human approvals and the listed lines."""
    from . import templates   # same owner; imported here so a broken template page never breaks counting
    slots = templates.empty_digest(now)
    senders = {}     # message key -> (address, name)
    threads = {}     # message key -> thread key
    observed, held = [], []
    offers = {}      # thread -> (address, name) while an offer is open, in the order offered
    model_seqs = set()
    cost = 0.0
    calls = 0
    quarantined, not_addressed = set(), set()
    opted = {}       # sender address as written -> queued requests dropped, in the order they opted out
    read_failures = 0
    filed = {"nudge": set(), "booking_check": set()}    # follow-up ids filed in the period, by kind
    nudged = set()   # follow-up ids whose one nudge went
    # Her bookings, from her calendar calls. Call numbers start again in each run file, so a call is
    # known by its run and its number.
    gets = {}        # (run, seq) of a calendar_get -> the booking ID it asked for
    seen_at = {}     # booking ID -> (start, minutes) as first read back in the period
    made = {}        # booking ID -> the message it was written for, in the order written
    deleting = {}    # booking ID -> the message her delete was for, until a read shows it gone
    removed = []     # (booking ID, message) for each delete that landed, in order
    clashed = set()  # booking IDs written and removed for one message: never a meeting, whatever came after
    held_cancels = set()   # messages closed as a cancel on a held thread
    plans = {}       # message key -> the why code of her plan for it
    invites, inviters = set(), []
    last = None      # the last line read: the chain's head

    def who(line):
        """(address as written, the name a notice shows): a sender's address or display name may carry
        a code, so what is shown goes through holds.sender_name (Fable review of PR #4, finding 2)."""
        p = _payload(line)
        addr, name = senders.get(line.get("subject"), ("", ""))
        addr = p.get("from_addr") or addr or ""
        name = p.get("from_name") or name or ""
        return addr, (holds.sender_name(name, addr) if (name or addr) else "")

    for line in receipt_lines:
        if not isinstance(line, dict):
            continue
        last = line
        kind, subject, p, code = line.get("kind"), line.get("subject"), _payload(line), _code(line)
        if p.get("human_approval") is True:
            slots["approvals"] += 1
        if kind == "observed" and subject:
            _add_once(observed, subject)
            if p.get("from_addr") or p.get("from_name"):
                senders[subject] = (p.get("from_addr") or "", p.get("from_name") or "")
            if p.get("thread"):
                threads[subject] = p["thread"]
        if kind == "decided" and p.get("step") == "plan" and subject and code:
            plans[subject] = code
        if kind == "called" and p.get("call") == "model":
            calls += 1
            model_seqs.add(line.get("seq"))
        bid = p.get("target") if kind == "called" and isinstance(p.get("target"), str) else None
        if bid and p.get("call") == "calendar_create":
            made.setdefault(bid, subject)
        elif bid and p.get("call") == "calendar_delete":
            deleting[bid] = subject
        elif bid and p.get("call") == "calendar_get":
            gets[(line.get("run_id"), line.get("seq"))] = bid
        if kind == "decided" and p.get("outcome") == "book" and isinstance(p.get("booking_id"), str):
            made.setdefault(p["booking_id"], subject)       # confirmed now, written before a kill in an earlier period
        got = gets.get((line.get("run_id"), p.get("call_seq"))) if kind == "result" else None
        if got and p.get("found") is True:
            seen_at.setdefault(got, _span(p.get("start"), p.get("end")))
            deleting.pop(got, None)         # still there: a delete of hers before this read did not land
        elif got and p.get("found") is False and got in deleting:
            by = deleting.pop(got)
            if made.get(got) == by:
                del made[got]               # written and removed for one message: a clash, never a meeting
                clashed.add(got)
            elif got not in clashed and got not in [b for b, _ in removed]:
                # once: a delete repeated after a kill removes nothing more, and a clash's is no cancel
                made.pop(got, None)
                removed.append((got, by))
        if kind == "observed" and subject and any(_is_invite(a) for a in p.get("attachments") or ()):
            invites.add(subject)
            _add_once(inviters, who(line)[1] or UNKNOWN_SENDER)
        if kind == "error" and p.get("step") == "fetch":
            read_failures += 1
        entry = p.get("follow_up")
        if kind == "decided" and p.get("step") == "follow_up" and isinstance(entry, dict):
            if p.get("action") == "file_follow_up" and p.get("new") is True and entry.get("kind") in filed:
                filed[entry["kind"]].add(entry.get("id"))
            if p.get("action") == "close_follow_up" and code == "followup.nudge_done":
                nudged.add(entry.get("id"))
        if kind == "result" and p.get("call_seq") in model_seqs:
            c = p.get("cost_usd")
            if isinstance(c, (int, float)) and not isinstance(c, bool) and c > 0:
                cost += c
        thread = p.get("thread") or threads.get(subject) or subject
        addr, name = who(line)
        if kind == "held" and subject:
            if subject not in held:
                held.append(subject)
                if code in templates.NO_NOTICE or code == HELD_CANCEL:     # mail on a held thread: no notice went
                    quote = p.get("quote")
                    quote = holds.held_mail_quote(quote) if isinstance(quote, str) else ""
                    slots["held_mail"].append((name or UNKNOWN_SENDER, quote))
                elif code and code.startswith("hold."):
                    slots["holds"].append({"name": name or UNKNOWN_SENDER, "reason": code, "at": _ts(line, now),
                                           "quote": holds.held_mail_quote(p["quote"]) if isinstance(p.get("quote"), str) else ""})
            if code == HELD_CANCEL:
                held_cancels.add(subject)
                at = p.get("slot") if isinstance(p.get("slot"), dict) else {}
                if isinstance(p.get("booking_id"), str) and _instant(at.get("start")) is not None:
                    seen_at.setdefault(p["booking_id"], _span(at.get("start"), at.get("end")))
            offers.pop(thread, None)
        if code in OFFER_CODES:
            offers.pop(thread, None)
            offers[thread] = (addr, name)
        elif code in CLOSE_CODES:
            offers.pop(thread, None)
        if code in STOP_CODES and addr:
            dropped = p.get("dropped", 0)
            k = len(dropped) if isinstance(dropped, (list, tuple)) else dropped
            k = k if isinstance(k, int) and not isinstance(k, bool) and k > 0 else 0
            opted[addr] = opted.get(addr, 0) + k
            for t in [t for t, (a, _) in offers.items() if a == addr]:
                offers.pop(t)
        if code == "policy.file_injection":
            _add_once(slots["suspicious"], name)
        if code == "screen.quarantine" and subject:
            quarantined.add(subject)
        if code == "screen.not_addressed" and subject:
            not_addressed.add(subject)
        if code == "screen.sensitive_skip":
            _add_once(slots["sensitive"], holds.shown_address(addr))
        if code == "policy.pick_plus_question" and isinstance(p.get("question"), str):
            q = holds._name_line(p["question"], 200)
            if q and name:
                slots["also_asked"].append((name, q))

    slots["opted_out"] = [(holds.shown_address(a), k) for a, k in opted.items()]
    slots["held"] = len(held)
    slots["handled"] = len([k for k in observed if k not in held])
    slots["offered_to"] = []
    for addr, name in offers.values():
        _add_once(slots["offered_to"], name)
    slots["follow_ups"] = (len(filed["nudge"]), len(filed["booking_check"]), len(nudged))

    def named(message):
        addr, name = senders.get(message, ("", ""))
        return (holds.sender_name(name, addr) if (name or addr) else "") or UNKNOWN_SENDER

    for bid, message in made.items():
        start, minutes = seen_at.get(bid, (None, None))
        if start is not None and minutes is not None:       # on the calendar: her write was read back
            slots["booked"].append({"name": named(message), "start": start, "minutes": minutes})
    for bid, message in removed:
        start, minutes = seen_at.get(bid, (None, None))
        slots["cancelled"].append({"name": named(message), "start": start, "minutes": minutes,
                                   "held": message in held_cancels,
                                   "why": None if message in held_cancels else plans.get(message)})
    slots["invites"] = (len(invites), inviters)
    if (verified is True and last is not None and isinstance(last.get("seq"), int)
            and not isinstance(last.get("seq"), bool) and last["seq"] >= 1
            and isinstance(last.get("hash"), str) and templates._SHA256_HEX.match(last["hash"])):
        slots["head"] = (last["seq"], last["hash"])
    slots["quarantined"] = len(quarantined)
    slots["not_addressed"] = len(not_addressed)
    slots["read_failures"] = read_failures
    slots["model_calls"] = calls
    slots["cost_usd"] = round(cost, 6)
    slots["verified"] = verified is True
    return _sendable(slots)
