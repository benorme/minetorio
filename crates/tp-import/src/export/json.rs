//! JSON that comes out as `exporter/assemble.py` writes it, byte for byte.
//!
//! An object keeps the order of its keys, a number the text it was read from,
//! and both borrow from the line they were read from. Writing follows Python's
//! `json.dumps` with `ensure_ascii=False`: its escapes and its decimals.

use std::borrow::Cow;
use std::cmp::Ordering;
use std::io::Write as _;
use std::sync::atomic::{AtomicU32, Ordering::Relaxed};

#[derive(Clone, Debug)]
pub enum Json<'a> {
    Null,
    Bool(bool),
    /// As read; the text follows JSON's grammar.
    Text(&'a str),
    /// Worked out here, or one of the three words JSON has no number for.
    Number(Number),
    /// A borrowed string has nothing in it that needs an escape.
    Str(Cow<'a, str>),
    List(Vec<Json<'a>>),
    Object(Object<'a>),
}

/// Whole numbers and decimals stay apart, as they do in Python.
#[derive(Clone, Copy, Debug)]
pub enum Number {
    Int(i64),
    Float(f64),
}

impl Number {
    pub const ONE: Number = Number::Int(1);

    fn read(text: &str) -> Option<Number> {
        if is_decimal(text) {
            text.parse().ok().map(Number::Float)
        } else {
            text.parse().ok().map(Number::Int)
        }
    }

    pub fn float(self) -> f64 {
        match self {
            Number::Int(n) => n as f64,
            Number::Float(f) => f,
        }
    }

    pub fn times(self, other: Number) -> Option<Number> {
        match (self, other) {
            (Number::Int(a), Number::Int(b)) => a.checked_mul(b).map(Number::Int),
            (a, b) => Some(Number::Float(a.float() * b.float())),
        }
    }

    pub fn is(self, n: i64) -> bool {
        match self {
            Number::Int(a) => a == n,
            Number::Float(f) => f == n as f64,
        }
    }

    /// A whole number, also when written with a point.
    pub fn whole(self) -> Option<i64> {
        match self {
            Number::Int(n) => Some(n),
            Number::Float(f) => (f.fract() == 0.0 && f.abs() < WHOLE).then_some(f as i64),
        }
    }

    /// By value, exactly.
    pub fn order(self, other: Number) -> Ordering {
        match (self, other) {
            (Number::Int(a), Number::Int(b)) => a.cmp(&b),
            (Number::Float(a), Number::Float(b)) => a.partial_cmp(&b).unwrap_or(Ordering::Equal),
            (Number::Float(_), Number::Int(_)) => other.order(self).reverse(),
            (Number::Int(a), Number::Float(b)) => {
                // Beyond i64 the cast stops at its ends, which is the right side.
                a.cmp(&(b.floor() as i64)).then(if b.fract() == 0.0 { Ordering::Equal } else { Ordering::Less })
            }
        }
    }
}

/// Every whole number below this is a 64-bit float of its own.
const WHOLE: f64 = 9007199254740992.0;

fn is_decimal(text: &str) -> bool {
    text.bytes().any(|b| matches!(b, b'.' | b'e' | b'E'))
}

/// Entries in the order in which their keys first came, each key once.
#[derive(Clone, Default, Debug)]
pub struct Object<'a>(Vec<(Cow<'a, str>, Json<'a>)>);

impl<'a> Object<'a> {
    pub fn iter(&self) -> impl Iterator<Item = (&str, &Json<'a>)> {
        self.0.iter().map(|(k, v)| (&**k, v))
    }
    pub fn entries(&self) -> &[(Cow<'a, str>, Json<'a>)] {
        &self.0
    }
    pub fn values(&self) -> impl Iterator<Item = &Json<'a>> {
        self.0.iter().map(|(_, v)| v)
    }
    pub fn is_empty(&self) -> bool {
        self.0.is_empty()
    }
    pub fn len(&self) -> usize {
        self.0.len()
    }
    pub fn get(&self, key: &str) -> Option<&Json<'a>> {
        self.0.iter().find(|(k, _)| k == key).map(|(_, v)| v)
    }
    /// Replaces the value of a key in its place, or adds the key at the end.
    pub fn set(&mut self, key: impl Into<Cow<'a, str>>, value: Json<'a>) {
        let key = key.into();
        match self.0.iter_mut().find(|(k, _)| *k == key) {
            Some((_, old)) => *old = value,
            None => self.0.push((key, value)),
        }
    }
    /// Adds a key that is known to be new.
    pub fn push(&mut self, key: impl Into<Cow<'a, str>>, value: Json<'a>) {
        self.0.push((key.into(), value));
    }
    pub fn push_front(&mut self, key: impl Into<Cow<'a, str>>, value: Json<'a>) {
        self.0.insert(0, (key.into(), value));
    }
    pub fn remove(&mut self, key: &str) -> Option<Json<'a>> {
        let i = self.0.iter().position(|(k, _)| k == key)?;
        Some(self.0.remove(i).1)
    }

    /// A key written twice keeps its first place and its last value.
    fn merge_repeated(&mut self) {
        const FEW: usize = 12;
        let repeated = if self.0.len() <= FEW {
            (1..self.0.len()).any(|i| self.0[..i].iter().any(|(k, _)| *k == self.0[i].0))
        } else {
            let mut seen = std::collections::HashSet::with_capacity(self.0.len());
            !self.0.iter().all(|(k, _)| seen.insert(&**k))
        };
        if repeated {
            let mut places = std::collections::HashMap::new();
            let mut kept: Vec<(Cow<'a, str>, Json<'a>)> = Vec::new();
            for (k, v) in std::mem::take(&mut self.0) {
                match places.get(&k) {
                    Some(&i) => kept[i as usize].1 = v,
                    None => {
                        places.insert(k.clone(), kept.len());
                        kept.push((k, v));
                    }
                }
            }
            self.0 = kept;
        }
    }
}

static NOTHING: Object<'static> = Object(Vec::new());

impl<'a> Json<'a> {
    pub fn str(s: &'a str) -> Json<'a> {
        Json::Str(if s.bytes().any(needs_escape) { Cow::Owned(s.into()) } else { Cow::Borrowed(s) })
    }
    pub fn int(n: impl Into<i64>) -> Json<'a> {
        Json::Number(Number::Int(n.into()))
    }

    pub fn as_str(&self) -> Option<&str> {
        match self {
            Json::Str(s) => Some(s),
            _ => None,
        }
    }
    /// Python counts true and false as 1 and 0.
    pub fn number(&self) -> Option<Number> {
        match self {
            Json::Text(t) => Number::read(t),
            Json::Number(n) => Some(*n),
            Json::Bool(b) => Some(Number::Int(*b as i64)),
            _ => None,
        }
    }
    pub fn as_object(&self) -> Option<&Object<'a>> {
        match self {
            Json::Object(o) => Some(o),
            _ => None,
        }
    }
    /// The entries of an object; none for anything else. Lua cannot tell an
    /// empty object from an empty list, so a list has none either.
    pub fn object(&self) -> &Object<'a> {
        self.as_object().unwrap_or(&NOTHING)
    }
    /// The members of a list; none for anything else, as above.
    pub fn list(&self) -> &[Json<'a>] {
        match self {
            Json::List(l) => l,
            _ => &[],
        }
    }
    pub fn get(&self, key: &str) -> Option<&Json<'a>> {
        self.object().get(key)
    }

    /// Whether Python takes it for true.
    pub fn is_true(&self) -> bool {
        match self {
            Json::Null => false,
            Json::Bool(b) => *b,
            Json::Text(_) | Json::Number(_) => self.number().is_none_or(|n| !n.is(0)),
            Json::Str(s) => !s.is_empty(),
            Json::List(l) => !l.is_empty(),
            Json::Object(o) => !o.is_empty(),
        }
    }
    /// `{}` or `[]`.
    pub fn is_hollow(&self) -> bool {
        match self {
            Json::List(l) => l.is_empty(),
            Json::Object(o) => o.is_empty(),
            _ => false,
        }
    }
}

// --- reading -----------------------------------------------------------------------------------

/// Why a text could not be read, and the byte where.
#[derive(Debug, PartialEq, Eq)]
pub struct Fault {
    pub at: usize,
    pub what: &'static str,
}

/// What a [`Fault`] says when the caller asked to stop.
pub const STOPPED: &str = "stopped";

/// Deeper nesting than this is refused rather than followed to the end of the stack.
const DEEPEST: u32 = 400;

/// Reads one JSON value and nothing after it. `stop` is looked at on the way.
pub fn parse<'a>(text: &'a str, stop: &AtomicU32) -> Result<Json<'a>, Fault> {
    let mut p = Parser { text, bytes: text.as_bytes(), at: 0, depth: 0, stop };
    p.space();
    let value = p.value()?;
    p.space();
    if p.at < p.bytes.len() {
        return p.fault("more text after the end of the value");
    }
    Ok(value)
}

struct Parser<'a, 's> {
    text: &'a str,
    bytes: &'a [u8],
    at: usize,
    depth: u32,
    stop: &'s AtomicU32,
}

impl<'a> Parser<'a, '_> {
    fn fault<T>(&self, what: &'static str) -> Result<T, Fault> {
        Err(Fault { at: self.at, what })
    }

    fn peek(&self) -> u8 {
        self.bytes.get(self.at).copied().unwrap_or(0)
    }

    fn space(&mut self) {
        while matches!(self.peek(), b' ' | b'\n' | b'\r' | b'\t') {
            self.at += 1;
        }
    }

    fn value(&mut self) -> Result<Json<'a>, Fault> {
        match self.peek() {
            b'"' => self.string().map(Json::Str),
            b'{' => self.nested(Self::object),
            b'[' => self.nested(Self::list),
            b'-' | b'0'..=b'9' => self.number(),
            b't' => self.word("true", Json::Bool(true)),
            b'f' => self.word("false", Json::Bool(false)),
            b'n' => self.word("null", Json::Null),
            // Python reads and writes these three.
            b'N' => self.word("NaN", Json::Number(Number::Float(f64::NAN))),
            b'I' => self.word("Infinity", Json::Number(Number::Float(f64::INFINITY))),
            _ => self.fault("expected a value"),
        }
    }

    fn word(&mut self, word: &str, value: Json<'a>) -> Result<Json<'a>, Fault> {
        if !self.bytes[self.at..].starts_with(word.as_bytes()) {
            return self.fault("expected a value");
        }
        self.at += word.len();
        Ok(value)
    }

    fn nested(&mut self, read: fn(&mut Self) -> Result<Json<'a>, Fault>) -> Result<Json<'a>, Fault> {
        if self.stop.load(Relaxed) != 0 {
            return self.fault(STOPPED);
        }
        if self.depth == DEEPEST {
            return self.fault("nested too deeply");
        }
        self.depth += 1;
        self.at += 1;
        self.space();
        let value = read(self)?;
        self.at += 1;
        self.depth -= 1;
        Ok(value)
    }

    fn object(&mut self) -> Result<Json<'a>, Fault> {
        let mut entries = Vec::new();
        if self.peek() != b'}' {
            loop {
                if self.peek() != b'"' {
                    return self.fault("expected a key in quotes");
                }
                let key = self.string()?;
                self.space();
                if self.peek() != b':' {
                    return self.fault("expected ':'");
                }
                self.at += 1;
                self.space();
                let value = self.value()?;
                entries.push((key, value));
                self.space();
                match self.peek() {
                    b',' => self.at += 1,
                    b'}' => break,
                    _ => return self.fault("expected ',' or '}'"),
                }
                self.space();
            }
        }
        let mut object = Object(entries);
        object.merge_repeated();
        Ok(Json::Object(object))
    }

    fn list(&mut self) -> Result<Json<'a>, Fault> {
        let mut values = Vec::new();
        if self.peek() != b']' {
            loop {
                values.push(self.value()?);
                self.space();
                match self.peek() {
                    b',' => self.at += 1,
                    b']' => break,
                    _ => return self.fault("expected ',' or ']'"),
                }
                self.space();
            }
        }
        Ok(Json::List(values))
    }

    fn digits(&mut self) -> usize {
        let from = self.at;
        while self.peek().is_ascii_digit() {
            self.at += 1;
        }
        self.at - from
    }

    /// As much of the text as is a number; what follows it is judged by the caller.
    fn number(&mut self) -> Result<Json<'a>, Fault> {
        let from = self.at;
        if self.peek() == b'-' {
            self.at += 1;
            if self.peek() == b'I' {
                return self.word("Infinity", Json::Number(Number::Float(f64::NEG_INFINITY)));
            }
        }
        match self.peek() {
            b'0' => self.at += 1,
            b'1'..=b'9' => drop(self.digits()),
            _ => return self.fault("expected a digit"),
        }
        let whole = self.at;
        if self.peek() == b'.' {
            self.at += 1;
            if self.digits() == 0 {
                self.at = whole;
                return self.fault("a number ends in a point");
            }
        }
        let before = self.at;
        if matches!(self.peek(), b'e' | b'E') {
            self.at += 1;
            if matches!(self.peek(), b'+' | b'-') {
                self.at += 1;
            }
            if self.digits() == 0 {
                self.at = before;
                return self.fault("a number without its exponent");
            }
        }
        Ok(Json::Text(&self.text[from..self.at]))
    }

    fn string(&mut self) -> Result<Cow<'a, str>, Fault> {
        self.at += 1;
        let from = self.at;
        let mut owned: Option<String> = None;
        let mut copied = from;
        loop {
            match self.peek() {
                b'"' => break,
                b'\\' => {
                    let into = owned.get_or_insert_default();
                    into.push_str(&self.text[copied..self.at]);
                    let c = self.escape()?;
                    into.push(c);
                    copied = self.at;
                }
                b if b < 0x20 => return self.fault("a string without its end, or with a control character"),
                _ => self.at += 1,
            }
        }
        let rest = &self.text[copied..self.at];
        self.at += 1;
        Ok(match owned {
            None => Cow::Borrowed(rest),
            Some(s) => Cow::Owned(s + rest),
        })
    }

    fn escape(&mut self) -> Result<char, Fault> {
        self.at += 1;
        let c = match self.peek() {
            b'"' => '"',
            b'\\' => '\\',
            b'/' => '/',
            b'b' => '\u{8}',
            b'f' => '\u{c}',
            b'n' => '\n',
            b'r' => '\r',
            b't' => '\t',
            b'u' => {
                self.at += 1;
                let mut code = self.four_digits()?;
                if (0xd800..0xdc00).contains(&code) && self.bytes[self.at..].starts_with(b"\\u") {
                    self.at += 2;
                    let low = self.four_digits()?;
                    // Python keeps half a pair and fails when it writes it.
                    if !(0xdc00..0xe000).contains(&low) {
                        return self.fault("half a surrogate pair");
                    }
                    code = 0x10000 + ((code - 0xd800) << 10) + (low - 0xdc00);
                }
                return char::from_u32(code).map_or_else(|| self.fault("half a surrogate pair"), Ok);
            }
            _ => return self.fault("no such escape"),
        };
        self.at += 1;
        Ok(c)
    }

    fn four_digits(&mut self) -> Result<u32, Fault> {
        let digits = self.bytes.get(self.at..self.at + 4).unwrap_or(b"");
        let mut code = 0;
        for d in digits.iter().map(|b| (*b as char).to_digit(16)) {
            let Some(d) = d else { return self.fault("expected four hexadecimal digits") };
            code = code * 16 + d;
        }
        if digits.is_empty() {
            return self.fault("expected four hexadecimal digits");
        }
        self.at += 4;
        Ok(code)
    }
}

// --- writing -----------------------------------------------------------------------------------

/// How a value is written.
#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Form {
    /// As it stands.
    Plain,
    /// The bundle's form: a whole number has no point, and an empty list or
    /// object is left out of the object it is in. What was empty before counts,
    /// not what this empties, and inside a list everything stays.
    Tidy,
}

pub fn write(value: &Json, form: Form, out: &mut Vec<u8>) {
    match value {
        Json::Null => out.extend(b"null"),
        Json::Bool(b) => out.extend(if *b { "true" } else { "false" }.as_bytes()),
        Json::Text(t) => write_text(t, form, out),
        Json::Number(n) => write_number(*n, form, out),
        Json::Str(s) => write_str(s, out),
        Json::List(l) => {
            out.push(b'[');
            for (i, v) in l.iter().enumerate() {
                if i > 0 {
                    out.push(b',');
                }
                write(v, form, out);
            }
            out.push(b']');
        }
        Json::Object(o) => {
            out.push(b'{');
            let mut first = true;
            for (k, v) in &o.0 {
                if form == Form::Tidy && v.is_hollow() {
                    continue;
                }
                if !std::mem::take(&mut first) {
                    out.push(b',');
                }
                write_str(k, out);
                out.push(b':');
                write(v, form, out);
            }
            out.push(b'}');
        }
    }
}

/// As `json.dumps(value, indent=1)`: one more space in every level.
pub fn write_indented(value: &Json, depth: usize, out: &mut Vec<u8>) {
    fn line(depth: usize, out: &mut Vec<u8>) {
        out.push(b'\n');
        out.resize(out.len() + depth, b' ');
    }
    match value {
        Json::List(l) if !l.is_empty() => {
            for (i, v) in l.iter().enumerate() {
                out.push(if i == 0 { b'[' } else { b',' });
                line(depth + 1, out);
                write_indented(v, depth + 1, out);
            }
            line(depth, out);
            out.push(b']');
        }
        Json::Object(o) if !o.is_empty() => {
            for (i, (k, v)) in o.0.iter().enumerate() {
                out.push(if i == 0 { b'{' } else { b',' });
                line(depth + 1, out);
                write_str(k, out);
                out.extend(b": ");
                write_indented(v, depth + 1, out);
            }
            line(depth, out);
            out.push(b'}');
        }
        _ => write(value, Form::Plain, out),
    }
}

fn needs_escape(b: u8) -> bool {
    b < 0x20 || b == b'"' || b == b'\\'
}

fn write_str(s: &Cow<str>, out: &mut Vec<u8>) {
    out.push(b'"');
    match s {
        Cow::Borrowed(s) => out.extend(s.as_bytes()),
        Cow::Owned(s) => {
            for b in s.bytes() {
                match b {
                    b'"' => out.extend(b"\\\""),
                    b'\\' => out.extend(b"\\\\"),
                    b'\n' => out.extend(b"\\n"),
                    b'\r' => out.extend(b"\\r"),
                    b'\t' => out.extend(b"\\t"),
                    0x0c => out.extend(b"\\f"),
                    0x08 => out.extend(b"\\b"),
                    b if b < 0x20 => put(out, format_args!("\\u{b:04x}")),
                    b => out.push(b),
                }
            }
        }
    }
    out.push(b'"');
}

fn put(out: &mut Vec<u8>, text: std::fmt::Arguments) {
    // Writing into memory does not fail.
    let _ = out.write_fmt(text);
}

fn write_text(text: &str, form: Form, out: &mut Vec<u8>) {
    match text {
        "-0" => out.push(b'0'),
        t if !is_decimal(t) => out.extend(t.as_bytes()),
        // The grammar is a part of what `parse` takes, so this is always a float.
        t => write_float(t.parse().unwrap_or(f64::NAN), form, out),
    }
}

fn write_number(n: Number, form: Form, out: &mut Vec<u8>) {
    match n {
        Number::Int(n) => put(out, format_args!("{n}")),
        Number::Float(f) => write_float(f, form, out),
    }
}

fn write_float(f: f64, form: Form, out: &mut Vec<u8>) {
    if form == Form::Tidy && f.fract() == 0.0 && f.abs() < WHOLE {
        return put(out, format_args!("{}", f as i64));
    }
    write_repr(f, out);
}

/// Python's `repr` of a float: the shortest digits that read back the same,
/// with an exponent below 1e-4 and from 1e16.
pub fn write_repr(f: f64, out: &mut Vec<u8>) {
    if !f.is_finite() {
        return out.extend(if f.is_nan() { "NaN" } else if f > 0.0 { "Infinity" } else { "-Infinity" }.as_bytes());
    }
    let (digits, n, power) = shortest_digits(f.abs());
    let digits = &digits[..n];
    if f.is_sign_negative() {
        out.push(b'-');
    }
    match power {
        -4..=-1 => {
            out.extend(b"0.");
            out.resize(out.len() + (-power - 1) as usize, b'0');
            out.extend(digits);
        }
        0..=15 => {
            let before = power as usize + 1;
            out.extend(&digits[..before.min(n)]);
            out.resize(out.len() + before.saturating_sub(n), b'0');
            out.push(b'.');
            out.extend(if before < n { &digits[before..] } else { b"0" });
        }
        _ => {
            out.push(digits[0]);
            if n > 1 {
                out.push(b'.');
                out.extend(&digits[1..]);
            }
            put(out, format_args!("e{}{:02}", if power < 0 { '-' } else { '+' }, power.abs()));
        }
    }
}

/// The shortest digits of a number that is not negative, how many there are,
/// and the power of ten of the first.
fn shortest_digits(f: f64) -> ([u8; 32], usize, i32) {
    let mut text = [0; 32];
    let mut left = &mut text[..];
    let _ = write!(left, "{f:e}");
    let length = 32 - left.len();
    let e = text[..length].iter().position(|b| *b == b'e').unwrap_or(length);
    let power = std::str::from_utf8(&text[(e + 1).min(length)..length]).ok().and_then(|p| p.parse().ok()).unwrap_or(0);
    let mut n = e;
    if e > 1 {
        // Without the point behind the first digit.
        text.copy_within(2..e, 1);
        n -= 1;
    }
    // Where the number lies in the middle between two of this length, Rust takes
    // the upper one and Python the one with an even last digit.
    if text[n - 1] % 2 == 1 && in_the_middle(f, power + 1 - n as i32) {
        text[n - 1] -= 1;
        let mut lower = Vec::with_capacity(32);
        lower.extend(&text[..n]);
        put(&mut lower, format_args!("e{}", power + 1 - n as i32));
        if std::str::from_utf8(&lower).ok().and_then(|t| t.parse().ok()) != Some(f) {
            text[n - 1] += 1;
        }
    }
    (text, n, power)
}

/// Whether `f` is an odd multiple of half of `10^unit`.
fn in_the_middle(f: f64, unit: i32) -> bool {
    if f == 0.0 {
        return false;
    }
    let exponent = (f.to_bits() >> 52) as i32;
    let fraction = f.to_bits() & ((1 << 52) - 1);
    let (mantissa, twos) = if exponent == 0 { (fraction, -1074) } else { (fraction | 1 << 52, exponent - 1075) };
    let zeros = mantissa.trailing_zeros();
    // f = odd * 2^twos
    let (odd, twos) = (mantissa >> zeros, twos + zeros as i32);
    // f / 10^unit = odd * 2^(twos - unit) / 5^unit, which has to be an odd number of halves.
    twos == unit - 1 && (unit <= 0 || (unit <= 22 && odd % 5u64.pow(unit as u32) == 0))
}

#[cfg(test)]
mod tests {
    use super::*;

    static GO: AtomicU32 = AtomicU32::new(0);

    fn form(text: &str, form: Form) -> String {
        let mut out = Vec::new();
        write(&parse(text, &GO).expect(text), form, &mut out);
        String::from_utf8(out).unwrap()
    }
    fn repr(f: f64) -> String {
        let mut out = Vec::new();
        write_repr(f, &mut out);
        String::from_utf8(out).unwrap()
    }

    /// The right-hand sides are what Python 3.11 writes.
    #[test]
    fn numbers_as_python_writes_them() {
        let tidy = [
            ("128.0", "128"), ("-0", "0"), ("-0.0", "0"), ("0.5", "0.5"), ("1e3", "1000"), ("1E+2", "100"),
            ("0.0001", "0.0001"), ("0.00001", "1e-05"), ("0.00000015", "1.5e-07"), ("1.25e-10", "1.25e-10"),
            ("9007199254740991.0", "9007199254740991"), ("9007199254740992.0", "9007199254740992.0"),
            ("1e15", "1000000000000000"), ("1e16", "1e+16"), ("-12345678901234567890.0", "-1.2345678901234567e+19"),
            ("123456789012345678901234567890", "123456789012345678901234567890"), ("1e400", "Infinity"),
            ("-1e400", "-Infinity"), ("NaN", "NaN"), ("Infinity", "Infinity"), ("-Infinity", "-Infinity"),
            ("11481.839923858642578125", "11481.839923858643"), ("5e-324", "5e-324"), ("1.7976931348623157e308", "1.7976931348623157e+308"),
            ("0.10000000000000000555111512312578270211815834045410156250", "0.1"),
        ];
        for (text, want) in tidy {
            assert_eq!(form(text, Form::Tidy), want, "{text}");
        }
        for (text, want) in [("128.0", "128.0"), ("-0.0", "-0.0"), ("1e15", "1000000000000000.0"), ("-0", "0"), ("7", "7")] {
            assert_eq!(form(text, Form::Plain), want, "{text}");
        }
        for (f, want) in [(2f64.powi(-44), "5.684341886080802e-14"), (2f64.powi(-1074), "5e-324"), (2f64.powi(70), "1.1805916207174113e+21"),
            // in the middle between two
            (2f64.powi(-25), "2.9802322387695312e-08"), (2f64.powi(-24), "5.960464477539063e-08"), (0.0, "0.0"), (0.00012, "0.00012")] {
            assert_eq!(repr(f), want);
        }
    }

    #[test]
    fn empty_values_go_but_not_out_of_lists() {
        let text = r#" {"a": {}, "b": [], "c": {"d": []}, "e": [{}, [], {"f": {}}], "g": 0, "h": "", "i": null, "j": false} "#;
        assert_eq!(form(text, Form::Tidy), r#"{"c":{},"e":[{},[],{}],"g":0,"h":"","i":null,"j":false}"#);
        assert_eq!(form("{}", Form::Tidy), "{}");
        assert_eq!(form(r#"{"a":{},"b":[]}"#, Form::Plain), r#"{"a":{},"b":[]}"#);
    }

    #[test]
    fn a_repeated_key_keeps_its_first_place_and_last_value() {
        assert_eq!(form(r#"{"a":1,"b":2,"\u0061":3}"#, Form::Tidy), r#"{"a":3,"b":2}"#);
        assert_eq!(form(r#"{"a":1,"b":2,"a":{}}"#, Form::Tidy), r#"{"b":2}"#);
        let many: String = (0..40).map(|i| format!("\"k{}\":{i},", i % 20)).collect();
        let want: String = (0..20).map(|i| format!("\"k{i}\":{},", i + 20)).collect();
        assert_eq!(form(&format!("{{{}}}", many.trim_end_matches(',')), Form::Tidy), format!("{{{}}}", want.trim_end_matches(',')));
    }

    #[test]
    fn strings_are_escaped_as_python_does() {
        let text = r#""a\"b\\c\/d\n\r\t\b\f\u0001\u001f\u007f\u00e9\ud83d\ude00é""#;
        assert_eq!(form(text, Form::Plain), "\"a\\\"b\\\\c/d\\n\\r\\t\\b\\f\\u0001\\u001f\u{7f}é😀é\"");
        assert_eq!(form("\"\u{2028}\"", Form::Plain), "\"\u{2028}\"");
        let mut out = Vec::new();
        write(&Json::str("a\"b"), Form::Plain, &mut out);
        assert_eq!(out, br#""a\"b""#);
    }

    #[test]
    fn indented_as_python_does() {
        let mut out = Vec::new();
        write_indented(&parse(r#"{"a":[1,2.50,[]],"b":{},"c":{"d":null}}"#, &GO).unwrap(), 0, &mut out);
        assert_eq!(String::from_utf8(out).unwrap(), "{\n \"a\": [\n  1,\n  2.5,\n  []\n ],\n \"b\": {},\n \"c\": {\n  \"d\": null\n }\n}");
    }

    #[test]
    fn what_is_not_json_is_refused_where_it_goes_wrong() {
        let bad = [
            ("", 0), ("{", 1), ("{\"a\"", 4), ("{\"a\":1,}", 7), ("[1,]", 3), ("[1 2]", 3), ("01", 1), ("1.", 1), ("1e", 1),
            ("-", 1), ("nul", 0), ("\"a", 2), ("\"\u{1}\"", 1), ("\"\\x\"", 2), ("\"\\ud83d\"", 7), ("{} {}", 3), ("\"\\u12g4\"", 3),
            ("\"\\u12", 3),
        ];
        for (text, at) in bad {
            assert_eq!(parse(text, &GO).map_err(|f| f.at).err(), Some(at), "{text}");
        }
        let deep = "[".repeat(100_000);
        assert_eq!(parse(&deep, &GO).map_err(|f| f.what).err(), Some("nested too deeply"));
    }

    #[test]
    fn numbers_compare_by_value() {
        let n = |s: &str| Json::Text(s).number().unwrap();
        for (a, b, want) in [("1", "1.0", Ordering::Equal), ("1", "1.5", Ordering::Less), ("-1", "-1.5", Ordering::Greater),
            ("9007199254740993", "9007199254740992.0", Ordering::Greater), ("2.5", "2", Ordering::Greater)] {
            assert_eq!(n(a).order(n(b)), want, "{a} {b}");
        }
        assert!(n("3").times(n("2.0")).unwrap().is(6) && n("3").times(n("5")).unwrap().is(15));
    }
}
