# AGI is here, bro economy: every number you can tune

All of it lives in `data/ceo.json`. The server checks it at start (it refuses to start, naming the bad key, if a value is out of range) and the browser reads the same file, so one edit changes both. Restart the server after editing.

## Units

| Thing | Unit |
|---|---|
| Cash | **$1K units**. `100` means $100,000; the HUD multiplies by 1,000. The dev cheat `/cash 20` adds $20K, and the admin panel uses the same units. |
| Time | **ticks**, 20 per second: 20 = 1 s, 1,200 = 1 min, 72,000 = 1 h. |
| Rank | **title index 0–4**: 0 Garage Prompt Bro, 1 Seed-Stage Hustler, 2 Buzzword Baron, 3 Unicorn Mogul, 4 AGI Overlord. |
| LP | LARP points, the rank points. |
| Energy | points. |

Everything is per session for now: nothing is saved when a player disconnects.

## How money flows (the loop to balance)

**Cash comes in from:**
| Source | Set by | Notes |
|---|---|---|
| Pitches | `rewards.pitch.cash` (rank × grade) | the main income; × the Demo Day roll (`hotspot_mult_min..max`) |
| HQ furniture producers | `shop.items[].effects.income_per_min` | while placed; collect in the HQ tab, fills up to `accrue_cap_minutes` |
| Staff | each person's own income, rolled from `staff.tiers[].income_per_min` | per person at a desk, collected with the producers |
| Duel wins | the loser's stake; Demo Day extra is minted, capped by `rewards.duel.mint_cap` per `mint_window_secs` | otherwise player to player, no new money |
| Consumables with cash | `shop.consumables[].cash` (e.g. Angel Check) | bought with cash, so only a gain if the cash is more than the price |
| `$SCAM` trading | the pool | player to player through the pool: buy low, sell high; the fee stays in the pool |
| Core USE (cold email) | `rewards.use_cash` | 0 today |
| `income_pct` boosts | `shop.items[].effects.income_pct` | +% cash from pitches (raids pay no cash now) |

**Cash goes out to:**
| Sink | Set by |
|---|---|
| Hiring | each person's own hire cost, rolled from `staff.tiers[].hire_cost` (raids pay LP only) |
| Furniture | `shop.items[].price` |
| Consumables | `shop.consumables[].price` |
| Rides | `rides.vehicles[].fare` |
| Lawsuit fines in raids | `rewards.poach.lawsuit_fine_pct`, capped by `lawsuit_fine_max` |
| Duel losses | your own stake |
| Trading | `scam.fee_bps` per trade, plus buying high and selling low |

**LP (rank) comes from:** pitches (`rewards.pitch.lp`), raids (`rewards.poach.lp`), duels (`rewards.duel`). Rank unlocks bigger HQ rooms, more free furniture (`shop.items[].free` per room) and higher-rank shop items (`min_rank`).

## How $SCAM pricing works (pump.fun style)

- **The pool:** one pool holds cash and tokens; cash × tokens stays constant (`scam.pool_cash`, `scam.pool_tokens`; price = cash / tokens). Every trade fills at once against the pool. There is no order book, so there's no waiting for a seller.
- **Price impact:** a bigger buy pays a higher average price.
  - Buying half the pool's tokens costs as much as all the cash already in it, and doubles the price.
  - Buying 90% costs 9× the pool's cash.
  - The last token would cost infinite cash, so **nobody can buy the whole pool**.
- **Guards:**
  - `max_move_bps`: one trade can move the price at most this much (500 = 5%); bigger trades are refused, not queued.
  - `max_trade`: the most cash in or out per trade.
  - `cooldown_ticks`: the gap between one player's trades.
  - The browser also refuses a fill that moved more than 1% from the quote (slippage).
- **Depth:** `pool_cash` and `pool_tokens` set how hard the price is to move. A deeper pool is calmer; a shallow one is a meme coin.
- **Fees:** `fee_bps` stays in the pool, so the price drifts up slowly as people trade.

## Sections

### `ranks`
Each title has `min_rp` (the LP needed), `stars` (sub-ranks inside the title), and `star_rp` on the last title (LP per extra star).

### `rewards`
- `hotspot_mult_min` and `hotspot_mult_max`: Demo Day (and admin events) multiply positive pitch and raid rewards by a random whole number in this range, rolled when the game starts (e.g. 2 to 5).
- `pitch.lp` and `pitch.cash`: one row per rank, one column per grade (flop, 1, 2, 3 stars).
- `poach`: raids pay **LP only**; hiring the people you poach costs cash (see `staff`).
  - Lawsuit fines: `lawsuit_fine_pct` of cash, capped per rank by `lawsuit_fine_max`.
  - `star_scores`: thresholds for 1, 2 and 3 stars, where score = interns + 3 × devs − 2 × lawsuits.
  - `lp`: one row per rank, one column per star count.
- `duel`: winner and loser LP, plus cash bets:
  - Each player bets their own stake, from 0 to `max_stake` ($1K); the two bets don't have to match.
  - The winner takes both bets, a draw refunds them, and quitting or disconnecting counts as a loss.
  - At Demo Day the pot is multiplied by the Demo Day roll. The extra (newly minted) cash one player can win is capped at `mint_cap` ($1K) per `mint_window_secs` (1 = per second, 60 = per minute), so two friends can't farm Demo Day duels.

### `energy`
- `max`: the energy cap.
- `regen_ticks`: ticks per point refilled (720 = +1 every 36 s).
- `pitch_cost` and `poach_cost`: energy each game costs; duels are free.

Placed furniture can raise the cap and speed the refill (see `shop`).

### `scam` ($SCAM trading)
A constant-product pool: cash × tokens = k. Only player trades move the price.

| Key | Meaning |
|---|---|
| `pool_cash`, `pool_tokens` | starting pool reserves; starting price = pool_cash / pool_tokens ($1K units per token) |
| `supply` | shown only |
| `fee_bps` | fee per trade in basis points (30 = 0.3%); it stays in the pool |
| `max_move_bps` | a single trade that would move the price more than this is refused |
| `min_trade`, `max_trade` | cash per trade, $1K units |
| `cooldown_ticks` | gap between one player's trades |
| `timeframes` | candle sizes in seconds |
| `history` | candles kept per timeframe |
| `fills_kept` | recent trades kept for the tape |
| `ticker_ticks` | how often every player gets the $SCAM price ticker (20 = every second) |

### `shop.items` (HQ furniture)
One row per furniture item, keyed by its art id in `web/assets/hq_catalog.json`. You can add, reorder or **delete** rows; `"sale": false` hides an item without deleting it. `node web/test/shop.mjs` checks every id exists in the art.

| Key | Meaning |
|---|---|
| `price` | $1K units |
| `min_rank` | title index needed to buy it |
| `free` | how many come with every HQ (the starter rooms use these) |
| `effects` | only while the item is placed in your HQ; all optional (see below) |

The effects:
- `seats`: desks for staff.
- `income_per_min`: $1K per minute, collected in the HQ tab.
- `energy_per_hour`: collected in the HQ tab.
- `energy_max`: adds to the energy cap.
- `regen_pct`: refills energy faster by this percentage.
- `income_pct`: this percentage more cash from pitches and raids.

You can place up to `free` + bought of each item. `accrue_cap_minutes` is how long producers keep filling before you must collect.

### `shop.consumables`
Each has `price`, `min_rank`, and `energy` and/or `cash` ($1K) granted once, from the ITEMS tab.

### `staff` (employees: each person unique)
- **Tiers:** `tiers` lists them (placeholder: Burnt-out Intern, Junior Prompt Engineer, Senior Dev, 10x Cracked Dev, Unicorn Founder). Each tier has a `hire_cost` [min, max] and an `income_per_min` [min, max] range, in $1K.
- **Rolling:** every person a raid catches is rolled into a tier, then rolls their own hire cost and income inside that tier's ranges.
  - An intern caught uses `intern_odds` and a dev caught uses `dev_odds`. Each has one row per rank title (0–4) with a weight per tier; e.g. `[80, 18, 2, 0, 0]` is 80% intern, 18% junior, 2% senior.
  - Weights don't need to add up to 100; only their ratio matters.
- **Hiring is always your choice:** a raid hires nobody and charges nothing. Everyone caught waits (up to `max_pending`). The office view suggests the best affordable set, and you hire (paying each person's own `hire_cost`), ghost, or fire anyone.
- **Seats** = `base_seats` (0) + the seats of the desks in your HQ. An unedited HQ is its room's starter set; the basement starts with 2 seats.
- **Limits:** `max_team` caps desks + waiting (≤ 150). Each person's income is collected with the HQ producers.

### `poach` (raids)
- `steps`: how long a raid lasts (60 = 1 s; 1200 = 20 s).
- `max_hires`: the most people one raid can bring.
- `sim`: the minigame's tuning (whole numbers, so the server and browser replay identically).
  - `first_spawn`: steps before the first pop-up.
  - `intern_permille` / `dev_permille`: the odds a pop-up is an intern or a dev (the rest are HR).
  - `intern_hp` / `dev_hp`: bonks needed to hire.
  - `intern_ticks` / `dev_ticks` / `hr_ticks`: how long each stays up.
  - `speedup_permille`: how much faster pop-ups get by the end.
  - `spawn_min` / `spawn_base` / `spawn_urgency` / `spawn_jitter`: the time between pop-ups.
  - `stun_ticks`: the stun after bonking HR.
- Rewards are in `rewards.poach`: LP per rank × stars (set 0 stars negative to make failed raids cost LP) and lawsuit fines.

### `rides`
- **Every vehicle can be rented by any rank**, for its own `fare` ($1K, paid once per ride).
- **Cars only pick you up on a main road** (an avenue); flights can be called from anywhere.
- `vehicles`: `type` (art name), `mode` (`drive` / `fly`), `fare`.
- `cooldown_ticks`: one rental per 10 s.
- `drive_layer` and `fly_layer`: the terrain layers a rental unlocks (G-greenways: 1 = avenues, 2 = air).
- Rides move at walking speed (100 units/s), the contest's limit.

### `opportunities` (VC tables and rival offices)
- `window_ticks`: how often they reshuffle.
- `region` and `per_region`: spacing and how many per area.
- `hotspot_extra` and `hotspot_spread`: extras around Demo Day.
- `claim_range`: how close you must stand.
- `finish_timeout_ticks`: time to finish a game.

### `board`
- `top`: rows on the leaderboard.
- `request_gap_ticks`: the shortest gap between one player's board requests (opening the tab, sorting, REFRESH).

### `client`
- `day_minutes`: real minutes per game day (day and night lighting). The default is 15.

### Others
`chat` (message length and cooldown), `names` (name length), `filter` (banned words), `pitch` (minigame physics, including `green_start`/`green_end` and `red_start`/`red_end`, the green and red zones; `pitch.lines`: the CEO's good / bad / fatal / win lines, the crowd's cheers and gasps, the key-moment banners and which meme pops at each), `poach` (game length), `duel` (typing duel settings).

- `shop.income_pct_cap`: the most all placed furniture together can add to a pitch's cash, in percent (100 = double).
