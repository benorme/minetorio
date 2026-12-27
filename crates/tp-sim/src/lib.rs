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
//! - Fluids: `World::stage_fluids` calls `fluid_put` / `fluid_take`, and
//!   `World::set_generator_output` for what a generator could give. Ores with
//!   `needs_fluid` are skipped by `drill_start`.
//! - Beacons: `World::set_beacon_effects`.
//! - Circuits, trains, robots: their stages in `world.rs`.
#![forbid(unsafe_code)]

#[macro_use]
pub mod snap;
pub mod action;
pub mod belts;
pub mod build;
pub mod crafter;
pub mod drill;
pub mod entity;
pub mod force;
pub mod inserter;
pub mod inventory;
pub mod job;
pub mod lab;
pub mod port;
pub mod power;
pub mod proto;
pub mod stats;
pub mod surface;
pub mod testing;
pub mod timing;
pub mod tune;
pub mod view;
pub mod wheel;
pub mod world;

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
pub use world::World;

// --- robots ---
pub mod construct;
pub mod robot_build;
pub mod robot_testing;
pub mod robot_view;
pub mod robots;
pub use robot_build::{RobotSetup, RobotTask};
pub use robots::{RequestFilter, RequestRules, RequestSection};
