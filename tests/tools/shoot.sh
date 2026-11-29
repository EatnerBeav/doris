#!/usr/bin/env bash
# Sunday Nov 29's shoot on our server (docs/video/filming-plan.md, docs/video/rae-gmail.md). Copied out of
# this branch to /root/doris_shoot.sh and run from there, by a person pasting one PowerShell line each:
#   ssh wide 'cd /root/doris && git fetch -q origin claude/project-thread-6o1x4r && git show FETCH_HEAD:tests/tools/shoot.sh > /root/doris_shoot.sh && bash /root/doris_shoot.sh look'
#
#   look                  look only: processes, tmux, checkout, halts, smoke record, her live bookings, the
#                         calendar at Rae's times (free or TAKEN), and who listens on the two watch ports
#   live LABEL COMMIT     /root/doris to COMMIT (trace folders main holds moved aside), resume, a fresh
#                         smoke (one mail to wolf.whizz), `run --live` in tmux doris-live, its watch page on
#                         127.0.0.1:8770 in tmux doris-watch-live. LABEL is preflight or shoot.
#   status                what the live run has done so far (her output, receipt kinds)
#   finish LABEL          stop the live run (`python3 -m doris stop`), verify, commit the run's trace and the
#                         smoke's on branch traces/LABEL-<stamp> from a new clone, push. HALT stays in force.
#   stage COMMIT          the Stop beat's own clone, /root/doris-shoot at COMMIT: Aisha's email and the slowed
#                         calendar staged, ANTHROPIC_API_KEY alone in its .env (mode 600), its watch page on
#                         127.0.0.1:8771 in tmux doris-watch-shoot. It never touches /root/doris: its state,
#                         HALT and Stop button are its own, so a Stop take never halts the live run.
#   again                 after a Stop take: `resume` in that clone (its next `demo` starts a fresh day itself)
#   unstage               after the last Stop take: the clone's .env removed, its watch page stopped
#
# Prints no setting's value. Knobs for a dry run elsewhere: DORIS, SHOOT, OPS, SECRETS, LIVE_PORT, SHOOT_PORT.
set -u
DORIS=${DORIS:-/root/doris}
SHOOT=${SHOOT:-/root/doris-shoot}
OPS=${OPS:-/root/doris-shoot-ops}
SECRETS=${SECRETS:-/root/doris-secrets/.env}
LIVE_PORT=${LIVE_PORT:-8770}
SHOOT_PORT=${SHOOT_PORT:-8771}
STOPBEAT=docs/video/stop-beat/14-aisha-request.eml
say() { printf '%s %s\n' "$(date -u +%H:%M:%SZ)" "$*"; }
die() { say "STOPPED: $*"; exit 1; }

listening() {   # who listens on 127.0.0.1:PORT (empty: nobody)
  if command -v ss >/dev/null; then ss -ltnp "sport = :$1" 2>/dev/null | tail -n +2 | tr -s ' ' | tr '\n' ';'
  else python3 -I -c 'import socket,sys; s=socket.socket(); s.settimeout(1); print("in use" if s.connect_ex(("127.0.0.1", int(sys.argv[1]))) == 0 else "")' "$1"; fi
}
port_free() { [ -z "$(listening "$1")" ]; }

ledger_look() {
  python3 -I - "$1" <<'PY'
import sqlite3, sys
con = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True)
print("ledger schema version:", [r[0] for r in con.execute("SELECT version FROM schema_version")])
rows = con.execute("SELECT booking_id, start_utc, end_utc, state FROM bookings ORDER BY start_utc").fetchall()
print("bookings in her ledger: %d" % len(rows))
for r in rows:
    print("  %s  %s to %s  %s" % r)
PY
}

calendar_look() {
  # Read only, as her, with the checkout's own adapter and her own busy rule (slots.overlapping, ruling 3):
  # Rae's times, 30 minutes each, free or TAKEN; then every event on Thu Dec 3 and Fri Dec 4, 9 to 5
  # Pacific. Times and status, never a title or a setting.
  python3 -I - "$DORIS" <<'PY'
import datetime as dt, sys
sys.path.insert(0, sys.argv[1] + "/src")
from doris import envfile, loop, paths, slots
from doris.adapters import live
from doris.shapes import Slot
env = envfile.load(paths.LIVE_ENV, names=loop._her_names())
cal = live.LiveCalendar(env)
utc, pst = dt.timezone.utc, dt.timezone(dt.timedelta(hours=-8))
RAE = [("preflight", 3, 12, 0), ("take 1", 3, 14, 0), ("take 2", 3, 15, 0), ("take 3", 4, 10, 0),
       ("spare", 3, 16, 0), ("spare", 3, 9, 0)]     # docs/video/filming-plan.md, "Rae's times"
for what, day, h, m in RAE:
    a = dt.datetime(2026, 12, day, h, m, tzinfo=pst)
    s = Slot(a.astimezone(utc), (a + dt.timedelta(minutes=30)).astimezone(utc))
    try:
        hits = slots.overlapping(cal.query(s.start_utc, s.end_utc), s)
        word = "TAKEN (%d event(s) overlap)" % len(hits) if hits else "free"
    except Exception as exc:
        word = "read failed: %s (not free)" % type(exc).__name__
    print("  Rae %-9s %s: %s" % (what, a.strftime("%a %b %d, %I:%M %p Pacific"), word))
for day in (3, 4):
    a = dt.datetime(2026, 12, day, 9, tzinfo=pst)
    b = dt.datetime(2026, 12, day, 17, tzinfo=pst)
    try:
        events = cal.query(a.astimezone(utc), b.astimezone(utc))
    except Exception as exc:
        print("  Dec %d: read failed: %s" % (day, type(exc).__name__))
        continue
    print("  %s, 9 to 5 Pacific: %d event(s)" % (a.strftime("%a %b %d"), len(events)))
    for ev in events:
        span = "%s to %s" % (ev.start_utc.astimezone(pst).strftime("%H:%M"), ev.end_utc.astimezone(pst).strftime("%H:%M")) \
            if ev.start_utc and ev.end_utc else ev.kind
        print("    %s  %s %s%s" % (span, ev.kind, ev.status or "no status", "  (hers)" if ev.uid.startswith("doris-") else ""))
PY
}

look() {
  cd "$DORIS" || die "no $DORIS"
  say "doris processes: $(pgrep -af 'doris (run|_worker|watch|smoke)' | tr '\n' ';')"
  say "tmux: $(tmux ls 2>/dev/null | cut -d: -f1 | tr '\n' ' ')"
  tmux has-session -t doris-night 2>/dev/null && say "WARNING: tmux doris-night is still there: is the overnight's trace committed?"
  say "checkout: $(git log --oneline -1); tracked changes: $(git status --porcelain --untracked-files=no | wc -l)"
  say "untracked: $(git ls-files --others --exclude-standard --directory | tr '\n' ' ')"
  for m in live sandbox; do
    if [ -e "state/$m/HALT" ]; then say "halt in force: state/$m/HALT $(head -c 200 "state/$m/HALT" | tr '\n' ' ')"
    else say "no halt: state/$m"; fi
  done
  python3 -I -c 'import json,sys,datetime as d
r=json.load(open(sys.argv[1])); t=d.datetime.fromisoformat(r["ts"].replace("Z","+00:00"))
age=(d.datetime.now(d.timezone.utc)-t).total_seconds()/3600
print("smoke record: %s, %.1f h old (run --live needs under 24 h), sent copy found %s" % (r.get("ts"), age, r.get("sent_copy_found")))' \
    state/live/smoke-sent.json 2>/dev/null || say "NO smoke record (run --live would refuse)"
  [ -f state/live/ledger.sqlite ] && ledger_look state/live/ledger.sqlite || say "NO live ledger in $DORIS/state/live"
  say "calendar, read only:"; calendar_look
  say "port $LIVE_PORT: $(listening "$LIVE_PORT")"; say "port $SHOOT_PORT: $(listening "$SHOOT_PORT")"
  say "port 8765 (not ours, left alone): $(listening 8765)"
  [ -d "$SHOOT" ] && say "stop-beat clone: $(git -C "$SHOOT" log --oneline -1), .env $( [ -f "$SHOOT/.env" ] && echo present || echo absent)"
  say "LOOK DONE"
}

live() {
  LABEL=${1:-}; COMMIT=${2:-}
  case "$LABEL" in preflight|shoot) ;; *) die "live takes LABEL (preflight or shoot) and COMMIT" ;; esac
  [ -n "$COMMIT" ] || die "live takes LABEL and COMMIT"
  LOOP=$OPS/$LABEL
  [ -e "$LOOP/started" ] && die "$LOOP/started exists: this $LABEL run already started (status or finish)"
  pgrep -af "doris (run|_worker)" && die "a doris run or worker is alive"
  for s in doris-live doris-night doris-mix; do tmux has-session -t "$s" 2>/dev/null && die "tmux $s exists"; done
  port_free "$LIVE_PORT" || die "port $LIVE_PORT is taken: $(listening "$LIVE_PORT") (set LIVE_PORT to another)"
  cd "$DORIS" || die "no $DORIS"
  [ -f state/live/ledger.sqlite ] || die "no live ledger (never --fresh here)"
  [ -z "$(git status --porcelain --untracked-files=no)" ] || die "tracked files changed in $DORIS"
  mkdir -p "$LOOP/aside" || die "no $LOOP"
  git fetch -q origin || die "fetch"
  git cat-file -e "$COMMIT^{commit}" 2>/dev/null || die "no commit $COMMIT here after the fetch"
  say "checkout before: $(git rev-parse --short HEAD)"
  # trace folders a live run wrote here and that COMMIT holds would block the checkout: moved aside, never deleted
  for d in $(git ls-files --others --directory -- traces/); do
    d=${d%/}
    git cat-file -e "$COMMIT:$d" 2>/dev/null || continue
    mv "$d" "$LOOP/aside/" && say "moved untracked $d aside to $LOOP/aside/"
  done
  git checkout -q --detach "$COMMIT" || die "checkout $COMMIT"
  say "checkout now: $(git log --oneline -1)"
  date -u +%Y%m%dT%H%M%SZ > "$LOOP/started"
  (cd src && python3 -m doris resume); say "resume exit $?"
  ls -1d traces/live-smoke-*/ 2>/dev/null > "$LOOP/smokes-before"
  (cd src && python3 -m doris smoke --send-to wolf.whizz@fastmail.com) > "$LOOP/smoke.out" 2>&1
  SMOKE_EXIT=$?
  tail -n 15 "$LOOP/smoke.out"
  say "smoke exit $SMOKE_EXIT (5 = a halt is in force)"
  [ "$SMOKE_EXIT" = 0 ] || die "the smoke did not pass: she is not started (see $LOOP/smoke.out; its trace, if any, is in $DORIS/traces/ uncommitted)"
  tmux new -d -s doris-live "cd $DORIS/src && exec python3 -m doris run --live >>$LOOP/run.out 2>&1"
  sleep 30
  pgrep -af "doris run --live" >/dev/null || { tail -n 20 "$LOOP/run.out"; die "run --live did not keep running"; }
  say "run --live is up: $(pgrep -af 'doris (run|_worker)' | wc -l) process(es)"
  tail -n 10 "$LOOP/run.out"
  tmux has-session -t doris-watch-live 2>/dev/null && tmux kill-session -t doris-watch-live
  tmux new -d -s doris-watch-live "cd $DORIS/src && exec python3 -m doris watch --port $LIVE_PORT >>$LOOP/watch.out 2>&1"
  sleep 3; tail -n 3 "$LOOP/watch.out"
  say "watch page: $(listening "$LIVE_PORT")"
  say "LIVE ($LABEL) STARTED. Passes run on the ten-minute mark; Rae sends at minute 8."
}

status() {
  LOOP=$(ls -dt "$OPS"/preflight "$OPS"/shoot 2>/dev/null | head -1)
  say "processes: $(pgrep -af 'doris (run|_worker)' | wc -l) doris run, $(pgrep -af 'doris watch' | wc -l) watch; tmux: $(tmux ls 2>/dev/null | cut -d: -f1 | tr '\n' ' ')"
  [ -n "$LOOP" ] && { say "her output ($LOOP/run.out, last ${1:-40} lines):"; tail -n "${1:-40}" "$LOOP/run.out" 2>/dev/null; }
  R=$(ls -dt "$DORIS"/state/live/runs/*/ 2>/dev/null | head -1)
  if [ -n "$R" ] && [ -f "${R}receipts.jsonl" ]; then
    say "receipts in $(basename "$R"): $(python3 -I -c 'import collections, json, sys
lines = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
kinds = collections.Counter(l["kind"] for l in lines)
last = lines[-1]
print("%d lines; %s; last: seq %d %s at %s" % (len(lines), ", ".join("%s %d" % kv for kv in sorted(kinds.items())),
      last["seq"], last["kind"], last["ts"]))' "${R}receipts.jsonl" 2>&1)"
  fi
}

finish() {
  LABEL=${1:-}
  case "$LABEL" in
    preflight) WHAT="Sun Nov 29 preflight of Rae's Gmail path before the shoot: python3 -m doris run --live in tmux doris-live,
Rae's two emails (a meeting request, then the price question) sent by hand from the test prospect's Gmail in a
browser, her path's first live run (docs/video/filming-plan.md), then stopped with python3 -m doris stop." ;;
    shoot) WHAT="Sun Nov 29 video shoot, the live take: python3 -m doris run --live in tmux doris-live on the frozen commit,
Rae's two emails per take sent by hand from the test prospect's Gmail in a browser (docs/video/filming-plan.md),
then stopped with python3 -m doris stop." ;;
    *) die "finish takes LABEL: preflight or shoot" ;;
  esac
  LOOP=$OPS/$LABEL; WORK=$OPS/$LABEL-trace
  [ -e "$LOOP/started" ] || die "no $LOOP/started: no $LABEL run of this script's is going"
  [ -e "$LOOP/finished" ] && die "this $LABEL run was already finished ($(cat "$LOOP/finished"))"
  cd "$DORIS" || die "no $DORIS"
  found() { ls -d "$DORIS"/traces/live-run-* 2>/dev/null; }
  BEFORE=$(found)
  newone() { for d in $(found); do printf '%s\n' "$BEFORE" | grep -qxF "$d" || echo "$d"; done; }
  say "python3 -m doris stop (her processes: $(pgrep -f 'doris (run|_worker)' | tr '\n' ' '))"
  ( cd src && python3 -m doris stop ); say "stop exit $?"
  for i in $(seq 1 240); do
    T=$(newone | tail -1)
    if [ -n "$T" ] && [ -f "$T/terminal.log" ] && ! pgrep -f "doris (run|_worker)" >/dev/null; then break; fi
    sleep 1
  done
  pgrep -af "doris (run|_worker)" && say "WARNING: a doris process is still alive after the stop"
  [ "$(newone | wc -l)" -eq 1 ] || die "expected exactly one new traces/live-run-* folder, found: $(newone | tr '\n' ' ')"
  T=$(newone); NAME=$(basename "$T"); STAMP=${NAME#live-run-}
  SMOKE=$(ls -1d traces/live-smoke-*/ 2>/dev/null | grep -vxFf "$LOOP/smokes-before" | head -1); SMOKE=${SMOKE%/}
  say "run trace: traces/$NAME; smoke trace: ${SMOKE:-none new}"
  tail -n 40 "$LOOP/run.out"
  ( cd src && python3 -m doris verify "$T/receipts.jsonl" ); say "verify exit $?"
  BRANCH=traces/$LABEL-$STAMP
  rm -rf "$WORK"
  git clone -q "$(git remote get-url origin)" "$WORK" || die "clone failed (trace left in $T)"
  cd "$WORK" || die "cd $WORK"
  git checkout -q -b "$BRANCH" origin/main || die "branch $BRANCH"
  git config core.hooksPath .githooks
  git config user.name EatnerBeav
  git config user.email 45749433+EatnerBeav@users.noreply.github.com
  cp -rp "$T" "traces/$NAME" || die "copy failed"
  [ -n "$SMOKE" ] && [ ! -e "$SMOKE" ] && cp -rp "$DORIS/$SMOKE" "$SMOKE"
  ( cd src && python3 -m doris verify "../traces/$NAME/receipts.jsonl" ); say "verify in the clone exit $?"
  SUMMARY=$(python3 -I -c '
import json, sys
m = json.load(open(sys.argv[1])); c = m.get("counts", {})
print("outcome %s, exit %s; %s to %s UTC; commit %s; model %s; cost $%s; messages %s, handled %s, held %s, sends %s, "
      "model calls %s, errors %s, human approvals %s; chain ok=%s (%s lines)" % (
      m.get("outcome"), m.get("exit_code"), m.get("started_utc"), m.get("ended_utc"), (m.get("commit") or "")[:7],
      m.get("model"), m.get("cost_usd"), c.get("messages"), c.get("handled"), c.get("held"), c.get("sends"),
      c.get("model_calls"), c.get("errors"), c.get("human_approvals"),
      m.get("receipt_chain", {}).get("ok"), m.get("receipt_chain", {}).get("lines")))' "traces/$NAME/manifest.json") \
    || die "manifest unreadable (clone left in $WORK)"
  say "SUMMARY $SUMMARY"
  git add -- traces/
  git diff --cached --quiet && die "nothing to commit"
  printf 'Live trace from wide (%s): traces/%s (pass or fail, committed as kept)\n\n%s\nrun --live wrote traces/%s itself.%s\n%s\n' \
    "$LABEL" "$NAME" "$WHAT" "$NAME" "${SMOKE:+ The smoke before it: $SMOKE.}" "$SUMMARY" > "$LOOP/msg.txt"
  git commit -q -F "$LOOP/msg.txt" || die "commit refused (the secret scan?); nothing pushed; staged in $WORK"
  ok=""
  for w in 0 2 4 8 16; do sleep "$w"; git push -q -u origin "$BRANCH" && { ok=1; break; }; done
  [ -n "$ok" ] || die "push failed five times; commit kept in $WORK on $BRANCH"
  say "pushed $BRANCH at $(git rev-parse --short HEAD)"
  date -u +%Y%m%dT%H%M%SZ > "$LOOP/finished"
  # main will hold these once the branch merges: kept aside so a later checkout of main is not blocked
  mv "$T" "$LOOP/aside/" && say "moved $DORIS/traces/$NAME aside to $LOOP/aside/"
  [ -n "$SMOKE" ] && mv "$DORIS/$SMOKE" "$LOOP/aside/" && say "moved $DORIS/$SMOKE aside"
  say "halt files now: $(ls "$DORIS"/state/live/ "$DORIS"/state/sandbox/ 2>/dev/null | grep -i halt | tr '\n' ' ')"
  say "FINISHED $LABEL: branch $BRANCH"
}

stage() {
  COMMIT=${1:-}
  [ -n "$COMMIT" ] || die "stage takes COMMIT (the frozen commit)"
  port_free "$SHOOT_PORT" || die "port $SHOOT_PORT is taken: $(listening "$SHOOT_PORT") (set SHOOT_PORT to another)"
  if [ -d "$SHOOT/.git" ]; then
    [ -z "$(git -C "$SHOOT" status --porcelain --untracked-files=no -- . ':!sandbox/inbox/facts.json')" ] \
      || die "$SHOOT has tracked changes besides facts.json"
    git -C "$SHOOT" checkout -q sandbox/inbox/facts.json
    git -C "$SHOOT" fetch -q origin || die "fetch in $SHOOT"
  else
    git clone -q "$(git -C "$DORIS" remote get-url origin)" "$SHOOT" || die "clone into $SHOOT failed"
  fi
  cd "$SHOOT" || die "cd $SHOOT"
  git cat-file -e "$COMMIT^{commit}" 2>/dev/null || die "no commit $COMMIT"
  git checkout -q --detach "$COMMIT" || die "checkout $COMMIT"
  [ -f "$STOPBEAT" ] || die "$STOPBEAT is not on $COMMIT"
  cp "$STOPBEAT" sandbox/inbox/ || die "copy of Aisha's email"
  python3 -I - sandbox/inbox/facts.json <<'PY' || die "facts.json"
import json, sys
p = sys.argv[1]
d = json.load(open(p, encoding="utf-8"))
d["14-aisha-request.eml"] = {"forwarded": "yes", "fault": "slow-calendar", "fault_seconds": "8"}
json.dump(d, open(p, "w", encoding="utf-8"), indent=2)
PY
  # the model key alone, never another line of the server's env file; .env is gitignored and never committed
  ( umask 077; grep -E '^ANTHROPIC_API_KEY=' "$SECRETS" > .env ) || die "no ANTHROPIC_API_KEY line in the env file"
  [ "$(wc -l < .env)" = 1 ] || { rm -f .env; die "expected one ANTHROPIC_API_KEY line"; }
  git check-ignore -q .env || { rm -f .env; die ".env is not ignored here: removed"; }
  (cd src && python3 -m doris resume >/dev/null 2>&1); say "sandbox halt cleared in the clone (if any)"
  tmux has-session -t doris-watch-shoot 2>/dev/null && tmux kill-session -t doris-watch-shoot
  tmux new -d -s doris-watch-shoot "cd $SHOOT/src && exec python3 -m doris watch --port $SHOOT_PORT >>$OPS/watch-shoot.out 2>&1"
  sleep 3; tail -n 3 "$OPS/watch-shoot.out"
  say "clone $SHOOT at $(git log --oneline -1); Aisha staged; key in .env (mode $(stat -c %a .env)); watch page: $(listening "$SHOOT_PORT")"
  say "STAGED. On camera: cd $SHOOT/src && python3 -m doris demo ; click Stop while the current step reads 'no answer yet'."
}

again() {
  cd "$SHOOT/src" || die "no $SHOOT (run stage first)"
  python3 -m doris resume; say "resume exit $? (the next demo starts a fresh day, Aisha still staged)"
}

unstage() {
  [ -d "$SHOOT" ] || die "no $SHOOT"
  rm -f "$SHOOT/.env" && say "$SHOOT/.env removed"
  tmux has-session -t doris-watch-shoot 2>/dev/null && tmux kill-session -t doris-watch-shoot && say "watch page on $SHOOT_PORT stopped"
  say "UNSTAGED (the clone stays for the record; nothing in it is committed)"
}

mkdir -p "$OPS" || die "no $OPS"
case "${1:-}" in
  look) look ;;
  live) shift; live "$@" ;;
  status) shift; status "$@" ;;
  finish) shift; finish "$@" ;;
  stage) shift; stage "$@" ;;
  again) again ;;
  unstage) unstage ;;
  *) sed -n 2,22p "$0"; exit 2 ;;
esac
