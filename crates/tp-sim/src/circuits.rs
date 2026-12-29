//! Signal wires in the world (DESIGN section 17): connectors, combinators and
//! the entities that write to or listen to a network.
//!
//! `tp_circuit` does the arithmetic. Here an entity with a connector has an
//! [`Attach`] row, made when it is first wired or given settings.
//!
//! # When things happen
//! `stage_circuits` runs late in tick `t`, after belts, machines and fluids:
//! 1. Combinators whose clock stopped or started turn off or on.
//! 2. World emitters are sampled as tick `t` left them, and only if something
//!    touched them: storage waits on its own inventory, an arm reports after
//!    its own step, the belt network names the readers whose belts changed.
//!    Cells are told when their grid's charge leaves the window in which its
//!    percentage is the same: one comparison per grid and kind of cell.
//! 3. The networks settle and combinators evaluate. What was sampled in 2 is
//!    visible at once; a combinator's output one tick later.
//! 4. Conditions that flipped are applied. Machines stop or are woken here and
//!    so act, or do not, from tick `t + 1`; so do belts, which are held where
//!    they stand. Power switches change topology, which is only allowed in
//!    stage 1, so they are listed and changed at the end of stage 1 of tick
//!    `t + 1`, before power moves. A switch thrown by hand changes in that same place.
//!
//! So a chest that fills in tick `t` stops an arm wired to it from tick
//! `t + 1`, and each combinator in between adds one tick.
//!
//! # Conditions
//! A setting counts only while its entity has a wire. A machine that stops is
//! not visited again until its condition flips: arms and idle machines get no
//! waiter, running ones move to the clock that stands still.

use crate::action::{ActionKind, Event, Reject};
use crate::circuit_belts::{BeltRead, Derived};
use crate::control::*;
use crate::entity::{Class, EntityInfo, WaitKind};
use crate::job::{ClockId, Follower};
use crate::proto::*;
use crate::signals::SignalKind;
use crate::tune;
use crate::world::World;
use std::collections::BTreeMap;
use tp_base::*;
use tp_circuit::*;
use tp_power::PoleId;

/// What a reader decides; panel messages count up from `MESSAGE`.
mod slot {
    pub const ENABLE: u8 = 0;
    pub const HAND_SIZE: u8 = 1;
    pub const FILTERS: u8 = 2;
    pub const SIDES: u8 = 4;
    /// At a train stop: what a train there waits for. --- rail ---
    pub const TRAIN: u8 = 7;
    pub const MESSAGE: u8 = 8;
}
const NOWHERE: u32 = u32::MAX;

state_struct! {
    /// The circuit side of one entity.
    #[derive(Clone, Debug)]
    pub(crate) struct Attach {
        pub id: EntityId,
        /// By wire end side; the second is `NONE` for most.
        pub conn: [ConnectorId; 2],
        pub control: Control,
        pub emitter: EmitterId,
        readers: Vec<(u8, ReaderId)>,
        /// Its condition holds, or it has none.
        pub on: bool,
        pub wired: bool,
        /// Listed in `Circ::dirty`.
        dirty: bool,
        /// An arm's hand when last sampled.
        hand: ItemStack,
        /// A tank's fluid, whole units and degrees.
        tank: (SignalId, (i32, i32)),
    }
}

state_struct! {
    /// Combinators, lamps, switches, speakers and panels.
    #[derive(Clone, Debug)]
    pub struct DeviceRow {
        pub id: EntityId,
        pub(crate) kind: u8,
        /// A lamp would shine, a speaker play, a switch is closed.
        pub(crate) lit: bool,
        /// Message a panel shows, 255 for none.
        shown: u8,
        pub(crate) clock: ClockId,
        comb: CombinatorId,
        /// Left and right side of a switch.
        pub(crate) poles: [PoleId; 2],
        settings: DeviceSettings,
    }
}

state_struct! {
    pub struct Circ {
        pub(crate) net: Circuits,
        /// Row in `rows` by entity id.
        of: Vec<u32>,
        rows: Vec<Attach>,
        free: Vec<u32>,
        pub(crate) devices: Vec<DeviceRow>,
        /// By reader id, and by connector id.
        readers: Vec<(EntityId, u8)>,
        ends: Vec<WireEnd>,
        /// Emitters to sample.
        dirty: Vec<EntityId>,
        /// Entities whose new conditions have not been evaluated yet.
        news: Vec<EntityId>,
        /// Switches to change in stage 1.
        toggles: Vec<EntityId>,
        /// Belts that stand still, sorted.
        pub(crate) stopped: Vec<EntityId>,
        /// Belts that report what is on them.
        pub(crate) belts: BTreeMap<EntityId, BeltRead>,
        /// Cells that report their charge, sorted.
        pub(crate) cells: Vec<EntityId>,
        /// Entities that report what their logistic network holds, sorted.
        networks: Vec<EntityId>,
        /// Charges may have jumped because grids merged or split.
        pub(crate) regrid: bool,
        /// Devices put on another clock.
        pub(crate) moved: Vec<EntityId>,
        /// Whether each clock ran in the last tick.
        live: Vec<bool>,
        /// Whether lamps shine, by surface.
        dark: Vec<bool>,
        /// Splitter settings from before a wire took over: sides and filter.
        pub(crate) splitters: BTreeMap<EntityId, ((u8, u8), ItemId)>,
        pub(crate) derived: Derived,
    }
}

impl Attach {
    /// Whether splitter condition `k` holds.
    pub fn holds(&self, net: &Circuits, k: usize) -> bool {
        self.readers.iter().any(|r| r.0 == slot::SIDES + k as u8 && net.is_true(r.1))
    }
}

impl Circ {
    pub(crate) fn new(protos: &Prototypes, seed: u64) -> Circ {
        Circ {
            net: Circuits::new(seed, protos.signals.table(protos)),
            of: vec![],
            rows: vec![],
            free: vec![],
            devices: vec![],
            readers: vec![],
            ends: vec![],
            dirty: vec![],
            news: vec![],
            toggles: vec![],
            stopped: vec![],
            belts: BTreeMap::new(),
            cells: vec![],
            networks: vec![],
            regrid: false,
            moved: vec![],
            live: vec![],
            dark: vec![],
            splitters: BTreeMap::new(),
            derived: Derived::default(),
        }
    }
    #[inline]
    pub(crate) fn row(&self, id: EntityId) -> Option<&Attach> {
        self.of.get(id.idx()).filter(|r| **r != NOWHERE).map(|&r| &self.rows[r as usize])
    }
    fn row_mut(&mut self, id: EntityId) -> Option<&mut Attach> {
        self.of.get(id.idx()).filter(|r| **r != NOWHERE).map(|&r| &mut self.rows[r as usize])
    }
    /// Sample this entity's emitter, if it has one, in the next circuit stage.
    #[inline]
    pub(crate) fn touch(&mut self, id: EntityId) {
        if let Some(a) = self.row_mut(id) {
            if a.emitter.is_some() && !a.dirty {
                a.dirty = true;
                self.dirty.push(id);
            }
        }
    }
    fn is_wired(&self, a: &Attach) -> bool {
        [Wire::Red, Wire::Green].iter().any(|&w| self.net.network(a.conn[0], w).is_some())
    }
}

fn default_params(kind: u8) -> Params {
    match kind {
        device::CONSTANT => Params::Constant { enabled: true, sections: vec![] },
        device::ARITHMETIC => Params::Arithmetic {
            first: Operand::default(),
            op: Op::Mul,
            second: Operand::default(),
            output: SignalId::NONE,
        },
        device::DECIDER => Params::Decider { conditions: vec![], outputs: vec![], else_outputs: vec![] },
        _ => Params::Selector(Selector::default()),
    }
}
fn kind_of(p: &Params) -> u8 {
    match p {
        Params::Constant { .. } => device::CONSTANT,
        Params::Arithmetic { .. } => device::ARITHMETIC,
        Params::Decider { .. } => device::DECIDER,
        Params::Selector(_) => device::SELECTOR,
    }
}
fn default_settings(kind: u8) -> DeviceSettings {
    match kind {
        device::LAMP => DeviceSettings::Lamp { always_on: false, coloured: false, mode: 0, colour: 0xFF_FFFF },
        device::SWITCH => DeviceSettings::Switch { closed: true },
        device::PANEL => DeviceSettings::Panel { always_show: false, on_map: false, messages: vec![] },
        device::SPEAKER => DeviceSettings::Speaker {
            instrument: 0,
            note: 0,
            pitched: false,
            stop: false,
            polyphony: false,
            volume: BP as u16,
            volume_from: SignalId::NONE,
            reach: 0,
            alert: false,
            on_map: false,
            icon: SignalId::NONE,
            text: String::new(),
        },
        _ => DeviceSettings::None {},
    }
}

/// Every signal a combinator's settings name.
fn params_signals(p: &Params, mut f: impl FnMut(SignalId)) {
    let mut both = |c: &Condition| {
        f(c.first.signal);
        f(c.second.signal);
    };
    match p {
        Params::Constant { sections, .. } => sections.iter().flat_map(|s| &s.values).for_each(|v| f(v.0)),
        Params::Arithmetic { first, second, output, .. } => [first.signal, second.signal, *output].into_iter().for_each(f),
        Params::Decider { conditions, outputs, else_outputs } => {
            conditions.iter().for_each(|c| both(&c.test));
            outputs.iter().chain(else_outputs).for_each(|o| f(o.signal));
        }
        Params::Selector(s) => match *s {
            Selector::Select { index, .. } => f(index.signal),
            Selector::Count { output } => f(output),
            Selector::QualityTransfer { target, .. } => f(target),
            Selector::Time { game_tick, day_tick, day_length } => [game_tick, day_tick, day_length].into_iter().for_each(f),
            _ => {}
        },
    }
}

impl World {
    // --- connectors -----------------------------------------------------------

    fn device_row(&self, id: EntityId) -> Option<usize> {
        match self.ents.locate(id)? {
            (Class::Device, i) => Some(i),
            _ => None,
        }
    }

    /// How many connectors an entity can have.
    fn wire_sides(&self, id: EntityId) -> u8 {
        let Some((class, i)) = self.ents.locate(id) else { return 0 };
        let info = self.ents.info(id).expect("just located");
        match (&self.protos.entities[info.proto.idx()].data, class) {
            (EntityData::Belt { kind: 1, .. }, _) | (_, Class::Lab) => 0,
            (_, Class::Track | Class::Stock) => 0, // --- rail ---
            (_, Class::Nest | Class::Tree) => 0,   // --- combat ---
            (EntityData::Accumulator { .. }, _) => 1,
            (_, Class::Source) => 0,
            (_, Class::Device) => 1 + (device::ARITHMETIC..=device::SELECTOR).contains(&self.circ.devices[i].kind) as u8,
            _ => 1,
        }
    }

    /// The row of an entity that can be wired, made if need be.
    fn attach(&mut self, id: EntityId) -> Result<&mut Attach, Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        if self.circ.row(id).is_none() {
            if self.wire_sides(id) == 0 {
                return Err(Reject::NotSupported);
            }
            let conn = [self.circ.net.add_connector(), ConnectorId::NONE];
            self.attach_at(id, conn);
        }
        Ok(self.circ.row_mut(id).expect("just made"))
    }
    fn attach_at(&mut self, id: EntityId, conn: [ConnectorId; 2]) {
        let row = Attach {
            id,
            conn,
            control: Control::default(),
            emitter: EmitterId::NONE,
            readers: vec![],
            on: true,
            wired: false,
            dirty: false,
            hand: ItemStack::EMPTY,
            tank: (SignalId::NONE, (0, 0)),
        };
        let c = &mut self.circ;
        let r = match c.free.pop() {
            Some(r) => {
                c.rows[r as usize] = row;
                r
            }
            None => {
                c.rows.push(row);
                c.rows.len() as u32 - 1
            }
        };
        if c.of.len() <= id.idx() {
            c.of.resize(id.idx() + 1, NOWHERE);
        }
        c.of[id.idx()] = r;
        for (side, k) in conn.into_iter().enumerate().filter(|k| k.1.is_some()) {
            if c.ends.len() <= k.idx() {
                c.ends.resize(k.idx() + 1, (EntityId::NONE, 0));
            }
            c.ends[k.idx()] = (id, side as u8);
        }
    }

    /// The connector at a wire end, if the entity has been wired or set up.
    pub fn connector(&self, (id, side): WireEnd) -> Option<ConnectorId> {
        self.circ.row(id)?.conn.get(side as usize).copied().filter(|c| c.is_some())
    }

    fn wire_reach(&self, id: EntityId) -> i32 {
        let info = self.ents.info(id).expect("checked by the caller");
        match self.protos.entities[info.proto.idx()].data {
            EntityData::Pole { .. } => self.protos.pole_reach(info.proto, info.quality).0,
            EntityData::Device { reach, .. } => reach,
            _ => tune::CIRCUIT_REACH,
        }
    }
    /// Whether a wire of either kind may be put between two entities: from the
    /// middle of one pole to that of another, else between the edges of their
    /// tiles. Measured for thirteen kinds, at every place; only an inserter is a
    /// tenth of a tile smaller there than here.
    pub(crate) fn within_reach(&self, a: EntityId, b: EntityId) -> bool {
        let (Some(p), Some(q)) = (self.ents.info(a), self.ents.info(b)) else { return false };
        let (mut dx, mut dy) = ((p.pos.x - q.pos.x).abs() as i64, (p.pos.y - q.pos.y).abs() as i64);
        if self.pole_of(a).is_none() || self.pole_of(b).is_none() {
            let (r, s) = (self.rect(p), self.rect(q));
            dx = ((r.x0 - s.x0 - s.w).max(s.x0 - r.x0 - r.w).max(0) * FX) as i64;
            dy = ((r.y0 - s.y0 - s.h).max(s.y0 - r.y0 - r.h).max(0) * FX) as i64;
        }
        let reach = self.wire_reach(a).min(self.wire_reach(b)) as i64;
        dx * dx + dy * dy <= reach * reach
    }

    /// Add or cut a signal wire. Doing what is done already is fine.
    pub(crate) fn signal_wire(&mut self, a: WireEnd, b: WireEnd, wire: Wire, on: bool, check: bool) -> Result<(), Reject> {
        self.attach(a.0)?;
        self.attach(b.0)?;
        let (Some(ca), Some(cb)) = (self.connector(a), self.connector(b)) else { return Err(Reject::NotSupported) };
        let same = |e: WireEnd| self.ents.info(e.0).map(|i| i.surface);
        if ca == cb || same(a) != same(b) || (on && check && !self.within_reach(a.0, b.0)) {
            return Err(Reject::NotSupported);
        }
        if on {
            self.circ.net.connect(ca, cb, wire);
        } else {
            self.circ.net.disconnect(ca, cb, wire);
        }
        for id in [a.0, b.0] {
            let row = self.circ.row(id).expect("attached above");
            if self.circ.is_wired(row) != row.wired {
                self.sync_control(id);
            }
        }
        Ok(())
    }

    /// The entity is about to go: take it off all wires.
    pub(crate) fn circuit_remove(&mut self, id: EntityId) {
        self.circ.splitters.remove(&id);
        self.circ.stopped.retain(|e| *e != id);
        let Some(row) = self.circ.row(id).cloned() else { return };
        let near: Vec<EntityId> = self.wire_ends(id).map(|w| w.b.0).filter(|e| *e != id).collect();
        self.belt_reads(id, false);
        self.cell_reads(id, false);
        self.network_reads(id, false);
        let c = &mut self.circ;
        match self.ents.locate(id) {
            Some((Class::Device, i)) if c.devices[i].comb.is_some() => c.net.remove_combinator(c.devices[i].comb),
            _ => c.net.remove_connector(row.conn[0]),
        }
        let r = std::mem::replace(&mut c.of[id.idx()], NOWHERE);
        c.free.push(r);
        // Whoever loses its last wire is on its own again.
        for e in near {
            let row = self.circ.row(e).expect("wired");
            if self.circ.is_wired(row) != row.wired {
                self.sync_control(e);
            }
        }
    }

    // --- settings ---------------------------------------------------------------

    /// Bring readers and emitter in line with the settings and the wires.
    fn sync_control(&mut self, id: EntityId) {
        let row = self.circ.row(id).expect("attached").clone();
        let c = &mut self.circ;
        for (_, r) in row.readers {
            c.net.remove_reader(r);
        }
        if row.emitter.is_some() {
            c.net.remove_emitter(row.emitter);
        }
        let (ctl, at) = (&row.control, row.conn[0]);
        let wired = c.is_wired(c.row(id).expect("attached"));
        let class = self.ents.locate(id).expect("attached").0;
        let mut readers = vec![];
        let mut emitter = EmitterId::NONE;
        if wired {
            let mut test = |s: u8, k: &Condition| readers.push((s, c.net.add_condition(at, k.within(ctl.input))));
            if ctl.gated {
                test(slot::ENABLE, &ctl.when);
            }
            if ctl.sets & (set::IN_SIDE | set::OUT_SIDE) != 0 {
                ctl.sides.iter().take(4).enumerate().for_each(|(k, s)| test(slot::SIDES + k as u8, s));
            }
            if let Some((Class::Device, i)) = self.ents.locate(id) {
                if let DeviceSettings::Panel { messages, .. } = &c.devices[i].settings {
                    for (k, m) in messages.iter().take((u8::MAX - slot::MESSAGE) as usize).enumerate() {
                        test(slot::MESSAGE + k as u8, &m.when);
                    }
                }
            }
            if class == Class::Inserter && ctl.sets & set::HAND_SIZE != 0 && ctl.signals[0].is_plain() {
                readers.push((slot::HAND_SIZE, c.net.watch_signal(at, ctl.input, ctl.signals[0])));
            }
            if class == Class::Inserter && ctl.sets & set::FILTERS != 0 {
                readers.push((slot::FILTERS, c.net.watch_all(at, ctl.input)));
            }
            let reads = read::CONTENTS | read::PULSE | read::EMPTY_SLOTS | read::TEMPERATURE | read::NETWORK;
            let port = class == Class::Roboport && ctl.reads & read::NETWORK != 0;
            if port || ctl.reads & reads != 0 && matches!(class, Class::Chest | Class::Belt | Class::Inserter | Class::Source | Class::Inert | Class::Pipe | Class::Gate) {
                emitter = c.net.add_emitter(at, ctl.output);
            }
        }
        for &(s, r) in &readers {
            if c.readers.len() <= r.idx() {
                c.readers.resize(r.idx() + 1, (EntityId::NONE, 0));
            }
            c.readers[r.idx()] = (id, s);
        }
        let evaluate = !readers.is_empty();
        let a = c.row_mut(id).expect("attached");
        let gated = wired && a.control.gated;
        (a.wired, a.readers, a.emitter) = (wired, readers, emitter);
        c.touch(id);
        if evaluate {
            // Until the network has been asked, all stays as it is.
            c.news.push(id);
        }
        self.belt_reads(id, class == Class::Belt && emitter.is_some());
        self.cell_reads(id, class == Class::Source && emitter.is_some());
        self.network_reads(id, emitter.is_some() && row.control.reads & read::NETWORK != 0);
        if !gated {
            self.set_running(id, true);
        }
        if let Some(i) = self.inserter_row(id) {
            self.inserter_watch_hand(i, emitter.is_some());
            if !(wired && row.control.sets & set::HAND_SIZE != 0) {
                self.inserter_circuit_size(i, 0);
            }
            if !(wired && row.control.sets & set::FILTERS != 0) {
                self.inserter_release_filters(i);
            }
        }
        self.tank_watch(id); // --- fluids ---
        if class == Class::Device {
            self.device_update(id);
        }
        if class == Class::TrainStop {
            self.stop_rewired(id, false); // --- rail ---
        }
        if class == Class::Chest {
            self.hub_rewired(id); // --- space ---
        }
        if class == Class::Belt && !wired {
            self.splitter_sides(id);
        }
        if class == Class::Gate && !gated {
            self.combat_told(id); // --- combat ---
        }
    }

    pub(crate) fn set_control(&mut self, id: EntityId, control: Control) -> Result<(), Reject> {
        let s = &self.protos.signals;
        let known = |c: &Condition| s.is_known(c.first.signal) && s.is_known(c.second.signal);
        if !(known(&control.when) && control.sides.iter().all(known) && control.signals.iter().all(|x| s.is_known(*x))) {
            return Err(Reject::BadPrototype);
        }
        self.attach(id)?;
        if self.device_row(id).is_some_and(|i| self.circ.devices[i].comb.is_some()) {
            return Err(Reject::NotSupported);
        }
        self.circ.row_mut(id).expect("attached").control = control;
        self.sync_control(id);
        Ok(())
    }

    pub(crate) fn set_combinator(&mut self, id: EntityId, p: Params) -> Result<(), Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let mut known = true;
        params_signals(&p, |s| known &= self.protos.signals.is_known(s));
        if !known {
            return Err(Reject::BadPrototype);
        }
        let i = self.device_row(id).ok_or(Reject::NotSupported)?;
        let d = &self.circ.devices[i];
        if d.comb.is_none() || kind_of(&p) != d.kind {
            return Err(Reject::NotSupported);
        }
        let comb = d.comb;
        self.circ.net.set_params(comb, p);
        Ok(())
    }

    pub(crate) fn set_device(&mut self, id: EntityId, s: DeviceSettings) -> Result<(), Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let i = self.device_row(id).ok_or(Reject::NotSupported)?;
        let d = &mut self.circ.devices[i];
        if std::mem::discriminant(&s) != std::mem::discriminant(&d.settings) {
            return Err(Reject::NotSupported);
        }
        d.settings = s;
        self.attach(id)?;
        self.sync_control(id);
        Ok(())
    }

    /// The circuit part of `World::apply`.
    pub(crate) fn apply_circuit(&mut self, kind: ActionKind) -> Result<(), Reject> {
        let colour = |green: bool| if green { Wire::Green } else { Wire::Red };
        match kind {
            ActionKind::WireSignal { a, b, green, on } => {
                self.signal_wire(a, b, colour(green), on, true)?;
                self.changed(a.0);
                self.changed(b.0);
            }
            ActionKind::WireCopper { a, b, on } => {
                if !self.copper_wire(a, b, on, true) {
                    return Err(Reject::NotSupported);
                }
                self.changed(a.0);
                self.changed(b.0);
            }
            ActionKind::SetControl { entity, control } => {
                self.set_control(entity, control)?;
                self.changed(entity);
            }
            ActionKind::SetCombinator { entity, params } => {
                self.set_combinator(entity, params)?;
                self.changed(entity);
            }
            ActionKind::SetDevice { entity, settings } => {
                self.set_device(entity, settings)?;
                self.changed(entity);
            }
            ActionKind::SetFiltering { entity, on } => {
                self.inserter_filtering(entity, on)?;
                self.changed(entity);
            }
            _ => return Err(Reject::NotSupported),
        }
        Ok(())
    }

    // --- devices ------------------------------------------------------------------

    pub(crate) fn device_insert(&mut self, id: EntityId, info: &EntityInfo, kind: u8) {
        let mut row = DeviceRow {
            id,
            kind,
            lit: false,
            shown: u8::MAX,
            clock: ClockId::WORLD,
            comb: CombinatorId::NONE,
            poles: [PoleId::NONE; 2],
            settings: default_settings(kind),
        };
        if kind <= device::SELECTOR {
            let net = &mut self.circ.net;
            row.comb = net.add_combinator(default_params(kind), info.surface);
            let (input, output) = (net.input(row.comb), net.output_connector(row.comb));
            self.attach_at(id, [input, if input == output { ConnectorId::NONE } else { output }]);
            self.circ.moved.push(id);
        }
        if kind == device::SWITCH {
            row.poles = self.add_switch_poles(id, info.surface);
        }
        self.circ.devices.push(row);
        self.device_update(id);
    }

    pub(crate) fn device_remove(&mut self, i: usize) {
        self.circ.devices.swap_remove(i);
        if let Some(m) = self.circ.devices.get(i) {
            self.ents.moved(m.id, i as u32);
        }
    }

    pub(crate) fn device_draw(&self, i: usize) -> u64 {
        let d = &self.circ.devices[i];
        let info = self.ents.info(d.id).expect("row without entity");
        let EntityData::Device { usage, source, .. } = self.protos.entities[info.proto.idx()].data else { return 0 };
        source.drain + if d.kind != device::LAMP || d.lit { usage } else { 0 }
    }

    /// Decide anew what a lamp, switch, speaker or panel does.
    fn device_update(&mut self, id: EntityId) {
        let Some(i) = self.device_row(id) else { return };
        let row = self.circ.row(id);
        let gated = row.is_some_and(|r| r.wired && r.control.gated);
        let on = row.is_none_or(|r| r.on);
        let surface = self.ents.info(id).expect("just located").surface;
        let d = &self.circ.devices[i];
        let lit = match &d.settings {
            DeviceSettings::Lamp { always_on, .. } if !gated => {
                *always_on || self.circ.dark.get(surface.idx()).copied().unwrap_or(false)
            }
            DeviceSettings::Switch { closed } if !gated => *closed,
            // Silent until something tells it to play.
            DeviceSettings::Speaker { .. } if !gated => false,
            DeviceSettings::None {} | DeviceSettings::Panel { .. } => false,
            _ => on,
        };
        if let DeviceSettings::Panel { messages, .. } = &d.settings {
            let holds = |k: usize| match row.and_then(|r| r.readers.iter().find(|x| x.0 == slot::MESSAGE + k as u8)) {
                Some(&(_, r)) => self.circ.net.is_true(r),
                None => false,
            };
            let show = messages.iter().enumerate().position(|(k, m)| m.when.first.signal.is_none() || holds(k));
            let show = show.map_or(u8::MAX, |k| k.min(254) as u8);
            if show != d.shown {
                self.circ.devices[i].shown = show;
                self.changed(id);
            }
        }
        if lit == self.circ.devices[i].lit {
            return;
        }
        self.circ.devices[i].lit = lit;
        match self.circ.devices[i].kind {
            device::LAMP => {
                let draw = self.device_draw(i);
                self.grid.set_draw(id, draw);
            }
            device::SWITCH => self.circ.toggles.push(id),
            device::SPEAKER => {
                let value = self.circ.row(id).map_or(0, |r| {
                    let first = r.control.when.first;
                    if first.signal.is_plain() { self.circ.net.value(r.conn[0], r.control.input, first.signal) } else { 0 }
                });
                self.events.push(Event::Speaker { entity: id, playing: lit, value });
            }
            _ => {}
        }
    }

    /// Lamps without a condition follow the sun. Nothing is visited except at
    /// the two moments a day when that changes.
    fn follow_sun(&mut self) {
        for k in 0..self.ents.surfaces_in_use().len() {
            let s = self.ents.surfaces_in_use()[k] as usize;
            let day = crate::Day { strength: 1 << 16, ..self.surfaces[s].day };
            let dark = day.sun(self.now) <= tune::LAMP_LIGHT;
            if self.circ.dark.len() <= s {
                self.circ.dark.resize(s + 1, false);
            }
            if self.circ.dark[s] == dark {
                continue;
            }
            self.circ.dark[s] = dark;
            for i in 0..self.circ.devices.len() {
                let d = &self.circ.devices[i];
                if d.kind == device::LAMP && self.ents.info(d.id).is_some_and(|e| e.surface.idx() == s) {
                    self.device_update(self.circ.devices[i].id);
                }
            }
        }
    }

    /// Combinators run while their clock does.
    fn follow_power(&mut self) {
        let mut changed = false;
        self.clocks.follow(Follower::Circuits, &mut self.circ.live, |step| step > 0, |old, new| changed |= old.unwrap_or(false) != new);
        let Circ { devices, live, net, moved, .. } = &mut self.circ;
        let mut set = |d: &DeviceRow| {
            if d.comb.is_some() {
                net.set_active(d.comb, live[d.clock.idx()]);
            }
        };
        if changed {
            devices.iter().for_each(set);
        } else {
            for id in moved.iter() {
                if let Some((Class::Device, i)) = self.ents.locate(*id) {
                    set(&devices[i]);
                }
            }
        }
        moved.clear();
    }

    // --- the stage ------------------------------------------------------------------

    pub(crate) fn stage_circuits(&mut self) {
        self.follow_power();
        self.follow_sun();
        self.read_belts();
        self.watch_cells();
        self.touch_network_readers();
        if !self.circ.dirty.is_empty() {
            let mut list = std::mem::take(&mut self.circ.dirty);
            self.times.sampled += list.len() as u64;
            list.iter().for_each(|&id| self.sample(id));
            list.clear();
            // Sampling may have asked for another look next tick.
            list.append(&mut self.circ.dirty);
            self.circ.dirty = list;
        }
        self.days.resize(self.surfaces.len(), Default::default());
        for &s in self.ents.surfaces_in_use() {
            let day = self.surfaces[s as usize].day;
            let part = day.time(self.now) as u64 * day.length as u64 / crate::surface::DAY_ONE as u64;
            self.days[s as usize] = tp_circuit::Day { tick: part as u32, length: day.length };
        }
        self.flips.clear();
        let changes = self.circ.net.tick(self.now, &self.days);
        // Both kinds only say where to look.
        self.flips.extend(changes.flips.iter().map(|f| f.0).chain(changes.values.iter().map(|v| v.0)));
        let w = self.circ.net.work();
        self.times.evaluated += (w.networks + w.combinators + w.readers) as u64;
        let flips = std::mem::take(&mut self.flips);
        for r in &flips {
            let (id, slot) = self.circ.readers[r.idx()];
            self.told(id, slot, *r);
        }
        self.flips = flips;
        if !self.circ.news.is_empty() {
            for id in std::mem::take(&mut self.circ.news) {
                let readers = self.circ.row(id).map_or(vec![], |r| r.readers.clone());
                readers.into_iter().for_each(|(slot, r)| self.told(id, slot, r));
            }
        }
    }

    /// A reader has something to say to its entity.
    fn told(&mut self, id: EntityId, s: u8, r: ReaderId) {
        match s {
            slot::ENABLE => {
                let on = self.circ.net.is_true(r);
                self.set_running(id, on);
                // --- combat --- (a gate without a condition is not held open)
                if let Some((Class::Gate, _)) = self.ents.locate(id) {
                    self.combat_told(id);
                }
            }
            slot::HAND_SIZE => {
                let n = self.circ.net.watched(r);
                if let Some(i) = self.inserter_row(id) {
                    self.inserter_circuit_size(i, n.clamp(0, 255) as u8);
                }
            }
            slot::FILTERS => {
                let (Some(i), Some(a)) = (self.inserter_row(id), self.circ.row(id)) else { return };
                let signals = &self.protos.signals;
                let items = self.circ.net.values(a.conn[0], a.control.input).filter(|v| v.1 > 0).filter_map(|v| {
                    let s = signals.decode(v.0).filter(|s| s.kind == SignalKind::Item)?;
                    Some((ItemId(s.index), s.quality))
                });
                let changed = self.inserters.circuit_filters(i, items);
                if changed {
                    self.ents.enqueue(id);
                }
            }
            slot::TRAIN => {
                self.stop_told(id); // --- rail ---
                self.hub_told(id); // --- space ---
            }
            s if s >= slot::MESSAGE => self.device_update(id),
            _ => self.splitter_sides(id),
        }
    }

    /// Start or stop an entity. What it does about it is its class's business.
    pub(crate) fn set_running(&mut self, id: EntityId, on: bool) {
        let Some(a) = self.circ.row_mut(id) else { return };
        if std::mem::replace(&mut a.on, on) == on {
            return;
        }
        match self.ents.locate(id) {
            Some((Class::Inserter, i)) => self.inserter_stop(i, !on),
            Some((Class::Crafter, i)) => self.crafter_stop(i, !on),
            Some((Class::Drill, i)) => self.drill_stop(i, !on),
            Some((Class::Pump, i)) => self.pump_run(i, on), // --- fluids ---
            Some((Class::Belt, _)) => self.belt_run(id, on),
            Some((Class::Device, _)) => self.device_update(id),
            Some((Class::TrainStop | Class::RailSignal, _)) => self.rail_run(id, on), // --- rail ---
            Some((Class::Turret, _)) => self.combat_told(id), // --- combat ---
            Some((Class::Collector, i)) => self.collector_refresh(i), // --- space ---
            _ => {}
        }
    }

    // --- rail ---
    /// A reader for a train at a stop, if that has wires.
    pub(crate) fn stop_condition(&mut self, stop: EntityId, when: &Condition) -> Option<ReaderId> {
        let at = self.circ.row(stop).filter(|a| a.wired)?.conn[0];
        let c = &mut self.circ;
        let r = c.net.add_condition(at, *when);
        if c.readers.len() <= r.idx() {
            c.readers.resize(r.idx() + 1, (EntityId::NONE, 0));
        }
        c.readers[r.idx()] = (stop, slot::TRAIN);
        Some(r)
    }

    /// End of stage 1: change the switches that were told to by the
    /// last circuit stage or by this tick's actions.
    pub(crate) fn apply_toggles(&mut self) {
        if self.circ.toggles.is_empty() {
            return;
        }
        for id in std::mem::take(&mut self.circ.toggles) {
            if let Some(i) = self.device_row(id) {
                let closed = self.circ.devices[i].lit;
                self.set_switch(i, closed);
                self.changed(id);
            }
        }
    }

    /// Put an emitter's present value on its wires.
    fn sample(&mut self, id: EntityId) {
        let Some(a) = self.circ.row_mut(id) else { return };
        a.dirty = false;
        let (reads, emitter, first) = (a.control.reads, a.emitter, a.control.signals[0]);
        let (hand, tank) = (a.hand, a.tank);
        if emitter.is_none() {
            return;
        }
        let mut out = std::mem::take(&mut self.entries);
        out.clear();
        let protos = self.protos.clone();
        let signals = &protos.signals;
        match self.ents.locate(id) {
            Some((Class::Chest, i)) => {
                let inv = self.chests[i].inv;
                let slots = self.inv.slots(inv);
                if reads & read::CONTENTS != 0 {
                    let full = slots.iter().filter(|s| s.count > 0);
                    out.extend(full.map(|s| (signals.item(s.item, s.quality), s.count as i32)));
                }
                if reads & read::EMPTY_SLOTS != 0 {
                    out.push((first, slots.iter().filter(|s| s.count == 0).count() as i32));
                }
                self.sleep_link(id, 0, inv, WaitKind::InvAdd);
                self.sleep_link(id, 1, inv, WaitKind::InvRemove);
                self.network_sample(id, reads, &mut out);
            }
            Some((Class::Roboport, _)) => self.network_sample(id, reads, &mut out),
            Some((Class::Inserter, i)) => {
                let now = self.inserter_hand(i);
                let mut show = now;
                if reads & read::PULSE != 0 {
                    let same = (now.item, now.quality) == (hand.item, hand.quality);
                    show.count = if same { now.count.saturating_sub(hand.count) } else { now.count };
                }
                if show.count > 0 {
                    out.push((signals.item(show.item, show.quality), show.count as i32));
                }
                self.circ.row_mut(id).expect("found above").hand = now;
                if reads & read::PULSE != 0 && show.count > 0 {
                    self.circ.touch(id);
                }
            }
            Some((Class::Source, _)) => {
                out.push((first, self.cell_reading(id).0));
            }
            Some((Class::Belt, _)) => self.belt_sample(id, reads, &mut out),
            // --- combat ---
            Some((Class::Gate, _)) => out.push((first, self.gate_is_open(id) as i32)),
            Some((Class::Inert | Class::Pipe, _)) => {
                let (fluid, (amount, degrees)) = tank;
                if fluid.is_some() {
                    if reads & read::CONTENTS != 0 {
                        out.push((fluid, amount));
                    }
                    if reads & read::TEMPERATURE != 0 {
                        out.push((first, degrees));
                    }
                }
            }
            _ => {}
        }
        self.circ.net.set_output(emitter, &out);
        self.entries = out;
    }

    // --- world-fix ---
    fn network_reads(&mut self, id: EntityId, on: bool) {
        let list = &mut self.circ.networks;
        match (list.binary_search(&id), on) {
            (Err(at), true) => list.insert(at, id),
            (Ok(at), false) => {
                list.remove(at);
            }
            _ => {}
        }
    }
    /// Have those that report a network's contents look again if it changed.
    pub(crate) fn touch_network_readers(&mut self) {
        let mut changed = std::mem::take(&mut self.net_news);
        let regrouped = self.robots.logi.drain_changed(|n| changed.push(n));
        if regrouped || !changed.is_empty() {
            for k in 0..self.circ.networks.len() {
                let id = self.circ.networks[k];
                if regrouped || self.logistic_network_of(id).is_some_and(|n| changed.contains(&n)) {
                    self.circ.touch(id);
                }
            }
        }
        changed.clear();
        self.net_news = changed;
    }
    fn network_sample(&self, id: EntityId, reads: u32, out: &mut Vec<Entry>) {
        let Some(n) = self.logistic_network_of(id).filter(|_| reads & read::NETWORK != 0) else { return };
        let signal = |k: tp_logi::Key| self.protos.signals.item(k.item(), k.quality());
        out.extend(self.robots.logi.supplies(n).map(|(k, v)| (signal(k), v.min(i32::MAX as u64) as i32)));
    }

    /// Let a combinator go on from an output it had.
    pub(crate) fn set_combinator_output(&mut self, id: EntityId, out: &[Entry]) {
        if let Some(d) = self.device_row(id).map(|i| &self.circ.devices[i]).filter(|d| d.comb.is_some()) {
            let e = self.circ.net.emitter(d.comb);
            self.circ.net.set_output(e, out);
        }
    }

    // --- seams --------------------------------------------------------------------------

    /// From the fluid stage: what a tank holds, in whole units and degrees.
    /// Call it when either changes; `FluidId::NONE` for an empty one.
    pub(crate) fn set_tank_reading(&mut self, id: EntityId, fluid: FluidId, amount: i32, degrees: i32) {
        let signal = if fluid.is_some() { self.protos.signals.fluid(fluid) } else { SignalId::NONE };
        if let Some(a) = self.circ.row_mut(id) {
            if a.tank != (signal, (amount, degrees)) {
                a.tank = (signal, (amount, degrees));
                self.circ.touch(id);
            }
        }
    }

    // --- views ----------------------------------------------------------------------------

    /// The networks themselves, to read.
    pub fn circuits(&self) -> &Circuits {
        &self.circ.net
    }
    /// Whether an entity's circuit condition lets it work. True without one.
    /// SEAM: classes to come ask this.
    pub fn circuit_enabled(&self, id: EntityId) -> bool {
        self.circ.row(id).is_none_or(|a| a.on)
    }
    /// Circuit settings, if any were ever made or a wire attached.
    pub fn control(&self, id: EntityId) -> Option<&Control> {
        self.circ.row(id).map(|a| &a.control)
    }
    /// The network on a wire end.
    pub fn signal_network(&self, end: WireEnd, wire: Wire) -> Option<tp_circuit::NetId> {
        self.circ.net.network(self.connector(end)?, wire)
    }
    /// All signals seen at a wire end from the chosen colours, in signal order.
    pub fn signals_at(&self, end: WireEnd, sel: Sel) -> impl Iterator<Item = Entry> + '_ {
        self.connector(end).into_iter().flat_map(move |c| self.circ.net.values(c, sel))
    }
    pub fn signal_at(&self, end: WireEnd, sel: Sel, signal: SignalId) -> i32 {
        self.connector(end).map_or(0, |c| self.circ.net.value(c, sel, signal))
    }
    pub fn combinator(&self, id: EntityId) -> Option<&Params> {
        let c = self.circ.devices[self.device_row(id)?].comb;
        c.is_some().then(|| self.circ.net.params(c))
    }
    /// What a combinator puts on its wires in the next tick.
    pub fn combinator_output(&self, id: EntityId) -> Option<&[Entry]> {
        let c = self.circ.devices[self.device_row(id)?].comb;
        c.is_some().then(|| self.circ.net.output(self.circ.net.emitter(c)))
    }
    pub fn device_settings(&self, id: EntityId) -> Option<&DeviceSettings> {
        self.device_row(id).map(|i| &self.circ.devices[i].settings)
    }
    /// Whether a device has power, or needs none.
    pub fn device_powered(&self, id: EntityId) -> bool {
        self.device_row(id).is_some_and(|i| self.clocks.step(self.circ.devices[i].clock) > 0)
    }
    /// Colour of a lamp that shines, `0xRRGGBB`.
    pub fn lamp(&self, id: EntityId) -> Option<u32> {
        let d = &self.circ.devices[self.device_row(id)?];
        let DeviceSettings::Lamp { coloured, mode, colour, .. } = d.settings else { return None };
        if !d.lit || !self.device_powered(id) {
            return None;
        }
        let Some(a) = self.circ.row(id).filter(|a| coloured && a.wired) else { return Some(colour) };
        let value = |s: SignalId| if s.is_plain() { self.circ.net.value(a.conn[0], a.control.input, s) } else { 0 };
        let s = a.control.signals;
        Some(match mode {
            colour_mode::PARTS => s[..3].iter().fold(0, |c, s| c << 8 | value(*s).clamp(0, 255) as u32),
            colour_mode::PACKED => value(s[3]) as u32 & 0xFF_FFFF,
            _ => self.protos.signals.colours().find(|c| value(c.0) > 0).map_or(colour, |c| c.1),
        })
    }
    /// Whether a power switch is closed.
    pub fn switch_closed(&self, id: EntityId) -> Option<bool> {
        self.device_row(id).filter(|&i| self.circ.devices[i].kind == device::SWITCH).map(|i| self.circ.devices[i].lit)
    }
    /// Whether a speaker plays.
    pub fn speaker_playing(&self, id: EntityId) -> bool {
        let playing = |i: usize| self.circ.devices[i].kind == device::SPEAKER && self.circ.devices[i].lit;
        self.device_row(id).is_some_and(playing) && self.device_powered(id)
    }
    /// The message a display panel shows.
    pub fn panel_message(&self, id: EntityId) -> Option<&PanelMessage> {
        let d = &self.circ.devices[self.device_row(id)?];
        let DeviceSettings::Panel { messages, .. } = &d.settings else { return None };
        messages.get(d.shown as usize).filter(|_| d.shown != u8::MAX)
    }

    /// Signal wires of one entity, seen from it.
    pub fn wire_ends(&self, id: EntityId) -> impl Iterator<Item = WireLine> + '_ {
        let row = self.circ.row(id);
        let conns = row.into_iter().flat_map(|r| r.conn).enumerate().filter(|c| c.1.is_some());
        conns.flat_map(move |(side, c)| {
            [Wire::Red, Wire::Green].into_iter().flat_map(move |w| {
                let a = (id, side as u8);
                self.circ.net.wires(c, w).map(move |o| WireLine { a, b: self.circ.ends[o.idx()], colour: Some(w) })
            })
        })
    }

    /// Wires with an end in `r`, copper ones too, each once.
    pub fn visit_wires(&self, s: SurfaceId, r: crate::surface::TileRect, mut f: impl FnMut(WireLine)) {
        let inside = |id: EntityId| {
            self.ents.info(id).is_some_and(|i| {
                let e = self.rect(i);
                e.x0 < r.x0 + r.w && r.x0 < e.x0 + e.w && e.y0 < r.y0 + r.h && r.y0 < e.y0 + e.h
            })
        };
        self.visit(s, r, |id, _, _| {
            // One both of whose ends are inside is seen twice.
            self.wire_ends(id).chain(self.copper_ends(id)).for_each(|w| {
                if w.a < w.b || !inside(w.b.0) {
                    f(w);
                }
            });
        });
    }
}
