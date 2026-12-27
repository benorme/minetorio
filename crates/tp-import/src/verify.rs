//! Compares a freshly built world with the bundle it came from, before its
//! first tick.

// --- robots ---
mod robots;
// --- rail ---
mod rail;

use crate::bundle::*;
use crate::load::Imported;
use crate::model::*;
use crate::report::Findings;
use std::collections::BTreeMap;
use std::fmt;
use tp_base::*;
use tp_belt::{BeltNet, LineId};
use tp_sim::action::role;
use tp_sim::job::CLOCK_ONE;
use tp_sim::proto::EntityData;

/// Agreements and disagreements by subject.
#[derive(Default, Debug)]
pub struct Verified {
    pub same: BTreeMap<&'static str, u64>,
    pub different: Findings,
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
    to: &'a Imported,
    out: Verified,
    runs: Vec<Run>,
    nets: BTreeMap<u64, u32>,
    back: BTreeMap<u32, u64>,
    /// All accumulators together, joules: theirs and ours.
    charge: (f64, f64),
    // --- robots ---
    robots: robots::Seen,
}

pub fn verify(bundle: &Bundle, to: &Imported) -> Result<Verified, ImportError> {
    let mut c = Check { to, out: Verified::default(), runs: vec![], nets: BTreeMap::new(), back: BTreeMap::new(), charge: (0.0, 0.0), robots: Default::default() };
    bundle.read(OnBadLine::Stop, &mut c)?;
    c.links();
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

    fn entity(&mut self, e: &Entity<'_>) {
        let (Some(unit), Some(body)) = (e.id, &e.body) else { return };
        if self.robots_entity(unit, e, body) {
            return;
        }
        let Some(id) = self.to.entity(unit) else {
            self.out.check("entity placed", false, || unit.to_string());
            return;
        };
        self.out.check("entity placed", true, String::new);
        let w = &self.to.world;
        let protos = w.protos();
        match &e.class {
            Class::Belt(b) => self.belt(unit, b),
            Class::Inserter(i) => {
                let Some(at) = w.arm_targets(id) else { return };
                let mut both = true;
                for (name, found, want) in [("arm source", at[0], i.pickup_target), ("arm target", at[1], i.drop_target)] {
                    let want_id = want.and_then(|r| r.unit()).and_then(|u| self.to.entity(u));
                    both &= found.is_some();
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
            }
            Class::Drill(d) => {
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
    fn record(&mut self, _: &At<'_>, r: &Record<'_>) -> Result<(), String> {
        match r {
            Record::Entity(e) => self.entity(e),
            Record::LogisticNetwork(n) => self.logistic_network(n), // robots
            Record::Train(t) => self.train(t), // rail
            _ => {}
        }
        Ok(())
    }
}
