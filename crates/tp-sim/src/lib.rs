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
//! 4. Fill in the `match class` arms the compiler points at: `class_insert`,
//!    `class_remove`, `on_wake`, `on_timer`, `shift_jobs`, `inventory_of`.
//!    Timed work is a [`job::Job`]: start it with `World::wait_for` and let the
//!    timer handler return early when `World::job_ready` says no.
//! 5. If inserters can reach it, add arms in `port.rs`.
//!
//! # Integration seams
//! - Belts: `World::stage_belts`; lane waiters use `WaitKind::LaneItem/LaneSpace`.
//! - Power: `World::stage_power` reads `power.draw_changes`, creates
//!   clocks with `clocks.add` and sets their speed with `clocks.set_step`.
//!   After a topology action call `World::shift_jobs` for each moved member.
//!   `World::clock_value` reads a clock.
//! - Fluids: `World::stage_fluids` calls `fluid_put` / `fluid_take`.
//! - Inserters: `port.rs` (`port_wants`, `port_put`, `port_take`,
//!   `port_wait_supply`, `port_wait_room`) and `World::entity_at`.
//! - Beacons: `World::set_beacon_effects`.
#![forbid(unsafe_code)]

#[macro_use]
pub mod snap;
pub mod action;
pub mod crafter;
pub mod entity;
pub mod inventory;
pub mod job;
pub mod port;
pub mod proto;
pub mod stats;
pub mod surface;
pub mod testing;
pub mod timing;
pub mod wheel;
pub mod world;

pub use action::{Action, ActionKind, Event, InvRole, PushError, Reject};
pub use crafter::{CrafterState, CrafterView};
pub use entity::{Class, EntityInfo};
pub use inventory::{InvId, Slot};
pub use job::{ClockId, Job, CLOCK_ONE};
pub use proto::Prototypes;
pub use timing::{Stage, StageTimes};
pub use world::World;
