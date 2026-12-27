//! Circuit settings: what a player or an importer gives an entity. Plain data;
//! `circuits.rs` acts on it.

use crate::snap::Snap;
use tp_base::*;
use tp_circuit::{CombinatorId, Condition, ConnectorId, EmitterId, Params, ReaderId, Sel, SignalId, Wire};

ids!(SignalId, ConnectorId, EmitterId, CombinatorId, ReaderId);
foreign!(Params, Condition, Sel, tp_circuit::Circuits);

/// Bits of [`Control::reads`]: what an entity puts on its wires.
pub mod read {
    /// Contents of storage or a tank, of a belt, or of a hand; or a cell's
    /// charge.
    pub const CONTENTS: u32 = 1;
    /// Belts and hands: only what arrived, for one tick.
    pub const PULSE: u32 = 1 << 1;
    /// Belts: the whole run up to the next junction instead of one piece.
    pub const WHOLE_BELT: u32 = 1 << 2;
    /// Storage: the number of empty slots, as `signals[0]`.
    pub const EMPTY_SLOTS: u32 = 1 << 3;
    /// Tanks: the temperature, as `signals[0]`.
    pub const TEMPERATURE: u32 = 1 << 4;
    // --- world-fix ---
    /// Roboports and logistic chests: what their network can supply.
    pub const NETWORK: u32 = 1 << 12;
    // Kept, but not acted on yet; see `UNREAD`.
    /// Machines: count what is being made into the contents.
    pub const IN_CRAFTING: u32 = 1 << 5;
    pub const FUEL: u32 = 1 << 6;
    pub const INGREDIENTS: u32 = 1 << 7;
    /// A pulse of `signals[0]` when a craft is finished.
    pub const FINISHED: u32 = 1 << 8;
    /// `signals[1]` while at work.
    pub const WORKING: u32 = 1 << 9;
    /// Drills: ore left, of the drill or with `PATCH` of the whole field.
    pub const RESOURCES: u32 = 1 << 10;
    pub const PATCH: u32 = 1 << 11;
}
/// Bits of [`Control::sets`]: what an entity takes from its wires.
pub mod set {
    /// Arms: the filters.
    pub const FILTERS: u8 = 1;
    /// Arms: the hand size, from `signals[0]`.
    pub const HAND_SIZE: u8 = 1 << 1;
    /// Splitters: the priority side, from `sides[0..2]` and `sides[2..4]`.
    pub const IN_SIDE: u8 = 1 << 2;
    pub const OUT_SIDE: u8 = 1 << 3;
    /// Kept, but not acted on yet.
    pub const RECIPE: u8 = 1 << 4;
    pub const REQUESTS: u8 = 1 << 5;
}

state_struct! {
    /// How an entity that is no combinator reads and writes its wires.
    #[derive(Clone, Debug, Default, PartialEq)]
    pub struct Control {
        /// It works only while `when` is true.
        pub gated: bool,
        pub when: Condition,
        /// Wires it listens to and wires it writes to.
        pub input: Sel,
        pub output: Sel,
        /// See [`read`] and [`set`].
        pub reads: u32,
        pub sets: u8,
        /// Meaning by class: a cell's charge, a tank's temperature or a chest's
        /// empty slots at 0; an arm's hand size at 0; a lamp's red, green, blue
        /// and packed colour.
        pub signals: [SignalId; 4],
        /// Splitters: left in, right in, left out, right out. Else empty.
        pub sides: Vec<Condition>,
    }
}

/// Values of `DeviceSettings::Lamp::mode`.
pub mod colour_mode {
    /// The first colour signal present, in display order.
    pub const NAMED: u8 = 0;
    /// Red, green and blue in 0..=255 from `Control::signals[0..3]`.
    pub const PARTS: u8 = 1;
    /// `0xRRGGBB` in `Control::signals[3]`.
    pub const PACKED: u8 = 2;
}

state_struct! {
    #[derive(Clone, Debug, Default, PartialEq)]
    pub struct PanelMessage {
        /// A blank first signal means always.
        pub when: Condition,
        pub icon: SignalId,
        pub text: String,
    }
}

state_enum! {
    /// Settings of a circuit device besides its [`Control`].
    #[derive(Clone, Debug, PartialEq)]
    pub enum DeviceSettings {
        0 => None {},
        /// `colour` is `0xRRGGBB`, shown when no signal colours it.
        1 => Lamp { always_on: bool, coloured: bool, mode: u8, colour: u32 },
        /// `reach`: 0 near it, 1 its surface, 2 everywhere. `volume` in basis
        /// points, or the value of `volume_from` in percent if that is set. With
        /// `pitched` the signal's value picks the note.
        2 => Speaker {
            instrument: u16, note: u16, pitched: bool, stop: bool, polyphony: bool, volume: u16,
            volume_from: SignalId, reach: u8, alert: bool, on_map: bool, icon: SignalId, text: String
        },
        3 => Panel { always_show: bool, on_map: bool, messages: Vec<PanelMessage> },
        /// The handle, which counts while no wire controls the switch.
        4 => Switch { closed: bool },
    }
}

/// One end of a wire: an entity and which of its connectors. Side 1 is a
/// combinator's output or the right side of a power switch; all else is 0.
pub type WireEnd = (EntityId, u8);

/// A wire to be drawn.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct WireLine {
    pub a: WireEnd,
    pub b: WireEnd,
    /// `None` for copper.
    pub colour: Option<Wire>,
}

/// Kinds of `EntityData::Device`.
pub mod device {
    pub const CONSTANT: u8 = 0;
    pub const ARITHMETIC: u8 = 1;
    pub const DECIDER: u8 = 2;
    pub const SELECTOR: u8 = 3;
    pub const LAMP: u8 = 4;
    pub const SWITCH: u8 = 5;
    pub const SPEAKER: u8 = 6;
    pub const PANEL: u8 = 7;
}
