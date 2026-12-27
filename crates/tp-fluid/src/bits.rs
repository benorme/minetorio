//! A set of dense indices visited in ascending order. Used for active lists:
//! the visiting order never depends on the order things were woken in.

#[derive(Default)]
pub(crate) struct Bits {
    words: Vec<u64>,
    count: u32,
}

impl Bits {
    /// Makes room for index `i`, so that `set` never allocates.
    pub fn reserve(&mut self, i: u32) {
        let need = i as usize / 64 + 1;
        if self.words.len() < need {
            self.words.resize(need, 0);
        }
    }

    #[inline]
    pub fn set(&mut self, i: u32) {
        let w = &mut self.words[i as usize / 64];
        let bit = 1 << (i % 64);
        self.count += (*w & bit == 0) as u32;
        *w |= bit;
    }

    #[inline]
    pub fn clear(&mut self, i: u32) {
        let w = &mut self.words[i as usize / 64];
        let bit = 1 << (i % 64);
        self.count -= (*w & bit != 0) as u32;
        *w &= !bit;
    }

    pub fn has(&self, i: u32) -> bool {
        self.words[i as usize / 64] >> (i % 64) & 1 != 0
    }

    pub fn len(&self) -> u32 {
        self.count
    }

    /// Lowest member that is at least `from`. Members added during a walk are
    /// seen if they are ahead of it.
    #[inline]
    pub fn next(&self, from: u32) -> Option<u32> {
        if self.count == 0 {
            return None;
        }
        let mut at = from as usize / 64;
        let mut w = *self.words.get(at)? & (!0 << (from % 64));
        while w == 0 {
            at += 1;
            w = *self.words.get(at)?;
        }
        Some(at as u32 * 64 + w.trailing_zeros())
    }
}
