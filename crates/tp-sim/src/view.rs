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
use tp_belt::{BeltShape, Payload};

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
}

/// Sine and cosine of a quarter turn's part `t` (0..1).
fn arc(t: f64) -> (f64, f64) {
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

    /// Items on the belts in `r`. Those in buried runs are left out.
    pub fn visit_belt_items(&self, s: SurfaceId, r: TileRect, mut f: impl FnMut(BeltItem)) {
        self.visit(s, r, |id, class, i| self.piece_items(s, id, class, i, &mut f));
    }
    fn piece_items(&self, s: SurfaceId, id: EntityId, class: Class, i: usize, f: &mut impl FnMut(BeltItem)) {
        if !matches!(class, Class::Belt | Class::Loader) {
            return;
        }
        let b = &self.belts[s.idx()];
        let (Some(info), Some(lines), Some(bend)) = (self.ents.info(id), b.tiles.lines(id), b.tiles.shape(id)) else {
            return;
        };
        let splitter = b.tiles.splitter(id).is_some();
        let exit = class == Class::Belt && self.belt_rows[i].exit;
        let half_only = splitter || exit || lines[2].is_some() || self.shape_code(id) == shape::ENTRY && class == Class::Belt;
        let centre = if class == Class::Loader {
            let t = self.loader_belt_tile(i);
            Pos::new(t.0 * FX + FX / 2, t.1 * FX + FX / 2)
        } else {
            info.pos
        };
        let (dx, dy) = info.dir.step();
        let (rx, ry) = info.dir.rotated(4).step();
        let half = FX / 2;
        for (k, &line) in lines.iter().take(if splitter { 8 } else { 2 }).enumerate() {
            if line.is_none() {
                continue;
            }
            let at = b.net.locate(line, 0);
            let len = b.net.line_desc(line).len as i32;
            let lane = if k % 2 == 0 { -LANE_OFFSET } else { LANE_OFFSET };
            let side = if !splitter { 0 } else if k & 2 == 0 { -half } else { half };
            // An item on a joint belongs to the line before it.
            for it in b.net.items(at.seg, at.pos + (at.pos > 0) as i32, at.pos + len) {
                let t = (it.pos - at.pos) as f64 / len as f64;
                let (along, right, (da, dr)) = if bend != BeltShape::Straight {
                    // Around the corner between the way in and the way out.
                    let m = if bend == BeltShape::FromLeft { 1.0 } else { -1.0 };
                    let radius = half as f64 + lane as f64 * m;
                    let (sin, cos) = arc(t);
                    (half as f64 - radius * cos, m * (radius * sin - half as f64), (sin, m * cos))
                } else {
                    let from = if exit || k >= 4 { 0 } else { -half };
                    let run = if half_only { half } else { FX };
                    (from as f64 + t * run as f64, (side + lane) as f64, (1.0, 0.0))
                };
                let v = it.velocity as f64;
                let turn = |a: f64, b: f64| (round(a * dx as f64 + b * rx as f64), round(a * dy as f64 + b * ry as f64));
                let (x, y) = turn(along, right);
                let (vx, vy) = turn(v * da, v * dr);
                let pos = Pos::new(centre.x + x, centre.y + y);
                f(BeltItem { pos, payload: it.payload, vx: vx as i8, vy: vy as i8 });
            }
        }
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
            _ => None,
        }
    }

    /// Static variation of an entity's model; see [`shape`].
    pub fn shape_code(&self, id: EntityId) -> u16 {
        use crate::proto::EntityData;
        let Some(info) = self.ents.info(id) else { return shape::PLAIN };
        if let Some((Class::Pipe, _)) = self.ents.locate(id) {
            return self.joined_sides(id);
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
