# AGI is here, bro

A top-down city MMO about startup culture at its loudest. You start as a **Garage Prompt Bro** and LARP your way up to **AGI Overlord**: pitch VCs, poach rival employees, duel other founders in typing races and trade the `$SCAM` token, while the whole server chases the next Demo Day.

Built on the challenge's core protocol, forking the Tidepool reference server (Rust).

## How to play

- **Move:** WASD or the arrow keys. **Chat:** Enter. **HypePad** (your phone: leaderboard, `$SCAM` charts, shop, staff): Tab.
- **Demo Day (core hotspot):** the VC stage moves around the city every minute. Pitch there for a random multiplier on your cash.
- **Pitch:** tap Space to keep talking, steer the needle with A/D to keep it in the green, and fill the LARP Meter for stars, cash and LARP points (LP).
- **Poach:** raid a rival office and bonk workers onto your payroll with the cubicle keys (Q W E / A S D / Z X C). Don't bonk HR: that's a lawsuit.
- **Duel:** invite a nearby founder, both of you confirm the stakes, then race to type the passage. The winner takes both stakes.
- **HQ:** buy furniture and seat your staff; producers and staff earn while you're away, so collect from the HQ tab.
- **Rides:** rent a car (avenues only) or an aircraft. Rides move at walking pace; they are for style and routes, not speed: an aircraft can cross the fly-only blocks. Renting unlocks that terrain layer for you; it never unlocks for anyone else.
- **Emotes and memes:** keys 1-9 and 0.

Rank comes from LP; cash buys furniture, staff, rides and consumables. Most numbers are in `data/ceo.json`. There are no accounts or saves: progress lives in server memory for your session only, and reconnecting starts you fresh. The browser remembers only your name and settings.

## Stack

- **Server:** Rust (`crates/server`, `crates/common`), a fork of the Tidepool reference server. UDP on ports `PORT..PORT+15`, 20 Hz ticks.
- **Client:** JavaScript and [Phaser](https://phaser.io) 3.90 (committed in `web/lib/` and checked against a pinned SHA-256 in `build.sh`), plus Lightweight Charts for the `$SCAM` charts. No bundler: `web/` is served as is.
- **Scripts:** `install.sh` installs Rust into `/usr/local`; `build.sh` builds the server for the box it runs on (`-C target-cpu=native`); `run.sh` starts it with our tuning; `setup.sh` sets sysctls only.

## Map and layers

`terrain.txt` is a planned city: 25 x 25 cells on a 400 x 400 grid. The header is `free 9` (layers 0 and 3) and `hotspot 8` (layer 3).

| Layer | Meaning | Where | Who |
|---|---|---|---|
| 0 | on foot | everywhere except fly-only blocks | everyone |
| 1 | driving | avenues | players who rented a car |
| 2 | flying | everywhere | players who rented an aircraft |
| 3 | Demo Day stage | the 144 venue cells only (a lattice of small venues) | free, so the bots use it too |

The Demo Day hotspot only lands on layer-3 venue cells, and every venue cell also allows walking. Locked layers are unlocked per player by a rental, which the core rules allow (`docs/CORE.md`, terrain). Bots are new players and stay on the free layers.

## Server optimizations

The per-tick fan-out (who sees whom, building every player's snapshot) dominates the cost, and our profiles show it is bound by memory stalls rather than arithmetic. Most changes cut cache misses and kernel calls:

- **History fan-out.** Each player's view is updated from a ring of recent positions. Interior grid cells are copied as whole runs. Only the edge cells are tested per player, with AVX2 bitmask distance tests (8 at a time), and enter/leave events come only from bits that changed. Far players (50-155 units) are sent every 4th tick, staggered by id, as the core allows.
- **Z-order inside cells.** Players are counting-sorted by grid cell with a 4 x 4 Z-order sub-cell key, so the players a viewer copies sit next to each other in memory.
- **Prefetching.** While building one viewer's snapshot, the next viewers' state is prefetched.
- **Direct packing and GSO.** Records are written straight into the final datagrams, and up to 46 datagrams leave per UDP GSO send (46 x 1,400 B fits in 64 KB), 16 clients per `sendmmsg`.
- **Leaner fan-out.** The UDP path reuses send buffers, splits large GSO trains into slices of those buffers, and stages reliable messages in a per-session arena. Snapshots reuse the previous survey phase’s buffer size, and INFO frames are encoded once when players join. Linux tests verify that the optimized path produces the same datagrams.
- **Work split.** Each of the 16 sockets' clients is cut into 16 chunks for the fan-out threads, so the work balances out without pinning.
- **Receive side.** 2 receive threads sweep the 16 ports, sleeping 2 ms between sweeps, instead of one thread per port.
- **Lean game traffic.** Game features ride on replies to player actions. The server sends two kinds of message on its own, both through the same code path for bots and humans: a small `$SCAM` ticker (27 bytes per player per second, staggered) to every player, and a ride start, re-sent to nearby players every 40 ticks (2 s) while the ride lasts, so players who walk up later see it.

Flags (`run.sh`): `--fan history --rx 2 --simd --gso-segs 46 --batch 16 --rx-pace-ms 2 --split chunks --chunks 16 --prefetch --zsort --tx-lean --build-fast --info-table`.

**Official benchmark (original submission): 23,000 players** (5-minute hold, tick p95 30 ms, p99 36 ms, visibility 100%). The new fan-out flags are pending an official rerun.

**Measured** on a Ryzen 9 4900H laptop under WSL2 (server on 4 cores / 8 threads): with the new flags, 12,500 players passed (tick p99 42 ms), and 13,000 passed one of two 5-minute holds (p99 81 ms on the pass). All three holds had zero missed ticks and 100% visibility.

## Conformance

- Passes the official conformance check (`tide-bot --mode check`) and the official benchmark's checks.
- No special-casing: bots and human players go through the same code and receive the same messages.
- (A possible nice-to-have we left out for now: skipping a tick's send when the server runs late, which stays within the rules' 0.5% missed-tick budget. We asked the organizer about it in [issue #21](https://github.com/arjaythedev/mmo-server-challenge/issues/21) and will only consider it if they confirm; no answer as of 22 Dec 2026.)

## Credits

- **Tidepool**, the challenge's reference server: our server is a fork of it.
- **Hell Casino** (PR #3): the Z-order sub-cell sort and the venue lattice idea for the map came from reading it. Our direct packing into GSO datagrams and the 46-segment GSO size match the approach it uses. Its sender-thread idea exists here as `--senders` but is not enabled.
- **Art, music and sound:** see `web/assets/CREDITS.md`.

## Licence

The code and our own assets, including the hand-drawn meme emotes, are MIT (`LICENSE`). Third-party assets (the art packs, the libraries, the poach music and the crowd sounds) keep their own licences, listed in `web/assets/CREDITS.md`.
