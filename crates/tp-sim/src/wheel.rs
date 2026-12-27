//! Timing wheel: 4096 one-tick slots plus an ordered overflow map.
//!
//! A slot is a chain of small event blocks from one pool, so scheduling never
//! allocates once the pool has reached its high-water mark, and firing reads
//! events from contiguous memory.

use crate::snap::Snap;
use std::collections::BTreeMap;
use tp_base::*;

pub const SLOTS: u64 = 4096;
const NONE: u32 = u32::MAX;
pub const BLOCK: usize = 15;

state_struct! {
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct TimerEvent {
        pub entity: EntityId,
        pub token: u32,
    }
}
const NO_EVENT: TimerEvent = TimerEvent { entity: EntityId::NONE, token: 0 };

/// One cache-friendly run of events (128 bytes).
#[derive(Clone, Copy)]
pub struct Block {
    next: u32,
    n: u32,
    ev: [TimerEvent; BLOCK],
}

impl Block {
    pub fn events(&self) -> &[TimerEvent] {
        &self.ev[..self.n as usize]
    }
}

#[derive(Clone, Copy)]
struct Chain {
    head: u32,
    tail: u32,
}
const EMPTY: Chain = Chain { head: NONE, tail: NONE };

pub struct Wheel {
    /// First tick not fired yet. Slots cover `base .. base + SLOTS`.
    base: Tick,
    slots: Vec<Chain>,
    far: BTreeMap<Tick, Chain>,
    pool: Vec<Block>,
    free: u32,
}

impl Default for Wheel {
    fn default() -> Self {
        Wheel {
            base: 0,
            slots: vec![EMPTY; SLOTS as usize],
            far: BTreeMap::new(),
            pool: Vec::new(),
            free: NONE,
        }
    }
}

fn append(pool: &mut Vec<Block>, free: &mut u32, c: &mut Chain, e: TimerEvent) {
    if c.tail != NONE {
        let b = &mut pool[c.tail as usize];
        if (b.n as usize) < BLOCK {
            b.ev[b.n as usize] = e;
            b.n += 1;
            return;
        }
    }
    let mut b = Block { next: NONE, n: 1, ev: [NO_EVENT; BLOCK] };
    b.ev[0] = e;
    let i = if *free != NONE {
        let i = *free;
        *free = pool[i as usize].next;
        pool[i as usize] = b;
        i
    } else {
        pool.push(b);
        (pool.len() - 1) as u32
    };
    if c.tail == NONE {
        c.head = i;
    } else {
        pool[c.tail as usize].next = i;
    }
    c.tail = i;
}

impl Wheel {
    /// Schedule for `at`; a tick that has already fired becomes the next one.
    #[inline]
    pub fn schedule(&mut self, at: Tick, entity: EntityId, token: u32) {
        let at = at.max(self.base);
        let chain = if at - self.base < SLOTS {
            &mut self.slots[(at % SLOTS) as usize]
        } else {
            self.far.entry(at).or_insert(EMPTY)
        };
        append(&mut self.pool, &mut self.free, chain, TimerEvent { entity, token });
    }

    /// Detach everything due at `now`, which must be the next unfired tick.
    /// Walk the result with [`Wheel::next_block`].
    pub fn begin(&mut self, now: Tick) -> u32 {
        debug_assert_eq!(now, self.base);
        let c = std::mem::replace(&mut self.slots[(now % SLOTS) as usize], EMPTY);
        self.base = now + 1;
        // The slot just vacated now stands for `now + SLOTS`. Overflow events for
        // that tick move in before anything can be scheduled there directly, so
        // insertion order is preserved.
        if let Some(e) = self.far.first_entry() {
            if *e.key() == now + SLOTS {
                self.slots[(now % SLOTS) as usize] = e.remove();
            }
        }
        c.head
    }

    #[inline]
    pub fn next_block(&mut self, cursor: &mut u32) -> Option<Block> {
        if *cursor == NONE {
            return None;
        }
        let i = *cursor as usize;
        let b = self.pool[i];
        self.pool[i].next = self.free;
        self.free = *cursor;
        *cursor = b.next;
        Some(b)
    }

    /// Pending events in firing order, stale ones included.
    fn for_each(&self, mut f: impl FnMut(Tick, TimerEvent)) {
        let mut chain = |t: Tick, c: &Chain| {
            let mut i = c.head;
            while i != NONE {
                let b = &self.pool[i as usize];
                b.events().iter().for_each(|e| f(t, *e));
                i = b.next;
            }
        };
        for t in self.base..self.base + SLOTS {
            chain(t, &self.slots[(t % SLOTS) as usize]);
        }
        self.far.iter().for_each(|(t, c)| chain(*t, c));
    }

    pub fn pending(&self) -> usize {
        let mut n = 0;
        self.for_each(|_, _| n += 1);
        n
    }

    pub fn heap_bytes(&self) -> usize {
        self.slots.capacity() * size_of::<Chain>() + self.pool.capacity() * size_of::<Block>()
    }
}

impl Snap for Wheel {
    fn put(&self, w: &mut Writer) {
        w.u64(self.base);
        w.u32(self.pending() as u32);
        self.for_each(|t, e| {
            w.u64(t);
            e.put(w);
        });
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let mut wheel = Wheel { base: r.u64()?, ..Default::default() };
        for _ in 0..r.u32()? {
            let t = r.u64()?;
            let e = TimerEvent::get(r)?;
            wheel.schedule(t, e.entity, e.token);
        }
        Ok(wheel)
    }
    fn feed(&self, h: &mut Hasher64) {
        h.u64(self.base);
        self.for_each(|t, e| {
            h.u64(t);
            h.u64((e.entity.0 as u64) << 32 | e.token as u64);
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fire(w: &mut Wheel, now: Tick) -> Vec<(u32, u32)> {
        let mut c = w.begin(now);
        let mut out = vec![];
        while let Some(b) = w.next_block(&mut c) {
            out.extend(b.events().iter().map(|e| (e.entity.0, e.token)));
        }
        out
    }

    #[test]
    fn far_events_fire_on_time_and_in_insertion_order() {
        let mut w = Wheel::default();
        let at = 3 * SLOTS + 5;
        for i in 0..40 {
            w.schedule(at, EntityId(i), 0);
        }
        w.schedule(at + 1, EntityId(99), 0);
        w.schedule(2, EntityId(7), 3);
        for t in 0..at {
            if t == at - 10 {
                // Near insert for a tick that already holds migrated events.
                w.schedule(at, EntityId(40), 1);
            }
            let got = fire(&mut w, t);
            assert_eq!(got, if t == 2 { vec![(7, 3)] } else { vec![] }, "tick {t}");
        }
        let want: Vec<_> = (0..40).map(|i| (i, 0)).chain([(40, 1)]).collect();
        assert_eq!(fire(&mut w, at), want);
        assert_eq!(fire(&mut w, at + 1), vec![(99, 0)]);
        assert_eq!(w.pending(), 0);
    }

    #[test]
    fn boundary_ticks_and_past_ticks() {
        let mut w = Wheel::default();
        w.schedule(SLOTS - 1, EntityId(1), 0);
        w.schedule(SLOTS, EntityId(2), 0);
        assert!(fire(&mut w, 0).is_empty());
        w.schedule(0, EntityId(3), 0); // already fired, so next tick
        w.schedule(SLOTS, EntityId(4), 0);
        assert_eq!(fire(&mut w, 1), vec![(3, 0)]);
        for t in 2..SLOTS - 1 {
            assert!(fire(&mut w, t).is_empty());
        }
        assert_eq!(fire(&mut w, SLOTS - 1), vec![(1, 0)]);
        assert_eq!(fire(&mut w, SLOTS), vec![(2, 0), (4, 0)]);
    }

    #[test]
    fn pool_is_reused_and_snapshot_is_canonical() {
        let mut w = Wheel::default();
        for t in 0..20_000u64 {
            for i in 0..20 {
                w.schedule(t + 1 + (i * 37) % 300, EntityId(i as u32), t as u32);
            }
            fire(&mut w, t);
        }
        let blocks = w.pool.len();
        assert!(blocks < 1000, "{blocks}");
        w.schedule(1_000_000, EntityId(5), 5);
        let mut a = Writer::default();
        w.put(&mut a);
        let l = Wheel::get(&mut Reader::new(&a.buf)).unwrap();
        let mut b = Writer::default();
        l.put(&mut b);
        assert_eq!(a.buf, b.buf);
        let (mut ha, mut hb) = (Hasher64::default(), Hasher64::default());
        w.feed(&mut ha);
        l.feed(&mut hb);
        assert_eq!(ha.finish(), hb.finish());
    }
}
