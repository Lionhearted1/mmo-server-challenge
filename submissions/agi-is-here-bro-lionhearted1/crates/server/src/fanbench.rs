//! Offline fan-out benchmark and byte-identity checks for the UDP path
//! (test-only). A crowd world with real UDP sessions: encode_and_grid() +
//! fanout() per tick, sends either skipped (FANBENCH_SEND=none), sent to a
//! sink (veth: 10.99.0.2, lo: an unread local socket) or captured per client.
//!
//! Run the benchmark:
//!   cargo test --release -p tide-server fanbench_crowd -- --ignored --nocapture
//! env: FANBENCH_N (24000), FANBENCH_DISC (9700), FANBENCH_TICKS (200),
//!      FANBENCH_THREADS (rayon threads, default all), FANBENCH_SEND (veth|lo|none),
//!      FANBENCH_FLAGS (space-separated feature flags, see `apply_flags`),
//!      FANBENCH_SIMD_LEVEL (simd::init level; unset = scalar masks, the server's default is auto)

use super::*;
use crate::udp::testkit;
use std::net::{SocketAddr, UdpSocket};
use std::sync::Mutex;

/// One capture at a time (CAPTURE and NOSEND are process-wide).
pub(super) static SERIAL: Mutex<()> = Mutex::new(());

const SOCKS: usize = 16;

/// The run.sh fan-out: history, simd, zsort, prefetch, chunks x16, direct packing,
/// GSO 46, batch 16. `flags` turns on experimental options by name.
pub(super) fn ship_cfg(w: &mut World, flags: &str) {
    w.fan = fan::Cfg {
        by_viewer: true,
        by_history: true,
        by_socket: true,
        chunks: 16,
        pin: false,
        simd: true,
        prefetch: true,
        zsort: true,
        keep: 155.0,
        narrow: true,
        direct: true,
        cell_order: false,
        ..w.fan
    };
    apply_flags(w, flags);
    crate::udp::set_send_tuning(46, 500, env_or("FANBENCH_BATCH", 16usize), 2);
    w.udp = true;
}

/// Experimental options by name (each new flag adds its name here).
pub(super) fn apply_flags(w: &mut World, flags: &str) {
    use crate::udp::*;
    let mut lean = 0;
    for f in flags.split_whitespace() {
        match f {
            "tx-lean" => lean |= LEAN_DEFAULT,
            "tx-lean-pool" => lean |= LEAN_POOL,
            "tx-lean-split" => lean |= LEAN_SPLIT,
            "tx-lean-ring" => lean |= LEAN_RING,
            "tx-lean-inline" => lean |= LEAN_INLINE,
            "tx-lean-bcast" => lean |= LEAN_RING | LEAN_BCAST,
            "build-fast" => w.fan.build_fast = true,
            "info-table" => w.fan.info_table = true,
            // test only: STATE frames packed by the UDP layer (exercises Packer)
            "pack-copy" => w.fan.direct = false,
            _ => panic!("unknown FANBENCH flag {f}"),
        }
    }
    set_tx_lean(lean);
}

pub(super) struct Crowd {
    pub w: World,
    pub sess: Vec<Arc<crate::udp::Session>>,
    home: Vec<(f32, f32, f32)>,
    sink: SocketAddr,
    next_conn: u32,
    _sink_sock: Option<UdpSocket>,
}

fn sink(kind: &str) -> (SocketAddr, Option<UdpSocket>) {
    match kind {
        // ifb3 (10.97.0.1/24, tx-udp-segmentation off, NOARP): software GSO, a qdisc,
        // then the device frees each skb, close to a NIC's tx path; nothing is received
        "ifb" => ("10.97.0.2:9000".parse().unwrap(), None),
        "lo" => {
            let s = UdpSocket::bind("127.0.0.1:0").unwrap();
            (s.local_addr().unwrap(), Some(s))
        }
        // veth pair (va 10.99.0.1, vb with a static neighbour 10.99.0.2): the far
        // end drops everything; "none" never reaches the kernel anyway
        _ => ("10.99.0.2:9000".parse().unwrap(), None),
    }
}

/// xorshift in [0, 1)
fn rnd(s: &mut u32) -> f32 {
    *s ^= *s << 13;
    *s ^= *s >> 17;
    *s ^= *s << 5;
    (*s >> 8) as f32 / (1u32 << 24) as f32
}

impl Crowd {
    /// `n` UDP players, `disc` of them in a 300-unit disc, the rest spread over the map.
    pub fn new(n: usize, disc: usize, send: &str, flags: &str) -> Crowd {
        testkit::sockets(SOCKS);
        // the server calls simd::init (default auto = AVX2); the tests never did, so
        // masks ran scalar. FANBENCH_SIMD_LEVEL=auto|avx2|avx512|scalar picks one.
        if let Ok(l) = std::env::var("FANBENCH_SIMD_LEVEL") {
            crate::simd::init(&l);
        }
        let mut w = World::new(7, TerrainMap::open());
        (w.rng, w.game_rng, w.opp_seed) = (SplitMix64(1), SplitMix64(2), 3);
        ship_cfg(&mut w, flags);
        let (sink, sock) = sink(send);
        let mut c = Crowd { w, sess: Vec::new(), home: Vec::new(), sink, next_conn: 1, _sink_sock: sock };
        let mut s = 0x1234_5678u32;
        for i in 0..n {
            let h = Self::home_for(i, n, disc, &mut s);
            c.join(h);
        }
        c
    }

    fn home_for(i: usize, n: usize, disc: usize, s: &mut u32) -> (f32, f32, f32) {
        // interleave disc and spread players across slots (as joins would)
        let in_disc = (i * disc) / n != ((i + 1) * disc) / n;
        let ph = rnd(s) * 6.283;
        if in_disc {
            let (r, a) = (130.0 * rnd(s).sqrt(), rnd(s) * 6.283);
            (5000.0 + r * a.cos(), 5000.0 + r * a.sin(), ph)
        } else {
            (300.0 + rnd(s) * 9400.0, 300.0 + rnd(s) * 9400.0, ph)
        }
    }

    fn join(&mut self, h: (f32, f32, f32)) {
        let conn = self.next_conn;
        self.next_conn += 1;
        let sess = testkit::session(conn, conn as usize % SOCKS, self.sink);
        self.w.add_player(conn, Peer::Udp(sess.clone()), "p");
        let slot = self.w.conn_slot[&conn];
        (self.w.xs[slot], self.w.ys[slot]) = (h.0, h.1);
        if self.home.len() <= slot {
            self.home.resize(slot + 1, (0.0, 0.0, 0.0));
            self.sess.resize(slot + 1, sess.clone());
        }
        self.home[slot] = h;
        self.sess[slot] = sess;
    }

    /// Move everyone (at most 4 units a tick around its home), flip a few states,
    /// and swap `churn` players for new ones.
    pub fn step(&mut self, churn: usize) {
        let t = self.w.tick as f32;
        let mut s = 0xdead_beefu32 ^ self.w.tick.wrapping_mul(2_654_435_761);
        for q in 0..self.w.alive.len() {
            if !self.w.alive[q] {
                continue;
            }
            let (hx, hy, ph) = self.home[q];
            self.w.xs[q] = hx + 20.0 * (0.2 * t + ph).sin();
            self.w.ys[q] = hy + 20.0 * (0.2 * t + ph).cos();
            self.w.move_seq[q] = self.w.move_seq[q].wrapping_add(1);
            if rnd(&mut s) < 0.02 {
                self.w.states[q] ^= 1;
            }
        }
        let n = self.w.alive.len();
        for _ in 0..churn {
            let q = (rnd(&mut s) * n as f32) as usize % n;
            if self.w.alive[q] {
                let h = self.home[q];
                self.w.remove_player(q);
                self.join(h);
            }
        }
    }

    /// One sent tick; returns (encode, fanout) times.
    pub fn tick(&mut self, stats: &NetStats) -> (Duration, Duration) {
        let t0 = Instant::now();
        self.w.encode_and_grid();
        let t1 = Instant::now();
        self.w.fanout(stats);
        let t2 = Instant::now();
        self.w.end_tick();
        for (q, s) in self.sess.iter().enumerate() {
            if self.w.alive[q] {
                testkit::ack_all(s);
            }
        }
        (t1 - t0, t2 - t1)
    }
}

/// Every byte each client (by session id) was sent over `ticks` ticks, with
/// three players joining or leaving each tick.
pub(super) fn capture(n: usize, disc: usize, ticks: u32, flags: &str) -> HashMap<u32, Vec<u8>> {
    let stats = NetStats::default();
    let mut c = Crowd::new(n, disc, "none", flags);
    *testkit::CAPTURE.lock().unwrap() = Some(HashMap::new());
    for _ in 0..ticks {
        c.step(3);
        c.tick(&stats);
    }
    testkit::CAPTURE.lock().unwrap().take().unwrap()
}

/// Compare two captures client by client; panics with the first difference.
pub(super) fn assert_same(a: &HashMap<u32, Vec<u8>>, b: &HashMap<u32, Vec<u8>>, what: &str) {
    assert_eq!(a.len(), b.len(), "{what}: different client count");
    let mut total = 0;
    for (id, x) in a {
        let y = b.get(id).unwrap_or_else(|| panic!("{what}: client {id} missing"));
        if x != y {
            let at = x.iter().zip(y.iter()).position(|(p, q)| p != q).unwrap_or(x.len().min(y.len()));
            panic!("{what}: client {id} differs at byte {at} (datagram {}), lengths {} vs {}", at / 1400, x.len(), y.len());
        }
        total += x.len();
    }
    assert!(total > 1_000_000, "{what}: too little traffic to compare ({total} bytes)");
    eprintln!("{what}: {} clients, {:.1} MB identical", a.len(), total as f64 / 1e6);
}

fn env_or<T: std::str::FromStr>(k: &str, d: T) -> T {
    std::env::var(k).ok().and_then(|v| v.parse().ok()).unwrap_or(d)
}

/// The capture harness is deterministic: two baseline runs send the same bytes.
#[test]
fn udp_capture_is_deterministic() {
    let _g = SERIAL.lock().unwrap_or_else(|e| e.into_inner());
    let a = capture(3000, 1200, 40, "");
    let b = capture(3000, 1200, 40, "");
    assert_same(&a, &b, "baseline vs baseline");
}

/// `--tx-lean` sends exactly the baseline's bytes, datagram for datagram,
/// with clients over --gso-segs (sliced sends) in the mix.
#[test]
fn tx_lean_sends_the_same_bytes() {
    let _g = SERIAL.lock().unwrap_or_else(|e| e.into_inner());
    let base = capture(3000, 1200, 40, "");
    assert_same(&base, &capture(3000, 1200, 40, "tx-lean"), "baseline vs tx-lean");
    assert_same(&base, &capture(3000, 1200, 40, "tx-lean tx-lean-bcast"), "baseline vs tx-lean+bcast");
    let s0 = testkit::SLICED.load(Ordering::Relaxed);
    let dense = capture(6000, 3000, 30, "");
    let sliced = testkit::SLICED.load(Ordering::Relaxed) - s0;
    eprintln!("dense: {sliced} client ticks over --gso-segs");
    assert!(sliced > 100, "too few clients over --gso-segs: the sliced path is not exercised");
    assert_same(&dense, &capture(6000, 3000, 30, "tx-lean"), "dense baseline vs tx-lean");
    for f in ["tx-lean-pool", "tx-lean-split", "tx-lean-ring", "tx-lean-inline"] {
        assert_same(&dense, &capture(6000, 3000, 30, f), f);
    }
    crate::udp::set_tx_lean(0);
}

/// `--build-fast` and `--info-table` send exactly the baseline's bytes.
#[test]
fn build_fast_sends_the_same_bytes() {
    let _g = SERIAL.lock().unwrap_or_else(|e| e.into_inner());
    let a = capture(3000, 1200, 40, "");
    let b = capture(3000, 1200, 40, "build-fast info-table");
    assert_same(&a, &b, "baseline vs build-fast info-table");
}

/// An INFO row holds exactly the frame finish() would build; a name too long
/// for the row leaves it empty (built the old way).
#[test]
fn info_rows_match_built_frames() {
    for name in ["p", "Founder123", "abcdefghijklmnopqrstuvw", "abcdefghijklmnopqrstuvwx", "abcdefghijklmnopqrstuvwxy", "ünïcödé"] {
        let mut f = Vec::new();
        let a = begin(&mut f, S_INFO);
        f.u32(0xdead_beef).str(name);
        end(&mut f, a);
        let r = fan::InfoRow::new(0xdead_beef, name);
        if f.len() <= 32 {
            assert_eq!(&r.0[..f.len()], &f[..], "{name}");
            assert_eq!(u16::from_le_bytes([r.0[0], r.0[1]]) as usize + 2, f.len());
        } else {
            assert_eq!(r.0, [0u8; 32], "{name}");
        }
    }
}

/// Larger world, more ticks (ignored by default: slow).
#[test]
#[ignore]
fn build_fast_sends_the_same_bytes_big() {
    let _g = SERIAL.lock().unwrap_or_else(|e| e.into_inner());
    let flags = std::env::var("FANBENCH_FLAGS").unwrap_or_else(|_| "build-fast info-table".into());
    let a = capture(12000, 4800, 30, "");
    let b = capture(12000, 4800, 30, &flags);
    assert_same(&a, &b, "baseline vs flags (big)");
}

/// The crowd benchmark (ignored by default: run with --release --ignored --nocapture).
#[test]
#[ignore]
fn fanbench_crowd() {
    let _g = SERIAL.lock().unwrap_or_else(|e| e.into_inner());
    let n = env_or("FANBENCH_N", 24_000usize);
    let disc = env_or("FANBENCH_DISC", 9_700usize);
    let ticks = env_or("FANBENCH_TICKS", 200u32);
    let threads = env_or("FANBENCH_THREADS", 0usize);
    let send = std::env::var("FANBENCH_SEND").unwrap_or_else(|_| "veth".into());
    let flags = std::env::var("FANBENCH_FLAGS").unwrap_or_default();
    testkit::NOSEND.store(send == "none", Ordering::Relaxed);
    let pool = rayon::ThreadPoolBuilder::new().num_threads(threads).build().unwrap();
    let stats = NetStats::default();
    let mut c = Crowd::new(n, disc, &send, &flags);
    let warm = 24;
    let (mut enc, mut fan, mut busy) = (Duration::ZERO, Duration::ZERO, 0u64);
    let mut fans = Vec::new();
    let (mut calls0, mut b0, mut ru0) = (0, 0, 0.0);
    let rusage = || {
        let mut r: libc::rusage = unsafe { std::mem::zeroed() };
        unsafe { libc::getrusage(libc::RUSAGE_SELF, &mut r) };
        let tv = |t: libc::timeval| t.tv_sec as f64 * 1e3 + t.tv_usec as f64 / 1e3;
        (tv(r.ru_utime), tv(r.ru_stime))
    };
    let t_start = Instant::now();
    pool.install(|| {
        for i in 0..warm + ticks {
            if i == warm {
                calls0 = crate::udp::sendmmsg_calls();
                b0 = stats.bytes_out.load(Ordering::Relaxed);
                ru0 = rusage().0 + rusage().1;
                eprintln!("FANBENCH warm after {:.1} s", t_start.elapsed().as_secs_f64());
            }
            c.step(5);
            let (e, f) = c.tick(&stats);
            if i >= warm {
                enc += e;
                fan += f;
                fans.push(f.as_secs_f64() * 1e3);
                busy += c.w.busy.1 * pool.current_num_threads() as u64;
            }
        }
    });
    let bytes = stats.bytes_out.load(Ordering::Relaxed) - b0;
    let (ru_u, ru_s) = rusage();
    let proc_ms = (ru_u + ru_s - ru0) / ticks as f64;
    fans.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let ms = |d: Duration| d.as_secs_f64() * 1e3 / ticks as f64;
    eprintln!(
        "FANBENCH n {n} disc {disc} ticks {ticks} threads {} send {send} flags [{flags}] | encode {:.3} ms | fanout mean {:.3} ms median {:.3} ms | worker cpu {:.3} ms/tick | {:.1} MB/tick | sendmmsg {}/tick | process cpu {proc_ms:.1} ms/tick",
        pool.current_num_threads(),
        ms(enc),
        ms(fan),
        fans[fans.len() / 2],
        busy as f64 / 1e6 / ticks as f64,
        bytes as f64 / 1e6 / ticks as f64,
        (crate::udp::sendmmsg_calls() - calls0) / ticks as u64,
    );
    testkit::NOSEND.store(false, Ordering::Relaxed);
}

/// All the new fan-out flags together send exactly the baseline's datagrams,
/// in a crowd dense enough that clients overflow one GSO message.
#[test]
fn all_new_flags_send_the_same_bytes() {
    let _g = SERIAL.lock().unwrap_or_else(|e| e.into_inner());
    let all = "tx-lean build-fast info-table";
    let base = capture(6000, 3000, 30, "");
    assert_same(&base, &capture(6000, 3000, 30, all), "baseline vs all new flags (dense)");
    assert_same(&capture(3000, 1200, 40, ""), &capture(3000, 1200, 40, all), "baseline vs all new flags");
    apply_flags(&mut World::new(7, TerrainMap::open()), "");
}
