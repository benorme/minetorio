//! Electricity in the world: poles, sources, and who is on which clock
//! (DESIGN section 10).
//!
//! `tp_power` knows members and poles; [`Grid`] maps them to entities and its
//! network clocks to entries of the world's clock table. Machines call
//! [`Grid::set_draw`] when they start or stop, and nothing else.

// --- circuits ---
mod circuit;
// --- importer ---
mod shared;

use crate::control::{WireEnd, WireLine};
use crate::entity::{Class, EntityInfo};
use crate::job::{ClockId, Clocks};
use crate::proto::*;
use crate::surface::{Surface, TileRect};
use crate::tune;
use crate::world::World;
use std::collections::BTreeMap;
use tp_base::*;
use tp_circuit::Wire;
use tp_power::{MemberId, NetId, PoleId, Power};

/// Consumer classes by [`crate::extras::priority`].
const CLASSES: [tp_power::Class; 3] = [tp_power::Class::Primary, tp_power::Class::Secondary, tp_power::Class::Tertiary];

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct PoleRow { pub id: EntityId, pub(crate) pole: PoleId }
}
state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct SourceRow { pub id: EntityId }
}
state_struct! {
    /// A clock for consumers in several networks at once.
    #[derive(Clone, Copy, Debug)]
    struct Shared { clock: ClockId, users: u32 }
}

state_struct! {
    #[derive(Default)]
    pub struct Grid {
        pub(crate) net: Power,
        /// Power member of each entity, `NONE` for most.
        member: Vec<MemberId>,
        /// The reverse, by member and by pole.
        owner: Vec<EntityId>,
        pole_owner: Vec<EntityId>,
        /// Clocks of each network by consumer class, by network id.
        clocks: Vec<[ClockId; 3]>,
        /// By consumer class, then sorted network ids.
        shared: BTreeMap<Vec<u32>, Shared>,
        spare: Vec<ClockId>,
    }
}

fn joules(uj: u64) -> f64 {
    // Exact again after `tp_power::to_uj` for anything below 2^44.
    uj as f64 / tp_power::UJ
}

fn slot<T: Copy>(v: &mut Vec<T>, i: usize, fill: T) -> &mut T {
    if v.len() <= i {
        v.resize(i + 1, fill);
    }
    &mut v[i]
}

impl Grid {
    /// A machine's draw in micro-joules per tick, idle part included. Ignored
    /// for machines that are not on electricity.
    #[inline]
    pub(crate) fn set_draw(&mut self, id: EntityId, uj: u64) {
        let m = self.member_of(id);
        if m.is_some() {
            self.net.set_draw(m, joules(uj));
        }
    }
    #[inline]
    pub(crate) fn member_of(&self, id: EntityId) -> MemberId {
        self.member.get(id.idx()).copied().unwrap_or(MemberId::NONE)
    }

    /// A machine on this network, one that uses electricity if there is one.
    pub(crate) fn one_of(&self, n: NetId) -> EntityId {
        let m = self.net.consumers(n).first().or(self.net.suppliers(n).first());
        m.map_or(EntityId::NONE, |m| self.owner[m.idx()])
    }

    fn clock_of_net(&mut self, n: NetId, class: u8, clocks: &mut Clocks) -> ClockId {
        let c = &mut slot(&mut self.clocks, n.idx(), [ClockId::NONE; 3])[class as usize];
        if c.is_none() {
            *c = self.spare.pop().unwrap_or_else(|| clocks.add());
        }
        // The id may have belonged to another network before.
        clocks.set_value(*c, self.net.clock(n, CLASSES[class as usize]));
        clocks.set_step(*c, self.net.satisfaction(n, CLASSES[class as usize]));
        *c
    }

    /// `key` is a class and then networks, as in `shared`.
    fn mean(net: &Power, key: &[u32]) -> (u64, u64) {
        let (class, nets) = (CLASSES[key[0] as usize], &key[1..]);
        let k = nets.len() as u128;
        let of = |f: fn(&Power, NetId, tp_power::Class) -> u64| {
            (nets.iter().map(|&n| f(net, NetId(n), class) as u128).sum::<u128>() / k) as u64
        };
        (of(Power::clock), of(Power::satisfaction))
    }

    /// Take a user off `c`, if that is a shared clock.
    fn unshare(&mut self, c: ClockId) {
        let Some((key, _)) = self.shared.iter().find(|(_, s)| s.clock == c) else { return };
        let key = key.clone();
        let s = self.shared.get_mut(&key).expect("just found");
        s.users -= 1;
        if s.users == 0 {
            self.shared.remove(&key);
            self.spare.push(c);
        }
    }

    /// The clock a consumer belongs on now.
    fn clock_for(&mut self, m: MemberId, class: u8, clocks: &mut Clocks) -> ClockId {
        let nets = self.net.networks_of(m);
        match nets.len() {
            0 => ClockId::FROZEN,
            1 => self.clock_of_net(nets[0], class, clocks),
            _ => {
                let mut key: Vec<u32> = nets.iter().map(|n| n.0).collect();
                key.sort_unstable();
                key.insert(0, class as u32);
                let (value, step) = Grid::mean(&self.net, &key);
                let spare = &mut self.spare;
                let s = self.shared.entry(key).or_insert_with(|| Shared {
                    clock: spare.pop().unwrap_or_else(|| clocks.add()),
                    users: 0,
                });
                s.users += 1;
                clocks.set_value(s.clock, value);
                clocks.set_step(s.clock, step);
                s.clock
            }
        }
    }

    /// One tick of every network, then their clocks. A resting network costs
    /// one read.
    pub(crate) fn tick(&mut self, suns: &[f64], clocks: &mut Clocks) {
        self.net.tick(suns);
        for n in self.net.networks() {
            let Some(all) = self.clocks.get(n.idx()) else { continue };
            for (&c, class) in all.iter().zip(CLASSES).filter(|c| c.0.is_some()) {
                clocks.set_step(c, self.net.satisfaction(n, class));
            }
        }
        for (key, s) in &self.shared {
            clocks.set_step(s.clock, Grid::mean(&self.net, key).1);
        }
        clocks.advance();
        // A mean is rounded down once, not every tick, so set it outright.
        for (key, s) in &self.shared {
            clocks.set_value(s.clock, Grid::mean(&self.net, key).0);
        }
    }

    pub fn power(&self) -> &Power {
        &self.net
    }
}

/// Whether a footprint overlaps the square of half-size `reach` around `c`.
fn covers(c: Pos, reach: i32, r: TileRect) -> bool {
    let hit = |c: i32, lo: i32, n: i32| c - reach < (lo + n) * FX && c + reach > lo * FX;
    hit(c.x, r.x0, r.w) && hit(c.y, r.y0, r.h)
}

impl World {
    pub(crate) fn stage_power(&mut self) {
        let one = (1u64 << 32) as f64;
        self.suns.resize(self.surfaces.len(), 0.0);
        for &s in self.ents.surfaces_in_use() {
            self.suns[s as usize] = self.surfaces[s as usize].day.sun(self.now) as f64 / one;
        }
        self.grid.tick(&self.suns, &mut self.clocks);
        self.crafters_rest();
        self.watch_clocks(); // world-fix
    }

    fn pole_reach(&self, id: EntityId) -> (i32, i32) {
        let info = self.ents.info(id).expect("a pole");
        self.protos.pole_reach(info.proto, info.quality)
    }
    pub(crate) fn pole_of(&self, id: EntityId) -> Option<PoleId> {
        match self.ents.locate(id)? {
            (Class::Pole, i) => Some(self.poles[i].pole),
            _ => None,
        }
    }

    /// Whether a pole's supply area means anything to it: it takes electricity or gives some.
    pub fn is_wired(data: &EntityData) -> bool {
        use EntityData::*;
        World::is_electric(data) || matches!(data, Solar { .. } | Accumulator { .. } | Generator { .. })
    }

    /// Whether this entity takes electricity, as its prototype says.
    pub(crate) fn is_electric(data: &EntityData) -> bool {
        use EntityData::*;
        match data {
            Crafter { c } => c.source.kind == source::ELECTRIC,
            Pump { source, .. } => source.kind == source::ELECTRIC,
            Inserter { source, .. } | Drill { source, .. } | Lab { source, .. } | Device { source, .. } => source.kind == source::ELECTRIC,
            Roboport { r } => r.source.kind == source::ELECTRIC, // robots
            Beacon { source, .. } => source.kind == source::ELECTRIC, // world-fix
            Turret { source, .. } | Radar { source, .. } => source.kind == source::ELECTRIC, // combat
            Collector { c } => c.source.kind == source::ELECTRIC, // space
            _ => false,
        }
    }

    /// Give a new entity its member and attach it to every pole that covers it.
    pub(crate) fn connect_member(&mut self, id: EntityId) {
        self.connect_member_charged(id, 0)
    }
    /// The charge matters for accumulators only.
    pub(crate) fn connect_member_charged(&mut self, id: EntityId, charge: u64) {
        let info = *self.ents.info(id).expect("just built");
        let protos = self.protos.clone();
        let p = &protos.entities[info.proto.idx()];
        let net = &mut self.grid.net;
        let electric = World::is_electric(&p.data);
        let m = match &p.data {
            _ if electric => {
                if self.surfaces[info.surface.idx()].free_power {
                    return self.set_clock(id, ClockId::WORLD);
                }
                net.add_consumer(CLASSES[protos.priority_of(info.proto) as usize])
            }
            // Better panels and accumulators give and hold more.
            EntityData::Solar { output } => {
                net.add_solar(joules(*output) * protos.qualities[info.quality.idx()].power as f64 / BP as f64)
            }
            EntityData::Accumulator { capacity, input, output } => {
                let q = protos.qualities[info.quality.idx()].power as f64 / BP as f64;
                net.add_accumulator(joules(*capacity) * q, joules(*input) * q, joules(*output) * q, joules(charge))
            }
            EntityData::Generator { .. } => net.add_generator(1),
            _ => return,
        };
        net.set_tag(m, self.stats.tag(info.proto));
        *slot(&mut self.grid.member, id.idx(), MemberId::NONE) = m;
        *slot(&mut self.grid.owner, m.idx(), EntityId::NONE) = id;
        let rect = self.rect(&info);
        let far = protos.max_supply().div_euclid(FX) + 1;
        for pole in self.surfaces[info.surface.idx()].poles_near(rect.grown(far)) {
            let at = self.ents.info(pole).expect("listed pole").pos;
            if covers(at, self.pole_reach(pole).1, rect) {
                let pole = self.pole_of(pole).expect("listed pole");
                self.grid.net.attach(m, pole);
            }
        }
        // --- space ---
        if let Some(pole) = self.space.pole_on(info.surface) {
            self.grid.net.attach(m, pole);
        }
        if electric {
            self.set_clock(id, ClockId::FROZEN);
            self.sync_member(m);
            let draw = self.draw_of(id);
            self.grid.set_draw(id, draw);
        } else if Class::of(&p.data) == Class::Generator {
            // It offers nothing until the fluid stage finds steam or fuel in it.
        } else if let EntityData::Generator { .. } = p.data {
            self.set_generator_output(id, generator_rating(&protos, p));
        }
        self.drop_reported_jumps();
    }

    /// What a machine draws in its present state at full satisfaction, idle part
    /// included, in micro-joules per tick.
    pub fn draw_of(&self, id: EntityId) -> u64 {
        match self.ents.locate(id) {
            Some((Class::Crafter, i)) => self.crafter_draw(i),
            Some((Class::Inserter, i)) => self.inserter_draw(i),
            Some((Class::Drill, i)) => self.drill_draw(i),
            Some((Class::Lab, i)) => self.lab_draw(i),
            Some((Class::Device, i)) => self.device_draw(i),
            Some((Class::Pump, i)) => self.pump_draw(i),
            Some((Class::Roboport, i)) => self.roboport_draw(i), // robots
            Some((Class::Beacon, i)) => self.beacon_draw(i), // world-fix
            // --- combat ---
            Some((Class::Turret, i)) => self.turret_draw(i),
            Some((Class::Radar, i)) => self.radar_draw(i),
            Some((Class::Collector, i)) => self.collector_draw(i), // space
            _ => 0,
        }
    }

    /// What a generator could give in the next tick, in micro-joules. The fluid
    /// stage says so for those that use fluid or fuel; one that needs neither
    /// keeps its rating.
    pub(crate) fn set_generator_output(&mut self, id: EntityId, uj: u64) {
        let m = self.grid.member_of(id);
        if m.is_some() {
            self.grid.net.set_generator_max(m, joules(uj));
        }
    }

    pub(crate) fn disconnect_member(&mut self, id: EntityId) {
        let m = self.grid.member_of(id);
        if m.is_some() {
            if let Some(c) = self.clock_of(id) {
                self.grid.unshare(c);
            }
            self.grid.net.remove_member(m);
            self.grid.member[id.idx()] = MemberId::NONE;
            self.grid.owner[m.idx()] = EntityId::NONE;
        }
    }

    /// Move a consumer's jobs to the clock it belongs on.
    fn sync_member(&mut self, m: MemberId) -> bool {
        let id = self.grid.owner[m.idx()];
        let Some(old) = self.clock_of(id) else { return false };
        // --- circuits ---
        if self.is_stopped(id) {
            self.grid.unshare(old);
            if old != ClockId::FROZEN {
                let delta = self.clocks.value(ClockId::FROZEN).wrapping_sub(self.clocks.value(old)) as i64;
                self.shift_jobs(id, ClockId::FROZEN, delta);
            }
            // Says nothing about the members listed before it.
            return true;
        }
        let class = self.ents.info(id).map_or(crate::extras::priority::SECONDARY, |i| self.protos.priority_of(i.proto));
        let new = self.grid.clock_for(m, class, &mut self.clocks);
        // Also undoes the extra user if it already was on this shared clock.
        self.grid.unshare(old);
        if new == old {
            return false;
        }
        let delta = self.clocks.value(new).wrapping_sub(self.clocks.value(old)) as i64;
        self.shift_jobs(id, new, delta);
        true
    }

    /// Re-home whoever a topology change moved into a network. The power crate
    /// appends them to its consumer list, so they are its tail.
    fn sync_net(&mut self, n: NetId) {
        let mut i = self.grid.net.consumers(n).len();
        while i > 0 {
            i -= 1;
            let m = self.grid.net.consumers(n)[i];
            // One in several networks may have been moved by another's walk
            // already and says nothing about those before it.
            if !self.sync_member(m) && self.grid.net.networks_of(m).len() == 1 {
                break;
            }
        }
    }

    /// `tp_power` reports jumps only where the clock value differs, but the
    /// world must also follow a member to another clock with the same value
    /// (after every split). `sync_member` covers both, from the clock table.
    fn drop_reported_jumps(&mut self) {
        self.grid.net.drain_rehomed().for_each(drop);
        self.circ.regrid = true;
        self.pipes.rewired = true; // fluids: idle generators look again
    }

    pub(crate) fn connect_pole(&mut self, id: EntityId, auto_wire: bool) {
        let info = *self.ents.info(id).expect("just built");
        let pole = self.grid.net.add_pole(info.surface);
        self.poles.push(PoleRow { id, pole });
        *slot(&mut self.grid.pole_owner, pole.idx(), EntityId::NONE) = id;
        self.surfaces[info.surface.idx()].set_pole(info.pos, id, true);
        if auto_wire {
            self.auto_wire(id);
            let ends = self.wired_to(id);
            self.rewired(info.surface, self.corner(id), &ends);
        }
        self.supply(id, pole, true);
    }

    /// Joins to a pole whatever stands in its area and is not joined to it yet. If the pole is
    /// not a new one and there is nothing to join, nothing is touched.
    fn supply(&mut self, id: EntityId, pole: PoleId, new: bool) {
        let info = *self.ents.info(id).expect("a pole");
        let (_, supply) = self.pole_reach(id);
        let mut joined = new;
        for e in self.members_in(&info, supply) {
            joined |= self.grid.net.attach(self.grid.member_of(e), pole);
        }
        if !joined {
            return;
        }
        self.sync_net(self.grid.net.network_of(pole));
        // Someone may now be between this network and others.
        for e in self.members_in(&info, supply) {
            self.sync_member(self.grid.member_of(e));
        }
        self.drop_reported_jumps();
    }

    /// For worlds of before form PLACING: there a pole of a better quality supplied no more
    /// than a plain one, and what stands in the rest of its area had no power.
    pub(crate) fn supply_anew(&mut self) {
        let mut poles = self.poles.clone();
        poles.sort_unstable_by_key(|p| p.id);
        for PoleRow { id, pole } in poles {
            let better = |i: &EntityInfo| self.protos.qualities.get(i.quality.idx()).is_some_and(|q| q.level > 0);
            if self.ents.info(id).is_some_and(better) {
                self.supply(id, pole, false);
            }
        }
    }

    /// Entities with a power member inside a pole's supply area.
    fn members_in(&self, pole: &EntityInfo, supply: i32) -> Vec<EntityId> {
        let lo = Pos::new(pole.pos.x - supply, pole.pos.y - supply).tile();
        let hi = Pos::new(pole.pos.x + supply - 1, pole.pos.y + supply - 1).tile();
        let r = TileRect { x0: lo.0, y0: lo.1, w: hi.0 - lo.0 + 1, h: hi.1 - lo.1 + 1 };
        let mut v = vec![];
        if supply > 0 {
            self.surfaces[pole.surface.idx()].visit(r, |e| self.corner(e), |e| v.push(e));
        }
        v.retain(|e| self.grid.member_of(*e).is_some());
        v.sort_unstable();
        v
    }

    /// Wire a new pole to those round it, as far as it is not wired yet.
    pub(crate) fn auto_wire(&mut self, id: EntityId) {
        let info = *self.ents.info(id).expect("a pole");
        let pole = self.pole_of(id).expect("a pole");
        let got: Vec<_> = self.copper_ends(id).map(|w| w.b.0).collect();
        let n = got.len();
        for e in self.wires_beside(&info, id, got).into_iter().skip(n) {
            let other = self.pole_of(e).expect("a pole");
            self.grid.net.connect(pole, other);
            self.sync_net(self.grid.net.network_of(pole));
        }
    }

    /// The poles that one of this kind gets a wire to if it is put down here. Not
    /// `but`, which is the new one itself once it stands.
    ///
    /// From the nearest outwards, leaving out one that has its fill of wires and
    /// one that is wired to a pole already chosen. Of two equally far away the one
    /// in the earlier cell of 2 x 2 tiles comes first, row by row, and in one cell
    /// the newer one. Held against the game's own choice for some 6,800 poles.
    pub fn wires_for(&self, surface: SurfaceId, pos: Pos, proto: EntityProtoId, quality: QualityId, but: EntityId) -> Vec<EntityId> {
        self.wires_beside(&EntityInfo { pos, proto, surface, dir: Dir::N, quality, force: ForceId(0) }, but, vec![])
    }
    /// The same for one that has a wire to all in `got`: these come first in what it gives back.
    fn wires_beside(&self, new: &EntityInfo, but: EntityId, mut got: Vec<EntityId>) -> Vec<EntityId> {
        let (pos, surface) = (new.pos, new.surface);
        let (reach, _) = self.protos.pole_reach(new.proto, new.quality);
        let r = TileRect::footprint(pos, (1, 1)).grown(reach / FX + 1);
        let mut near = vec![];
        for e in self.surfaces[surface.idx()].poles_near(r) {
            let at = self.ents.info(e).expect("listed pole").pos;
            let d = sq(at.x - pos.x) + sq(at.y - pos.y);
            if e != but && d <= sq(reach.min(self.pole_reach(e).0)) {
                near.push((d, at.y.div_euclid(2 * FX), at.x.div_euclid(2 * FX), std::cmp::Reverse(e)));
            }
        }
        near.sort_unstable();
        let net = &self.grid.net;
        for (.., std::cmp::Reverse(e)) in near {
            if got.len() >= tune::AUTO_WIRES {
                break;
            }
            let other = self.pole_of(e).expect("a pole");
            if !got.contains(&e) && net.wires(other).count() < tune::AUTO_WIRES && !net.wires(other).any(|p| got.contains(&self.grid.pole_owner[p.idx()])) {
                got.push(e);
            }
        }
        got
    }

    /// A pole is about to go: wire those it was wired to with each other, so that
    /// what ran through it still does, copper, red and green alike. Pair by pair,
    /// the closest first: two within reach of each other that are neither wired
    /// already nor both to a third, and neither has its fill. This is what the game
    /// does, whether a pole is mined, taken by a robot or shot, and for poles only.
    /// It also joins the two sides of one switch if both hung on the pole; ours
    /// cannot, as that wire is what a closed switch is.
    ///
    /// Before the pole is taken off, so a network stays the one it is where it can.
    /// Returns the wires it added.
    pub(crate) fn bridge(&mut self, id: EntityId) -> Vec<WireLine> {
        let mut added = vec![];
        let lines: Vec<_> = self.wire_ends(id).chain(self.copper_ends(id)).filter(|w| w.b.0 != id).collect();
        for colour in [None, Some(Wire::Red), Some(Wire::Green)] {
            let mut ends: Vec<WireEnd> = lines.iter().filter(|w| w.colour == colour).map(|w| w.b).collect();
            ends.sort_unstable();
            ends.dedup();
            let mut pairs = vec![];
            for (i, &a) in ends.iter().enumerate() {
                let others = ends[i + 1..].iter().filter(|b| b.0 != a.0 || colour.is_some());
                pairs.extend(others.map(|&b| (self.wire_length(a.0, b.0), a, b)));
            }
            pairs.sort_unstable();
            for (_, a, b) in pairs {
                let (of_a, of_b) = (self.wires_at(a, colour, id), self.wires_at(b, colour, id));
                let full = of_a.len().max(of_b.len()) >= tune::AUTO_WIRES;
                if full || of_a.contains(&b) || of_a.iter().any(|e| of_b.contains(e)) {
                    continue;
                }
                let done = match colour {
                    None => self.copper_wire(a, b, true, true),
                    Some(c) => self.signal_wire(a, b, c, true, true).is_ok(),
                };
                if done {
                    added.push(WireLine { a, b, colour });
                }
            }
        }
        added
    }

    /// The other ends of the wires of one colour at an end, but for those at `but`.
    fn wires_at(&self, end: WireEnd, colour: Option<Wire>, but: EntityId) -> Vec<WireEnd> {
        let all = self.wire_ends(end.0).chain(self.copper_ends(end.0));
        all.filter(|w| w.a == end && w.colour == colour && w.b.0 != but).map(|w| w.b).collect()
    }

    /// Whatever has a wire to this entity, copper or not.
    pub(crate) fn wired_to(&self, id: EntityId) -> Vec<EntityId> {
        let mut v: Vec<_> = self.wire_ends(id).chain(self.copper_ends(id)).map(|w| w.b.0).filter(|e| *e != id).collect();
        v.sort_unstable();
        v.dedup();
        v
    }

    /// Wires came or went with an entity whose corner is at `at`. A host reads a
    /// chunk again when something in it is named, and one of the two ends draws
    /// the wire: so the ends that stand in other chunks are named too.
    pub(crate) fn rewired(&mut self, surface: SurfaceId, at: (i32, i32), ends: &[EntityId]) {
        let chunk = |(x, y): (i32, i32)| (x.div_euclid(CHUNK), y.div_euclid(CHUNK));
        for &e in ends {
            debug_assert_eq!(self.ents.info(e).map(|i| i.surface), Some(surface));
            if chunk(self.corner(e)) != chunk(at) {
                self.changed(e);
            }
        }
    }

    /// Squared distance between two entities.
    fn wire_length(&self, a: EntityId, b: EntityId) -> i64 {
        let p = |e| self.ents.info(e).expect("a pole").pos;
        let (a, b) = (p(a), p(b));
        sq(a.x - b.x) + sq(a.y - b.y)
    }

    /// Add or cut one wire. `check` applies the reach a player is held to.
    pub(crate) fn set_wire(&mut self, a: EntityId, b: EntityId, on: bool, check: bool) -> bool {
        let (Some(pa), Some(pb)) = (self.pole_of(a), self.pole_of(b)) else { return false };
        if on && check && self.wire_length(a, b) > sq(self.pole_reach(a).0.min(self.pole_reach(b).0)) {
            return false;
        }
        let net = &mut self.grid.net;
        let done = if on { net.connect(pa, pb) } else { net.disconnect(pa, pb) };
        if done {
            for n in [self.grid.net.network_of(pa), self.grid.net.network_of(pb)] {
                self.sync_net(n);
            }
            self.drop_reported_jumps();
        }
        done
    }

    /// Take a pole out of the network. Its entity is still in place.
    pub(crate) fn disconnect_pole(&mut self, id: EntityId) {
        let info = *self.ents.info(id).expect("a pole");
        let pole = self.pole_of(id).expect("a pole");
        let near: Vec<PoleId> = self.grid.net.wires(pole).collect();
        let covered = self.members_in(&info, self.pole_reach(id).1);
        self.grid.net.remove_pole(pole);
        self.grid.pole_owner[pole.idx()] = EntityId::NONE;
        self.surfaces[info.surface.idx()].set_pole(info.pos, id, false);
        for p in near {
            self.sync_net(self.grid.net.network_of(p));
        }
        for e in covered {
            self.sync_member(self.grid.member_of(e));
        }
        self.drop_reported_jumps();
    }

    // --- views --------------------------------------------------------------

    pub fn grid(&self) -> &Grid {
        &self.grid
    }
    /// Networks an entity is part of: one for a pole, several for a machine
    /// between grids.
    pub fn networks_of(&self, id: EntityId) -> Vec<NetId> {
        match (self.pole_of(id), self.grid.member_of(id)) {
            (Some(p), _) => vec![self.grid.net.network_of(p)],
            (_, m) if m.is_some() => self.grid.net.networks_of(m),
            _ => vec![],
        }
    }
    /// Charge of an accumulator in micro-joules.
    pub fn accumulator_charge(&self, id: EntityId) -> Option<u64> {
        let info = self.ents.info(id)?;
        let is = matches!(self.protos.entities[info.proto.idx()].data, EntityData::Accumulator { .. });
        is.then(|| self.grid.net.charge(self.grid.member_of(id)))
    }
    // --- world-fix ---
    /// What a generator or solar panel gave in the last tick, micro-joules.
    pub fn produced(&self, id: EntityId) -> Option<u64> {
        let (info, m) = (self.ents.info(id)?, self.grid.member_of(id));
        match self.protos.entities[info.proto.idx()].data {
            // One that uses fluid or fuel remembers it; its offer has moved on.
            EntityData::Generator { .. } => match self.generator_view(id) {
                Some(v) => Some(v.given),
                None => Some(if m.is_some() { self.grid.net.produced(m) } else { 0 }),
            },
            EntityData::Solar { .. } => Some(if m.is_some() { self.grid.net.solar_output(m) } else { 0 }),
            _ => None,
        }
    }
    /// Poles wired to a pole.
    pub fn wires(&self, id: EntityId) -> impl Iterator<Item = EntityId> + '_ {
        self.pole_of(id).into_iter().flat_map(|p| self.grid.net.wires(p)).map(|p| self.grid.pole_owner[p.idx()])
    }
}

fn sq(v: i32) -> i64 {
    v as i64 * v as i64
}

/// Stated output, or what follows from burning or cooling its fluid.
fn generator_rating(protos: &Prototypes, p: &EntityProto) -> u64 {
    let EntityData::Generator { fluid_per_tick, max_temp, effectivity, max_output, .. } = &p.data else { return 0 };
    if *max_output > 0 {
        return *max_output;
    }
    let fluid = p.fluid_boxes.iter().find_map(|b| protos.fluids.get(b.filter.idx()));
    fluid.map_or(0, |f| {
        let units = *fluid_per_tick as f64 / FLUID_ONE as f64;
        let per_unit = f.heat_capacity as f64 * (max_temp - f.default_temp) + f.fuel_value as f64;
        f2i(units * per_unit * effectivity + 0.5).max(0) as u64
    })
}

impl Surface {
    pub fn has_free_power(&self) -> bool {
        self.free_power
    }
}
