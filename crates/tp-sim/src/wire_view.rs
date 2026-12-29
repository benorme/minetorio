//! What a wire in hand can do at an entity (DESIGN section 17). Whoever shows
//! wires being laid asks here, before a machine as well as on a map: the places
//! an entity takes a wire at, and what a click there would do, seen from an end
//! chosen before. Reads only; [`crate::ActionKind::WireSignal`] and
//! [`crate::ActionKind::WireCopper`] go by the same rules.

use crate::control::{device, WireEnd};
use crate::entity::Class;
use crate::proto::EntityData;
use crate::tune;
use crate::world::World;
use tp_base::*;
use tp_circuit::Wire;

/// What there is between two ends.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Between {
    /// Never a wire: another surface, the same end, or nothing that takes one.
    No,
    /// None, and it would be too long.
    TooFar,
    /// None yet.
    Free,
    Wired,
}

/// A place for a wire on an entity: the part of its tiles that stands for it,
/// north-west corner and size.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct WirePlace {
    pub side: u8,
    pub at: Pos,
    pub size: Pos,
}

/// How far a wire from an entity can go: from its middle to that of a pole, and
/// from its edges to those of anything else. Zero: not at all.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct WireSpan {
    pub to_poles: i32,
    pub to_rest: i32,
}

impl World {
    /// Where an entity takes a wire, `None` being copper. A combinator puts out at
    /// its front and takes in at its back; a switch has copper on its left and its
    /// right, whichever way it stands.
    pub fn wire_places(&self, id: EntityId, wire: Option<Wire>) -> Vec<WirePlace> {
        let Some(info) = self.entities().info(id) else { return vec![] };
        let r = self.rect(info);
        let whole = WirePlace { side: 0, at: Pos::new(r.x0 * FX, r.y0 * FX), size: Pos::new(r.w * FX, r.h * FX) };
        // The half of it that lies this way from the middle.
        let half = |side: u8, (dx, dy): (i32, i32)| {
            let (w, h) = (whole.size.x / (1 + dx.abs()), whole.size.y / (1 + dy.abs()));
            let at = Pos::new(whole.at.x + if dx > 0 { w } else { 0 }, whole.at.y + if dy > 0 { h } else { 0 });
            WirePlace { side, at, size: Pos::new(w, h) }
        };
        let sides = match wire {
            Some(_) => self.wire_sides(id),
            None if self.pole_of(id).is_some() => 1,
            None if self.switch_networks(id).is_some() => 2,
            None => 0,
        };
        match (sides, wire) {
            (0, _) => vec![],
            (1, _) => vec![whole],
            (_, None) => vec![half(0, (-1, 0)), half(1, (1, 0))],
            (_, Some(_)) => vec![half(0, info.dir.opposite().step()), half(1, info.dir.step())],
        }
    }

    /// What is between two ends for this kind of wire.
    pub fn wire_between(&self, a: WireEnd, b: WireEnd, wire: Option<Wire>) -> Between {
        let surface = |e: WireEnd| self.entities().info(e.0).map(|i| i.surface);
        let takes = |e: WireEnd| self.wire_places(e.0, wire).iter().any(|p| p.side == e.1);
        // The two sides of a switch are joined by itself or not at all.
        if a == b || surface(a) != surface(b) || !takes(a) || !takes(b) || (wire.is_none() && a.0 == b.0) {
            return Between::No;
        }
        let there = match wire {
            Some(w) => self.wire_ends(a.0).any(|l| l.a == a && l.b == b && l.colour == Some(w)),
            None => self.copper_ends(a.0).any(|l| l.a == a && l.b == b),
        };
        match (there, self.within_reach(a.0, b.0)) {
            (true, _) => Between::Wired,
            (_, true) => Between::Free,
            _ => Between::TooFar,
        }
    }

    pub fn wire_span(&self, id: EntityId, wire: Option<Wire>) -> WireSpan {
        if self.wire_places(id, wire).is_empty() {
            return WireSpan::default();
        }
        let own = self.wire_reach(id);
        match wire {
            None => WireSpan { to_poles: own, to_rest: 0 },
            Some(_) => WireSpan { to_poles: own, to_rest: own.min(tune::CIRCUIT_REACH) },
        }
    }

    /// How many connectors for red and green an entity can have. Measured for everything a player can put down (`tests/wires.rs` of
    /// `tp-import`). What a class cannot tell, a wire distance in the prototype would; it is not kept yet.
    /// A gate has its own, where the wall beside it would have it there.
    pub(crate) fn wire_sides(&self, id: EntityId) -> u8 {
        let Some((class, _)) = self.entities().locate(id) else { return 0 };
        let info = self.entities().info(id).expect("just located");
        match (&self.protos().entities[info.proto.idx()].data, class) {
            // Undergrounds, linked belts and lane splitters.
            (EntityData::Belt { kind: 1 | 4 | 5, .. }, _) => 0,
            (_, Class::Beacon | Class::Generator | Class::CargoBay | Class::Thruster) => 0,
            (_, Class::Track | Class::Stock) => 0, // --- rail ---
            (_, Class::Nest | Class::Tree) => 0,   // --- combat ---
            (EntityData::Accumulator { .. }, _) => 1,
            (_, Class::Source) => 0,
            (EntityData::Device { kind, .. }, _) => 1 + (device::ARITHMETIC..=device::SELECTOR).contains(kind) as u8,
            _ => 1,
        }
    }
}
