//! Belts on signal wires: what lies on them, and stopping them.
//!
//! A belt that is read is the one thing here looked at every tick, because its
//! contents change through nothing but motion. The cost is the items on the
//! belts that are read; the network hears only of differences.

use crate::belts::stack_of;
use crate::circuits::Circ;
use crate::control::{read, set};
use crate::entity::Class;
use crate::proto::EntityData;
use crate::snap::Snap;
use crate::world::World;
use tp_base::*;
use tp_belt::{BeltNet, LineId, SegId};

/// A belt piece that reports what is on it.
#[derive(Clone, Debug)]
pub(crate) struct BeltRead {
    pub id: EntityId,
    // Derived: the stretches of lane to look at, and the network version they
    // are valid for.
    spans: Vec<(SegId, i32, i32)>,
    version: Option<u32>,
}
impl BeltRead {
    pub fn new(id: EntityId) -> Self {
        BeltRead { id, spans: vec![], version: None }
    }
}
impl Snap for BeltRead {
    fn put(&self, w: &mut Writer) {
        self.id.put(w)
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(BeltRead::new(Snap::get(r)?))
    }
    fn feed(&self, h: &mut Hasher64) {
        self.id.feed(h)
    }
}

/// Counts per kind of item. Belts hold few kinds, so a search is quickest.
type Counts = Vec<((ItemId, QualityId), i32)>;

fn count(net: &BeltNet, spans: &[(SegId, i32, i32)], arrivals: bool, out: &mut Counts) {
    for &(seg, start, end) in spans {
        // An item on a joint belongs to the line before it.
        for it in net.items(seg, start + (start > 0) as i32, end) {
            if arrivals && it.pos - it.velocity > start {
                continue;
            }
            let st = stack_of(it.payload);
            let key = (st.item, st.quality);
            match out.iter_mut().find(|c| c.0 == key) {
                Some(c) => c.1 += st.count as i32,
                None => out.push((key, st.count as i32)),
            }
        }
    }
}

impl World {
    pub(crate) fn read_belts(&mut self) {
        if self.circ.belts.is_empty() {
            return;
        }
        let mut list = std::mem::take(&mut self.circ.belts);
        let mut out = std::mem::take(&mut self.entries);
        let mut counts = std::mem::take(&mut self.counts);
        for b in &mut list {
            let a = self.circ.row(b.id).expect("listed while attached");
            let (reads, emitter) = (a.control.reads, a.emitter);
            let s = self.ents.info(b.id).expect("listed while alive").surface.idx();
            let version = Some(self.belts[s].net.version());
            if b.version != version {
                b.version = version;
                self.belt_spans(b, reads & read::WHOLE_BELT != 0);
            }
            counts.clear();
            count(&self.belts[s].net, &b.spans, reads & read::PULSE != 0, &mut counts);
            out.clear();
            out.extend(counts.iter().map(|c| (self.protos.signals.item(c.0 .0, c.0 .1), c.1)));
            self.circ.net.set_output(emitter, &out);
        }
        self.times.sampled += list.len() as u64;
        (self.entries, self.counts, self.circ.belts) = (out, counts, list);
    }

    fn belt_spans(&self, b: &mut BeltRead, whole: bool) {
        let s = self.ents.info(b.id).expect("listed while alive").surface;
        let net = &self.belts[s.idx()].net;
        let pieces = if whole { self.belt_run_of(s, b.id) } else { vec![b.id] };
        b.spans.clear();
        for id in pieces {
            let Some(lines) = self.belts[s.idx()].tiles.lines(id) else { continue };
            for &l in lines.iter().take(4).filter(|l| l.is_some()) {
                let (at, len) = (net.locate(l, 0), net.line_desc(l).len as i32);
                b.spans.push((at.seg, at.pos, at.pos + len));
            }
        }
        b.spans.sort_unstable();
        // One walk along a segment instead of one per piece.
        b.spans.dedup_by(|next, prev| {
            let joined = next.0 == prev.0 && next.1 == prev.2;
            if joined {
                prev.2 = next.2;
            }
            joined
        });
    }

    /// The pieces joined end to end with this one, up to the next splitter or
    /// side entry in either direction.
    fn belt_run_of(&self, s: SurfaceId, id: EntityId) -> Vec<EntityId> {
        let (net, tiles) = (&self.belts[s.idx()].net, &self.belts[s.idx()].tiles);
        let plain = |e: EntityId| tiles.splitter(e).is_none();
        // First and last line of a piece's left lane.
        let ends = |e: EntityId| {
            let l = tiles.lines(e)?;
            Some((l[0], if l[2].is_some() { l[2] } else { l[0] }))
        };
        let mut run = vec![id];
        if !plain(id) {
            return run;
        }
        let next = |e: EntityId| {
            let (to, at) = net.line_target(ends(e)?.1)?;
            let owner = net.line_desc(to).owner;
            (at == 0 && plain(owner)).then_some(owner)
        };
        let mut e = id;
        while let Some(n) = next(e).filter(|n| *n != id) {
            run.push(n);
            e = n;
            if run.len() > tiles_limit(net) {
                break;
            }
        }
        if next(e) == Some(id) {
            return run; // a ring
        }
        let mut e = id;
        while let Some(p) = self.belt_before(s, e, |p| next(p) == Some(e)).filter(|p| *p != id) {
            run.push(p);
            e = p;
            if run.len() > tiles_limit(net) {
                break;
            }
        }
        run
    }

    /// The piece that `leads` here: next to it, or the other end of a tunnel.
    fn belt_before(&self, s: SurfaceId, id: EntityId, leads: impl Fn(EntityId) -> bool) -> Option<EntityId> {
        let info = self.ents.info(id)?;
        let (x, y) = info.pos.tile();
        let at = |d: Dir, n: i32| {
            let (dx, dy) = d.step();
            self.surfaces[s.idx()].at(x + dx * n, y + dy * n)
        };
        let ok = |e: &EntityId| e.is_some() && self.belts[s.idx()].tiles.lines(*e).is_some() && leads(*e);
        let reach = match self.protos.entities[info.proto.idx()].data {
            EntityData::Belt { kind: 1, max_distance, .. } => max_distance as i32,
            _ => 1,
        };
        let back = info.dir.opposite();
        let sides = [info.dir.rotated(12), info.dir.rotated(4)];
        (1..=reach).map(|n| at(back, n)).chain(sides.map(|d| at(d, 1))).find(|e| ok(e))
    }

    // --- stopping ---------------------------------------------------------------

    /// Stage 1: let a belt run or stop it. A stopped piece hands nothing on, so
    /// what is on it closes up to its end and stands.
    pub(crate) fn belt_run(&mut self, id: EntityId, on: bool) {
        let info = *self.ents.info(id).expect("a live belt");
        if !matches!(self.protos.entities[info.proto.idx()].data, EntityData::Belt { kind: 0, .. }) {
            return;
        }
        let list = &mut self.circ.stopped;
        match (list.binary_search(&id), on) {
            (Err(at), false) => list.insert(at, id),
            (Ok(at), true) => {
                list.remove(at);
                // Putting it back finds its links as the layout is now.
                self.rebuild_piece(id, |_| {});
            }
            _ => return,
        }
        self.touched(info.surface, self.rect(&info));
    }

    /// Before belt edits are committed: they may have joined up stopped pieces.
    pub(crate) fn hold_stopped_belts(&mut self) {
        let World { circ: Circ { stopped, .. }, belts, ents, .. } = self;
        for id in stopped.iter() {
            let b = &mut belts[ents.info(*id).expect("a live belt").surface.idx()];
            let lines = b.tiles.lines(*id).copied().unwrap_or([LineId::NONE; 8]);
            for l in lines.into_iter().take(2).filter(|l| l.is_some()) {
                if b.net.line_target(l).is_some() {
                    b.net.link(l, None).expect("a belt's own line");
                }
            }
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

    /// For the redraw of a stopped belt: whether it stands still.
    pub fn belt_stopped(&self, id: EntityId) -> bool {
        self.circ.stopped.binary_search(&id).is_ok()
    }
    /// Pieces a belt reads, itself first.
    pub fn belt_read_run(&self, id: EntityId) -> Vec<EntityId> {
        match self.ents.locate(id) {
            Some((Class::Belt, _)) => self.belt_run_of(self.ents.info(id).expect("located").surface, id),
            _ => vec![],
        }
    }
}

/// More pieces than exist: a guard against rings that do not lead back.
fn tiles_limit(net: &BeltNet) -> usize {
    net.segments().count() * (tp_belt::SEG_CAP as usize / 64) + 8
}
