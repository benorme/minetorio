//! A set of dense indices visited in ascending order. Used for active lists:
//! the visiting order never depends on the order things were woken in, and a
//! walk costs a look at every 64th index and at every member.

#[derive(Default)]
pub struct Bits {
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
    pub fn is_empty(&self) -> bool {
        self.count == 0
    }

    /// Members in ascending order.
    pub fn iter(&self) -> impl Iterator<Item = u32> + '_ {
        let mut at = 0;
        std::iter::from_fn(move || {
            let i = self.next(at)?;
            at = i + 1;
            Some(i)
        })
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

#[cfg(test)]
mod tests {
    use super::Bits;

    #[test]
    fn members_come_in_order_whatever_the_order_they_went_in() {
        let mut b = Bits::default();
        b.reserve(300);
        assert_eq!(b.next(0), None);
        for i in [300, 0, 64, 63, 200, 64] {
            b.set(i);
        }
        assert_eq!((b.len(), b.iter().collect::<Vec<_>>()), (5, vec![0, 63, 64, 200, 300]));
        b.clear(64);
        b.clear(65);
        assert_eq!((b.len(), b.next(64), b.has(63), b.has(64)), (4, Some(200), true, false));
        b.set(210);
        assert_eq!((b.next(201), b.next(301)), (Some(210), None));
    }
}
