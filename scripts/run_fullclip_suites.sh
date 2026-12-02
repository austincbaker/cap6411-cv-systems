#!/bin/bash
# Replay each long clip (thumbs_mov_1..6) end to end under gated 0.5 s and fixed 2 s on the
# MacBook, plugged in, one suite per clip under runs/fullclips-<date>/. Fixed 4/8/16/20 s
# quality comes later from subsampling the fixed-2 s request logs.
#   python3 -c 'import os,sys; os.setsid(); os.execvp("bash", ["bash"] + sys.argv[1:])' \
#     scripts/run_fullclip_suites.sh </dev/null >/dev/null 2>&1 &
set -u
cd "$(dirname "$0")/.." || exit 2
export PATH="/opt/homebrew/bin:$HOME/.local/bin:/usr/sbin:/usr/bin:/bin:/sbin:$PATH"
OUT="${OUT:-runs/fullclips-$(date +%Y%m%d-%H%M)}"
mkdir -p "$OUT"
exec >>"$OUT/driver.log" 2>&1
log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*"; }
caffeinate -dims -w $$ &
log "driver start, out $OUT, $(pmset -g batt | tail -1)"
# Wait (up to 90 min) for the browser downloads of thumbs_mov_2..6 to finish, then move them in.
for _ in $(seq 540); do
  ls "$HOME"/Downloads/*.crdownload >/dev/null 2>&1 || break
  sleep 10
done
for i in 2 3 4 5 6; do
  f="$HOME/Downloads/thumbs_mov_$i.mov"
  [ -f "data/videos/thumbs_mov_$i.mov" ] || { [ -f "$f" ] && mv "$f" data/videos/ && log "moved thumbs_mov_$i.mov in"; }
done
log "clips: $(ls data/videos | grep thumbs_mov | tr '\n' ' ')"
for i in 1 2 3 4 5 6; do
  cfg="configs/fullclips/thumbs_mov_$i.json"
  [ -f "data/videos/thumbs_mov_$i.mov" ] || { log "missing thumbs_mov_$i.mov, skipping"; continue; }
  suite="$OUT/thumbs_mov_$i"
  log "clip $i start"
  .venv/bin/python scripts/energy_suite.py run --config "$cfg" --resume "$suite" \
    --only idle full_clip --allow-ac --no-sudo-prompt --duration-s 180 \
    </dev/null >>"$OUT/suite_$i.log" 2>&1
  log "clip $i exit $?"
done
log "driver done"
