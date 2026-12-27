//! Just enough JSON to read an export without a dependency.

use std::iter::Peekable;
use std::str::Chars;

#[derive(Clone, Debug)]
pub enum Json {
    Null,
    Bool(bool),
    Num(f64),
    Str(String),
    List(Vec<Json>),
    Map(Vec<(String, Json)>),
}
static NULL: Json = Json::Null;

impl Json {
    pub fn parse(s: &str) -> Json {
        value(&mut s.chars().peekable())
    }
    pub fn get(&self, key: &str) -> &Json {
        match self {
            Json::Map(m) => m.iter().find(|e| e.0 == key).map_or(&NULL, |e| &e.1),
            _ => &NULL,
        }
    }
    pub fn at(&self, i: usize) -> &Json {
        self.list().get(i).unwrap_or(&NULL)
    }
    pub fn list(&self) -> &[Json] {
        if let Json::List(l) = self { l } else { &[] }
    }
    pub fn entries(&self) -> &[(String, Json)] {
        if let Json::Map(m) = self { m } else { &[] }
    }
    pub fn str(&self) -> Option<&str> {
        if let Json::Str(s) = self { Some(s) } else { None }
    }
    pub fn num(&self) -> Option<f64> {
        if let Json::Num(n) = self { Some(*n) } else { None }
    }
    pub fn int(&self) -> i64 {
        self.num().unwrap_or(0.0) as i64
    }
    pub fn is(&self) -> bool {
        matches!(self, Json::Bool(true))
    }
}

fn space(c: &mut Peekable<Chars>) {
    while c.next_if(|c| c.is_ascii_whitespace()).is_some() {}
}
fn value(c: &mut Peekable<Chars>) -> Json {
    space(c);
    match *c.peek().expect("a value") {
        '{' => {
            let mut m = vec![];
            c.next();
            loop {
                space(c);
                match c.peek() {
                    Some('"') => {
                        let k = string(c);
                        space(c);
                        assert_eq!(c.next(), Some(':'));
                        m.push((k, value(c)));
                    }
                    _ => match c.next() {
                        Some(',') => {}
                        Some('}') => return Json::Map(m),
                        other => panic!("in an object: {other:?}"),
                    },
                }
            }
        }
        '[' => {
            let mut l = vec![];
            c.next();
            loop {
                space(c);
                match c.peek() {
                    Some(',') => {
                        c.next();
                    }
                    Some(']') => {
                        c.next();
                        return Json::List(l);
                    }
                    _ => l.push(value(c)),
                }
            }
        }
        '"' => Json::Str(string(c)),
        _ => {
            let mut w = String::new();
            while let Some(x) = c.next_if(|c| c.is_ascii_alphanumeric() || "+-.".contains(*c)) {
                w.push(x);
            }
            match w.as_str() {
                "true" => Json::Bool(true),
                "false" => Json::Bool(false),
                "null" => Json::Null,
                n => Json::Num(n.parse().unwrap_or_else(|_| panic!("not a number: {n:?}"))),
            }
        }
    }
}
fn string(c: &mut Peekable<Chars>) -> String {
    c.next();
    let mut s = String::new();
    loop {
        match c.next().expect("an open string") {
            '"' => return s,
            '\\' => match c.next().expect("an escape") {
                'n' => s.push('\n'),
                't' => s.push('\t'),
                'r' => s.push('\r'),
                'b' | 'f' => {}
                'u' => {
                    let h: String = c.by_ref().take(4).collect();
                    s.push(char::from_u32(u32::from_str_radix(&h, 16).unwrap_or(0)).unwrap_or('?'));
                }
                x => s.push(x),
            },
            x => s.push(x),
        }
    }
}
