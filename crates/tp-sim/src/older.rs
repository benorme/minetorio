//! Worlds of an older form: what their rules lack, and what is put right once they are read.
//!
//! A world keeps the rules it began with, in the prototype tables of its file. A field that
//! came later is not in them. It is taken from the rules that are kept on this computer, which
//! whoever opens the world hands over, for the thing of the same name. Where they do not have
//! that thing the value beside the field's declaration holds. The world's next save has it all.

use crate::combat_protos as fight;
use crate::proto::*;
use crate::world::World;
use std::cell::RefCell;
use std::collections::{BTreeMap, BTreeSet};
use tp_base::*;

/// What is done to a world of an older form, once, before its first tick. In the order of the
/// forms.
///
/// All of it is read by then, and its rules are filled up, so the prototypes and what follows
/// from them are today's, while what stands in the world was made by the older ones. Only
/// `World::restock` comes after it: what is behind the taps of the machines. A step does what
/// an action would do, by the same functions: these wake who waits, tell the host, and leave
/// nothing on the lists that are empty between ticks. It goes through things in the order of
/// their ids, and what it cannot keep in place it puts somewhere else, never away.
pub(crate) fn mend(w: &mut World, form: u32) {
    if form < form::PLACING {
        w.supply_anew();
    }
    if form < form::FLUIDS {
        w.join_pipes_anew();
        // Their steps are numbers of 24 bits now.
        w.arms_anew();
    }
}

/// The cores of robots, fights and space have copies of the specs in the rules, as they were
/// when the world was stored. Nothing changes them while a world runs, so they are taken from
/// the rules as they are now, before [`mend`].
pub(crate) fn respec(w: &mut World, told: &mut Vec<String>) {
    let fresh = World::new(w.protos.clone(), 0);
    let mut sky = fresh.space.core;
    // The one number that is the map's own.
    let own = w.space.core.tuning().spawn_scale_q16;
    sky.set_tuning(tp_space::Tuning { spawn_scale_q16: own, ..sky.tuning() });
    for (what, e) in [
        ("fights", w.combat.core.take_specs(fresh.combat.core)),
        ("robots", w.robots.logi.take_specs(fresh.robots.logi)),
        ("space", w.space.core.take_specs(sky)),
    ] {
        if let Err(e) = e {
            told.push(format!("{what}: go on by the rules they were stored with, {e:?}"));
        }
    }
    if !w.rails.nets.is_empty() {
        w.set_braking(w.rails.braking);
    }
}

/// What was done to a world of an older form when it was opened.
#[derive(Clone, Debug)]
pub struct Older {
    pub form: u32,
    /// In plain lines, for the log: which values of its rules came from where.
    pub told: Vec<String>,
}

/// From the numbers of one set of rules to those of another, by name.
pub struct Names {
    maps: [Vec<Option<u16>>; 15],
    /// They have the same things, so the same numbers.
    same: bool,
}

/// The places of the tables in `Names::maps`.
macro_rules! tables {
    ($($n:literal => $f:ident: $id:ident,)*) => {
        impl Names {
            pub fn new(old: &Prototypes, new: &Prototypes) -> Names {
                Names {
                    maps: [$(new.$f.iter().map(|(name, _)| old.$f.find(name).map(|i| i as u16)).collect()),*],
                    same: true $(&& old.$f.iter().map(|e| e.0).eq(new.$f.iter().map(|e| e.0)))*,
                }
            }
        }
        $(impl Rules for $id {
            const BY_NAME: bool = true;
            fn rename(&mut self, n: &Names) -> bool {
                if self.is_none() {
                    return true;
                }
                let to = n.maps[$n].get(self.idx()).copied().flatten();
                *self = to.map_or($id::NONE, |i| $id(i as _));
                to.is_some()
            }
            fn take(&mut self, _: &Self, _: &Taking, _: bool) {}
        })*
    };
}
tables! {
    0 => items: ItemId,
    1 => fluids: FluidId,
    2 => recipes: RecipeId,
    3 => qualities: QualityId,
    4 => tiles: TileId,
    5 => entities: EntityProtoId,
    6 => resources: ResourceId,
    7 => techs: TechId,
    8 => kinds: KindId,
    9 => virtual_signals: VirtualSignalId,
    10 => equipment: EquipmentId,
    11 => asteroid_chunks: AsteroidChunkId,
    12 => locations: LocationId,
    13 => routes: RouteId,
    14 => ammo_categories: AmmoCategoryId,
}

impl Names {
    /// Of a signal, which is a kind and a place in its table.
    pub(crate) fn signal(&self, kind: u8, i: &mut u16) -> bool {
        use crate::signals::SignalKind as K;
        let Some(table) = K::ALL.into_iter().find(|k| *k as u8 == kind).and_then(|k| match k {
            K::Virtual => Some(9),
            K::Item => Some(0),
            K::Fluid => Some(1),
            K::Recipe => Some(2),
            K::Entity => Some(5),
            K::Location => Some(12),
            K::Chunk => Some(11),
            K::Quality => Some(3),
        }) else {
            return false;
        };
        let to = self.maps[table].get(*i as usize).copied().flatten();
        *i = to.unwrap_or(u16::MAX);
        to.is_some()
    }
}

/// What an older world's rules take from the kept ones, and an account of it.
pub struct Taking {
    pub form: u32,
    /// Both have the same things in every table, so lists without names are the same as well.
    pub same: bool,
    /// By field: whether it was taken, and how often.
    took: RefCell<BTreeMap<(&'static str, bool), usize>>,
    unknown: RefCell<BTreeSet<String>>,
}
impl Taking {
    pub fn copy<T: Rules>(&self, what: &'static str, mine: &mut T, new: &T) {
        let took = T::BY_NAME || self.same && mine.fits(new);
        if took {
            *mine = new.clone();
        }
        *self.took.borrow_mut().entry((what, took)).or_default() += 1;
    }
}

/// [`Rules::rename`] and [`Rules::take`] for a list of columns.
macro_rules! rename_columns {
    (($s:expr, $n:expr) $($f:ident $([$($note:tt)*])*),* $(,)?) => { $($crate::older::Rules::rename(&mut $s.$f, $n);)* };
}
macro_rules! take_columns {
    (($s:expr, $new:expr, $of:ident, $paired:expr) $($f:ident $([$($note:tt)*])*),* $(,)?) => {
        $($crate::take_noted!(&mut $s.$f, &$new.$f, $of, $paired, stringify!($f), $([$($note)*])*);)*
    };
}

/// What the prototype tables are made of.
pub trait Rules: Clone {
    /// Whether all it refers to is found by name. False for the specs of other crates, which
    /// are places in their own lists: they are only taken from rules with the same things.
    const BY_NAME: bool;
    /// Gives ids the numbers they have in the older world. False if this is about something
    /// that world does not have.
    fn rename(&mut self, n: &Names) -> bool;
    /// Takes the fields that are younger than the world. `paired`: `self` and `new` are known
    /// to be about the same thing, so their lists go together place by place.
    fn take(&mut self, new: &Self, of: &Taking, paired: bool);
    /// Places in one mean the same in the other: only asked where `BY_NAME` is false.
    fn fits(&self, _new: &Self) -> bool {
        true
    }
}

/// Goes by the notes of one field: see [`tp_base::stored`].
#[macro_export]
macro_rules! take_noted {
    ($mine:expr, $new:expr, $of:ident, $paired:expr, $what:expr,) => {
        $crate::older::Rules::take($mine, $new, $of, $paired)
    };
    ($mine:expr, $new:expr, $of:ident, $paired:expr, $what:expr, [gone $old:ty, before $form:expr] $($more:tt)*) => {
        $crate::take_noted!($mine, $new, $of, $paired, $what, $($more)*)
    };
    ($mine:expr, $new:expr, $of:ident, $paired:expr, $what:expr, [since $form:expr $(, else $v:expr)?] $($more:tt)*) => {
        $crate::take_noted!(@if $form, $mine, $new, $of, $paired, $what, $($more)*)
    };
    ($mine:expr, $new:expr, $of:ident, $paired:expr, $what:expr, [was $old:ty, before $form:expr, $f:expr] $($more:tt)*) => {
        $crate::take_noted!(@if $form, $mine, $new, $of, $paired, $what, $($more)*)
    };
    ($mine:expr, $new:expr, $of:ident, $paired:expr, $what:expr, [anew, before $form:expr] $($more:tt)*) => {
        $crate::take_noted!(@if $form, $mine, $new, $of, $paired, $what, $($more)*)
    };
    (@if $form:expr, $mine:expr, $new:expr, $of:ident, $paired:expr, $what:expr, $($more:tt)*) => {
        if $of.form < $form {
            $of.copy($what, $mine, $new);
        } else {
            $crate::take_noted!($mine, $new, $of, $paired, $what, $($more)*)
        }
    };
}

macro_rules! plain {
    ($($t:ty),*) => {$(
        impl Rules for $t {
            const BY_NAME: bool = true;
            fn rename(&mut self, _: &Names) -> bool { true }
            fn take(&mut self, _: &Self, _: &Taking, _: bool) {}
        }
    )*};
}
plain!(u8, u16, u32, u64, i32, i64, f64, bool, String, Pos, Dir, Named);

/// What refers to places in lists that have no names.
macro_rules! nameless {
    ($($t:ty),*) => {$(
        impl Rules for $t {
            const BY_NAME: bool = false;
            fn rename(&mut self, _: &Names) -> bool { true }
            fn take(&mut self, _: &Self, _: &Taking, _: bool) {}
        }
    )*};
}
nameless!(tp_space::Tuning, tp_space::Kind, tp_space::LocationSpec, tp_space::RouteSpec);
nameless!(fight::Settings, fight::Tuning, fight::BodySpec, fight::ShotSpec, fight::PatchSpec, fight::AmmoSpec, fight::TurretSpec);
nameless!(fight::CreatureSpec, fight::NestSpec, fight::BodySpecId, fight::AmmoSpecId, fight::TurretSpecId);

impl<A: Rules, B: Rules> Rules for (A, B) {
    const BY_NAME: bool = A::BY_NAME && B::BY_NAME;
    fn rename(&mut self, n: &Names) -> bool {
        self.0.rename(n) & self.1.rename(n)
    }
    fn take(&mut self, new: &Self, of: &Taking, paired: bool) {
        self.0.take(&new.0, of, paired);
        self.1.take(&new.1, of, paired);
    }
}

/// What the older world does not have is left out.
impl<T: Rules> Rules for Vec<T> {
    const BY_NAME: bool = T::BY_NAME;
    fn rename(&mut self, n: &Names) -> bool {
        self.retain_mut(|x| x.rename(n));
        true
    }
    fn take(&mut self, new: &Self, of: &Taking, paired: bool) {
        if paired && self.len() == new.len() {
            self.iter_mut().zip(new).for_each(|(a, b)| a.take(b, of, true));
        }
    }
    fn fits(&self, new: &Self) -> bool {
        self.len() == new.len()
    }
}
impl<K: Rules + Ord, V: Rules> Rules for BTreeMap<K, V> {
    const BY_NAME: bool = K::BY_NAME && V::BY_NAME;
    fn rename(&mut self, n: &Names) -> bool {
        let all = std::mem::take(self).into_iter();
        *self = all.filter_map(|(mut k, mut v)| (k.rename(n) & v.rename(n)).then_some((k, v))).collect();
        true
    }
    fn take(&mut self, new: &Self, of: &Taking, _: bool) {
        self.iter_mut().for_each(|(k, v)| if let Some(x) = new.get(k) { v.take(x, of, true) });
    }
}
impl<T: Rules> Rules for Table<T> {
    const BY_NAME: bool = T::BY_NAME;
    fn rename(&mut self, n: &Names) -> bool {
        self.retain(|row| row.rename(n));
        true
    }
    fn take(&mut self, new: &Self, of: &Taking, _: bool) {
        self.each(|name, row| match new.find(name) {
            Some(i) => row.take(&new[i], of, true),
            None => drop(of.unknown.borrow_mut().insert(name.into())),
        });
    }
}

/// Fills up the tables of a world of an older form, and says in plain lines what came from
/// where. Whoever does this decides for the world, for good: its next save has the values.
pub(crate) fn fill(p: &mut Prototypes, form: u32, rules: Option<&Prototypes>) -> Vec<String> {
    let Some(rules) = rules else {
        return vec!["no rules are kept here: what its own rules lack has the stated values".into()];
    };
    let names = Names::new(p, rules);
    let of = Taking { form, same: names.same, took: RefCell::default(), unknown: RefCell::default() };
    if names.same {
        p.take(rules, &of, true);
    } else {
        let mut rules = rules.clone();
        rules.rename(&names);
        p.take(&rules, &of, false);
    }
    p.index();
    let took = of.took.into_inner();
    let from = |taken| if taken { "from the kept rules" } else { "the stated value, for the kept rules have other things" };
    let mut said: Vec<String> = took.iter().map(|(&(what, taken), n)| format!("{what}: {}, {n} times", from(taken))).collect();
    let unknown = of.unknown.into_inner();
    if !took.is_empty() && !names.same {
        if !unknown.is_empty() {
            let some: Vec<&str> = unknown.iter().map(String::as_str).take(20).collect();
            said.push(format!("not in the kept rules, or there made of what this world does not have, so with the stated values: {} things, {}", unknown.len(), some.join(", ")));
        }
    }
    said
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::snap::Snap;
    use crate::testing::protos;

    const OLD: u32 = form::FIRST;
    const NEW: u32 = OLD + 1;

    crate::rule_struct! {
        /// As a later form may have it.
        #[derive(Clone, Debug, Default, PartialEq)]
        struct Part {
            weight: u32,
            made_of: ItemId [since NEW, else ItemId(1)],
            count: u32 [since NEW, else 7],
        }
    }
    crate::rule_enum! {
        #[derive(Clone, Debug, PartialEq)]
        enum Kind {
            0 => Wheel { parts: Vec<Part> },
            1 => Slab { depth: u32 [since NEW, else 3] },
        }
    }
    impl Default for Kind {
        fn default() -> Kind {
            Kind::Slab { depth: 0 }
        }
    }

    fn part(weight: u32, made_of: u16, count: u32) -> Part {
        Part { weight, made_of: ItemId(made_of), count }
    }
    fn kinds(rows: Vec<(&str, Kind)>) -> Table<Kind> {
        Table::new(rows.into_iter().map(|(n, k)| (n.to_string(), k)).collect()).unwrap()
    }
    /// The rows as a file of the older form has them.
    fn read(t: &Table<Kind>) -> Table<Kind> {
        let mut w = Writer::default();
        t.iter().map(|(n, _)| n.to_string()).collect::<Vec<_>>().put(&mut w);
        w.u32(t.len() as u32);
        for (_, k) in t.iter() {
            match k {
                Kind::Wheel { parts } => {
                    w.u8(0);
                    w.u32(parts.len() as u32);
                    parts.iter().for_each(|p| w.u32(p.weight));
                }
                Kind::Slab { .. } => w.u8(1),
            }
        }
        let r = &mut Reader::of_form(&w.buf, OLD);
        let t = Snap::get(r).unwrap();
        assert!(r.is_done());
        t
    }
    fn taking(same: bool) -> Taking {
        Taking { form: OLD, same, took: RefCell::default(), unknown: RefCell::default() }
    }

    #[test]
    fn what_a_row_lacks_comes_from_the_row_of_the_same_name() {
        let old = kinds(vec![
            ("cart", Kind::Wheel { parts: vec![part(5, 0, 0), part(6, 0, 0)] }),
            ("lost", Kind::Wheel { parts: vec![part(8, 0, 0)] }),
            ("odd", Kind::Wheel { parts: vec![part(9, 0, 0)] }),
            ("table", Kind::Slab { depth: 0 }),
        ]);
        let mut mine = read(&old);
        // As they are read, the stated values.
        assert_eq!(mine[0], Kind::Wheel { parts: vec![part(5, 1, 7), part(6, 1, 7)] });
        assert_eq!(mine[3], Kind::Slab { depth: 3 });

        // The kept rules have one item more before the others, and rows in other places.
        let world = protos();
        let mut kept = protos();
        let mut items: Vec<_> = kept.items.iter().map(|(n, i)| (n.to_string(), i.clone())).collect();
        items.push(("aa-first".into(), ItemProto::default()));
        kept.items = Table::new(items).unwrap();
        let there = |n: &str| kept.item(n).unwrap().0;
        assert_ne!(there("ratchet"), world.item("ratchet").unwrap().0);
        let mut rules = kinds(vec![
            ("another", Kind::Slab { depth: 90 }),
            ("cart", Kind::Wheel { parts: vec![part(50, there("ratchet"), 2), part(60, there("ash"), 4)] }),
            ("odd", Kind::Wheel { parts: vec![part(9, there("aa-first"), 2)] }),
            ("table", Kind::Slab { depth: 11 }),
        ]);
        let names = Names::new(&world, &kept);
        assert!(!names.same);
        rules.rename(&names);
        let of = taking(false);
        mine.take(&rules, &of, false);
        let id = |n: &str| world.item(n).unwrap().0;
        // Only the younger fields, with the numbers this world has for the items.
        assert_eq!(mine[0], Kind::Wheel { parts: vec![part(5, id("ratchet"), 2), part(6, id("ash"), 4)] });
        assert_eq!(mine[3], Kind::Slab { depth: 11 });
        // What the kept rules do not have, or make of something that is not here, stays.
        assert_eq!(mine[1], Kind::Wheel { parts: vec![part(8, 1, 7)] });
        assert_eq!(mine[2], Kind::Wheel { parts: vec![part(9, 1, 7)] });
        assert_eq!(of.unknown.into_inner().into_iter().collect::<Vec<_>>(), ["lost"]);
        assert_eq!(of.took.into_inner()[&("Kind.Slab.depth", true)], 1);
    }

    #[test]
    fn a_world_of_todays_form_takes_nothing() {
        let mut mine = kinds(vec![("table", Kind::Slab { depth: 4 })]);
        let of = Taking { form: NEW, ..taking(true) };
        mine.take(&kinds(vec![("table", Kind::Slab { depth: 11 })]), &of, true);
        assert_eq!(mine[0], Kind::Slab { depth: 4 });
        assert!(of.took.into_inner().is_empty());
    }

    #[test]
    fn places_in_nameless_lists_need_the_same_things() {
        let of = |same| taking(same);
        let (mut mine, new) = (vec![fight::BodySpec::default()], vec![fight::BodySpec::default(), fight::BodySpec::default()]);
        of(true).copy("bodies", &mut mine, &new);
        assert_eq!(mine.len(), 1);
        mine.push(fight::BodySpec::default());
        let one = vec![fight::BodySpec { health: 77, ..Default::default() }; 2];
        of(false).copy("bodies", &mut mine, &one);
        assert_ne!(mine[0].health, 77);
        of(true).copy("bodies", &mut mine, &one);
        assert_eq!(mine[0].health, 77);
    }
}
