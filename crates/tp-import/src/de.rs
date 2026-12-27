//! A small layer over `serde` that carries a context through deserialization,
//! so names become ids, unknown fields are counted and lists accept `{}`
//! while a line is parsed, without a second pass or a DOM.
//!
//! [`record!`] declares an object record, [`row!`] a positional row and
//! [`named!`] an enum written by name (or by its `defines` number).

use crate::names::*;
use serde::de::{DeserializeSeed, Deserializer, Error, IgnoredAny, MapAccess, SeqAccess, Visitor};
use serde_json::value::RawValue;
use std::borrow::Cow;
use std::cell::RefCell;
use std::collections::BTreeMap;
use std::fmt;
use std::marker::PhantomData;
use std::ops::Deref;
use tp_base::*;

/// `(where, what)` to number of times.
pub type Counts = BTreeMap<(&'static str, String), u64>;

/// What did not fit, counted while reading.
#[derive(Clone, Default, Debug)]
pub struct Drift {
    /// Record kind, field name: a field the reader does not know.
    pub unknown_fields: Counts,
    /// Enum, value: a value the reader does not know (read as `Other`).
    pub unknown_values: Counts,
    /// Table, name: a name without a prototype (read as the `NONE` id).
    pub unresolved: Counts,
    /// Entity type, field: a known field this type's record does not carry.
    pub uncarried: Counts,
}
impl Drift {
    pub fn is_empty(&self) -> bool {
        [&self.unknown_fields, &self.unknown_values, &self.unresolved, &self.uncarried].iter().all(|c| c.is_empty())
    }
}

/// Context of one read: the name tables and the drift counters.
pub struct Cx<'n> {
    pub names: &'n Names,
    pub drift: RefCell<Drift>,
}
impl<'n> Cx<'n> {
    pub fn new(names: &'n Names) -> Self {
        Cx { names, drift: RefCell::default() }
    }
    #[cold]
    pub fn unknown_field(&self, record: &'static str, field: &str) {
        *self.drift.borrow_mut().unknown_fields.entry((record, field.into())).or_default() += 1;
    }
    #[cold]
    pub fn unknown_value(&self, what: &'static str, value: String) {
        *self.drift.borrow_mut().unknown_values.entry((what, value)).or_default() += 1;
    }
    #[cold]
    pub fn unresolved(&self, table: &'static str, name: &str) {
        *self.drift.borrow_mut().unresolved.entry((table, name.into())).or_default() += 1;
    }
    #[cold]
    pub fn uncarried(&self, field: &'static str, kind: &str) {
        *self.drift.borrow_mut().uncarried.entry((field, kind.into())).or_default() += 1;
    }
}

/// Deserialize with a context.
pub trait De<'de>: Sized {
    fn de<D: Deserializer<'de>>(d: D, cx: &Cx) -> Result<Self, D::Error>;
}

pub struct Seed<'c, 'n, T>(&'c Cx<'n>, PhantomData<T>);
impl<'c, 'n, T> Seed<'c, 'n, T> {
    pub fn new(cx: &'c Cx<'n>) -> Self {
        Seed(cx, PhantomData)
    }
}
impl<'de, T: De<'de>> DeserializeSeed<'de> for Seed<'_, '_, T> {
    type Value = T;
    #[inline]
    fn deserialize<D: Deserializer<'de>>(self, d: D) -> Result<T, D::Error> {
        T::de(d, self.0)
    }
}

/// Parse one JSON text.
pub fn from_str<'de, T: De<'de>>(s: &'de str, cx: &Cx) -> serde_json::Result<T> {
    let mut d = serde_json::Deserializer::from_str(s);
    let v = T::de(&mut d, cx)?;
    d.end()?;
    Ok(v)
}

/// True for a field that was not in the record.
pub trait Unset {
    fn unset(&self) -> bool;
}
impl<T> Unset for Option<T> {
    fn unset(&self) -> bool {
        self.is_none()
    }
}
impl<T> Unset for Vec<T> {
    fn unset(&self) -> bool {
        self.is_empty()
    }
}
impl<K, V> Unset for Map<K, V> {
    fn unset(&self) -> bool {
        self.0.is_empty()
    }
}
impl Unset for u8 {
    fn unset(&self) -> bool {
        *self == 0
    }
}
impl Unset for bool {
    fn unset(&self) -> bool {
        !*self
    }
}

// --- numbers and text -----------------------------------------------------------

struct Int;
impl Visitor<'_> for Int {
    type Value = i64;
    fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("a whole number")
    }
    #[inline]
    fn visit_i64<E>(self, v: i64) -> Result<i64, E> {
        Ok(v)
    }
    #[inline]
    fn visit_u64<E: Error>(self, v: u64) -> Result<i64, E> {
        i64::try_from(v).map_err(|_| E::custom("number too large"))
    }
    fn visit_f64<E: Error>(self, v: f64) -> Result<i64, E> {
        // Large whole numbers may be written with an exponent.
        if v.fract() == 0.0 && v.abs() < 9e15 {
            Ok(f2i(v))
        } else {
            Err(E::custom(format_args!("{v} is not a whole number")))
        }
    }
}
macro_rules! ints {
    ($($t:ty),*) => {$(
        impl<'de> De<'de> for $t {
            #[inline]
            fn de<D: Deserializer<'de>>(d: D, _: &Cx) -> Result<Self, D::Error> {
                let v = d.deserialize_any(Int)?;
                <$t>::try_from(v).map_err(|_| D::Error::custom(format_args!("{v} is out of range")))
            }
        }
    )*};
}
ints!(i64, i32, u64, u32, u16, u8);

struct Float;
impl Visitor<'_> for Float {
    type Value = f64;
    fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("a number")
    }
    fn visit_i64<E>(self, v: i64) -> Result<f64, E> {
        Ok(v as f64)
    }
    fn visit_u64<E>(self, v: u64) -> Result<f64, E> {
        Ok(v as f64)
    }
    fn visit_f64<E>(self, v: f64) -> Result<f64, E> {
        Ok(v)
    }
}
impl<'de> De<'de> for f64 {
    fn de<D: Deserializer<'de>>(d: D, _: &Cx) -> Result<Self, D::Error> {
        d.deserialize_any(Float)
    }
}
impl<'de> De<'de> for bool {
    fn de<D: Deserializer<'de>>(d: D, _: &Cx) -> Result<Self, D::Error> {
        <bool as serde::Deserialize>::deserialize(d)
    }
}

/// Text borrowed from the line, or owned when it held an escape.
#[derive(Clone, Default, Debug, PartialEq, Eq)]
pub struct Str<'a>(pub Cow<'a, str>);
impl Deref for Str<'_> {
    type Target = str;
    fn deref(&self) -> &str {
        &self.0
    }
}
struct Text;
impl<'de> Visitor<'de> for Text {
    type Value = Str<'de>;
    fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("text")
    }
    #[inline]
    fn visit_borrowed_str<E>(self, v: &'de str) -> Result<Str<'de>, E> {
        Ok(Str(Cow::Borrowed(v)))
    }
    fn visit_str<E>(self, v: &str) -> Result<Str<'de>, E> {
        Ok(Str(Cow::Owned(v.into())))
    }
}
impl<'de> De<'de> for Str<'de> {
    #[inline]
    fn de<D: Deserializer<'de>>(d: D, _: &Cx) -> Result<Self, D::Error> {
        d.deserialize_str(Text)
    }
}

/// A value kept as its JSON text: free-form data, or too rare to model.
#[derive(Clone, Copy, Debug)]
pub struct Json<'a>(pub &'a RawValue);
impl<'de> De<'de> for Json<'de> {
    fn de<D: Deserializer<'de>>(d: D, _: &Cx) -> Result<Self, D::Error> {
        <&RawValue as serde::Deserialize>::deserialize(d).map(Json)
    }
}

// --- containers -----------------------------------------------------------------

impl<'de, T: De<'de>> De<'de> for Option<T> {
    #[inline]
    fn de<D: Deserializer<'de>>(d: D, cx: &Cx) -> Result<Self, D::Error> {
        T::de(d, cx).map(Some)
    }
}
impl<'de, T: De<'de>> De<'de> for Box<T> {
    fn de<D: Deserializer<'de>>(d: D, cx: &Cx) -> Result<Self, D::Error> {
        T::de(d, cx).map(Box::new)
    }
}

struct List<'c, 'n, T>(&'c Cx<'n>, PhantomData<T>);
impl<'de, T: De<'de>> Visitor<'de> for List<'_, '_, T> {
    type Value = Vec<T>;
    fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("a list")
    }
    fn visit_seq<A: SeqAccess<'de>>(self, mut s: A) -> Result<Vec<T>, A::Error> {
        let mut v = Vec::new();
        while let Some(x) = s.next_element_seed(Seed::new(self.0))? {
            v.push(x);
        }
        Ok(v)
    }
    // The game cannot tell an empty list from an empty object.
    fn visit_map<A: MapAccess<'de>>(self, mut m: A) -> Result<Vec<T>, A::Error> {
        while let Some(k) = m.next_key_seed(Seed::<Str>::new(self.0))? {
            self.0.unknown_field("object in place of a list", &k);
            m.next_value::<IgnoredAny>()?;
        }
        Ok(Vec::new())
    }
}
impl<'de, T: De<'de>> De<'de> for Vec<T> {
    fn de<D: Deserializer<'de>>(d: D, cx: &Cx) -> Result<Self, D::Error> {
        d.deserialize_any(List(cx, PhantomData))
    }
}

/// An object used as a map. Sorted by key, since key order means nothing.
#[derive(Clone, Debug)]
pub struct Map<K, V>(pub Vec<(K, V)>);
impl<K, V> Default for Map<K, V> {
    fn default() -> Self {
        Map(Vec::new())
    }
}
impl<K, V> Deref for Map<K, V> {
    type Target = [(K, V)];
    fn deref(&self) -> &[(K, V)] {
        &self.0
    }
}
/// A map key made from its text.
pub trait Key: Ord {
    fn key(name: &str, cx: &Cx) -> Self;
}
impl Key for String {
    fn key(name: &str, _: &Cx) -> Self {
        name.into()
    }
}
impl Key for u32 {
    fn key(name: &str, cx: &Cx) -> Self {
        name.parse().unwrap_or_else(|_| {
            cx.unknown_value("number used as a key", name.into());
            0
        })
    }
}
struct Entries<'c, 'n, K, V>(&'c Cx<'n>, PhantomData<(K, V)>);
impl<'de, K: Key, V: De<'de>> Visitor<'de> for Entries<'_, '_, K, V> {
    type Value = Map<K, V>;
    fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("an object")
    }
    fn visit_map<A: MapAccess<'de>>(self, mut m: A) -> Result<Self::Value, A::Error> {
        let mut v = Vec::new();
        while let Some(k) = m.next_key_seed(Seed::<Str>::new(self.0))? {
            v.push((K::key(&k, self.0), m.next_value_seed(Seed::new(self.0))?));
        }
        v.sort_by(|a, b| a.0.cmp(&b.0));
        Ok(Map(v))
    }
    fn visit_seq<A: SeqAccess<'de>>(self, mut s: A) -> Result<Self::Value, A::Error> {
        match s.next_element::<IgnoredAny>()? {
            None => Ok(Map::default()),
            Some(_) => Err(A::Error::custom("a list in place of an object")),
        }
    }
}
impl<'de, K: Key, V: De<'de>> De<'de> for Map<K, V> {
    fn de<D: Deserializer<'de>>(d: D, cx: &Cx) -> Result<Self, D::Error> {
        d.deserialize_any(Entries(cx, PhantomData))
    }
}

// --- names ----------------------------------------------------------------------

struct Named<'c, 'n, K>(&'c Cx<'n>, PhantomData<K>);
impl<K: Key> Visitor<'_> for Named<'_, '_, K> {
    type Value = K;
    fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("a prototype name")
    }
    #[inline]
    fn visit_str<E>(self, v: &str) -> Result<K, E> {
        Ok(K::key(v, self.0))
    }
}
macro_rules! ids {
    ($($t:ty: $table:ident $what:literal),* $(,)?) => {$(
        impl Key for $t {
            #[inline]
            fn key(name: &str, cx: &Cx) -> Self {
                match cx.names.$table.find(name) {
                    Some(i) => Self(i as _),
                    None => {
                        cx.unresolved($what, name);
                        Self::NONE
                    }
                }
            }
        }
        impl<'de> De<'de> for $t {
            #[inline]
            fn de<D: Deserializer<'de>>(d: D, cx: &Cx) -> Result<Self, D::Error> {
                d.deserialize_str(Named(cx, PhantomData))
            }
        }
    )*};
}
ids! {
    ItemId: items "item", FluidId: fluids "fluid", RecipeId: recipes "recipe", QualityId: qualities "quality",
    TileId: tiles "tile", EntityProtoId: entities "entity", TypeId: types "entity type", ForceId: forces "force",
    TechId: technologies "technology", VirtualSignalId: virtual_signals "virtual signal",
    EquipmentId: equipment "equipment", AsteroidChunkId: asteroid_chunks "asteroid chunk",
    LocationId: locations "space location", RouteId: routes "space connection",
    AmmoCategoryId: ammo_categories "ammo category",
}

// --- declaring records ----------------------------------------------------------

/// The JSON key of a field: its own name unless another is given.
macro_rules! json_key {
    ($f:ident) => {
        stringify!($f)
    };
    ($f:ident $key:literal) => {
        $key
    };
}

/// An object with named fields. `field = "key": Type` renames. Absent fields
/// keep their default; unknown ones are counted under the record's name.
macro_rules! record {
    ($(#[$m:meta])* pub struct $N:ident $(<$lt:lifetime>)? {
        $($(#[$fm:meta])* $f:ident $(= $key:literal)?: $t:ty),* $(,)?
    }) => {
        $(#[$m])*
        #[derive(Clone, Default, Debug)]
        pub struct $N $(<$lt>)? { $($(#[$fm])* pub $f: $t),* }
        $crate::de::record!(@impl $N [$($lt)?] $($f $($key)?),*);
    };
    (@impl $N:ident [] $($rest:tt)*) => {
        $crate::de::record!(@body [$N] $N $($rest)*);
    };
    (@impl $N:ident [$lt:lifetime] $($rest:tt)*) => {
        $crate::de::record!(@body [$N<'de>] $N $($rest)*);
    };
    (@body [$T:ty] $N:ident $($f:ident $($key:literal)?),*) => {
        impl<'de> $crate::de::De<'de> for $T {
            fn de<D: serde::de::Deserializer<'de>>(d: D, cx: &$crate::de::Cx) -> Result<Self, D::Error> {
                // Filled in place: some records are kilobytes wide, and a value
                // returned through the parser's layers is copied at each.
                struct V<'o, 'c, 'n, T>(&'o mut T, &'c $crate::de::Cx<'n>);
                impl<'de> serde::de::Visitor<'de> for V<'_, '_, '_, $T> {
                    type Value = ();
                    fn expecting(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
                        f.write_str(concat!("an object (", stringify!($N), ")"))
                    }
                    fn visit_map<A: serde::de::MapAccess<'de>>(self, mut m: A) -> Result<(), A::Error> {
                        let V(out, cx) = self;
                        while let Some(k) = m.next_key_seed($crate::de::Seed::<$crate::de::Str>::new(cx))? {
                            match &*k {
                                $($crate::de::json_key!($f $($key)?) => {
                                    out.$f = m.next_value_seed($crate::de::Seed::new(cx))?
                                })*
                                other => {
                                    cx.unknown_field(stringify!($N), other);
                                    m.next_value::<serde::de::IgnoredAny>()?;
                                }
                            }
                        }
                        Ok(())
                    }
                    // An empty object that came out as `[]`.
                    fn visit_seq<A: serde::de::SeqAccess<'de>>(self, mut s: A) -> Result<(), A::Error> {
                        match s.next_element::<serde::de::IgnoredAny>()? {
                            None => Ok(()),
                            Some(_) => Err(serde::de::Error::custom(concat!("a list in place of ", stringify!($N)))),
                        }
                    }
                }
                let mut out = <$T>::default();
                d.deserialize_any(V(&mut out, cx))?;
                Ok(out)
            }
        }
    };
}

/// A positional row. Fields after `;` may be missing at the end of the row.
macro_rules! row {
    ($(#[$m:meta])* pub struct $N:ident $(<$lt:lifetime>)? {
        $($(#[$fm:meta])* $f:ident: $t:ty),* $(; $($(#[$om:meta])* $o:ident: $ot:ty),*)?
    }) => {
        $(#[$m])*
        #[derive(Clone, Default, Debug)]
        pub struct $N $(<$lt>)? { $($(#[$fm])* pub $f: $t,)* $($($(#[$om])* pub $o: $ot),*)? }
        $crate::de::row!(@impl $N [$($lt)?] [$($f),*] [$($($o),*)?]);
    };
    (@impl $N:ident [] $f:tt $o:tt) => { $crate::de::row!(@body [$N] $N $f $o); };
    (@impl $N:ident [$lt:lifetime] $f:tt $o:tt) => { $crate::de::row!(@body [$N<'de>] $N $f $o); };
    (@body [$T:ty] $N:ident [$($f:ident),*] [$($o:ident),*]) => {
        impl<'de> $crate::de::De<'de> for $T {
            fn de<D: serde::de::Deserializer<'de>>(d: D, cx: &$crate::de::Cx) -> Result<Self, D::Error> {
                struct V<'c, 'n>(&'c $crate::de::Cx<'n>);
                impl<'de> serde::de::Visitor<'de> for V<'_, '_> {
                    type Value = $T;
                    fn expecting(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
                        f.write_str(concat!("a row (", stringify!($N), ")"))
                    }
                    #[allow(unused_mut)]
                    fn visit_seq<A: serde::de::SeqAccess<'de>>(self, mut s: A) -> Result<Self::Value, A::Error> {
                        let mut out = <$T>::default();
                        $(out.$f = s
                            .next_element_seed($crate::de::Seed::new(self.0))?
                            .ok_or_else(|| serde::de::Error::custom(concat!(stringify!($N), " row without ", stringify!($f))))?;)*
                        $(match s.next_element_seed($crate::de::Seed::new(self.0))? {
                            Some(v) => out.$o = v,
                            None => return Ok(out),
                        })*
                        while s.next_element::<serde::de::IgnoredAny>()?.is_some() {
                            self.0.unknown_field(stringify!($N), "extra column");
                        }
                        Ok(out)
                    }
                }
                d.deserialize_any(V(cx))
            }
        }
    };
}

/// An enum written by name. Where the bundle has the bare number instead, the
/// `defines` path after the enum's name says what it stands for. Anything else
/// is counted and read as `Other`.
macro_rules! named {
    ($(#[$m:meta])* pub enum $N:ident: $path:literal { $($(#[$vm:meta])* $v:ident = $($name:literal)|+),* $(,)? }) => {
        $(#[$m])*
        #[derive(Clone, Copy, Debug, Default, PartialEq, Eq, PartialOrd, Ord)]
        pub enum $N {
            $($(#[$vm])* $v,)*
            /// A value this reader does not know; see the report.
            #[default]
            Other,
        }
        impl $N {
            fn from_name(name: &str) -> Option<$N> {
                match name {
                    $($($name)|+ => Some($N::$v),)*
                    _ => None,
                }
            }
        }
        impl<'de> $crate::de::De<'de> for $N {
            fn de<D: serde::de::Deserializer<'de>>(d: D, cx: &$crate::de::Cx) -> Result<Self, D::Error> {
                struct V<'c, 'n>(&'c $crate::de::Cx<'n>);
                impl serde::de::Visitor<'_> for V<'_, '_> {
                    type Value = $N;
                    fn expecting(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
                        f.write_str(concat!("a value of ", stringify!($N)))
                    }
                    fn visit_str<E>(self, v: &str) -> Result<$N, E> {
                        Ok($N::from_name(v).unwrap_or_else(|| {
                            self.0.unknown_value(stringify!($N), v.into());
                            $N::Other
                        }))
                    }
                    fn visit_i64<E>(self, v: i64) -> Result<$N, E> {
                        Ok(self.0.names.defines.names($path, v).find_map($N::from_name).unwrap_or_else(|| {
                            self.0.unknown_value(stringify!($N), v.to_string());
                            $N::Other
                        }))
                    }
                    fn visit_u64<E: serde::de::Error>(self, v: u64) -> Result<$N, E> {
                        self.visit_i64(i64::try_from(v).unwrap_or(i64::MAX))
                    }
                }
                d.deserialize_any(V(cx))
            }
        }
    };
}
pub(crate) use {json_key, named, record, row};
