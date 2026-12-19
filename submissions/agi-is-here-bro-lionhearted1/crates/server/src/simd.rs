//! Distance tests 8 (AVX2) or 16 (AVX-512) at a time. Every path does the same float
//! operations in the same order as the scalar one, so their results are identical.

use std::sync::atomic::{AtomicU8, Ordering};

const SCALAR: u8 = 0;
const AVX2: u8 = 1;
const AVX512: u8 = 2;
static LEVEL: AtomicU8 = AtomicU8::new(SCALAR);

/// Choose the instruction set (`--simd-level auto|avx2|avx512|scalar`; auto = AVX2 if
/// present, AVX-512 only when asked for). Falls back to scalar if the CPU lacks it or
/// if the chosen path disagrees with scalar on a self-test. Returns what's in use.
pub fn init(want: &str) -> &'static str {
    #[cfg(target_arch = "x86_64")]
    let level = {
        let avx2 = std::arch::is_x86_feature_detected!("avx2");
        let avx512 = std::arch::is_x86_feature_detected!("avx512f");
        match want {
            "avx512" if avx512 => AVX512,
            "avx512" | "avx2" | "auto" if avx2 => AVX2,
            _ => SCALAR,
        }
    };
    #[cfg(not(target_arch = "x86_64"))]
    let level = {
        let _ = want;
        SCALAR
    };
    LEVEL.store(level, Ordering::Relaxed);
    if level != SCALAR && !self_test() {
        LEVEL.store(SCALAR, Ordering::Relaxed);
        return "scalar (the SIMD self-test failed)";
    }
    match level {
        AVX512 => "avx512",
        AVX2 => "avx2",
        _ => "scalar",
    }
}

fn self_test() -> bool {
    let mut seed = 0x9E37_79B9_7F4A_7C15u64;
    let mut rnd = || {
        seed ^= seed << 13;
        seed ^= seed >> 7;
        seed ^= seed << 17;
        (seed >> 40) as f32 / (1u64 << 24) as f32 * 400.0
    };
    for n in 0..=64 {
        let xs: Vec<f32> = (0..n).map(|_| rnd()).collect();
        let mut ys: Vec<f32> = (0..n).map(|_| rnd()).collect();
        if n > 5 {
            ys[n / 2] = f32::NAN;
        }
        let (x, y) = (rnd(), rnd());
        for r2 in [50.0f32 * 50.0, 150.0 * 150.0] {
            if circle_mask(&xs, &ys, x, y, r2) != mask_scalar(&xs, &ys, x, y, r2) {
                return false;
            }
        }
    }
    true
}

/// Bit i is set when `(xs[i], ys[i])` is within `sqrt(r2)` of `(x, y)`; NaN never is.
/// At most 64 points.
#[inline]
pub fn circle_mask(xs: &[f32], ys: &[f32], x: f32, y: f32, r2: f32) -> u64 {
    debug_assert!(xs.len() <= 64 && ys.len() == xs.len());
    #[cfg(target_arch = "x86_64")]
    {
        match LEVEL.load(Ordering::Relaxed) {
            // SAFETY: init() only picks a level the CPU supports
            AVX512 => return unsafe { mask_avx512(xs, ys, x, y, r2) },
            AVX2 => return unsafe { mask_avx2(xs, ys, x, y, r2) },
            _ => {}
        }
    }
    mask_scalar(xs, ys, x, y, r2)
}

#[inline]
fn mask_scalar(xs: &[f32], ys: &[f32], x: f32, y: f32, r2: f32) -> u64 {
    let mut m = 0u64;
    for i in 0..xs.len() {
        let (dx, dy) = (xs[i] - x, ys[i] - y);
        if dx * dx + dy * dy <= r2 {
            m |= 1 << i;
        }
    }
    m
}

#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "avx2")]
unsafe fn mask_avx2(xs: &[f32], ys: &[f32], x: f32, y: f32, r2: f32) -> u64 {
    use std::arch::x86_64::*;
    let n = xs.len();
    let (cx, cy, lim) = (_mm256_set1_ps(x), _mm256_set1_ps(y), _mm256_set1_ps(r2));
    let mut m = 0u64;
    let mut i = 0;
    while i + 8 <= n {
        let dx = _mm256_sub_ps(_mm256_loadu_ps(xs.as_ptr().add(i)), cx);
        let dy = _mm256_sub_ps(_mm256_loadu_ps(ys.as_ptr().add(i)), cy);
        let d2 = _mm256_add_ps(_mm256_mul_ps(dx, dx), _mm256_mul_ps(dy, dy));
        m |= (_mm256_movemask_ps(_mm256_cmp_ps::<_CMP_LE_OQ>(d2, lim)) as u32 as u64) << i;
        i += 8;
    }
    if i < n {
        m |= mask_scalar(&xs[i..], &ys[i..], x, y, r2) << i;
    }
    m
}

#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "avx512f")]
unsafe fn mask_avx512(xs: &[f32], ys: &[f32], x: f32, y: f32, r2: f32) -> u64 {
    use std::arch::x86_64::*;
    let n = xs.len();
    let (cx, cy, lim) = (_mm512_set1_ps(x), _mm512_set1_ps(y), _mm512_set1_ps(r2));
    let mut m = 0u64;
    let mut i = 0;
    while i + 16 <= n {
        let dx = _mm512_sub_ps(_mm512_loadu_ps(xs.as_ptr().add(i)), cx);
        let dy = _mm512_sub_ps(_mm512_loadu_ps(ys.as_ptr().add(i)), cy);
        let d2 = _mm512_add_ps(_mm512_mul_ps(dx, dx), _mm512_mul_ps(dy, dy));
        m |= (_mm512_cmp_ps_mask::<_CMP_LE_OQ>(d2, lim) as u64) << i;
        i += 16;
    }
    if i < n {
        m |= mask_scalar(&xs[i..], &ys[i..], x, y, r2) << i;
    }
    m
}

/// Calls `f(start, end)` for each run of consecutive set bits in `m`.
#[inline]
pub fn for_runs(mut m: u64, mut f: impl FnMut(usize, usize)) {
    while m != 0 {
        let s = m.trailing_zeros() as usize;
        let run = (m >> s).trailing_ones() as usize;
        f(s, s + run);
        m = if s + run >= 64 { 0 } else { m & !(((1u64 << run) - 1) << s) };
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn self_test_passes() {
        assert!(!init("auto").starts_with("scalar (the"));
        assert!(self_test());
    }

    #[test]
    fn masks_match_scalar() {
        let mut seed = 12345u64;
        let mut rnd = || {
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            ((seed >> 33) as f32 / (1u64 << 31) as f32) * 400.0
        };
        for n in 0..=64 {
            let xs: Vec<f32> = (0..n).map(|_| rnd()).collect();
            let mut ys: Vec<f32> = (0..n).map(|_| rnd()).collect();
            if n > 3 {
                ys[2] = f32::NAN;
            }
            let (x, y, r2) = (200.0, 200.0, 150.0 * 150.0);
            assert_eq!(circle_mask(&xs, &ys, x, y, r2), mask_scalar(&xs, &ys, x, y, r2), "n = {n}");
        }
    }

    #[test]
    fn runs() {
        let mut got = Vec::new();
        for_runs(0b1110_0110_0001, |a, b| got.push((a, b)));
        assert_eq!(got, vec![(0, 1), (5, 7), (9, 12)]);
        let mut all = Vec::new();
        for_runs(u64::MAX, |a, b| all.push((a, b)));
        assert_eq!(all, vec![(0, 64)]);
    }
}
