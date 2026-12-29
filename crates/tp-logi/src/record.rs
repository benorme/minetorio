//! Struct and enum declarations that know how to save themselves.

/// A struct whose fields are saved and hashed in order. Fields after `derived`
/// are neither; loading gives them their default. What a field is in a file of an older form
/// stands behind its type: see [`tp_base::stored`].
macro_rules! record {
    ($(#[$m:meta])* $v:vis struct $name:ident {
        $($(#[$fm:meta])* $fv:vis $f:ident: $t:ty $([$($note:tt)*])*,)*
    } $(derived { $($(#[$dm:meta])* $d:ident: $dt:ty,)* })?) => {
        $(#[$m])*
        $v struct $name {
            $($(#[$fm])* $fv $f: $t,)*
            $($($(#[$dm])* $d: $dt,)*)?
        }
        impl $crate::snap::Field for $name {
            fn put(&self, w: &mut tp_base::Writer) {
                $($crate::snap::Field::put(&self.$f, w);)*
            }
            fn get(r: &mut tp_base::Reader<'_>) -> Result<Self, tp_base::SnapError> {
                Ok($name {
                    $($f: tp_base::stored!(r, $crate::snap::Field, $t, $([$($note)*])*),)*
                    $($($d: Default::default(),)*)?
                })
            }
            fn feed(&self, h: &mut tp_base::Hasher64) {
                $($crate::snap::Field::feed(&self.$f, h);)*
            }
        }
    };
}

macro_rules! int_enum {
    ($(#[$m:meta])* $v:vis enum $name:ident { $($(#[$fm:meta])* $f:ident = $n:literal,)* }) => {
        $(#[$m])*
        #[derive(Copy, Clone, PartialEq, Eq, Debug)]
        #[repr(u8)]
        $v enum $name { $($(#[$fm])* $f = $n,)* }
        impl $name {
            $v fn from_u8(v: u8) -> Option<$name> {
                match v { $($n => Some($name::$f),)* _ => None }
            }
        }
    };
}
