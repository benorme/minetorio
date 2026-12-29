//! What the C functions need from a world. One virtual call per C call or per
//! view and tick, never per entity.

use crate::marks::Marks;
use std::fs::File;
use std::io;
use tp_base::Writer;
use tp_sim::action::PushError;
use tp_sim::{Action, Event, StageTimes};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct ViewParams {
    pub surface: u16,
    pub cx: i32,
    pub cz: i32,
    /// Chunks around the centre whose arms and machines are shown.
    pub near: u16,
    /// The same for belt items; at most `near`.
    pub items: u16,
}

impl ViewParams {
    pub fn side(&self) -> usize {
        2 * self.near as usize + 1
    }
    /// Chunk of a section, by its place in the directory.
    pub fn chunk(&self, i: usize) -> (i32, i32) {
        let (n, side) = (self.near as i32, self.side());
        (self.cx - n + (i % side) as i32, self.cz - n + (i / side) as i32)
    }
    pub fn index(&self, c: (i32, i32)) -> Option<usize> {
        let (n, side) = (self.near as i32, self.side() as i32);
        let (x, z) = (c.0 - self.cx + n, c.1 - self.cz + n);
        ((0..side).contains(&x) && (0..side).contains(&z)).then_some((z * side + x) as usize)
    }
    pub fn shows_items(&self, c: (i32, i32)) -> bool {
        (c.0 - self.cx).abs().max((c.1 - self.cz).abs()) <= self.items as i32
    }
}

/// Writes down as JSON what it has been told. Needs the world no more.
pub type Telling = Box<dyn FnOnce() -> String + Send>;

/// Writes the save of a world as it stood when this was taken.
pub type SaveCopy = Box<dyn Fn(&mut File) -> io::Result<()> + Send + Sync>;

pub trait Core: Send + Sync {
    /// The next tick to run.
    fn now(&self) -> u64;
    fn surfaces(&self) -> usize;
    fn push(&mut self, a: Action) -> Result<(), PushError>;
    fn tick(&mut self);
    /// Move events out of the world. Called after opening and after each tick.
    fn take_events(&mut self, out: &mut Vec<Event>);
    /// Bring `out`, buffer `back` of three used in turn, up to date for view
    /// number `view`. Returns the bytes written.
    fn frame(&mut self, view: usize, p: &ViewParams, back: usize, out: &mut Vec<u8>) -> usize;
    fn chunk(&self, surface: u16, cx: i32, cz: i32, out: &mut Writer);
    /// Writes the same for a chunk where nothing is yet but the land, which can be
    /// made up without the world. `None` if there is more to it.
    fn land(&self, _surface: u16, _cx: i32, _cz: i32) -> Option<Box<dyn FnOnce(&mut Writer)>> {
        None
    }
    /// See `tp_query_planned`.
    fn planned(&self, _surface: u16, _cx: i32, _cz: i32, out: &mut Writer) {
        (0..2).for_each(|_| out.u32(0));
    }
    fn entity(&self, id: u32) -> Option<Vec<u8>>;
    /// Add some of the marks of a chunk, going on from `from`, which is 0 at
    /// first. Returns where to go on, or `None` at the end.
    fn marks(&self, _surface: u16, _chunk: (i32, i32), _from: u32, _out: &mut Marks) -> Option<u32> {
        None
    }
    /// The same for the entities with these ids.
    fn marks_of(&self, _ids: &[u32], _from: u32, _out: &mut Marks) -> Option<u32> {
        None
    }
    /// See `tp_query_copying`.
    fn copying(&self, _from: u32, _to: u32) -> Option<bool> {
        None
    }
    /// See `tp_query_wiring`. `None` if there is no such entity as `to`.
    fn wiring(&self, _kind: u8, _from: u32, _to: u32) -> Option<Vec<u8>> {
        None
    }
    fn table(&self, kind: u32) -> Option<Vec<u8>>;
    fn player_force(&self, player: u16) -> u8;
    /// See `tp_query_seen`.
    fn seen(&self, _force: u8, _surface: u16) -> Vec<u8> {
        vec![]
    }
    /// The answer to a question about the statistics, still to be written down, or what is
    /// wrong with it.
    fn tell(&self, _question: &str) -> Result<Telling, String> {
        Err("the demo keeps no statistics".into())
    }
    /// Entities, items on belts.
    fn counts(&self) -> (u32, u32);
    fn stage_times(&self) -> StageTimes;
    fn checksum(&self) -> u64;
    /// What a save holds; `undrained` are events taken out of the world but not
    /// yet by the host.
    fn copy(&self, undrained: &[Event]) -> SaveCopy;
    /// The same prototypes and research with nothing built; `None` if it cannot.
    /// What a force has researched, as `tp_query_force` gives it.
    fn force(&self, _: u8) -> Option<Vec<u8>> {
        None
    }

    fn fresh(&self, _open: bool) -> Option<Box<dyn Core>> {
        None
    }
    /// The rules it goes by, for worlds of an older form that lack some of them.
    fn rules(&self) -> Option<&tp_sim::Prototypes> {
        None
    }
}
