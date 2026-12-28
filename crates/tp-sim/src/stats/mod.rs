//! What was made and used, built and lost, given off and drawn, in all and over time.
//!
//! Every counter is a number that only grows, in one long list. To count is one addition.
//! At the end of a tick the counters that ever moved leave a point in [`rings::Rings`].

pub mod ask;

mod idle;
mod rings;
pub mod text;


use crate::entity::Class;
use crate::proto::{EntityData, Prototypes};
use crate::snap::Snap;
use crate::world::World;

pub use idle::{Cause, Idle, Want};
pub use rings::{POINTS, RINGS, STEPS};
use tp_base::*;
use tp_power::{NetId, Power};

const NONE: u32 = u32::MAX;
/// Of a row for what happens on a surface but is no force's own.
pub(crate) const NO_FORCE: ForceId = ForceId::NONE;
/// Energy is counted in 65536 micro-joules, everything that is not whole in 1/65536.
pub const ENERGY_BITS: u32 = 16;
/// Networks that have a history at the same time.
const NETWORKS: usize = 64;
/// A network without a history is looked at once in as many ticks.
const LOOK: u64 = 64;

/// What a row counts. The key says of what.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum Count {
    /// Items by quality.
    Made,
    Used,
    /// Fluids in 1/65536 unit.
    FluidMade,
    FluidUsed,
    /// Entities by prototype. Not those a world was put together from.
    Built,
    Removed,
    /// Entities and creatures of others that the force has destroyed.
    Killed,
    /// Its own that were destroyed.
    Lost,
    /// Units of each technology in 1/65536.
    Science,
    /// Pollution in 1/65536 by the prototype that gave it off, on rows without a force.
    Fumes,
    /// The same taken in by tiles, trees and nests.
    Taken,
}
const COUNTS: usize = 11;

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct StatRow {
        pub surface: SurfaceId,
        /// `NONE` for what belongs to no force.
        pub force: ForceId,
        /// Where the counters of each sort begin; 0 if none has been needed yet.
        base: [u32; COUNTS],
    }
}
state_struct! {
    /// What a world had counted before it came here.
    #[derive(Clone, Copy, Debug)]
    pub(crate) struct Before { surface: SurfaceId, force: ForceId, sort: u8, key: u32, amount: u64 }
}

/// Places of a network's counters. After them come those of its members by kind.
pub(crate) mod net {
    /// Three to a class each.
    pub const DEMAND: usize = 0;
    pub const GOT: usize = 3;
    pub const OFFERED: usize = 6;
    pub const SOLAR: usize = 7;
    pub const GENERATED: usize = 8;
    pub const DISCHARGED: usize = 9;
    pub const CHARGED: usize = 10;
    /// How it stands, not a sum.
    pub const STORED: usize = 11;
    pub const CAPACITY: usize = 12;
    pub const FIXED: usize = 13;
}
state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub(crate) struct NetRow {
        pub(crate) net: u32,
        serial: u64,
        /// Tick in which its history began.
        pub(crate) from: Tick,
        base: u32,
    }
}

#[derive(Clone, Debug, Default)]
pub struct Stats {
    /// Ticks counted so far.
    pub(crate) time: Tick,
    /// Age of the world when it came here.
    pub(crate) age: Tick,
    pub(crate) rows: Vec<StatRow>,
    /// The first is always 0.
    counts: Vec<u64>,
    /// Counters that moved for the first time and have no history yet.
    fresh: Vec<u32>,
    rings: rings::Rings,
    pub(crate) nets: Vec<NetRow>,
    /// Places of networks that are gone.
    net_room: Vec<u32>,
    pub(crate) before: Vec<Before>,
    /// By fluid, what recipes made less what they used of the part they keep out of the
    /// statistics, so that no fluid can get lost unseen.
    pub(crate) aside: Vec<i64>,

    // Follows from the prototypes.
    sizes: [u32; COUNTS],
    qualities: usize,
    /// Kind of machine on a network by prototype, and the other way round.
    tags: Vec<u8>,
    pub(crate) kinds: Vec<EntityProtoId>,
}

impl Snap for Stats {
    fn put(&self, w: &mut Writer) {
        self.time.put(w);
        self.age.put(w);
        self.rows.put(w);
        w.u32(self.counts.len() as u32);
        self.fresh.put(w);
        // Every counter that is not 0 has a history or is about to.
        w.u32(self.live().count() as u32);
        self.live().for_each(|at| self.counts[at].put(w));
        self.rings.put(self.time, w);
        self.nets.put(w);
        self.net_room.put(w);
        self.before.put(w);
        self.aside.put(w);
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let need = |ok: bool| if ok { Ok(()) } else { Err(SnapError::Invalid("statistics")) };
        let mut s = Stats { time: Snap::get(r)?, age: Snap::get(r)?, rows: Snap::get(r)?, ..Default::default() };
        let n = r.u32()? as usize;
        need(n <= 1 << 26)?;
        s.counts = vec![0; n];
        s.fresh = Snap::get(r)?;
        need(s.fresh.iter().all(|&at| (at as usize) < n))?;
        // The values stand before the list of places they belong to, which is long.
        let mut values = Vec::new();
        let live = r.u32()? as usize;
        for _ in 0..live {
            values.push(u64::get(r)?);
        }
        s.rings = rings::Rings::get(r, s.time, n.max(1))?;
        s.nets = Snap::get(r)?;
        s.net_room = Snap::get(r)?;
        s.before = Snap::get(r)?;
        s.aside = Snap::get(r)?;
        let places: Vec<usize> = s.live().collect();
        need(places.len() == live)?;
        places.into_iter().zip(values).for_each(|(at, v)| s.counts[at] = v);
        Ok(s)
    }
    fn feed(&self, h: &mut Hasher64) {
        self.time.feed(h);
        self.age.feed(h);
        self.rows.feed(h);
        h.u64(self.counts.len() as u64);
        self.fresh.feed(h);
        self.live().for_each(|at| self.counts[at].feed(h));
        self.rings.feed(self.time, h);
        self.nets.feed(h);
        self.net_room.feed(h);
        self.before.feed(h);
        self.aside.feed(h);
    }
}

impl Stats {
    pub(crate) fn new(p: &Prototypes) -> Stats {
        let mut s = Stats { counts: vec![0], aside: vec![0; p.fluids.len()], ..Default::default() };
        s.attach(p);
        s
    }
    /// Begins anew, but keeps the rows, whose numbers machines know.
    pub(crate) fn forget(&mut self, p: &Prototypes) {
        let mut rows = std::mem::take(&mut self.rows);
        rows.iter_mut().for_each(|r| r.base = [0; COUNTS]);
        *self = Stats { rows, ..Stats::new(p) };
    }
    /// Takes the sizes from the prototypes, also after loading.
    pub(crate) fn attach(&mut self, p: &Prototypes) {
        self.qualities = p.qualities.len().max(1);
        let (items, fluids, kinds) = (p.items.len() * self.qualities, p.fluids.len(), p.entities.len());
        let sizes = [items, items, fluids, fluids, kinds, kinds, kinds, kinds, p.techs.len(), kinds, 3];
        self.sizes = sizes.map(|n| n as u32);
        let electric = |d: &EntityData| {
            World::is_electric(d) || matches!(d, EntityData::Solar { .. }) || Class::of(d) == Class::Generator
                || matches!(d, EntityData::Generator { .. })
        };
        let kinds = p.entities.iter().enumerate().filter(|(_, (_, e))| electric(&e.data));
        self.kinds = kinds.map(|(i, _)| EntityProtoId(i as u16)).take(tp_power::NO_TAG as usize).collect();
        self.tags = vec![tp_power::NO_TAG; p.entities.len()];
        for (tag, k) in self.kinds.iter().enumerate() {
            self.tags[k.idx()] = tag as u8;
        }
    }
    /// For [`Power::set_tag`].
    pub(crate) fn tag(&self, p: EntityProtoId) -> u8 {
        self.tags[p.idx()]
    }

    // --- counting ---------------------------------------------------------------------

    /// Row for a surface and force, created on first use. Machines keep the
    /// index, so counting is one add.
    pub(crate) fn row(&mut self, surface: SurfaceId, force: ForceId) -> u16 {
        let found = self.rows.iter().position(|r| r.surface == surface && r.force == force);
        found.unwrap_or_else(|| {
            self.rows.push(StatRow { surface, force, base: [0; COUNTS] });
            self.rows.len() - 1
        }) as u16
    }
    #[inline]
    pub(crate) fn add(&mut self, row: u16, c: Count, key: usize, n: u64) {
        if n > 0 {
            let at = self.place(row, c, key);
            self.set(at, self.counts[at as usize] + n);
        }
    }
    #[inline]
    pub(crate) fn add_item(&mut self, row: u16, c: Count, item: ItemId, q: QualityId, n: u64) {
        self.add(row, c, item.idx() * self.qualities + q.idx(), n);
    }
    #[inline]
    fn place(&mut self, row: u16, c: Count, key: usize) -> u32 {
        debug_assert!(key < self.sizes[c as usize] as usize);
        let base = self.rows[row as usize].base[c as usize];
        (if base == 0 { self.make_room(row, c) } else { base }) + key as u32
    }
    #[cold]
    fn make_room(&mut self, row: u16, c: Count) -> u32 {
        let base = self.counts.len() as u32;
        self.counts.resize(self.counts.len() + self.sizes[c as usize] as usize, 0);
        self.rows[row as usize].base[c as usize] = base;
        base
    }
    #[inline]
    fn set(&mut self, at: u32, v: u64) {
        let old = std::mem::replace(&mut self.counts[at as usize], v);
        if old == 0 && v != 0 {
            self.fresh.push(at);
        }
    }
    /// Places of all counters that may not be 0.
    fn live(&self) -> impl Iterator<Item = usize> + '_ {
        self.rings.src.iter().chain(&self.fresh).filter(|&&at| at != 0).map(|&at| at as usize)
    }

    /// Enters what a world had counted before it came here.
    pub fn set_before(&mut self, age: Tick, rows: impl Iterator<Item = (SurfaceId, ForceId, Count, usize, u64)>) {
        self.age = age;
        let before = |(surface, force, c, key, amount)| Before { surface, force, sort: c as u8, key, amount };
        self.before = rows.filter(|r| r.4 > 0).map(|r| before((r.0, r.1, r.2, r.3 as u32, r.4))).collect();
    }

    // --- reading ----------------------------------------------------------------------

    pub fn rows(&self) -> &[StatRow] {
        &self.rows
    }
    /// A counter of one row since the world came here. The key of an item is that of its
    /// plain quality; see [`Stats::item_of`].
    pub fn get(&self, row: usize, c: Count, key: usize) -> u64 {
        match self.rows[row].base[c as usize] {
            0 => 0,
            base => self.counts[base as usize + key],
        }
    }
    /// An item of all qualities in one row.
    pub fn item_of(&self, row: usize, c: Count, item: ItemId) -> u64 {
        let first = item.idx() * self.qualities;
        (first..first + self.qualities).map(|k| self.get(row, c, k)).sum()
    }
    fn all(&self, f: impl Fn(usize) -> u64) -> u64 {
        (0..self.rows.len()).map(f).sum()
    }
    pub fn made(&self, item: ItemId) -> u64 {
        self.all(|r| self.item_of(r, Count::Made, item))
    }
    fn all_of(&self, force: ForceId, f: impl Fn(usize) -> u64) -> u64 {
        (0..self.rows.len()).filter(|&r| self.rows[r].force == force).map(f).sum()
    }
    pub(crate) fn made_by(&self, force: ForceId, item: ItemId) -> u64 {
        self.all_of(force, |r| self.item_of(r, Count::Made, item))
    }
    /// In 1/65536 unit.
    pub(crate) fn fluid_made_by(&self, force: ForceId, f: FluidId) -> u64 {
        self.all_of(force, |r| self.get(r, Count::FluidMade, f.idx()))
    }
    pub fn used(&self, item: ItemId) -> u64 {
        self.all(|r| self.item_of(r, Count::Used, item))
    }
    pub fn fluid_made(&self, f: FluidId) -> u64 {
        self.all(|r| self.get(r, Count::FluidMade, f.idx()))
    }
    pub fn fluid_used(&self, f: FluidId) -> u64 {
        self.all(|r| self.get(r, Count::FluidUsed, f.idx()))
    }
    /// What made less used of a fluid leaves out, because recipes keep it apart.
    pub fn fluid_aside(&self, f: FluidId) -> i64 {
        self.aside[f.idx()]
    }
    /// How many counters have a history, for the layout report.
    pub fn histories(&self) -> usize {
        self.rings.len()
    }
    pub fn heap_bytes(&self) -> usize {
        self.rings.heap_bytes() + self.counts.capacity() * 8
    }

    // --- networks ---------------------------------------------------------------------

    fn read_net(&mut self, power: &Power, n: NetId, base: u32) {
        let m = power.meter(n);
        let of = |v: u128| (v >> ENERGY_BITS) as u64;
        let sums = [m.offered, m.solar, m.generated, m.discharged, m.charged];
        let held = [power.stored(n).0, power.stored(n).1];
        let all = m.demand.into_iter().chain(m.delivered).chain(sums).chain(held).chain(power.by_tag(n));
        for (i, v) in all.enumerate() {
            self.set(base + i as u32, of(v));
        }
    }
    fn net_size(&self) -> u32 {
        (net::FIXED + self.kinds.len()) as u32
    }
    /// Drops what is gone, reads the others, and looks for new ones.
    fn read_nets(&mut self, power: &Power, t: Tick) {
        let size = self.net_size();
        for i in (0..self.nets.len()).rev() {
            let n = self.nets[i];
            if !power.is_network(NetId(n.net)) || power.serial(NetId(n.net)) != n.serial {
                self.rings.close(n.base, n.base + size);
                self.fresh.retain(|&at| !(n.base..n.base + size).contains(&at));
                self.counts[n.base as usize..(n.base + size) as usize].fill(0);
                self.net_room.push(n.base);
                self.nets.remove(i);
            } else {
                self.read_net(power, NetId(n.net), n.base);
            }
        }
        for id in ((t % LOOK) as u32..power.net_slots()).step_by(LOOK as usize) {
            // One that nobody feeds, or that feeds nobody, has nothing to tell.
            let n = NetId(id);
            let known = |s: &Stats| s.nets.iter().any(|x| x.net == id);
            if self.nets.len() == NETWORKS || !power.is_network(n) || !power.has_both_sides(n) || known(self) {
                continue;
            }
            let base = self.net_room.pop().unwrap_or_else(|| {
                let base = self.counts.len() as u32;
                self.counts.resize((base + size) as usize, 0);
                base
            });
            self.nets.push(NetRow { net: id, serial: power.serial(n), from: t, base });
            self.read_net(power, n, base);
            // What flowed before is in the totals but not in the history.
            self.fresh.retain(|&at| at < base || at >= base + size);
            for at in base..base + size {
                if self.counts[at as usize] != 0 {
                    self.rings.open(at, t, self.counts[at as usize], is_gauge(at - base));
                }
            }
        }
    }

    /// The end of tick `t`: every counter that ever moved leaves its points.
    fn end_tick(&mut self, t: Tick) {
        let mut fresh = std::mem::take(&mut self.fresh);
        for at in fresh.drain(..) {
            let gauge = self.nets.iter().any(|n| at >= n.base && is_gauge(at - n.base));
            // A gauge comes here each time it rises from 0.
            if !gauge || self.rings.find(at).is_none() {
                self.rings.open(at, t, 0, gauge);
            }
        }
        self.fresh = fresh;
        self.time = t;
        self.rings.tick(t, &self.counts);
    }
}

fn is_gauge(place: u32) -> bool {
    place == net::STORED as u32 || place == net::CAPACITY as u32
}

impl World {
    pub(crate) fn stage_statistics(&mut self) {
        let World { stats, combat, grid, surfaces, .. } = self;
        let core = &combat.core;
        for f in &mut combat.fumes {
            if f.at == 0 {
                let row = stats.row(f.surface, NO_FORCE);
                f.at = stats.place(row, Count::Fumes, f.proto.idx());
            }
            stats.set(f.at, (f.rate.total(core.turn()) >> 16) as u64);
        }
        for s in 0..surfaces.len() as u16 {
            let taken = core.taken(SurfaceId(s));
            if taken != [0; 3] {
                let row = stats.row(SurfaceId(s), NO_FORCE);
                for (k, v) in taken.into_iter().enumerate() {
                    let at = stats.place(row, Count::Taken, k);
                    stats.set(at, (v >> 16) as u64);
                }
            }
        }
        stats.read_nets(grid.power(), self.now + 1);
        stats.end_tick(self.now + 1);
    }

    /// An entity burnt something, or what is left of it came out.
    pub(crate) fn count_item(&mut self, id: EntityId, c: Count, st: ItemStack) {
        if let Some(info) = self.ents.info(id) {
            let row = self.stats.row(info.surface, info.force);
            self.stats.add_item(row, c, st.item, st.quality, st.count as u64);
        }
    }

    /// Something was built (`Built`) or taken away; `by` whom if it was destroyed.
    pub(crate) fn count_entity(&mut self, c: Count, surface: SurfaceId, force: ForceId, proto: EntityProtoId) {
        if force.idx() < tp_combat::MAX_FORCES {
            let row = self.stats.row(surface, force);
            self.stats.add(row, c, proto.idx(), 1);
        }
    }
}
