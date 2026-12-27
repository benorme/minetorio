//! C ABI of the simulation core (docs/DESIGN.md §12), currently backed by the
//! stand-in world in `synth`. `include/throughput.h` mirrors this file.
//!
//! Threads: one thread calls `tp_tick`; one thread per view calls
//! `tp_frame_acquire`; everything else may come from any thread. `tp_world_free`
//! must not race with any other call on the same handle.

pub mod layout;
mod frames;
mod synth;

use frames::Triple;
use layout::*;
use std::ffi::c_void;
use std::sync::atomic::{AtomicU32, AtomicU64, Ordering::Relaxed};
use std::sync::{Mutex, RwLock};
use std::time::Instant;
use synth::World;

#[derive(Clone, Copy)]
struct ViewParams {
    surface: u16,
    cx: i32,
    cz: i32,
    near: u16,
}

struct View {
    params: Mutex<Option<ViewParams>>,
    frames: Triple,
}

struct Handle {
    world: RwLock<World>,
    actions: Mutex<Vec<Vec<u8>>>,
    events: Mutex<Vec<u8>>,
    views: [View; MAX_VIEWS],
    now: AtomicU64,
    last_ns: AtomicU64,
    avg_ns: AtomicU64,
    frame_bytes: AtomicU32,
}

fn open(world: World, out: *mut *mut c_void) -> i32 {
    let h = Handle {
        now: AtomicU64::new(world.tick),
        world: RwLock::new(world),
        actions: Mutex::default(),
        events: Mutex::default(),
        views: std::array::from_fn(|_| View { params: Mutex::new(None), frames: Triple::new() }),
        last_ns: AtomicU64::new(0),
        avg_ns: AtomicU64::new(0),
        frame_bytes: AtomicU32::new(0),
    };
    // SAFETY: callers checked `out` for null.
    unsafe { *out = Box::into_raw(Box::new(h)).cast() };
    OK
}

unsafe fn handle<'a>(w: *mut c_void) -> Option<&'a Handle> {
    w.cast::<Handle>().as_ref()
}

unsafe fn input<'a>(p: *const u8, len: u32) -> Option<&'a [u8]> {
    if p.is_null() { return None; }
    Some(std::slice::from_raw_parts(p, len as usize))
}

unsafe fn path<'a>(p: *const u8, len: u32) -> Option<&'a str> {
    std::str::from_utf8(input(p, len)?).ok()
}

/// Copy out, or report the size when `buf` is null.
unsafe fn output(data: &[u8], buf: *mut u8, cap: u32) -> i32 {
    if !buf.is_null() {
        if data.len() > cap as usize { return E_SMALL; }
        std::ptr::copy_nonoverlapping(data.as_ptr(), buf, data.len());
    }
    data.len() as i32
}

macro_rules! try_arg {
    ($e:expr) => {
        match $e {
            Some(v) => v,
            None => return E_ARG,
        }
    };
}

#[no_mangle]
pub extern "C" fn tp_abi_version() -> u32 {
    ABI_VERSION
}

/// The stand-in ignores the path, except that a trailing `#stress=N` adds `N`
/// belt loops for renderer measurements.
#[no_mangle]
pub unsafe extern "C" fn tp_world_from_bundle(p: *const u8, len: u32, out: *mut *mut c_void) -> i32 {
    let p = try_arg!(path(p, len));
    if out.is_null() { return E_ARG; }
    let stress = p.rsplit_once("#stress=").and_then(|(_, n)| n.parse().ok()).unwrap_or(0);
    open(World::new(stress.min(synth::MAX_STRESS)), out)
}

#[no_mangle]
pub unsafe extern "C" fn tp_world_load(p: *const u8, len: u32, out: *mut *mut c_void) -> i32 {
    let p = try_arg!(path(p, len));
    if out.is_null() { return E_ARG; }
    let Ok(bytes) = std::fs::read(p) else { return E_IO };
    match World::load(&bytes) {
        Ok(w) => open(w, out),
        Err(_) => E_FORMAT,
    }
}

#[no_mangle]
pub unsafe extern "C" fn tp_world_save(w: *mut c_void, p: *const u8, len: u32) -> i32 {
    let (h, p) = (try_arg!(handle(w)), try_arg!(path(p, len)));
    let bytes = h.world.read().unwrap().save();
    // Write beside the target, then rename, so a crash cannot truncate a save.
    let tmp = format!("{p}.tmp");
    match std::fs::write(&tmp, bytes).and_then(|_| std::fs::rename(&tmp, p)) {
        Ok(()) => OK,
        Err(_) => E_IO,
    }
}

#[no_mangle]
pub unsafe extern "C" fn tp_world_free(w: *mut c_void) {
    if !w.is_null() { drop(Box::from_raw(w.cast::<Handle>())); }
}

#[no_mangle]
pub unsafe extern "C" fn tp_tick(w: *mut c_void) -> i32 {
    let h = try_arg!(handle(w));
    let start = Instant::now();
    let mut world = h.world.write().unwrap();
    {
        let mut actions = h.actions.lock().unwrap();
        let mut events = h.events.lock().unwrap();
        world.tick(&mut actions, &mut events);
    }
    let mut bytes = 0;
    for v in &h.views {
        let Some(p) = *v.params.lock().unwrap() else { continue };
        // One surface so far; an unknown one was refused by `tp_view_set`.
        debug_assert_eq!(p.surface, 0);
        // SAFETY: the world write lock makes this the only producer.
        bytes += v.frames.publish(|buf| world.frame(p.cx, p.cz, p.near, buf));
    }
    h.now.store(world.tick, Relaxed);
    drop(world);
    let ns = start.elapsed().as_nanos() as u64;
    let avg = h.avg_ns.load(Relaxed);
    h.last_ns.store(ns, Relaxed);
    h.avg_ns.store(if avg == 0 { ns } else { (avg * 63 + ns) / 64 }, Relaxed);
    h.frame_bytes.store(bytes as u32, Relaxed);
    OK
}

#[no_mangle]
pub unsafe extern "C" fn tp_now(w: *mut c_void) -> u64 {
    handle(w).map_or(0, |h| h.now.load(Relaxed))
}

#[no_mangle]
pub unsafe extern "C" fn tp_checksum(w: *mut c_void) -> u64 {
    handle(w).map_or(0, |h| h.world.read().unwrap().checksum())
}

#[no_mangle]
pub unsafe extern "C" fn tp_action_push(w: *mut c_void, buf: *const u8, len: u32) -> i32 {
    let (h, a) = (try_arg!(handle(w)), try_arg!(input(buf, len)));
    if a.len() < ACTION_HEADER { return E_FORMAT; }
    h.actions.lock().unwrap().push(a.to_vec());
    OK
}

/// Writes as many whole events as fit; call again until it returns 0.
#[no_mangle]
pub unsafe extern "C" fn tp_events_drain(w: *mut c_void, buf: *mut u8, cap: u32) -> i32 {
    let h = try_arg!(handle(w));
    let mut ev = h.events.lock().unwrap();
    if buf.is_null() { return ev.len() as i32; }
    let mut n = 0;
    while n < ev.len() {
        let next = n + EVENT_HEADER + u16::from_le_bytes([ev[n + 2], ev[n + 3]]) as usize;
        if next > cap as usize { break; }
        n = next;
    }
    if n == 0 && !ev.is_empty() { return E_SMALL; }
    std::ptr::copy_nonoverlapping(ev.as_ptr(), buf, n);
    ev.drain(..n);
    n as i32
}

/// Centre and radii are in 32x32 sim chunks. `far` is reserved for coarse
/// far-field data and has no effect yet. Takes effect on the next tick.
#[no_mangle]
pub unsafe extern "C" fn tp_view_set(
    w: *mut c_void, view: u32, surface: u16, cx: i32, cz: i32, near: u16, _far: u16,
) -> i32 {
    let h = try_arg!(handle(w));
    let v = try_arg!(h.views.get(view as usize));
    if surface as usize >= synth::SURFACES.len() { return E_ARG; }
    *v.params.lock().unwrap() = Some(ViewParams { surface, cx, cz, near });
    OK
}

#[no_mangle]
pub unsafe extern "C" fn tp_frame_acquire(
    w: *mut c_void, view: u32, ptr: *mut *const u8, len: *mut u32,
) -> i32 {
    let h = try_arg!(handle(w));
    let v = try_arg!(h.views.get(view as usize));
    if ptr.is_null() || len.is_null() { return E_ARG; }
    let (p, n) = v.frames.acquire();
    *ptr = p;
    *len = n as u32;
    OK
}

#[no_mangle]
pub unsafe extern "C" fn tp_query_chunk(
    w: *mut c_void, surface: u16, cx: i32, cz: i32, buf: *mut u8, cap: u32,
) -> i32 {
    let h = try_arg!(handle(w));
    // The range keeps `chunk * 32 * 256` inside i32.
    let ok = |c: i32| (-0x3_FFFF..=0x3_FFFF).contains(&c);
    if surface as usize >= synth::SURFACES.len() || !ok(cx) || !ok(cz) { return E_ARG; }
    let data = h.world.read().unwrap().chunk(cx, cz);
    output(&data, buf, cap)
}

#[no_mangle]
pub unsafe extern "C" fn tp_query_entity(w: *mut c_void, entity: u32, buf: *mut u8, cap: u32) -> i32 {
    let h = try_arg!(handle(w));
    let data = h.world.read().unwrap().entity(entity);
    data.map_or(E_NOT_FOUND, |d| output(&d, buf, cap))
}

#[no_mangle]
pub unsafe extern "C" fn tp_proto_table(w: *mut c_void, kind: u32, buf: *mut u8, cap: u32) -> i32 {
    try_arg!(handle(w));
    output(&try_arg!(synth::table(kind)), buf, cap)
}

#[no_mangle]
pub unsafe extern "C" fn tp_stats(w: *mut c_void, buf: *mut u8, cap: u32) -> i32 {
    let h = try_arg!(handle(w));
    let (entities, items) = h.world.read().unwrap().counts();
    let mut s = tp_base::Writer::default();
    s.u64(h.now.load(Relaxed));
    s.u32(entities);
    s.u32(items);
    s.u64(h.last_ns.load(Relaxed));
    s.u64(h.avg_ns.load(Relaxed));
    s.u32(h.frame_bytes.load(Relaxed));
    s.u32(h.events.lock().unwrap().len() as u32);
    debug_assert_eq!(s.buf.len(), STATS);
    output(&s.buf, buf, cap)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::ptr::null_mut;

    fn world() -> *mut c_void {
        let mut w = null_mut();
        assert_eq!(unsafe { tp_world_from_bundle(b"x".as_ptr(), 1, &mut w) }, OK);
        w
    }

    fn action(player: u16, seq: u32, kind: u8, payload: &[u8]) -> Vec<u8> {
        let mut a = tp_base::Writer::default();
        a.u64(0);
        a.u16(player);
        a.u32(seq);
        a.u8(kind);
        a.buf.extend_from_slice(payload);
        a.buf
    }

    unsafe fn frame(w: *mut c_void) -> Vec<u8> {
        let (mut p, mut n) = (std::ptr::null(), 0);
        assert_eq!(tp_frame_acquire(w, 0, &mut p, &mut n), OK);
        std::slice::from_raw_parts(p, n as usize).to_vec()
    }

    #[test]
    fn frames_move_and_match_velocity() {
        unsafe {
            let w = world();
            assert_eq!(tp_view_set(w, 0, 0, 0, 0, 2, 0), OK);
            tp_tick(w);
            let a = frame(w);
            tp_tick(w);
            let b = frame(w);
            let n = u32::from_le_bytes(a[8..12].try_into().unwrap()) as usize;
            assert!(n > 100);
            let i32_at = |f: &[u8], o: usize| i32::from_le_bytes(f[o..o + 4].try_into().unwrap());
            for i in 0..n {
                let o = FRAME_HEADER + i * BELT_ITEM;
                let (vx, vz) = (a[o + 14] as i8 as i32, a[o + 15] as i8 as i32);
                assert_ne!((vx, vz), (0, 0));
                assert_eq!(i32_at(&b, o), i32_at(&a, o) + vx);
                assert_eq!(i32_at(&b, o + 4), i32_at(&a, o + 4) + vz);
            }
            tp_world_free(w);
        }
    }

    #[test]
    fn actions_events_and_queries() {
        unsafe {
            let w = world();
            let mut build = tp_base::Writer::default();
            build.u16(0);
            build.u16(synth::CRATE);
            build.i32(20 * 256 + 128);
            build.i32(20 * 256 + 128);
            build.u8(0);
            build.u8(0);
            // The second build hits the same tile and must be refused.
            for seq in 0..2 {
                let a = action(0, seq, AC_BUILD, &build.buf);
                assert_eq!(tp_action_push(w, a.as_ptr(), a.len() as u32), OK);
            }
            let before = tp_query_chunk(w, 0, 0, 0, null_mut(), 0);
            tp_tick(w);
            assert_eq!(tp_query_chunk(w, 0, 0, 0, null_mut(), 0), before + ENTITY as i32);
            let mut buf = [0u8; 64];
            assert_eq!(tp_events_drain(w, buf.as_mut_ptr(), 8), E_SMALL);
            assert_eq!(tp_events_drain(w, buf.as_mut_ptr(), 64), 24);
            assert_eq!(buf[0], EV_BUILT);
            assert_eq!(tp_events_drain(w, buf.as_mut_ptr(), 64), 0);
            let id = u32::from_le_bytes(buf[6..10].try_into().unwrap());
            assert_eq!(tp_query_entity(w, id, null_mut(), 0), 22);
            let a = action(0, 2, AC_MINE, &id.to_le_bytes());
            tp_action_push(w, a.as_ptr(), a.len() as u32);
            // Truncated payload: dropped, not a crash.
            let a = action(0, 3, AC_BUILD, &[1]);
            tp_action_push(w, a.as_ptr(), a.len() as u32);
            tp_tick(w);
            assert_eq!(tp_query_entity(w, id, null_mut(), 0), E_NOT_FOUND);
            tp_world_free(w);
        }
    }

    #[test]
    fn replay_and_round_trip() {
        unsafe {
            let (a, b) = (world(), world());
            for _ in 0..500 { tp_tick(a); tp_tick(b); }
            assert_eq!(tp_checksum(a), tp_checksum(b));
            let p = std::env::temp_dir().join(format!("tp-ffi-{}.sav", std::process::id()));
            let p = p.to_str().unwrap();
            assert_eq!(tp_world_save(a, p.as_ptr(), p.len() as u32), OK);
            let mut c = null_mut();
            assert_eq!(tp_world_load(p.as_ptr(), p.len() as u32, &mut c), OK);
            std::fs::remove_file(p).unwrap();
            for _ in 0..500 { tp_tick(a); tp_tick(c); }
            assert_eq!(tp_checksum(a), tp_checksum(c));
            for w in [a, b, c] { tp_world_free(w); }
        }
    }

    #[test]
    fn triple_buffer_never_tears() {
        let t = Triple::new();
        std::thread::scope(|s| {
            s.spawn(|| for i in 0..200_000u32 {
                unsafe { t.publish(|b| { b.clear(); b.resize(64 + (i % 64) as usize, i as u8) }) };
            });
            for _ in 0..200_000 {
                let (p, n) = unsafe { t.acquire() };
                let b = unsafe { std::slice::from_raw_parts(p, n) };
                assert!(b.iter().all(|x| *x == b[0]));
            }
        });
    }

    #[test]
    fn header_matches_layout() {
        let header = include_str!("../include/throughput.h");
        for line in include_str!("layout.rs").lines() {
            let Some(rest) = line.strip_prefix("pub const ") else { continue };
            let (name, value) = (rest.split(':').next().unwrap(), rest.split(" = ").nth(1).unwrap());
            let value = value.trim_end_matches(';').replace("u16::MAX", "65535");
            let found = header.lines().any(|l| {
                l.strip_prefix(&format!("#define TP_{name} "))
                    .is_some_and(|v| v.trim_matches(['(', ')']) == value)
            });
            assert!(found, "TP_{name} = {value} missing from the header");
        }
    }
}
