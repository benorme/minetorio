//! Errors and panic safety at the boundary.
//!
//! Every exported function runs inside [`call`] or [`on_world`]. A panic is
//! caught there, its message kept with the world, and the world refuses
//! everything afterwards: its state may be half way through a change.

use crate::layout::*;
use std::any::Any;
use std::borrow::Cow;
use std::cell::{Cell, RefCell};
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::sync::{LockResult, Once, OnceLock};

pub struct Fail {
    pub code: i32,
    why: Cow<'static, str>,
}

pub fn fail<T>(code: i32, why: impl Into<Cow<'static, str>>) -> Result<T, Fail> {
    Err(Fail { code, why: why.into() })
}

thread_local! {
    static LAST: RefCell<Cow<'static, str>> = const { RefCell::new(Cow::Borrowed("")) };
    /// Message and location of a panic on its way out, set by the hook.
    static PANIC: RefCell<Option<String>> = const { RefCell::new(None) };
    static INSIDE: Cell<bool> = const { Cell::new(false) };
}

pub fn last_error<T>(f: impl FnOnce(&str) -> T) -> T {
    LAST.with_borrow(|s| f(s))
}

/// Set once, by the first panic on a world.
#[derive(Default)]
pub struct Poison(OnceLock<String>);

impl Poison {
    pub fn check(&self) -> Result<(), Fail> {
        match self.0.get() {
            Some(why) => fail(E_POISONED, why.clone()),
            None => Ok(()),
        }
    }

    /// Unwrap a lock taken for this world. A poisoned lock means some thread is
    /// unwinding through `call` right now and is about to record why.
    pub fn locked<G>(&self, r: LockResult<G>) -> Result<G, Fail> {
        match r {
            Ok(g) => self.check().map(|()| g),
            Err(_) => fail(E_POISONED, self.0.wait().clone()),
        }
    }
}

/// The payload of a panic does not say where it happened; the hook does.
fn install_hook() {
    static ONCE: Once = Once::new();
    ONCE.call_once(|| {
        let before = std::panic::take_hook();
        std::panic::set_hook(Box::new(move |info| {
            if INSIDE.get() {
                let at = info.location().map_or(String::new(), |l| format!(" at {}:{}", l.file(), l.line()));
                PANIC.set(Some(format!("panic{at}: {}", text(info.payload()))));
            }
            before(info);
        }));
    });
}

fn text(p: &(dyn Any + Send)) -> &str {
    p.downcast_ref::<&str>().copied().or(p.downcast_ref::<String>().map(String::as_str)).unwrap_or("no message")
}

/// Run `f`, turning a panic into `E_POISONED` and recording any error text.
pub fn call<T>(poison: Option<&Poison>, f: impl FnOnce() -> Result<T, Fail>) -> Result<T, i32> {
    install_hook();
    INSIDE.set(true);
    let r = catch_unwind(AssertUnwindSafe(f));
    INSIDE.set(false);
    let r = r.unwrap_or_else(|payload| {
        let why = PANIC.take().unwrap_or_else(|| text(&*payload).to_string());
        if let Some(p) = poison {
            // An earlier panic on another thread keeps its place.
            let _ = p.0.set(why.clone());
        }
        fail(E_POISONED, why)
    });
    r.map_err(|e| {
        LAST.set(e.why);
        e.code
    })
}
