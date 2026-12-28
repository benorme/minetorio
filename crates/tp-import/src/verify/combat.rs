//! Creatures, nests, defences, pollution and damage against the source: what
//! the bundle holds and what the world holds, sort by sort.

use super::*;
use tp_sim::combat_protos::{BodyId, HP, POLLUTION};
use tp_sim::Class as Live;

#[derive(Default)]
pub(super) struct Seen {
    pub surface: SurfaceId,
    /// By name: in the bundle.
    count: BTreeMap<String, u64>,
    creatures: Vec<(SurfaceId, Pos, EntityProtoId)>,
    /// Creatures with a nest, by nest.
    kept: BTreeMap<u64, u32>,
    grouped: std::collections::BTreeSet<u64>,
    groups: u64,
    /// Units of pollution.
    air: f64,
}
impl Seen {
    pub(super) fn group(&mut self, g: &UnitGroup) {
        let own = g.members.iter().filter_map(|m| m.unit()).filter(|m| self.grouped.insert(*m)).count();
        self.groups += (own > 0) as u64;
    }
}

impl Check<'_> {
    fn has_combat(&self) -> bool {
        !self.names.protos.combat.bodies.is_empty()
    }
    /// True if there is nothing else to compare.
    pub(super) fn fights_entity(&mut self, e: &Entity<'_>) -> bool {
        if !self.has_combat() {
            return false;
        }
        let protos = &self.names.protos;
        let data = &protos.entities[e.proto.idx()].data;
        let name = protos.entities.name(e.proto.idx());
        if let EntityData::Creature { .. } = data {
            *self.fights.count.entry(name.into()).or_default() += 1;
            self.fights.creatures.push((self.fights.surface, e.pos, e.proto));
            if let Class::Creature(c) = &e.class {
                if let Some(n) = c.creature.as_ref().and_then(|c| c.nest).and_then(|n| n.unit()) {
                    *self.fights.kept.entry(n).or_default() += 1;
                }
            }
            return true;
        }
        let class = protos.class_of(e.proto);
        if matches!(class, Live::Turret | Live::Wall | Live::Gate | Live::Radar | Live::Nest | Live::Tree) {
            *self.fights.count.entry(name.into()).or_default() += 1;
        }
        let w = &self.to.world;
        let (Some(unit), Some(body)) = (e.id, &e.body) else { return false };
        let Some(id) = self.to.entity(unit) else { return false };
        if let (Some(want), Some((now, _))) = (e.health, w.health(id)) {
            let ours = now as f64 / HP as f64;
            self.out.check("health of damaged entities", (ours - want).abs() < 0.01, || format!("{ours} instead of {want}, {unit}"));
        }
        match &e.class {
            Class::Turret(t) if class == Live::Turret => {
                let v = w.turret_view(id).expect("a turret");
                // Rounds: in magazines, and in the one it shoots from.
                let mut given = 0;
                for s in body.inventories.iter().flat_map(|i| &i.slots) {
                    let whole = protos.items[s.item.idx()].magazine_size.max(1);
                    let left = s.extra.as_ref().and_then(|x| x.ammo).unwrap_or(whole);
                    given += (s.count - 1) * whole + left;
                }
                let slots = w.slots(id, role::AMMO).unwrap_or(&[]);
                let ours = v.rounds + slots.iter().filter(|s| s.count > 0).map(|s| s.count * protos.items[s.item.idx()].magazine_size.max(1)).sum::<u32>();
                self.out.check("rounds in turrets", ours == given, || format!("{ours} instead of {given}, turret {unit}"));
                let listed = t.priority_targets.as_ref().map_or(0, |j| serde_json::from_str::<Vec<String>>(j.0.get()).map_or(0, |l| l.len()));
                let own = w.turret_priority(id).map_or((0, false), |p| (p.0.len(), p.1));
                self.out.check("turret priorities", own == (listed, t.ignore_unprioritised_targets), || format!("turret {unit}"));
            }
            Class::Creature(c) if class == Live::Nest => {
                let v = w.nest_view(id).expect("a nest");
                let (ours, want) = (v.absorbed as f64 / POLLUTION as f64, c.absorbed_pollution.unwrap_or(0.0));
                self.out.check("pollution in nests", (ours - want).abs() < 1e-3, || format!("{ours} instead of {want}, nest {unit}"));
            }
            Class::Wall(g) if class == Live::Gate => {
                let want = g.is_opened || g.is_opening;
                self.out.check("gates open or not", w.gate_is_open(id) == want, || format!("gate {unit}"));
            }
            _ => {}
        }
        false
    }
    pub(super) fn fights_air(&mut self, t: &TileChunk) {
        if self.has_combat() && t.pollution > 0.0 {
            self.fights.air += t.pollution;
            let ours = self.to.world.pollution_at(self.fights.surface, t.cx, t.cy) as f64 / POLLUTION as f64;
            self.out.check("pollution of chunks", (ours - t.pollution).abs() < 1e-3, || format!("{ours} instead of {}, chunk {} {}", t.pollution, t.cx, t.cy));
        }
    }
    pub(super) fn fights_force(&mut self, f: &Force<'_>) {
        if self.has_combat() && self.to.world.is_hive(f.name) {
            let want = f.surfaces.iter().map(|s| s.1.evolution).fold(0.0, f64::max);
            let ours = self.to.world.evolution(f.name);
            self.out.check("evolution", (ours - want).abs() < 1e-9, || format!("{ours} instead of {want}"));
        }
    }

    /// The census, and creatures one by one.
    pub(super) fn fights(&mut self) {
        if !self.has_combat() {
            return;
        }
        let w = &self.to.world;
        let protos = w.protos();
        let mut have: BTreeMap<String, u64> = BTreeMap::new();
        let mut add = |p: EntityProtoId| *have.entry(protos.entities.name(p.idx()).into()).or_default() += 1;
        for (id, i) in w.entities().iter() {
            let class = w.entities().locate(id).expect("live").0;
            if matches!(class, Live::Turret | Live::Wall | Live::Gate | Live::Radar | Live::Nest | Live::Tree) {
                add(i.proto);
            }
        }
        let bodies: Vec<BodyId> = w.combat().creatures().map(|c| c.body).collect();
        let mut ours: Vec<(SurfaceId, Pos, EntityProtoId)> = vec![];
        for b in &bodies {
            let c = w.creature(*b).expect("listed");
            add(c.proto);
            // The crate keeps no surface in the view; positions tell enough.
            ours.push((SurfaceId(0), c.pos, c.proto));
        }
        let seen = std::mem::take(&mut self.fights);
        for (name, want) in &seen.count {
            let n = have.get(name).copied().unwrap_or(0);
            self.out.check("census of combat, by prototype", n == *want, || format!("{name}: {n} instead of {want}"));
        }
        let extra = have.keys().filter(|k| !seen.count.contains_key(*k)).count();
        self.out.check("census of combat, by prototype", extra == 0, || format!("{extra} sorts that the source has not"));
        let mut given: Vec<_> = seen.creatures.iter().map(|c| (SurfaceId(0), c.1, c.2)).collect();
        given.sort_unstable_by_key(|c| (c.1, c.2));
        ours.sort_unstable_by_key(|c| (c.1, c.2));
        self.out.check("every creature in its place", given == ours, || format!("{} and {}", given.len(), ours.len()));
        for (nest, want) in &seen.kept {
            let n = self.to.entity(*nest).and_then(|i| self.to.world.nest_view(i)).map_or(0, |v| v.creatures);
            self.out.check("creatures of a nest", n == *want, || format!("{n} instead of {want}, nest {nest}"));
        }
        let c = self.to.world.combat().counts();
        self.out.check("creature groups", c.groups as u64 == seen.groups, || format!("{} instead of {}", c.groups, seen.groups));
        let total = self.to.world.combat().pollution_totals();
        let ours = total.stored as f64 / POLLUTION as f64;
        self.out.check("pollution of the world", (ours - seen.air).abs() < 1.0, || format!("{ours} instead of {}", seen.air));
    }
}
