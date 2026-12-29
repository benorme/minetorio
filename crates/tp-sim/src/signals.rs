//! The one place where things of the world become signals and back.
//!
//! A signal is a kind, a prototype of that kind and a quality. Ids are dense:
//! `base * qualities + rank`, where `base` counts prototypes in display order
//! and `rank` counts qualities from the lowest level. They follow from the
//! prototype tables alone, so every peer has the same ones.

use crate::older::{Names, Rules, Taking};
use crate::proto::{Prototypes, Table};
use crate::snap::Snap;
use tp_base::*;
use tp_circuit::{SignalId, SignalInfo, SignalTable};

/// What a signal stands for. The index refers to the table of that kind.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
#[repr(u8)]
pub enum SignalKind {
    /// `SignalProtos::virtuals`.
    Virtual = 0,
    Item = 1,
    Fluid = 2,
    Recipe = 3,
    Entity = 4,
    /// `Prototypes::locations`.
    Location = 5,
    /// `Prototypes::asteroid_chunks`.
    Chunk = 6,
    Quality = 7,
}
impl SignalKind {
    /// In default display order.
    pub const ALL: [SignalKind; 8] = {
        use SignalKind::*;
        [Virtual, Item, Fluid, Recipe, Entity, Location, Chunk, Quality]
    };
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct SignalRef {
    pub kind: SignalKind,
    pub index: u16,
    pub quality: QualityId,
}

/// Values of [`VirtualProto::special`].
pub mod special {
    pub const NONE: u8 = 0;
    pub const EACH: u8 = 1;
    pub const ANYTHING: u8 = 2;
    pub const EVERYTHING: u8 = 3;
}

rule_struct! {
    /// A signal that is only a name.
    #[derive(Clone, Copy, Debug, Default)]
    pub struct VirtualProto {
        /// See [`special`].
        pub special: u8,
        /// It colours lamps.
        pub is_colour: bool,
        /// `0xRRGGBB`.
        pub colour: u32,
    }
}

rule_struct! {
    /// Where something stands in the lists a player picks from: groups are
    /// numbered in the order they are shown, rows likewise over all groups.
    #[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
    pub struct Place {
        /// A [`SignalKind`], and the index in the table of that kind.
        pub kind: u8,
        pub index: u16,
        pub group: u16,
        pub row: u16,
    }
}

/// Signal data in [`Prototypes`].
#[derive(Clone, Debug, Default)]
pub struct SignalProtos {
    /// The names of `Prototypes::virtual_signals` with what the sim needs.
    pub virtuals: Table<VirtualProto>,
    /// `(kind, index)` in display order. What is not listed comes after, by
    /// kind and index.
    pub order: Vec<(u8, u16)>,
    /// Virtual signals, items, fluids and recipes, as they are shown; what the game hides in its lists is not among them.
    pub places: Vec<Place>,
    /// What each group is called in the prototypes, by its number.
    pub groups: Vec<String>,
    // Derived by `Prototypes::index`.
    /// Base of each prototype, by kind.
    base: [Vec<u32>; 8],
    of_base: Vec<(SignalKind, u16)>,
    /// Rank of each quality, and the reverse.
    rank: Vec<u8>,
    by_rank: Vec<QualityId>,
}

macro_rules! columns {
    ($m:ident!($($to:tt)*)) => { $m!(($($to)*) virtuals, order, places [since form::MENUS], groups [since form::MENUS]) };
}
impl Snap for SignalProtos {
    fn put(&self, w: &mut Writer) {
        columns!(put_columns!(self, w, Snap));
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let mut s = SignalProtos::default();
        columns!(get_columns!(s, r, Snap));
        Ok(s)
    }
    fn feed(&self, h: &mut Hasher64) {
        columns!(feed_columns!(self, h, Snap));
    }
}
impl Rules for SignalProtos {
    const BY_NAME: bool = true;
    /// Things here are a kind and a place in its table.
    fn rename(&mut self, n: &Names) -> bool {
        self.virtuals.rename(n);
        self.order.retain_mut(|(kind, i)| n.signal(*kind, i));
        self.places.retain_mut(|p| n.signal(p.kind, &mut p.index));
        true
    }
    fn take(&mut self, new: &Self, of: &Taking, paired: bool) {
        columns!(take_columns!(self, new, of, paired));
    }
}

impl SignalProtos {
    /// `sizes` are the table lengths by kind, `levels` those of the qualities.
    pub(crate) fn index(&mut self, sizes: [usize; 8], levels: &[u32]) {
        self.by_rank = (0..levels.len().max(1)).map(|q| QualityId(q as u8)).collect();
        self.by_rank.sort_by_key(|q| (levels.get(q.idx()).copied().unwrap_or(0), *q));
        self.rank = vec![0; self.by_rank.len()];
        for (i, q) in self.by_rank.iter().enumerate() {
            self.rank[q.idx()] = i as u8;
        }
        self.base = sizes.map(|n| vec![u32::MAX; n]);
        self.of_base.clear();
        let rest = SignalKind::ALL.iter().flat_map(|&k| (0..sizes[k as usize]).map(move |i| (k as u8, i as u16)));
        for (kind, i) in self.order.iter().copied().chain(rest) {
            let slot = self.base.get_mut(kind as usize).and_then(|b| b.get_mut(i as usize));
            if let Some(slot) = slot.filter(|b| **b == u32::MAX) {
                *slot = self.of_base.len() as u32;
                self.of_base.push((SignalKind::ALL[kind as usize], i));
            }
        }
    }

    /// The lowest quality, which signals without a quality of their own have.
    pub fn plain(&self) -> QualityId {
        self.by_rank.first().copied().unwrap_or(QualityId(0))
    }
    /// `NONE` for an unknown prototype or quality.
    #[inline]
    pub fn id(&self, kind: SignalKind, index: usize, quality: QualityId) -> SignalId {
        match (self.base[kind as usize].get(index), self.rank.get(quality.idx())) {
            (Some(b), Some(&q)) => SignalId(b * self.rank.len() as u32 + q as u32),
            _ => SignalId::NONE,
        }
    }
    #[inline]
    pub fn item(&self, item: ItemId, quality: QualityId) -> SignalId {
        self.id(SignalKind::Item, item.idx(), quality)
    }
    /// Where a sorted inventory has an item: by display order, then by quality.
    pub fn sort_key(&self, item: ItemId, quality: QualityId) -> (u32, u32) {
        let (id, n) = (self.item(item, quality).0, self.rank.len().max(1) as u32);
        (id / n, if crate::tune::SORT_BEST_LAST { id % n } else { n - id % n })
    }
    pub fn fluid(&self, fluid: FluidId) -> SignalId {
        self.id(SignalKind::Fluid, fluid.idx(), self.plain())
    }
    /// A virtual signal by name, the three special ones included.
    pub fn named(&self, name: &str) -> SignalId {
        self.virtuals.find(name).map_or(SignalId::NONE, |i| self.virtual_id(i))
    }
    pub fn virtual_id(&self, i: usize) -> SignalId {
        match self.virtuals.get(i).map(|v| v.special) {
            Some(special::EACH) => SignalId::EACH,
            Some(special::ANYTHING) => SignalId::ANYTHING,
            Some(special::EVERYTHING) => SignalId::EVERYTHING,
            _ => self.id(SignalKind::Virtual, i, self.plain()),
        }
    }
    /// What an id stands for; `None` for special, blank and unknown ones.
    #[inline]
    pub fn decode(&self, s: SignalId) -> Option<SignalRef> {
        let n = self.by_rank.len() as u32;
        let &(kind, index) = self.of_base.get((s.0.checked_div(n)?) as usize)?;
        Some(SignalRef { kind, index, quality: self.by_rank[(s.0 % n) as usize] })
    }
    /// Whether an id may appear in settings.
    pub fn is_known(&self, s: SignalId) -> bool {
        s.is_none() || s.is_special() || self.decode(s).is_some()
    }
    /// Kind and index of each base, in id order.
    pub fn bases(&self) -> &[(SignalKind, u16)] {
        &self.of_base
    }
    /// Signals that colour lamps, in display order.
    pub(crate) fn colours(&self) -> impl Iterator<Item = (SignalId, u32)> + '_ {
        let mapped = self.of_base.iter().filter(|b| b.0 == SignalKind::Virtual).map(|b| b.1 as usize);
        mapped.filter(|&i| self.virtuals[i].is_colour).map(|i| (self.virtual_id(i), self.virtuals[i].colour))
    }

    /// What selector combinators need to know.
    pub(crate) fn table(&self, p: &Prototypes) -> SignalTable {
        let mut info = Vec::with_capacity(self.of_base.len() * self.by_rank.len());
        for (base, &(kind, i)) in self.of_base.iter().enumerate() {
            let item = (kind == SignalKind::Item).then(|| &p.items[i as usize]);
            let stack_size = item.map_or(0, |x| x.stack_size.min(i32::MAX as u32) as i32);
            // --- space ---
            let rocket_capacity = item.map_or(0, |_| p.rocket_load(ItemId(i)).min(i32::MAX as u32) as i32);
            for &quality in &self.by_rank {
                info.push(SignalInfo { base: base as u32, quality, stack_size, rocket_capacity });
            }
        }
        SignalTable::new(info, p.qualities.iter().map(|q| q.1.level).collect())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ids_are_dense_ordered_and_reversible() {
        let v = |special| VirtualProto { special, ..Default::default() };
        let names = vec![("mark-a".into(), v(0)), ("mark-all".into(), v(special::EVERYTHING)), ("mark-b".into(), v(0))];
        let mut s = SignalProtos { virtuals: Table::new(names).unwrap(), order: vec![(0, 2), (1, 1), (9, 0)], ..Default::default() };
        // The second quality is the lower one.
        s.index([3, 2, 1, 0, 0, 0, 0, 2], &[5, 0]);
        let mut seen = vec![];
        for kind in SignalKind::ALL {
            for i in 0..3 {
                for q in 0..2 {
                    let id = s.id(kind, i, QualityId(q));
                    if id.is_some() {
                        assert_eq!(s.decode(id), Some(SignalRef { kind, index: i as u16, quality: QualityId(q) }));
                        seen.push(id.0);
                    }
                }
            }
        }
        seen.sort_unstable();
        assert_eq!(seen, (0..16).collect::<Vec<u32>>());
        assert_eq!(s.named("mark-b"), SignalId(0));
        assert_eq!(s.item(ItemId(1), QualityId(0)), SignalId(3));
        assert_eq!(s.named("mark-all"), SignalId::EVERYTHING);
        assert!(s.named("mark-z").is_none() && s.is_known(SignalId::EACH) && !s.is_known(SignalId(16)));
        assert_eq!(s.plain(), QualityId(1));
    }
}
