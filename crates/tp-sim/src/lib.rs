//! The Throughput world: entities, inventories, machines, actions, events.
//!
//! The only way in is [`World::push_action`]; the only ways out are
//! [`World::drain_events`] and the read-only views. See `docs/DESIGN.md`.
//!
//! # Adding an entity class
//! 1. Add its prototype fields to [`proto::EntityData`] (and `tp-import`).
//! 2. Add a [`entity::Class`] variant and map it in `Class::of`.
//! 3. Write a module with its columns (`state_struct!`), starting with an
//!    `id: EntityId` back pointer, and add the rows to `World` and to the
//!    `world_state!` field list so they are saved and hashed.
//! 4. Fill in the `match class` arms: `class_insert`, `class_remove`, `place`,
//!    `on_wake`, `on_timer`, `shift_jobs`, `clock_of`, `inventory_of`. Timed
//!    work is a [`job::Job`]: start it with `World::wait_for` and let the timer
//!    handler return early when `World::job_ready` says no.
//! 5. If it draws electricity, list it in `power.rs` (`is_electric`, `draw_of`)
//!    and call `Grid::set_draw` when it starts and stops.
//! 6. If automation can reach it, add arms in `port.rs`. If it reaches others,
//!    add arms in `belts.rs` (`watched_tiles`, `resolve`).
//!
//! # Integration seams
//! - Fluids: `plumbing.rs`. A class with fluid boxes gets its taps in
//!   `World::hand_out`; wagons at a pump would join there as well.
//! - Beacons: `World::set_beacon_effects`.
//! - Trains (`rail.rs`): search for `SEAM`.
#![forbid(unsafe_code)]

#[macro_use]
pub mod snap;
#[macro_use]
pub mod older;
pub mod action;
pub mod belts;
pub mod build;
// --- circuits ---
mod circuit_belts;
pub mod circuits;
pub mod control;
pub mod signals;
pub mod testing_circuits;
pub mod wire_view;
pub mod settings;
pub mod crafter;
mod deeds;
pub mod drill;
pub mod entity;
pub mod floors;
pub mod force;
mod gather;
pub mod ground;
pub mod inserter;
pub mod inventory;
pub mod job;
pub mod lab;
pub mod land;
pub mod outlet;
mod over;
pub mod port;
pub mod power;
pub mod proto;
// --- rail ---
pub mod rail;
pub mod rail_build;
pub mod rail_geom;
pub mod rail_links;
pub mod rail_sched;
pub mod rail_testing;
pub mod rail_view;
pub mod seen;
pub mod stats;
pub mod surface;
pub mod testing;
pub mod timing;
pub mod trace;
pub mod tune;
pub mod view;
pub mod wheel;
pub mod world;
// --- fluids ---
pub mod heat;
pub mod plumbing;
pub mod steam;
pub mod testing_fluids;

pub use action::{Action, ActionKind, Event, InvRole, PushError, Reject};
pub use build::WorldBuilder;
pub use crafter::{CrafterState, CrafterView};
pub use drill::{DrillState, DrillView};
pub use entity::{Class, EntityInfo};
pub use force::{Bonuses, Force};
pub use inserter::{ArmPose, ArmState};
pub use inventory::{InvId, Slot};
pub use job::{ClockId, Job, CLOCK_ONE};
pub use lab::{LabState, LabView};
pub use proto::{Prototypes, ResourceId, TechId};
pub use surface::Day;
pub use timing::{Stage, StageTimes};
pub use world::{World, WorldCopy};
// --- fluids ---
pub use heat::ReactorView;
pub use plumbing::{FluidView, HeatProto, Plumbing};
pub use steam::{BoilerState, BoilerView, GeneratorView};

// --- robots ---
pub mod carried;
pub mod construct;
pub mod robot_build;
pub mod robot_testing;
pub mod robot_view;
pub mod robots;
pub use robot_build::{RobotSetup, RobotTask};
pub use robots::{RequestFilter, RequestRules, RequestSection};
pub use rail_view::NO_COLOUR;

// --- world-fix ---
pub mod beacon;
pub mod extras;
pub use extras::{Extras, StoreProto};

// --- combat ---
pub mod combat;
pub mod combat_build;
pub mod combat_class;
pub mod combat_protos;
pub mod combat_view;
pub mod testing_combat;
pub mod testing_land;
pub use combat_build::TurretSetup;
pub use combat_view::{CreatureSeen, Flight, NestSeen, TurretSeen};
// --- space ---
pub mod space;
pub mod space_build;
mod space_docks;
mod space_guard;
pub use space_docks::rocket;
pub mod space_proto;
pub mod space_testing;
pub mod space_view;
