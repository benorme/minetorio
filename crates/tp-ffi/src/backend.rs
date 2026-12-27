//! What the C functions need from a world. One virtual call per C call or per
//! view and tick, never per entity.

use tp_base::{Pos, Writer};
use tp_sim::action::PushError;
use tp_sim::{Action, Event, StageTimes};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct ViewParams {
    pub surface: u16,
    pub cx: i32,
    pub cz: i32,
    pub near: u16,
}

impl ViewParams {
    pub fn sees(&self, p: Pos) -> bool {
        let ((x, y), n) = (p.chunk(), self.near as i32);
        (x - self.cx).abs() <= n && (y - self.cz).abs() <= n
    }
}

pub trait Core: Send + Sync {
    /// The next tick to run.
    fn now(&self) -> u64;
    fn surfaces(&self) -> usize;
    fn push(&mut self, a: Action) -> Result<(), PushError>;
    fn tick(&mut self);
    /// Move events out of the world. Called after opening and after each tick.
    fn take_events(&mut self, out: &mut Vec<Event>);
    /// Fill `out` with one frame for view number `view`.
    fn frame(&mut self, view: usize, p: &ViewParams, out: &mut Vec<u8>);
    fn chunk(&self, surface: u16, cx: i32, cz: i32, out: &mut Writer);
    fn entity(&self, id: u32) -> Option<Vec<u8>>;
    fn table(&self, kind: u32) -> Option<Vec<u8>>;
    /// Entities, items on belts.
    fn counts(&self) -> (u32, u32);
    fn stage_times(&self) -> StageTimes;
    fn checksum(&self) -> u64;
    /// `undrained` are events taken out of the world but not yet by the host.
    fn save(&self, undrained: &[Event]) -> Vec<u8>;
}
