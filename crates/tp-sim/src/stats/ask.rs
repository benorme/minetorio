//! One question about what was counted, and its answer. Everybody asks here: the
//! screens of the mod, the command line, and programs that look into a running game.

use super::rings::{folds, since_fold};
use super::*;
use std::collections::BTreeMap;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum Kind {
    /// Made and used.
    Items,
    Fluids,
    /// Built and removed.
    Machines,
    /// Killed by the force, and lost by it.
    Kills,
    /// Units of research done.
    Science,
    /// Given off by machines, and taken in by [`TAKERS`].
    Pollution,
    /// Used and given by the machines on the electric networks.
    Power,
}
/// What takes pollution in, by key.
pub const TAKERS: [&str; 3] = ["tiles", "trees", "nests"];
/// The key of the first of them, beyond every prototype.
pub const TAKER: u32 = 1 << 16;
/// The key of what accumulators took and gave.
pub const STORE: u32 = u32::MAX;
pub const STORES: &str = "accumulators";
/// The span that is everything since the beginning.
pub const ALL: usize = RINGS;

impl Kind {
    fn counts(self) -> [Option<Count>; 2] {
        use Count::*;
        match self {
            Kind::Items => [Some(Made), Some(Used)],
            Kind::Fluids => [Some(FluidMade), Some(FluidUsed)],
            Kind::Machines => [Some(Built), Some(Removed)],
            Kind::Kills => [Some(Killed), Some(Lost)],
            Kind::Science => [Some(Science), None],
            Kind::Pollution => [Some(Fumes), Some(Taken)],
            Kind::Power => [None, None],
        }
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Grade {
    /// All qualities in one.
    Sum,
    Each,
    Only(QualityId),
}

#[derive(Clone, Debug)]
pub struct Question {
    pub kind: Kind,
    /// `None` for all of them.
    pub surface: Option<SurfaceId>,
    pub force: Option<ForceId>,
    pub net: Option<u32>,
    /// A ring, or [`ALL`].
    pub span: usize,
    /// Empty for all.
    pub keys: Vec<u32>,
    pub quality: Grade,
    /// Whether to send the course over time and not just the sums.
    pub points: bool,
}

/// One side of a line, such as what was made.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Side {
    /// In the span.
    pub sum: u64,
    /// Since the beginning.
    pub total: u64,
    /// In the first and the last quarter of the span.
    pub first: u64,
    pub last: u64,
    /// Electricity: what consumers asked for, and what generators could have given.
    pub most: u64,
    pub points: Vec<u64>,
}
#[derive(Clone, Debug)]
pub struct Line {
    pub key: u32,
    /// `NONE` for all together.
    pub quality: QualityId,
    pub side: [Side; 2],
}

/// Places in [`NetLine::sums`] and [`NetLine::points`].
pub mod of {
    pub const DEMAND: usize = 0;
    pub const GOT: usize = 1;
    pub const OFFERED: usize = 2;
    pub const SOLAR: usize = 3;
    pub const GENERATED: usize = 4;
    pub const DISCHARGED: usize = 5;
    pub const CHARGED: usize = 6;
    /// As it stood.
    pub const STORED: usize = 7;
    pub const CAPACITY: usize = 8;
    pub const N: usize = 9;
}
#[derive(Clone, Debug)]
pub struct NetLine {
    pub net: u32,
    pub surface: SurfaceId,
    /// Where one of its machines stands.
    pub at: Pos,
    /// Ticks of the span it has a history of; 0 if it has none.
    pub ticks: u64,
    pub consumers: u32,
    pub suppliers: u32,
    /// In the last tick.
    pub now: [u64; of::N],
    pub sums: [u64; of::N],
    /// The least part of the demand that was met in any point, 1/65536.
    pub worst: u32,
    pub points: Vec<Vec<u64>>,
}

#[derive(Clone, Debug, Default)]
pub struct Answer {
    /// Ticks run here, and the age of the world when it came.
    pub time: Tick,
    pub age: Tick,
    /// Ticks to a point, to the oldest one, which may be a few longer, and to the last one,
    /// which may still be growing. A point alone is the oldest and the last.
    pub step: u64,
    pub first: u64,
    pub last: u64,
    /// Ticks the sums are of. For everything it is the whole age.
    pub ticks: u64,
    /// Ticks in each of the two quarters, 0 while there is too little to compare.
    pub quarter: u64,
    pub lines: Vec<Line>,
    pub nets: Vec<NetLine>,
    /// Surfaces where electricity costs nothing and is not metered.
    pub free: Vec<SurfaceId>,
}

/// The part of a ring that a span asks for.
#[derive(Clone, Copy)]
struct Window {
    ring: usize,
    t: Tick,
    /// Whole points, and the ticks that the growing one after them has had.
    full: usize,
    part: u64,
    /// The first point a ring ever got came after `ring` ticks and not after a whole step. It
    /// is one with the point after it: alone, it would stand for next to nothing.
    early: bool,
}
impl Window {
    fn new(span: usize, t: Tick) -> Window {
        // All of the time is in the first ring that has not yet begun to forget.
        let whole = |r: &usize| t + STEPS[*r] <= POINTS as u64 * STEPS[*r];
        let ring = if span == ALL { (0..RINGS).find(whole).unwrap_or(RINGS - 1) } else { span };
        let had = (folds(ring, t) - folds(ring, 0)) as usize;
        let part = if had == 0 { t } else { since_fold(ring, t) };
        // The point that still grows takes the place of the oldest.
        let full = had.min(POINTS - (part > 0) as usize);
        let early = ring > 0 && had > 0 && full == had;
        match (early, full) {
            (true, 1) => Window { ring, t, full: 0, part: t, early },
            _ => Window { ring, t, full: full - early as usize, part, early },
        }
    }
    /// Of the oldest point.
    fn first(&self) -> u64 {
        if self.full == 0 { self.part } else { STEPS[self.ring] + if self.early { self.ring as u64 } else { 0 } }
    }
    fn last(&self) -> u64 {
        match (self.part, self.full) {
            (0, 0 | 1) => self.first(),
            (0, _) => STEPS[self.ring],
            (part, _) => part,
        }
    }
    fn ticks(&self) -> u64 {
        if self.full == 0 { self.part } else { self.first() + (self.full as u64 - 1) * STEPS[self.ring] + self.part }
    }
    fn len(&self) -> usize {
        self.full + (self.part > 0) as usize
    }
    /// Whole points of one step each, as many at the beginning as at the end.
    fn quarters(&self) -> [std::ops::Range<usize>; 2] {
        let from = self.early as usize;
        let n = self.full.saturating_sub(from) / 4;
        [from..from + n, self.full - n..self.full]
    }
}

fn sum(v: &[u64]) -> u64 {
    v.iter().sum()
}
impl Side {
    fn add(&mut self, points: &[u64], total: u64, w: &Window, q: &Question) {
        self.total += total;
        self.sum += if q.span == ALL { total } else { sum(points) };
        let [first, last] = w.quarters();
        self.first += sum(&points[first]);
        self.last += sum(&points[last]);
        if q.points {
            self.points.resize(points.len(), 0);
            self.points.iter_mut().zip(points).for_each(|(a, b)| *a += b);
        }
    }
}

/// `v * a / b`, or 0.
fn part_of(v: u64, a: u64, b: u64) -> u64 {
    if b == 0 { 0 } else { (v as u128 * a as u128 / b as u128) as u64 }
}

/// What the machines of one kind on a network did.
struct Flowed {
    kind: u32,
    /// 0 took, 1 gave.
    side: usize,
    got: Vec<u64>,
    most: Vec<u64>,
}

impl Stats {
    fn points(&self, slot: Option<usize>, w: &Window) -> Vec<u64> {
        let Some(s) = slot else { return vec![0; w.len()] };
        let part = (w.part > 0).then(|| self.rings.part(s, w.ring, &self.counts));
        let mut all: Vec<u64> = self.rings.points(s, w.ring, w.t, w.full + w.early as usize).chain(part).collect();
        if w.early {
            let early = all.remove(0);
            all[0] += if self.rings.is_gauge(s) { 0 } else { early };
        }
        all
    }

    fn lines(&self, q: &Question, w: &Window) -> Vec<Line> {
        let mut lines: BTreeMap<(u32, u8), [Side; 2]> = BTreeMap::new();
        let place = |sort: Count, key: u32| {
            let n = self.qualities as u32;
            let items = matches!(sort, Count::Made | Count::Used);
            let key = if matches!(sort, Count::Taken) { TAKER + key } else { key };
            let (key, grade) = if items { (key / n, (key % n) as u8) } else { (key, u8::MAX) };
            let grade = match q.quality {
                Grade::Only(g) if items && g.0 != grade => return None,
                Grade::Sum => u8::MAX,
                _ => grade,
            };
            (q.keys.is_empty() || q.keys.contains(&key)).then_some((key, grade))
        };
        // Pollution is nobody's, so it does not matter whose is asked for.
        let whose = |f: ForceId| f == NO_FORCE || q.force.is_none_or(|x| x == f);
        let there = |s: SurfaceId| q.surface.is_none_or(|x| x == s);
        for (side, sort) in q.kind.counts().into_iter().enumerate() {
            let Some(sort) = sort else { continue };
            for row in self.rows.iter().filter(|r| r.base[sort as usize] != 0 && there(r.surface) && whose(r.force)) {
                let lo = row.base[sort as usize];
                let ours = lo..lo + self.sizes[sort as usize];
                for (slot, &src) in self.rings.src.iter().enumerate().filter(|s| ours.contains(s.1)) {
                    if let Some(at) = place(sort, src - lo) {
                        lines.entry(at).or_default()[side].add(&self.points(Some(slot), w), self.counts[src as usize], w, q);
                    }
                }
            }
            for b in self.before.iter().filter(|b| b.sort == sort as u8 && there(b.surface) && whose(b.force)) {
                if let Some(at) = place(sort, b.key) {
                    let s = &mut lines.entry(at).or_default()[side];
                    s.total += b.amount;
                    s.sum += if q.span == ALL { b.amount } else { 0 };
                }
            }
        }
        lines.into_iter().map(|((key, grade), side)| Line { key, quality: QualityId(grade), side }).collect()
    }

    /// What a network's counters say about each kind of machine on it, `get` being any way
    /// to read one. Exact for what was asked for. A shortage is shared alike by all of one
    /// priority, and so is what the generators need not give.
    fn by_kind(&self, p: &Prototypes, base: u32, get: &dyn Fn(u32) -> Vec<u64>) -> Vec<Flowed> {
        let fixed: Vec<Vec<u64>> = (0..net::FIXED as u32).map(|i| get(base + i)).collect();
        let n = fixed[0].len();
        let kinds = self.kinds.iter().enumerate().map(|(tag, &k)| (k, get(base + (net::FIXED + tag) as u32)));
        let kinds: Vec<(EntityProtoId, Vec<u64>)> = kinds.filter(|k| k.1.iter().any(|&v| v > 0)).collect();
        let solar = |k: EntityProtoId| matches!(p.entities[k.idx()].data, EntityData::Solar { .. });
        let gives = |k: EntityProtoId| solar(k) || matches!(p.entities[k.idx()].data, EntityData::Generator { .. });
        let all = |sun: bool| -> Vec<u64> {
            let some: Vec<_> = kinds.iter().filter(|k| gives(k.0) && solar(k.0) == sun).collect();
            (0..n).map(|i| some.iter().map(|k| k.1[i]).sum()).collect()
        };
        let (peak, burnt) = (all(true), all(false));
        let mut out = Vec::new();
        for (k, v) in &kinds {
            let one = |i: usize| match (gives(*k), solar(*k)) {
                (false, _) => {
                    let c = p.priority_of(*k) as usize;
                    (part_of(v[i], fixed[net::GOT + c][i], fixed[net::DEMAND + c][i]), v[i])
                }
                // Panels are counted by what they give in full sun.
                (_, true) => {
                    let sun = fixed[net::OFFERED][i].saturating_sub(burnt[i]);
                    (part_of(fixed[net::SOLAR][i], v[i], peak[i]), part_of(sun, v[i], peak[i]))
                }
                _ => (part_of(fixed[net::GENERATED][i], v[i], burnt[i]), v[i]),
            };
            let (got, most) = (0..n).map(one).unzip();
            out.push(Flowed { kind: k.0 as u32, side: gives(*k) as usize, got, most });
        }
        for (side, at) in [(0, net::CHARGED), (1, net::DISCHARGED)] {
            if fixed[at].iter().any(|&v| v > 0) {
                out.push(Flowed { kind: STORE, side, got: fixed[at].clone(), most: fixed[at].clone() });
            }
        }
        out
    }

    /// The nine figures of [`of`] for a network.
    fn whole(&self, base: u32, get: &dyn Fn(u32) -> Vec<u64>) -> Vec<Vec<u64>> {
        let one = |i: usize| get(base + i as u32);
        let three = |i: usize| -> Vec<u64> {
            let (a, b, c) = (one(i), one(i + 1), one(i + 2));
            a.iter().zip(&b).zip(&c).map(|((a, b), c)| a + b + c).collect()
        };
        let rest = [net::OFFERED, net::SOLAR, net::GENERATED, net::DISCHARGED, net::CHARGED, net::STORED, net::CAPACITY];
        [three(net::DEMAND), three(net::GOT)].into_iter().chain(rest.map(one)).collect()
    }

    fn power(&self, power: &Power, p: &Prototypes, q: &Question, w: &Window, a: &mut Answer) {
        let mut lines: BTreeMap<u32, [Side; 2]> = BTreeMap::new();
        let asked = |n: NetId| q.surface.is_none_or(|s| s == power.surface_of(n)) && q.net.is_none_or(|x| x == n.0);
        let wanted = |k: u32| q.keys.is_empty() || q.keys.contains(&k);
        for n in power.networks().filter(|&n| asked(n)) {
            let (consumers, suppliers) = (power.consumers(n).len() as u32, power.suppliers(n).len() as u32);
            if consumers + suppliers == 0 {
                continue;
            }
            let (f, held) = (power.flow(n), power.stored(n));
            let (demand, got): (u64, u64) = (f.demand.iter().sum(), f.delivered.iter().sum());
            let now = [demand, got, f.offered, f.solar, f.generated, f.discharged, f.charged, held.0 as u64, held.1 as u64];
            let mut line = NetLine {
                net: n.0,
                surface: power.surface_of(n),
                at: Pos::default(),
                ticks: 0,
                consumers,
                suppliers,
                now: now.map(|v| v >> ENERGY_BITS),
                sums: [0; of::N],
                worst: if demand == 0 { 65536 } else { part_of(65536, got, demand).min(65536) as u32 },
                points: vec![],
            };
            if let Some(row) = self.nets.iter().find(|r| r.net == n.0) {
                line.ticks = w.ticks().min(self.time.saturating_sub(row.from));
                let slots: BTreeMap<u32, usize> = self.rings.src.iter().enumerate().map(|(s, &at)| (at, s)).collect();
                let course = |at: u32| self.points(slots.get(&at).copied(), w);
                let total = |at: u32| vec![self.counts[at as usize]];
                let points = self.whole(row.base, &course);
                let sums = if q.span == ALL { self.whole(row.base, &total) } else { points.clone() };
                for (i, v) in sums.iter().enumerate() {
                    line.sums[i] = if i >= of::STORED { line.now[i] } else { sum(v) };
                }
                // Not where so little flowed that it is lost in rounding.
                let met = points[of::DEMAND].iter().zip(&points[of::GOT]).filter(|x| *x.0 > 1000);
                line.worst = met.map(|(d, g)| part_of(65536, *g, *d).min(65536) as u32).min().unwrap_or(line.worst);
                for f in self.by_kind(p, row.base, &course).iter().filter(|f| wanted(f.kind)) {
                    let s = &mut lines.entry(f.kind).or_default()[f.side];
                    s.add(&f.got, 0, w, q);
                    s.most += if q.span == ALL { 0 } else { sum(&f.most) };
                }
                for f in self.by_kind(p, row.base, &total).iter().filter(|f| wanted(f.kind)) {
                    let s = &mut lines.entry(f.kind).or_default()[f.side];
                    s.total += f.got[0];
                    if q.span == ALL {
                        s.sum += f.got[0];
                        s.most += f.most[0];
                    }
                }
                if q.points {
                    line.points = points;
                }
            }
            a.nets.push(line);
        }
        let line = |(key, side)| Line { key, quality: QualityId::NONE, side };
        a.lines = lines.into_iter().map(line).collect();
    }
}

impl World {
    /// Takes a look and changes nothing. The cost grows with the number of counters asked
    /// for, and with the points if they are wanted.
    pub fn ask(&self, q: &Question) -> Answer {
        let s = &self.stats;
        let w = Window::new(q.span, s.time);
        let mut a = Answer {
            time: s.time,
            age: s.age,
            step: STEPS[w.ring],
            first: w.first(),
            last: w.last(),
            ticks: if q.span == ALL { s.time } else { w.ticks() },
            quarter: w.quarters()[0].len() as u64 * STEPS[w.ring],
            ..Default::default()
        };
        if q.kind == Kind::Power {
            s.power(self.grid.power(), &self.protos, q, &w, &mut a);
            for n in &mut a.nets {
                let id = self.grid.one_of(NetId(n.net));
                n.at = self.ents.info(id).map_or(n.at, |i| i.pos);
            }
            let free = self.surfaces.iter().enumerate().filter(|f| f.1.free_power).map(|(i, _)| SurfaceId(i as u16));
            a.free = free.filter(|&f| q.surface.is_none_or(|x| x == f)).collect();
        } else {
            a.lines = s.lines(q, &w);
            // The rest was not counted before the world came here.
            if q.span == ALL && matches!(q.kind, Kind::Items | Kind::Fluids) {
                a.ticks += s.age;
            }
        }
        a
    }
}
