//! Derives lines and links from belt pieces on a tile grid.
//!
//! Line indices per piece: belt and underground exit 0 left, 1 right; an
//! underground entrance adds 2 left, 3 right for the hidden part (see
//! [`TileBuilder::stub`] for one without an exit). A splitter
//! has inputs 0..4 and outputs 4..8, each left half left/right lane, then right
//! half. Left and right are seen facing along the piece's direction.

use crate::geom::*;
use crate::{BeltNet, LineDesc, LineId, SplitterConfig, SplitterId};
use std::collections::HashMap;
use std::hash::{BuildHasherDefault, Hasher};
use tp_base::{Dir, EntityId, Hasher64, Reader, SnapError, Snapshot, StateHash, SurfaceId, Writer};

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum PieceKind {
    Belt,
    /// `tier` and direction must match for two ends to pair, at most `reach`
    /// tiles apart (1 = adjacent).
    UndergroundIn { tier: u8, reach: u8 },
    UndergroundOut { tier: u8, reach: u8 },
    Splitter,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct Piece {
    pub entity: EntityId,
    pub surface: SurfaceId,
    /// For a splitter the tile with the lower x and y; the other one is next to
    /// it in +x (facing north or south) or +y (facing east or west).
    pub tile: (i32, i32),
    /// Cardinal.
    pub dir: Dir,
    pub speed: u8,
    pub kind: PieceKind,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum BeltShape {
    Straight,
    /// Fed from its left side only: a curve whose inner lane is the left one.
    FromLeft,
    FromRight,
}

#[derive(Clone, Debug)]
struct Node {
    piece: Piece,
    lines: [LineId; 8],
    /// Hidden part of an entrance without an exit, see `TileBuilder::stub`.
    stub: [LineId; 2],
    shape: BeltShape,
    splitter: SplitterId,
    live: bool,
}

type Tile = (u16, i32, i32);

/// Piece bookkeeping for player construction. Edits go to the given
/// [`BeltNet`]; call its `commit` once when done.
#[derive(Clone, Debug, Default)]
pub struct TileBuilder {
    nodes: Vec<Node>,
    free: Vec<u32>,
    at: HashMap<Tile, u32>,
    by_entity: HashMap<u32, u32, BuildHasherDefault<ById>>,
}

/// Entity numbers are small and all different, and they are looked up for every arm
/// over a belt in every tick: one multiplication spreads them well enough.
#[derive(Default)]
struct ById(u64);
impl Hasher for ById {
    fn write(&mut self, bytes: &[u8]) {
        bytes.iter().for_each(|&b| self.write_u32(b as u32));
    }
    fn write_u32(&mut self, n: u32) {
        self.0 = (self.0.rotate_left(5) ^ n as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15);
    }
    fn finish(&self) -> u64 {
        self.0
    }
}

/// How a piece lies, for whoever follows an item over it.
#[derive(Clone, Copy, Debug)]
pub struct Lie {
    pub shape: BeltShape,
    pub splitter: bool,
    /// An entrance with an exit.
    pub buried: bool,
}

const SIDES: [Dir; 4] = [Dir::N, Dir::E, Dir::S, Dir::W];

fn step(t: Tile, d: Dir, n: i32) -> Tile {
    let (dx, dy) = d.step();
    (t.0, t.1 + dx * n, t.2 + dy * n)
}

impl Piece {
    fn tile0(&self) -> Tile {
        (self.surface.0, self.tile.0, self.tile.1)
    }
    /// Tile of the left (0) or right (1) half; both are the same tile except
    /// for splitters.
    fn half(&self, side: usize) -> Tile {
        let t = self.tile0();
        if self.kind != PieceKind::Splitter {
            return t;
        }
        // Left of north is west, left of east is north, and so on.
        let second_is_right = matches!(self.dir, Dir::N | Dir::E);
        if (side == 1) != second_is_right {
            return t;
        }
        if matches!(self.dir, Dir::N | Dir::S) { step(t, Dir::E, 1) } else { step(t, Dir::S, 1) }
    }
    fn halves(&self) -> usize {
        if self.kind == PieceKind::Splitter { 2 } else { 1 }
    }
}

impl TileBuilder {
    pub fn new() -> Self {
        Self::default()
    }

    /// Adds a piece. Returns false, changing nothing, if a tile is taken, the
    /// entity is known already, or direction or speed are not allowed.
    pub fn add(&mut self, net: &mut BeltNet, piece: Piece) -> bool {
        let free = (0..piece.halves()).all(|h| !self.at.contains_key(&piece.half(h)));
        let ok = piece.dir.is_cardinal() && piece.dir.0 < 16 && (1..=crate::MAX_SPEED).contains(&piece.speed);
        if !free || !ok || self.by_entity.contains_key(&piece.entity.0) {
            return false;
        }
        let mut node = Node {
            piece, lines: [LineId::NONE; 8], stub: [LineId::NONE; 2], shape: BeltShape::Straight, splitter: SplitterId::NONE, live: true,
        };
        let line = |net: &mut BeltNet, index: usize, len: u16| {
            net.add_line(LineDesc { owner: piece.entity, index: index as u8, speed: piece.speed, len })
                .expect("geometry table gives valid lines")
        };
        match piece.kind {
            PieceKind::Splitter => {
                for i in 0..8 {
                    node.lines[i] = line(net, i, if i < 4 { SPLITTER_IN_LEN } else { SPLITTER_OUT_LEN });
                }
                let l = node.lines;
                let pair = |a: usize| [[l[a], l[a + 1]], [l[a + 2], l[a + 3]]];
                node.splitter = net.add_splitter(pair(0), pair(4), SplitterConfig::NONE).expect("fresh lines");
            }
            kind => {
                let len = match kind {
                    PieceKind::Belt => STRAIGHT_LEN,
                    PieceKind::UndergroundIn { .. } => UNDERGROUND_IN_LEN,
                    _ => UNDERGROUND_OUT_LEN,
                };
                node.lines[0] = line(net, 0, len);
                node.lines[1] = line(net, 1, len);
            }
        }
        let id = match self.free.pop() {
            Some(i) => {
                self.nodes[i as usize] = node;
                i
            }
            None => {
                self.nodes.push(node);
                self.nodes.len() as u32 - 1
            }
        };
        for h in 0..piece.halves() {
            self.at.insert(piece.half(h), id);
        }
        self.by_entity.insert(piece.entity.0, id);
        self.refresh(net, &piece, Some(id));
        true
    }

    /// Removes a piece. Its items come back from the net's next `commit`.
    pub fn remove(&mut self, net: &mut BeltNet, entity: EntityId) -> bool {
        let Some(id) = self.by_entity.remove(&entity.0) else { return false };
        let node = &mut self.nodes[id as usize];
        node.live = false;
        let piece = node.piece;
        for l in node.lines.into_iter().chain(node.stub) {
            if l.is_some() {
                net.remove_line(l).expect("line of a live piece");
            }
        }
        for h in 0..piece.halves() {
            self.at.remove(&piece.half(h));
        }
        self.free.push(id);
        self.refresh(net, &piece, None);
        true
    }

    pub fn lines(&self, entity: EntityId) -> Option<&[LineId; 8]> {
        self.by_entity.get(&entity.0).map(|&i| &self.nodes[i as usize].lines)
    }
    /// The hidden lines (left, right) of an entrance that has no exit. They are
    /// `UNDERGROUND_STUB_LEN` long, index 2 and 3 of their owner, and linked to
    /// nothing: items caught underground when the exit goes wait there, pressed
    /// together, until another exit appears. `lines` leaves them out.
    pub fn stub(&self, entity: EntityId) -> Option<[LineId; 2]> {
        self.by_entity.get(&entity.0).map(|&i| self.nodes[i as usize].stub).filter(|s| s[0].is_some())
    }
    pub fn lie(&self, entity: EntityId) -> Option<Lie> {
        let n = &self.nodes[*self.by_entity.get(&entity.0)? as usize];
        Some(Lie { shape: n.shape, splitter: n.splitter.is_some(), buried: n.lines[2].is_some() })
    }
    pub fn shape(&self, entity: EntityId) -> Option<BeltShape> {
        self.by_entity.get(&entity.0).map(|&i| self.nodes[i as usize].shape)
    }
    pub fn splitter(&self, entity: EntityId) -> Option<SplitterId> {
        self.by_entity.get(&entity.0).map(|&i| self.nodes[i as usize].splitter).filter(|s| s.is_some())
    }

    // ---- derivation ----

    fn get(&self, t: Tile) -> Option<u32> {
        self.at.get(&t).copied()
    }

    /// The piece on the tile next to `t` in direction `d`, if it hands items to `t`.
    fn feeder(&self, t: Tile, d: Dir) -> Option<u32> {
        let from = step(t, d, 1);
        let i = self.get(from)?;
        let p = &self.nodes[i as usize].piece;
        let open = !matches!(p.kind, PieceKind::UndergroundIn { .. });
        (open && p.dir == d.opposite()).then_some(i)
    }

    fn shape_of(&self, p: &Piece) -> BeltShape {
        if p.kind != PieceKind::Belt {
            return BeltShape::Straight;
        }
        let fed = |turn: u8| self.feeder(p.tile0(), p.dir.rotated(turn)).is_some();
        match (fed(8), fed(12), fed(4)) {
            (false, true, false) => BeltShape::FromLeft,
            (false, false, true) => BeltShape::FromRight,
            _ => BeltShape::Straight,
        }
    }

    /// Re-derives everything a new or vanished piece can influence: the shapes
    /// of the pieces around it, the links into those, and underground pairs
    /// along its axis.
    fn refresh(&mut self, net: &mut BeltNet, piece: &Piece, id: Option<u32>) {
        let mut shapes: Vec<u32> = id.into_iter().collect();
        for h in 0..piece.halves() {
            for d in SIDES {
                shapes.extend(self.get(step(piece.half(h), d, 1)));
            }
        }
        shapes.sort_unstable();
        shapes.dedup();
        let mut links = shapes.clone();
        for &i in &shapes {
            let p = self.nodes[i as usize].piece;
            self.set_shape(net, i);
            for h in 0..p.halves() {
                for d in SIDES {
                    links.extend(self.feeder(p.half(h), d));
                }
            }
        }
        if let PieceKind::UndergroundIn { tier, reach } | PieceKind::UndergroundOut { tier, reach } = piece.kind {
            let back = (1..=reach as i32)
                .filter_map(|n| self.get(step(piece.tile0(), piece.dir.opposite(), n)))
                .find(|&i| self.pairs_with(i, tier, piece.dir));
            links.extend(back);
        }
        links.sort_unstable();
        links.dedup();
        // Drop outdated links first so that no line is briefly fed twice.
        for &i in &links {
            self.set_links(net, i, false);
        }
        for &i in &links {
            self.set_links(net, i, true);
        }
    }

    fn set_shape(&mut self, net: &mut BeltNet, i: u32) {
        let n = &self.nodes[i as usize];
        if n.piece.kind != PieceKind::Belt {
            return;
        }
        let shape = self.shape_of(&n.piece);
        if shape == n.shape {
            return;
        }
        let (left, right) = match shape {
            BeltShape::Straight => (STRAIGHT_LEN, STRAIGHT_LEN),
            // The lane on the feeding side is the inner one.
            BeltShape::FromLeft => (CURVE_INNER_LEN, CURVE_OUTER_LEN),
            BeltShape::FromRight => (CURVE_OUTER_LEN, CURVE_INNER_LEN),
        };
        let speed = n.piece.speed;
        for (l, len) in [(n.lines[0], left), (n.lines[1], right)] {
            net.set_line(l, len, speed).expect("geometry table gives valid lines");
        }
        self.nodes[i as usize].shape = shape;
    }

    fn pairs_with(&self, i: u32, want: u8, dir: Dir) -> bool {
        let p = &self.nodes[i as usize].piece;
        match p.kind {
            PieceKind::UndergroundIn { tier, .. } | PieceKind::UndergroundOut { tier, .. } => tier == want && p.dir == dir,
            _ => false,
        }
    }

    /// The exit an entrance leads to, and how far away it is. The nearest end
    /// of the same tier and direction decides.
    fn exit_of(&self, p: &Piece) -> Option<(u32, i32)> {
        let PieceKind::UndergroundIn { tier, reach } = p.kind else { return None };
        for n in 1..=reach as i32 {
            if let Some(i) = self.get(step(p.tile0(), p.dir, n)).filter(|&i| self.pairs_with(i, tier, p.dir)) {
                let out = matches!(self.nodes[i as usize].piece.kind, PieceKind::UndergroundOut { .. });
                return out.then_some((i, n));
            }
        }
        None
    }

    /// Where the left (0) and right (1) lane of a piece facing `dir` go when it
    /// hands over to tile `t`.
    fn entry(&self, t: Tile, dir: Dir) -> [Option<(LineId, u16)>; 2] {
        let Some(i) = self.get(t) else { return [None; 2] };
        let n = &self.nodes[i as usize];
        let (p, l) = (&n.piece, &n.lines);
        let turn = dir.0.wrapping_sub(p.dir.0) & 15;
        if turn == 0 {
            return match p.kind {
                PieceKind::UndergroundOut { .. } => [None; 2],
                PieceKind::Splitter => {
                    let h = if p.half(0) == t { 0 } else { 2 };
                    [Some((l[h], 0)), Some((l[h + 1], 0))]
                }
                _ => [Some((l[0], 0)), Some((l[1], 0))],
            };
        }
        if turn == 8 || p.kind == PieceKind::Splitter {
            return [None; 2];
        }
        if n.shape != BeltShape::Straight {
            return [Some((l[0], 0)), Some((l[1], 0))];
        }
        // Facing right relative to the target means standing on its left. The
        // feeder's left lane is then the one further along, and vice versa.
        let from_left = turn == 4;
        let side = l[if from_left { 0 } else { 1 }];
        let (near, far) = match p.kind {
            // Only the half above ground can be reached.
            PieceKind::UndergroundIn { .. } => (Some((side, SIDE_ENTRY_NEAR)), None),
            PieceKind::UndergroundOut { .. } => (None, Some((side, SIDE_ENTRY_FAR - (256 - UNDERGROUND_OUT_LEN)))),
            _ => (Some((side, SIDE_ENTRY_NEAR)), Some((side, SIDE_ENTRY_FAR))),
        };
        if from_left { [far, near] } else { [near, far] }
    }

    /// Brings the outgoing links of a piece up to date. With `make` false only
    /// links that are now wrong are cut.
    fn set_links(&mut self, net: &mut BeltNet, i: u32, make: bool) {
        let n = self.nodes[i as usize].clone();
        let p = n.piece;
        let put = |net: &mut BeltNet, from: LineId, to: Option<(LineId, u16)>| {
            if net.line_target(from) != to {
                net.link(from, if make { to } else { None }).expect("lines of live pieces");
            }
        };
        match p.kind {
            PieceKind::UndergroundIn { .. } => {
                let exit = self.exit_of(&p);
                let mut hidden = [n.lines[2], n.lines[3]];
                let mut stub = n.stub;
                if exit.is_none() {
                    for k in 0..2 {
                        net.link(n.lines[k], None).expect("line of a live piece");
                        if hidden[k].is_some() {
                            net.link(hidden[k], None).expect("line of a live piece");
                            net.set_line(hidden[k], UNDERGROUND_STUB_LEN, p.speed).expect("geometry table gives valid lines");
                            stub[k] = core::mem::replace(&mut hidden[k], LineId::NONE);
                        } else if stub[k].is_none() && make {
                            let d = LineDesc { owner: p.entity, index: 2 + k as u8, speed: p.speed, len: UNDERGROUND_STUB_LEN };
                            stub[k] = net.add_line(d).expect("geometry table gives valid lines");
                        }
                    }
                } else if hidden[0].is_none() && make {
                    hidden = core::mem::replace(&mut stub, [LineId::NONE; 2]);
                }
                if let Some((e, dist)) = exit.filter(|_| make) {
                    let len = UNDERGROUND_LEN_PER_TILE * dist as u16;
                    let out = self.nodes[e as usize].lines;
                    for k in 0..2 {
                        if hidden[k].is_none() {
                            let d = LineDesc { owner: p.entity, index: 2 + k as u8, speed: p.speed, len };
                            hidden[k] = net.add_line(d).expect("geometry table gives valid lines");
                        }
                        net.set_line(hidden[k], len, p.speed).expect("geometry table gives valid lines");
                        put(net, n.lines[k], Some((hidden[k], 0)));
                        put(net, hidden[k], Some((out[k], 0)));
                    }
                } else if let (Some((e, _)), true) = (exit, hidden[0].is_some()) {
                    let out = self.nodes[e as usize].lines;
                    put(net, hidden[0], Some((out[0], 0)));
                    put(net, hidden[1], Some((out[1], 0)));
                }
                self.nodes[i as usize].lines[2..4].copy_from_slice(&hidden);
                self.nodes[i as usize].stub = stub;
            }
            PieceKind::Splitter => {
                for h in 0..2 {
                    let to = self.entry(step(p.half(h), p.dir, 1), p.dir);
                    put(net, n.lines[4 + h * 2], to[0]);
                    put(net, n.lines[5 + h * 2], to[1]);
                }
            }
            _ => {
                let to = self.entry(step(p.tile0(), p.dir, 1), p.dir);
                put(net, n.lines[0], to[0]);
                put(net, n.lines[1], to[1]);
            }
        }
    }
}

impl Snapshot for TileBuilder {
    fn save(&self, w: &mut Writer) {
        w.u32(self.nodes.len() as u32);
        for n in &self.nodes {
            w.bool(n.live);
            if !n.live {
                continue;
            }
            let p = &n.piece;
            w.u32(p.entity.0);
            w.u16(p.surface.0);
            w.i32(p.tile.0);
            w.i32(p.tile.1);
            w.u8(p.dir.0);
            w.u8(p.speed);
            let (k, tier, reach) = match p.kind {
                PieceKind::Belt => (0, 0, 0),
                PieceKind::UndergroundIn { tier, reach } => (if n.stub[0].is_some() { 4 } else { 1 }, tier, reach),
                PieceKind::UndergroundOut { tier, reach } => (2, tier, reach),
                PieceKind::Splitter => (3, 0, 0),
            };
            [k, tier, reach].iter().for_each(|v| w.u8(*v));
            n.lines.iter().for_each(|l| w.u32(l.0));
            w.u8(n.shape as u8);
            w.u32(n.splitter.0);
            if k == 4 {
                n.stub.iter().for_each(|l| w.u32(l.0));
            }
        }
        w.u32(self.free.len() as u32);
        self.free.iter().for_each(|f| w.u32(*f));
    }

    fn load(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let mut b = TileBuilder::default();
        let blank = Piece {
            entity: EntityId::NONE, surface: SurfaceId(0), tile: (0, 0), dir: Dir::N, speed: 1, kind: PieceKind::Belt,
        };
        for i in 0..r.u32()? {
            let mut n = Node {
                piece: blank, lines: [LineId::NONE; 8], stub: [LineId::NONE; 2], shape: BeltShape::Straight, splitter: SplitterId::NONE, live: r.bool()?,
            };
            if n.live {
                let p = &mut n.piece;
                p.entity = EntityId(r.u32()?);
                p.surface = SurfaceId(r.u16()?);
                p.tile = (r.i32()?, r.i32()?);
                p.dir = Dir(r.u8()?);
                p.speed = r.u8()?;
                let (k, tier, reach) = (r.u8()?, r.u8()?, r.u8()?);
                p.kind = match k {
                    0 => PieceKind::Belt,
                    // 4 has a stub; saves from before stubs have only 1.
                    1 | 4 => PieceKind::UndergroundIn { tier, reach },
                    2 => PieceKind::UndergroundOut { tier, reach },
                    3 => PieceKind::Splitter,
                    _ => return Err(SnapError::Invalid("piece kind")),
                };
                for l in &mut n.lines {
                    *l = LineId(r.u32()?);
                }
                n.shape = match r.u8()? {
                    0 => BeltShape::Straight,
                    1 => BeltShape::FromLeft,
                    2 => BeltShape::FromRight,
                    _ => return Err(SnapError::Invalid("belt shape")),
                };
                n.splitter = SplitterId(r.u32()?);
                if k == 4 {
                    n.stub = [LineId(r.u32()?), LineId(r.u32()?)];
                }
                for h in 0..n.piece.halves() {
                    b.at.insert(n.piece.half(h), i);
                }
                b.by_entity.insert(n.piece.entity.0, i);
            }
            b.nodes.push(n);
        }
        for _ in 0..r.u32()? {
            b.free.push(r.u32()?);
        }
        Ok(b)
    }
}

impl StateHash for TileBuilder {
    fn state_hash(&self, h: &mut Hasher64) {
        let mut w = Writer::default();
        self.save(&mut w);
        h.bytes(&w.buf);
    }
}
