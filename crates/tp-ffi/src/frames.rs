//! Lock-free triple buffer: one producer (the tick thread), one consumer.

use std::cell::UnsafeCell;
use std::sync::atomic::{AtomicU8, Ordering};

const FRESH: u8 = 4;

pub struct Triple {
    bufs: [UnsafeCell<Vec<u8>>; 3],
    /// Index of the idle middle buffer, plus `FRESH` when it is unread.
    middle: AtomicU8,
    back: UnsafeCell<u8>,
    front: UnsafeCell<u8>,
}

// SAFETY: `back` and its buffer belong to the producer, `front` and its buffer
// to the consumer, and ownership moves only through the atomic swap on `middle`.
unsafe impl Sync for Triple {}

impl Triple {
    pub fn new() -> Triple {
        let empty = || UnsafeCell::new(vec![0u8; crate::layout::FRAME_HEADER]);
        Triple {
            bufs: [empty(), empty(), empty()],
            middle: AtomicU8::new(1),
            back: UnsafeCell::new(0),
            front: UnsafeCell::new(2),
        }
    }

    /// `fill` gets the number of the buffer and what it held when it was last
    /// published; it returns a count that is passed on.
    ///
    /// # Safety
    /// Only one thread may publish at a time.
    pub unsafe fn publish(&self, fill: impl FnOnce(usize, &mut Vec<u8>) -> usize) -> usize {
        let back = &mut *self.back.get();
        let buf = &mut *self.bufs[*back as usize].get();
        let written = fill(*back as usize, buf);
        *back = self.middle.swap(*back | FRESH, Ordering::AcqRel) & 3;
        written
    }

    /// Latest complete frame; valid until the next `acquire`.
    ///
    /// # Safety
    /// Only one thread may acquire at a time.
    pub unsafe fn acquire(&self) -> (*const u8, usize) {
        let front = &mut *self.front.get();
        if self.middle.load(Ordering::Relaxed) & FRESH != 0 {
            *front = self.middle.swap(*front, Ordering::AcqRel) & 3;
        }
        let buf = &*self.bufs[*front as usize].get();
        (buf.as_ptr(), buf.len())
    }
}
