//! Building straight over what stands there already: a better belt over a lesser one, a steel
//! chest over a wooden one, or the same thing turned another way.
//!
//! One rule for everything. Two things may take each other's place if the original puts them in
//! one group and they are equally large; a splitter, which is two tiles wide, and belts may as
//! well. What the old one held, what it was making and how it was set up goes over to the new
//! one; what finds no room there goes to whoever builds, with the old one itself.
//!
//! Measured in the original, every thing against every other (local/night/replace, replace2).

use crate::action::*;
use crate::control::{Control, WireEnd, WireLine};
use crate::entity::{Class, EntityInfo};
use crate::inventory::Slot;
use crate::plumbing::Lifted;
use crate::proto::*;
use crate::world::World;
use crate::robots::{RequestRules, RequestSection};
use tp_base::*;
use tp_belt::{Payload, SplitterConfig};

/// Length of a tile along a belt.
const TILE: i32 = tp_belt::geom::STRAIGHT_LEN as i32;

/// The inventories that go over, each to the one with the same role.
const ROLES: [InvRole; 9] =
    [role::MAIN, role::INPUT, role::OUTPUT, role::FUEL, role::MODULES, role::BURNT, role::TRASH, role::AMMO, role::CARGO];

/// Everything a thing hands on.
#[derive(Default)]
struct Kept {
    /// Role, first slot automation leaves alone if it is not the last, filters, contents.
    stores: Vec<(InvRole, Option<u16>, Vec<ItemId>, Vec<Slot>)>,
    recipe: Option<(RecipeId, QualityId)>,
    /// Part of the craft under way, towards the next bonus.
    craft: (Option<f64>, u32),
    /// Fluid a machine keeps to itself, in recipe order.
    stock: Vec<u64>,
    /// What is left of the fuel that burns.
    heat: u64,
    arm: Option<crate::inserter::Kept>,
    /// By lane line of the old one: which half of a splitter, which lane, how far along the tile.
    riding: Vec<(usize, usize, i32, Payload)>,
    /// An underground's far end, or a loader that unloads.
    exit: Option<bool>,
    splitter: Option<SplitterConfig>,
    wires: Vec<WireLine>,
    control: Option<Control>,
    requests: Option<(Vec<RequestSection>, RequestRules)>,
    storage: Option<(ItemId, QualityId)>,
    mirrored: bool,
}

fn belt_kind(p: &EntityProto) -> Option<u8> {
    if let EntityData::Belt { kind, .. } = p.data { Some(kind) } else { None }
}

impl World {
    /// What gives way to `info`: nothing if the ground is free, or if something stands there that
    /// does not.
    pub fn gives_way(&self, info: &EntityInfo) -> Vec<EntityId> {
        let Some(p) = self.protos.entities.get(info.proto.idx()) else { return vec![] };
        let mut old = vec![];
        if p.group == 0 {
            return old;
        }
        let Some(s) = self.surfaces.get(info.surface.idx()) else { return old };
        for (x, y) in self.rect(info).tiles() {
            let e = s.at(x, y);
            if e.is_some() && !old.contains(&e) {
                old.push(e);
            }
        }
        if old.iter().all(|e| self.ents.info(*e).is_some_and(|o| self.takes_place(o, info))) { old } else { vec![] }
    }

    /// Whether `new` may be built straight over `old`.
    fn takes_place(&self, old: &EntityInfo, new: &EntityInfo) -> bool {
        let (o, n) = (&self.protos.entities[old.proto.idx()], &self.protos.entities[new.proto.idx()]);
        if o.group != n.group || old.force != new.force {
            return false;
        }
        let turn = new.dir.rotated(16 - old.dir.0).0;
        let another = (old.proto, old.quality) != (new.proto, new.quality);
        match (belt_kind(o), belt_kind(n)) {
            // Over either half of it, or either half over it.
            (Some(2), Some(k)) | (Some(k), Some(2)) if k != 2 => return turn == 0,
            _ if old.pos != new.pos || (o.w, o.h) != (n.w, n.h) => return false,
            (Some(1), Some(1)) => return another && turn == 0,
            // One that parts the lanes takes any way round.
            (Some(1), Some(5)) | (Some(5), Some(1)) => return turn % 4 == 0,
            (Some(1), _) | (_, Some(1)) => return turn % 8 == 0,
            _ => {}
        }
        // The same again: only another way round.
        another || (turn % 4 == 0 && n.turns_over() >> (turn / 4) & 1 != 0)
    }

    /// Put up `info` where `old` stands, which [`World::gives_way`] named.
    pub(crate) fn build_over(&mut self, info: EntityInfo, old: &[EntityId], by: PlayerId) -> Result<EntityId, Reject> {
        let first = *old.first().ok_or(Reject::Blocked)?;
        let was = *self.ents.info(first).ok_or(Reject::NoSuchEntity)?;
        if (was.proto, was.quality) == (info.proto, info.quality) {
            self.rotate(first, info.dir)?;
            // It is the same one: whoever builds keeps theirs.
            self.give_mined(by, &self.protos.clone().entities[info.proto.idx()].mined, info.quality);
            return Ok(first);
        }
        self.placeable(&info, old)?;
        let recipe = self.recipe_over(first, &info);
        let mirrored = self.is_mirrored(first);
        let pipes = if self.has_ports(was.proto) || self.has_ports(info.proto) {
            self.lift_for(first, &info, mirrored, recipe.map_or(RecipeId::NONE, |r| r.0))?
        } else {
            Lifted::default()
        };
        let mut kept: Vec<Kept> = old.iter().map(|&e| self.take_out(e, recipe, info.proto)).collect();
        kept[0].mirrored = mirrored;
        let halves: Vec<EntityInfo> = old.iter().map(|e| *self.ents.info(*e).expect("stands here")).collect();
        // The poles around a pole hold on to each other for the moment in which there is none.
        let cables = self.pole_of(first).is_some().then(|| (self.copper_ends(first).map(|w| w.b).collect::<Vec<_>>(), self.bridge(first)));
        for &e in old {
            self.mine(e, by)?;
        }
        let id = self.put_up(info, by, cables.is_none());
        for (kept, was) in kept.into_iter().zip(halves) {
            self.put_in(id, kept, &was, by);
        }
        if let Some((ends, between)) = cables {
            self.wire_as_was(id, &ends, between);
        }
        self.rewired(info.surface, self.corner(id), &self.wired_to(id));
        self.refill(id, &pipes);
        self.changed(id);
        // Last: what was planned here has its say after what the old one was set to.
        self.site_built(id, &info);
        Ok(id)
    }

    /// What the new one goes on making: the recipe of the old one, if it can.
    fn recipe_over(&self, old: EntityId, new: &EntityInfo) -> Option<(RecipeId, QualityId)> {
        let EntityData::Crafter { c } = &self.protos.entities[new.proto.idx()].data else { return None };
        if c.fixed_recipe.is_some() {
            return Some((c.fixed_recipe, self.protos.plain()));
        }
        let v = self.crafter_view(old).filter(|v| v.recipe.is_some())?;
        let made = self.protos.recipes[v.recipe.idx()].categories & c.categories != 0;
        made.then_some((v.recipe, v.quality))
    }

    /// Empty a thing that is about to go, of all that its successor can use.
    fn take_out(&mut self, id: EntityId, recipe: Option<(RecipeId, QualityId)>, to: EntityProtoId) -> Kept {
        let (class, row) = self.ents.locate(id).expect("stands here");
        let mut kept = Kept { recipe, exit: Some(self.is_exit(id)), ..Default::default() };
        if class == Class::Crafter {
            let v = self.crafter_view(id).expect("a crafter");
            if recipe.is_some_and(|r| r == (v.recipe, v.quality)) {
                kept.craft = (self.crafter_leave_craft(row), v.bonus_progress);
                let (from, n) = self.crafter_tanks(row);
                kept.stock = self.fluids.data[from..from + n].to_vec();
            }
            kept.heat = v.fuel_energy;
        }
        if class == Class::Inserter {
            kept.arm = Some(self.inserter_hand_on(row));
        }
        for r in ROLES {
            let Some(inv) = self.inventory_of(id, r).filter(|i| i.is_some()) else { continue };
            let slots = self.inv.slots(inv).to_vec();
            let bar = Some(self.inv.bar(inv)).filter(|b| (*b as usize) < slots.len());
            kept.stores.push((r, bar, self.inv.filters_of(inv).to_vec(), slots));
            for s in self.inv.slots_mut(inv) {
                s.count = 0;
            }
        }
        if let Some(l) = self.logi_chest(id) {
            let c = &self.robots.chests[l];
            kept.requests = Some((c.sections.clone(), c.rules));
            kept.storage = Some((c.filter.item(), c.filter.quality()));
        }
        if matches!(class, Class::Belt | Class::Loader) {
            kept.riding = self.lift_riding(id, belt_kind(&self.protos.entities[to.idx()]));
            kept.splitter = self.splitter_config(id);
        }
        kept.wires = self.wire_ends(id).filter(|w| w.b.0 != id).collect();
        kept.control = self.control(id).cloned();
        kept
    }

    /// Give the new one what the old one had.
    fn put_in(&mut self, id: EntityId, kept: Kept, was: &EntityInfo, by: PlayerId) {
        let (class, row) = self.ents.locate(id).expect("just built");
        if kept.mirrored && !self.is_mirrored(id) {
            let _ = self.mirror(id);
        }
        if class == Class::Crafter {
            if let Some((r, q)) = kept.recipe {
                self.crafter_import_recipe(row, r, q);
            }
            self.crafter_set_fuel(row, kept.heat);
            let (from, n) = self.crafter_tanks(row);
            if kept.stock.len() == n {
                self.fluids.data[from..from + n].copy_from_slice(&kept.stock);
            }
        }
        for (r, bar, filters, slots) in kept.stores {
            self.fill_as_was(id, r, slots, &filters, bar, by);
        }
        if class == Class::Crafter {
            // What it has made in all is counted anew.
            self.crafter_restore(row, kept.craft.0, kept.craft.1, 0);
        }
        if let (Some(arm), Class::Inserter) = (kept.arm, class) {
            self.inserter_take_over(row, arm);
        }
        if let (Some((sections, rules)), true) = (kept.requests, self.logi_chest(id).is_some()) {
            let _ = self.set_requests(id, sections);
            // A buffer does not ask other buffers.
            let from_buffers = rules.from_buffers && was.proto == self.ents.info(id).expect("just built").proto;
            let _ = self.set_request_rules(id, RequestRules { from_buffers, ..rules });
        }
        if let Some((item, quality)) = kept.storage.filter(|s| s.0.is_some() || s.1.is_some()) {
            let _ = self.set_storage_filter(id, item, quality);
        }
        if matches!(class, Class::Belt | Class::Loader) {
            let same = belt_kind(&self.protos.entities[was.proto.idx()]) == belt_kind(&self.protos.entities[self.ents.info(id).expect("just built").proto.idx()]);
            if same && kept.exit.is_some_and(|e| e != self.is_exit(id)) {
                let _ = self.flip(id);
            }
            self.set_riding(id, kept.riding, was, by);
            if let Some(cfg) = kept.splitter {
                let _ = self.set_splitter(id, cfg);
            }
        }
        // A belt's condition is nothing to a splitter.
        let forks = [was.proto, self.ents.info(id).expect("just built").proto].map(|p| belt_kind(&self.protos.entities[p.idx()]) == Some(2));
        if let Some(control) = kept.control.filter(|c| *c != Control::default() && forks[0] == forks[1]) {
            let _ = self.set_control(id, control);
        }
        for w in kept.wires {
            if let Some(colour) = w.colour {
                let _ = self.signal_wire((id, w.a.1), w.b, colour, true, false);
            }
        }
    }

    /// Fill an inventory as another was, slot by slot; what does not fit goes to `by`.
    fn fill_as_was(&mut self, id: EntityId, r: InvRole, slots: Vec<Slot>, filters: &[ItemId], bar: Option<u16>, by: PlayerId) {
        let inv = self.inventory_of(id, r).filter(|i| i.is_some());
        let mut over = vec![];
        for (k, s) in slots.into_iter().enumerate().filter(|s| s.1.count > 0) {
            let went = inv.map_or(0, |inv| {
                // What only comes out by hand may lie there all the same.
                let cap = match r {
                    role::OUTPUT | role::BURNT => self.protos.items[s.item.idx()].stack_size,
                    _ => self.takes_by_hand(id, r, s.stack()),
                };
                match self.inv.slots_mut(inv).get_mut(k) {
                    Some(t) if cap > 0 && (t.count == 0 && (t.item.is_none() || t.holds(s.item, s.quality))) => {
                        *t = s;
                        s.count
                    }
                    _ if cap > 0 => self.inv.insert(&mut self.ents, inv, s.stack(), cap, None),
                    _ => 0,
                }
            });
            if went < s.count {
                over.push(ItemStack { count: s.count - went, ..s.stack() });
            }
        }
        if let Some(inv) = inv {
            let n = self.inv.slots(inv).len();
            for (k, &f) in filters.iter().enumerate().take(n).filter(|f| f.1.is_some()) {
                self.inv.set_filter(&mut self.ents, inv, k as u16, f);
            }
            if let Some(bar) = bar.filter(|b| (*b as usize) < n) {
                self.inv.set_bar(&mut self.ents, inv, bar);
            }
            self.inv.wake_both(&mut self.ents, inv);
        }
        self.modules_changed(id, r);
        over.into_iter().for_each(|st| self.give(by, st));
    }

    /// Wire a pole that took another's place: to all that one was wired to, as far as it reaches,
    /// and then on as any new one is. `between` are the wires that held the others together.
    fn wire_as_was(&mut self, id: EntityId, ends: &[WireEnd], between: Vec<WireLine>) {
        for &e in ends {
            self.copper_wire((id, 0), e, true, true);
        }
        for w in between {
            match w.colour {
                None => drop(self.copper_wire(w.a, w.b, false, false)),
                Some(c) => drop(self.signal_wire(w.a, w.b, c, false, false)),
            }
        }
        self.auto_wire(id);
    }

    // --- belts ----------------------------------------------------------------

    /// Half, lane and how far along the tile a line of a belt, an underground or a splitter begins,
    /// and how much of the tile it is.
    fn line_place(&self, id: EntityId, k: usize, len: i32) -> Option<(usize, usize, i32, i32)> {
        let kind = belt_kind(&self.protos.entities[self.ents.info(id)?.proto.idx()])?;
        Some(match kind {
            2 if k < 4 => (k / 2, k % 2, 0, len),
            2 => (k / 2 - 2, k % 2, TILE - len, len),
            // The part under the ground is no part of the tile.
            1 if k > 1 => return None,
            1 if self.is_exit(id) => (0, k, TILE - len, len),
            1 => (0, k, 0, len),
            _ => (0, k, 0, TILE),
        })
    }

    /// Take off what rides on a belt that is about to go, for one of `kind`.
    fn lift_riding(&mut self, id: EntityId, kind: Option<u8>) -> Vec<(usize, usize, i32, Payload)> {
        let surface = self.ents.info(id).expect("a belt piece").surface.idx();
        let Some(lines) = self.belts[surface].tiles.lines(id).copied().filter(|_| kind.is_some()) else { return vec![] };
        let mut kept = vec![];
        for (k, l) in lines.into_iter().enumerate().filter(|l| l.1.is_some()) {
            let b = &self.belts[surface];
            let (at, len) = (b.net.locate(l, 0), b.net.line_desc(l).len as i32);
            let Some((half, lane, from, much)) = self.line_place(id, k, len) else { continue };
            if at.seg.is_none() {
                continue;
            }
            let b = &mut self.belts[surface];
            while let Some(hit) = b.net.peek(at.seg, at.pos + (at.pos > 0) as i32, at.pos + len) {
                kept.push((half, lane, from + (hit.pos - at.pos) * much / len, hit.payload));
                b.net.take(at.seg, hit.index);
            }
        }
        kept
    }

    /// Lay that on the new one, at the same place of the same lane.
    fn set_riding(&mut self, id: EntityId, riding: Vec<(usize, usize, i32, Payload)>, was: &EntityInfo, by: PlayerId) {
        if riding.is_empty() {
            return;
        }
        // What is pushed off the new one goes the way of what lay on the old one.
        self.mined_by.push((id, by));
        let info = *self.ents.info(id).expect("a belt piece");
        let surface = info.surface.idx();
        let (from, to) = (self.half_of(was), self.half_of(&info));
        let lines = *self.belts[surface].tiles.lines(id).expect("just added");
        let dives = belt_kind(&self.protos.entities[info.proto.idx()]) == Some(1);
        for (half, lane, along, payload) in riding {
            // Which half of the new one lies where that half of the old one lay.
            let half = match (from, to) {
                (None, None) => 0,
                (Some(_), Some(_)) => half,
                (None, Some(right)) => (was.pos.tile() == right) as usize,
                (Some(right), None) => {
                    if (info.pos.tile() == right) as usize != half {
                        self.give(by, crate::belts::stack_of(payload));
                        continue;
                    }
                    0
                }
            };
            let places = (0..8).filter(|&k| lines[k].is_some()).filter_map(|k| {
                let len = self.belts[surface].net.line_desc(lines[k]).len as i32;
                let (h, l, from, much) = self.line_place(id, k, len)?;
                ((h, l) == (half, lane)).then_some((k, len, from, much))
            });
            // Of an underground only half a tile lies above the ground, and what lay on the other half goes.
            let best = places.map(|p| ((p.2 - along).max(along - p.2 - p.3 + 1).max(0), p)).min().filter(|b| b.0 == 0 || !dives).map(|b| b.1);
            match best {
                Some((k, len, from, much)) => {
                    let pos = ((along - from).clamp(0, much - 1) * len / much) as u16;
                    self.reseed.push((surface as u16, lines[k], pos, payload));
                }
                None => self.give(by, crate::belts::stack_of(payload)),
            }
        }
    }

    /// The tile of a splitter's right half; `None` for what has no halves.
    fn half_of(&self, info: &EntityInfo) -> Option<(i32, i32)> {
        let p = &self.protos.entities[info.proto.idx()];
        if belt_kind(p) != Some(2) {
            return None;
        }
        let r = self.rect(info);
        let second = (r.x0 + r.w - 1, r.y0 + r.h - 1);
        // Right of north is east, right of east is south.
        Some(if matches!(info.dir, Dir::N | Dir::E) { second } else { (r.x0, r.y0) })
    }
}
