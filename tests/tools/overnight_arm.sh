#!/usr/bin/env bash
# Copied out of this branch to /root/doris_overnight_arm.sh on our server and run from there.
# The overnight run's start, on a timer on the server itself (Shane, Sat Nov 28 2026, 4:32 PM PT):
# the afternoon's rehearsal stalled for an hour because one step waited on a permission prompt on
# a PC. One paste arms this; from then on nothing waits on anyone. At the set time a tmux session
# on the server runs the handoff's go (handoffs/overnight-run-pr31.md) with the local CLI:
# `python3 -m doris resume`, then `tmux new -d -s doris-night 'bash tests/tools/overnight.sh'`,
# which starts her live run and the test sender's drip, both on the server.
#
#   bash /root/doris_overnight_arm.sh dryrun [COMMIT]  the same path now, on the sandbox, in a scratch clone:
#        a halt put down, the timer armed under a minute out, it fires on its own, resume, tmux, a
#        two-minute sandbox night (overnight.sh's own dry run). Prints DRY RUN PASS or FAIL. Changes
#        nothing in /root/doris; refuses while any doris run is alive on the box.
#   bash /root/doris_overnight_arm.sh arm COMMIT       check out COMMIT in /root/doris now, record the halt in
#        force, start the timer (tmux doris-arm) for 8:00 PM Pacific (a minute from now if that has passed)
#   bash /root/doris_overnight_arm.sh status           look only
#   bash /root/doris_overnight_arm.sh disarm           call it off: the timer ends, her halt stays as it is
#
# The kill switch stays a person's. The timer clears only the halt it was shown when it was armed:
# at the set time a new or changed HALT, a STOP file, a doris run alive, another commit, a changed
# tracked file or a resume that is refused each mean NOT STARTED, said in the log, nothing resumed.
# A night that does not start after the resume gets the halt put back (`python3 -m doris stop`).
# A second `stop` while she is already halted changes nothing on disk: call the night off with disarm.
# Prints no setting's value.
set -u
SELF=$(cd "$(dirname "$0")" && pwd)/$(basename "$0")
DORIS=${DORIS_DIR:-/root/doris}
ARM=${ARM_DIR:-/root/doris-arm}
SESSION=${ARM_SESSION:-doris-arm}
NIGHT_SESSION=${NIGHT_SESSION:-doris-night}
NIGHT_BASE=${NIGHT_BASE:-/root}                    # the night folder is $NIGHT_BASE/doris-night-<stamp>
START_UTC=${START_UTC:-2026-11-29T04:00:00Z}       # 8:00 PM Pacific, Sat Nov 28
LATEST_UTC=${LATEST_UTC:-2026-11-29T07:00:00Z}     # 11:00 PM Pacific: later, the night would end after 9 AM Sunday
NIGHT_ENV=${NIGHT_ENV:-}                           # the dry run's knobs for overnight.sh; empty for the night
REQUIRE_LIVE=${REQUIRE_LIVE:-1}                    # 0 in the dry run: a scratch clone has no live ledger
START_WATCH_S=${START_WATCH_S:-900}                # how long the timer watches the night come up
PY=${PYTHON:-python3}
LOG=$ARM/arm.log
RUNS='doris (run|_worker)'

utc() { date -u +%Y-%m-%dT%H:%M:%SZ; }
stamp() { date -u +%Y%m%dT%H%M%SZ; }
at_utc() { date -u -d "@$1" +%Y-%m-%dT%H:%M:%SZ; }
at_pacific() { date -u -d "@$(($1 - 28800))" '+%a %b %d %I:%M:%S %p Pacific'; }   # PST, no zone database
say() { if [ -d "$ARM" ]; then printf '%s %s\n' "$(utc)" "$*" | tee -a "$LOG"; else printf '%s %s\n' "$(utc)" "$*"; fi; }
die() { say "STOPPED: $*"; exit 1; }
alive() { pgrep -f "$RUNS" >/dev/null; }
alive_list() { pgrep -af "$RUNS" | cut -c1-120 | tr '\n' ';'; }
has_session() { tmux has-session -t "=$1" 2>/dev/null; }

halt_state() {   # one line: each mode's HALT as it is written (or none), then every STOP file there
  local m f out=""
  for m in live sandbox; do
    f=$DORIS/state/$m/HALT
    if [ -e "$f" ] || [ -L "$f" ]; then out="$out$m=$(tr -d '\n' <"$f" 2>/dev/null || echo unreadable); "
    else out="$out$m=none; "; fi
  done
  for f in "$DORIS/state/live/STOP" "$DORIS/state/sandbox/STOP" "$DORIS/STOP"; do
    if [ -e "$f" ] || [ -L "$f" ]; then out="${out}STOP file $f; "; fi
  done
  printf '%s' "$out"
}

arm() {
  local commit=${1:-} sha now start latest fire halt
  [ -n "$commit" ] || die "arm takes the commit the night runs on, as in: arm cda4484"
  [ -e "$ARM/armed" ] && die "already armed (see status): disarm first"
  [ -e "$ARM/firing" ] && die "$ARM/firing exists: the timer is starting the night now (see status)"
  has_session "$SESSION" && die "tmux $SESSION exists"
  has_session "$NIGHT_SESSION" && die "tmux $NIGHT_SESSION exists: a night is going"
  alive && die "a doris run or worker is alive ($(alive_list)): arm once she is stopped"
  cd "$DORIS" || die "no $DORIS"
  [ -z "$(git status --porcelain --untracked-files=no)" ] || die "tracked files changed in $DORIS"
  sha=$(git rev-parse -q --verify "$commit^{commit}") || die "no commit $commit in $DORIS (git fetch origin main first)"
  git cat-file -e "$sha:tests/tools/overnight.sh" 2>/dev/null || die "$commit has no tests/tools/overnight.sh"
  [ "$REQUIRE_LIVE" != 1 ] || [ -f state/live/ledger.sqlite ] || die "no live ledger in $DORIS/state/live"
  halt=$(halt_state)
  case "$halt" in *"STOP file"*) die "a STOP file is in force ($halt): resume would be refused; a person deletes it first" ;; esac
  now=$(date +%s)
  start=$(date -u -d "$START_UTC" +%s) || die "START_UTC $START_UTC is not a time"
  latest=$(date -u -d "$LATEST_UTC" +%s) || die "LATEST_UTC $LATEST_UTC is not a time"
  [ "$now" -lt "$latest" ] || die "it is past $LATEST_UTC ($(at_pacific "$latest")): too late for a ten-hour night; not armed"
  fire=$start
  [ "$now" -lt "$start" ] || fire=$((now + 60))
  if [ "$(git rev-parse HEAD)" != "$sha" ]; then
    git checkout -q --detach "$sha" || die "checkout of $sha refused (an untracked trace folder that commit also holds? move it aside)"
  fi
  mkdir -p "$ARM" || die "cannot make $ARM"
  {
    printf 'FIRE=%q\n' "$fire"
    printf 'SHA=%q\n' "$sha"
    printf 'HALT_AT_ARM=%q\n' "$halt"
    printf 'DORIS=%q\nSESSION=%q\nNIGHT_SESSION=%q\nNIGHT_BASE=%q\nNIGHT_ENV=%q\nSTART_WATCH_S=%q\nPY=%q\n' \
      "$DORIS" "$SESSION" "$NIGHT_SESSION" "$NIGHT_BASE" "$NIGHT_ENV" "$START_WATCH_S" "$PY"
  } >"$ARM/armed.tmp" && mv "$ARM/armed.tmp" "$ARM/armed" || die "cannot write $ARM/armed"
  tmux new -d -s "$SESSION" "ARM_DIR=$(printf %q "$ARM") bash $(printf %q "$SELF") _wait" \
    || { mv "$ARM/armed" "$ARM/not-armed-$(stamp)"; die "tmux would not start the timer"; }
  sleep 2
  has_session "$SESSION" || { mv "$ARM/armed" "$ARM/not-armed-$(stamp)" 2>/dev/null; die "the timer did not stay up (see $LOG)"; }
  say "ARMED: the night starts by itself at $(at_utc "$fire") ($(at_pacific "$fire")), in $(((fire - now) / 60)) min, on $(git log --oneline -1 "$sha" | cut -c1-90)"
  say "the halt it will clear: $halt"
  say "timer: tmux $SESSION on this server; log $LOG; call it off with: bash $SELF disarm"
}

wait_and_fire() {   # the timer itself, inside tmux $SESSION
  [ -f "$ARM/armed" ] || { say "no $ARM/armed: nothing to wait for"; exit 1; }
  . "$ARM/armed"
  say "timer up (pid $$): waiting for $(at_utc "$FIRE") ($(at_pacific "$FIRE"))"
  while [ "$(date +%s)" -lt "$FIRE" ]; do
    [ -f "$ARM/armed" ] || { say "disarmed: the timer ends, nothing was started"; exit 0; }
    sleep 5
  done
  mv "$ARM/armed" "$ARM/firing" 2>/dev/null || { say "disarmed at the last moment: nothing was started"; exit 0; }
  say "the set time has come ($(at_pacific "$(date +%s)")): checking, then the go"
  fire
}

not_started() { say "NOT STARTED: $*"; mv "$ARM/firing" "$ARM/not-started-$(stamp)"; exit 1; }

fire() {
  local why="" halt out code night seen f
  cd "$DORIS" 2>/dev/null || not_started "no $DORIS"
  halt=$(halt_state)
  if alive; then why="a doris run or worker is alive: $(alive_list)"
  elif has_session "$NIGHT_SESSION"; then why="tmux $NIGHT_SESSION exists: a night is already going"
  elif [ "$(git rev-parse HEAD)" != "$SHA" ]; then why="the checkout is at $(git rev-parse --short HEAD), not the commit it was armed on ($(printf %s "$SHA" | cut -c1-7))"
  elif [ -n "$(git status --porcelain --untracked-files=no)" ]; then why="tracked files changed in $DORIS"
  elif [ "$halt" != "$HALT_AT_ARM" ]; then why="the halt is not the one shown at arming (a stop or a resume since): was [$HALT_AT_ARM] is [$halt]"
  fi
  [ -z "$why" ] || not_started "$why. Nothing was resumed."
  if [ -f state/live/ledger.sqlite ]; then   # her live ledger as it stands before the night, kept aside (no run is alive)
    mkdir -p "$ARM/aside"
    for f in state/live/ledger.sqlite*; do cp -p "$f" "$ARM/aside/$(basename "$f").before-night-$(stamp)" || not_started "the ledger copy failed. Nothing was resumed."; done
    say "live ledger copied aside to $ARM/aside/ ($(sha256sum state/live/ledger.sqlite | cut -c1-16))"
  fi
  out=$(cd src && "$PY" -m doris resume 2>&1); code=$?
  say "resume exit $code: $(printf '%s' "$out" | tr '\n' ' ')"
  [ "$code" = 0 ] || not_started "resume was refused; the halt is as she left it"
  night=$NIGHT_BASE/doris-night-$(stamp)
  printf '%s\n' "$night" >"$ARM/night"
  if ! tmux new -d -s "$NIGHT_SESSION" -c "$DORIS" "env NIGHT_DIR=$night $NIGHT_ENV bash tests/tools/overnight.sh"; then
    say "halt put back: $(cd src && "$PY" -m doris stop 2>&1 | tr '\n' ' ')"
    not_started "tmux would not start $NIGHT_SESSION"
  fi
  mv "$ARM/firing" "$ARM/fired-$(stamp)"
  say "GO GIVEN: tmux $NIGHT_SESSION runs tests/tools/overnight.sh on $(printf %s "$SHA" | cut -c1-7); night folder $night"
  seen=0
  while [ "$seen" -lt "$START_WATCH_S" ]; do   # watch her come up: the gate, the smoke, then run 1
    sleep 10; seen=$((seen + 10))
    if grep -q "NOT STARTED" "$night/night.log" 2>/dev/null; then
      say "THE NIGHT DID NOT START: $(grep "NOT STARTED" "$night/night.log" | tail -1)"
      if alive; then say "a doris run is alive all the same ($(alive_list)): left as it is"
      else say "halt put back: $(cd src && "$PY" -m doris stop 2>&1 | tr '\n' ' ')"; fi
      exit 1
    fi
    if grep -Eq "run-1: pid [0-9]+" "$night/night.log" 2>/dev/null; then
      say "STARTED: $(grep -E "run-1: pid" "$night/night.log" | tail -1 | cut -d' ' -f2-); $(grep -E "drip: pid" "$night/night.log" | tail -1 | cut -d' ' -f2-)"
      say "the night is on its own now: tail -f $night/night.log"
      exit 0
    fi
  done
  say "NOT CONFIRMED after ${START_WATCH_S}s: no 'run-1: pid' line in $night/night.log yet; left as it is. Last lines: $(tail -3 "$night/night.log" 2>/dev/null | tr '\n' ' ')"
  exit 1
}

status() {
  local now night
  now=$(date +%s)
  say "now $(at_pacific "$now")"
  if [ -f "$ARM/armed" ]; then
    ( . "$ARM/armed"; say "ARMED: fires at $(at_utc "$FIRE") ($(at_pacific "$FIRE")), in $(((FIRE - now) / 60)) min, on commit $(printf %s "$SHA" | cut -c1-7); halt at arming: $HALT_AT_ARM" )
    has_session "$SESSION" || say "WARNING: armed but tmux $SESSION is gone: the timer is NOT running (disarm, then arm again)"
  elif [ -f "$ARM/firing" ]; then say "FIRING: the timer is starting the night now"
  else say "not armed. Markers in $ARM: $(ls "$ARM" 2>/dev/null | grep -Ev '^(arm.log|aside|night)$' | tr '\n' ' ')"
  fi
  say "tmux: $(tmux ls 2>/dev/null | cut -d: -f1 | tr '\n' ' '); doris runs alive: $(pgrep -f "$RUNS" | wc -l)"
  say "checkout: $(git -C "$DORIS" log --oneline -1 2>&1 | cut -c1-90); tracked changes: $(git -C "$DORIS" status --porcelain --untracked-files=no 2>/dev/null | wc -l)"
  say "halt now: $(halt_state)"
  [ -f "$LOG" ] && { echo "--- $LOG (last 12 lines before this status)"; grep -v ' now \| tmux: \| checkout: \| halt now: ' "$LOG" | tail -n 12; }
  night=$(cat "$ARM/night" 2>/dev/null)
  [ -n "$night" ] && [ -f "$night/night.log" ] && { echo "--- $night/night.log (last 15 lines)"; tail -n 15 "$night/night.log"; }
  return 0
}

disarm() {
  if [ -f "$ARM/armed" ]; then
    mv "$ARM/armed" "$ARM/disarmed-$(stamp)" || die "could not move $ARM/armed"
    sleep 6   # the timer sees the marker gone and ends by itself
    has_session "$SESSION" && tmux kill-session -t "=$SESSION"
    say "DISARMED: the night will not start by itself. Her halt is as it was: $(halt_state)"
  elif [ -f "$ARM/firing" ] || ls "$ARM"/fired-* >/dev/null 2>&1; then
    say "not armed: the timer has fired. To stop a night that is going: cd $DORIS/src && python3 -m doris stop"
  else
    say "not armed: nothing to call off"
  fi
}

dryrun() {
  local commit=${1:-HEAD} sha d now t night ok=1 waited=0
  alive && die "a doris run or worker is alive on this box ($(alive_list)): the dry run's sandbox night would be refused"
  has_session doris-arm-dry && die "tmux doris-arm-dry exists: a dry run is going"
  sha=$(git -C "$DORIS" rev-parse -q --verify "$commit^{commit}") || die "no commit $commit in $DORIS"
  d=$(mktemp -d "${DRY_BASE:-/root}/doris-arm-dry.XXXXXX") || die "no scratch folder"
  git clone -q "$DORIS" "$d/doris" && git -C "$d/doris" checkout -q --detach "$sha" || die "scratch clone failed"
  echo "$(utc) dry run in $d on $(git -C "$d/doris" log --oneline -1 | cut -c1-90)"
  echo "$(utc) a halt to clear, as tonight: $(cd "$d/doris/src" && "$PY" -m doris stop 2>&1 | cut -c1-70)"
  now=$(date +%s); t=$((now + 40))
  DORIS_DIR=$d/doris ARM_DIR=$d/arm ARM_SESSION=doris-arm-dry NIGHT_SESSION=doris-night-dry NIGHT_BASE=$d \
    START_UTC=$(at_utc "$t") LATEST_UTC=$(at_utc $((t + 3600))) REQUIRE_LIVE=0 START_WATCH_S=300 \
    NIGHT_ENV="OVERNIGHT_MODE=sandbox RESTART_AFTER_S=${DRY_RESTART_S:-45} STOP_AFTER_S=${DRY_STOP_S:-100}" \
    bash "$SELF" arm "$sha" || die "the dry run could not be armed"
  echo "$(utc) hands off now: the timer, the go and the two-minute sandbox night run by themselves (about four minutes)"
  while [ "$waited" -lt 600 ]; do
    sleep 10; waited=$((waited + 10))
    night=$(cat "$d/arm/night" 2>/dev/null)
    grep -q "NOT STARTED" "$d/arm/arm.log" 2>/dev/null && break
    [ -n "$night" ] && grep -Eq "not committed \(COMMIT=0\)|NOT STARTED" "$night/night.log" 2>/dev/null && break
  done
  sleep 3
  echo "--- the timer's log"; cat "$d/arm/arm.log"
  echo "--- the dry night's log"; [ -n "$night" ] && grep -v "^  \|^$" "$night/night.log" | cut -c1-200 | tail -n 30
  check() { if eval "$2"; then echo "  ok    $1"; else echo "  FAIL  $1"; ok=0; fi; }
  echo "--- checks"
  check "the timer fired by itself, at or within 10 s after the set time" \
    '[ -f "$d/arm/arm.log" ] && fired=$(grep -m1 "the set time has come" "$d/arm/arm.log" | cut -d" " -f1) && [ -n "$fired" ] && lag=$(( $(date -u -d "$fired" +%s) - t )) && [ "$lag" -ge 0 ] && [ "$lag" -le 10 ]'
  check "resume cleared the halt (exit 0)" 'grep -q "resume exit 0: .*Resumed" "$d/arm/arm.log"'
  check "tmux started overnight.sh and run 1 came up" 'grep -q "STARTED: run-1: pid [0-9]" "$d/arm/arm.log"'
  check "the forced restart happened and run 2 came up" '[ -n "$night" ] && grep -q "forced restart: kill -9" "$night/night.log" && grep -Eq "run-2: pid [0-9]+" "$night/night.log"'
  check "the drip's own sandbox rehearsal passed (the night's first gate)" '[ -n "$night" ] && grep -q "drip rehearsal passed" "$night/night.log"'
  check "the morning stop landed, run 2 ended and the traces were kept" '[ -n "$night" ] && grep -q "morning: Stopped" "$night/night.log" && grep -q "run 2 ended" "$night/night.log" && grep -q "^KEEP " "$night/night.log" && grep -q "kept (exit" "$night/night.log"'
  check "nothing is left running (no doris run, no dry tmux session)" '! alive && ! has_session doris-arm-dry && ! has_session doris-night-dry'
  check "/root/doris was not touched (same commit, same halt files)" '[ "$(git -C "$DORIS" rev-parse HEAD)" = "$DORIS_HEAD_BEFORE" ] && [ "$(halt_state)" = "$DORIS_HALT_BEFORE" ]'
  echo "  note  the dry night grades itself fail on 'the drip finished its plan': overnight.sh's sandbox dry run sends no drip (0 emails), by design"
  if [ "$ok" = 1 ]; then echo "$(utc) DRY RUN PASS (scratch kept in $d)"; else echo "$(utc) DRY RUN FAIL (scratch kept in $d)"; return 1; fi
}

case "${1:-}" in
  arm) shift; arm "${1:-}" ;;
  dryrun) shift; DORIS_HEAD_BEFORE=$(git -C "$DORIS" rev-parse HEAD 2>/dev/null); DORIS_HALT_BEFORE=$(halt_state); dryrun "${1:-HEAD}" ;;
  status) status ;;
  disarm) disarm ;;
  _wait) wait_and_fire ;;
  *) echo "usage: $0 dryrun [COMMIT] | arm COMMIT | status | disarm"; exit 2 ;;
esac
