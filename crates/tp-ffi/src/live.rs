//! Keeps the sections of one view of a real world up to date.
//!
//! Belts: the visible lines of a chunk are grouped into [`Strip`]s, stretches
//! of one lane segment, each walked once from front to back. A strip is read
//! again only if its segment is awake or was when it was last read: nothing else
//! can have changed it (`BeltNet::awake_segments`), except an edit, and the
//! chunks around one are read anew. An index from segments
//! to strips makes the cost follow what is awake, not what is in view.
//!
//! Arms and machines: each one in view is asked for its record, which is then
//! compared. They are few, and there are too many ways to change one to trust
//! a list of them.

use crate::backend::ViewParams;
use crate::detail::status;
use crate::encode::*;
use crate::layout::*;
use crate::sections::*;
use tp_base::*;
use std::collections::VecDeque;
use tp_belt::{LineId, SegId};
use tp_logi::RobotView;
use tp_sim::combat_protos::State;
use tp_sim::combat_view::{CreatureSeen, Flight};
use tp_sim::proto::EntityData;
use tp_sim::rail_view::{CarriageView, TrainScan};
use tp_sim::surface::TileRect;
use tp_sim::view::Run;
use tp_sim::*;

const NONE: u32 = u32::MAX;

#[derive(Default)]
struct Chunk {
    /// `arms` and `machines` are right.
    known: bool,
    /// They were listed anew for this frame, so old records may be of others.
    fresh: bool,
    /// `runs` are right; only within the item radius.
    laid: bool,
    arms: Vec<EntityId>,
    machines: Vec<EntityId>,
    signals: Vec<EntityId>,
    /// Lines with their segment and where on it they start, by strip and then
    /// from the segment's end to its start.
    runs: Vec<(Run, u32, i32)>,
    /// The creature records are right, but for the health of those that heal.
    met: bool,
    healing: bool,
    /// The piece and lane of each, in the order they were laid.
    lanes: Vec<(LineId, EntityId, u8)>,
    strips: Vec<Strip>,
}

struct Strip {
    seg: u32,
    /// Its lines in `Chunk::runs`.
    first: u32,
    runs: u32,
    /// Its bytes among the section's items.
    at: u32,
    len: u32,
    /// The segment was awake when it was last read.
    awake: bool,
    moving: bool,
    stale: bool,
    /// Where its last item is, and since when it stands. `None` while it runs,
    /// is empty, or has just been made.
    tail: i32,
    since: Option<u32>,
    /// It has stood long enough to be listed.
    stalled: bool,
    new: bool,
}

/// A strip of a section, in a list of all with the same segment.
#[derive(Clone, Copy)]
struct Link {
    section: u32,
    strip: u32,
    next: u32,
}

#[derive(Default)]
pub struct Live {
    grid: Grid<Chunk>,
    /// First link by segment, and the links.
    heads: Vec<u32>,
    links: Vec<Link>,
    /// Links whose strip was awake when last read.
    awake: Vec<u32>,
    /// Sections with a stale strip.
    stale: Vec<u32>,
    marked: Vec<bool>,
    /// Sections in which a strip came to stand, oldest first, and those whose
    /// list of standing lanes is out of date.
    waiting: VecDeque<(u32, u32)>,
    restless: Vec<u32>,
    net_version: u32,
    /// Where each robot in view was at the last frame, by number, and this one's
    /// list being built.
    robots: Vec<(u32, Pos)>,
    seen: Vec<RobotView>,
    trains: TrainScan,
    cars: Vec<CarriageView>,
    crowd: Vec<CreatureSeen>,
    /// Shots and beams with the section each belongs to; shots with their number.
    flights: Vec<(usize, u32, [u8; SHOT])>,
    beams: Vec<(usize, [u8; BEAM])>,
    /// `World::now` at the last frame.
    framed: u64,
    buf: Vec<u8>,
}

fn rect(c: (i32, i32)) -> TileRect {
    TileRect { x0: c.0 * CHUNK, y0: c.1 * CHUNK, w: CHUNK, h: CHUNK }
}

fn put_item(out: &mut Vec<u8>, i: &view::BeltItem) {
    let p = i.payload;
    put_belt_item(out, i.pos, BELT_ITEM_Y, p.item().0, p.quality().0, p.count(), (i.vx, i.vy));
}

/// The record of an arm, and whether it is moving.
fn arm(w: &World, id: EntityId, out: &mut Vec<u8>) -> bool {
    let (Some(info), Some(pose)) = (w.entities().info(id), w.arm(id)) else { return false };
    put_arm(out, &ArmRecord {
        id: id.0,
        base: info.pos,
        rotation: pose.rotation,
        extension: pose.extension,
        item: pose.held.item.0,
        quality: pose.held.quality.0,
        count: pose.held.count as u8,
        state: pose.state as u8,
    });
    matches!(pose.state, ArmState::ToPickup | ArmState::ToDrop) || w.arm_hunts(id)
}

/// Whether an arm stands as `old`, its last record, says.
fn rests(w: &World, id: EntityId, old: &[u8]) -> bool {
    let Some((state, held, hand)) = w.arm_brief(id) else { return false };
    let [a, b] = held.item.0.to_le_bytes();
    if hand.is_some_and(|(turn, reach)| old[12..14] != turn.to_le_bytes() || old[14..16] != reach.to_le_bytes()) {
        return false;
    }
    matches!(state, ArmState::AtPickup | ArmState::AtDrop) && old[16..21] == [a, b, held.quality.0, held.count as u8, state as u8]
}

/// The record of a machine, and whether it is working.
fn machine(w: &World, id: EntityId, out: &mut Vec<u8>) -> bool {
    let Some(a) = w.anim(id) else { return false };
    // Burners run on the world clock, which is never slow.
    let status = status(a.class, a.state, true, a.power as u64);
    let power = (a.power as u64 * 255 / CLOCK_ONE) as u8;
    put_anim(out, id.0, a.working, (a.progress.min(0xFFFF) >> 8) as u8, status, power);
    a.working
}

fn put_creature(out: &mut Vec<u8>, c: &CreatureSeen) {
    let mut b = [0; CREATURE];
    b[..4].copy_from_slice(&c.body.0.to_le_bytes());
    b[4..6].copy_from_slice(&c.proto.0.to_le_bytes());
    (b[6], b[7]) = (c.life, c.force.0);
    b[8..12].copy_from_slice(&c.pos.x.to_le_bytes());
    b[12..16].copy_from_slice(&c.pos.y.to_le_bytes());
    let short = |v: i32| v.clamp(i16::MIN as i32, i16::MAX as i32) as i16 as u16;
    for (k, x) in [short(c.vel.x), short(c.vel.y), c.facing].into_iter().enumerate() {
        b[16 + k * 2..18 + k * 2].copy_from_slice(&x.to_le_bytes());
    }
    // One that lives never shows as having none left.
    (b[22], b[23]) = (c.state as u8, (c.health * 255).div_ceil(65536).max(1) as u8);
    if c.state == State::Strike {
        b[24..26].copy_from_slice(&(c.strike as u16).to_le_bytes());
        b[26..].copy_from_slice(&(c.pause.clamp(1, u16::MAX as u32) as u16).to_le_bytes());
    }
    out.extend_from_slice(&b);
}

fn ends(b: &mut [u8], from: Pos, to: Pos) {
    for (k, x) in [from.x, from.y, to.x, to.y].into_iter().enumerate() {
        b[k * 4..k * 4 + 4].copy_from_slice(&x.to_le_bytes());
    }
}

fn shot(f: &Flight) -> [u8; SHOT] {
    let mut b = [0; SHOT];
    b[..4].copy_from_slice(&f.id.to_le_bytes());
    ends(&mut b[4..20], f.from, f.to);
    b[20..24].copy_from_slice(&(f.depart as u32).to_le_bytes());
    b[24..28].copy_from_slice(&(f.arrive as u32).to_le_bytes());
    b[28..30].copy_from_slice(&f.shot.0.to_le_bytes());
    b[30] = f.force.0;
    b
}

fn view_rect(p: &ViewParams) -> TileRect {
    let (n, side) = (p.near as i32, p.side() as i32 * CHUNK);
    TileRect { x0: (p.cx - n) * CHUNK, y0: (p.cz - n) * CHUNK, w: side, h: side }
}

fn signal(w: &World, id: EntityId, out: &mut Vec<u8>) {
    // One without track shows as closed.
    let state = w.signal_state(id).map_or(SIGNAL_CLOSED, |s| s as u8);
    out.extend_from_slice(&id.0.to_le_bytes());
    out.extend_from_slice(&[state, 0, 0, 0]);
}

fn put_carriage(out: &mut Vec<u8>, w: &World, c: &CarriageView) {
    let info = w.entities().info(c.entity).expect("a carriage is an entity");
    let train = w.train_view(c.entity).and_then(|t| t.cars.first().copied()).unwrap_or(c.entity);
    let mut b = [0; CARRIAGE];
    for (k, x) in [c.entity.0 as i32, train.0 as i32, c.pos.x, c.pos.y].into_iter().enumerate() {
        b[k * 4..k * 4 + 4].copy_from_slice(&x.to_le_bytes());
    }
    let speed = (c.speed / (1 << 16)).clamp(i16::MIN as i32, i16::MAX as i32) as i16;
    for (k, x) in [c.orientation, speed as u16, info.proto.0].into_iter().enumerate() {
        b[16 + k * 2..18 + k * 2].copy_from_slice(&x.to_le_bytes());
    }
    (b[22], b[23]) = (c.height.min(255) as u8, info.quality.0);
    for (k, x) in [c.bogies[0], c.bogies[1], c.tilt].into_iter().enumerate() {
        b[24 + k * 2..26 + k * 2].copy_from_slice(&x.to_le_bytes());
    }
    b[32..].copy_from_slice(&w.colour(c.entity).unwrap_or(NO_COLOUR).to_le_bytes());
    out.extend_from_slice(&b);
}

fn put_robot(out: &mut Vec<u8>, w: &World, r: &RobotView, v: (i32, i32)) {
    let own = World::robot_item(r);
    let kind = w.protos().items.get(own.item.idx()).and_then(|i| w.protos().entities.get(i.places.idx()));
    let builds = matches!(kind.map(|e| &e.data), Some(EntityData::Robot { r }) if r.construction);
    let carries = r.count > 0 && r.key.is_some();
    let mut b = [0; ROBOT];
    for (k, x) in [r.robot.0 as i32, r.pos.x, r.pos.y, r.to.x, r.to.y].into_iter().enumerate() {
        b[k * 4..k * 4 + 4].copy_from_slice(&x.to_le_bytes());
    }
    let short = |v: i32| v.clamp(i16::MIN as i32, i16::MAX as i32) as i16 as u16;
    let cargo = if carries { r.key.item().0 } else { NO_ITEM };
    for (k, x) in [short(v.0), short(v.1), own.item.0, cargo].into_iter().enumerate() {
        b[20 + k * 2..22 + k * 2].copy_from_slice(&x.to_le_bytes());
    }
    let (q, n) = if carries { (r.key.quality().0, r.count.min(255) as u8) } else { (0, 0) };
    b[28..].copy_from_slice(&[q, n, builds as u8, r.state as u8]);
    out.extend_from_slice(&b);
}

impl Chunk {
    fn learn(&mut self, w: &World, s: SurfaceId, c: (i32, i32)) {
        self.known = true;
        self.arms.clear();
        self.machines.clear();
        self.signals.clear();
        w.visit_entities(s, rect(c), |id, class| {
            let (x, y) = w.corner_of(id);
            if (x.div_euclid(CHUNK), y.div_euclid(CHUNK)) != c {
                return;
            }
            if class == Class::Inserter {
                self.arms.push(id);
            } else if class == Class::RailSignal {
                self.signals.push(id);
            } else if w.anim(id).is_some() {
                self.machines.push(id);
            }
        });
    }

    fn lay(&mut self, w: &World, s: SurfaceId, c: (i32, i32)) {
        self.laid = true;
        self.runs.clear();
        self.lanes.clear();
        w.visit_entities(s, rect(c), |id, class| {
            let (x, y) = w.corner_of(id);
            if matches!(class, Class::Belt | Class::Loader) && (x.div_euclid(CHUNK), y.div_euclid(CHUNK)) == c {
                let mut k = 0u8;
                w.visit_runs(id, |r| {
                    // A splitter's outputs follow its inputs, lane by lane.
                    self.lanes.push((r.line, id, k % 4));
                    self.runs.push((r, NONE, 0));
                    k += 1;
                });
            }
        });
        self.lanes.sort_unstable_by_key(|l| l.0 .0);
        self.group(w, s);
    }

    /// Look the lines up again. False if none is on another segment or place.
    fn locate(&mut self, w: &World, s: SurfaceId) -> bool {
        let net = w.belt_net(s).expect("a surface with belts");
        let mut moved = false;
        for (r, seg, pos) in &mut self.runs {
            let at = net.locate(r.line, 0);
            moved |= (at.seg.0, at.pos) != (*seg, *pos);
            (*seg, *pos) = (at.seg.0, at.pos);
        }
        moved
    }

    fn group(&mut self, w: &World, s: SurfaceId) {
        self.strips.clear();
        if self.runs.is_empty() {
            return;
        }
        self.locate(w, s);
        self.runs.sort_unstable_by_key(|r| (r.1, -r.2));
        for i in 0..self.runs.len() {
            let (r, seg, pos) = &self.runs[i];
            let joined = i > 0 && self.runs[i - 1].1 == *seg && pos + r.len == self.runs[i - 1].2;
            if joined {
                self.strips.last_mut().expect("the line before is in one").runs += 1;
            } else {
                self.strips.push(Strip {
                    seg: *seg, first: i as u32, runs: 1, at: 0, len: 0, awake: false, moving: false, stale: true,
                    tail: 0, since: None, stalled: false, new: true,
                });
            }
        }
    }

    /// The records of all lanes that stand, by piece.
    fn stalls(&self, out: &mut Vec<u8>) {
        let mut found: Vec<(EntityId, u8)> = vec![];
        for t in self.strips.iter().filter(|t| t.stalled) {
            let runs = &self.runs[t.first as usize..][..t.runs as usize];
            for (r, ..) in runs.iter().take_while(|(r, _, pos)| pos + r.len >= t.tail) {
                let k = self.lanes.binary_search_by_key(&r.line.0, |l| l.0 .0).expect("laid together");
                found.push((self.lanes[k].1, 1 << self.lanes[k].2));
            }
        }
        found.sort_unstable();
        for g in found.chunk_by(|a, b| a.0 == b.0) {
            out.extend_from_slice(&g[0].0 .0.to_le_bytes());
            out.extend_from_slice(&[g.iter().fold(0, |m, l| m | l.1), 0, 0, 0]);
        }
    }

    /// Append the items of a strip. True if any of them moved.
    fn read(&self, net: &tp_belt::BeltNet, strip: &Strip, out: &mut Vec<u8>, tail: &mut i32) -> bool {
        let runs = &self.runs[strip.first as usize..][..strip.runs as usize];
        let (front, back) = (&runs[0], &runs[runs.len() - 1]);
        let (mut k, mut moving) = (0, false);
        // An item on a joint belongs to the line before it.
        for it in net.items(SegId(strip.seg), back.2 + (back.2 > 0) as i32, front.2 + front.0.len) {
            while it.pos <= runs[k].2 && runs[k].2 > 0 {
                k += 1;
            }
            moving |= it.velocity != 0;
            *tail = it.pos;
            put_item(out, &runs[k].0.item(it.pos - runs[k].2, it.velocity, it.payload));
        }
        moving
    }
}

impl Live {
    /// Something was built, removed or changed. It can alter the look of what is
    /// up to an underground's reach away.
    pub fn disturb(&mut self, surface: SurfaceId, pos: Pos) {
        let Some(p) = self.grid.aim().copied().filter(|p| p.surface == surface.0) else { return };
        let (cx, cz) = pos.chunk();
        for c in (-1..=1).flat_map(|z| (-1..=1).map(move |x| (cx + x, cz + z))) {
            if let Some(i) = p.index(c) {
                let c = &mut self.grid.sections[i].cache;
                (c.known, c.laid) = (false, false);
            }
        }
    }

    pub fn frame(&mut self, w: &World, p: &ViewParams, back: usize, out: &mut Vec<u8>) -> usize {
        let (s, now) = (SurfaceId(p.surface), stamp(w.now()));
        let mut reindex = self.grid.point(p, now);
        let version = w.belt_net(s).map_or(0, |n| n.version());
        let rebuilt = std::mem::replace(&mut self.net_version, version) != version;
        for (i, sec) in self.grid.sections.iter_mut().enumerate() {
            let c = p.chunk(i);
            sec.cache.fresh = !sec.cache.known;
            if !sec.cache.known {
                sec.cache.learn(w, s, c);
            }
            if !p.shows_items(c) {
                // Strips can outlive `laid`, if the chunk was disturbed just now.
                if !sec.cache.strips.is_empty() || !sec.records[KIND_ITEMS].is_empty() || sec.cache.laid {
                    for kind in [KIND_ITEMS, KIND_STALLS] {
                        self.buf.clear();
                        sec.put(kind, &mut self.buf, false, now);
                    }
                    (sec.cache.laid, sec.cache.runs, sec.cache.strips) = (false, Vec::new(), Vec::new());
                    reindex = true;
                }
            } else if !sec.cache.laid {
                sec.cache.lay(w, s, c);
                reindex = true;
            } else if rebuilt && !sec.cache.runs.is_empty() && sec.cache.locate(w, s) {
                sec.cache.group(w, s);
                reindex = true;
            }
        }
        if reindex {
            self.index();
        }
        self.items(w, s, now);
        for sec in &mut self.grid.sections {
            self.buf.clear();
            let mut moving = false;
            for (k, &id) in sec.cache.arms.iter().enumerate() {
                match sec.records[KIND_ARMS].get(k * ARM..(k + 1) * ARM) {
                    Some(old) if !sec.cache.fresh && rests(w, id, old) => self.buf.extend_from_slice(old),
                    _ => moving |= arm(w, id, &mut self.buf),
                }
            }
            sec.put(KIND_ARMS, &mut self.buf, moving, now);
            self.buf.clear();
            let moving = sec.cache.machines.iter().fold(false, |m, &id| machine(w, id, &mut self.buf) | m);
            sec.put(KIND_ANIMS, &mut self.buf, moving, now);
            self.buf.clear();
            sec.cache.signals.iter().for_each(|&id| signal(w, id, &mut self.buf));
            sec.put(KIND_SIGNALS, &mut self.buf, false, now);
        }
        self.robots(w, p, now);
        self.carriages(w, p, now);
        self.creatures(w, p, now);
        self.shots(w, p, now);
        self.framed = w.now();
        self.grid.write(back, out, w.now())
    }

    fn robots(&mut self, w: &World, p: &ViewParams, now: u32) {
        self.seen.clear();
        w.visit_robots(SurfaceId(p.surface), view_rect(p), |r| self.seen.push(r));
        // By chunk, and within one by number, so that the order says nothing.
        let place = |r: &RobotView| p.index(r.pos.chunk());
        self.seen.retain(|r| place(r).is_some());
        self.seen.sort_unstable_by_key(|r| (place(r), r.robot.0));
        let mut rest = &self.seen[..];
        for (i, sec) in self.grid.sections.iter_mut().enumerate() {
            let here = rest.iter().take_while(|r| place(r) == Some(i)).count();
            if here == 0 && sec.records[KIND_ROBOTS].is_empty() {
                continue;
            }
            self.buf.clear();
            let mut moving = false;
            for r in &rest[..here] {
                let was = self.robots.binary_search_by_key(&r.robot.0, |o| o.0).map_or(r.pos, |k| self.robots[k].1);
                let v = (r.pos.x - was.x, r.pos.y - was.y);
                moving |= v != (0, 0) || r.pos != r.to;
                put_robot(&mut self.buf, w, r, v);
            }
            rest = &rest[here..];
            sec.put(KIND_ROBOTS, &mut self.buf, moving, now);
        }
        self.robots.clear();
        self.robots.extend(self.seen.iter().map(|r| (r.robot.0, r.pos)));
        self.robots.sort_unstable_by_key(|r| r.0);
    }

    fn carriages(&mut self, w: &World, p: &ViewParams, now: u32) {
        let Live { grid, trains, cars, buf, .. } = self;
        cars.clear();
        w.visit_carriages(SurfaceId(p.surface), view_rect(p), trains, |c| cars.push(c));
        let place = |c: &CarriageView| p.index(c.pos.chunk());
        cars.sort_unstable_by_key(|c| (place(c), c.entity));
        let mut rest = &cars[..];
        for (i, sec) in grid.sections.iter_mut().enumerate() {
            let here = rest.iter().take_while(|c| place(c) == Some(i)).count();
            if here == 0 && sec.records[KIND_CARRIAGES].is_empty() {
                continue;
            }
            buf.clear();
            rest[..here].iter().for_each(|c| put_carriage(buf, w, c));
            let moving = rest[..here].iter().any(|c| c.speed != 0);
            rest = &rest[here..];
            sec.put(KIND_CARRIAGES, buf, moving, now);
        }
    }

    /// What `World::watch_creatures` is to be asked before the next tick.
    pub fn eye(&self) -> Option<(SurfaceId, TileRect)> {
        self.grid.aim().map(|p| (SurfaceId(p.surface), view_rect(p)))
    }

    /// Reads again only chunks in which some creature looks different, so those at
    /// rest cost nothing. Every HEAL_TICKS also those with one that heals.
    fn creatures(&mut self, w: &World, p: &ViewParams, now: u32) {
        let Live { grid, crowd, buf, .. } = self;
        let s = SurfaceId(p.surface);
        // A second frame of the same tick has missed nothing.
        if self.framed != w.now() && self.framed + 1 != w.now() {
            grid.sections.iter_mut().for_each(|c| c.cache.met = false);
        }
        for (_, c) in w.creature_changes().iter().filter(|c| c.0 == s) {
            if let Some(i) = p.index(*c) {
                grid.sections[i].cache.met = false;
            }
        }
        let heals = w.now().is_multiple_of(HEAL_TICKS as u64);
        for (i, sec) in grid.sections.iter_mut().enumerate() {
            if sec.cache.met && !(heals && sec.cache.healing) {
                continue;
            }
            crowd.clear();
            w.visit_creatures(s, rect(p.chunk(i)), |c| crowd.push(c));
            crowd.sort_unstable_by_key(|c| c.body.0);
            buf.clear();
            crowd.iter().for_each(|c| put_creature(buf, c));
            (sec.cache.met, sec.cache.healing) = (true, crowd.iter().any(|c| c.health < 65536));
            let moving = crowd.iter().any(|c| c.vel != Pos::default());
            sec.put(KIND_CREATURES, buf, moving, now);
        }
    }

    fn shots(&mut self, w: &World, p: &ViewParams, now: u32) {
        let Live { grid, flights, beams, buf, .. } = self;
        let (s, view) = (SurfaceId(p.surface), view_rect(p));
        let place = |from: Pos, to: Pos| p.index(from.chunk()).or_else(|| p.index(to.chunk()));
        flights.clear();
        if w.shot_count() > 0 {
            w.visit_shots(s, view, |f| flights.extend(place(f.from, f.to).map(|i| (i, f.id, shot(&f)))));
            flights.sort_unstable_by_key(|f| (f.0, f.1));
        }
        beams.clear();
        let seen = self.framed == w.now();
        w.visit_beams(s, view, |b| {
            if seen {
                return; // a second frame of the same tick
            }
            let Some(i) = place(b.from, b.to) else { return };
            let mut r = [0; BEAM];
            ends(&mut r[..16], b.from, b.to);
            r[16..20].copy_from_slice(&now.to_le_bytes());
            r[20..22].copy_from_slice(&b.shot.0.to_le_bytes());
            beams.push((i, r));
        });
        beams.sort_by_key(|b| b.0);
        let (mut flown, mut lit) = (&flights[..], &beams[..]);
        for (i, sec) in grid.sections.iter_mut().enumerate() {
            let here = flown.iter().take_while(|f| f.0 == i).count();
            if here > 0 || !sec.records[KIND_SHOTS].is_empty() {
                buf.clear();
                flown[..here].iter().for_each(|f| buf.extend_from_slice(&f.2));
                flown = &flown[here..];
                sec.put(KIND_SHOTS, buf, here > 0, now);
            }
            let here = lit.iter().take_while(|b| b.0 == i).count();
            if here > 0 || !sec.records[KIND_BEAMS].is_empty() {
                let old = &sec.records[KIND_BEAMS];
                let fired = |r: &[u8]| u32::from_le_bytes(r[16..20].try_into().expect("four bytes"));
                let gone = old.chunks(BEAM).take_while(|r| now.wrapping_sub(fired(r)) >= BEAM_TICKS).count();
                buf.clear();
                buf.extend_from_slice(&old[gone * BEAM..]);
                lit[..here].iter().for_each(|b| buf.extend_from_slice(&b.1));
                lit = &lit[here..];
                let some = !buf.is_empty();
                sec.put(KIND_BEAMS, buf, some, now);
            }
        }
    }

    /// Links from segments to strips, after strips came or went.
    fn index(&mut self) {
        self.heads.fill(NONE);
        self.links.clear();
        self.awake.clear();
        self.stale.clear();
        self.waiting.clear();
        self.marked.clear();
        self.marked.resize(self.grid.sections.len(), false);
        for (i, sec) in self.grid.sections.iter().enumerate() {
            for (k, t) in sec.cache.strips.iter().enumerate() {
                if self.heads.len() <= t.seg as usize {
                    self.heads.resize(t.seg as usize + 1, NONE);
                }
                let n = self.links.len() as u32;
                let next = std::mem::replace(&mut self.heads[t.seg as usize], n);
                self.links.push(Link { section: i as u32, strip: k as u32, next });
                if t.awake {
                    self.awake.push(n);
                }
                if t.stale && !self.marked[i] {
                    self.marked[i] = true;
                    self.stale.push(i as u32);
                }
            }
            let since = sec.cache.strips.iter().filter(|t| !t.stalled).filter_map(|t| t.since);
            self.waiting.extend(since.map(|t| (t, i as u32)));
            // The last belt of a chunk can go.
            if sec.cache.strips.is_empty() && !sec.records[KIND_ITEMS].is_empty() {
                self.marked[i] = true;
                self.stale.push(i as u32);
            }
        }
        self.waiting.make_contiguous().sort_unstable();
    }

    fn items(&mut self, w: &World, s: SurfaceId, now: u32) {
        let Some(net) = w.belt_net(s) else { return };
        let Live { grid, heads, links, awake, stale, marked, buf, waiting, restless: restless_ones, .. } = self;
        let mut mark = |n: u32, is_awake: bool, sections: &mut [Section<Chunk>]| {
            let l = links[n as usize];
            let t = &mut sections[l.section as usize].cache.strips[l.strip as usize];
            (t.stale, t.awake) = (true, is_awake);
            if !std::mem::replace(&mut marked[l.section as usize], true) {
                stale.push(l.section);
            }
            l.next
        };
        for n in awake.drain(..) {
            mark(n, false, &mut grid.sections);
        }
        for seg in net.awake_segments() {
            let mut n = heads.get(seg.0 as usize).copied().unwrap_or(NONE);
            while n != NONE {
                awake.push(n);
                n = mark(n, true, &mut grid.sections);
            }
        }
        for i in stale.drain(..) {
            marked[i as usize] = false;
            let sec = &mut grid.sections[i as usize];
            buf.clear();
            let mut strips = std::mem::take(&mut sec.cache.strips);
            let mut restless = strips.is_empty();
            for t in &mut strips {
                let at = buf.len() as u32;
                if std::mem::take(&mut t.stale) {
                    let mut tail = 0;
                    t.moving = sec.cache.read(net, t, buf, &mut tail);
                    t.tail = tail;
                    let stands = !t.awake && !t.moving && buf.len() as u32 > at;
                    let listed = std::mem::take(&mut t.stalled);
                    if !stands {
                        t.since = None;
                        restless |= listed;
                    } else if std::mem::take(&mut t.new) {
                        // How long it has stood nobody knows; show it now.
                        (t.since, t.stalled, restless) = (Some(now), true, true);
                    } else if listed {
                        (t.stalled, restless) = (true, true);
                    } else if t.since.is_none() {
                        t.since = Some(now);
                        waiting.push_back((now, i));
                    }
                    t.new = false;
                } else {
                    buf.extend_from_slice(&sec.records[KIND_ITEMS][t.at as usize..][..t.len as usize]);
                }
                (t.at, t.len) = (at, buf.len() as u32 - at);
            }
            let moving = strips.iter().any(|t| t.moving);
            sec.cache.strips = strips;
            sec.put(KIND_ITEMS, buf, moving, now);
            if restless && !std::mem::replace(&mut marked[i as usize], true) {
                restless_ones.push(i);
            }
        }
        // Those that began to stand STALL_TICKS ago and still do.
        while waiting.front().is_some_and(|f| now.wrapping_sub(f.0) >= STALL_TICKS) {
            let (since, i) = waiting.pop_front().expect("just seen");
            let Some(sec) = grid.sections.get_mut(i as usize) else { continue };
            let mut any = false;
            for t in sec.cache.strips.iter_mut().filter(|t| t.since == Some(since) && !t.stalled) {
                (t.stalled, any) = (true, true);
            }
            if any && !std::mem::replace(&mut marked[i as usize], true) {
                restless_ones.push(i);
            }
        }
        for i in restless_ones.drain(..) {
            marked[i as usize] = false;
            let sec = &mut grid.sections[i as usize];
            buf.clear();
            sec.cache.stalls(buf);
            sec.put(KIND_STALLS, buf, false, now);
        }
    }
}

/// The sections of `p` read from the world outright, for tests: per section the
/// items (sorted, as strips order them differently), arms and machines.
#[cfg(test)]
pub fn flat(w: &World, p: &ViewParams) -> Vec<[Vec<u8>; KINDS]> {
    let s = SurfaceId(p.surface);
    let one = |i: usize| {
        let c = p.chunk(i);
        let mut r: [Vec<u8>; KINDS] = Default::default();
        let here = |id| {
            let (x, y) = w.corner_of(id);
            (x.div_euclid(CHUNK), y.div_euclid(CHUNK)) == c
        };
        let mut items: Vec<Vec<u8>> = vec![];
        w.visit_entities(s, rect(c), |id, _| {
            if !here(id) {
                return;
            }
            arm(w, id, &mut r[KIND_ARMS]);
            if w.entities().locate(id).is_some_and(|l| l.0 == Class::RailSignal) {
                signal(w, id, &mut r[KIND_SIGNALS]);
            }
            machine(w, id, &mut r[KIND_ANIMS]);
            let size = w.protos().entities[w.entities().info(id).unwrap().proto.idx()].size(w.entities().info(id).unwrap().dir);
            let own = TileRect::footprint(w.entities().info(id).unwrap().pos, size);
            if p.shows_items(c) {
                w.visit_belt_items(s, own, |i| {
                    let mut b = vec![];
                    put_item(&mut b, &i);
                    items.push(b);
                });
            }
        });
        items.sort();
        r[KIND_ITEMS] = items.concat();
        let mut crowd = vec![];
        w.visit_creatures(s, rect(c), |c| crowd.push(c));
        crowd.sort_by_key(|c| c.body.0);
        crowd.iter().for_each(|c| put_creature(&mut r[KIND_CREATURES], c));
        let mut air = vec![];
        w.visit_shots(s, view_rect(p), |f| {
            if p.index(f.from.chunk()).or(p.index(f.to.chunk())) == Some(i) {
                air.push((f.id, shot(&f)));
            }
        });
        air.sort();
        r[KIND_SHOTS] = air.iter().flat_map(|a| a.1).collect();
        r
    };
    (0..p.side() * p.side()).map(one).collect()
}
