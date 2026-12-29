//! What the renderer reads. Each call visits only what lies in the rectangle,
//! allocates nothing and needs only a shared borrow, so a bridge can write
//! straight into its buffer under a read lock.

use crate::entity::Class;
use crate::inserter::ArmPose;
use crate::job::{ClockId, CLOCK_ONE};
use crate::surface::TileRect;
use crate::tune::LANE_OFFSET;
use crate::world::World;
use tp_base::*;
use tp_belt::{BeltShape, LineId, Payload};

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct BeltItem {
    pub pos: Pos,
    pub payload: Payload,
    /// Movement in the last tick, units.
    pub vx: i8,
    pub vy: i8,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Arm {
    pub entity: EntityId,
    pub base: Pos,
    pub pose: ArmPose,
}

/// A machine with moving parts.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Anim {
    pub entity: EntityId,
    pub class: Class,
    /// `CrafterState`, `DrillState`, `LabState` or `BoilerState`, by class; for
    /// others 1 while they work.
    pub state: u8,
    pub working: bool,
    /// Of the current cycle, in 1/65536.
    pub progress: u32,
    /// Speed of its clock in the last tick, `0..=CLOCK_ONE`.
    pub power: u32,
}

/// What [`World::visit_all`] comes across.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Seen {
    Item(BeltItem),
    Arm(Arm),
    Anim(Anim),
}

/// Values of [`World::shape_code`].
pub mod shape {
    pub const PLAIN: u16 = 0;
    /// A belt fed from its left or right only.
    pub const FROM_LEFT: u16 = 1;
    pub const FROM_RIGHT: u16 = 2;
    /// An underground end, or a loader filling or emptying its store.
    pub const ENTRY: u16 = 3;
    pub const EXIT: u16 = 4;
    // Pipes, tanks, heat pipes, walls and gates have a bit per joined side
    // instead: north 1, east 2, south 4, west 8.

    /// A cliff has 1 more than the place of the way it runs in this list, or
    /// `PLAIN` if nothing told it. It comes from one side of its 4 by 4 tiles and
    /// goes to another; at "none" it begins or ends. Low ground is to its right.
    pub const CLIFF: [&str; 20] = [
        "north-to-east", "north-to-south", "north-to-west", "north-to-none",
        "east-to-north", "east-to-south", "east-to-west", "east-to-none",
        "south-to-north", "south-to-east", "south-to-west", "south-to-none",
        "west-to-north", "west-to-east", "west-to-south", "west-to-none",
        "none-to-north", "none-to-east", "none-to-south", "none-to-west",
    ];
    /// Added to it if no other cliff carries on from the side this one comes from,
    /// or from the side it goes to. Those off the grid, of a crater's rim, have both.
    pub const CLIFF_LOOSE: [u16; 2] = [32, 64];
}

/// Where a cliff comes from and goes to: north 0, east 1, south 2, west 3, or
/// `None` where it begins or ends. `way` as [`World::cliff`] gives it.
fn cliff_sides(way: u8) -> [Option<u8>; 2] {
    let (from, to) = ((way - 1) / 4, (way - 1) % 4);
    [from, to + (to >= from) as u8].map(|s| (s < 4).then_some(s))
}

/// Sine and cosine of a quarter turn's part `t` (0..1).
pub(crate) fn arc(t: f64) -> (f64, f64) {
    let sin = |x: f64| {
        let q = x * x;
        x * (1.0 - q / 6.0 * (1.0 - q / 20.0 * (1.0 - q / 42.0 * (1.0 - q / 72.0))))
    };
    let a = t * std::f64::consts::FRAC_PI_2;
    (sin(a), sin(std::f64::consts::FRAC_PI_2 - a))
}

fn round(v: f64) -> i32 {
    f2i(if v < 0.0 { v - 0.5 } else { v + 0.5 }) as i32
}

/// Where one line of a belt piece runs in the world.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Run {
    pub line: LineId,
    pub len: i32,
    centre: Pos,
    dir: Dir,
    bend: BeltShape,
    /// Offset to the right of the piece's centre line; a lane's, on a bend.
    right: i32,
    /// Start along the piece from its centre, and how far the line spans there.
    from: i32,
    run: i32,
}

impl Run {
    /// Where an item `at` units from the start of the line is, near enough to take it up, in whole
    /// numbers alone. On a bend that is the middle of the piece.
    pub(crate) fn place(&self, at: i32) -> Pos {
        if self.bend != BeltShape::Straight {
            return self.centre;
        }
        let along = self.from + at * self.run / self.len.max(1);
        let ((dx, dy), (rx, ry)) = (self.dir.step(), self.dir.rotated(4).step());
        Pos::new(self.centre.x + along * dx + self.right * rx, self.centre.y + along * dy + self.right * ry)
    }

    /// An item `at` units from the start of the line that moved `velocity`.
    #[inline]
    pub fn item(&self, at: i32, velocity: i32, payload: Payload) -> BeltItem {
        let (dx, dy) = self.dir.step();
        let (rx, ry) = self.dir.rotated(4).step();
        if self.bend == BeltShape::Straight && self.len == self.run {
            // Nearly all of them: whole numbers throughout.
            let along = self.from + at;
            let pos = Pos::new(self.centre.x + along * dx + self.right * rx, self.centre.y + along * dy + self.right * ry);
            return BeltItem { pos, payload, vx: (velocity * dx) as i8, vy: (velocity * dy) as i8 };
        }
        let t = at as f64 / self.len as f64;
        let half = (FX / 2) as f64;
        let (along, right, (da, dr)) = if self.bend != BeltShape::Straight {
            // Around the corner between the way in and the way out.
            let m = if self.bend == BeltShape::FromLeft { 1.0 } else { -1.0 };
            let radius = half + self.right as f64 * m;
            let (sin, cos) = arc(t);
            (half - radius * cos, m * (radius * sin - half), (sin, m * cos))
        } else {
            (self.from as f64 + t * self.run as f64, self.right as f64, (1.0, 0.0))
        };
        let v = velocity as f64;
        let turn = |a: f64, b: f64| (round(a * dx as f64 + b * rx as f64), round(a * dy as f64 + b * ry as f64));
        let ((x, y), (vx, vy)) = (turn(along, right), turn(v * da, v * dr));
        BeltItem { pos: Pos::new(self.centre.x + x, self.centre.y + y), payload, vx: vx as i8, vy: vy as i8 }
    }
}

impl World {
    pub(crate) fn visit(&self, s: SurfaceId, r: TileRect, mut f: impl FnMut(EntityId, Class, usize)) {
        if let Some(s) = self.surface(s) {
            s.visit(r, |e| self.corner(e), |e| {
                if let Some((class, i)) = self.ents.locate(e) {
                    f(e, class, i);
                }
            });
        }
    }

    /// Every entity touching `r`, once.
    pub fn visit_entities(&self, s: SurfaceId, r: TileRect, mut f: impl FnMut(EntityId, Class)) {
        self.visit(s, r, |id, class, _| f(id, class));
    }

    /// North-west tile of an entity's footprint.
    pub fn corner_of(&self, id: EntityId) -> (i32, i32) {
        self.corner(id)
    }

    /// The visible lines of a belt piece. They stay the same until something is
    /// built, removed or changed near it.
    pub fn visit_runs(&self, id: EntityId, mut f: impl FnMut(Run)) {
        let Some((class @ (Class::Belt | Class::Loader), i)) = self.ents.locate(id) else { return };
        let info = *self.ents.info(id).expect("just located");
        let b = &self.belts[info.surface.idx()];
        let (Some(lines), Some(bend)) = (b.tiles.lines(id), b.tiles.shape(id)) else { return };
        let splitter = b.tiles.splitter(id).is_some();
        let exit = class == Class::Belt && self.belt_rows[i].exit;
        let half_only = splitter || exit || lines[2].is_some() || self.shape_code(id) == shape::ENTRY && class == Class::Belt;
        let centre = if class == Class::Loader {
            let t = self.loader_belt_tile(i);
            Pos::new(t.0 * FX + FX / 2, t.1 * FX + FX / 2)
        } else {
            info.pos
        };
        let half = FX / 2;
        for (k, &line) in lines.iter().take(if splitter { 8 } else { 2 }).enumerate() {
            if line.is_none() {
                continue;
            }
            let lane = if k % 2 == 0 { -LANE_OFFSET } else { LANE_OFFSET };
            let side = if !splitter { 0 } else if k & 2 == 0 { -half } else { half };
            f(Run {
                line,
                len: b.net.line_desc(line).len as i32,
                centre,
                dir: info.dir,
                bend,
                right: side + lane,
                from: if exit || k >= 4 { 0 } else { -half },
                run: if half_only { half } else { FX },
            });
        }
    }

    /// Items on the belts in `r`. Those in buried runs are left out.
    pub fn visit_belt_items(&self, s: SurfaceId, r: TileRect, mut f: impl FnMut(BeltItem)) {
        self.visit(s, r, |id, class, i| self.piece_items(s, id, class, i, &mut f));
    }
    fn piece_items(&self, s: SurfaceId, id: EntityId, class: Class, _i: usize, f: &mut impl FnMut(BeltItem)) {
        if !matches!(class, Class::Belt | Class::Loader) {
            return;
        }
        self.visit_runs(id, |run| {
            let net = &self.belts[s.idx()].net;
            let at = net.locate(run.line, 0);
            // An item on a joint belongs to the line before it.
            for it in net.items(at.seg, at.pos + (at.pos > 0) as i32, at.pos + run.len) {
                f(run.item(it.pos - at.pos, it.velocity, it.payload));
            }
        });
    }

    pub fn visit_arms(&self, s: SurfaceId, r: TileRect, mut f: impl FnMut(Arm)) {
        self.visit(s, r, |entity, class, i| {
            if class == Class::Inserter {
                let base = self.ents.info(entity).expect("just located").pos;
                f(Arm { entity, base, pose: self.arm_pose(i) });
            }
        });
    }

    /// Machines in `r`, working or not.
    pub fn visit_anims(&self, s: SurfaceId, r: TileRect, mut f: impl FnMut(Anim)) {
        self.visit(s, r, |entity, _, _| {
            if let Some(a) = self.anim(entity) {
                f(a);
            }
        });
    }

    // --- world-fix ---
    /// Belt items, arms and machines in `r` in one pass over its tiles, in the
    /// order of the tiles.
    pub fn visit_all(&self, s: SurfaceId, r: TileRect, mut f: impl FnMut(Seen)) {
        self.visit(s, r, |entity, class, i| match class {
            Class::Belt | Class::Loader => self.piece_items(s, entity, class, i, &mut |item| f(Seen::Item(item))),
            Class::Inserter => {
                let base = self.ents.info(entity).expect("just located").pos;
                f(Seen::Arm(Arm { entity, base, pose: self.arm_pose(i) }));
            }
            _ => {
                if let Some(a) = self.anim(entity) {
                    f(Seen::Anim(a));
                }
            }
        });
    }

    /// State and progress of one machine.
    pub fn anim(&self, entity: EntityId) -> Option<Anim> {
        let make = |class, state: u8, working, progress, clock: ClockId| {
            let power = self.clock_step(clock).min(CLOCK_ONE) as u32;
            Some(Anim { entity, class, state, working, progress, power })
        };
        match self.ents.locate(entity)?.0 {
            c @ Class::Crafter => {
                let v = self.crafter_view(entity)?;
                make(c, v.state as u8, v.state == crate::CrafterState::Crafting, v.progress, v.clock)
            }
            c @ Class::Drill => {
                let v = self.drill_view(entity)?;
                make(c, v.state as u8, v.state == crate::DrillState::Mining, v.progress, v.clock)
            }
            c @ Class::Lab => {
                let v = self.lab_view(entity)?;
                make(c, v.state as u8, v.state == crate::LabState::Working, v.progress, v.clock)
            }
            // --- fluids --- For these `progress` is the level they work at, for
            // a reactor how far its fuel is burnt.
            c @ Class::Pump => {
                let (_, i) = self.ents.locate(entity)?;
                let moved = self.pump_moved(entity)?;
                make(c, (moved > 0) as u8, moved > 0, self.pump_level(i, moved), self.pump_clock(i))
            }
            c @ Class::Boiler => {
                let (_, i) = self.ents.locate(entity)?;
                let v = self.boiler_view(entity)?;
                make(c, v.state as u8, v.made > 0, self.boiler_level(i), ClockId::WORLD)
            }
            c @ Class::Generator => {
                let v = self.generator_view(entity)?;
                let level = (v.given as u128 * 65536 / v.offered.max(v.given).max(1) as u128) as u32;
                make(c, (v.given > 0) as u8, v.given > 0, level, ClockId::WORLD)
            }
            c @ Class::Reactor => {
                let v = self.reactor_view(entity)?;
                make(c, v.burning.is_some() as u8, v.burning.is_some(), v.progress, ClockId::WORLD)
            }
            // --- combat --- `progress` of a turret is where it points.
            c @ Class::Turret => {
                let v = self.turret_view(entity)?;
                Some(Anim { entity, class: c, state: v.unfolded as u8, working: v.target.is_some(), progress: v.facing as u32, power: v.power })
            }
            c @ Class::Gate => {
                let open = self.gate_is_open(entity);
                make(c, open as u8, open, 0, ClockId::WORLD)
            }
            c @ Class::Radar => {
                let clock = self.clock_of(entity)?;
                make(c, 1, self.clock_step(clock) > 0, self.radar_progress(entity).unwrap_or(0), clock)
            }
            // --- space --- The part of its rated fluid a thruster burnt, and the
            // part of its arms a collector has out.
            c @ Class::Thruster => {
                let level = self.thruster_level(entity)?;
                make(c, (level > 0) as u8, level > 0, level, ClockId::WORLD)
            }
            c @ Class::Collector => {
                let v = self.collector_view(entity)?;
                make(c, (v.arms_out > 0) as u8, v.arms_out > 0, v.arms_out * 65536 / v.arms.max(1), self.clock_of(entity)?)
            }
            _ => None,
        }
    }

    /// The way a cliff runs, as in [`shape::CLIFF`]; `None` for all that is none.
    pub fn cliff(&self, id: EntityId) -> Option<u8> {
        self.cliffs.get(&id).copied()
    }
    /// All cliffs whose way is known, in id order.
    pub fn cliffs(&self) -> impl Iterator<Item = (EntityId, u8)> + '_ {
        self.cliffs.iter().map(|(id, way)| (*id, *way))
    }

    /// The cliff next to one on the side it comes from (0) or goes to (1), and
    /// the way that one runs. They stand 4 tiles apart.
    fn cliff_next(&self, id: EntityId, end: usize) -> Option<(EntityId, u8)> {
        let side = cliff_sides(self.cliff(id)?)[end]?;
        let info = self.ents.info(id)?;
        let (dx, dy) = [(0, -4), (4, 0), (0, 4), (-4, 0)][side as usize];
        let at = Pos::new(info.pos.x + dx * FX, info.pos.y + dy * FX);
        let (x, y) = (at.x.div_euclid(FX), at.y.div_euclid(FX));
        let surface = self.surface(info.surface)?;
        // Most let one build over them and are in no tile's cover.
        let beside = &surface.chunk(x.div_euclid(CHUNK), y.div_euclid(CHUNK))?.overlay;
        let there = |o: &EntityId| self.ents.info(*o).is_some_and(|i| i.pos == at);
        beside.iter().copied().chain([surface.at(x, y)]).filter(there).find_map(|o| Some((o, self.cliff(o)?)))
    }
    fn cliff_shape(&self, id: EntityId, way: u8) -> u16 {
        let sides = cliff_sides(way);
        (0..2).fold(way as u16, |code, end| match sides[end] {
            Some(side) if !self.cliff_next(id, end).is_some_and(|(_, o)| cliff_sides(o)[1 - end] == Some((side + 2) % 4)) => code | shape::CLIFF_LOOSE[end],
            _ => code,
        })
    }
    /// The cliffs that carry on from one, which look different once it is gone.
    pub(crate) fn cliffs_beside(&self, id: EntityId) -> impl Iterator<Item = (EntityId, u16)> + '_ {
        (0..2).filter_map(move |end| self.cliff_next(id, end)).map(|(o, way)| (o, self.cliff_shape(o, way)))
    }

    /// Static variation of an entity's model; see [`shape`].
    pub fn shape_code(&self, id: EntityId) -> u16 {
        use crate::proto::EntityData;
        let Some(info) = self.ents.info(id) else { return shape::PLAIN };
        match self.ents.locate(id) {
            Some((Class::Pipe, _)) => return self.joined_sides(id),
            Some((Class::Inert, _)) => if let Some(way) = self.cliff(id) { return self.cliff_shape(id, way) },
            _ => {}
        }
        if self.protos.extra.joins.contains_key(&info.proto) {
            return self.wall_sides(id);
        }
        if let Some(stage) = self.tree_stage(id) {
            return stage as u16; // --- combat ---
        }
        match self.protos.entities[info.proto.idx()].data {
            EntityData::Belt { kind: 1 | 3, .. } => if self.is_exit(id) { shape::EXIT } else { shape::ENTRY },
            EntityData::Belt { .. } => match self.belt_shape(id) {
                Some(BeltShape::FromLeft) => shape::FROM_LEFT,
                Some(BeltShape::FromRight) => shape::FROM_RIGHT,
                _ => shape::PLAIN,
            },
            _ => shape::PLAIN,
        }
    }
}
