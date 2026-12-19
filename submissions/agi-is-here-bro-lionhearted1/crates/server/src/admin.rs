//! Operator admin and debug panel: a separate web page (`web-admin/index.html`), not part of the game.
//!
//! **Off unless the server starts with `--admin` or `ADMIN=1`.** Off means [`start`] returns `None`
//! after two startup lookups: no thread, no socket, no allocation, and the game loop's only cost is
//! one `if let Some(admin)` per tick (`game::run`).
//!
//! On, it needs `ADMIN_PASSWORD` (it refuses to start without one and says why), listens on
//! `ADMIN_BIND:ADMIN_PORT` (default `127.0.0.1:7999`, never a game port) with one thread, serves the
//! page and a small JSON API, and talks to the game thread through a bounded channel:
//! - commands are applied by the game thread at the start of a tick ([`Link::tick`]), with the
//!   game's own code paths (`send_company`, the join and leave handling, the hotspot broadcast);
//! - a snapshot of every player is copied at most once a second, and only while someone is
//!   watching the page. It reads what the tick already has; nothing extra happens per player per tick.
//!
//! Every player is treated the same: the operator picks a player id, nothing looks at who or what
//! is connected. No game protocol changes: the game sees joins, leaves, `S_COMPANY` and `S_HOTSPOT`.
//!
//! It sits under `company.rs` only so it can read the private World and Company fields.

use super::*;
use std::ffi::OsStr;
use std::io::{Read, Write};
use std::net::{IpAddr, Ipv4Addr, SocketAddr, TcpListener, TcpStream};
use std::ops::Range;
use std::sync::atomic::AtomicU64;
use std::sync::mpsc::{self, Receiver, SyncSender, TrySendError};
use std::sync::Mutex;

pub const DEFAULT_PORT: u16 = 7999;
/// Snapshots are copied at most this often (ticks).
const SNAPSHOT_EVERY: u32 = TICK_HZ;
/// Snapshots stop when nobody has asked for one for this long (seconds).
const WATCH_SECS: u64 = 5;
/// Commands waiting for the game thread, and the most it applies in one tick.
const QUEUE: usize = 32;
/// A teleport shorter than this is refused: nobody can be in view of both ends, so every viewer
/// sees a clean leave at one end and a clean join at the other.
pub const MIN_HOP: f32 = 2.0 * AOI_KEEP + 10.0;
/// Largest give or take in one command.
pub const MAX_AMOUNT: u32 = 1_000_000;
pub const MAX_EVENT_SECS: u32 = 3600;
pub const DEFAULT_EVENT_SECS: u32 = 60;
const MAX_LINE: usize = 200;
const MAX_HEAD: usize = 8 * 1024;
const MAX_BODY: usize = 4 * 1024;
const MAX_SESSIONS: usize = 16;
const SESSION_TTL: Duration = Duration::from_secs(12 * 3600);
const IO_TIMEOUT: Duration = Duration::from_secs(5);
const REPLY_TIMEOUT: Duration = Duration::from_secs(2);
const NO_STAMINA: &str = "the game has no stamina yet, so there is nothing to change (see DUET-ANSWER-ADMIN.md)";

static PAGE: &str = include_str!("../../../web-admin/index.html");

// ------------------------------------------------------------ settings

#[derive(Debug, Clone, PartialEq)]
pub struct AdminCfg {
    pub addr: SocketAddr,
    pub password: String,
}

/// Is the panel asked for? `--admin` on the command line, or `ADMIN=1`.
pub fn requested<A: AsRef<OsStr>>(args: impl IntoIterator<Item = A>, admin_env: Option<&OsStr>) -> bool {
    args.into_iter().any(|a| a.as_ref() == "--admin") || admin_env.is_some_and(|v| v == "1")
}

/// The panel's settings from the environment (`env` reads one variable), or why it can't start.
pub fn config(env: impl Fn(&str) -> Option<String>, game_ports: Range<u16>) -> Result<AdminCfg, String> {
    let password = env("ADMIN_PASSWORD").unwrap_or_default();
    if password.is_empty() {
        return Err("ADMIN_PASSWORD is not set or is empty".into());
    }
    let ip: IpAddr = match env("ADMIN_BIND") {
        None => Ipv4Addr::LOCALHOST.into(),
        Some(s) => s.trim().parse().map_err(|_| format!("ADMIN_BIND {s:?} is not an IP address"))?,
    };
    let port: u16 = match env("ADMIN_PORT") {
        None => DEFAULT_PORT,
        Some(s) => s.trim().parse().ok().filter(|&p| p != 0).ok_or_else(|| format!("ADMIN_PORT {s:?} is not a port number"))?,
    };
    if game_ports.contains(&port) {
        return Err(format!("ADMIN_PORT {port} is one of the game ports {}-{}", game_ports.start, game_ports.end.saturating_sub(1)));
    }
    Ok(AdminCfg { addr: SocketAddr::new(ip, port), password })
}

/// Constant-time comparison: the time depends only on the lengths, never on the contents.
pub fn ct_eq(a: &[u8], b: &[u8]) -> bool {
    let mut diff = (a.len() ^ b.len()) as u64;
    for i in 0..a.len().max(b.len()) {
        let x = a.get(i).copied().unwrap_or(0);
        let y = b.get(i).copied().unwrap_or(0);
        diff |= (x ^ y) as u64;
    }
    std::hint::black_box(diff) == 0
}

pub fn check_password(given: &str, expected: &str) -> bool {
    !expected.is_empty() && ct_eq(given.as_bytes(), expected.as_bytes())
}

/// Start the panel if it was asked for. `None` (and nothing else happens) when it wasn't, or when it
/// can't start: the reason is logged and the game runs on without it.
pub fn start(game_ports: Range<u16>, map: &TerrainMap) -> Option<Link> {
    if !requested(std::env::args_os(), std::env::var_os("ADMIN").as_deref()) {
        return None;
    }
    let cfg = match config(|k| std::env::var(k).ok(), game_ports) {
        Ok(c) => c,
        Err(e) => {
            eprintln!("admin: panel NOT started: {e}");
            return None;
        }
    };
    if cfg.password.len() < 12 {
        eprintln!("admin: warning: ADMIN_PASSWORD is shorter than 12 characters");
    }
    let listener = match TcpListener::bind(cfg.addr) {
        Ok(l) => l,
        Err(e) => {
            eprintln!("admin: panel NOT started: can't listen on {}: {e}", cfg.addr);
            return None;
        }
    };
    let addr = cfg.addr;
    if !addr.ip().is_loopback() {
        eprintln!("admin: warning: listening on {addr}, not loopback: anyone who can reach it can try the password");
    }
    let shared = Arc::new(Shared { snap: Mutex::new(None), polled: AtomicU64::new(0) });
    let (tx, rx) = mpsc::sync_channel(QUEUE);
    let mut server = Server { cfg, shared: shared.clone(), tx, terrain: terrain_json(map), sessions: Vec::new() };
    if let Err(e) = std::thread::Builder::new().name("admin-http".into()).spawn(move || server.serve(listener)) {
        eprintln!("admin: panel NOT started: {e}");
        return None;
    }
    eprintln!("admin: panel on http://{addr}/ (password from ADMIN_PASSWORD)");
    Some(Link { rx, shared, last_snap: None, since: HashMap::new() })
}

// ------------------------------------------------------------ commands

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Stat {
    Energy,
    Stamina,
    Lp,
    /// the wallet (Company::cash, in the game's $1K units)
    Cash,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Cmd {
    /// give (+) or take (-) some of a stat
    Adjust { id: u32, stat: Stat, delta: i64 },
    Teleport { id: u32, x: f32, y: f32 },
    /// a game-only event here for a while: Demo Day rewards inside it (the core hotspot never moves)
    Event { x: f32, y: f32, secs: u32 },
    EventEnd,
}

/// One command line, as the page sends it:
/// `give ID STAT N`, `take ID STAT N` (STAT: energy, stamina, lp or cash), `tp ID X Y`,
/// `event X Y [SECS]`, `event end`.
pub fn parse_cmd(line: &str) -> Result<Cmd, String> {
    if line.len() > MAX_LINE {
        return Err("command too long".into());
    }
    let w: Vec<&str> = line.split_whitespace().collect();
    let verb = w.first().map(|s| s.to_ascii_lowercase()).unwrap_or_default();
    let want = |n: usize, usage: &str| if w.len() == n { Ok(()) } else { Err(format!("usage: {usage}")) };
    match verb.as_str() {
        "give" | "take" => {
            want(4, &format!("{verb} ID energy|stamina|lp|cash AMOUNT"))?;
            let (id, stat, n) = (parse_id(w[1])?, parse_stat(w[2])?, parse_amount(w[3])?);
            Ok(Cmd::Adjust { id, stat, delta: if verb == "give" { n as i64 } else { -(n as i64) } })
        }
        "tp" | "teleport" => {
            want(4, "tp ID X Y")?;
            Ok(Cmd::Teleport { id: parse_id(w[1])?, x: parse_coord(w[2])?, y: parse_coord(w[3])? })
        }
        "event" => {
            if w.len() == 2 && matches!(w[1].to_ascii_lowercase().as_str(), "end" | "stop") {
                return Ok(Cmd::EventEnd);
            }
            if w.len() != 3 && w.len() != 4 {
                return Err("usage: event X Y [SECONDS] or event end".into());
            }
            let secs = match w.get(3) {
                None => DEFAULT_EVENT_SECS,
                Some(s) => s.parse::<u32>().ok().filter(|n| (1..=MAX_EVENT_SECS).contains(n)).ok_or_else(|| format!("seconds must be 1 to {MAX_EVENT_SECS}"))?,
            };
            Ok(Cmd::Event { x: parse_coord(w[1])?, y: parse_coord(w[2])?, secs })
        }
        "" => Err("empty command".into()),
        _ => Err(format!("unknown command {verb:?}: use give, take, tp or event")),
    }
}

fn parse_id(s: &str) -> Result<u32, String> {
    s.parse::<u32>().ok().filter(|&n| n > 0).ok_or_else(|| format!("{s:?} is not a player id"))
}

fn parse_stat(s: &str) -> Result<Stat, String> {
    match s.to_ascii_lowercase().as_str() {
        "energy" => Ok(Stat::Energy),
        "stamina" => Ok(Stat::Stamina),
        "lp" | "larp" => Ok(Stat::Lp),
        "cash" | "money" | "wallet" => Ok(Stat::Cash),
        _ => Err(format!("{s:?} is not a stat: use energy, stamina, lp or cash")),
    }
}

fn parse_amount(s: &str) -> Result<u32, String> {
    if s.is_empty() || !s.bytes().all(|b| b.is_ascii_digit()) {
        return Err(format!("{s:?} is not a whole number"));
    }
    s.parse::<u32>().ok().filter(|n| (1..=MAX_AMOUNT).contains(n)).ok_or_else(|| format!("amount must be 1 to {MAX_AMOUNT}"))
}

fn parse_coord(s: &str) -> Result<f32, String> {
    s.parse::<f32>().ok().filter(|v| v.is_finite() && (0.0..=WORLD).contains(v)).ok_or_else(|| format!("{s:?} is not a coordinate from 0 to {WORLD}"))
}

// ------------------------------------------------------------ the game thread's side

struct Job {
    cmd: Cmd,
    reply: mpsc::Sender<Result<String, String>>,
}

/// The game thread's end of the panel. Exists only when the panel is on.
pub struct Link {
    rx: Receiver<Job>,
    shared: Arc<Shared>,
    last_snap: Option<u32>,
    /// id -> tick the player first joined, for players a teleport moved to a new slot
    since: HashMap<u32, u32>,
}

impl Link {
    /// Once a tick, before the network drain: end a finished event, apply waiting commands,
    /// and copy a snapshot if one is due and someone is watching.
    pub fn tick(&mut self, w: &mut World) {
        self.end_event_if_due(w);
        for _ in 0..QUEUE {
            let Ok(job) = self.rx.try_recv() else { break };
            let r = self.apply(w, job.cmd);
            let _ = job.reply.send(r);
        }
        let due = self.last_snap.is_none_or(|t| w.tick.wrapping_sub(t) >= SNAPSHOT_EVERY);
        if due && self.shared.watched() {
            self.snapshot(w);
            self.last_snap = Some(w.tick);
        }
    }

    fn apply(&mut self, w: &mut World, cmd: Cmd) -> Result<String, String> {
        match cmd {
            Cmd::Adjust { id, stat, delta } => {
                let slot = w.admin_slot(id)?;
                match stat {
                    Stat::Lp => {
                        let tick = w.tick;
                        let co = w.co(slot);
                        let before = co.rp;
                        co.add_rp(delta.clamp(i32::MIN as i64, i32::MAX as i64) as i32, tick);
                        let after = co.rp;
                        w.send_company(slot);
                        w.tell_moved(slot);
                        Ok(format!("player {id}: LP {before} -> {after}"))
                    }
                    Stat::Cash => {
                        // only the wallet: "earned" (the TOP board's cash earned) is what play earned
                        let co = w.co(slot);
                        let before = co.cash;
                        co.cash = if delta >= 0 { co.cash.saturating_add(delta as u64) } else { co.cash.saturating_sub(delta.unsigned_abs()) };
                        let after = co.cash;
                        w.send_company(slot);
                        Ok(format!("player {id}: wallet {before} -> {after} ($1K units)"))
                    }
                    Stat::Energy => w.admin_energy(slot, delta).map(|(a, b)| format!("player {id}: energy {a} -> {b}")),
                    Stat::Stamina => Err(NO_STAMINA.into()),
                }
            }
            Cmd::Teleport { id, x, y } => self.teleport(w, id, x, y),
            Cmd::Event { x, y, secs } => self.start_event(w, x, y, secs),
            Cmd::EventEnd => match w.event.take() {
                Some(_) => {
                    w.send_event(None);
                    Ok("event ended".into())
                }
                None => Err("no event is running".into()),
            },
        }
    }

    /// Move a player to (x, y) on its current layer.
    ///
    /// The fan-outs assume nobody moves more than 5 units a tick, so an in-place jump would leave
    /// stale copies on the screens near where the player was. Instead the player moves to a new
    /// slot: the old slot leaves exactly as a disconnect does (everyone near it gets a LEAVE) and
    /// the new slot joins exactly as a new player does (INFO, then positions), with the same id,
    /// connection, company and stats. The player's own client gets a LEAVE for everyone it could
    /// see, then the new neighbourhood.
    fn teleport(&mut self, w: &mut World, id: u32, x: f32, y: f32) -> Result<String, String> {
        let old = w.admin_slot(id)?;
        if !(x.is_finite() && y.is_finite() && (0.0..=WORLD).contains(&x) && (0.0..=WORLD).contains(&y)) {
            return Err("off the map".into());
        }
        let layer = w.layers[old];
        if !w.map.allowed_at(x, y, layer) {
            return Err(format!("({x:.0}, {y:.0}) is not walkable on layer {layer}"));
        }
        if tide::city::city().solid_at(x, y) {
            return Err(format!("({x:.0}, {y:.0}) is inside a building"));
        }
        let (ox, oy) = (w.xs[old], w.ys[old]);
        let d = ((x - ox) * (x - ox) + (y - oy) * (y - oy)).sqrt();
        if d < MIN_HOP {
            return Err(format!("only {d:.0} units away: teleports must be at least {MIN_HOP:.0} units (walk shorter distances)"));
        }
        if w.players[old].as_ref().is_some_and(|p| p.co.busy()) {
            return Err("player is in a minigame or a duel; try again when it ends".into());
        }
        let tick = w.tick;
        let r2 = (AOI_KEEP + 5.0) * (AOI_KEEP + 5.0);
        let near: Vec<u32> = (0..w.alive.len())
            .filter(|&q| q != old && w.alive[q] && (w.xs[q] - ox) * (w.xs[q] - ox) + (w.ys[q] - oy) * (w.ys[q] - oy) <= r2)
            .map(|q| w.ids[q])
            .collect();

        let new = w.alloc_slot();
        self.since.entry(id).or_insert(w.joined[old]);
        w.ids[new] = id;
        (w.xs[new], w.ys[new]) = (x, y);
        w.states[new] = w.states[old];
        w.prev_states[new] = w.states[old];
        w.bob[new] = std::mem::take(&mut w.bob[old]);
        w.move_seq[new] = w.move_seq[old];
        w.names[new] = w.names[old].clone();
        w.layers[new] = layer;
        w.dirs[new] = w.dirs[old];
        w.chat_idx[new] = NONE;
        w.changed[new] = false;
        w.players[new] = w.players[old].take();
        w.peers[new] = w.peers[old].take();
        w.sock_of[new] = std::mem::replace(&mut w.sock_of[old], NO_SOCK);
        w.cost[new] = 0;
        w.views[new].reset();
        w.joined[new] = tick;
        w.alive[new] = true;
        let conn = w.players[new].as_ref().map(|p| p.conn).unwrap_or_default();
        w.conn_slot.insert(conn, new);
        w.id_slot.insert(id, new);
        // the old slot goes the way remove_player sends it (ids[old] keeps the id for the LEAVEs)
        w.alive[old] = false;
        w.chat_idx[old] = NONE;
        w.views[old].reset();
        w.free.push_back((old, tick));
        w.retired.push((tick, old as u32, id));
        for chunk in near.chunks(LEAVE_UDP_IDS) {
            let ev = &mut w.views[new].events;
            let a = begin(ev, S_LEAVE);
            ev.u32(tick).u16(chunk.len() as u16);
            for &i in chunk {
                ev.u32(i);
            }
            end(ev, a);
        }
        Ok(format!("player {id}: ({ox:.0}, {oy:.0}) -> ({x:.0}, {y:.0}), {d:.0} units"))
    }

    fn start_event(&mut self, w: &mut World, x: f32, y: f32, secs: u32) -> Result<String, String> {
        if !w.map.allowed_at(x, y, 0) || tide::city::city().solid_at(x, y) {
            return Err(format!("({x:.0}, {y:.0}) is not walkable: put the event on open ground"));
        }
        w.event = Some((x, y, w.tick.saturating_add(secs.saturating_mul(TICK_HZ))));
        w.send_event(None);
        Ok(format!("event at ({x:.0}, {y:.0}) for {secs} s: Demo Day rewards there (the core hotspot is unchanged)"))
    }

    fn end_event_if_due(&mut self, w: &mut World) {
        if w.event.is_some_and(|(_, _, ends)| w.tick >= ends) {
            w.event = None;
            w.send_event(None);
        }
    }

    fn snapshot(&mut self, w: &World) {
        let tick = w.tick;
        self.since.retain(|id, _| w.id_slot.contains_key(id));
        let mut rows = Vec::with_capacity(w.online);
        for (slot, p) in w.players.iter().enumerate() {
            let Some(p) = p.as_ref().filter(|_| w.alive[slot]) else { continue };
            let co = &p.co;
            let id = w.ids[slot];
            let joined = self.since.get(&id).copied().unwrap_or(w.joined[slot]);
            rows.push(Row {
                id,
                name: w.names[slot].clone(),
                x: w.xs[slot],
                y: w.ys[slot],
                layer: w.layers[slot],
                rank: ceo().rank_of(co.rp),
                lp: co.rp,
                cash: co.cash,
                earned: co.earned,
                online_s: tick.wrapping_sub(joined) / TICK_HZ,
                energy: w.energy_of(slot),
                busy: co.busy(),
            });
        }
        let snap = Snapshot {
            tick,
            online: w.online,
            hot: (w.big.x as f32, w.big.y as f32, core().hotspot.radius as f32),
            event: w.event.map(|(x, y, ends)| (x, y, ends.saturating_sub(tick) / TICK_HZ)),
            rows,
        };
        *self.shared.snap.lock().unwrap() = Some(Arc::new(snap));
    }
}

impl World {
    fn admin_slot(&self, id: u32) -> Result<usize, String> {
        self.id_slot.get(&id).copied().filter(|&s| self.alive[s] && self.players[s].is_some()).ok_or_else(|| format!("no player {id} online"))
    }

    /// (value, max) of a player's energy for the panel (HypePad's passive energy, read as of this tick).
    fn energy_of(&self, slot: usize) -> Option<(u32, u32)> {
        let co = &self.players[slot].as_ref()?.co;
        Some((co.energy.read(self.tick).0, co.energy.max))
    }

    /// Give or take energy: Ok((before, after)).
    fn admin_energy(&mut self, slot: usize, delta: i64) -> Result<(u32, u32), String> {
        let tick = self.tick;
        let e = &mut self.co(slot).energy;
        e.settle(tick);
        let before = e.value;
        e.value = (before as i64 + delta).clamp(0, e.max as i64) as u32;
        // the refill clock starts now if the bar is full (as Energy::settle does), else it keeps its part-earned point
        if e.value >= e.max {
            e.at = tick;
        }
        let after = e.value;
        self.send_energy(slot);
        Ok((before, after))
    }

}

// ------------------------------------------------------------ snapshot

struct Row {
    id: u32,
    name: String,
    x: f32,
    y: f32,
    layer: u8,
    rank: u8,
    lp: u32,
    cash: u64,
    earned: u64,
    online_s: u32,
    energy: Option<(u32, u32)>,
    busy: bool,
}

struct Snapshot {
    tick: u32,
    online: usize,
    hot: (f32, f32, f32),
    /// (x, y, seconds left)
    event: Option<(f32, f32, u32)>,
    rows: Vec<Row>,
}

struct Shared {
    snap: Mutex<Option<Arc<Snapshot>>>,
    /// unix seconds of the last snapshot request
    polled: AtomicU64,
}

fn unix_secs() -> u64 {
    now_nanos() / 1_000_000_000
}

impl Shared {
    fn watched(&self) -> bool {
        unix_secs().saturating_sub(self.polled.load(Ordering::Relaxed)) <= WATCH_SECS
    }
}

pub fn json_str(out: &mut String, s: &str) {
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '<' => out.push_str("\\u003c"),
            '>' => out.push_str("\\u003e"),
            '&' => out.push_str("\\u0026"),
            c if (c as u32) < 0x20 || c == '\u{2028}' || c == '\u{2029}' => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
}

fn snapshot_json(s: Option<&Snapshot>) -> String {
    use std::fmt::Write as _;
    let Some(s) = s else { return r#"{"tick":null,"players":[]}"#.into() };
    let mut o = String::with_capacity(128 + s.rows.len() * 160);
    let _ = write!(o, r#"{{"tick":{},"online":{},"hotspot":{{"x":{:.1},"y":{:.1},"r":{:.1}}},"event":"#, s.tick, s.online, s.hot.0, s.hot.1, s.hot.2);
    match s.event {
        Some((x, y, left)) => {
            let _ = write!(o, r#"{{"x":{x:.1},"y":{y:.1},"left_s":{left}}}"#);
        }
        None => o.push_str("null"),
    }
    o.push_str(r#","stamina":false,"players":["#);
    for (i, r) in s.rows.iter().enumerate() {
        if i > 0 {
            o.push(',');
        }
        o.push_str(r#"{"id":"#);
        let _ = write!(o, "{},\"name\":", r.id);
        json_str(&mut o, &r.name);
        let _ = write!(
            o,
            r#","x":{:.1},"y":{:.1},"layer":{},"rank":{},"lp":{},"cash":{},"earned":{},"online_s":{},"busy":{},"energy":"#,
            r.x, r.y, r.layer, r.rank, r.lp, r.cash, r.earned, r.online_s, r.busy
        );
        match r.energy {
            Some((v, m)) => {
                let _ = write!(o, "[{v},{m}]");
            }
            None => o.push_str("null"),
        }
        o.push('}');
    }
    o.push_str("]}");
    o
}

/// The map for the page: terrain rows (hex masks, as in terrain.txt) unless it's the open map,
/// and the city's building cells (where teleports are refused) if there are any.
fn terrain_json(map: &TerrainMap) -> String {
    let g = map.grid;
    let cell = core().terrain.cell as f32;
    let mut o = format!(r#"{{"grid":{g},"cell":{cell},"world":{WORLD},"open":{},"free":{},"hot":{},"rows":"#, map.open, map.free, map.hot);
    let rows = |o: &mut String, f: &dyn Fn(usize) -> char| {
        o.push('[');
        for r in 0..g {
            if r > 0 {
                o.push(',');
            }
            o.push('"');
            (0..g).for_each(|c| o.push(f(r * g + c)));
            o.push('"');
        }
        o.push(']');
    };
    if map.open {
        o.push_str("null");
    } else {
        rows(&mut o, &|i| char::from_digit(map.mask(i) as u32 & 0xF, 16).unwrap_or('0'));
    }
    o.push_str(r#","city":"#);
    let city = tide::city::city();
    let at = |i: usize| city.solid_at(((i % g) as f32 + 0.5) * cell, ((i / g) as f32 + 0.5) * cell);
    if (0..g * g).any(at) {
        rows(&mut o, &|i| if at(i) { '1' } else { '0' });
    } else {
        o.push_str("null");
    }
    o.push('}');
    o
}

// ------------------------------------------------------------ HTTP

#[derive(Debug)]
pub struct Req {
    pub method: String,
    pub path: String,
    pub headers: Vec<(String, String)>,
    pub body: Vec<u8>,
}

impl Req {
    pub fn header(&self, name: &str) -> Option<&str> {
        self.headers.iter().find(|(k, _)| k.eq_ignore_ascii_case(name)).map(|(_, v)| v.as_str())
    }
}

/// Read one request (head up to 8 KB, body up to 4 KB), or the status code to answer with.
pub fn read_request(s: &mut impl Read) -> Result<Req, u16> {
    let mut buf = Vec::with_capacity(1024);
    let mut chunk = [0u8; 1024];
    let head_end = loop {
        if let Some(i) = buf.windows(4).position(|w| w == b"\r\n\r\n") {
            break i;
        }
        if buf.len() > MAX_HEAD {
            return Err(431);
        }
        let n = s.read(&mut chunk).map_err(|_| 408u16)?;
        if n == 0 {
            return Err(400);
        }
        buf.extend_from_slice(&chunk[..n]);
    };
    if head_end > MAX_HEAD {
        return Err(431);
    }
    let head = std::str::from_utf8(&buf[..head_end]).map_err(|_| 400u16)?;
    let mut lines = head.split("\r\n");
    let mut first = lines.next().unwrap_or("").split(' ');
    let (method, path) = (first.next().unwrap_or("").to_string(), first.next().unwrap_or("").to_string());
    if method.is_empty() || !path.starts_with('/') {
        return Err(400);
    }
    let mut headers = Vec::new();
    for l in lines {
        let (k, v) = l.split_once(':').ok_or(400u16)?;
        headers.push((k.trim().to_string(), v.trim().to_string()));
    }
    let mut req = Req { method, path, headers, body: Vec::new() };
    let len = match req.header("content-length") {
        None => 0,
        Some(v) => v.parse::<usize>().map_err(|_| 400u16)?,
    };
    if len > MAX_BODY {
        return Err(413);
    }
    let mut body = buf[head_end + 4..].to_vec();
    while body.len() < len {
        let n = s.read(&mut chunk).map_err(|_| 408u16)?;
        if n == 0 {
            return Err(400);
        }
        body.extend_from_slice(&chunk[..n]);
    }
    body.truncate(len);
    req.body = body;
    Ok(req)
}

/// On a loopback bind, only loopback Host names are answered (a web page can't point another
/// name at this port and talk to it). On any other bind the operator chose, any Host is fine.
pub fn host_ok(host: Option<&str>, port: u16, loopback: bool) -> bool {
    if !loopback {
        return true;
    }
    let Some(h) = host else { return false };
    let (name, p) = match h.rsplit_once(':') {
        Some((n, p)) if !n.is_empty() && !p.contains(']') => (n, Some(p)),
        _ => (h, None),
    };
    let name_ok = matches!(name.to_ascii_lowercase().as_str(), "127.0.0.1" | "localhost" | "[::1]");
    name_ok && p.is_none_or(|p| p.parse::<u16>().ok() == Some(port))
}

struct Resp {
    code: u16,
    ctype: &'static str,
    body: Vec<u8>,
}

impl Resp {
    fn json(code: u16, body: String) -> Resp {
        Resp { code, ctype: "application/json", body: body.into_bytes() }
    }
    fn err(code: u16, msg: &str) -> Resp {
        let mut o = String::from(r#"{"ok":false,"error":"#);
        json_str(&mut o, msg);
        o.push('}');
        Resp::json(code, o)
    }
    fn write(&self, s: &mut impl Write) -> std::io::Result<()> {
        let reason = match self.code {
            200 => "OK",
            400 => "Bad Request",
            401 => "Unauthorized",
            403 => "Forbidden",
            404 => "Not Found",
            405 => "Method Not Allowed",
            408 => "Request Timeout",
            413 => "Payload Too Large",
            431 => "Request Header Fields Too Large",
            500 => "Internal Server Error",
            503 => "Service Unavailable",
            504 => "Gateway Timeout",
            _ => "Error",
        };
        let csp = if self.ctype.starts_with("text/html") {
            "Content-Security-Policy: default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'\r\n"
        } else {
            ""
        };
        write!(
            s,
            "HTTP/1.1 {} {reason}\r\nContent-Type: {}; charset=utf-8\r\nContent-Length: {}\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nX-Frame-Options: DENY\r\nReferrer-Policy: no-referrer\r\n{csp}Connection: close\r\n\r\n",
            self.code,
            self.ctype,
            self.body.len()
        )?;
        s.write_all(&self.body)?;
        s.flush()
    }
}

struct Server {
    cfg: AdminCfg,
    shared: Arc<Shared>,
    tx: SyncSender<Job>,
    terrain: String,
    /// (token, created)
    sessions: Vec<(String, Instant)>,
}

impl Server {
    fn serve(&mut self, listener: TcpListener) {
        for conn in listener.incoming() {
            let Ok(mut c) = conn else { continue };
            let _ = c.set_read_timeout(Some(IO_TIMEOUT));
            let _ = c.set_write_timeout(Some(IO_TIMEOUT));
            let resp = match read_request(&mut c) {
                Ok(req) => self.route(&req, &c),
                Err(code) => Resp::err(code, "bad request"),
            };
            let _ = resp.write(&mut c);
        }
    }

    fn route(&mut self, req: &Req, c: &TcpStream) -> Resp {
        if !host_ok(req.header("host"), self.cfg.addr.port(), self.cfg.addr.ip().is_loopback()) {
            return Resp::err(403, "unexpected Host header");
        }
        let path = req.path.split('?').next().unwrap_or("");
        let peer = c.peer_addr().map(|a| a.to_string()).unwrap_or_else(|_| "?".into());
        match (req.method.as_str(), path) {
            ("GET", "/") | ("GET", "/index.html") => Resp { code: 200, ctype: "text/html", body: PAGE.as_bytes().to_vec() },
            ("POST", "/api/login") => self.login(req, &peer),
            (_, "/api/logout" | "/api/snapshot" | "/api/terrain" | "/api/cmd") => {
                let Some(i) = self.session(req) else { return Resp::err(401, "log in first") };
                match (req.method.as_str(), path) {
                    ("POST", "/api/logout") => {
                        self.sessions.swap_remove(i);
                        Resp::json(200, r#"{"ok":true}"#.into())
                    }
                    ("GET", "/api/snapshot") => {
                        self.shared.polled.store(unix_secs(), Ordering::Relaxed);
                        let snap = self.shared.snap.lock().unwrap().clone();
                        Resp::json(200, snapshot_json(snap.as_deref()))
                    }
                    ("GET", "/api/terrain") => Resp::json(200, self.terrain.clone()),
                    ("POST", "/api/cmd") => self.command(req, &peer),
                    _ => Resp::err(405, "wrong method"),
                }
            }
            _ => Resp::err(404, "not found"),
        }
    }

    fn login(&mut self, req: &Req, peer: &str) -> Resp {
        let given = String::from_utf8_lossy(&req.body);
        if !check_password(&given, &self.cfg.password) {
            eprintln!("admin: wrong password from {peer}");
            // one thread answers everyone, so this also slows down guessing
            std::thread::sleep(Duration::from_secs(1));
            return Resp::err(401, "wrong password");
        }
        let Some(token) = random_token() else { return Resp::err(500, "no randomness available for a session token") };
        let now = Instant::now();
        self.sessions.retain(|(_, t)| now.duration_since(*t) < SESSION_TTL);
        if self.sessions.len() >= MAX_SESSIONS {
            self.sessions.remove(0);
        }
        self.sessions.push((token.clone(), now));
        eprintln!("admin: login from {peer}");
        Resp::json(200, format!(r#"{{"ok":true,"token":"{token}"}}"#))
    }

    /// Index of the request's session, from `Authorization: Bearer TOKEN` (checked in constant time).
    fn session(&self, req: &Req) -> Option<usize> {
        let tok = req.header("authorization")?.strip_prefix("Bearer ")?.trim();
        let now = Instant::now();
        let mut found = None;
        for (i, (t, made)) in self.sessions.iter().enumerate() {
            if ct_eq(t.as_bytes(), tok.as_bytes()) && now.duration_since(*made) < SESSION_TTL {
                found = Some(i);
            }
        }
        found
    }

    fn command(&mut self, req: &Req, peer: &str) -> Resp {
        let line = String::from_utf8_lossy(&req.body).trim().to_string();
        let cmd = match parse_cmd(&line) {
            Ok(c) => c,
            Err(e) => return Resp::err(400, &e),
        };
        let (rtx, rrx) = mpsc::channel();
        match self.tx.try_send(Job { cmd, reply: rtx }) {
            Ok(()) => {}
            Err(TrySendError::Full(_)) => return Resp::err(503, "the game has too many commands waiting; try again"),
            Err(TrySendError::Disconnected(_)) => return Resp::err(503, "the game loop is gone"),
        }
        let r = match rrx.recv_timeout(REPLY_TIMEOUT) {
            Ok(r) => r,
            Err(_) => return Resp::err(504, "the game didn't answer in time"),
        };
        eprintln!("admin: {peer}: {line:?} -> {}", match &r { Ok(m) => m.as_str(), Err(e) => e.as_str() });
        match r {
            Ok(msg) => {
                let mut o = String::from(r#"{"ok":true,"message":"#);
                json_str(&mut o, &msg);
                o.push('}');
                Resp::json(200, o)
            }
            Err(e) => Resp::err(200, &e),
        }
    }
}

/// 32 random bytes from the OS, as hex.
fn random_token() -> Option<String> {
    let mut b = [0u8; 32];
    std::fs::File::open("/dev/urandom").and_then(|mut f| f.read_exact(&mut b)).ok()?;
    Some(b.iter().map(|x| format!("{x:02x}")).collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn env<'a>(vars: &'a [(&'a str, &'a str)]) -> impl Fn(&str) -> Option<String> + 'a {
        move |k| vars.iter().find(|(n, _)| *n == k).map(|(_, v)| v.to_string())
    }

    #[test]
    fn flag_or_env_turns_it_on() {
        let none: [&str; 0] = [];
        assert!(!requested(["tide-server", "--port", "7000"], None));
        assert!(requested(["tide-server", "--admin"], None));
        assert!(requested(none, Some(OsStr::new("1"))));
        assert!(!requested(none, Some(OsStr::new("0"))));
        assert!(!requested(none, Some(OsStr::new("true"))));
        assert!(!requested(["tide-server", "--admins"], None));
    }

    #[test]
    fn password_is_required() {
        assert!(config(env(&[]), 7000..7016).unwrap_err().contains("ADMIN_PASSWORD"));
        assert!(config(env(&[("ADMIN_PASSWORD", "")]), 7000..7016).unwrap_err().contains("ADMIN_PASSWORD"));
        let c = config(env(&[("ADMIN_PASSWORD", "hunter2hunter2")]), 7000..7016).unwrap();
        assert_eq!(c.addr, "127.0.0.1:7999".parse().unwrap());
        assert_eq!(c.password, "hunter2hunter2");
    }

    #[test]
    fn bind_and_port() {
        let c = config(env(&[("ADMIN_PASSWORD", "x"), ("ADMIN_BIND", "0.0.0.0"), ("ADMIN_PORT", "8123")]), 7000..7016).unwrap();
        assert_eq!(c.addr, "0.0.0.0:8123".parse().unwrap());
        let c = config(env(&[("ADMIN_PASSWORD", "x"), ("ADMIN_BIND", "::1")]), 7000..7016).unwrap();
        assert_eq!(c.addr, "[::1]:7999".parse().unwrap());
        assert!(config(env(&[("ADMIN_PASSWORD", "x"), ("ADMIN_BIND", "localhost")]), 7000..7016).is_err());
        assert!(config(env(&[("ADMIN_PASSWORD", "x"), ("ADMIN_PORT", "0")]), 7000..7016).is_err());
        assert!(config(env(&[("ADMIN_PASSWORD", "x"), ("ADMIN_PORT", "70000")]), 7000..7016).is_err());
        // never a game port
        assert!(config(env(&[("ADMIN_PASSWORD", "x"), ("ADMIN_PORT", "7015")]), 7000..7016).unwrap_err().contains("game ports"));
        assert!(config(env(&[("ADMIN_PASSWORD", "x"), ("ADMIN_PORT", "7016")]), 7000..7016).is_ok());
        assert!(config(env(&[("ADMIN_PASSWORD", "x")]), 7990..8006).unwrap_err().contains("game ports"));
    }

    #[test]
    fn password_check() {
        assert!(check_password("correct horse", "correct horse"));
        assert!(!check_password("correct hors", "correct horse"));
        assert!(!check_password("correct horsf", "correct horse"));
        assert!(!check_password("correct horse ", "correct horse"));
        assert!(!check_password("", "correct horse"));
        // an empty expected password never matches, not even an empty guess
        assert!(!check_password("", ""));
        assert!(ct_eq(b"", b""));
        assert!(ct_eq(b"abc", b"abc"));
        assert!(!ct_eq(b"abc", b"abd"));
        assert!(!ct_eq(b"abc", b"ab"));
        assert!(!ct_eq(b"ab\0", b"ab"));
    }

    #[test]
    fn tokens_are_random_hex() {
        let (a, b) = (random_token().unwrap(), random_token().unwrap());
        assert_eq!(a.len(), 64);
        assert!(a.bytes().all(|c| c.is_ascii_hexdigit()));
        assert_ne!(a, b);
    }

    #[test]
    fn commands_parse() {
        assert_eq!(parse_cmd("give 12 lp 50"), Ok(Cmd::Adjust { id: 12, stat: Stat::Lp, delta: 50 }));
        assert_eq!(parse_cmd("  TAKE 12 Energy 5 "), Ok(Cmd::Adjust { id: 12, stat: Stat::Energy, delta: -5 }));
        assert_eq!(parse_cmd("give 3 stamina 1"), Ok(Cmd::Adjust { id: 3, stat: Stat::Stamina, delta: 1 }));
        assert_eq!(parse_cmd("give 3 larp 1000000"), Ok(Cmd::Adjust { id: 3, stat: Stat::Lp, delta: 1_000_000 }));
        assert_eq!(parse_cmd("give 3 cash 250"), Ok(Cmd::Adjust { id: 3, stat: Stat::Cash, delta: 250 }));
        assert_eq!(parse_cmd("take 3 Money 40"), Ok(Cmd::Adjust { id: 3, stat: Stat::Cash, delta: -40 }));
        assert_eq!(parse_cmd("take 3 wallet 1"), Ok(Cmd::Adjust { id: 3, stat: Stat::Cash, delta: -1 }));
        assert_eq!(parse_cmd("tp 7 4000 5000.5"), Ok(Cmd::Teleport { id: 7, x: 4000.0, y: 5000.5 }));
        assert_eq!(parse_cmd("teleport 7 0 10000"), Ok(Cmd::Teleport { id: 7, x: 0.0, y: 10000.0 }));
        assert_eq!(parse_cmd("event 2500 2500"), Ok(Cmd::Event { x: 2500.0, y: 2500.0, secs: DEFAULT_EVENT_SECS }));
        assert_eq!(parse_cmd("event 2500 2500 30"), Ok(Cmd::Event { x: 2500.0, y: 2500.0, secs: 30 }));
        assert_eq!(parse_cmd("event end"), Ok(Cmd::EventEnd));
        assert_eq!(parse_cmd("Event STOP"), Ok(Cmd::EventEnd));
    }

    #[test]
    fn bad_commands_are_refused() {
        for bad in [
            "",
            "   ",
            "kick 3",
            "give",
            "give 12 lp",
            "give 12 lp 50 extra",
            "give 0 lp 5",
            "give -1 lp 5",
            "give x lp 5",
            "give 4294967296 lp 5",
            "give 12 gold 5",
            "give 12 lp 0",
            "give 12 lp -5",
            "give 12 lp +5",
            "give 12 lp 2.5",
            "give 12 lp 1e3",
            "give 12 lp 1000001",
            "take 12 lp 99999999999",
            "tp 7 4000",
            "tp 7 -1 50",
            "tp 7 50 10000.1",
            "tp 7 NaN 50",
            "tp 7 inf 50",
            "tp 7 50 abc",
            "event 1 2 0",
            "event 1 2 3601",
            "event 1 2 x",
            "event end now",
            "event 20000 5",
        ] {
            assert!(parse_cmd(bad).is_err(), "{bad:?} should be refused");
        }
        assert!(parse_cmd(&format!("give 1 lp {}", "1".repeat(300))).unwrap_err().contains("too long"));
    }

    #[test]
    fn requests_parse_with_limits() {
        let mut r = std::io::Cursor::new(b"GET /api/snapshot?x=1 HTTP/1.1\r\nHost: 127.0.0.1:7999\r\nAuthorization: Bearer abc\r\n\r\n".to_vec());
        let q = read_request(&mut r).unwrap();
        assert_eq!((q.method.as_str(), q.path.as_str()), ("GET", "/api/snapshot?x=1"));
        assert_eq!(q.header("authorization"), Some("Bearer abc"));
        assert_eq!(q.header("HOST"), Some("127.0.0.1:7999"));
        let mut r = std::io::Cursor::new(b"POST /api/cmd HTTP/1.1\r\nContent-Length: 13\r\n\r\ngive 1 lp 50".to_vec());
        assert_eq!(read_request(&mut r).unwrap_err(), 400); // body shorter than its length
        let mut r = std::io::Cursor::new(b"POST /api/cmd HTTP/1.1\r\nContent-Length: 12\r\n\r\ngive 1 lp 50".to_vec());
        assert_eq!(read_request(&mut r).unwrap().body, b"give 1 lp 50");
        let mut r = std::io::Cursor::new(format!("POST /api/login HTTP/1.1\r\nContent-Length: {}\r\n\r\n", MAX_BODY + 1).into_bytes());
        assert_eq!(read_request(&mut r).unwrap_err(), 413);
        let mut big = b"GET / HTTP/1.1\r\nX: ".to_vec();
        big.extend(std::iter::repeat_n(b'a', MAX_HEAD + 10));
        big.extend_from_slice(b"\r\n\r\n");
        assert_eq!(read_request(&mut std::io::Cursor::new(big)).unwrap_err(), 431);
        assert_eq!(read_request(&mut std::io::Cursor::new(b"nonsense\r\n\r\n".to_vec())).unwrap_err(), 400);
        assert_eq!(read_request(&mut std::io::Cursor::new(b"GET / HTTP/1.1\r\nbad header\r\n\r\n".to_vec())).unwrap_err(), 400);
    }

    #[test]
    fn host_check() {
        assert!(host_ok(Some("127.0.0.1:7999"), 7999, true));
        assert!(host_ok(Some("localhost:7999"), 7999, true));
        assert!(host_ok(Some("LOCALHOST"), 7999, true));
        assert!(host_ok(Some("[::1]:7999"), 7999, true));
        assert!(!host_ok(Some("127.0.0.1:8000"), 7999, true));
        assert!(!host_ok(Some("evil.example:7999"), 7999, true));
        assert!(!host_ok(None, 7999, true));
        assert!(host_ok(Some("10.0.0.5:7999"), 7999, false));
    }

    #[test]
    fn json_strings_are_escaped() {
        let mut o = String::new();
        json_str(&mut o, "a\"b\\c\n<script>&\u{2028}");
        assert_eq!(o, "\"a\\\"b\\\\c\\u000a\\u003cscript\\u003e\\u0026\\u2028\"");
    }

    #[test]
    fn a_teleported_player_is_the_same_player() {
        use crate::net::{ConnShared, Outbox};
        use std::sync::atomic::AtomicBool;
        let mut w = World::new(1, TerrainMap::open());
        for (i, n) in ["Alice", "Bob"].iter().enumerate() {
            let peer = Peer::Tcp(Arc::new(ConnShared { out: Mutex::new(Outbox::default()), kill: AtomicBool::new(false) }));
            w.add_player(i as u32 + 10, peer, n);
        }
        let id = w.ids[0];
        {
            let p = w.players[0].as_mut().unwrap();
            (p.use_total, p.last_use, p.chat_ready) = (77, Some(5), 9);
            p.co.add_cash(1234);
            p.co.rp = 650;
            p.co.unlocked = 0b100;
            p.co.hq = vec![(1, 2, 3)];
            p.co.energy.value = 42;
        }
        w.layers[0] = 0;
        let before = |w: &World, s: usize| {
            let p = w.players[s].as_ref().unwrap();
            (p.conn, p.use_total, p.last_use, p.chat_ready, p.co.cash, p.co.rp, p.co.unlocked, p.co.hq.clone(), p.co.energy.value, w.layers[s], w.names[s].clone())
        };
        let was = before(&w, 0);
        let (x, y) = (w.xs[0], w.ys[0]);
        let to = (if x < 5000.0 { x + 1000.0 } else { x - 1000.0 }, y);
        let (tx, rx) = mpsc::sync_channel(1);
        drop(tx);
        let mut link = Link { rx, shared: Arc::new(Shared { snap: Mutex::new(None), polled: AtomicU64::new(0) }), last_snap: None, since: HashMap::new() };
        link.teleport(&mut w, id, to.0, to.1).unwrap();

        let new = w.id_slot[&id];
        assert_ne!(new, 0);
        assert!(!w.alive[0] && w.alive[new] && w.players[0].is_none());
        assert_eq!(w.conn_slot[&was.0], new);
        assert_eq!(before(&w, new), was);
        assert_eq!((w.xs[new], w.ys[new]), to);
        for v in &mut w.views {
            v.events.clear();
        }
        w.on_board_req(new, BY_LP);
        let mut boards = 0;
        for_each_frame(&w.views[new].events, |op, _| {
            boards += (op == S_BOARD) as u32;
            true
        })
        .unwrap();
        assert_eq!(boards, 1, "the moved player can ask for the board");
    }

}
