"""One count of a run, for every screen that states one.

    counts.sort(lines)     each message that came in -> "handled", "held" or "unfinished"
    counts.tally(lines)    the numbers: emails, handled, held, repeats, human approvals, model calls, steps

The closing line of a run, the digest, the story, the watch page, replay and a live trace's manifest all
say "N handled, M held". They read these two functions, so the same receipts give the same numbers on
every one of them. The rules, each read from a receipt line and nothing else:

- A message is a distinct subject (the sender's Message-ID) that was observed. The same message
  delivered again is a repeat (its closing line's why code is screen.duplicate): counted as a repeat,
  never as a second message, and it never replaces the outcome the message itself reached. A repeat is
  one delivered copy (the server_id on its observed line), however many times a restart reads it again.
- Held means it waits on the owner: any closing line of kind "held", or with an outcome "hold:...".
  Once held, a message stays held, whatever a later line says. A check of one of her own bookings that
  was held (the owner removed the event by hand) is counted in "held" too, and apart in "held_bookings":
  it is not an email, so "emails" leaves it out.
- Handled is every other message that reached a closing line. One with no closing line yet (a run that
  was stopped part way) is unfinished: emails = handled + held emails + unfinished.
- A human approval is a line of kind "approved" or a payload with human_approval true. Doris has no
  approval path, so this is 0; it is counted, never assumed.
- A model call is a "called" line whose call is "model". One made live (the line's own source says so,
  or its run's start line when the call names none) counts, answered or not. Any other (answers replayed from a recording, or a stand-in) counts only
  when it got an answer; a call with no recorded answer is "model_unanswered", because nothing ran.
- A step is one receipt line.

Standard library only, and nothing here imports another module of hers: replay reads a trace with this
file alone.
"""

DUPLICATE = "screen.duplicate"
HANDLED, HELD, UNFINISHED = "handled", "held", "unfinished"


def _payload(line):
    p = line.get("payload")
    return p if isinstance(p, dict) else {}


def _code(line):
    w = line.get("why")
    return w.get("code") if isinstance(w, dict) else None


def _whole(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _starts(line):
    return line.get("kind") == "observed" and _payload(line).get("step") == "start"


def closes(line):
    """True for a closing line: the one that says how a message, or a repeat of it, ended."""
    return line.get("kind") in ("decided", "held") and "outcome" in _payload(line)


def repeats(line):
    """True for the closing line of a repeat: the same message delivered again."""
    return closes(line) and _code(line) == DUPLICATE


def holds(line):
    """True for a closing line that leaves its message with the owner."""
    return line.get("kind") == "held" or str(_payload(line).get("outcome")).startswith("hold:")


def _read(lines):
    """subject -> {seen, repeats, copies, closed, held, booking}, in the order first seen."""
    found = {}
    for at, line in enumerate(lines):
        if not isinstance(line, dict) or _starts(line):
            continue
        observed = line.get("kind") == "observed"
        if not (observed or closes(line)):
            continue
        subject = line.get("subject")
        if not isinstance(subject, str) or not subject:
            if observed:
                continue
            subject = ("", at)          # a closing line that names no message is one message of its own
        m = found.setdefault(subject, {"seen": 0, "repeats": 0, "copies": set(), "last": None, "closed": False,
                                       "held": False,
                                       "booking": observed and _payload(line).get("step") == "booking_check"})
        if observed:
            m["seen"] += 1
            copy = _payload(line).get("server_id")
            m["last"] = copy if isinstance(copy, str) and copy else ("", at)
        elif _code(line) == DUPLICATE:
            m["repeats"] += 1               # closing lines, for _status; copies are what tally states
            m["copies"].add(m["last"] if m["last"] is not None else ("", at))
        else:
            m["closed"] = True
            m["held"] = m["held"] or holds(line)
    return found


def _status(m):
    if m["held"]:
        return HELD
    if m["closed"]:
        return HANDLED
    # no closing line of its own: a repeat alone is no message; anything else was cut off part way
    return UNFINISHED if m["seen"] > m["repeats"] else None


def sort(lines):
    """Each message that came in -> "handled", "held" or "unfinished", in the order first seen. A held
    check of one of her bookings is in it as "held"; a repeat with nothing else under its subject is not."""
    out = {}
    for subject, m in _read(lines).items():
        status = _status(m)
        if status is not None and not (m["booking"] and status != HELD):
            out[subject] = status
    return out


def tally(lines):
    """The numbers every screen states, from one pass over the receipt lines."""
    lines = [l for l in lines if isinstance(l, dict)]
    found = _read(lines)
    out = {"emails": 0, HANDLED: 0, HELD: 0, "held_bookings": 0, UNFINISHED: 0,
           "repeats": sum(len(m["copies"]) for m in found.values()),
           "human_approvals": 0, "model_calls": 0, "model_unanswered": 0, "steps": len(lines)}
    for m in found.values():
        status = _status(m)
        if m["booking"]:
            if status == HELD:
                out[HELD] += 1
                out["held_bookings"] += 1
        elif status is not None:
            out["emails"] += 1
            out[status] += 1

    asked = {}                  # (run, seq) of a model call -> answered: True, False, or None with no result
    run, live, extra = 0, False, 0      # each run of a day numbers its lines from 1
    for line in lines:
        p = _payload(line)
        if _starts(line):
            run += 1
            live = p.get("model_source") == "live"
        if line.get("kind") == "approved" or p.get("human_approval") is True:
            out["human_approvals"] += 1
        if line.get("kind") == "called" and p.get("call") == "model":
            made_live = p.get("source") == "live" or ("source" not in p and live)
            if _whole(line.get("seq")) is None:
                extra += 1 if made_live else 0      # a line with no number can't be paired with its result
            else:
                asked[run, line["seq"]] = True if made_live else None
        elif line.get("kind") == "result" and _whole(p.get("call_seq")) is not None \
                and asked.get((run, p["call_seq"]), True) is None:
            asked[run, p["call_seq"]] = p.get("ok") is True
    out["model_calls"] = extra + sum(1 for answered in asked.values() if answered)
    out["model_unanswered"] = sum(1 for answered in asked.values() if answered is False)
    return out
