//! Questions written as text, and answers as JSON or as a table, for programs and people.
//!
//! `kind=items&surface=nauvis&span=1h&sort=falling&top=10`. Everything but `kind` can be
//! left out. A word nobody knows is an error and not passed over, so that a slip of the pen
//! does not look like an answer.

use super::ask::{of, Answer, Grade, Kind, Line, NetLine, Question, STORE, STORES, TAKER, TAKERS};
use super::*;
use std::fmt::Write;

pub const SPANS: [&str; RINGS + 1] = ["5s", "1m", "10m", "1h", "10h", "50h", "250h", "1000h", "all"];
const KINDS: [(&str, Kind); 7] = [
    ("items", Kind::Items),
    ("fluids", Kind::Fluids),
    ("machines", Kind::Machines),
    ("kills", Kind::Kills),
    ("science", Kind::Science),
    ("pollution", Kind::Pollution),
    ("power", Kind::Power),
];

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Sort {
    /// The larger of both sides first.
    Amount,
    Used,
    /// What came less and less, or more and more, within the span.
    Falling,
    Rising,
    Name,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum What {
    /// Something counted, by its name in [`KINDS`].
    Counted(&'static str),
    /// The machines that stand still.
    Idle,
    /// What there is to ask for.
    World,
}

/// A question as it was asked.
#[derive(Clone, Debug)]
pub struct Asked {
    what: What,
    pub q: Question,
    sort: Sort,
    top: usize,
}
/// What the world had to say. It needs the world no more, so that it can be written down
/// while the world goes on.
pub struct Told {
    asked: Asked,
    answer: Answer,
    idle: Vec<Idle>,
    surfaces: Vec<String>,
    forces: Vec<String>,
}

/// `%20` and `+`, as in an address.
fn plain(s: &str) -> Option<String> {
    let mut out = Vec::new();
    let mut b = s.bytes();
    while let Some(c) = b.next() {
        out.push(match c {
            b'+' => b' ',
            b'%' => {
                let hex = [b.next()?, b.next()?];
                u8::from_str_radix(std::str::from_utf8(&hex).ok()?, 16).ok()?
            }
            c => c,
        });
    }
    String::from_utf8(out).ok()
}

impl World {
    /// What `text` asks for, or what is wrong with it.
    pub fn read_question(&self, text: &str) -> Result<Asked, String> {
        let (mut kind, mut sort, mut top) = (None, Sort::Amount, usize::MAX);
        let mut names: Vec<String> = Vec::new();
        let mut q = Question {
            kind: Kind::Items,
            surface: None,
            force: None,
            net: None,
            span: 2,
            keys: vec![],
            quality: Grade::Sum,
            points: false,
        };
        for part in text.split('&').filter(|p| !p.is_empty()) {
            let (k, v) = part.split_once('=').ok_or(format!("{part:?} is not of the form name=value"))?;
            let v = plain(v).ok_or(format!("{part:?} cannot be read"))?;
            let number = || v.parse::<u32>().map_err(|_| format!("{k} needs a number, not {v:?}"));
            match k {
                "kind" => kind = Some(v),
                "surface" if v == "all" => q.surface = None,
                "surface" => {
                    let i = self.surfaces.iter().position(|s| s.name == v);
                    let known = || self.surfaces.iter().map(|s| s.name.as_str()).collect::<Vec<_>>().join(", ");
                    q.surface = Some(SurfaceId(i.ok_or_else(|| format!("no surface {v:?}; there are: {}", known()))? as u16));
                }
                "force" => {
                    let known = || self.forces().map(|f| f.1).collect::<Vec<_>>().join(", ");
                    let f = self.forces().find(|f| f.1 == v).map(|f| f.0);
                    q.force = Some(f.ok_or_else(|| format!("no force {v:?}; there are: {}", known()))?);
                }
                // For whoever knows the force but not whether its name is the only one of its kind.
                "force_id" => {
                    let n = number()?;
                    let f = self.forces().map(|f| f.0).find(|f| f.0 as u32 == n);
                    q.force = Some(f.ok_or_else(|| format!("no force number {n}; there are {}", self.forces().len()))?);
                }
                "net" => q.net = Some(number()?),
                "span" => {
                    let i = SPANS.iter().position(|s| *s == v);
                    q.span = i.ok_or_else(|| format!("no span {v:?}; there are: {}", SPANS.join(", ")))?;
                }
                "names" => names = v.split(',').map(str::to_string).collect(),
                "quality" => {
                    q.quality = match v.as_str() {
                        "sum" => Grade::Sum,
                        "each" => Grade::Each,
                        _ => Grade::Only(QualityId(self.protos.qualities.find(&v).ok_or(format!("no quality {v:?}"))? as u8)),
                    }
                }
                "points" => q.points = matches!(v.as_str(), "1" | "yes" | "true"),
                "top" => top = number()? as usize,
                "sort" => {
                    sort = match v.as_str() {
                        "amount" => Sort::Amount,
                        "used" => Sort::Used,
                        "falling" => Sort::Falling,
                        "rising" => Sort::Rising,
                        "name" => Sort::Name,
                        _ => return Err(format!("no order {v:?}; there are: amount, used, falling, rising, name")),
                    }
                }
                _ => return Err(format!("nothing is called {k:?}; there are: kind, surface, force, net, span, names, quality, points, sort, top")),
            }
        }
        let kind = kind.ok_or("kind is missing")?;
        let what = match kind.as_str() {
            "idle" => What::Idle,
            "world" => What::World,
            _ => {
                let known = || KINDS.map(|k| k.0).join(", ");
                let (name, k) = KINDS.iter().find(|k| k.0 == kind).ok_or_else(|| format!("no kind {kind:?}; there are: {}, idle, world", known()))?;
                q.kind = *k;
                What::Counted(name)
            }
        };
        for n in &names {
            let p = &self.protos;
            let taker = TAKERS.iter().position(|t| t == n).filter(|_| q.kind == Kind::Pollution);
            if let Some(key) = taker.map(|i| TAKER + i as u32).or((q.kind == Kind::Power && n == STORES).then_some(STORE)) {
                q.keys.push(key);
                continue;
            }
            let id = match q.kind {
                Kind::Items => p.items.find(n),
                Kind::Fluids => p.fluids.find(n),
                Kind::Science => p.techs.find(n),
                _ => p.entities.find(n),
            };
            q.keys.push(id.ok_or(format!("nothing is called {n:?}"))? as u32);
        }
        Ok(Asked { what, q, sort, top })
    }

    pub fn tell(&self, a: Asked) -> Told {
        let now = Answer { time: self.stats.time, age: self.stats.age, ..Default::default() };
        let (answer, idle) = match a.what {
            What::Counted(_) => (self.ask(&a.q), vec![]),
            What::Idle => (now, self.idle(a.q.surface, a.q.force)),
            What::World => (now, vec![]),
        };
        let surfaces = self.surfaces.iter().map(|s| s.name.clone()).collect();
        Told { asked: a, answer, idle, surfaces, forces: self.forces().map(|f| f.1.to_string()).collect() }
    }
}

/// JSON, one value after another. Commas come by themselves.
struct Json(String);
impl Json {
    fn sep(&mut self) {
        if !self.0.is_empty() && !self.0.ends_with(['{', '[', ':']) {
            self.0.push(',');
        }
    }
    fn text(&mut self, s: &str) {
        self.sep();
        self.0.push('"');
        for c in s.chars() {
            match c {
                '"' | '\\' => self.0.extend(['\\', c]),
                c if c < ' ' => {
                    let _ = write!(self.0, "\\u{:04x}", c as u32);
                }
                c => self.0.push(c),
            }
        }
        self.0.push('"');
    }
    fn key(&mut self, k: &str) {
        self.text(k);
        self.0.push(':');
    }
    fn raw(&mut self, v: impl std::fmt::Display) {
        self.sep();
        let _ = write!(self.0, "{v}");
    }
    fn put(&mut self, k: &str, v: impl std::fmt::Display) {
        self.key(k);
        self.raw(v);
    }
    fn named(&mut self, k: &str, v: &str) {
        self.key(k);
        self.text(v);
    }
    fn open(&mut self, c: char) {
        self.sep();
        self.0.push(c);
    }
    fn close(&mut self, c: char) {
        self.0.push(c);
    }
    fn list(&mut self, k: &str, v: impl Iterator<Item = String>) {
        self.key(k);
        self.open('[');
        v.for_each(|v| self.raw(v));
        self.close(']');
    }
}

/// At most three places after the point, and none that say nothing.
fn short(v: f64) -> String {
    let s = format!("{v:.3}");
    s.trim_end_matches('0').trim_end_matches('.').to_string()
}
fn per(v: f64, ticks: u64, unit: f64) -> String {
    if ticks == 0 { "0".into() } else { short(v * unit / ticks as f64) }
}
const MINUTE: f64 = 3600.0;
const SECOND: f64 = 60.0;

impl Told {
    /// How much one counted thing is, in items, units or joules.
    fn unit(&self) -> f64 {
        match self.asked.q.kind {
            Kind::Items | Kind::Machines | Kind::Kills => 1.0,
            Kind::Power => (1u64 << ENERGY_BITS) as f64 / 1e6,
            _ => 1.0 / 65536.0,
        }
    }
    fn sides(&self) -> [&'static str; 2] {
        match self.asked.q.kind {
            Kind::Items | Kind::Fluids => ["made", "used"],
            Kind::Machines => ["built", "removed"],
            Kind::Kills => ["killed", "lost"],
            Kind::Science => ["done", ""],
            Kind::Pollution => ["given_off", "taken_in"],
            Kind::Power => ["used", "given"],
        }
    }
    fn surface(&self, s: SurfaceId) -> &str {
        self.surfaces.get(s.idx()).map_or("", |s| s)
    }
    fn name<'a>(&self, p: &'a Prototypes, l: &Line) -> &'a str {
        let i = l.key as usize;
        match self.asked.q.kind {
            Kind::Items => p.items.name(i),
            Kind::Fluids => p.fluids.name(i),
            Kind::Science => p.techs.name(i),
            Kind::Pollution if l.key >= TAKER => TAKERS[(l.key - TAKER) as usize],
            Kind::Power if l.key == STORE => STORES,
            _ => p.entities.name(i),
        }
    }
    /// The last quarter of the span against the first.
    fn trend(&self, l: &Line, side: usize) -> Option<f64> {
        let s = &l.side[side];
        (self.answer.quarter > 0 && s.first > 0).then(|| s.last as f64 / s.first as f64)
    }
    /// The lines wanted, in the order wanted.
    fn lines(&self, p: &Prototypes) -> Vec<&Line> {
        let mut v: Vec<&Line> = self.answer.lines.iter().filter(|l| l.side.iter().any(|s| s.sum + s.total + s.most > 0)).collect();
        let most = |l: &Line| std::cmp::Reverse(l.side[0].sum.max(l.side[1].sum));
        // A side on which next to nothing happened goes up and down for no reason.
        let turn = |l: &Line| {
            let side = (l.side[1].sum > l.side[0].sum) as usize;
            self.trend(l, side).filter(|_| (l.side[side].first + l.side[side].last) as f64 * self.unit() >= 10.0)
        };
        match self.asked.sort {
            Sort::Amount => v.sort_by_key(|l| (most(l), l.key)),
            Sort::Used => v.sort_by_key(|l| (std::cmp::Reverse(l.side[1].sum), l.key)),
            Sort::Name => v.sort_by_key(|l| (self.name(p, l), l.quality.0)),
            Sort::Falling => {
                v.retain(|l| turn(l).is_some_and(|t| t < 1.0));
                v.sort_by(|a, b| turn(a).partial_cmp(&turn(b)).expect("numbers").then(a.key.cmp(&b.key)));
            }
            Sort::Rising => {
                v.retain(|l| turn(l).is_some_and(|t| t > 1.0));
                v.sort_by(|a, b| turn(b).partial_cmp(&turn(a)).expect("numbers").then(a.key.cmp(&b.key)));
            }
        }
        v.truncate(self.asked.top);
        v
    }

    pub fn json(&self, p: &Prototypes) -> String {
        let (a, q, power) = (&self.answer, &self.asked.q, self.asked.q.kind == Kind::Power);
        let mut j = Json(String::new());
        j.open('{');
        let kind = match self.asked.what {
            What::Counted(k) => k,
            What::Idle => "idle",
            What::World => "world",
        };
        j.named("kind", kind);
        j.named("surface", q.surface.map_or("all", |s| self.surface(s)));
        // Ticks run here, and before the world came here.
        j.put("tick", a.time);
        j.put("age_before", a.age);
        if !matches!(self.asked.what, What::Counted(_)) {
            if self.asked.what == What::Idle {
                self.idle_json(p, &mut j);
            } else {
                self.names(p).into_iter().for_each(|(k, v)| {
                    j.key(k);
                    j.open('[');
                    v.iter().for_each(|n| j.text(n));
                    j.close(']');
                });
            }
            j.close('}');
            return j.0;
        }
        j.named("span", SPANS[q.span]);
        j.put("ticks", a.ticks);
        if q.points {
            // What a point says is only a rate when divided by its own ticks.
            j.put("point_ticks", a.step);
            j.put("first_point_ticks", a.first);
            j.put("last_point_ticks", a.last);
        }
        let unit = self.unit();
        j.key("rows");
        j.open('[');
        for l in self.lines(p) {
            j.open('{');
            j.named("name", self.name(p, l));
            if l.quality.is_some() {
                j.named("quality", p.qualities.name(l.quality.idx()));
            }
            for (i, (s, n)) in l.side.iter().zip(self.sides()).enumerate() {
                if n.is_empty() || (power || q.kind == Kind::Pollution) && *s == Default::default() {
                    continue;
                }
                if power {
                    j.put(&format!("{n}_w"), per(s.sum as f64 * unit, a.ticks, SECOND));
                    j.put(["wanted_w", "could_give_w"][i], per(s.most as f64 * unit, a.ticks, SECOND));
                    j.put(&format!("{n}_total_j"), short(s.total as f64 * unit));
                } else {
                    j.put(n, short(s.sum as f64 * unit));
                    j.put(&format!("{n}_per_min"), per(s.sum as f64 * unit, a.ticks, MINUTE));
                    j.put(&format!("{n}_total"), short(s.total as f64 * unit));
                }
                j.put(&format!("{n}_trend"), self.trend(l, i).map_or("null".into(), short));
            }
            if q.points {
                j.key("points");
                j.open('{');
                for (s, n) in l.side.iter().zip(self.sides()).filter(|s| !s.0.points.is_empty()) {
                    j.list(n, s.points.iter().map(|&v| short(v as f64 * unit)));
                }
                j.close('}');
            }
            j.close('}');
        }
        j.close(']');
        if power {
            j.key("free_power");
            j.open('[');
            a.free.iter().for_each(|s| j.text(self.surface(*s)));
            j.close(']');
            j.key("networks");
            j.open('[');
            self.nets().iter().for_each(|n| self.net_json(n, &mut j));
            j.close(']');
        }
        j.close('}');
        j.0
    }

    /// What can stand in a question.
    fn names<'a>(&'a self, p: &'a Prototypes) -> [(&'static str, Vec<&'a str>); 5] {
        [
            ("kinds", KINDS.iter().map(|k| k.0).chain(["idle", "world"]).collect()),
            ("spans", SPANS.to_vec()),
            ("surfaces", self.surfaces.iter().map(|s| s.as_str()).collect()),
            ("forces", self.forces.iter().map(|s| s.as_str()).collect()),
            ("qualities", p.qualities.iter().map(|q| q.0).collect()),
        ]
    }

    /// The largest first.
    fn nets(&self) -> Vec<&NetLine> {
        let mut v: Vec<&NetLine> = self.answer.nets.iter().collect();
        v.sort_by_key(|n| (std::cmp::Reverse(n.now[of::DEMAND].max(n.now[of::OFFERED])), n.net));
        v.truncate(self.asked.top);
        v
    }

    fn net_json(&self, n: &NetLine, j: &mut Json) {
        const FLOWS: [(&str, usize); 7] = [
            ("wanted_w", of::DEMAND), ("used_w", of::GOT), ("could_give_w", of::OFFERED), ("solar_w", of::SOLAR),
            ("generated_w", of::GENERATED), ("discharged_w", of::DISCHARGED), ("charged_w", of::CHARGED),
        ];
        let unit = self.unit();
        let met = |v: &[u64; of::N]| if v[of::DEMAND] == 0 { 1.0 } else { v[of::GOT] as f64 / v[of::DEMAND] as f64 };
        j.open('{');
        j.put("net", n.net);
        j.named("surface", self.surface(n.surface));
        j.list("example", [n.at.x.div_euclid(256), n.at.y.div_euclid(256)].iter().map(|v| v.to_string()));
        j.put("consumers", n.consumers);
        j.put("suppliers", n.suppliers);
        j.key("now");
        j.open('{');
        FLOWS.iter().for_each(|(k, i)| j.put(k, per(n.now[*i] as f64 * unit, 1, SECOND)));
        j.put("stored_j", short(n.now[of::STORED] as f64 * unit));
        j.put("capacity_j", short(n.now[of::CAPACITY] as f64 * unit));
        j.put("satisfaction", short(met(&n.now)));
        j.close('}');
        if n.ticks > 0 {
            j.key("span");
            j.open('{');
            j.put("ticks", n.ticks);
            FLOWS.iter().for_each(|(k, i)| j.put(k, per(n.sums[*i] as f64 * unit, n.ticks, SECOND)));
            j.put("satisfaction", short(met(&n.sums)));
            j.put("worst_satisfaction", short(n.worst as f64 / 65536.0));
            j.close('}');
        }
        if !n.points.is_empty() {
            j.key("points");
            j.open('{');
            for (k, i) in FLOWS.iter().copied().chain([("stored_j", of::STORED), ("capacity_j", of::CAPACITY)]) {
                let k = if i < of::STORED { k.replace("_w", "_j") } else { k.to_string() };
                j.list(&k, n.points[i].iter().map(|&v| short(v as f64 * unit)));
            }
            j.close('}');
        }
        j.close('}');
    }

    fn idle_lines(&self) -> Vec<&Idle> {
        let mut v: Vec<&Idle> = self.idle.iter().collect();
        v.sort_by_key(|i| (std::cmp::Reverse(i.count - i.working), i.surface, i.proto));
        v.truncate(self.asked.top);
        v
    }
    fn idle_json(&self, p: &Prototypes, j: &mut Json) {
        j.key("rows");
        j.open('[');
        for i in self.idle_lines() {
            j.open('{');
            j.named("name", p.entities.name(i.proto.idx()));
            j.named("surface", self.surface(i.surface));
            j.put("count", i.count);
            j.put("working", i.working);
            j.put("short_of_power", i.slow);
            j.key("idle");
            j.open('[');
            for (c, w, n, at) in &i.causes {
                j.open('{');
                j.named("cause", c.name());
                match w {
                    Want::Nothing => {}
                    Want::Item(i) => j.named("item", p.items.name(i.idx())),
                    Want::Fluid(f) => j.named("fluid", p.fluids.name(f.idx())),
                }
                j.put("machines", n);
                j.list("example", [at.x.div_euclid(256), at.y.div_euclid(256)].iter().map(|v| v.to_string()));
                j.close('}');
            }
            j.close(']');
            j.close('}');
        }
        j.close(']');
    }

    /// The same for people to read.
    pub fn table(&self, p: &Prototypes) -> String {
        let (a, q, power) = (&self.answer, &self.asked.q, self.asked.q.kind == Kind::Power);
        let mut t = String::new();
        let place = q.surface.map_or("all surfaces", |s| self.surface(s));
        if self.asked.what == What::World {
            self.names(p).iter().for_each(|(k, v)| _ = writeln!(t, "{k}: {}", v.join(", ")));
            return t;
        }
        if self.asked.what == What::Idle {
            let _ = writeln!(t, "{:<32} {:<22} {:>6} {:>8} {:>6}  idle for want of", "machine", "surface", "count", "working", "slow");
            for i in self.idle_lines() {
                let name = p.entities.name(i.proto.idx());
                let why = i.causes.iter().take(6).map(|(c, w, n, _)| match w {
                    Want::Nothing => format!("{n} {}", c.name()),
                    Want::Item(i) => format!("{n} {} {}", c.name(), p.items.name(i.idx())),
                    Want::Fluid(f) => format!("{n} {} {}", c.name(), p.fluids.name(f.idx())),
                });
                let why = why.collect::<Vec<_>>().join(", ");
                let _ = writeln!(t, "{name:<32} {:<22} {:>6} {:>8} {:>6}  {why}", self.surface(i.surface), i.count, i.working, i.slow);
            }
            return t;
        }
        let shown = a.ticks as f64 / MINUTE;
        let What::Counted(kind) = self.asked.what else { return t };
        let _ = writeln!(t, "{kind} on {place}, {} ({} minutes counted)", SPANS[q.span], short(shown));
        let unit = self.unit();
        let [one, two] = self.sides();
        let rate = if power { "kW" } else { "/min" };
        let _ = writeln!(t, "{:<36} {:>14} {:>12} {:>7} {:>14} {:>12} {:>7}", "", one, rate, "trend", two, rate, "trend");
        for l in self.lines(p) {
            let mut name = self.name(p, l).to_string();
            if l.quality.is_some_and_not_plain(p) {
                let _ = write!(name, " ({})", p.qualities.name(l.quality.idx()));
            }
            let _ = write!(t, "{name:<36}");
            for (i, s) in l.side.iter().enumerate().filter(|s| !self.sides()[s.0].is_empty()) {
                let speed = if power { per(s.sum as f64 * unit / 1000.0, a.ticks, SECOND) } else { per(s.sum as f64 * unit, a.ticks, MINUTE) };
                let trend = self.trend(l, i).map_or("-".into(), |t| format!("{t:.2}"));
                let _ = write!(t, " {:>14} {speed:>12} {trend:>7}", short((s.sum as f64 * unit).round()));
            }
            t.push('\n');
        }
        for n in self.nets() {
            let watts = |i: usize| short((n.now[i] as f64 * unit * SECOND / 1000.0).round());
            let part = if n.now[of::DEMAND] == 0 { 100.0 } else { n.now[of::GOT] as f64 / n.now[of::DEMAND] as f64 * 100.0 };
            let _ = writeln!(
                t,
                "network {} on {}: {} consumers want {} kW and get {part:.1} %, {} suppliers could give {} kW, worst in the span {:.1} %",
                n.net, self.surface(n.surface), n.consumers, watts(of::DEMAND), n.suppliers, watts(of::OFFERED), n.worst as f64 / 655.36
            );
        }
        for s in &a.free {
            let _ = writeln!(t, "electricity on {} is free and not metered", self.surface(*s));
        }
        t
    }
}

trait Shown {
    fn is_some_and_not_plain(&self, p: &Prototypes) -> bool;
}
impl Shown for QualityId {
    fn is_some_and_not_plain(&self, p: &Prototypes) -> bool {
        self.is_some() && *self != p.plain()
    }
}
