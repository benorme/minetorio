//! Subscriptions to the set of items on some lines, and runs of lines.
//!
//! The lines of a subscription never share a segment with lines outside it, so
//! an item that enters or leaves changes segments, and the few places where
//! that happens report it. Movement within the lines costs nothing extra.

use crate::net::*;
use crate::topo::{L_FROM_SPLIT, L_WATCHED};
use crate::{BeltNet, LineId, Payload, TopoError, WatchId, MAX_SPEED};
use std::collections::BTreeMap;

#[derive(Clone, Debug, Default)]
pub(crate) struct Watch {
    pub live: bool,
    pub token: u32,
    /// Ascending.
    pub lines: Vec<u32>,
    /// Already in `Watches::next`.
    pub pending: bool,
}

#[derive(Clone, Debug, Default)]
pub(crate) struct Watches {
    pub list: Vec<Watch>,
    pub free: Vec<u32>,
    /// Watches of each watched line, ascending.
    pub of: BTreeMap<u32, Vec<u32>>,
    /// What the last tick reported: tokens, and arrivals by token.
    fired: Vec<u32>,
    arrived: Vec<(u32, Payload)>,
    /// Watches that changed since, and arrivals.
    pub next: Vec<u32>,
    pub incoming: Vec<(u32, Payload)>,
}

fn on(of: &BTreeMap<u32, Vec<u32>>, line: u32) -> &[u32] {
    of.get(&line).map_or(&[], |v| v)
}

impl Watches {
    /// An item went from one line to another, `NONE` standing for elsewhere.
    fn moved(&mut self, from: u32, to: u32, payload: u32) {
        let (a, b) = (on(&self.of, from), on(&self.of, to));
        for (list, other, came) in [(a, b, false), (b, a, true)] {
            for w in list.iter().filter(|w| !other.contains(w)) {
                let x = &mut self.list[*w as usize];
                if !x.pending {
                    x.pending = true;
                    self.next.push(*w);
                }
                if came {
                    self.incoming.push((x.token, Payload(payload)));
                }
            }
        }
    }

    /// End of a tick: what gathered since the last one becomes visible.
    pub(crate) fn publish(&mut self) {
        self.fired.clear();
        self.arrived.clear();
        for w in self.next.drain(..) {
            self.list[w as usize].pending = false;
            self.fired.push(self.list[w as usize].token);
        }
        core::mem::swap(&mut self.arrived, &mut self.incoming);
    }
}

impl BeltNet {
    /// Subscribes `token` to changes in the set of items on `lines`: items that
    /// enter, leave, are inserted, taken, seeded or spilled, but not movement
    /// from one of the lines to another. Lines are at least `MAX_SPEED` long.
    /// An edit like `link`: takes effect with the next `commit`.
    pub fn watch(&mut self, lines: &[LineId], token: u32) -> Result<WatchId, TopoError> {
        for l in lines {
            self.check(*l)?;
            if self.lines[l.idx()].len < MAX_SPEED as u16 {
                return Err(TopoError::BadLength);
            }
        }
        let mut own: Vec<u32> = lines.iter().map(|l| l.0).collect();
        own.sort_unstable();
        own.dedup();
        let id = self.watches.free.pop().unwrap_or(self.watches.list.len() as u32);
        if id as usize == self.watches.list.len() {
            self.watches.list.push(Watch::default());
        }
        for &l in &own {
            let of = self.watches.of.entry(l).or_default();
            of.insert(of.partition_point(|w| *w < id), id);
            self.lines[l as usize].flags |= L_WATCHED;
            self.touch(l);
        }
        self.watches.list[id as usize] = Watch { live: true, token, lines: own, pending: false };
        Ok(WatchId(id))
    }

    /// Ends a subscription, dropping what it has not reported yet; an edit as
    /// well. Removed lines leave their subscriptions by themselves.
    pub fn unwatch(&mut self, id: WatchId) {
        let Some(w) = self.watches.list.get_mut(id.idx()).filter(|w| w.live) else { return };
        let old = core::mem::take(w);
        self.watches.free.push(id.0);
        self.watches.next.retain(|w| *w != id.0);
        for l in old.lines {
            self.touch(l);
            let of = self.watches.of.get_mut(&l).expect("a watched line");
            of.retain(|w| *w != id.0);
            if of.is_empty() {
                self.watches.of.remove(&l);
                self.lines[l as usize].flags &= !L_WATCHED;
            }
        }
    }

    /// The token of a live subscription.
    pub fn watch_token(&self, id: WatchId) -> Option<u32> {
        self.watches.list.get(id.idx()).filter(|w| w.live).map(|w| w.token)
    }

    /// Takes a removed line out of its subscriptions.
    pub(crate) fn drop_watched(&mut self, line: u32) {
        for w in self.watches.of.remove(&line).unwrap_or_default() {
            self.watches.list[w as usize].lines.retain(|l| *l != line);
        }
    }

    /// After `tick`: tokens of the subscriptions whose set of items changed in
    /// it or since the tick before, each once.
    pub fn changed(&self) -> &[u32] {
        &self.watches.fired
    }

    /// The items among those changes that arrived, as `(token, item)`.
    pub fn arrived(&self) -> &[(u32, Payload)] {
        &self.watches.arrived
    }

    pub(crate) fn same_watches(&self, a: u32, b: u32) -> bool {
        on(&self.watches.of, a) == on(&self.watches.of, b)
    }

    /// An item changed segments, `NONE` standing for elsewhere.
    #[inline(always)]
    pub(crate) fn crossed(&mut self, from: u32, to: u32, payload: u32) {
        if self.watches.of.is_empty() {
            return;
        }
        let watched = |s: u32| s != NONE && self.segs[s as usize].flags & WATCHED != 0;
        if watched(from) || watched(to) {
            self.report(from, to, payload);
        }
    }
    #[cold]
    fn report(&mut self, from: u32, to: u32, payload: u32) {
        // All lines of a segment have the same subscriptions.
        let line = |s: u32| if s == NONE { NONE } else { self.cold[s as usize].last };
        let (a, b) = (line(from), line(to));
        self.watches.moved(a, b, payload);
    }
    /// The same by line, for commits.
    pub(crate) fn crossed_line(&mut self, from: u32, to: u32, payload: u32) {
        if !self.watches.of.is_empty() {
            self.watches.moved(from, to, payload);
        }
    }

    /// Appends the run `line` belongs to, in the direction of travel: all lines
    /// of one speed that items pass through without meeting a splitter, a side
    /// entry or a change of speed. Lanes joining from the side do not end it.
    /// The game merges lines the same way. Depends on lines and links only; a
    /// closed loop starts at its lowest line.
    pub fn run_of(&self, line: LineId, out: &mut Vec<LineId>) {
        if self.check(line).is_err() {
            return;
        }
        let down = |l: u32| {
            let x = &self.lines[l as usize];
            (self.is_straight(l) && self.lines[x.tgt as usize].speed == x.speed).then_some(x.tgt)
        };
        let up = |l: u32| {
            let x = &self.lines[l as usize];
            let f = if x.flags & L_FROM_SPLIT != 0 { NONE } else { x.feed };
            (f != NONE && down(f) == Some(l)).then_some(f)
        };
        let (mut first, mut lowest) = (line.0, line.0);
        while let Some(f) = up(first) {
            first = f;
            lowest = lowest.min(f);
            if f == line.0 {
                first = lowest;
                break;
            }
        }
        let mut cur = Some(first);
        while let Some(l) = cur {
            out.push(LineId(l));
            cur = down(l).filter(|n| *n != first);
        }
    }
}
