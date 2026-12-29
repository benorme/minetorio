//! Land made up from a seed (`tp_land`), for whoever generates a world. No
//! world of the core stands behind these, and any thread may call them.

use crate::layout::*;
use crate::{code, fail, guard, output, Res};
use tp_base::Writer;
use tp_land::{Area, Settings, TILES};

const _: () = assert!(LAND_SETTINGS == Settings::BYTES && LAND_KINDS == tp_land::Kind::ALL.len() && LAND_NEWEST == tp_land::NEWEST);
/// Tiles one may ask for at once.
const MOST: usize = 1 << 20;

unsafe fn with<T>(settings: *const u8, len: u32, f: impl FnOnce(&Settings) -> Res<T>) -> Result<T, i32> {
    guard::call(None, || {
        if settings.is_null() {
            return fail(E_ARG, "no settings");
        }
        match Settings::read(std::slice::from_raw_parts(settings, len as usize)) {
            Some(s) => f(&s),
            None => fail(E_ARG, format!("settings are {} bytes, of generation {} at most", Settings::BYTES, tp_land::NEWEST)),
        }
    })
}

/// Far enough inside i32 that nothing overflows on the way.
fn area(x0: i32, z0: i32, x1: i32, z1: i32) -> Res<Area> {
    let ok = |v: i32| v.unsigned_abs() <= 1 << 28;
    if !(ok(x0) && ok(z0) && ok(x1) && ok(z1) && x0 <= x1 && z0 <= z1) {
        return fail(E_ARG, "no such rectangle");
    }
    Ok(Area { x0, y0: z0, x1, y1: z1 })
}

fn well(out: &mut Writer, w: tp_land::Well) {
    out.i32(w.x);
    out.i32(w.y);
    out.u32(w.percent);
}

/// `LAND_KINDS` numbers.
#[no_mangle]
pub unsafe extern "C" fn tp_land_reach(settings: *const u8, len: u32, out: *mut i32) -> i32 {
    code(with(settings, len, |s| {
        if out.is_null() {
            return fail(E_ARG, "null output pointer");
        }
        std::ptr::copy_nonoverlapping(tp_land::reach(s).as_ptr(), out, LAND_KINDS);
        Ok(OK)
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_land_patches(
    settings: *const u8, len: u32, x0: i32, z0: i32, x1: i32, z1: i32, buf: *mut u8, cap: u32,
) -> i32 {
    code(with(settings, len, |s| {
        let mut out = Writer { buf: Vec::new() };
        tp_land::patches(s, area(x0, z0, x1, z1)?, |p| {
            out.u64(p.id);
            out.i32(p.x);
            out.i32(p.y);
            out.i32(p.reach);
            out.u8(p.kind as u8);
            out.u8(p.first as u8);
            out.u16(0);
        });
        output(&out.buf, buf, cap)
    }))
}

/// Writes every tile of the rectangle, those without anything as 0.
#[no_mangle]
pub unsafe extern "C" fn tp_land_patch(
    settings: *const u8, len: u32, id: u64, x0: i32, z0: i32, x1: i32, z1: i32, amounts: *mut u32, wells: *mut u8, cap: u32,
) -> i32 {
    code(with(settings, len, |s| {
        let a = area(x0, z0, x1, z1)?;
        if amounts.is_null() || a.len() > MOST {
            return fail(E_ARG, "nowhere to put that many tiles");
        }
        let Some(p) = tp_land::patch(s, id) else { return fail(E_NOT_FOUND, "no such patch") };
        let to = std::slice::from_raw_parts_mut(amounts, a.len());
        to.fill(0);
        p.tiles(s, a, |at, n| to[at] = n);
        let mut out = Writer { buf: Vec::new() };
        tp_land::wells(s, &p, a, |w| well(&mut out, w));
        output(&out.buf, wells, cap)
    }))
}

/// Writes 32 times 32 of `kinds` and of `amounts`.
#[no_mangle]
pub unsafe extern "C" fn tp_land_chunk(
    settings: *const u8, len: u32, cx: i32, cz: i32, kinds: *mut u8, amounts: *mut u32, wells: *mut u8, cap: u32,
) -> i32 {
    code(with(settings, len, |s| {
        crate::chunk_in_range(cx, cz)?;
        if kinds.is_null() || amounts.is_null() {
            return fail(E_ARG, "null output pointer");
        }
        let g = tp_land::chunk(s, cx, cz);
        std::ptr::copy_nonoverlapping(g.kind.as_ptr(), kinds, TILES);
        std::ptr::copy_nonoverlapping(g.amount.as_ptr(), amounts, TILES);
        let mut out = Writer { buf: Vec::new() };
        g.wells.iter().for_each(|w| well(&mut out, *w));
        output(&out.buf, wells, cap)
    }))
}
