//! C ABI of the simulation core (docs/DESIGN.md section 12). The contract with
//! callers, threads and locks included, is `include/throughput.h`.
//!
//! Two worlds stand behind it: `real` (a `tp_sim::World`) and `synth` (the demo
//! world, bundle path `demo`).

mod backend;
mod detail;
mod encode;
mod frames;
mod guard;
mod land;
pub mod layout;
mod live;
mod marks;
mod parts;
mod real;
mod sections;
mod synth;
#[cfg(test)]
mod older_scenes;
#[cfg(test)]
mod older_tests;
#[cfg(test)]
mod tests;

use crate::backend::{Core, SaveCopy, ViewParams};
use frames::Triple;
use guard::{fail, Fail, Poison};
use layout::*;
use marks::Marks;
use std::ffi::c_void;
use std::fs::File;
use std::io::{ErrorKind, Read};
use std::sync::atomic::{AtomicU32, AtomicU64, AtomicUsize, Ordering::Relaxed};
use std::sync::{Mutex, MutexGuard, RwLock, RwLockReadGuard, RwLockWriteGuard};
use std::time::Instant;
use tp_base::{Reader, Snapshot, Writer};
use tp_import::export::{self, ExportError, Watch};
use tp_sim::action::PushError;
use tp_sim::{Action, Event};

type Res<T> = Result<T, Fail>;

struct View {
    params: Mutex<Option<ViewParams>>,
    frames: Triple,
}

/// Lock order: `turn`, `core`, then any one of the small ones.
struct Handle {
    poison: Poison,
    core: RwLock<Box<dyn Core>>,
    /// Held while waiting for `core`. Without it a clock that is behind, and
    /// so ticks without a pause, takes the lock again before anyone who waits
    /// for it has woken up, and a save or a chunk waits for many ticks.
    turn: Mutex<()>,
    /// Pushed but not yet handed to the world. A tick of 0 means the next one.
    actions: Mutex<Vec<Action>>,
    /// Taken out of the world but not yet by the host.
    events: Mutex<Vec<Event>>,
    views: [View; MAX_VIEWS],
    now: AtomicU64,
    surfaces: AtomicUsize,
    last_ns: AtomicU64,
    avg_ns: AtomicU64,
    avg_frame_ns: AtomicU64,
    frame_bytes: AtomicU32,
    /// See `tp_world_told`.
    told: String,
}

impl Handle {
    fn new(mut core: Box<dyn Core>) -> Handle {
        let mut events = Vec::new();
        core.take_events(&mut events);
        Handle {
            poison: Poison::default(),
            now: AtomicU64::new(core.now()),
            surfaces: AtomicUsize::new(core.surfaces()),
            core: RwLock::new(core),
            turn: Mutex::default(),
            actions: Mutex::default(),
            events: Mutex::new(events),
            views: std::array::from_fn(|_| View { params: Mutex::new(None), frames: Triple::new() }),
            last_ns: AtomicU64::new(0),
            avg_ns: AtomicU64::new(0),
            avg_frame_ns: AtomicU64::new(0),
            frame_bytes: AtomicU32::new(0),
            told: String::new(),
        }
    }

    fn read(&self) -> Res<RwLockReadGuard<'_, Box<dyn Core>>> {
        let _turn = self.lock(&self.turn)?;
        self.poison.locked(self.core.read())
    }
    fn write(&self) -> Res<RwLockWriteGuard<'_, Box<dyn Core>>> {
        let _turn = self.lock(&self.turn)?;
        self.poison.locked(self.core.write())
    }
    fn lock<'a, T>(&self, m: &'a Mutex<T>) -> Res<MutexGuard<'a, T>> {
        self.poison.locked(m.lock())
    }

    /// Hand queued actions to the world, which orders them itself.
    fn flush_actions(&self, core: &mut dyn Core) -> Res<()> {
        let mut queue = self.lock(&self.actions)?;
        for mut a in queue.drain(..) {
            if a.tick == 0 {
                a.tick = core.now();
            }
            let (player, seq) = (a.player, a.seq);
            if let Err(e) = core.push(a) {
                let reason = match e {
                    PushError::Late => REJECT_LATE,
                    PushError::Duplicate => REJECT_DUPLICATE,
                };
                self.lock(&self.events)?.push(Event::ActionRejected { player, seq, reason });
            }
        }
        Ok(())
    }

    fn tick(&self) -> Res<()> {
        let start = Instant::now();
        let mut core = self.write()?;
        self.flush_actions(&mut **core)?;
        core.tick();
        core.take_events(&mut *self.lock(&self.events)?);
        let filling = Instant::now();
        let mut bytes = 0;
        for (i, v) in self.views.iter().enumerate() {
            let Some(p) = *self.lock(&v.params)? else { continue };
            // SAFETY: the world write lock makes this the only producer.
            bytes += unsafe { v.frames.publish(|back, buf| core.frame(i, &p, back, buf)) };
        }
        self.surfaces.store(core.surfaces(), Relaxed);
        self.now.store(core.now(), Relaxed);
        drop(core);
        let smooth = |cell: &AtomicU64, ns: u64| {
            let avg = cell.load(Relaxed);
            cell.store(if avg == 0 { ns } else { (avg * 63 + ns) / 64 }, Relaxed);
        };
        let ns = start.elapsed().as_nanos() as u64;
        self.last_ns.store(ns, Relaxed);
        smooth(&self.avg_ns, ns);
        smooth(&self.avg_frame_ns, filling.elapsed().as_nanos() as u64);
        self.frame_bytes.store(bytes as u32, Relaxed);
        Ok(())
    }

    fn copy(&self) -> Res<SaveCopy> {
        let mut core = self.write()?;
        self.flush_actions(&mut **core)?;
        let events = self.lock(&self.events)?;
        Ok(core.copy(&events))
    }

    /// Whole events that fit in `cap` bytes; with no `cap`, all of them.
    fn drain(&self, cap: Option<usize>) -> Res<Vec<u8>> {
        let mut queue = self.lock(&self.events)?;
        let mut w = Writer::default();
        let mut n = 0;
        for e in queue.iter() {
            let before = w.buf.len();
            e.save(&mut w);
            if cap.is_some_and(|cap| w.buf.len() > cap) {
                w.buf.truncate(before);
                break;
            }
            n += 1;
        }
        if n == 0 && !queue.is_empty() {
            return fail(E_SMALL, "the buffer is smaller than one event");
        }
        if cap.is_some() {
            queue.drain(..n);
        }
        Ok(w.buf)
    }

    fn stats(&self) -> Res<Vec<u8>> {
        let ((entities, items), t) = {
            let core = self.read()?;
            (core.counts(), core.stage_times())
        };
        let mut s = Writer::default();
        s.u64(self.now.load(Relaxed));
        s.u32(entities);
        s.u32(items);
        s.u64(self.last_ns.load(Relaxed));
        s.u64(self.avg_ns.load(Relaxed));
        s.u32(self.frame_bytes.load(Relaxed));
        s.u32(self.lock(&self.events)?.len() as u32);
        s.u64(self.avg_frame_ns.load(Relaxed));
        for v in [t.ticks, t.events_fired, t.woken, t.deferred, t.popped] {
            s.u64(v);
        }
        s.u32(t.ns.len() as u32);
        debug_assert_eq!(s.buf.len(), STATS);
        t.ns.iter().for_each(|n| s.u64(*n));
        Ok(s.buf)
    }
}

// --- arguments ----------------------------------------------------------------

unsafe fn input<'a>(p: *const u8, len: u32) -> Res<&'a [u8]> {
    if p.is_null() {
        return fail(E_ARG, "null input pointer");
    }
    Ok(std::slice::from_raw_parts(p, len as usize))
}

unsafe fn text<'a>(p: *const u8, len: u32) -> Res<&'a str> {
    std::str::from_utf8(input(p, len)?).or_else(|_| fail(E_ARG, "the text is not UTF-8"))
}

/// Copy out, or report the size when `buf` is null.
unsafe fn output(data: &[u8], buf: *mut u8, cap: u32) -> Res<i32> {
    if !buf.is_null() {
        if data.len() > cap as usize {
            return fail(E_SMALL, "the output buffer is too small");
        }
        std::ptr::copy_nonoverlapping(data.as_ptr(), buf, data.len());
    }
    Ok(data.len() as i32)
}

/// The range keeps `chunk * 32 * 256` inside i32.
fn chunk_in_range(cx: i32, cz: i32) -> Res<()> {
    let ok = |c: i32| (-0x3_FFFF..=0x3_FFFF).contains(&c);
    if ok(cx) && ok(cz) { Ok(()) } else { fail(E_ARG, "chunk coordinates out of range") }
}

fn code(r: Result<i32, i32>) -> i32 {
    r.unwrap_or_else(|e| e)
}

/// Run `f` on a live, healthy world with panics contained.
unsafe fn on_world<T>(w: *mut c_void, f: impl FnOnce(&Handle) -> Res<T>) -> Result<T, i32> {
    let h = w.cast::<Handle>().as_ref();
    guard::call(h.map(|h| &h.poison), || {
        let Some(h) = h else { return fail(E_ARG, "null world") };
        h.poison.check()?;
        f(h)
    })
}

type Opened = (Box<dyn Core>, String);

unsafe fn open(p: *const u8, len: u32, out: *mut *mut c_void, make: impl FnOnce(&str) -> Res<Opened>) -> i32 {
    code(guard::call(None, || {
        let path = text(p, len)?;
        if out.is_null() {
            return fail(E_ARG, "null output pointer");
        }
        let (core, told) = make(path)?;
        let h = Handle { told, ..Handle::new(core) };
        *out = Box::into_raw(Box::new(h)).cast();
        Ok(OK)
    }))
}

// --- the C functions ------------------------------------------------------------

#[no_mangle]
pub extern "C" fn tp_abi_version() -> u32 {
    ABI_VERSION
}

#[no_mangle]
pub unsafe extern "C" fn tp_last_error(buf: *mut u8, cap: u32) -> i32 {
    guard::last_error(|s| {
        if buf.is_null() {
            return s.len() as i32;
        }
        let n = (0..=s.len().min(cap as usize)).rev().find(|&n| s.is_char_boundary(n)).unwrap_or(0);
        std::ptr::copy_nonoverlapping(s.as_ptr(), buf, n);
        n as i32
    })
}

#[no_mangle]
pub unsafe extern "C" fn tp_world_from_bundle(p: *const u8, len: u32, out: *mut *mut c_void) -> i32 {
    open(p, len, out, |path| match synth::World::from_path(path) {
        Some(Ok(demo)) => Ok((Box::new(demo), String::new())),
        Some(Err(why)) => fail(E_ARG, why),
        None => match tp_import::load_bundle(path) {
            Ok(world) => Ok((Box::new(real::Real::new(world)), String::new())),
            Err(e @ tp_import::ImportError::Io { .. }) => fail(E_IO, e.to_string()),
            Err(e) => fail(E_FORMAT, e.to_string()),
        },
    })
}

/// `watch` is two numbers: how far it is, in thousandths, and a wish to stop.
#[no_mangle]
pub unsafe extern "C" fn tp_export_assemble(
    raw: *const u8, raw_len: u32, script_output: *const u8, script_output_len: u32,
    bundle: *const u8, bundle_len: u32, watch: *mut u32,
) -> i32 {
    code(guard::call(None, || {
        let (raw, script_output) = (text(raw, raw_len)?, text(script_output, script_output_len)?);
        let bundle = text(bundle, bundle_len)?;
        if watch.is_null() || !watch.is_aligned() {
            return fail(E_ARG, "watch is null or not aligned");
        }
        let watch = Watch { done: AtomicU32::from_ptr(watch), stop: AtomicU32::from_ptr(watch.add(1)) };
        match export::assemble(raw.as_ref(), script_output.as_ref(), bundle.as_ref(), &watch) {
            Ok(()) => Ok(OK),
            Err(ExportError::Stopped) => fail(E_STOPPED, "stopped"),
            Err(ExportError::Io { error, .. }) if error.kind() == ErrorKind::StorageFull => fail(E_IO, "the disk is full"),
            Err(e @ ExportError::Io { .. }) => fail(E_IO, e.to_string()),
            Err(e @ ExportError::Bad { .. }) => fail(E_FORMAT, e.to_string()),
        }
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_world_load(p: *const u8, len: u32, out: *mut *mut c_void) -> i32 {
    tp_world_open(p, len, std::ptr::null_mut(), out)
}

/// The form of a stored world: 0 for today's, else that of an older one that opens.
#[no_mangle]
pub unsafe extern "C" fn tp_world_form(p: *const u8, len: u32) -> i32 {
    code(guard::call(None, || {
        let path = text(p, len)?;
        let mut head = [0; tp_sim::world::HEAD];
        let read = File::open(path).and_then(|mut f| f.read_exact(&mut head));
        match read {
            Err(e) if e.kind() == ErrorKind::UnexpectedEof => return fail(E_FORMAT, format!("{path}: Truncated")),
            Err(e) => return fail(E_IO, format!("{path}: {e}")),
            Ok(()) if synth::World::wrote(&head) => return Ok(0),
            Ok(()) => {}
        }
        match tp_sim::World::form_of(&head) {
            Ok(tp_sim::world::SNAPSHOT_VERSION) => Ok(0),
            Ok(older) => Ok(older as i32),
            Err(e) => fail(E_FORMAT, format!("{path}: {e:?}")),
        }
    }))
}

/// As `tp_world_load`. What the rules of a world of an older form lack is taken from those of
/// the world `rules`, which may be null.
#[no_mangle]
pub unsafe extern "C" fn tp_world_open(p: *const u8, len: u32, rules: *mut c_void, out: *mut *mut c_void) -> i32 {
    open(p, len, out, |path| {
        let bytes = std::fs::read(path).or_else(|e| fail(E_IO, format!("{path}: {e}")))?;
        if synth::World::wrote(&bytes) {
            return match synth::World::load(&bytes) {
                Ok(w) => Ok((Box::new(w), String::new())),
                Err(e) => fail(E_FORMAT, format!("{path}: {e:?}")),
            };
        }
        let rules = match rules.cast::<Handle>().as_ref() {
            Some(h) => {
                h.poison.check()?;
                Some(h.read()?)
            }
            None => None,
        };
        match tp_sim::World::open(&bytes, rules.as_ref().and_then(|r| r.rules())) {
            Ok((w, older)) => Ok((Box::new(real::Real::new(w)), older.map_or(String::new(), |o| o.told.join("\n")))),
            Err(e) => fail(E_FORMAT, format!("{path}: {e:?}")),
        }
    })
}

/// For the log: what was done to a world of an older form when it was opened.
#[no_mangle]
pub unsafe extern "C" fn tp_world_told(w: *mut c_void, buf: *mut u8, cap: u32) -> i32 {
    code(on_world(w, |h| output(h.told.as_bytes(), buf, cap)))
}

/// A new world with the prototypes of `w` and nothing built; `open` is 0 for one that
/// knows nothing, or it knows all that opens something and no bonus.
#[no_mangle]
pub unsafe extern "C" fn tp_world_fresh(w: *mut c_void, open: u32, out: *mut *mut c_void) -> i32 {
    code(on_world(w, |h| match h.read()?.fresh(open != 0) {
        Some(core) => {
            out.write(Box::into_raw(Box::new(Handle::new(core))).cast());
            Ok(OK)
        }
        None => fail(E_ARG, "the demo cannot be begun anew"),
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_world_copy(w: *mut c_void, out: *mut *mut c_void) -> i32 {
    code(on_world(w, |h| {
        if out.is_null() {
            return fail(E_ARG, "null output pointer");
        }
        out.write(Box::into_raw(Box::new(h.copy()?)).cast());
        Ok(OK)
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_copy_write(copy: *mut c_void, p: *const u8, len: u32) -> i32 {
    code(guard::call(None, || {
        let path = text(p, len)?;
        let Some(write) = copy.cast::<SaveCopy>().as_ref() else { return fail(E_ARG, "null copy") };
        match File::create(path).and_then(|mut f| write(&mut f)) {
            Ok(()) => Ok(OK),
            Err(e) if e.kind() == ErrorKind::StorageFull => fail(E_IO, "the disk is full"),
            Err(e) => fail(E_IO, e.to_string()),
        }
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_copy_free(copy: *mut c_void) {
    if !copy.is_null() {
        let _ = guard::call(None, || {
            drop(Box::from_raw(copy.cast::<SaveCopy>()));
            Ok(())
        });
    }
}

#[no_mangle]
pub unsafe extern "C" fn tp_world_free(w: *mut c_void) {
    if !w.is_null() {
        let _ = guard::call(None, || {
            drop(Box::from_raw(w.cast::<Handle>()));
            Ok(())
        });
    }
}

#[no_mangle]
pub unsafe extern "C" fn tp_tick(w: *mut c_void) -> i32 {
    code(on_world(w, |h| h.tick().map(|()| OK)))
}

#[no_mangle]
pub unsafe extern "C" fn tp_now(w: *mut c_void) -> u64 {
    on_world(w, |h| Ok(h.now.load(Relaxed))).unwrap_or_else(|e| e as i64 as u64)
}

#[no_mangle]
pub unsafe extern "C" fn tp_checksum(w: *mut c_void) -> u64 {
    on_world(w, |h| Ok(h.read()?.checksum())).unwrap_or_else(|e| e as i64 as u64)
}

#[no_mangle]
pub unsafe extern "C" fn tp_action_push(w: *mut c_void, buf: *const u8, len: u32) -> i32 {
    code(on_world(w, |h| {
        let mut r = Reader::new(input(buf, len)?);
        match Action::load(&mut r) {
            Ok(a) if r.is_done() => h.lock(&h.actions)?.push(a),
            Ok(_) => return fail(E_FORMAT, "bytes after the action"),
            Err(e) => return fail(E_FORMAT, format!("action: {e:?}")),
        }
        Ok(OK)
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_events_drain(w: *mut c_void, buf: *mut u8, cap: u32) -> i32 {
    code(on_world(w, |h| {
        let data = h.drain((!buf.is_null()).then_some(cap as usize))?;
        output(&data, buf, cap)
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_view_set(
    w: *mut c_void, view: u32, surface: u16, cx: i32, cz: i32, near: u16, items: u16,
) -> i32 {
    code(on_world(w, |h| {
        let Some(v) = h.views.get(view as usize) else { return fail(E_ARG, "no such view") };
        chunk_in_range(cx, cz)?;
        if surface as usize >= h.surfaces.load(Relaxed) {
            return fail(E_ARG, "no such surface");
        }
        *h.lock(&v.params)? = Some(ViewParams { surface, cx, cz, near: near.min(MAX_NEAR), items: items.min(near).min(MAX_NEAR) });
        Ok(OK)
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_frame_acquire(
    w: *mut c_void, view: u32, ptr: *mut *const u8, len: *mut u32,
) -> i32 {
    code(on_world(w, |h| {
        let Some(v) = h.views.get(view as usize) else { return fail(E_ARG, "no such view") };
        if ptr.is_null() || len.is_null() {
            return fail(E_ARG, "null output pointer");
        }
        let (p, n) = v.frames.acquire();
        *ptr = p;
        *len = n as u32;
        Ok(OK)
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_query_chunk(
    w: *mut c_void, surface: u16, cx: i32, cz: i32, buf: *mut u8, cap: u32,
) -> i32 {
    code(on_world(w, |h| {
        chunk_in_range(cx, cz)?;
        if surface as usize >= h.surfaces.load(Relaxed) {
            return fail(E_ARG, "no such surface");
        }
        let mut data = Writer { buf: Vec::with_capacity(CHUNK_TILES_BYTES + 4 + 64 * ENTITY) };
        let core = h.read()?;
        match core.land(surface, cx, cz) {
            Some(make) => {
                // Takes longer than reading, and the next tick waits for readers.
                drop(core);
                make(&mut data);
            }
            None => core.chunk(surface, cx, cz, &mut data),
        }
        output(&data.buf, buf, cap)
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_query_planned(
    w: *mut c_void, surface: u16, cx: i32, cz: i32, buf: *mut u8, cap: u32,
) -> i32 {
    code(on_world(w, |h| {
        chunk_in_range(cx, cz)?;
        if surface as usize >= h.surfaces.load(Relaxed) {
            return fail(E_ARG, "no such surface");
        }
        let mut data = Writer::default();
        h.read()?.planned(surface, cx, cz, &mut data);
        output(&data.buf, buf, cap)
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_query_entity(w: *mut c_void, entity: u32, buf: *mut u8, cap: u32) -> i32 {
    code(on_world(w, |h| {
        let data = h.read()?.entity(entity);
        data.map_or_else(|| fail(E_NOT_FOUND, "no such entity"), |d| output(&d, buf, cap))
    }))
}

/// `PART_RESEARCH`, and as `PART_RECIPES` what its players can make by hand.
#[no_mangle]
pub unsafe extern "C" fn tp_query_force(w: *mut c_void, force: u32, buf: *mut u8, cap: u32) -> i32 {
    code(on_world(w, |h| {
        let data = u8::try_from(force).ok().map(|f| h.read().map(|c| c.force(f))).transpose()?.flatten();
        data.map_or_else(|| fail(E_NOT_FOUND, "no such force"), |d| output(&d, buf, cap))
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_query_marks(
    w: *mut c_void, surface: u16, cx: i32, cz: i32, buf: *mut u8, cap: u32,
) -> i32 {
    code(on_world(w, |h| {
        chunk_in_range(cx, cz)?;
        marks_of(h, |core, from, m| core.marks(surface, (cx, cz), from, m), buf, cap)
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_query_marks_of(w: *mut c_void, ids: *const u32, n: u32, buf: *mut u8, cap: u32) -> i32 {
    code(on_world(w, |h| {
        if ids.is_null() {
            return fail(E_ARG, "null input pointer");
        }
        // Copied, as the caller need not align them.
        let ids: Vec<u32> = (0..n as usize).map(|i| ids.add(i).read_unaligned()).collect();
        marks_of(h, |core, from, m| core.marks_of(&ids, from, m), buf, cap)
    }))
}

/// In as many goes as it takes, so that a tick can come in between.
unsafe fn marks_of(h: &Handle, go: impl Fn(&dyn Core, u32, &mut Marks) -> Option<u32>, buf: *mut u8, cap: u32) -> Res<i32> {
    let (mut m, mut from) = (Marks::new(), Some(0));
    while let Some(at) = from {
        from = go(&**h.read()?, at, &mut m);
    }
    output(&m.done(), buf, cap)
}

#[no_mangle]
pub unsafe extern "C" fn tp_query_wiring(w: *mut c_void, kind: u32, from: u32, to: u32, buf: *mut u8, cap: u32) -> i32 {
    code(on_world(w, |h| {
        let Some(kind) = u8::try_from(kind).ok().filter(|k| *k <= WIRE_GREEN) else { return fail(E_ARG, "no such wire") };
        let data = h.read()?.wiring(kind, from, to);
        data.map_or_else(|| fail(E_NOT_FOUND, "no such entity"), |d| output(&d, buf, cap))
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_query_copying(w: *mut c_void, from: u32, to: u32) -> i32 {
    code(on_world(w, |h| {
        let over = h.read()?.copying(from, to);
        over.map_or_else(|| fail(E_NOT_FOUND, "no such entity"), |o| Ok(o as i32))
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_proto_table(w: *mut c_void, kind: u32, buf: *mut u8, cap: u32) -> i32 {
    code(on_world(w, |h| {
        let data = h.read()?.table(kind);
        data.map_or_else(|| fail(E_ARG, "no such table"), |d| output(&d, buf, cap))
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_player_force(w: *mut c_void, player: u16) -> i32 {
    code(on_world(w, |h| Ok(h.read()?.player_force(player) as i32)))
}

/// A tick waits only while the figures are taken together, not while they are written down.
#[no_mangle]
pub unsafe extern "C" fn tp_statistics(w: *mut c_void, question: *const u8, len: u32, buf: *mut u8, cap: u32) -> i32 {
    code(on_world(w, |h| {
        let told = h.read()?.tell(text(question, len)?);
        output(told.or_else(|e| fail(E_ARG, e))?().as_bytes(), buf, cap)
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_query_seen(w: *mut c_void, force: u8, surface: u16, buf: *mut u8, cap: u32) -> i32 {
    code(on_world(w, |h| {
        let data = h.read()?.seen(force, surface);
        output(&data, buf, cap)
    }))
}

#[no_mangle]
pub unsafe extern "C" fn tp_stats(w: *mut c_void, buf: *mut u8, cap: u32) -> i32 {
    code(on_world(w, |h| output(&h.stats()?, buf, cap)))
}
