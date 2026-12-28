//! Pipes that hold too little for everybody, or have too little room.
//!
//! A box fills from its pipe, and empties into it, a little in every tick. How
//! fast was measured on 753 machines over 400 ticks of the reference save: for
//! each of its openings four fifths of the box's size times the part of the
//! pipe that is full, when it fills, or empty, when it empties; and never less
//! than a tenth of a unit. So nobody on a nearly dry pipe waits for all it
//! lacks to be there at once, and nobody is served before the others.
//!
//! Following that in every tick would cost a visit to every waiting machine.
//! Here a tap moves at once what would have passed in the time since it last
//! asked, or since the pipe had anything: of the little that comes into an
//! empty pipe the first to ask gets no more than the others. Only if that is
//! too little does it wait, and then its pipe has a round every [`ROUND`] ticks
//! in which each of its waiters gets what would have passed in that time. It
//! stays among them, also while it works, until its box is full, or empty: that
//! is how the little there is comes to be divided evenly, however long each of
//! them works on it. Whoever asks meanwhile joins them. A pipe has rounds only
//! while somebody waits on it and there is something to share: an empty, a full
//! or a healthy one costs nothing.
//!
//! When a round falls due follows from the pipe's id, and which pipes have
//! any from who waits on them. Neither is saved.

use super::*;

/// Ticks from one round of a pipe to its next.
pub const ROUND: u64 = 8;
/// Part of what a box could take or give that passes in a tick.
const PART: (u128, u128) = (4, 5);
/// Most openings of one box that lead to pipes of their own.
const OPENINGS: usize = 8;
/// Least that passes in a tick through one opening, as a part of a unit.
const LEAST: u64 = 10;

/// The machine's own box behind a tap.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct Stock {
    /// Zero for a tap that takes no part in rounds.
    pub size: u64,
    pub fluid: FluidId,
    /// Empties into the pipe, at this temperature.
    pub gives: bool,
    pub temp: i32,
    /// There is nothing behind it: the box is itself a piece of the pipe. Its
    /// `size` is zero.
    pub pipe: bool,
    /// Another opening of the same box that leads to a pipe of its own. All of a
    /// box's openings form a ring; `NONE` if there is only this one. They ask,
    /// wait and are served together, through any of them.
    pub twin: TapId,
}

/// What a tap got, or got rid of, in a round.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct Given {
    pub tap: TapId,
    /// The tap's token.
    pub token: u32,
    pub amount: u64,
    pub gives: bool,
}

#[derive(Default)]
pub(crate) struct Sharing {
    /// By port; shorter if the last ones have none.
    stocks: Vec<Stock>,
    /// Segments with something to share and somebody to share it, by the tick
    /// their round falls due in, as `id / ROUND`.
    due: [Bits; ROUND as usize],
    given: Vec<Given>,
    /// Scratch.
    asks: Vec<Ask>,
}

/// One that waits, in a round.
struct Ask {
    owner: u32,
    port: u32,
    need: u64,
    /// Of what is in the pipe, or of its room, this passes in a tick: 1/2^32.
    part: u64,
    least: u64,
    gets: u64,
}

/// What passes between a box and a pipe in `ticks`. `level` is what the pipe
/// holds if the box fills, its room if it empties.
fn passes(level: u64, capacity: u64, size: u64, openings: u64, ticks: u64) -> u64 {
    let times = openings * ticks;
    let by = size as u128 * level as u128 * PART.0 * times as u128 / (PART.1 * capacity as u128);
    (by.min(u64::MAX as u128) as u64).max(times * UNIT / LEAST)
}

/// What a pump of this rate moves in a tick at one of its ends, whose segment
/// holds, or has room for, `level`. Measured on the pumps of the reference save:
/// 19.386 of 20 from a pipe that is 6.06 % full, 3.455 at 1.08 %, 0.618 into one
/// that is 99.81 % full. Wagons it empties and fills at full rate to the end.
#[inline]
pub(crate) fn narrowed(rate: u64, level: u64, capacity: u64, size: u64) -> u64 {
    let (by, of) = (size as u128 * level as u128 * PART.0, PART.1 * capacity as u128);
    if size == 0 || by >= rate as u128 * of {
        return rate;
    }
    ((by / of) as u64).max(UNIT / LEAST).min(rate)
}

impl Fluids {
    /// What a round of list `list` divides.
    fn to_share(seg: &Seg, list: u8) -> u64 {
        if list == RISE { seg.amount } else { seg.room() }
    }

    /// Whether a port on this list has its part in rounds, rather than waiting
    /// for an amount.
    pub(crate) fn shares(&self, p: u32, s: u32, list: u8) -> bool {
        let Some(k) = self.sharing.stocks.get(p as usize).filter(|k| k.size > 0) else { return false };
        let seg = &self.segs[s as usize];
        let fits = if k.gives { seg.accepts(k.fluid.0) } else { seg.fluid == k.fluid.0 || seg.fluid == NO_FLUID };
        !seg.blocked && fits && k.gives == (list == FALL)
    }

    pub(crate) fn call_round(&mut self, s: u32) {
        let due = &mut self.sharing.due[(s as u64 % ROUND) as usize];
        due.reserve(s / ROUND as u32);
        due.set(s / ROUND as u32);
    }

    /// What a port that waits has to be told of: the smallest change.
    pub(crate) fn asks(&mut self, p: u32, s: u32, list: u8, need: u64) -> u64 {
        if !self.shares(p, s, list) {
            return need;
        }
        if Self::to_share(&self.segs[s as usize], list) == 0 {
            return 1;
        }
        self.call_round(s);
        NEVER
    }

    /// Tell what is behind a tap. To be repeated after loading a world.
    pub fn set_stock(&mut self, tap: TapId, stock: Stock) {
        self.check_tap(tap);
        let stocks = &mut self.sharing.stocks;
        if stocks.len() <= tap.idx() {
            stocks.resize(tap.idx() + 1, Stock::default());
        }
        if std::mem::replace(&mut stocks[tap.idx()], stock) == stock {
            return;
        }
        let port = &mut self.ports[tap.idx()];
        (port.forked, port.pipe) = (stock.twin.is_some(), stock.pipe);
        let Port { wait, need, .. } = self.ports[tap.idx()];
        if let (true, Some(s)) = (wait != AWAKE, self.port_seg(tap.0)) {
            let asks = self.asks(tap.0, s, wait, need);
            let least = &mut self.segs[s as usize].need[wait as usize];
            *least = (*least).min(asks);
        }
    }

    /// Whether the box at a tap is a piece of the pipe. False for no tap.
    #[inline]
    pub fn is_pipe(&self, tap: TapId) -> bool {
        tap.is_some() && self.ports[tap.idx()].pipe
    }

    pub fn stock(&self, tap: TapId) -> Stock {
        self.sharing.stocks.get(tap.idx()).copied().unwrap_or_default()
    }

    /// Openings of the box behind a tap. One machine's boxes that are joined to
    /// each other count as one.
    fn openings(&self, p: u32) -> u64 {
        let Port { node, owner, .. } = self.ports[p as usize];
        let own = |n: u32| {
            let mut q = self.nodes[n as usize].ports;
            while q != NIL {
                let port = &self.ports[q as usize];
                if port.kind == PortKind::Tap && port.owner == owner {
                    return true;
                }
                q = port.next;
            }
            false
        };
        let links = &self.nodes[node as usize].links;
        let n: usize = links.iter().map(|&l| if own(l) { self.nodes[l as usize].links.len() - 1 } else { 1 }).sum();
        n.max(1) as u64
    }

    /// The other openings of the box behind a tap.
    pub fn others(&self, tap: TapId) -> impl Iterator<Item = TapId> + '_ {
        let next = |t: TapId| Some(self.stock(t).twin).filter(|t| t.is_some());
        std::iter::successors(next(tap), move |&t| next(t)).take_while(move |&t| t != tap)
    }

    /// The most that passes through a tap in `ticks`.
    fn passage(&self, p: u32, list: u8, ticks: u64) -> u64 {
        let Some(s) = self.port_seg(p) else { return 0 };
        let (seg, stock) = (&self.segs[s as usize], self.stock(TapId(p)));
        if stock.size == 0 {
            return u64::MAX;
        }
        // Nothing passed while there was nothing to pass.
        let ticks = ticks.min(self.now.saturating_sub(self.cold[s as usize].since[list as usize])).max(1);
        passes(Self::to_share(seg, list), seg.capacity, stock.size, self.openings(p), ticks)
    }

    /// Whether others at the tap's pipe have rounds, so that nobody helps
    /// himself.
    #[inline]
    fn has_rounds(&self, tap: TapId, list: u8) -> bool {
        self.port_seg(tap.0).is_some_and(|s| self.sharers(s, list).next().is_some())
    }

    /// The ports of a segment that have rounds, in the order they wait in.
    fn sharers(&self, s: u32, list: u8) -> impl Iterator<Item = u32> + '_ {
        let head = self.segs[s as usize].head[list as usize];
        let next = move |&p: &u32| Some(self.ports[p as usize].wait_next).filter(|&n| n != head);
        std::iter::successors((head != NIL).then_some(head), next).filter(move |&p| self.shares(p, s, list))
    }

    /// Take up to `amount` of `fluid`, but no more than passes in `ticks`, and
    /// nothing if others have rounds. What it got.
    pub fn draw(&mut self, tap: TapId, fluid: FluidId, amount: u64, ticks: u64) -> u64 {
        let can = |f: &Fluids, t: TapId| match f.available(t, fluid) {
            0 => 0,
            _ if f.has_rounds(t, RISE) => 0,
            n => n.min(f.passage(t.0, RISE, ticks)),
        };
        self.through_all(tap, amount, can, |f, t, n| f.take(t, n).amount)
    }

    /// Put in up to `amount`, but no more than passes in `ticks`, and nothing if
    /// others have rounds. What it is rid of.
    pub fn push(&mut self, tap: TapId, fluid: FluidId, amount: u64, temp: i32, ticks: u64) -> u64 {
        let can = |f: &Fluids, t: TapId| match f.room(t, fluid) {
            0 => 0,
            _ if f.has_rounds(t, FALL) => 0,
            n => n.min(f.passage(t.0, FALL, ticks)),
        };
        self.through_all(tap, amount, can, |f, t, n| f.put(t, fluid, n, temp))
    }

    /// Have `amount` pass through a box's openings, through each in proportion
    /// to what can: `can` says how much, `pass` moves it.
    #[inline]
    fn through_all(
        &mut self,
        tap: TapId,
        amount: u64,
        can: impl Fn(&Fluids, TapId) -> u64,
        pass: impl Fn(&mut Fluids, TapId, u64) -> u64,
    ) -> u64 {
        if !self.ports[tap.idx()].forked {
            let n = amount.min(can(self, tap));
            return if n == 0 { 0 } else { pass(self, tap, n) };
        }
        self.through_each(tap, amount, can, pass)
    }

    /// As `through_all`, for a box with several.
    #[cold]
    fn through_each(
        &mut self,
        tap: TapId,
        amount: u64,
        can: impl Fn(&Fluids, TapId) -> u64,
        pass: impl Fn(&mut Fluids, TapId, u64) -> u64,
    ) -> u64 {
        let mut open = [(TapId::NONE, 0); OPENINGS];
        let mut n = 0;
        for t in std::iter::once(tap).chain(self.others(tap)).take(OPENINGS) {
            open[n] = (t, can(self, t));
            n += 1;
        }
        let mut all: u128 = open[..n].iter().map(|o| o.1 as u128).sum();
        let mut left = amount;
        for &(t, most) in open[..n].iter().filter(|o| o.1 > 0) {
            // What the last one is left with is what it can, or less.
            let part = if left as u128 >= all { most } else { (left as u128 * most as u128).div_ceil(all) as u64 };
            all -= most as u128;
            let part = part.min(left);
            if part > 0 {
                left -= pass(self, t, part);
            }
        }
        amount - left
    }

    /// Whether the box behind a tap is getting its part in rounds, through any
    /// of its openings.
    pub fn is_sharing(&self, tap: TapId) -> bool {
        self.in_rounds(tap) || (self.ports[tap.idx()].forked && self.others(tap).any(|t| self.in_rounds(t)))
    }

    #[inline]
    fn in_rounds(&self, tap: TapId) -> bool {
        let wait = self.ports[tap.idx()].wait;
        wait != AWAKE && self.port_seg(tap.0).is_some_and(|s| self.shares(tap.0, s, wait))
    }

    /// From now on `need` is what a sharing tap lacks, or wants to be rid of.
    pub fn set_need(&mut self, tap: TapId, need: u64) {
        debug_assert!(self.is_sharing(tap) && need > 0);
        let mut t = tap;
        loop {
            if self.in_rounds(t) {
                self.ports[t.idx()].need = need;
            }
            t = self.stock(t).twin;
            if t.is_none() || t == tap {
                break;
            }
        }
    }

    /// The box behind a tap has used up `amount`: if it is among those that
    /// share, it lacks so much more.
    #[inline]
    pub fn need_more(&mut self, tap: TapId, amount: u64) {
        if tap.is_none() || (self.ports[tap.idx()].wait == AWAKE && !self.ports[tap.idx()].forked) {
            return;
        }
        self.for_all(tap, |f, t| {
            if f.in_rounds(t) {
                f.ports[t.idx()].need += amount;
            }
        });
    }

    /// Do `wait` for each opening of the box behind a tap.
    #[inline]
    fn for_all(&mut self, tap: TapId, wait: impl Fn(&mut Fluids, TapId)) {
        wait(self, tap);
        if !self.ports[tap.idx()].forked {
            return;
        }
        let mut t = self.stock(tap).twin;
        while t.is_some() && t != tap {
            wait(self, t);
            t = self.stock(t).twin;
        }
    }

    /// Have a part in the rounds until `need` has come, be it all that the box has
    /// room for. The tap is woken when it has; what comes is listed by
    /// [`Fluids::given`], and may be enough before that. Without a
    /// stock, or on a pipe with another fluid, this is `wait_take`.
    pub fn share_take(&mut self, tap: TapId, fluid: FluidId, need: u64) {
        self.for_all(tap, |f, tap| {
            f.unwait(tap.0);
            let Some(s) = f.port_seg(tap.0) else { return };
            if f.shares(tap.0, s, RISE) {
                f.wait(tap.0, s, RISE, need.max(1));
            } else {
                f.wait_take(tap, fluid, need);
            }
        });
    }

    /// Have a part in the rounds until `need` is gone. As `share_take`.
    pub fn share_put(&mut self, tap: TapId, fluid: FluidId, need: u64) {
        self.for_all(tap, |f, tap| {
            f.unwait(tap.0);
            let Some(s) = f.port_seg(tap.0) else { return };
            if f.shares(tap.0, s, FALL) {
                f.wait(tap.0, s, FALL, need.max(1));
            } else {
                f.wait_put(tap, fluid, need);
            }
        });
    }

    /// The rounds that fall due in tick `now`, in the order of segment ids.
    pub fn share(&mut self, now: u64) {
        self.now = now;
        self.sharing.given.clear();
        let phase = now % ROUND;
        let mut at = 0;
        while let Some(i) = self.sharing.due[phase as usize].next(at) {
            at = i + 1;
            let s = i * ROUND as u32 + phase as u32;
            self.round(s, RISE);
            self.round(s, FALL);
            let mut more = false;
            for list in [RISE, FALL] {
                if self.sharers(s, list).next().is_some() {
                    let seg = &mut self.segs[s as usize];
                    if Self::to_share(seg, list) > 0 {
                        more = true;
                    } else {
                        seg.need[list as usize] = seg.need[list as usize].min(1);
                    }
                }
            }
            if !more {
                self.sharing.due[phase as usize].clear(i);
            }
        }
    }

    /// Divide what there is among the waiters that share: the ticks since the
    /// last round one by one, and in each of them one waiter after the other, the
    /// one built last first. Each finds so much less in the pipe. Recorded on
    /// three plants at 14 pipes: 4,243, 3,944 and 3,675 in ten minutes, and 4,064,
    /// 3,944 and 3,855 at 34.
    fn round(&mut self, s: u32, list: u8) {
        let mut left = Self::to_share(&self.segs[s as usize], list);
        if left == 0 {
            return;
        }
        let capacity = self.segs[s as usize].capacity;
        let mut asks = std::mem::take(&mut self.sharing.asks);
        for port in self.sharers(s, list) {
            let (size, openings) = (self.stock(TapId(port)).size, self.openings(port));
            let part = (size as u128 * (PART.0 * openings as u128) << 32) / (PART.1 * capacity as u128);
            let Port { need, owner, .. } = self.ports[port as usize];
            let part = part.min(u64::MAX as u128) as u64;
            asks.push(Ask { owner, port, need, part, least: openings * UNIT / LEAST, gets: 0 });
        }
        asks.sort_unstable_by_key(|a| (std::cmp::Reverse(a.owner), a.port));
        // Nothing passed while there was nothing to pass.
        let since = self.now.saturating_sub(self.cold[s as usize].since[list as usize]);
        for _ in 0..since.clamp(1, ROUND) {
            for a in &mut asks {
                let passes = ((left as u128 * a.part as u128) >> 32) as u64;
                let n = passes.max(a.least).min(a.need - a.gets).min(left);
                a.gets += n;
                left -= n;
            }
        }
        self.work.shared += asks.len() as u32;
        let mut gone = 0;
        for Ask { port: p, gets: amount, .. } in asks.drain(..).filter(|a| a.gets > 0) {
            let (tap, k) = (TapId(p), self.stock(TapId(p)));
            let mut amount = amount;
            if self.ports[p as usize].forked {
                // The box may have been served through another opening.
                let Port { wait, need, .. } = self.ports[p as usize];
                amount = if wait == list { amount.min(need) } else { 0 };
                if amount == 0 {
                    continue;
                }
                self.served(tap, list, amount);
            }
            if list == RISE {
                gone += amount;
            } else {
                self.fill(s, k.fluid.0, amount, k.temp);
            }
            let Port { owner, need, .. } = self.ports[p as usize];
            self.sharing.given.push(Given { tap, token: owner, amount, gives: k.gives });
            if need > amount {
                self.ports[p as usize].need = need - amount;
            } else {
                self.wake(p);
            }
        }
        if gone > 0 {
            self.drain(s, gone);
        }
        self.sharing.asks = asks;
    }

    /// A box got, or got rid of, `amount` through one opening: the others want so
    /// much less.
    fn served(&mut self, tap: TapId, list: u8, amount: u64) {
        let mut t = self.stock(tap).twin;
        while t.is_some() && t != tap {
            let Port { wait, need, .. } = self.ports[t.idx()];
            if wait == list && self.in_rounds(t) {
                if need > amount {
                    self.ports[t.idx()].need = need - amount;
                } else {
                    self.unwait(t.0);
                }
            }
            t = self.stock(t).twin;
        }
    }

    /// What the last call of [`Fluids::share`] moved. It has left the pipe, or
    /// entered it, already. Not saved: it is dealt with in the same tick.
    pub fn given(&self) -> &[Given] {
        &self.sharing.given
    }

    pub(crate) fn forget_stock(&mut self, p: u32) {
        if let Some(k) = self.sharing.stocks.get_mut(p as usize) {
            *k = Stock::default();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_pump_is_as_slow_as_was_measured() {
        let u = |x: f64| (x * UNIT as f64) as u64;
        let by = |level: f64, rate: u64| narrowed(rate, u(level * 7_200.0), 7_200 * UNIT, 400 * UNIT) as f64 / UNIT as f64;
        for (level, moved) in [(0.060591, 19.389), (0.0107956, 3.4546), (0.0018965, 0.6069)] {
            assert!((by(level, 20 * UNIT) - moved).abs() < 1e-3, "{level}");
        }
        assert_eq!((by(0.0625, 20 * UNIT), by(1.0, 20 * UNIT)), (20.0, 20.0));
        // Never less than a tenth, but no more than the pump can.
        assert!((by(0.0, 20 * UNIT) - 0.1).abs() < 1e-4);
        assert_eq!(by(0.0, UNIT / 64), 1.0 / 64.0);
        assert_eq!(narrowed(20 * UNIT, 1, 50_000 * UNIT, 0), 20 * UNIT);
    }

    #[test]
    fn what_passes_is_what_was_measured() {
        // A box of 320 on a pipe of 41,200 that holds 26.225: 0.16294861.
        let u = |x: f64| (x * UNIT as f64) as u64;
        let got = passes(u(26.22528457), 41_200 * UNIT, 320 * UNIT, 1, 1) as f64 / UNIT as f64;
        assert!((got - 0.16294861).abs() < 1e-4, "{got}");
        // Nearly dry: a tenth for each opening.
        assert_eq!(passes(u(7.4), 41_200 * UNIT, 80 * UNIT, 2, 1), UNIT / 5);
        // Emptying a box of 305 into a pipe that is nearly full.
        assert_eq!(passes(u(1.0), 74_300 * UNIT, 305 * UNIT, 1, 10), UNIT);
    }
}
