//! Belts on signal wires: what lies on them, and stopping them.
//!
//! The belt network says which readers' belts gained or lost an item, so a
//! belt that stands still, or on which things only move along, costs nothing.
//! It reports in its tick; what an arm does to a belt after that is therefore
//! seen one tick later.

use crate::belts::stack_of;
use crate::control::{read, set};
use crate::proto::EntityData;
use crate::snap::Snap;
use crate::surface::TileRect;
use crate::world::World;
use tp_base::*;
use tp_belt::{LineId, Payload, WatchId, MAX_SPEED};
use tp_circuit::Entry;

ids!(WatchId);

state_struct! {
    /// The lines a belt piece reports on, and its subscription to them.
    #[derive(Clone, Debug)]
    pub(crate) struct BeltRead {
        watch: WatchId,
        lines: Vec<LineId>,
    }
}
impl BeltRead {
    /// Not watching yet: `World::watch_belts` sees to that.
    pub const NEW: BeltRead = BeltRead { watch: WatchId::NONE, lines: Vec::new() };
}

/// Cells of one kind on the same grids. They share their charge.
#[derive(Debug)]
pub(crate) struct CellGroup {
    pub cells: Vec<EntityId>,
    /// The charge may move in here without changing its percentage.
    pub window: std::ops::Range<u64>,
}

/// What follows from the rest of the state, and scratch. Not saved.
#[derive(Debug, Default)]
pub(crate) struct Derived {
    /// Network version, by surface, that the watches are right for.
    seen: Vec<u32>,
    /// This tick's arrivals by reader, sorted.
    arrivals: Vec<(u32, Payload)>,
    /// By surface: items parked between two lines, and the tick after the one
    /// they were looked up in.
    parked: Vec<(Tick, Vec<(LineId, Payload)>)>,
    /// `None` when cells or grids have changed.
    pub groups: Option<Vec<CellGroup>>,
}
impl Snap for Derived {
    fn put(&self, _: &mut Writer) {}
    fn get(_: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(Derived::default())
    }
    fn feed(&self, _: &mut Hasher64) {}
}

/// Counts per kind of item. Belts hold few kinds, so a search is quickest.
fn add(counts: &mut Vec<((ItemId, QualityId), i32)>, p: Payload) {
    let st = stack_of(p);
    let key = (st.item, st.quality);
    match counts.iter_mut().find(|c| c.0 == key) {
        Some(c) => c.1 += st.count as i32,
        None => counts.push((key, st.count as i32)),
    }
}

impl World {
    // --- reading ----------------------------------------------------------------

    /// Mark the readers whose belts changed this tick.
    pub(crate) fn read_belts(&mut self) {
        let World { circ, belts, .. } = self;
        if circ.belts.is_empty() {
            return;
        }
        circ.derived.arrivals.clear();
        for b in belts.iter() {
            b.net.changed().iter().for_each(|t| circ.touch(EntityId(*t)));
            circ.derived.arrivals.extend_from_slice(b.net.arrived());
        }
        circ.derived.arrivals.sort_unstable_by_key(|a| (a.0, a.1 .0));
    }

    /// What a belt reader puts on its wires.
    pub(crate) fn belt_sample(&mut self, id: EntityId, reads: u32, out: &mut Vec<Entry>) {
        let mut counts = std::mem::take(&mut self.counts);
        counts.clear();
        if reads & read::PULSE != 0 {
            let all = &self.circ.derived.arrivals;
            let from = all.partition_point(|a| a.0 < id.0);
            all[from..].iter().take_while(|a| a.0 == id.0).for_each(|a| add(&mut counts, a.1));
        } else if let Some(r) = self.circ.belts.get(&id) {
            let s = self.ents.info(id).expect("listed while alive").surface.idx();
            let net = &self.belts[s].net;
            let mut lines = r.lines.iter().map(|&l| (net.locate(l, 0), net.line_desc(l).len as i32)).peekable();
            while let Some((at, len)) = lines.next() {
                let mut end = at.pos + len;
                // One walk along a segment instead of one per piece.
                while let Some((_, more)) = lines.next_if(|n| n.0.seg == at.seg && n.0.pos == end) {
                    end += more;
                }
                // An item on a joint belongs to the line before it.
                net.items(at.seg, at.pos + (at.pos > 0) as i32, end).for_each(|it| add(&mut counts, it.payload));
            }
            // An item between two lines has not left the first.
            let parked = &mut self.circ.derived.parked;
            if parked.len() <= s {
                parked.resize_with(s + 1, Default::default);
            }
            let (when, list) = &mut parked[s];
            if *when != self.now + 1 {
                *when = self.now + 1;
                list.clear();
                list.extend(net.held_items());
            }
            list.iter().filter(|p| r.lines.contains(&p.0)).for_each(|p| add(&mut counts, p.1));
        }
        out.extend(counts.iter().map(|c| (self.protos.signals.item(c.0 .0, c.0 .1), c.1)));
        if reads & read::PULSE != 0 && !counts.is_empty() {
            self.circ.touch(id); // to end the pulse
        }
        self.counts = counts;
    }

    // --- watching ------------------------------------------------------------------

    /// A belt starts or stops being read. Stage 1 only, like any belt edit.
    pub(crate) fn belt_reads(&mut self, id: EntityId, on: bool) {
        let s = self.ents.info(id).expect("a live belt").surface;
        if let Some(r) = self.circ.belts.remove(&id) {
            self.belts[s.idx()].net.unwatch(r.watch);
        } else if !on {
            return;
        }
        if on {
            self.circ.belts.insert(id, BeltRead::NEW);
        }
        self.circ.derived.seen.clear();
        // An edit of nothing in particular has the belts committed.
        self.touched(s, TileRect { x0: 0, y0: 0, w: 0, h: 0 });
    }

    /// After belts were committed: have each reader watch the lines it covers
    /// now. Looks at nothing unless belts were edited or readers changed.
    pub(crate) fn watch_belts(&mut self) {
        let stale = |w: &World| {
            let seen = &w.circ.derived.seen;
            (0..w.belts.len()).any(|s| seen.get(s) != Some(&w.belts[s].net.version()))
        };
        if self.circ.belts.is_empty() || !stale(self) {
            return;
        }
        let seen = std::mem::take(&mut self.circ.derived.seen);
        let mut list = std::mem::take(&mut self.circ.belts);
        let mut edited = false;
        for (&id, r) in &mut list {
            let s = self.ents.info(id).expect("listed while alive").surface.idx();
            if seen.get(s) == Some(&self.belts[s].net.version()) {
                continue;
            }
            let whole = self.circ.row(id).expect("listed while attached").control.reads & read::WHOLE_BELT != 0;
            let mut lines = self.belt_lines(id, whole);
            let net = &mut self.belts[s].net;
            // Shorter ones are stubs that no item rests on.
            lines.retain(|l| net.line_desc(*l).len >= MAX_SPEED as u16);
            if lines == r.lines && net.watch_token(r.watch) == Some(id.0) {
                continue;
            }
            net.unwatch(r.watch);
            r.watch = net.watch(&lines, id.0).expect("lines of a live belt");
            r.lines = lines;
            edited = true;
            self.circ.touch(id);
        }
        self.circ.belts = list;
        if edited {
            self.commit_belts();
        }
        self.circ.derived.seen = self.belts.iter().map(|b| b.net.version()).collect();
    }

    /// Lines of one piece, or of the whole runs its lanes are part of.
    fn belt_lines(&self, id: EntityId, whole: bool) -> Vec<LineId> {
        let Some(info) = self.ents.info(id) else { return vec![] };
        let b = &self.belts[info.surface.idx()];
        let own = b.tiles.lines(id).copied().unwrap_or([LineId::NONE; 8]);
        let mut lines = vec![];
        if whole {
            own.iter().take(2).filter(|l| l.is_some()).for_each(|l| b.net.run_of(*l, &mut lines));
        } else {
            lines.extend(own.iter().take(4).filter(|l| l.is_some()));
        }
        lines
    }

    // --- stopping -------------------------------------------------------------------

    /// Let a belt run or hold it where it stands.
    pub(crate) fn belt_run(&mut self, id: EntityId, on: bool) {
        let info = self.ents.info(id).expect("a live belt");
        if !matches!(self.protos.entities[info.proto.idx()].data, EntityData::Belt { kind: 0, .. }) {
            return;
        }
        let list = &mut self.circ.stopped;
        match (list.binary_search(&id), on) {
            (Err(at), false) => list.insert(at, id),
            (Ok(at), true) => {
                list.remove(at);
            }
            _ => return,
        }
        self.hold_belt(id, !on);
    }
    fn hold_belt(&mut self, id: EntityId, hold: bool) {
        let b = &mut self.belts[self.ents.info(id).expect("a live belt").surface.idx()];
        let lines = b.tiles.lines(id).copied().unwrap_or([LineId::NONE; 8]);
        for l in lines.into_iter().filter(|l| l.is_some()) {
            b.net.set_hold(l, hold).expect("a belt's own line");
        }
    }

    /// Before belt edits are committed: a piece that was rebuilt has new lines.
    pub(crate) fn hold_stopped_belts(&mut self) {
        for i in 0..self.circ.stopped.len() {
            self.hold_belt(self.circ.stopped[i], true);
        }
    }

    // --- splitters ----------------------------------------------------------------

    /// Set a splitter's priorities from its conditions, or back to its own
    /// settings where no condition decides.
    pub(crate) fn splitter_sides(&mut self, id: EntityId) {
        let (Some(info), Some(a)) = (self.ents.info(id), self.circ.row(id)) else { return };
        let b = &mut self.belts[info.surface.idx()];
        let Some(s) = b.tiles.splitter(id) else { return };
        let ((own_in, own_out), item) = self.circ.splitters.get(&id).copied().unwrap_or(((2, 2), ItemId::NONE));
        let side = |bit: u8, first: usize, own: u8| {
            if !a.wired || a.control.sets & bit == 0 {
                return Some(own).filter(|s| *s < 2);
            }
            // Left wins if both hold.
            (0..2).find(|&k| a.holds(&self.circ.net, first + k)).map(|k| k as u8)
        };
        let cfg = tp_belt::SplitterConfig {
            in_prio: side(set::IN_SIDE, 0, own_in),
            out_prio: side(set::OUT_SIDE, 2, own_out),
            filter: item.is_some().then_some((item.0 as u32, tp_belt::Payload::ITEM_MASK)),
        };
        b.net.configure_splitter(s, cfg);
    }

    /// Whether a condition holds this belt.
    pub fn belt_stopped(&self, id: EntityId) -> bool {
        self.circ.stopped.binary_search(&id).is_ok()
    }
    /// The pieces a belt reads when it reads its whole run, along the belt.
    pub fn belt_read_run(&self, id: EntityId) -> Vec<EntityId> {
        let mut run = vec![];
        if let Some(info) = self.ents.info(id) {
            for l in self.belt_lines(id, true) {
                let e = self.belts[info.surface.idx()].net.line_desc(l).owner;
                if !run.contains(&e) {
                    run.push(e);
                }
            }
        }
        run
    }
}
