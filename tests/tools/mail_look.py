"""Look, read only, at the mail a test account holds: the prospect's side of a live take, or Doris's own.

    python3 tests/tools/mail_look.py [--who wolf|doris] [--env PATH] [--minutes N] [--limit N]

--who wolf (the default) reads the wolf.whizz test account, the prospect on camera. --who doris reads Doris's
own mailbox with her own token (DORIS_MAIL_ADDRESS, DORIS_JMAP_TOKEN): what was forwarded to her and what she
sent, the owner's hold notice among it. Never the owner's mailbox: she holds no key to it.

For the video take recorded on the server with nobody at the keyboard (Sun Nov 29): wolf is the prospect, and
this prints what wolf's own mailbox holds from the last N minutes (default 30), newest last: for each message
its mailbox, the time it was received (Pacific), From, To, Subject, the Auto-Submitted header, its attachments
by name, type and size, and its plain-text body. It reads with the smoke's wolf settings (WOLF_EMAIL,
WOLF_JMAP_TOKEN) over JMAP, as tests/tools/wolf_sends.py sends, under the same network guard. Reads only:
Mailbox/get, Email/query, Email/get. It changes nothing, marks nothing read and sends nothing.

Any web address in a body prints as [link], so the meeting link is never on screen (docs/video/script.md,
rule 5). No line holds a token or any value from the env file besides the two test addresses.
Exit 0 looked (even when nothing is there); 1 could not look; 2 the command line or the env file is wrong.
"""

import argparse
import datetime as _dt
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(REPO, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from doris import envfile, loop, netguard, paths, smoke         # noqa: E402  (src is on the path only now)
from doris.adapters import jmap, live                           # noqa: E402

UTC = _dt.timezone.utc
PACIFIC = _dt.timezone(_dt.timedelta(hours=-8))                 # PST: the take is in late November
NAMES = (smoke.WOLF_ADDRESS, smoke.WOLF_TOKEN, loop.ENV_OWNER, live.ENV_ADDRESS, jmap.ENV_ADDRESS, jmap.ENV_TOKEN)
LINK = re.compile(r"https?://\S+")
PROPS = ["id", "mailboxIds", "from", "to", "subject", "receivedAt", "messageId", "inReplyTo", "attachments",
         "textBody", "bodyValues", "header:Auto-Submitted:asText"]


def _who(people):
    out = []
    for p in people or []:
        if isinstance(p, dict):
            name, email = (p.get("name") or "").strip(), (p.get("email") or "").strip()
            out.append("%s <%s>" % (name, email) if name else email)
    return ", ".join(out) or "(none)"


def _pacific(stamp):
    try:
        t = _dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).astimezone(PACIFIC)
    except ValueError:
        return str(stamp)
    return "%s %d, %d:%02d:%02d %s Pacific" % (t.strftime("%a %b"), t.day, (t.hour + 11) % 12 + 1, t.minute,
                                               t.second, "AM" if t.hour < 12 else "PM")


def look(wolf, minutes, limit, out):
    account, api, _ = wolf._session()
    step = "mail look"
    boxes = jmap._method(wolf._api(step, api, [
        ["Mailbox/get", {"accountId": account, "ids": None, "properties": ["id", "name", "role"]}, "boxes"]]),
        "boxes", "Mailbox/get", step).get("list") or []
    box_name = {b.get("id"): (b.get("role") or b.get("name") or "other") for b in boxes if isinstance(b, dict)}
    after = (_dt.datetime.now(UTC) - _dt.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
    responses = wolf._api(step, api, [
        ["Email/query", {"accountId": account, "filter": {"after": after},
                         "sort": [{"property": "receivedAt", "isAscending": True}], "limit": limit}, "q"],
        ["Email/get", {"accountId": account, "#ids": {"resultOf": "q", "name": "Email/query", "path": "/ids"},
                       "properties": PROPS, "fetchTextBodyValues": True, "maxBodyValueBytes": 6000}, "g"]])
    items = jmap._method(responses, "g", "Email/get", step).get("list") or []
    items = sorted((i for i in items if isinstance(i, dict)), key=lambda i: str(i.get("receivedAt")))
    out("%s's mailbox, read only, at %s: %d message(s) from the last %d minutes."
        % (wolf.from_addr, _pacific(_dt.datetime.now(UTC).isoformat()), len(items), minutes))
    for n, item in enumerate(items, 1):
        where = ", ".join(sorted(box_name.get(b, "other") for b, on in (item.get("mailboxIds") or {}).items() if on))
        out("")
        out("--- %d of %d, in %s, received %s" % (n, len(items), where or "no mailbox", _pacific(item.get("receivedAt"))))
        out("From:    %s" % _who(item.get("from")))
        out("To:      %s" % _who(item.get("to")))
        out("Subject: %s" % (item.get("subject") or ""))
        auto = item.get("header:Auto-Submitted:asText")
        if auto:
            out("Auto-Submitted: %s" % str(auto).strip())
        for a in item.get("attachments") or []:
            if isinstance(a, dict):
                out("Attached: %s (%s, %s bytes)" % (a.get("name") or "unnamed", a.get("type") or "?", a.get("size")))
        values = item.get("bodyValues") or {}
        text = "".join((values.get(p.get("partId")) or {}).get("value", "")
                       for p in item.get("textBody") or [] if isinstance(p, dict))
        out("")
        for line in LINK.sub("[link]", text).rstrip().splitlines():
            out("    " + line)
    return 0


def main(argv):
    ap = argparse.ArgumentParser(prog="python3 tests/tools/mail_look.py", description="wolf's mailbox, read only")
    ap.add_argument("--who", choices=("wolf", "doris"), default="wolf")
    ap.add_argument("--env", default=paths.LIVE_ENV)
    ap.add_argument("--minutes", type=int, default=30)
    ap.add_argument("--limit", type=int, default=12)
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code in (0, None) else 2
    out = lambda line: print(line, flush=True)        # noqa: E731
    try:
        env = envfile.load(args.env, names=NAMES)
        if args.who == "doris":
            wolf = jmap.JmapSender(env, live.bare_address(env, live.ENV_ADDRESS))
        else:
            wolf = jmap.JmapSender(env, (env.get(smoke.WOLF_ADDRESS) or "").strip(),
                                   address_name=smoke.WOLF_ADDRESS, token_name=smoke.WOLF_TOKEN)
            if wolf.from_addr.lower() not in smoke.SEND_TO_ALLOWED:
                raise live.ConfigError("%s must be one of the two test inboxes" % smoke.WOLF_ADDRESS)
    except envfile.EnvFileError as exc:
        out("mail_look: env file: " + smoke._why(exc))
        return 2
    except (live.ConfigError, jmap.ConfigError) as exc:
        out("mail_look: config: " + smoke._why(exc))
        return 2
    guard = netguard.install(jmap.hosts())
    try:
        return look(wolf, max(1, args.minutes), max(1, min(50, args.limit)), out)
    except Exception as exc:            # noqa: BLE001 - a look that fails says so and changes nothing
        out("mail_look: could not look (%s)" % smoke._why(exc))
        return 1
    finally:
        guard.uninstall()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
