//! Schedules as they cross the boundary: stations by name, everything else by
//! id. The rail crate gets them with names interned.

use crate::rail::Rails;
use tp_base::*;
use tp_rail as tr;
use tp_rail::{Cmp, Cond, NameId, PieceId, Target};

state_enum! {
    #[derive(Clone, Debug, PartialEq)]
    pub enum WaitCond {
        /// Ticks since arrival, and ticks since cargo last moved.
        0 => Time { ticks: u32 },
        1 => Inactivity { ticks: u32 },
        2 => FullOrNoPath {},
        3 => StopFull { name: String },
        4 => StopNotFull { name: String },
        5 => AtStop { name: String },
        6 => NotAtStop { name: String },
        /// Every cargo and fluid wagon is.
        7 => Full {},
        8 => Empty {},
        9 => NotEmpty {},
        /// `cmp` counts `<`, `<=`, `=`, `>=`, `>`, `!=` from 0.
        10 => Items { item: ItemId, quality: QualityId, cmp: u8, count: i32 },
        /// Whole units.
        11 => Fluid { fluid: FluidId, cmp: u8, count: i32 },
        12 => FuelAll { item: ItemId, quality: QualityId, cmp: u8, count: i32 },
        13 => FuelAny { item: ItemId, quality: QualityId, cmp: u8, count: i32 },
        14 => FuelFull {},
        15 => Passenger {},
        16 => NoPassenger {},
        17 => RobotsIdle {},
        18 => Damage { amount: u32 },
        /// On the wires of the stop. Does not hold at one without wires.
        19 => Circuit { when: tp_circuit::Condition },
    }
}
state_struct! {
    /// `or` starts a new group; "and" binds tighter.
    #[derive(Clone, Debug, PartialEq)]
    pub struct WaitFor { pub or: bool, pub cond: WaitCond }
}
state_struct! {
    #[derive(Clone, Debug, Default, PartialEq)]
    pub struct TrainRecord {
        /// Any stop of that name, unless `rail` names a piece of track to go to.
        pub station: String,
        pub rail: EntityId,
        pub wait: Vec<WaitFor>,
        /// Dropped once visited.
        pub temporary: bool,
        pub by_interrupt: bool,
    }
}
state_struct! {
    #[derive(Clone, Debug, PartialEq)]
    pub struct TrainInterrupt {
        pub name: String,
        pub when: Vec<WaitFor>,
        pub targets: Vec<TrainRecord>,
        pub inside_interrupt: bool,
    }
}
state_struct! {
    #[derive(Clone, Debug, Default, PartialEq)]
    pub struct TrainSchedule {
        pub records: Vec<TrainRecord>,
        pub interrupts: Vec<TrainInterrupt>,
    }
}
impl TrainRecord {
    pub fn stop(name: &str, wait: Vec<WaitFor>) -> TrainRecord {
        TrainRecord { station: name.into(), rail: EntityId::NONE, wait, ..Default::default() }
    }
}
impl WaitFor {
    pub fn and(cond: WaitCond) -> WaitFor {
        WaitFor { or: false, cond }
    }
    pub fn or(cond: WaitCond) -> WaitFor {
        WaitFor { or: true, cond }
    }
}

const CMPS: [Cmp; 6] = [Cmp::Lt, Cmp::Le, Cmp::Eq, Cmp::Ge, Cmp::Gt, Cmp::Ne];

impl Rails {
    /// `None` if it names a comparison or a piece that does not exist.
    pub(crate) fn intern(&mut self, s: &TrainSchedule, piece: impl Fn(EntityId) -> Option<PieceId>) -> Option<tr::Schedule> {
        let piece = &piece;
        Some(tr::Schedule {
            records: s.records.iter().map(|r| self.record(r, piece)).collect::<Option<_>>()?,
            interrupts: s
                .interrupts
                .iter()
                .map(|i| {
                    Some(tr::Interrupt {
                        name: self.name(&i.name),
                        when: self.waits(&i.when)?,
                        targets: i.targets.iter().map(|r| self.record(r, piece)).collect::<Option<_>>()?,
                        inside_interrupt: i.inside_interrupt,
                    })
                })
                .collect::<Option<_>>()?,
        })
    }

    fn condition(&mut self, c: &tp_circuit::Condition) -> u32 {
        let at = self.conditions.iter().position(|k| k == c);
        at.unwrap_or_else(|| {
            self.conditions.push(*c);
            self.conditions.len() - 1
        }) as u32
    }

    fn record(&mut self, r: &TrainRecord, piece: &impl Fn(EntityId) -> Option<PieceId>) -> Option<tr::Record> {
        let target = match r.rail {
            e if e.is_none() => Target::Stop(self.name(&r.station)),
            e => Target::Track { piece: piece(e)?, dir: None },
        };
        Some(tr::Record { target, wait: self.waits(&r.wait)?, temporary: r.temporary, by_interrupt: r.by_interrupt })
    }

    fn waits(&mut self, list: &[WaitFor]) -> Option<Vec<tr::Wait>> {
        list.iter().map(|w| Some(tr::Wait { or: w.or, cond: self.cond(&w.cond)? })).collect()
    }

    fn cond(&mut self, c: &WaitCond) -> Option<Cond> {
        let cmp = |c: u8| CMPS.get(c as usize).copied();
        Some(match c {
            WaitCond::Time { ticks } => Cond::Time(*ticks),
            WaitCond::Inactivity { ticks } => Cond::Inactivity(*ticks),
            WaitCond::FullOrNoPath {} => Cond::FullOrNoPath,
            WaitCond::StopFull { name } => Cond::StopFull(self.name(name)),
            WaitCond::StopNotFull { name } => Cond::StopNotFull(self.name(name)),
            WaitCond::AtStop { name } => Cond::AtStop(self.name(name)),
            WaitCond::NotAtStop { name } => Cond::NotAtStop(self.name(name)),
            WaitCond::Full {} => Cond::Full,
            WaitCond::Empty {} => Cond::Empty,
            WaitCond::NotEmpty {} => Cond::NotEmpty,
            &WaitCond::Items { item, quality, cmp: c, count } => Cond::Items { item, quality, cmp: cmp(c)?, count },
            &WaitCond::Fluid { fluid, cmp: c, count } => Cond::Fluid { fluid, cmp: cmp(c)?, count },
            &WaitCond::FuelAll { item, quality, cmp: c, count } => Cond::FuelAll { item, quality, cmp: cmp(c)?, count },
            &WaitCond::FuelAny { item, quality, cmp: c, count } => Cond::FuelAny { item, quality, cmp: cmp(c)?, count },
            WaitCond::FuelFull {} => Cond::FuelFull,
            WaitCond::Passenger {} => Cond::Passenger,
            WaitCond::NoPassenger {} => Cond::NoPassenger,
            WaitCond::RobotsIdle {} => Cond::RobotsIdle,
            WaitCond::Damage { amount } => Cond::Damage(*amount),
            WaitCond::Circuit { when } => Cond::Circuit(self.condition(when)),
        })
    }

    // --- and back, for the GUI ---

    pub(crate) fn extern_schedule(&self, s: &tr::Schedule, entity: impl Fn(PieceId) -> EntityId) -> TrainSchedule {
        let entity = &entity;
        TrainSchedule {
            records: s.records.iter().map(|r| self.extern_record(r, entity)).collect(),
            interrupts: s
                .interrupts
                .iter()
                .map(|i| TrainInterrupt {
                    name: self.name_of(i.name).into(),
                    when: self.extern_waits(&i.when),
                    targets: i.targets.iter().map(|r| self.extern_record(r, entity)).collect(),
                    inside_interrupt: i.inside_interrupt,
                })
                .collect(),
        }
    }

    fn extern_record(&self, r: &tr::Record, entity: &impl Fn(PieceId) -> EntityId) -> TrainRecord {
        let (station, rail) = match r.target {
            Target::Stop(n) => (self.name_of(n).into(), EntityId::NONE),
            Target::Track { piece, .. } => (String::new(), entity(piece)),
        };
        TrainRecord { station, rail, wait: self.extern_waits(&r.wait), temporary: r.temporary, by_interrupt: r.by_interrupt }
    }

    fn extern_waits(&self, list: &[tr::Wait]) -> Vec<WaitFor> {
        let name = |n: NameId| self.name_of(n).to_string();
        let one = |c: &Cond| match *c {
            Cond::Time(ticks) => WaitCond::Time { ticks },
            Cond::Inactivity(ticks) => WaitCond::Inactivity { ticks },
            Cond::FullOrNoPath => WaitCond::FullOrNoPath {},
            Cond::StopFull(n) => WaitCond::StopFull { name: name(n) },
            Cond::StopNotFull(n) => WaitCond::StopNotFull { name: name(n) },
            Cond::AtStop(n) => WaitCond::AtStop { name: name(n) },
            Cond::NotAtStop(n) => WaitCond::NotAtStop { name: name(n) },
            Cond::Full => WaitCond::Full {},
            Cond::Empty => WaitCond::Empty {},
            Cond::NotEmpty => WaitCond::NotEmpty {},
            Cond::Items { item, quality, cmp, count } => WaitCond::Items { item, quality, cmp: cmp as u8, count },
            Cond::Fluid { fluid, cmp, count } => WaitCond::Fluid { fluid, cmp: cmp as u8, count },
            Cond::FuelAll { item, quality, cmp, count } => WaitCond::FuelAll { item, quality, cmp: cmp as u8, count },
            Cond::FuelAny { item, quality, cmp, count } => WaitCond::FuelAny { item, quality, cmp: cmp as u8, count },
            Cond::FuelFull => WaitCond::FuelFull {},
            Cond::Passenger => WaitCond::Passenger {},
            Cond::NoPassenger => WaitCond::NoPassenger {},
            Cond::RobotsIdle => WaitCond::RobotsIdle {},
            Cond::Damage(amount) => WaitCond::Damage { amount },
            Cond::Circuit(h) => WaitCond::Circuit { when: self.conditions[h as usize] },
        };
        list.iter().map(|w| WaitFor { or: w.or, cond: one(&w.cond) }).collect()
    }
}
