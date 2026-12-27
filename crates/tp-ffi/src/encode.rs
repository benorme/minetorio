//! Writers for the records in `layout`, shared by both backends.

use crate::layout::*;
use tp_base::{Dir, Pos, Writer, FX};
use tp_sim::surface::TileRect;

/// The static part of an entity as the mod sees it.
#[derive(Clone, Copy)]
pub struct Static {
    pub id: u32,
    pub proto: u16,
    pub pos: Pos,
    /// Footprint for `dir`.
    pub size: (i32, i32),
    pub dir: Dir,
    pub quality: u8,
    pub shape: u16,
}

pub fn put_entity(w: &mut Writer, e: &Static) {
    let r = TileRect::footprint(e.pos, e.size);
    w.u32(e.id);
    w.u16(e.proto);
    w.i32(r.x0 * FX + r.w * FX / 2);
    w.i32(r.y0 * FX + r.h * FX / 2);
    w.u8(e.dir.0);
    w.u8(e.quality);
    w.u16(e.shape);
}

pub struct Detail {
    pub surface: u16,
    pub class: u8,
    pub state: u8,
    pub progress: u16,
    pub recipe: u16,
    pub recipe_quality: u8,
    pub energy: u8,
    pub bonus_progress: u16,
    pub cycles: u32,
    pub clock_rate: u16,
    pub force: u8,
    pub craft_len: u64,
    pub draw: u64,
    pub status: u8,
}

impl Detail {
    pub fn idle(surface: u16, class: u8) -> Detail {
        Detail {
            surface,
            class,
            state: STATE_NO_RECIPE,
            progress: 0,
            recipe: u16::MAX,
            recipe_quality: 0,
            energy: ENERGY_VOID,
            bonus_progress: 0,
            cycles: 0,
            clock_rate: u16::MAX,
            force: 0,
            craft_len: 0,
            draw: 0,
            status: STATUS_NONE,
        }
    }

    /// Writes the head; `n_inventories` inventories and the facts must follow.
    pub fn put(&self, w: &mut Writer, e: &Static, n_inventories: u8) {
        let start = w.buf.len();
        w.u16(DETAIL_HEAD as u16);
        w.u16(self.surface);
        put_entity(w, e);
        w.u8(self.class);
        w.u8(self.state);
        w.u16(self.progress);
        w.u16(self.recipe);
        w.u8(self.recipe_quality);
        w.u8(self.energy);
        w.u16(self.bonus_progress);
        w.u32(self.cycles);
        w.u16(self.clock_rate);
        w.u8(self.force);
        w.u8(n_inventories);
        w.u64(self.craft_len);
        w.u64(self.draw);
        w.u8(self.status);
        w.buf.extend_from_slice(&[0; 3]);
        debug_assert_eq!(w.buf.len() - start, DETAIL_HEAD);
    }
}

/// A prototype table; `fields` writes one row's fields after its name.
pub fn table<'a, T: 'a>(
    rows: impl ExactSizeIterator<Item = (&'a str, T)>,
    mut fields: impl FnMut(&mut Writer, &str, T),
) -> Vec<u8> {
    let mut w = Writer::default();
    w.u32(rows.len() as u32);
    for (name, row) in rows {
        let at = w.buf.len();
        w.u16(0);
        w.u16(name.len() as u16);
        w.buf.extend_from_slice(name.as_bytes());
        fields(&mut w, name, row);
        let len = u16::try_from(w.buf.len() - at - 2).expect("prototype row over 64 KiB");
        w.buf[at..at + 2].copy_from_slice(&len.to_le_bytes());
    }
    w.buf
}

/// Start a frame: the header is filled in by [`end_frame`].
pub fn begin_frame(out: &mut Vec<u8>) {
    out.clear();
    out.resize(FRAME_HEADER, 0);
}

/// `counts`: belt items, arms, anims, as appended in that order.
pub fn end_frame(out: &mut [u8], tick: u64, counts: [u32; 3]) {
    debug_assert_eq!(
        out.len(),
        FRAME_HEADER + counts[0] as usize * BELT_ITEM + counts[1] as usize * ARM + counts[2] as usize * ANIM
    );
    out[..8].copy_from_slice(&tick.to_le_bytes());
    for (i, c) in counts.iter().enumerate() {
        out[8 + i * 4..12 + i * 4].copy_from_slice(&c.to_le_bytes());
    }
}

#[inline]
pub fn put_belt_item(out: &mut Vec<u8>, p: Pos, y: i16, item: u16, quality: u8, count: u8, (vx, vz): (i8, i8)) {
    let mut r = [0; BELT_ITEM];
    r[0..4].copy_from_slice(&p.x.to_le_bytes());
    r[4..8].copy_from_slice(&p.y.to_le_bytes());
    r[8..10].copy_from_slice(&y.to_le_bytes());
    r[10..12].copy_from_slice(&item.to_le_bytes());
    r[12..].copy_from_slice(&[quality, count, vx as u8, vz as u8]);
    out.extend_from_slice(&r);
}

pub struct ArmRecord {
    pub id: u32,
    pub base: Pos,
    pub rotation: u16,
    pub extension: u16,
    pub item: u16,
    pub quality: u8,
    pub count: u8,
    pub state: u8,
}

#[inline]
pub fn put_arm(out: &mut Vec<u8>, a: &ArmRecord) {
    let mut r = [0; ARM];
    r[0..4].copy_from_slice(&a.id.to_le_bytes());
    r[4..8].copy_from_slice(&a.base.x.to_le_bytes());
    r[8..12].copy_from_slice(&a.base.y.to_le_bytes());
    r[12..14].copy_from_slice(&a.rotation.to_le_bytes());
    r[14..16].copy_from_slice(&a.extension.to_le_bytes());
    r[16..18].copy_from_slice(&a.item.to_le_bytes());
    r[18..21].copy_from_slice(&[a.quality, a.count, a.state]);
    out.extend_from_slice(&r);
}

#[inline]
pub fn put_anim(out: &mut Vec<u8>, id: u32, working: bool, progress: u8, status: u8, power: u8) {
    let i = id.to_le_bytes();
    out.extend_from_slice(&[i[0], i[1], i[2], i[3], working as u8, progress, status, power]);
}
