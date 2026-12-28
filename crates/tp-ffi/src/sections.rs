//! A frame as one section per chunk in view (layout: `layout::SECTION`).
//!
//! [`Grid`] keeps the records of every chunk in view and when each kind of them
//! last changed. The triple buffer hands out three buffers in turn; each has a
//! [`Back`] that remembers what it holds, so writing a frame touches only what
//! changed since that buffer was last written.

use crate::backend::ViewParams;
use crate::layout::*;

/// Those without records count as one byte.
pub const SIZE: [usize; KINDS] = [BELT_ITEM, ARM, ANIM, ROBOT, CARRIAGE, SIGNAL, STALL, CREATURE, SHOT, BEAM, 1, 1];

#[derive(Default)]
pub struct Section<C> {
    pub records: [Vec<u8>; KINDS],
    /// Low half of the tick in which each kind last changed; never 0.
    version: [u32; KINDS],
    /// Some record of the kind will be different next tick.
    moving: [bool; KINDS],
    /// What the backend knows about the chunk.
    pub cache: C,
}

impl<C> Section<C> {
    /// Replace the records of a kind by those in `new`, which gets the old ones.
    /// The version moves only if they differ.
    pub fn put(&mut self, kind: usize, new: &mut Vec<u8>, moving: bool, stamp: u32) {
        self.moving[kind] = moving;
        if self.records[kind] != *new {
            std::mem::swap(&mut self.records[kind], new);
            self.version[kind] = stamp;
        }
    }
}

/// Never 0, which stands for "not written yet".
pub fn stamp(now: u64) -> u32 {
    (now as u32).max(1)
}

#[derive(Default)]
pub struct Grid<C> {
    aim: Option<ViewParams>,
    pub sections: Vec<Section<C>>,
    backs: [Back; 3],
}

/// Entries of a row-major square around the old view, moved to their places
/// around the new one. The others are `T::default()`, or dropped.
fn shifted<T: Default>(mut old: Vec<T>, from: Option<ViewParams>, to: &ViewParams, mut dropped: impl FnMut(T)) -> Vec<T> {
    let mut new: Vec<T> = Vec::new();
    new.resize_with(to.side() * to.side(), T::default);
    if let Some(from) = from.filter(|f| f.surface == to.surface) {
        for (i, x) in old.drain(..).enumerate() {
            match to.index(from.chunk(i)) {
                Some(k) => new[k] = x,
                None => dropped(x),
            }
        }
    } else {
        old.drain(..).for_each(dropped);
    }
    new
}

impl<C: Default> Grid<C> {
    pub fn aim(&self) -> Option<&ViewParams> {
        self.aim.as_ref()
    }

    /// Point the grid somewhere. True if anything about it changed; sections
    /// that stay in view keep their records.
    pub fn point(&mut self, p: &ViewParams, stamp: u32) -> bool {
        if self.aim == Some(*p) {
            return false;
        }
        self.sections = shifted(std::mem::take(&mut self.sections), self.aim, p, drop);
        self.aim = Some(*p);
        for s in &mut self.sections {
            if s.version[0] == 0 {
                s.version = [stamp; KINDS];
            }
        }
        true
    }

    /// Bring one of the three buffers up to date. Returns the bytes written.
    pub fn write(&mut self, back: usize, out: &mut Vec<u8>, now: u64) -> usize {
        let p = self.aim.expect("pointed somewhere before writing");
        self.backs[back].write(&p, &self.sections, out, now)
    }
}

#[derive(Clone, Copy, Default)]
struct Slot {
    at: u32,
    room: u32,
    /// Of the records it holds; 0 for none.
    version: u32,
}

#[derive(Default)]
struct Back {
    aim: Option<ViewParams>,
    slots: Vec<[Slot; KINDS]>,
    /// Bytes no slot uses any more.
    waste: usize,
}

impl Back {
    fn write<C>(&mut self, p: &ViewParams, sections: &[Section<C>], out: &mut Vec<u8>, now: u64) -> usize {
        let arena = FRAME_HEADER + sections.len() * SECTION;
        let same_size = self.aim.is_some_and(|a| a.near == p.near);
        let moved = self.aim != Some(*p);
        if !same_size || self.waste > (out.len() / 2).max(1 << 16) {
            // Start over, closing all holes.
            self.slots = vec![Default::default(); sections.len()];
            self.waste = 0;
            out.clear();
            out.resize(arena, 0);
        } else if moved {
            let waste = &mut self.waste;
            self.slots = shifted(std::mem::take(&mut self.slots), self.aim, p, |s: [Slot; KINDS]| {
                *waste += s.iter().map(|s| s.room as usize).sum::<usize>();
            });
        }
        self.aim = Some(*p);

        let mut written = FRAME_HEADER;
        let (mut counts, mut changed) = ([0u32; KINDS], 0u32);
        for (i, (s, slots)) in sections.iter().zip(&mut self.slots).enumerate() {
            changed += s.version.contains(&stamp(now)) as u32;
            let mut stale = moved;
            for k in 0..KINDS {
                let (new, slot) = (&s.records[k], &mut slots[k]);
                counts[k] += (new.len() / SIZE[k]) as u32;
                if slot.version == s.version[k] {
                    continue;
                }
                if new.len() > slot.room as usize {
                    self.waste += slot.room as usize;
                    // Some slack, as the number of items on a belt wavers.
                    let room = (new.len() + new.len() / 8).next_multiple_of(64);
                    *slot = Slot { at: out.len() as u32, room: room as u32, version: 0 };
                    out.resize(out.len() + room, 0);
                }
                out[slot.at as usize..][..new.len()].copy_from_slice(new);
                slot.version = s.version[k];
                written += new.len();
                stale = true;
            }
            if stale {
                let entry = entry(p, i, s, slots);
                out[FRAME_HEADER + i * SECTION..][..SECTION].copy_from_slice(&entry);
                written += SECTION;
            } else {
                // Whether something moves can change without the records.
                out[FRAME_HEADER + i * SECTION + 12..][..4].copy_from_slice(&flags(p, i, s).to_le_bytes());
            }
        }

        let mut head = [0u8; FRAME_HEADER];
        head[..8].copy_from_slice(&now.to_le_bytes());
        for (k, v) in counts.into_iter().chain([sections.len() as u32, changed]).enumerate() {
            head[8 + k * 4..12 + k * 4].copy_from_slice(&v.to_le_bytes());
        }
        for (k, v) in [p.surface, p.near, p.items, KINDS as u16].into_iter().enumerate() {
            let o = 16 + KINDS * 4 + k * 2;
            head[o..o + 2].copy_from_slice(&v.to_le_bytes());
        }
        out[..FRAME_HEADER].copy_from_slice(&head);
        written
    }
}

fn flags<C>(p: &ViewParams, i: usize, s: &Section<C>) -> u32 {
    let moves = s.moving.iter().enumerate().fold(0, |f, (k, m)| f | (*m as u32) << k);
    moves | if p.shows_items(p.chunk(i)) { SECTION_HAS_ITEMS } else { 0 }
}

fn entry<C>(p: &ViewParams, i: usize, s: &Section<C>, slots: &[Slot; KINDS]) -> [u8; SECTION] {
    let mut e = [0u8; SECTION];
    let c = p.chunk(i);
    let newest = *s.version.iter().max_by_key(|v| v.wrapping_sub(s.version[0]) as i32).expect("a kind");
    let mut fixed = [0u32; SECTION / 4];
    fixed[..4].copy_from_slice(&[c.0 as u32, c.1 as u32, newest, flags(p, i, s)]);
    for k in 0..KINDS {
        fixed[4 + k * 3] = s.version[k];
        fixed[5 + k * 3] = slots[k].at;
        fixed[6 + k * 3] = (s.records[k].len() / SIZE[k]) as u32;
    }
    for (b, w) in e.chunks_exact_mut(4).zip(fixed) {
        b.copy_from_slice(&w.to_le_bytes());
    }
    e
}
