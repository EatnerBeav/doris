#!/usr/bin/env bash
# Sun Nov 29: the video take, recorded on our server with nobody at the keyboard (Steve's call, 1:05 PM PT:
# record now, he narrates over it afterward; 1:06 PM: the prospect on camera is the wolf.whizz test account).
# It drives tests/tools/shoot.sh (branch claude/project-thread-6o1x4r, copied to /root/doris_shoot.sh) and
# records what happens: every terminal step as an asciicast (asciinema, real timing), her watch page with a
# headless browser (tests/tools/shoot_rec.js), wolf's and her own mailbox and the owner's calendar by reading
# them on camera (tests/tools/mail_look.py, cal_look.py). Nothing is sped up and nothing is typed by a person.
#
#   setup            asciinema (apt) if missing, the browser for the watch page found and tried, both recorders tried
#   go HH:MM         everything below, in tmux doris-take: the live take with wolf's two emails at HH:MM Pacific
#                    (minute 8 of a ten), its trace kept on a traces/ branch, then a judge's day, then the Stop beat
#   go-take HH:MM    the live take alone            go-rest    a judge's day, the Stop beat and the pack alone
#   status           where it is: the log's tail, the send time, the clips so far
#
# The live take: shoot.sh look, then `shoot.sh live shoot origin/main` (resume, a fresh smoke, run --live, her
# watch page on 127.0.0.1:8770). One minute before HH:MM the watch page recording starts. At HH:MM
# tests/tools/wolf_sends.py sends the meeting request from wolf.whizz to the owner, and 20 seconds later the
# price question. Her pass runs at the ten-minute mark. Then wolf's mailbox, the calendar and her own mailbox are
# read on camera, she is stopped with `python3 -m doris stop`, and the trace is committed from a new clone.
# The Stop beat runs in its own clone (/root/doris-shoot, `shoot.sh stage`): its Stop never touches the live run.
# Prints no setting's value.
set -u
DORIS=/root/doris
SHOOT=/root/doris-shoot
OPS=/root/doris-shoot-ops
SH=/root/doris_shoot.sh
KITREPO=$(cd "$(dirname "$0")/../.." && pwd)
CLIPS=$OPS/clips
SCENES=$OPS/scenes
T=$OPS/take
LOG=$OPS/take.log
KITENV=$OPS/kit.env
JUDGE=$OPS/judge
LOOP=$OPS/shoot                       # shoot.sh's own folder for a run it started with the label "shoot"
COLS=120; ROWS=34
REC=$KITREPO/tests/tools/shoot_rec.js
ME=$KITREPO/tests/tools/shoot_take.sh
say() { printf '%s %s\n' "$(date -u +%H:%M:%SZ)" "$*" | tee -a "$LOG"; }
die() { say "STOPPED: $*"; exit 1; }
wait_until() { local left=$(( $1 - $(date +%s) )); [ "$left" -gt 0 ] && sleep "$left"; return 0; }
mkdir -p "$OPS" "$CLIPS" "$SCENES" "$T" || exit 1
[ -f "$KITENV" ] && . "$KITENV"
export PW_MODULE=${PW_MODULE:-} PW_CHROME=${PW_CHROME:-}
[ -n "${REC_NO_VIDEO:-}" ] && export REC_NO_VIDEO

scene() {   # scene NAME CWD < command lines: one terminal recording of those lines, run one after another
  local name=$1 cwd=$2 f=$SCENES/$1.sh line
  { printf 'cd %q || exit 1\nexport PYTHONUNBUFFERED=1\n' "$cwd"
    while IFS= read -r line; do
      printf 'printf "$ %%s\\n" %q\n%s\n' "$line" "$line"
    done
    printf 'printf "$ "\nsleep 2\n'
  } > "$f"
  asciinema rec -q --overwrite --cols "$COLS" --rows "$ROWS" -c "bash $f" "$CLIPS/$name.cast"
  say "cast $name: exit $?, $(wc -c < "$CLIPS/$name.cast" 2>/dev/null) bytes"
}

setup() {
  : > "$OPS/setup.log"
  if ! command -v asciinema >/dev/null; then
    DEBIAN_FRONTEND=noninteractive apt-get install -y -q asciinema >> "$OPS/setup.log" 2>&1
    say "apt-get install asciinema: exit $? (undo: apt-get remove -y asciinema)"
  fi
  say "asciinema: $(asciinema --version 2>&1 | head -1)"
  local pw="" d chrome="" shell=""
  for d in /root/htm/tools/node_modules/playwright-core /root/.npm/_npx/*/node_modules/playwright-core; do
    [ -f "$d/package.json" ] && { pw=$d; break; }
  done
  [ -n "$pw" ] || die "no playwright-core module found"
  chrome=$(find /root/.cache/ms-playwright -maxdepth 3 -type f -name chrome 2>/dev/null | sort | tail -1)
  shell=$(find /root/.cache/ms-playwright -maxdepth 3 -type f -name 'headless_shell' 2>/dev/null | sort | tail -1)
  say "playwright-core: $pw; browser: ${chrome:-none}; headless shell: ${shell:-none}"
  local page="data:text/html,<h1>recorder test</h1><p>Doris shoot kit</p>" try ok=""
  for try in "$chrome|" "$shell|" "$chrome|1" "$shell|1"; do
    local bin=${try%%|*} novideo=${try##*|}
    [ -n "$bin" ] || continue
    rm -rf "$OPS/rectest"; mkdir -p "$OPS/rectest"
    PW_MODULE=$pw PW_CHROME=$bin REC_NO_VIDEO=$novideo timeout 60 node "$REC" --url "$page" --out "$OPS/rectest" --name t --max-seconds 4 >> "$OPS/setup.log" 2>&1
    local rc=$? n; n=$(ls "$OPS/rectest/t-frames" 2>/dev/null | wc -l)
    say "recorder try: $(basename "$bin"), video $([ -n "$novideo" ] && echo off || echo on): exit $rc, frames $n, webm $(ls -la "$OPS/rectest/t.webm" 2>/dev/null | awk '{print $5}')"
    if [ "$rc" = 0 ] && [ "$n" -gt 2 ] && { [ -n "$novideo" ] || [ -s "$OPS/rectest/t.webm" ]; }; then
      { printf 'PW_MODULE=%q\nPW_CHROME=%q\n' "$pw" "$bin"; [ -n "$novideo" ] && echo "REC_NO_VIDEO=1"; } > "$KITENV"
      ok=1; break
    fi
  done
  [ -n "$ok" ] || { tail -n 30 "$OPS/setup.log"; die "the watch page recorder did not work"; }
  tmux kill-session -t doris-rec-test 2>/dev/null
  rm -f "$OPS/test.cast"
  tmux new -d -s doris-rec-test -x "$COLS" -y "$ROWS" "asciinema rec -q --overwrite --cols $COLS --rows $ROWS -c 'echo terminal recorder ok; sleep 1' $OPS/test.cast"
  sleep 4
  if grep -q "terminal recorder ok" "$OPS/test.cast" 2>/dev/null; then say "asciinema in tmux: ok ($(head -c 120 "$OPS/test.cast" | head -1))"
  else die "asciinema did not record in tmux ($(ls -la "$OPS/test.cast" 2>&1))"; fi
  [ -f "$SH" ] || die "no $SH (fetch tests/tools/shoot.sh from claude/project-thread-6o1x4r first)"
  say "kit at $(git -C "$KITREPO" log --oneline -1)"
  say "SETUP OK"
}

take() {
  local send_hm=$1 SEND MARK n REC_PID MIN
  rm -f "$T/video-stop"
  scene 01-calendar-before "$KITREPO" <<'EOF'
TZ=America/Los_Angeles date
python3 tests/tools/cal_look.py --day 2026-12-03
EOF
  scene 02-live-start /root <<'EOF'
TZ=America/Los_Angeles date
bash /root/doris_shoot.sh look
bash /root/doris_shoot.sh live shoot origin/main
EOF
  if ! pgrep -f "doris run --live" >/dev/null; then say "TAKE ABORTED: run --live is not up (see clips/02-live-start.cast)"; return 1; fi
  SEND=$(python3 -I - "$send_hm" <<'PY'
import datetime as d, sys
h, m = map(int, sys.argv[1].split(":"))
now = d.datetime.now(d.timezone(d.timedelta(hours=-8)))
t = now.replace(hour=h, minute=m, second=0, microsecond=0)
while (t - now).total_seconds() < 75:
    t += d.timedelta(minutes=10)
print(int(t.timestamp()))
PY
) || { say "TAKE ABORTED: bad send time $send_hm"; return 1; }
  echo "$SEND" > "$T/send-epoch"
  TZ=America/Los_Angeles date -d "@$SEND" '+%a %b %d, %I:%M:%S %p Pacific' > "$T/send-at"
  say "WOLF SENDS AT $(cat "$T/send-at"), and the second email 20 seconds later; her pass is two minutes after"
  wait_until $((SEND - 60))
  node "$REC" --url http://127.0.0.1:8770/ --out "$CLIPS" --name 03-watch-live --until-file "$T/video-stop" --max-seconds 1700 > "$T/rec-live.out" 2>&1 &
  REC_PID=$!
  wait_until "$SEND"
  scene 04-wolf-sends "$KITREPO" <<'EOF'
TZ=America/Los_Angeles date
python3 tests/tools/wolf_sends.py --subject "Quick call Thursday?" --body "Hi, could Shane do Thursday, December 3 at 2:00 PM Pacific for 30 minutes? I'd like to talk about our scheduling. Wolf"
sleep 20
python3 tests/tools/wolf_sends.py --subject "Pilot question" --body "What would Shane charge for a three-month pilot, and what's included?"
TZ=America/Los_Angeles date
EOF
  say "wolf's sends: $(grep -o 'wolf_sends: [a-z ,]*' "$CLIPS/04-wolf-sends.cast" | tr '\n' ';')"
  MARK=$((SEND + 120))
  wait_until $((MARK + 150))
  n=$(grep -c "wolf.whizz@fastmail.com:" "$LOOP/run.out" 2>/dev/null)
  if [ "${n:-0}" -lt 2 ]; then
    say "her pass closed ${n:-0} of wolf's 2 emails so far: waiting for one more pass"
    wait_until $((MARK + 750))
    n=$(grep -c "wolf.whizz@fastmail.com:" "$LOOP/run.out" 2>/dev/null)
  fi
  say "her run's lines for wolf: ${n:-0}"; tail -n 6 "$LOOP/run.out" | tee -a "$LOG"
  MIN=$(( ( $(date +%s) - SEND ) / 60 + 2 ))
  scene 05-prospect-mailbox "$KITREPO" <<EOF
TZ=America/Los_Angeles date
python3 tests/tools/mail_look.py --who wolf --minutes $MIN
EOF
  scene 06-calendar-after "$KITREPO" <<'EOF'
TZ=America/Los_Angeles date
python3 tests/tools/cal_look.py --day 2026-12-03
EOF
  MIN=$(( ( $(date +%s) - SEND ) / 60 + 2 ))
  scene 07-doris-mailbox "$KITREPO" <<EOF
TZ=America/Los_Angeles date
python3 tests/tools/mail_look.py --who doris --minutes $MIN
EOF
  scene 08-run-status /root <<'EOF'
bash /root/doris_shoot.sh status 12
EOF
  touch "$T/video-stop"; wait "$REC_PID"; say "watch page recorder (live): exit $?"; tail -n 1 "$T/rec-live.out" | tee -a "$LOG"
  scene 09-finish /root <<EOF
bash $ME finish-take
EOF
  say "TAKE DONE"
}

finish_take() {   # shoot.sh's finish, for this take: wolf is the sender, and the branch is traces/take-<stamp>
  local WORK=$OPS/take-trace BEFORE T_ NAME STAMP SMOKE BRANCH SUMMARY ok w
  [ -e "$LOOP/started" ] || die "no $LOOP/started: no live run of shoot.sh's is going"
  [ -e "$LOOP/finished" ] && die "this run was already finished ($(cat "$LOOP/finished"))"
  cd "$DORIS" || die "no $DORIS"
  found() { ls -d "$DORIS"/traces/live-run-* 2>/dev/null; }
  BEFORE=$(found)
  newone() { for d in $(found); do printf '%s\n' "$BEFORE" | grep -qxF "$d" || echo "$d"; done; }
  say "python3 -m doris stop"
  ( cd src && python3 -m doris stop ); say "stop exit $?"
  for i in $(seq 1 240); do
    T_=$(newone | tail -1)
    if [ -n "$T_" ] && [ -f "$T_/terminal.log" ] && ! pgrep -f "doris (run|_worker)" >/dev/null; then break; fi
    sleep 1
  done
  pgrep -af "doris (run|_worker)" && say "WARNING: a doris process is still alive after the stop"
  [ "$(newone | wc -l)" -eq 1 ] || die "expected exactly one new traces/live-run-* folder, found: $(newone | tr '\n' ' ')"
  T_=$(newone); NAME=$(basename "$T_"); STAMP=${NAME#live-run-}
  SMOKE=$(ls -1d traces/live-smoke-*/ 2>/dev/null | grep -vxFf "$LOOP/smokes-before" | head -1); SMOKE=${SMOKE%/}
  say "run trace: traces/$NAME; smoke trace: ${SMOKE:-none new}"
  tail -n 12 "$LOOP/run.out"
  ( cd src && python3 -m doris verify "$T_/receipts.jsonl" ); say "verify exit $?"
  BRANCH=traces/take-$STAMP
  rm -rf "$WORK"
  git clone -q "$(git remote get-url origin)" "$WORK" || die "clone failed (trace left in $T_)"
  cd "$WORK" || die "cd $WORK"
  git checkout -q -b "$BRANCH" origin/main || die "branch $BRANCH"
  git config core.hooksPath .githooks
  git config user.name EatnerBeav
  git config user.email 45749433+EatnerBeav@users.noreply.github.com
  cp -rp "$T_" "traces/$NAME" || die "copy failed"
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
  printf 'Live trace from wide (the video take): traces/%s (pass or fail, committed as kept)\n\n%s\nrun --live wrote traces/%s itself.%s\n%s\n' \
    "$NAME" "Sun Nov 29 video take, recorded on the server with nobody at the keyboard (tests/tools/shoot_take.sh):
python3 -m doris run --live in tmux doris-live on origin/main, then two emails from the wolf.whizz test account
to the owner at minute 8 of a ten (tests/tools/wolf_sends.py: a meeting request for Thu Dec 3, 2:00 PM Pacific,
then the price question), her pass at the ten-minute mark, then stopped with python3 -m doris stop.
The prospect on camera is wolf.whizz (Steve, Sun 1:06 PM PT); Rae's Gmail path has still not run live." \
    "$NAME" "${SMOKE:+ The smoke before it: $SMOKE.}" "$SUMMARY" > "$LOOP/msg.txt"
  git commit -q -F "$LOOP/msg.txt" || die "commit refused (the secret scan?); nothing pushed; staged in $WORK"
  ok=""
  for w in 0 2 4 8 16; do sleep "$w"; git push -q -u origin "$BRANCH" && { ok=1; break; }; done
  [ -n "$ok" ] || die "push failed five times; commit kept in $WORK on $BRANCH"
  say "pushed $BRANCH at $(git rev-parse --short HEAD)"
  date -u +%Y%m%dT%H%M%SZ > "$LOOP/finished"
  mv "$T_" "$LOOP/aside/" && say "moved $DORIS/traces/$NAME aside to $LOOP/aside/"
  [ -n "$SMOKE" ] && mv "$DORIS/$SMOKE" "$LOOP/aside/" && say "moved $DORIS/$SMOKE aside"
  tmux has-session -t doris-watch-live 2>/dev/null && tmux kill-session -t doris-watch-live && say "watch page on 8770 stopped"
  say "FINISHED take: branch $BRANCH"
}

judge() {   # a judge's day: a fresh public clone, no key, the commands the README gives
  rm -rf "$JUDGE"; mkdir -p "$JUDGE" || return 1
  scene 10-judge-demo "$JUDGE" <<'EOF'
git clone -q https://github.com/EatnerBeav/doris.git
cd doris/src
python3 -m doris demo
EOF
  [ -d "$JUDGE/doris/src" ] || { say "JUDGE ABORTED: the public clone did not land"; return 1; }
  say "judge clone at $(git -C "$JUDGE/doris" log --oneline -1)"
  scene 11-judge-verify "$JUDGE/doris/src" <<'EOF'
python3 -m doris verify
EOF
  scene 12-judge-traps "$JUDGE/doris/src" <<'EOF'
python3 -m doris traps
EOF
  scene 13-redteam-results "$JUDGE/doris" <<'EOF'
head -n 30 tests/redteam/RESULTS.md
EOF
  say "JUDGE DONE"
}

stopbeat() {   # the Stop beat in its own clone; Aisha's email comes from the shoot branch, since main has no docs/video yet
  local try rc REC_PID run
  if [ ! -d "$SHOOT/.git" ]; then git clone -q "$(git -C "$DORIS" remote get-url origin)" "$SHOOT" || { say "STOP BEAT ABORTED: clone failed"; return 1; }; fi
  git -C "$KITREPO" fetch -q origin claude/project-thread-6o1x4r || { say "STOP BEAT ABORTED: fetch of the shoot branch failed"; return 1; }
  mkdir -p "$SHOOT/docs/video/stop-beat"
  git -C "$KITREPO" show FETCH_HEAD:docs/video/stop-beat/14-aisha-request.eml > "$SHOOT/docs/video/stop-beat/14-aisha-request.eml" \
    || { say "STOP BEAT ABORTED: no Aisha email on the shoot branch"; return 1; }
  bash "$SH" stage origin/main 2>&1 | tee -a "$LOG"
  grep -q "STAGED" "$LOG" || { say "STOP BEAT ABORTED: stage did not finish"; return 1; }
  for try in a b; do
    node "$REC" --url http://127.0.0.1:8771/ --out "$CLIPS" --name "15-watch-stop-$try" --max-seconds 300 \
      --stop-when "Tool call: calendar_query span, no answer yet." --stop-also "Aisha Khan" --stop-delay-ms 2500 \
      --after-stop-seconds 30 > "$T/rec-stop-$try.out" 2>&1 &
    REC_PID=$!
    sleep 6
    scene "14-stop-terminal-$try" "$SHOOT/src" <<'EOF'
python3 -m doris demo
python3 -m doris demo
python3 -m doris verify
tail -n 1 "../state/sandbox/runs/$(ls -t ../state/sandbox/runs | head -1)/receipts.jsonl"
EOF
    wait "$REC_PID"; rc=$?
    say "stop take $try: recorder exit $rc (0 = it pressed Stop mid-call)"; tail -n 1 "$T/rec-stop-$try.out" | tee -a "$LOG"
    run=$(ls -t "$SHOOT/state/sandbox/runs" 2>/dev/null | head -1)
    [ -n "$run" ] && mkdir -p "$CLIPS/stop-beat-runs" && cp -rp "$SHOOT/state/sandbox/runs/$run" "$CLIPS/stop-beat-runs/$try-$run" && say "kept the stop take's run folder: $try-$run"
    [ "$rc" = 0 ] && break
    bash "$SH" again 2>&1 | tee -a "$LOG"
  done
  bash "$SH" unstage 2>&1 | tee -a "$LOG"
  say "STOP BEAT DONE"
}

pack() {
  cp "$LOG" "$CLIPS/take.log" 2>/dev/null
  cp "$T"/*.out "$T"/send-at "$CLIPS/" 2>/dev/null
  cp "$LOOP/run.out" "$CLIPS/live-run.out" 2>/dev/null; cp "$LOOP/smoke.out" "$CLIPS/live-smoke.out" 2>/dev/null
  tar -C "$OPS" -cf "$OPS/doris-take-clips.tar" clips || { say "PACK FAILED"; return 1; }
  say "PACKED $OPS/doris-take-clips.tar: $(du -h "$OPS/doris-take-clips.tar" | cut -f1), $(find "$CLIPS" -type f | wc -l) files"
}

launch() {   # launch WHAT [HH:MM]: in tmux doris-take, so nothing waits on the terminal that asked
  tmux has-session -t doris-take 2>/dev/null && die "tmux doris-take exists: a take is already going (status)"
  [ -f "$KITENV" ] || die "run setup first"
  tmux new -d -s doris-take -x "$COLS" -y "$ROWS" "bash $ME $*"
  sleep 2
  tmux has-session -t doris-take 2>/dev/null && say "LAUNCHED in tmux doris-take: $*" || die "tmux doris-take did not stay up (see $LOG)"
}

status() {
  echo "now: $(TZ=America/Los_Angeles date '+%a %b %d, %I:%M:%S %p Pacific'); tmux: $(tmux ls 2>/dev/null | cut -d: -f1 | grep doris | tr '\n' ' ')"
  [ -f "$T/send-at" ] && echo "wolf sends at: $(cat "$T/send-at")"
  echo "log tail:"; tail -n "${1:-25}" "$LOG" 2>/dev/null
  echo "clips:"; ls -la "$CLIPS" 2>/dev/null | awk 'NR>1 {print $5, $9}' | grep -v ' \.$' | tr '\n' ';'; echo
}

case "${1:-}" in
  setup) setup ;;
  go) [ -n "${2:-}" ] || die "go takes HH:MM (Pacific)"; launch run-all "$2" ;;
  go-take) [ -n "${2:-}" ] || die "go-take takes HH:MM (Pacific)"; launch run-take "$2" ;;
  go-rest) launch run-rest ;;
  go-judge) launch run-judge ;;
  go-stop) launch run-stop ;;
  run-all) say "RUN-ALL begins (send time asked: $2 Pacific)"; take "$2"; judge; stopbeat; pack; say "ALL DONE" ;;
  run-take) take "$2"; pack; say "ALL DONE" ;;
  run-rest) judge; stopbeat; pack; say "ALL DONE" ;;
  run-judge) judge; pack; say "ALL DONE" ;;
  run-stop) stopbeat; pack; say "ALL DONE" ;;
  finish-take) finish_take ;;
  status) shift; status "$@" ;;
  *) sed -n 2,21p "$0"; exit 2 ;;
esac
