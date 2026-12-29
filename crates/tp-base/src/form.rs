//! The stored forms of a world, and what a reader does with a file of an older one.
//!
//! A world of [`FIRST`] or any later form opens for ever. Files are only ever written in the
//! newest. How to add a form: `docs/DESIGN.md`, "Snapshots".

/// The oldest form that opens. It is the first in which players began worlds of their own.
pub const FIRST: u32 = 50;

/// Names in the order they came to `main`. A form's number is its place, so a line that is
/// there stays where it is, and a new one goes to the end.
macro_rules! forms {
    ($($(#[$m:meta])* $name:ident,)*) => {
        #[allow(non_camel_case_types, clippy::upper_case_acronyms)]
        enum Place { $($name),* }
        $($(#[$m])* pub const $name: u32 = FIRST + Place::$name as u32;)*
        /// The number and the name of each.
        pub const ALL: &[(u32, &str)] = &[$(($name, stringify!($name))),*];
    };
}

forms! {
    /// The fourth demo.
    SURVIVAL,
    /// Where things stand in the lists a player picks from.
    MENUS,
    /// What mining gives is drawn, as of a rock.
    PLACING,
    /// What items lay on the ground, and what lies under what was laid.
    FLOORS,
    /// Which numbers land is laid with.
    LAND,
    /// Colours of stops and trains, and what a turret did.
    BUTTONS,
    /// What may be built straight over what.
    OVER,
    /// For how long a recipe copied onto a chest asks for items.
    COPYING,
    /// What something unbuilt brings along.
    CARRIED,
    /// Fluid boxes that are a piece of their pipe, and which openings lead to one.
    FLUIDS,
    /// The doors of roboports.
    DOORS,
    // New ones here, at the end. Nothing else has a number to change.
}

/// The form that is written.
pub const NEWEST: u32 = FIRST + ALL.len() as u32 - 1;

/// Reads one field of a struct, with the notes beside its declaration. `$tr` is the trait
/// whose `get` reads it. Files of today's form pay one comparison for each note.
///
/// - `[since F, else v]`: files before form `F` do not have it, and it is `v` in them.
/// - `[was Old, before F, f]`: it was an `Old`, which `f` makes into what it is now.
/// - `[anew, before F]`: it was stored as it is, but its value was wrong. Only for the rules
///   of the game, which then take it from those kept on this computer.
/// - `[gone Old, before F]`: after it came an `Old`, which is read and dropped.
///
/// With several, those of `gone` stand first, then the oldest form.
#[macro_export]
macro_rules! stored {
    ($r:ident, $tr:path, $t:ty, [gone $old:ty, before $form:expr] $($more:tt)*) => {{
        let v: $t = $crate::stored!($r, $tr, $t, $($more)*);
        if $r.form() < $form {
            <$old as $tr>::get($r)?;
        }
        v
    }};
    ($r:ident, $tr:path, $t:ty, $($notes:tt)*) => { $crate::stored_as!($r, $tr, $t, $($notes)*) };
}

/// [`stored!`] once nothing more is to be dropped.
#[doc(hidden)]
#[macro_export]
macro_rules! stored_as {
    ($r:ident, $tr:path, $t:ty,) => { <$t as $tr>::get($r)? };
    ($r:ident, $tr:path, $t:ty, [since $form:expr, else $v:expr] $($more:tt)*) => {
        if $r.form() < $form { $v } else { $crate::stored_as!($r, $tr, $t, $($more)*) }
    };
    ($r:ident, $tr:path, $t:ty, [was $old:ty, before $form:expr, $f:expr] $($more:tt)*) => {
        if $r.form() < $form {
            let make: fn($old) -> $t = $f;
            make(<$old as $tr>::get($r)?)
        } else {
            $crate::stored_as!($r, $tr, $t, $($more)*)
        }
    };
    ($r:ident, $tr:path, $t:ty, [anew, before $form:expr] $($more:tt)*) => {
        $crate::stored_as!($r, $tr, $t, $($more)*)
    };
}

/// The same for a column of a list that names no types. `[since F]` leaves it as it is where
/// a file does not have it.
#[macro_export]
macro_rules! stored_column {
    ($r:ident, $tr:path, $at:expr, [gone $old:ty, before $form:expr] $($more:tt)*) => {
        $crate::stored_column!($r, $tr, $at, $($more)*);
        if $r.form() < $form {
            <$old as $tr>::get($r)?;
        }
    };
    ($r:ident, $tr:path, $at:expr, $($notes:tt)*) => { $crate::stored_column_as!($r, $tr, $at, $($notes)*) };
}

/// [`stored_column!`] once nothing more is to be dropped.
#[doc(hidden)]
#[macro_export]
macro_rules! stored_column_as {
    ($r:ident, $tr:path, $at:expr,) => { $at = <_ as $tr>::get($r)? };
    ($r:ident, $tr:path, $at:expr, [since $form:expr] $($more:tt)*) => {
        if $r.form() >= $form {
            $crate::stored_column_as!($r, $tr, $at, $($more)*);
        }
    };
    ($r:ident, $tr:path, $at:expr, [was $old:ty, before $form:expr, $f:expr] $($more:tt)*) => {
        if $r.form() < $form {
            $at = ($f)(<$old as $tr>::get($r)?);
        } else {
            $crate::stored_column_as!($r, $tr, $at, $($more)*);
        }
    };
    ($r:ident, $tr:path, $at:expr, [anew, before $form:expr] $($more:tt)*) => {
        $crate::stored_column_as!($r, $tr, $at, $($more)*);
    };
}

/// Saves a list of columns, given as `(self, writer, Trait) a, b [since F], c`.
#[macro_export]
macro_rules! put_columns {
    (($s:expr, $w:expr, $tr:path) $($f:ident $([$($note:tt)*])*),* $(,)?) => { $(<_ as $tr>::put(&$s.$f, $w);)* };
}
/// Reads it into something that has its defaults, each column by its notes: see [`stored_column!`].
#[macro_export]
macro_rules! get_columns {
    (($s:expr, $r:ident, $tr:path) $($f:ident $([$($note:tt)*])*),* $(,)?) => {
        $($crate::stored_column!($r, $tr, $s.$f, $([$($note)*])*);)*
    };
}
#[macro_export]
macro_rules! feed_columns {
    (($s:expr, $h:expr, $tr:path) $($f:ident $([$($note:tt)*])*),* $(,)?) => { $(<_ as $tr>::feed(&$s.$f, $h);)* };
}

/// A core keeps a copy of the specs it was made with, and stores it. For one that comes from
/// an older world this makes `take_specs`: they are taken anew from a core made with the
/// world's rules as they are filled up. An error leaves all as it was.
#[macro_export]
macro_rules! take_specs {
    ($t:ty, $field:ident: $($spec:ident),* $(,)?) => {
        impl $t {
            pub fn take_specs(&mut self, mut from: Self) -> Result<(), $crate::SnapError> {
                let all = |s: &Self| {
                    let mut w = $crate::Writer::default();
                    $($field::put(&s.$spec, &mut w);)*
                    w.buf
                };
                if all(self) == all(&from) {
                    return Ok(());
                }
                let mut swap = |s: &mut Self| { $(std::mem::swap(&mut s.$spec, &mut from.$spec);)* };
                swap(self);
                // Storing and loading looks through everything and finds anew what follows from them.
                let mut w = $crate::Writer::default();
                $crate::Snapshot::save(self, &mut w);
                match $crate::Snapshot::load(&mut $crate::Reader::new(&w.buf)) {
                    Ok(s) => *self = s,
                    Err(e) => {
                        swap(self);
                        return Err(e);
                    }
                }
                Ok(())
            }
        }
    };
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Reader, SnapError, Writer};

    trait Get: Sized {
        fn get(r: &mut Reader<'_>) -> Result<Self, SnapError>;
    }
    impl Get for u8 {
        fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
            r.u8()
        }
    }
    impl Get for u16 {
        fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
            r.u16()
        }
    }
    impl Get for bool {
        fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
            r.bool()
        }
    }

    const A: u32 = 51;
    const B: u32 = 52;
    const C: u32 = 53;

    fn read(form: u32, bytes: &[u8]) -> Result<(u16, u8, u16, bool), SnapError> {
        let r = &mut Reader::of_form(bytes, form);
        let one: u16 = stored!(r, Get, u16, [since A, else 7] [was u8, before B, |v| v as u16 * 100]);
        let two: u8 = stored!(r, Get, u8, [gone u8, before B] [anew, before C]);
        let (mut three, mut four) = (9, false);
        stored_column!(r, Get, three, [since A] [was u8, before C, |v| v as u16 + 1]);
        stored_column!(r, Get, four, [gone u8, before B] [since C]);
        if r.is_done() { Ok((one, two, three, four)) } else { Err(SnapError::Invalid("more")) }
    }

    #[test]
    fn each_form_is_read_as_it_was_written() {
        assert_eq!(read(50, &[1, 2, 3]), Ok((7, 1, 9, false)));
        assert_eq!(read(A, &[1, 2, 3, 4, 5]), Ok((100, 2, 5, false)));
        assert_eq!(read(B, &[1, 0, 2, 3]), Ok((1, 2, 4, false)));
        assert_eq!(read(C, &[1, 0, 2, 3, 0, 1]), Ok((1, 2, 3, true)));
        assert_eq!(read(C, &[1, 0, 2, 3, 0]), Err(SnapError::Truncated));
    }

    #[test]
    fn numbers_follow_the_list() {
        assert_eq!((SURVIVAL, MENUS), (50, 51));
        assert_eq!(ALL.last().map(|f| f.0), Some(NEWEST));
        assert_eq!(Reader::new(&[]).form(), NEWEST);
        // Whoever has no form of their own is read as today's.
        let mut w = Writer::default();
        crate::Rng::new(1).save(&mut w);
        assert!(crate::Rng::load(&mut Reader::new(&w.buf)).is_ok());
    }
}
