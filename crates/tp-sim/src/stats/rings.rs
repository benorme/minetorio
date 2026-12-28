//! What some counters did over time, at eight levels of detail.

use super::NONE;
use crate::snap::Snap;
use tp_base::*;

pub const RINGS: usize = 8;
/// Points a ring holds.
pub const POINTS: usize = 300;
/// Ticks to a point: rings of 5 s, 1 min, 10 min, 1 h, 10 h, 50 h, 250 h and 1000 h.
pub const STEPS: [u64; RINGS] = [1, 12, 120, 720, 7200, 36_000, 180_000, 720_000];

/// Counters that share one piece of memory, so that adding a point to each is one short
/// run of writes.
const WIDTH: usize = 8;
type Block = [u32; RINGS * POINTS * WIDTH];

/// How often ring `r` has got a point by the end of tick `t` (counted from 1). Every ring
/// has its own remainder, so that no two of the slower ones do so in the same tick.
#[inline]
pub(super) fn folds(r: usize, t: Tick) -> u64 {
    (t + STEPS[r] - r as u64) / STEPS[r]
}
/// When ring `r` last got a point, or would have before the start: ticks before `t`.
pub(super) fn since_fold(r: usize, t: Tick) -> u64 {
    (t + STEPS[r] - r as u64) % STEPS[r]
}

/// 26 bits and a shift: exact up to 67 million, then to one part in as much.
#[inline]
fn pack(v: u64) -> u32 {
    let shift = 38u32.saturating_sub(v.leading_zeros());
    (v >> shift) as u32 | shift << 26
}
#[inline]
fn unpack(p: u32) -> u64 {
    ((p & 0x3FF_FFFF) as u64) << (p >> 26)
}

/// Counters with a history. A point is what a counter grew by meanwhile, or for a gauge
/// where it stood.
#[derive(Clone, Debug, Default)]
pub(super) struct Rings {
    /// Place of the counter, 0 for a slot not in use.
    pub(super) src: Vec<u32>,
    /// Tick in which it began; points before that are not its own.
    from: Vec<Tick>,
    /// All ones, or 0 for a gauge.
    keep: Vec<u64>,
    /// Where the counter stood when each ring last got a point.
    marks: [Vec<u64>; RINGS],
    blocks: Vec<Box<Block>>,
    free: Vec<u32>,
}

impl Rings {
    /// Begins the history of the counter at `src`, which stood at `mark` before.
    pub(super) fn open(&mut self, src: u32, t: Tick, mark: u64, gauge: bool) {
        let s = self.free.pop().unwrap_or_else(|| {
            let s = self.src.len() as u32;
            for _ in 0..WIDTH {
                self.src.push(0);
                self.from.push(0);
                self.keep.push(0);
                self.marks.iter_mut().for_each(|m| m.push(0));
            }
            self.blocks.push(vec![0; RINGS * POINTS * WIDTH].try_into().expect("a block"));
            self.free.extend((s + 1..s + WIDTH as u32).rev());
            s
        }) as usize;
        self.src[s] = src;
        self.from[s] = t;
        self.keep[s] = if gauge { 0 } else { u64::MAX };
        self.marks.iter_mut().for_each(|m| m[s] = if gauge { 0 } else { mark });
    }
    /// Ends the history of every counter from `lo` up to `hi`.
    pub(super) fn close(&mut self, lo: u32, hi: u32) {
        for s in 0..self.src.len() {
            if (lo..hi).contains(&self.src[s]) {
                self.src[s] = 0;
                self.keep[s] = 0;
                self.marks.iter_mut().for_each(|m| m[s] = 0);
                self.free.push(s as u32);
            }
        }
    }
    pub(super) fn is_gauge(&self, s: usize) -> bool {
        self.keep[s] == 0
    }
    pub(super) fn find(&self, src: u32) -> Option<usize> {
        self.src.iter().position(|&x| x == src)
    }
    /// Slots in use.
    pub(super) fn len(&self) -> usize {
        self.src.len() - self.free.len()
    }
    pub(super) fn heap_bytes(&self) -> usize {
        self.blocks.len() * size_of::<Block>() + self.src.capacity() * (20 + RINGS * 8)
    }

    /// The end of tick `t`: a point for every ring whose turn it is.
    #[inline]
    pub(super) fn tick(&mut self, t: Tick, counts: &[u64]) {
        for r in 0..RINGS {
            if since_fold(r, t) == 0 {
                self.fold(r, folds(r, t), counts);
            }
        }
    }
    fn fold(&mut self, r: usize, n: u64, counts: &[u64]) {
        let at = (r * POINTS + (n % POINTS as u64) as usize) * WIDTH;
        let lanes = self.src.chunks_exact(WIDTH).zip(self.keep.chunks_exact(WIDTH));
        let lanes = lanes.zip(self.marks[r].chunks_exact_mut(WIDTH));
        for (block, ((src, keep), marks)) in self.blocks.iter_mut().zip(lanes) {
            let out = &mut block[at..at + WIDTH];
            for k in 0..WIDTH {
                let now = counts[src[k] as usize];
                out[k] = pack(now.wrapping_sub(marks[k]));
                marks[k] = now & keep[k];
            }
        }
    }

    /// How many points of ring `r` are the counter's own.
    fn own(&self, s: usize, r: usize, t: Tick) -> usize {
        if self.src[s] == 0 {
            return 0;
        }
        // It began before the points of its first tick were added.
        (folds(r, t) - folds(r, self.from[s].max(1) - 1)).min(POINTS as u64) as usize
    }
    /// The last `n` full points of ring `r`, oldest first; 0 before it began.
    pub(super) fn points(&self, s: usize, r: usize, t: Tick, n: usize) -> impl Iterator<Item = u64> + '_ {
        let (own, last) = (self.own(s, r, t), folds(r, t));
        let (block, lane) = (&self.blocks[s / WIDTH], s % WIDTH);
        (0..n).rev().map(move |ago| match ago < own {
            true => unpack(block[(r * POINTS + ((last - ago as u64) % POINTS as u64) as usize) * WIDTH + lane]),
            false => 0,
        })
    }
    /// What came since the last full point.
    pub(super) fn part(&self, s: usize, r: usize, counts: &[u64]) -> u64 {
        counts[self.src[s] as usize].wrapping_sub(self.marks[r][s])
    }

    // --- snapshot: only what is the counter's own, in as few bytes as it fits ---

    pub(super) fn put(&self, t: Tick, w: &mut Writer) {
        w.u32(self.src.len() as u32);
        self.free.put(w);
        for s in (0..self.src.len()).filter(|&s| self.src[s] != 0) {
            self.src[s].put(w);
            self.from[s].put(w);
            (self.keep[s] == 0).put(w);
            for r in 0..RINGS {
                self.marks[r][s].put(w);
                let own = self.own(s, r, t);
                let points = || self.raw(s, r, t, own);
                let bytes = points().fold(0, |a, p| a | p).checked_ilog2().map_or(0, |b| b / 8 + 1);
                w.u8(bytes as u8);
                for p in points() {
                    p.to_le_bytes()[..bytes as usize].iter().for_each(|&b| w.u8(b));
                }
            }
        }
    }
    fn raw(&self, s: usize, r: usize, t: Tick, own: usize) -> impl Iterator<Item = u32> + '_ {
        let (block, lane, last) = (&self.blocks[s / WIDTH], s % WIDTH, folds(r, t));
        (0..own as u64).map(move |ago| block[(r * POINTS + ((last - ago) % POINTS as u64) as usize) * WIDTH + lane])
    }
    /// `counts` is as long as the sources may reach.
    pub(super) fn get(r: &mut Reader<'_>, t: Tick, counts: usize) -> Result<Rings, SnapError> {
        let need = |ok: bool| if ok { Ok(()) } else { Err(SnapError::Invalid("history")) };
        let n = r.u32()? as usize;
        let free: Vec<u32> = Snap::get(r)?;
        need(n % WIDTH == 0 && free.len() <= n && n - free.len() < counts)?;
        let mut used = vec![true; n];
        for &f in &free {
            need((f as usize) < n && std::mem::replace(&mut used[f as usize], false))?;
        }
        let mut s = Rings {
            src: vec![0; n],
            from: vec![0; n],
            keep: vec![0; n],
            marks: std::array::from_fn(|_| vec![0; n]),
            blocks: (0..n / WIDTH).map(|_| vec![0; RINGS * POINTS * WIDTH].try_into().expect("a block")).collect(),
            free,
        };
        for i in (0..n).filter(|&i| used[i]) {
            (s.src[i], s.from[i]) = (Snap::get(r)?, Snap::get(r)?);
            need(s.src[i] != NONE && (s.src[i] as usize) < counts && s.from[i] <= t)?;
            s.keep[i] = if bool::get(r)? { 0 } else { u64::MAX };
            for ring in 0..RINGS {
                s.marks[ring][i] = Snap::get(r)?;
                let bytes = r.u8()? as usize;
                need(bytes <= 4)?;
                let (own, last) = (s.own(i, ring, t), folds(ring, t));
                for ago in 0..own as u64 {
                    let mut p = [0; 4];
                    for b in &mut p[..bytes] {
                        *b = r.u8()?;
                    }
                    let at = ring * POINTS + ((last - ago) % POINTS as u64) as usize;
                    s.blocks[i / WIDTH][at * WIDTH + i % WIDTH] = u32::from_le_bytes(p);
                }
            }
        }
        Ok(s)
    }
    pub(super) fn feed(&self, t: Tick, h: &mut Hasher64) {
        self.free.feed(h);
        for s in (0..self.src.len()).filter(|&s| self.src[s] != 0) {
            self.src[s].feed(h);
            self.from[s].feed(h);
            self.keep[s].feed(h);
            for r in 0..RINGS {
                self.marks[r][s].feed(h);
                self.raw(s, r, t, self.own(s, r, t)).for_each(|p| h.u64(p as u64));
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn no_two_slow_rings_get_a_point_in_the_same_tick() {
        for t in 1..2_000_000 {
            assert!((1..RINGS).filter(|&r| since_fold(r, t) == 0).count() <= 1, "tick {t}");
        }
    }
    #[test]
    fn numbers_survive_packing() {
        for v in [0, 1, 255, (1 << 26) - 1, 1 << 26, u64::MAX, 0x1234_5678_9ABC] {
            let back = unpack(pack(v));
            assert!(back <= v && v - back <= v >> 25, "{v}");
            assert!(v >= 1 << 26 || back == v);
        }
    }
    /// Against a list of everything that ever happened.
    #[test]
    fn rings_hold_what_happened() {
        let mut rng = Rng::new(9);
        let (mut rings, mut counts) = (Rings::default(), vec![0u64; 12]);
        // Per counter: when it began and what it grew by in every tick since.
        let mut log: Vec<Option<(Tick, Vec<u64>)>> = vec![None; 12];
        for t in 1..=9000u64 {
            for c in 1..12 {
                let more = if rng.below(4) == 0 { rng.below(300) as u64 } else { 0 };
                if more > 0 && log[c].is_none() {
                    rings.open(c as u32, t, 0, false);
                    log[c] = Some((t, vec![]));
                }
                counts[c] += more;
                if let Some(l) = &mut log[c] {
                    l.1.push(more);
                }
            }
            rings.tick(t, &counts);
            if t % 3001 == 0 {
                // One makes way, and another gets its slot with old points in it.
                rings.close(4, 5);
                (log[4], counts[4]) = (None, 0);
            }
            if t % 1777 != 0 {
                continue;
            }
            let mut w = Writer::default();
            rings.put(t, &mut w);
            let again = Rings::get(&mut Reader::new(&w.buf), t, 12).unwrap();
            let sum = |r: &Rings| {
                let mut h = Hasher64::default();
                r.feed(t, &mut h);
                h.finish()
            };
            assert_eq!(sum(&again), sum(&rings));
            rings = again;
            for (c, l) in log.iter().enumerate().filter_map(|(c, l)| Some((c, l.as_ref()?))) {
                let s = rings.find(c as u32).unwrap();
                let grown = |lo: u64, hi: u64| -> u64 {
                    let at = |t: u64| (t.saturating_sub(l.0 - 1) as usize).min(l.1.len());
                    l.1[at(lo)..at(hi)].iter().sum()
                };
                for r in 0..RINGS {
                    let end = t.saturating_sub(since_fold(r, t));
                    for (i, p) in rings.points(s, r, t, POINTS).enumerate() {
                        let ago = (POINTS - 1 - i) as u64 * STEPS[r];
                        let hi = end.saturating_sub(ago);
                        assert_eq!(p, grown(hi.saturating_sub(STEPS[r]), hi), "counter {c} ring {r} point {i} at {t}");
                    }
                    if since_fold(r, t) <= t {
                        assert_eq!(rings.part(s, r, &counts), grown(end, t), "counter {c} ring {r} at {t}");
                    }
                }
            }
        }
    }
}
