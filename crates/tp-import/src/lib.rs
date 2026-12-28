//! Reads a layout exported from the player's own install into a `tp-sim` world.
//! Nothing read here is ever stored in the repository.
#![forbid(unsafe_code)]

pub mod bundle;
pub mod census;
pub mod de;
pub mod export;
pub mod load;
pub mod model;
pub mod names;
pub mod protos;
pub mod report;
pub mod sink;
mod slim;
pub mod verify;

pub use bundle::{Bundle, ImportError};
pub use load::load_bundle;
pub use sink::Sink;
