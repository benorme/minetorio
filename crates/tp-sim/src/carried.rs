//! What something unbuilt brings along: the settings and wires that what is built in its place has at once.
//!
//! A wire between two of them is noted at both. When one is built the other's note names what stands there now, and the wire is laid
//! as soon as both ends stand. A note whose end has gone meanwhile comes to nothing.

use crate::action::Reject;
use crate::construct::NOBODY;
use crate::control::{Control, WireEnd};
use crate::entity::{Class, EntityInfo};
use crate::proto::EntityData;
use crate::settings::Setting;
use crate::surface::TileRect;
use crate::world::World;
use tp_base::*;
use tp_circuit::Wire;

/// Tiles between the edges of two things beyond which no wire goes.
const FAR: i32 = 70;

state_enum! {
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub enum Far {
        0 => Built { entity: EntityId },
        1 => Planned { ghost: u32 },
    }
}
state_struct! {
    /// A wire that waits. `wire` is 0 for copper, 1 for red, 2 for green.
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct Thread { pub wire: u8, pub side: u8, pub to: Far, pub to_side: u8 }
}
state_struct! {
    #[derive(Clone, Debug, Default, PartialEq)]
    pub struct Carried { pub mirrored: bool, pub settings: Vec<Setting>, pub wires: Vec<Thread> }
}

impl Carried {
    fn is_empty(&self) -> bool {
        !self.mirrored && self.settings.is_empty() && self.wires.is_empty()
    }
}

impl World {
    /// What a ghost brings along, if it is anything.
    pub fn carried(&self, ghost: u32) -> Option<&Carried> {
        self.combat.carried.get(&ghost)
    }

    /// What an entity leaves to the one that is built in its place.
    pub(crate) fn carries(&self, id: EntityId) -> Carried {
        let mut settings = self.settings(id);
        settings.retain(|s| !matches!(s, Setting::Control { control } if *control == Control::default()));
        let wires = self.wire_ends(id).chain(self.copper_ends(id)).map(|w| Thread {
            wire: match w.colour {
                None => 0,
                Some(Wire::Red) => 1,
                Some(Wire::Green) => 2,
            },
            side: w.a.1,
            to: Far::Built { entity: w.b.0 },
            to_side: w.b.1,
        });
        Carried { mirrored: self.is_mirrored(id), settings, wires: wires.collect() }
    }

    /// A ghost takes the place of `was`, with what that left. Wires that other ghosts there wait to lay to it go to the ghost.
    pub(crate) fn ghost_follows(&mut self, ghost: u32, was: EntityId, info: &EntityInfo, mut left: Carried) {
        let r = self.rect(info);
        let around = TileRect { x0: r.x0 - FAR, y0: r.y0 - FAR, w: r.w + 2 * FAR, h: r.h + 2 * FAR };
        for g in self.ghosts_in(info.surface, around) {
            let Some(other) = self.combat.carried.get_mut(&g).filter(|_| g != ghost) else { continue };
            for t in other.wires.iter_mut().filter(|t| t.to == Far::Built { entity: was }) {
                t.to = Far::Planned { ghost };
                left.wires.push(Thread { wire: t.wire, side: t.to_side, to: Far::Planned { ghost: g }, to_side: t.side });
            }
        }
        // That a pole had no wire is worth knowing too, or it would get some when it is built.
        if !left.is_empty() || matches!(self.protos.entities[info.proto.idx()].data, EntityData::Pole { .. }) {
            self.combat.carried.insert(ghost, left);
        }
    }

    /// A ghost was built, or is gone (`NONE`).
    pub(crate) fn ghost_settled(&mut self, ghost: u32, built: EntityId) {
        let Some(c) = self.combat.carried.remove(&ghost) else { return };
        if built.is_some() {
            if c.mirrored && !self.is_mirrored(built) {
                let _ = self.mirror(built);
            }
            for s in c.settings {
                // What it cannot have any more, a recipe say that is not known here, it goes without.
                let _ = self.give_setting(built, s, NOBODY);
            }
        }
        if matches!(self.ents.locate(built), Some((Class::Pole, _))) {
            // It has found some to wire itself to, as a new one does; it is to have those it had.
            let found: Vec<_> = self.copper_ends(built).collect();
            for w in found {
                self.copper_wire(w.a, w.b, false, false);
                self.changed(w.b.0);
            }
        }
        for t in c.wires {
            match t.to {
                Far::Built { entity } if built.is_some() => {
                    let _ = self.lay_wire(t.wire, (built, t.side), (entity, t.to_side));
                }
                Far::Built { .. } => {}
                Far::Planned { ghost: other } => {
                    let Some(o) = self.combat.carried.get_mut(&other) else { continue };
                    if built.is_none() {
                        o.wires.retain(|x| x.to != Far::Planned { ghost });
                    }
                    for x in o.wires.iter_mut().filter(|x| x.to == Far::Planned { ghost }) {
                        x.to = Far::Built { entity: built };
                    }
                }
            }
        }
        if built.is_some() {
            self.changed(built);
        }
    }

    fn lay_wire(&mut self, wire: u8, a: WireEnd, b: WireEnd) -> Result<(), Reject> {
        match wire {
            0 if self.copper_wire(a, b, true, true) => {}
            0 => return Err(Reject::NotSupported),
            w => self.signal_wire(a, b, if w == 1 { Wire::Red } else { Wire::Green }, true, true)?,
        }
        self.changed(b.0);
        Ok(())
    }
}
