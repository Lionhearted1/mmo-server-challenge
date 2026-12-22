#!/bin/sh
# Same flags as the submission's run.sh (the path the holds validate).
# Game server on localhost only (UDP GAME_PORT..+15, default 7000), bridge public on $PORT.
set -e
cd "${GAME_DIR:-/app/game}"
BIN="${BIN_DIR:-/app/bin}"
HOTSPOT_SEED="${HOTSPOT_SEED:-$(od -An -N8 -tu8 /dev/urandom | tr -d ' ')}" \
  "$BIN/tide-server" --bind 127.0.0.1 --port "${GAME_PORT:-7000}" --ports 16 --transport udp --terrain terrain.txt \
  --fan history --rx 2 --simd --gso-segs 46 --batch 16 --rx-pace-ms 2 --split chunks --chunks 16 --prefetch --zsort --tx-lean --build-fast --info-table &
SERVER=$!
trap 'kill $SERVER 2>/dev/null' EXIT INT TERM
sleep 1
TIDE_SERVER="127.0.0.1:${GAME_PORT:-7000}" "$BIN/tide-bridge" --listen "0.0.0.0:${PORT:-10000}" --web web --data data &
BRIDGE=$!
# stop the container if either process dies, so the host restarts it
while kill -0 $SERVER 2>/dev/null && kill -0 $BRIDGE 2>/dev/null; do sleep 5; done
exit 1
