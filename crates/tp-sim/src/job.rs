//! Clocks and jobs (DESIGN section 6): progress is a deadline on a clock.

use crate::snap::Snap;
use crate::wheel::TimerEvent;
use std::cmp::Reverse;
use std::collections::BinaryHeap;
use tp_base::*;

/// One tick at full speed, in clock units (Q20).
pub const CLOCK_ONE: u64 = 1 << 20;

dense_id!(/// A clock. Zero is the world clock; the rest belong to power networks.
    ClockId, u32);
impl ClockId {
    pub const WORLD: ClockId = ClockId(0);
    /// Stands still. Everything electric without a network is on it.
    pub const FROZEN: ClockId = ClockId(1);
}
impl Snap for ClockId {
    fn put(&self, w: &mut Writer) {
        w.u32(self.0)
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(ClockId(r.u32()?))
    }
    fn feed(&self, h: &mut Hasher64) {
        h.u32(self.0)
    }
}

/// `(end, entity, token)`, smallest first.
type Queue = BinaryHeap<Reverse<(u64, EntityId, u32)>>;

/// All clocks. `stage_power` sets the steps, then every clock advances once.
#[derive(Clone, Debug)]
pub struct Clocks {
    value: Vec<u64>,
    /// Units each clock gains per tick: its satisfaction, at most `CLOCK_ONE`.
    step: Vec<u64>,
    /// Advances done. In tick `t` this is `t` before `stage_power`, then `t + 1`.
    advances: u64,
    /// Deadlines waiting on a clock that is not at full speed.
    queue: Vec<Queue>,
    /// Clocks with a non-empty queue, ascending. Derived.
    active: Vec<u32>,
    /// Clocks whose step may have changed since each of those who follow it
    /// last looked. Derived.
    moved: [Vec<u32>; FOLLOWERS],
}

/// Those who want to know when a clock changes its pace. Networks that merged
/// leave their clocks behind, so there are far more clocks than networks, and
/// nobody may look at all of them in every tick.
#[derive(Clone, Copy)]
pub(crate) enum Follower {
    Watch = 0,
    Circuits = 1,
}
const FOLLOWERS: usize = 2;

impl Default for Clocks {
    fn default() -> Self {
        Clocks { value: vec![0; 2], step: vec![CLOCK_ONE, 0], advances: 0, queue: vec![Queue::new(); 2], active: vec![], moved: Default::default() }
    }
}

impl Snap for Clocks {
    fn put(&self, w: &mut Writer) {
        self.value.put(w);
        self.step.put(w);
        self.advances.put(w);
        self.sorted_queues().put(w);
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let (value, step, advances): (Vec<u64>, Vec<u64>, u64) = (Snap::get(r)?, Snap::get(r)?, r.u64()?);
        if value.len() < 2 || value.len() != step.len() {
            return Err(SnapError::Invalid("clocks"));
        }
        let all: Vec<u32> = (0..value.len() as u32).collect();
        let mut c = Clocks { queue: vec![Queue::new(); value.len()], value, step, advances, active: vec![], moved: [all.clone(), all] };
        let queues: Vec<Vec<QueueEntry>> = Snap::get(r)?;
        if queues.len() != c.queue.len() {
            return Err(SnapError::Invalid("clock queues"));
        }
        for (i, q) in queues.into_iter().enumerate() {
            if !q.is_empty() {
                c.active.push(i as u32);
            }
            c.queue[i] = q.into_iter().map(|(end, e)| Reverse((end, e.entity, e.token))).collect();
        }
        Ok(c)
    }
    fn feed(&self, h: &mut Hasher64) {
        self.value.feed(h);
        self.step.feed(h);
        self.advances.feed(h);
        self.sorted_queues().feed(h);
    }
}

/// Saved form of a queue entry.
type QueueEntry = (u64, TimerEvent);

impl Clocks {
    /// Queue contents in pop order, which does not depend on heap layout.
    fn sorted_queues(&self) -> Vec<Vec<QueueEntry>> {
        let sorted = |q: &Queue| {
            let mut v: Vec<_> = q.iter().map(|e| e.0).collect();
            v.sort_unstable();
            v.into_iter().map(|(end, entity, token)| (end, TimerEvent { entity, token })).collect()
        };
        self.queue.iter().map(sorted).collect()
    }
    #[inline]
    pub fn value(&self, c: ClockId) -> u64 {
        self.value[c.idx()]
    }
    // --- robots ---
    /// Every clock's value, by clock id.
    pub(crate) fn values(&self) -> &[u64] {
        &self.value
    }
    /// Units gained in the last tick.
    pub fn step(&self, c: ClockId) -> u64 {
        self.step[c.idx()]
    }
    /// Seam for the power stage: a new clock for a network's consumer class.
    pub(crate) fn add(&mut self) -> ClockId {
        self.value.push(0);
        self.step.push(CLOCK_ONE);
        self.queue.push(Queue::new());
        ClockId(self.value.len() as u32 - 1)
    }
    /// Seam for the power stage: this tick's satisfaction, before `advance`.
    pub(crate) fn set_step(&mut self, c: ClockId, step: u64) {
        debug_assert!(c != ClockId::WORLD && step <= CLOCK_ONE);
        if self.step[c.idx()] != step {
            self.step[c.idx()] = step;
            self.moved.iter_mut().for_each(|m| m.push(c.0));
        }
    }
    /// Bring `known` up to date, what a follower keeps of every clock's step,
    /// and call `news(old, new)` for each clock whose `kind` of step changed;
    /// `old` is `None` for one that is new.
    pub(crate) fn follow<T: Copy + PartialEq>(
        &mut self,
        who: Follower,
        known: &mut Vec<T>,
        kind: impl Fn(u64) -> T,
        mut news: impl FnMut(Option<T>, T),
    ) {
        for &s in &self.step[known.len()..] {
            known.push(kind(s));
            news(None, kind(s));
        }
        for c in self.moved[who as usize].drain(..) {
            let (old, new) = (known[c as usize], kind(self.step[c as usize]));
            if old != new {
                known[c as usize] = new;
                news(Some(old), new);
            }
        }
    }
    /// Set a clock outright: at a topology change, or right after `advance`.
    pub(crate) fn set_value(&mut self, c: ClockId, value: u64) {
        self.value[c.idx()] = value;
    }
    pub(crate) fn advance(&mut self) {
        for (v, s) in self.value.iter_mut().zip(&self.step) {
            *v += s;
        }
        self.advances += 1;
    }

    /// The tick a job finishes if its clock runs at full speed until then, or
    /// `None` if the clock is slow already and the job belongs in its queue.
    #[inline]
    pub fn due(&self, job: &Job) -> Option<Tick> {
        if self.step[job.clock.idx()] != CLOCK_ONE {
            return None;
        }
        let left = job.end.saturating_sub(self.value(job.clock)).div_ceil(CLOCK_ONE);
        Some((self.advances + left).saturating_sub(1))
    }

    /// Wait in the clock's own queue, which costs nothing until it is due.
    pub(crate) fn enqueue(&mut self, job: &Job, id: EntityId, token: u32) {
        let c = job.clock.0;
        if let Err(at) = self.active.binary_search(&c) {
            self.active.insert(at, c);
        }
        self.queue[c as usize].push(Reverse((job.end, id, token)));
    }

    /// Next queued deadline that has been reached. `cursor` starts at zero.
    #[inline]
    pub(crate) fn pop_due(&mut self, cursor: &mut usize) -> Option<TimerEvent> {
        while let Some(&c) = self.active.get(*cursor) {
            let q = &mut self.queue[c as usize];
            match q.peek() {
                Some(&Reverse((end, entity, token))) if end <= self.value[c as usize] => {
                    q.pop();
                    return Some(TimerEvent { entity, token });
                }
                Some(_) => *cursor += 1,
                None => {
                    self.active.remove(*cursor);
                }
            }
        }
        None
    }
}

/// Clock units for a duration in ticks at full speed; at least one.
#[inline]
pub fn job_len(work_ticks: f64) -> u64 {
    f2i(work_ticks * CLOCK_ONE as f64 + 0.5).clamp(1, 1 << 62) as u64
}

/// The same rounded up, for work that is over only when more than its time has
/// passed: three crafts of 40/3 ticks must not take less than 40.
#[inline]
pub fn job_len_up(work_ticks: f64) -> u64 {
    let len = work_ticks * CLOCK_ONE as f64;
    let whole = f2i(len);
    (whole + (len > whole as f64) as i64).clamp(1, 1 << 62) as u64
}

state_struct! {
    /// `end - start` is always the length of one job at the machine's current
    /// speed, also while idle. `start` may wrap below zero near time zero.
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct Job {
        pub start: u64,
        pub end: u64,
        pub clock: ClockId,
    }
}

impl Job {
    pub fn idle(clock: ClockId, len: u64) -> Job {
        Job { start: 0, end: len, clock }
    }
    #[inline]
    pub fn length(&self) -> u64 {
        self.end.wrapping_sub(self.start)
    }
    /// The next job of the same length, starting at `start`.
    #[inline]
    pub fn begin(&mut self, start: u64) {
        let len = self.length();
        self.start = start;
        self.end = start.wrapping_add(len);
    }
    #[inline]
    pub fn done(&self, clock: u64) -> bool {
        clock >= self.end
    }
    /// The clock value at which a bar that stood at `bar` when the job started,
    /// and gains `gain` per job, reaches `full`. It keeps rising over the jobs
    /// that follow back to back.
    pub fn crossing(&self, bar: i32, gain: u32, full: u32) -> Option<u64> {
        if gain == 0 {
            return None;
        }
        let left = (full as i64 - bar as i64) as i128 * self.length() as i128;
        let gain = gain as i128;
        let ticks = left.div_euclid(gain) + (left.rem_euclid(gain) > 0) as i128;
        Some((self.start as i64 as i128 + ticks).clamp(0, 1 << 62) as u64)
    }
    /// What such a bar shows at `clock`.
    pub fn bar(&self, clock: u64, bar: i32, gain: u32) -> i32 {
        bar + (gain as u64 * self.progress(clock) as u64 / 65536) as i32
    }
    /// The machine's speed changed: a job now takes `len`. The fraction left at
    /// `clock` is preserved.
    pub fn rescale(&mut self, clock: u64, len: u64) {
        let old = self.length().max(1) as u128;
        let left = self.end.saturating_sub(clock) as u128;
        self.end = clock.min(self.end) + ((left * len as u128 + old / 2) / old) as u64;
        self.start = self.end.wrapping_sub(len);
    }
    /// The machine moved to a clock that reads `delta` more than its old one.
    /// The time left is unchanged.
    pub fn rehome(&mut self, clock: ClockId, delta: i64) {
        self.start = self.start.wrapping_add_signed(delta);
        self.end = self.end.wrapping_add_signed(delta);
        self.clock = clock;
    }
    /// Finished part in 1/65536, for renderers and GUIs.
    pub fn progress(&self, clock: u64) -> u32 {
        let left = self.end.saturating_sub(clock).min(self.length()) as u128;
        65536 - (left * 65536).div_ceil(self.length().max(1) as u128) as u32
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn length_is_exact_for_whole_ticks() {
        for n in 1..5000u64 {
            assert_eq!(job_len(1.0 / (1.0 / n as f64)), n * CLOCK_ONE);
        }
        assert_eq!(job_len(0.0), 1);
    }

    /// Two followers that look at different times, each held against one that
    /// looks at every clock.
    #[test]
    fn followers_of_clocks_miss_nothing() {
        let mut rng = Rng::new(8);
        let mut c = Clocks::default();
        let (mut known, mut plain) = ([vec![], vec![]], [vec![], vec![]]);
        let kind = |s: u64| s.div_ceil(CLOCK_ONE / 2) as u8;
        for t in 0..4000 {
            if rng.below(20) == 0 {
                c.add();
            }
            for _ in 0..rng.below(3) {
                let id = 1 + rng.below(c.step.len() as u32 - 1);
                c.set_step(ClockId(id), [0, 1, CLOCK_ONE / 2, CLOCK_ONE][rng.below(4) as usize]);
            }
            if t % 500 == 499 {
                let mut w = Writer::default();
                c.put(&mut w);
                c = Clocks::get(&mut Reader::new(&w.buf)).unwrap();
            }
            for (k, who) in [Follower::Watch, Follower::Circuits].into_iter().enumerate() {
                if rng.below(3) > 0 {
                    let (mut heard, mut there) = (vec![], vec![]);
                    c.follow(who, &mut known[k], kind, |old, new| heard.push((old, new)));
                    for (i, &s) in c.step.iter().enumerate() {
                        let old = plain[k].get(i).copied();
                        if old != Some(kind(s)) {
                            there.push((old, kind(s)));
                        }
                    }
                    plain[k] = c.step.iter().map(|&s| kind(s)).collect();
                    heard.sort_unstable();
                    there.sort_unstable();
                    assert_eq!((heard, &known[k]), (there, &plain[k]), "tick {t}");
                }
            }
        }
    }

    /// Many jobs at once, chained back to back, on a wheel and queues as the
    /// world runs them, against tick-by-tick evaluation.
    #[test]
    fn every_job_finishes_on_the_first_possible_tick() {
        use crate::wheel::Wheel;
        let mut rng = Rng::new(3);
        let (mut c, mut wheel) = (Clocks::default(), Wheel::default());
        let clocks = [ClockId::WORLD, c.add(), c.add(), c.add()];
        let mut jobs: Vec<Job> = vec![];
        for i in 0..400 {
            let j = Job::idle(clocks[i % 4], 1 + rng.below(90 * CLOCK_ONE as u32) as u64);
            wheel.schedule(c.due(&j).unwrap(), EntityId(i as u32), 0);
            jobs.push(j);
        }
        let (mut wasted, mut on_time, mut finished) = (0u32, [0u32; 5], 0u32);
        let one = CLOCK_ONE as u32;
        for t in 0..4000u64 {
            // Clock 1: steady half. Clock 2: anything. Clock 3: full, with blackouts.
            c.set_step(clocks[1], CLOCK_ONE / 2);
            c.set_step(clocks[2], rng.below(one + 1) as u64);
            c.set_step(clocks[3], if t / 500 % 2 == 1 { 0 } else { CLOCK_ONE });
            c.advance();
            let mut due: Vec<u32> = (0..400).filter(|&i| jobs[i as usize].done(c.value(jobs[i as usize].clock))).collect();
            let mut fired = vec![];
            let mut head = wheel.begin(t);
            while let Some(b) = wheel.next_block(&mut head) {
                for e in b.events() {
                    let j = &jobs[e.entity.idx()];
                    if j.done(c.value(j.clock)) {
                        on_time[j.clock.idx()] += 1;
                        fired.push(e.entity);
                    } else {
                        wasted += 1;
                        c.enqueue(j, e.entity, 0);
                    }
                }
            }
            let mut k = 0;
            while let Some(e) = c.pop_due(&mut k) {
                fired.push(e.entity);
            }
            for &e in &fired {
                let j = &mut jobs[e.idx()];
                while j.done(c.value(j.clock)) {
                    j.begin(j.end);
                    finished += 1;
                }
                match c.due(j) {
                    Some(at) => wheel.schedule(at, e, 0),
                    None => c.enqueue(j, e, 0),
                }
            }
            let mut fired: Vec<u32> = fired.iter().map(|e| e.0).collect();
            fired.sort_unstable();
            due.sort_unstable();
            assert_eq!(fired, due, "tick {t}");
        }
        assert!(on_time[0] > 5000 && finished > 15_000);
        // Only jobs caught mid-flight by a slowdown waste an event: one each.
        assert!(wasted < 300 + 4 * 100 + 100, "{wasted}");
    }

    #[test]
    fn rescale_keeps_the_fraction_and_rehome_keeps_the_time_left() {
        let mut j = Job::idle(ClockId::WORLD, 100 * CLOCK_ONE);
        j.begin(5 * CLOCK_ONE);
        let clock = 30 * CLOCK_ONE; // a quarter done
        j.rescale(clock, 200 * CLOCK_ONE);
        assert_eq!(j.end - clock, 150 * CLOCK_ONE);
        assert_eq!((j.length(), j.progress(clock)), (200 * CLOCK_ONE, 16384));
        j.rescale(clock, 100 * CLOCK_ONE);
        assert_eq!((j.end, j.start), (105 * CLOCK_ONE, 5 * CLOCK_ONE));

        let other = 7 * CLOCK_ONE;
        let mut k = j;
        k.rehome(ClockId(4), other as i64 - clock as i64);
        assert_eq!((k.end - other, k.length(), k.clock), (j.end - clock, j.length(), ClockId(4)));
        assert_eq!(k.progress(other), j.progress(clock));
        k.rehome(ClockId::WORLD, clock as i64 - other as i64);
        assert_eq!(k, j);
    }

    #[test]
    fn overshoot_is_kept_by_back_to_back_jobs() {
        // 2.5 jobs per tick: 100 ticks make exactly 250.
        let mut j = Job::idle(ClockId::WORLD, CLOCK_ONE * 2 / 5);
        j.begin(0);
        let mut n = 0;
        while j.done(100 * CLOCK_ONE) {
            n += 1;
            j.begin(j.end);
        }
        assert_eq!(n, 250);
    }
}
