//! Compares a freshly built world with the bundle it came from, before its
//! first tick.

// --- robots ---
mod robots;
// --- rail ---
mod rail;
// --- space ---
mod space;
// --- combat ---
mod combat;
mod scenery;
mod ground;

use crate::bundle::*;
use crate::load::{circuits::signal, Imported};
use crate::model::*;
use crate::names::Names;
use crate::report::Findings;
use std::collections::BTreeMap;
use std::fmt;
use tp_base::*;
use tp_belt::{BeltNet, LineId};
use tp_circuit::{Sel, SignalId, Wire};
use tp_sim::World;
use tp_sim::action::role;
use tp_sim::job::CLOCK_ONE;
use tp_sim::proto::EntityData;

/// Agreements and disagreements by subject.
#[derive(Default, Debug)]
pub struct Verified {
    pub same: BTreeMap<&'static str, u64>,
    pub different: Findings,
    /// Our network by the electric network of the source, for those that some
    /// machine is in alone.
    pub networks: BTreeMap<u64, u32>,
    /// Beacons that hold modules here.
    pub beacons: u64,
}
impl Verified {
    /// A difference with a known cause.
    fn explained(&mut self, why: String, example: impl FnOnce() -> String) {
        self.different.add(why, example);
    }
    fn check(&mut self, what: &'static str, ok: bool, example: impl FnOnce() -> String) {
        if ok {
            *self.same.entry(what).or_default() += 1;
        } else {
            self.different.add(what, example);
        }
    }
}
impl fmt::Display for Verified {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let mut subjects: Vec<&str> = self.same.keys().copied().chain(self.different.0.keys().map(String::as_str)).collect();
        subjects.sort_unstable();
        subjects.dedup();
        writeln!(f, "{:>9} {:>9}  subject", "same", "different")?;
        for s in subjects {
            let d = self.different.0.get(s);
            writeln!(f, "{:>9} {:>9}  {s}", self.same.get(s).unwrap_or(&0), d.map_or(0, |d| d.count))?;
            for e in d.iter().flat_map(|d| &d.examples) {
                writeln!(f, "                       e.g. {e}")?;
            }
        }
        Ok(())
    }
}

/// The merged run a line belongs to in the source, as far as it can be told
/// from one line: where it is fed from, where it leads, how long it is.
struct Run {
    unit: u64,
    line: u8,
    outs: Vec<(u64, u8)>,
    key: (Vec<(u64, u8)>, Vec<(u64, u8)>, i32),
}

struct Check<'a> {
    names: &'a Names,
    to: &'a Imported,
    out: Verified,
    runs: Vec<Run>,
    nets: BTreeMap<u64, u32>,
    back: BTreeMap<u32, u64>,
    /// All accumulators together, joules: theirs and ours.
    charge: (f64, f64),
    // --- circuits ---
    /// The circuit networks as given: colour, members, values.
    circuits: Vec<Given>,
    // --- fluids ---
    /// All fluid in the source by kind, 1/65536 unit.
    fluids: Vec<u64>,
    // --- robots ---
    robots: robots::Seen,
    // --- space ---
    space: space::Seen,
    // --- combat ---
    fights: combat::Seen,
    scenery: scenery::Seen,
    ground: ground::Seen,
}

/// A circuit network of the source.
struct Given {
    id: u64,
    wire: Wire,
    ends: Vec<(u64, u8)>,
    values: Vec<(SignalId, i64)>,
}

pub fn verify(bundle: &Bundle, to: &Imported) -> Result<Verified, ImportError> {
    let mut c = Check { names: &bundle.names, to, out: Verified::default(), runs: vec![], nets: BTreeMap::new(), back: BTreeMap::new(), charge: (0.0, 0.0), circuits: vec![], fluids: vec![0; bundle.names.fluids.len()], robots: Default::default(), space: Default::default(), fights: Default::default(), scenery: Default::default(), ground: Default::default() };
    bundle.read(OnBadLine::Stop, &mut c)?;
    c.links();
    let mut later = World::load(&to.world.save()).expect("its own snapshot");
    later.tick();
    c.circuits(&bundle.names, &later);
    c.space(&later); // space
    c.fluids(&bundle.names);
    c.fights();
    c.scenery();
    c.ground();
    let (want, ours) = c.charge;
    c.out.check("charge of all accumulators", (want - ours).abs() <= want * 1e-6 + 1.0, || format!("{ours} J instead of {want} J"));
    Ok(c.out)
}

fn links(v: &[LineLink]) -> Vec<(u64, u8)> {
    let mut v: Vec<_> = v.iter().map(|l| (l.unit, l.line)).collect();
    v.sort_unstable();
    v
}

impl Check<'_> {
    fn net(&self, id: EntityId) -> Option<&BeltNet> {
        self.to.world.belt_net(self.to.world.entities().info(id)?.surface)
    }
    fn line(&self, unit: u64, line: u8) -> Option<(&BeltNet, LineId)> {
        let id = self.to.entity(unit)?;
        let net = self.net(id)?;
        Some((net, net.line_of(id, line - 1)?))
    }

    /// What a drill or a crafter puts its goods into. The source names nothing if it
    /// had not looked yet or there is nothing.
    fn way_out(&mut self, unit: u64, id: EntityId, want: Option<Ref>) {
        let Some(want) = want.and_then(|r| r.unit()).and_then(|u| self.to.entity(u)) else { return };
        let found = self.to.world.outlet_target(id);
        self.out.check("way out", found == Some(want), || format!("{found:?} instead of {want:?}, machine {unit}"));
    }

    fn belt(&mut self, unit: u64, b: &Belt<'_>) {
        let open = b.belt_to_ground_type.is_some() && b.underground_belt_neighbour.is_none();
        let exit = b.belt_to_ground_type == Some(Flow::Output);
        let own = if open || exit { 2 } else { b.lines.len() };
        for (line, k) in b.lines.iter().take(own).zip(1u8..) {
            let run = (links(&line.input_lines), links(&line.output_lines), line.seg_len);
            let name = || format!("line {k} of {unit}");
            let Some((net, l)) = self.line(unit, k) else {
                self.out.check("belt line exists", false, name);
                continue;
            };
            let len = net.line_desc(l).len as i32;
            let at = net.locate(l, 0);
            let placed: Vec<(i32, ItemStack)> = net
                .items(at.seg, at.pos + (at.pos > 0) as i32, at.pos + len)
                .map(|i| (at.pos + len - i.pos, ItemStack { item: i.payload.item(), quality: i.payload.quality(), count: i.payload.count() as u32 }))
                .collect();
            let given: Vec<(i32, ItemStack)> = line.items.iter().map(|i| (i.lead, i.stack())).collect();
            self.out.check("belt line exists", true, name);
            self.out.check("belt line length", len == line.len, || format!("{len} instead of {}, line {k} of {unit}", line.len));
            // An item exactly on a joint may be counted with either line.
            let strip = |v: &[(i32, ItemStack)]| v.iter().filter(|i| i.0 > 0 && i.0 < len).copied().collect::<Vec<_>>();
            let same = strip(&placed) == strip(&given);
            self.out.check("belt line contents, position by position", same, || format!("line {k} of {unit}: {:?} instead of {:?}", places(&placed), places(&given)));
            for w in given.windows(2).filter(|w| w[1].0 - w[0].0 < tp_belt::SPACING) {
                let kept = placed.iter().any(|p| p.0 == w[0].0) && placed.iter().any(|p| p.0 == w[1].0);
                self.out.check("belt item pairs closer than 64", kept, || {
                    format!("at {} and {}, line {k} of {unit}: now {:?}", w[0].0, w[1].0, places(&placed))
                });
            }
            self.runs.push(Run { unit, line: k, outs: run.1.clone(), key: run });
        }
    }

    /// Every line leads where the source says. The source names only the ends
    /// of a merged run, so a step within a run must stay in the same run.
    fn links(&mut self) {
        self.runs.sort_unstable_by_key(|r| (r.unit, r.line));
        let runs = std::mem::take(&mut self.runs);
        let units: BTreeMap<EntityId, u64> = self.to.units.iter().map(|u| (u.1, u.0)).collect();
        for r in &runs {
            let Some((net, l)) = self.line(r.unit, r.line) else { continue };
            let next = net.line_target(l).map(|(t, _)| net.line_desc(t)).map(|d| (units[&d.owner], d.index + 1));
            let splitter_in = r.line <= 4 && r.outs.iter().all(|o| o.0 == r.unit) && !r.outs.is_empty();
            let ok = match next {
                // Into the same lane of its own output halves.
                None if splitter_in => r.outs.iter().all(|o| o.1 > 4 && o.1 % 2 == r.line % 2),
                None => r.outs.is_empty(),
                Some(n) if r.outs.contains(&n) => true,
                Some(n) => runs.binary_search_by_key(&n, |r| (r.unit, r.line)).is_ok_and(|i| runs[i].key == r.key),
            };
            self.out.check("belt line leads where it did", ok, || {
                format!("line {} of {} leads to {next:?}, its run to {:?}", r.line, r.unit, r.outs)
            });
        }
    }

    /// Same members on one wire, and the same values after one tick.
    fn circuits(&mut self, names: &Names, later: &World) {
        let w = &self.to.world;
        let mut seen = BTreeMap::new();
        for g in std::mem::take(&mut self.circuits) {
            let ends: Vec<_> = g.ends.iter().filter_map(|e| Some((self.to.entity(e.0)?, e.1))).collect();
            let nets: Vec<_> = ends.iter().map(|e| w.signal_network(*e, g.wire)).collect();
            let first = nets.first().copied().flatten();
            let size = first.map_or(0, |n| w.circuits().network_size(n));
            let together = first.is_some() && nets.iter().all(|n| *n == first);
            let own = first.is_some_and(|n| seen.insert(n, g.id).is_none());
            let ok = together && own && size == g.ends.len();
            self.out.check("circuit network members", ok, || format!("network {}: {size} instead of {}", g.id, g.ends.len()));
            let (Some(&end), true) = (ends.first(), ok) else { continue };
            let mut got: Vec<(SignalId, i64)> = later.signals_at(end, Sel::new(g.wire == Wire::Red, g.wire == Wire::Green)).map(|e| (e.0, e.1 as i64)).collect();
            let mut want = g.values;
            // Tanks: as they are now. By the next reading a tick has passed, in
            // which machines hand over what they had in stock.
            let is_tank = |id: EntityId| w.control(id).is_some() && w.fluid_boxes(id) == 1 && w.crafter_view(id).is_none();
            let tanks: Vec<EntityId> = ends.iter().map(|e| e.0).filter(|id| is_tank(*id)).collect();
            if !tanks.is_empty() {
                let mut sum = BTreeMap::new();
                for v in tanks.iter().filter_map(|t| w.fluid_view(*t, 0)).filter(|v| v.fluid.is_some()) {
                    *sum.entry(names.protos.signals.fluid(v.fluid)).or_insert(0) += (v.amount / 65_536) as i64;
                }
                got = sum.into_iter().filter(|e| e.1 != 0).collect();
            }
            got.sort_unstable();
            want.sort_unstable();
            // Boxes of pumps and boilers are part of the pool here, so a tank's
            // share of it differs a little. The source's own readings are also a
            // tick older than its contents.
            let near = got.len() == want.len() && got.iter().zip(&want).all(|(a, b)| a.0 == b.0 && (a.1 - b.1).abs() * 200 <= b.1.abs().max(200));
            let named = |v: &[(SignalId, i64)]| v.iter().map(|e| (e.0 .0, e.1)).collect::<Vec<_>>();
            if got != want && near {
                self.out.explained("circuit values within 0.5 %".into(), || format!("network {}: {:?} instead of {:?}", g.id, named(&got), named(&want)));
            } else {
                self.out.check("circuit values", got == want, || format!("network {}: {:?} instead of {:?}", g.id, named(&got), named(&want)));
            }
        }
    }
    fn fluids(&mut self, names: &Names) {
        let ours = self.to.world.fluid_totals();
        for (i, (&want, &have)) in self.fluids.clone().iter().zip(&ours).enumerate().filter(|(_, v)| *v.0 > 0 || *v.1 > 0) {
            let ok = want.abs_diff(have) <= want / 100_000 + 65_536;
            let units = |v: u64| v as f64 / 65_536.0;
            self.out.check("fluid total", ok, || format!("{}: {:.1} instead of {:.1}", names.fluids.name(i as u16), units(have), units(want)));
        }
        let open = self.to.world.open_joints();
        self.out.check("fluid joints closed", open == 0, || format!("{open} open"));
    }

    fn entity(&mut self, e: &Entity<'_>, surface: u32) {
        self.ground_entity(e, surface);
        // --- combat ---
        if self.fights_entity(e) {
            return;
        }
        let (Some(unit), Some(body)) = (e.id, &e.body) else { return };
        if self.robots_entity(unit, e, body) || self.space_entity(unit, e, body, surface) {
            return;
        }
        let Some(id) = self.to.entity(unit) else {
            self.out.check("entity placed", false, || unit.to_string());
            return;
        };
        self.out.check("entity placed", true, String::new);
        let w = &self.to.world;
        if let ([theirs], [ours]) = (&body.electric_networks[..], &w.networks_of(id)[..]) {
            self.out.networks.entry(*theirs).or_insert(ours.0);
        }
        let protos = w.protos();
        match &e.class {
            Class::Belt(b) => self.belt(unit, b),
            Class::Inserter(i) => {
                let Some(at) = w.arm_targets(id) else { return };
                let ground = w.arm_over_ground(id).unwrap_or_default();
                let mut both = true;
                for (name, found, want, over) in [("arm source", at[0], i.pickup_target, ground[0]), ("arm target", at[1], i.drop_target, ground[1])] {
                    let want_id = want.and_then(|r| r.unit()).and_then(|u| self.to.entity(u));
                    both &= found.is_some() || over;
                    let ok = found == want_id.unwrap_or(EntityId::NONE);
                    let lies = want_id.and_then(|i| w.entities().info(i)).map(|i| &protos.entities[i.proto.idx()]);
                    if let Some(p) = lies.filter(|p| !ok && !p.solid) {
                        let kind = protos.kinds.name(p.kind.idx());
                        self.out.explained(format!("{name} is a {kind}, not there for arms yet"), || format!("arm {unit}"));
                        continue;
                    }
                    if want.is_none() && !ok {
                        // The game only looks when the arm next needs to know.
                        self.out.explained(format!("{name} found where the source had not looked yet"), || format!("arm {unit}"));
                        continue;
                    }
                    self.out.check(name, ok, || format!("{found:?} instead of {want:?}, arm {unit}"));
                }
                self.out.check("arm has both ends", both, || format!("arm {unit}"));
                let (held, now) = (i.held_stack.as_ref().map_or(0, |h| h.count), w.arm(id).map_or(0, |a| a.held.count));
                self.out.check("arm hand", held == now, || format!("{now} instead of {held}, arm {unit}"));
                if let (Some(count), Some((_, size))) = (i.inserter_target_pickup_count, w.arm_numbers(id)) {
                    self.out.check("arm hand size", count == size, || format!("{size} instead of {count}, arm {unit}"));
                }
            }
            Class::Crafter(c) => {
                let Some(v) = w.crafter_view(id) else { return };
                let want = c.recipe.as_ref().map_or(RecipeId::NONE, |r| r.name);
                self.out.check("machine recipe", v.recipe == want, || format!("machine {unit}"));
                if let (Some(speed), Some(r)) = (c.crafting_speed, protos.recipes.get(v.recipe.idx())) {
                    let ours = r.energy * TICKS_PER_SECOND as f64 * CLOCK_ONE as f64 / v.craft_len as f64;
                    let ok = (ours / speed - 1.0).abs() < 1e-3;
                    self.out.check("machine speed", ok, || format!("{ours:.4} instead of {speed:.4}, machine {unit}"));
                }
                if c.is_crafting {
                    let want = c.crafting_progress.unwrap_or(0.0);
                    let ours = v.progress as f64 / 65536.0;
                    self.out.check("craft progress", (ours - want).abs() < 1e-3, || format!("{ours:.4} instead of {want:.4}, machine {unit}"));
                }
                let bonus = c.bonus_progress.unwrap_or(0.0).min(0.9999);
                let ok = (v.bonus_progress as f64 / 1e4 - bonus).abs() < 2e-4;
                self.out.check("bonus progress", ok, || format!("{} instead of {bonus}, machine {unit}", v.bonus_progress));
                self.way_out(unit, id, c.drop_target);
            }
            Class::Drill(d) => {
                self.way_out(unit, id, d.drop_target);
                let Some(v) = w.drill_view(id) else { return };
                // One with no progress starts in the first tick.
                let begun = d.mining_progress.is_some_and(|p| p > 1e-6);
                let mining = begun && d.mining_target.is_some() && body.status.as_deref() != Some("missing_required_fluid");
                let ok = (v.state == tp_sim::DrillState::Mining) == mining;
                let ore = d.mining_target.and_then(|t| match t {
                    Ref::At { proto, .. } => protos.resource(protos.entities.name(proto.idx())),
                    Ref::Unit(_) => None,
                });
                let ore = ore.map(|o| &protos.resources[o.idx()]);
                if !ok && ore.is_some_and(|o| o.needs_fluid || o.products.is_empty()) {
                    self.out.explained("drill waits for fluids".into(), || format!("drill {unit}"));
                    return;
                }
                self.out.check("drill has ore", ok || !mining, || format!("{:?}, drill {unit}", v.state));
            }
            Class::Pole => {
                let copper = body.wires.iter().filter(|w| w.connector == Connector::PoleCopper);
                for n in copper.filter_map(|w| w.network.as_ref()) {
                    let ours = w.networks_of(id).first().map_or(u32::MAX, |n| n.0);
                    let there = *self.nets.entry(*n).or_insert(ours) == ours;
                    let back = *self.back.entry(ours).or_insert(*n) == *n;
                    self.out.check("pole network", there && back, || format!("network {n} is {ours}, pole {unit}"));
                }
            }
            Class::Power(_) => {
                if let (EntityData::Accumulator { .. }, Some(j)) = (&protos.entities[e.proto.idx()].data, body.energy) {
                    let ours = w.accumulator_charge(id).unwrap_or(0) as f64 / 1e6;
                    self.charge.0 += j;
                    self.charge.1 += ours;
                    self.out.check("accumulator charge, to 0.1 %", (ours - j).abs() <= j * 1e-3 + 1.0, || {
                        format!("{ours} J instead of {j} J, {unit}")
                    });
                }
            }
            // --- rail ---
            Class::Rail(_) | Class::RailSignal(_) | Class::TrainStop(_) | Class::RollingStock(_) => self.rail_entity(id, unit, e, body),
            _ => {}
        }
        for inv in body.inventories.iter().filter(|i| i.name.ends_with("_modules")) {
            let Some(slots) = w.slots(id, role::MODULES) else { continue };
            let ok = slots.iter().enumerate().all(|(i, ours)| {
                let want = inv.slots.iter().find(|r| r.lead as usize == i + 1).map_or((ItemId::NONE, 0), |r| (r.item, r.count));
                ours.count == want.1 && (want.1 == 0 || ours.item == want.0)
            });
            let what = if matches!(e.class, Class::Beacon(_)) { "beacon modules" } else { "modules" };
            self.out.check(what, ok, || format!("{slots:?} instead of {} stacks, {unit}", inv.slots.len()));
            if what == "beacon modules" && slots.iter().any(|s| s.count > 0) {
                self.out.beacons += 1;
            }
        }
        for inv in &body.inventories {
            let r = match &*inv.name {
                "chest" | "cargo_wagon" => role::MAIN,
                "crafter_output" => role::OUTPUT,
                "fuel" if matches!(e.class, Class::RollingStock(_)) => role::FUEL, // rail
                "crafter_input" | "lab_input" => role::INPUT,
                _ => continue,
            };
            let Some(slots) = w.slots(id, r) else { continue };
            let sum = |f: &mut dyn Iterator<Item = u32>| f.sum::<u32>();
            let (want, ours) = (sum(&mut inv.slots.iter().map(|s| s.count)), sum(&mut slots.iter().map(|s| s.count)));
            self.out.check("inventory total", want == ours, || format!("{ours} instead of {want}, {} of {unit}", &*inv.name));
        }
    }
}

fn places(v: &[(i32, ItemStack)]) -> Vec<i32> {
    v.iter().map(|i| i.0).collect()
}

impl Visitor for Check<'_> {
    fn record(&mut self, at: &At<'_>, r: &Record<'_>) -> Result<(), String> {
        match r {
            Record::Entity(e) => {
                self.entity(e, at.surface.map_or(0, |s| s.index));
                self.stands(e);
                let held = e.body.iter().flat_map(|b| &b.fluids);
                for f in held.filter(|f| f.segment.is_none() && f.name.is_some()) {
                    self.fluids[f.name.idx()] += (f.amount * 65_536.0) as u64;
                }
            }
            Record::Ore(c) => self.wells(c, at.surface.map_or(0, |s| s.index)),
            Record::FluidSegment(f) if f.name.is_some() => self.fluids[f.name.idx()] += (f.amount * 65_536.0) as u64,
            Record::CircuitNetwork(n) => {
                let side = |c: Connector| matches!(c, Connector::OutputRed | Connector::OutputGreen) as u8;
                let names = self.names;
                self.circuits.push(Given {
                    id: n.id,
                    wire: if n.wire == Some(WireColor::Green) { Wire::Green } else { Wire::Red },
                    ends: n.members.iter().filter_map(|m| Some((m.entity.unit()?, side(m.connector)))).collect(),
                    values: n.signals.iter().map(|s| (signal(names, &s.signal), s.count)).collect(),
                });
            }
            Record::LogisticNetwork(n) => self.logistic_network(n), // robots
            Record::Train(t) => self.train(t), // rail
            // --- space ---
            Record::Platform(p) => self.platform(p),
            Record::Pod(p) => self.pod(p),
            Record::Requests(r) => self.space_requests(r),
            Record::Space(m) => self.space_map(m),
            // --- combat ---
            Record::Surface(s) => self.fights.surface = self.to.surfaces.iter().find(|x| x.0 == s.index).map_or(SurfaceId::NONE, |x| x.1),
            Record::Tiles(t) => {
                self.fights_air(t);
                self.under_floors(t, at.surface.map_or(0, |s| s.index));
            }
            Record::UnitGroup(g) => self.fights.group(g),
            Record::Force(f) => self.fights_force(f),
            _ => {}
        }
        Ok(())
    }
}
