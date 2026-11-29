"""Look, read only, at one day of the owner's calendar as Doris reads it: for the video take's before and after.

    python3 tests/tools/cal_look.py [--day 2026-12-03]

Reads the owner's calendar over CalDAV with her own adapter and her own settings (the live env file), 9 AM to
5 PM Pacific on that day, and prints each event's time and status, marking the ones she booked (their UID is
her booking ID). Times and status only: never a title, a place or a setting. It writes nothing.
Exit 0 looked; 1 could not look.
"""

import argparse
import datetime as dt
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(REPO, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from doris import envfile, loop, paths                           # noqa: E402  (src is on the path only now)
from doris.adapters import live                                  # noqa: E402

UTC, PACIFIC = dt.timezone.utc, dt.timezone(dt.timedelta(hours=-8))     # PST: the take is in late November


def _clock(t):
    return "%d:%02d %s" % ((t.hour + 11) % 12 + 1, t.minute, "AM" if t.hour < 12 else "PM")


def main(argv):
    ap = argparse.ArgumentParser(prog="python3 tests/tools/cal_look.py")
    ap.add_argument("--day", default="2026-12-03")
    args = ap.parse_args(argv)
    day = dt.date.fromisoformat(args.day)
    a = dt.datetime(day.year, day.month, day.day, 9, tzinfo=PACIFIC)
    b = dt.datetime(day.year, day.month, day.day, 17, tzinfo=PACIFIC)
    now = dt.datetime.now(UTC).astimezone(PACIFIC)
    try:
        env = envfile.load(paths.LIVE_ENV, names=loop._her_names())
        events = live.LiveCalendar(env).query(a.astimezone(UTC), b.astimezone(UTC))
    except Exception as exc:            # noqa: BLE001 - a look that fails says so and changes nothing
        print("cal_look: could not read the calendar (%s)" % type(exc).__name__)
        return 1
    print("Shane's calendar, read over CalDAV on %s %d at %d:%02d:%02d %s Pacific." % (
        now.strftime("%a %b"), now.day, (now.hour + 11) % 12 + 1, now.minute, now.second,
        "AM" if now.hour < 12 else "PM"))
    print("%s %d, 9 AM to 5 PM Pacific: %d event(s)." % (a.strftime("%a %b"), a.day, len(events)))
    rows = []
    for ev in events:
        if ev.start_utc and ev.end_utc:
            s, e = ev.start_utc.astimezone(PACIFIC), ev.end_utc.astimezone(PACIFIC)
            span = "%8s to %8s" % (_clock(s), _clock(e))
            key = ev.start_utc
        else:
            span, key = str(ev.kind), a.astimezone(UTC)
        hers = "  booked by Doris (%s)" % ev.uid if str(ev.uid).startswith("doris-") else ""
        rows.append((key, "  %s  %s%s" % (span, (ev.status or "no status").lower(), hers)))
    for _, row in sorted(rows, key=lambda r: r[0]):
        print(row)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
