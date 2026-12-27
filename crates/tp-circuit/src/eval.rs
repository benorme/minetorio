//! What a combinator outputs for given inputs. Pure functions.

use super::params::*;
use super::{Day, SignalId, SignalTable};
use tp_base::{QualityId, Tick};

/// Value of `sig` in a sorted vector.
#[inline]
pub(crate) fn lookup(v: &[Entry], sig: SignalId) -> i32 {
    match v.binary_search_by_key(&sig, |e| e.0) {
        Ok(i) => v[i].1,
        Err(_) => 0,
    }
}

/// Sorts, adds up duplicates, drops zeros.
pub(crate) fn normalise(v: &mut Vec<Entry>) {
    if v.windows(2).any(|w| w[0].0 >= w[1].0) {
        v.sort_unstable_by_key(|e| e.0);
        v.dedup_by(|b, a| {
            let same = a.0 == b.0;
            if same {
                a.1 = a.1.wrapping_add(b.1);
            }
            same
        });
    }
    v.retain(|e| e.1 != 0);
}

/// The values on the two wires of a connector.
#[derive(Copy, Clone)]
pub(crate) struct Inputs<'a> {
    pub red: &'a [Entry],
    pub green: &'a [Entry],
}

/// Walks both wires in signal order: `(signal, red value, green value)`.
#[derive(Clone)]
pub(crate) struct Both<'a>(Inputs<'a>);

impl Iterator for Both<'_> {
    type Item = (SignalId, i32, i32);
    #[inline]
    fn next(&mut self) -> Option<Self::Item> {
        let i = &mut self.0;
        let r = i.red.first().map_or(SignalId::NONE, |e| e.0);
        let g = i.green.first().map_or(SignalId::NONE, |e| e.0);
        let s = r.min(g);
        if s.is_none() {
            return None;
        }
        let (mut rv, mut gv) = (0, 0);
        if r == s {
            rv = i.red[0].1;
            i.red = &i.red[1..];
        }
        if g == s {
            gv = i.green[0].1;
            i.green = &i.green[1..];
        }
        Some((s, rv, gv))
    }
}

impl<'a> Inputs<'a> {
    pub fn both(self) -> Both<'a> {
        Both(self)
    }
    /// The non-zero sums over the chosen wires.
    pub fn sums(self, sel: Sel) -> impl Iterator<Item = Entry> + 'a {
        self.both().map(move |(s, r, g)| (s, sel.sum(r, g))).filter(|e| e.1 != 0)
    }
    #[inline]
    pub fn get(self, sel: Sel, sig: SignalId) -> i32 {
        let r = if sel.has(Wire::Red) { lookup(self.red, sig) } else { 0 };
        let g = if sel.has(Wire::Green) { lookup(self.green, sig) } else { 0 };
        r.wrapping_add(g)
    }
    /// Value of an operand; `each` is the current signal's value per wire.
    #[inline]
    fn operand(self, o: &Operand, each: (i32, i32)) -> i32 {
        match o.signal {
            SignalId::NONE => o.constant,
            SignalId::EACH => o.nets.sum(each.0, each.1),
            SignalId::ANYTHING | SignalId::EVERYTHING => 0,
            s => self.get(o.nets, s),
        }
    }
    /// Truth of a condition, and which signal satisfied an `ANYTHING`.
    pub fn test(self, c: &Condition, each: (i32, i32)) -> (bool, SignalId) {
        let second = self.operand(&c.second, each);
        match c.first.signal {
            SignalId::NONE => (false, SignalId::NONE),
            SignalId::ANYTHING => match self.sums(c.first.nets).find(|e| c.cmp.test(e.1, second)) {
                Some((s, _)) => (true, s),
                None => (false, SignalId::NONE),
            },
            SignalId::EVERYTHING => (self.sums(c.first.nets).all(|e| c.cmp.test(e.1, second)), SignalId::NONE),
            _ => (c.cmp.test(self.operand(&c.first, each), second), SignalId::NONE),
        }
    }
}

/// Reused working memory.
#[derive(Default)]
pub(crate) struct Scratch {
    truth: Vec<(bool, SignalId)>,
    ranked: Vec<Entry>,
}

/// Everything besides the inputs that an output can depend on.
pub(crate) struct Env<'a> {
    pub signals: &'a SignalTable,
    pub now: Tick,
    pub day: Day,
    /// The signal a random selector last drew.
    pub held: SignalId,
}

/// Fills `out` with the normalised output.
pub(crate) fn eval(p: &Params, i: Inputs, env: &Env, tmp: &mut Scratch, out: &mut Vec<Entry>) {
    out.clear();
    match p {
        Params::Constant { enabled, sections } => {
            for s in sections.iter().filter(|s| *enabled && s.active) {
                out.extend(s.values.iter().filter(|e| e.0.is_plain()));
            }
        }
        Params::Arithmetic { first, op, second, output } => arithmetic(first, *op, second, *output, i, out),
        Params::Decider { conditions, outputs, else_outputs } => {
            decider(conditions, outputs, else_outputs, i, &mut tmp.truth, out)
        }
        Params::Selector(s) => selector(s, i, env, &mut tmp.ranked, out),
    }
    normalise(out);
}

/// With `EACH` as an operand the operation runs once per signal present on the
/// wires of an `EACH` operand. An `EACH` output keeps the results apart; any
/// other output gets their sum.
fn arithmetic(a: &Operand, op: Op, b: &Operand, output: SignalId, i: Inputs, out: &mut Vec<Entry>) {
    let each = |o: &Operand| o.signal == SignalId::EACH;
    if !each(a) && !each(b) {
        if output.is_plain() {
            out.push((output, op.apply(i.operand(a, (0, 0)), i.operand(b, (0, 0)))));
        }
        return;
    }
    if !output.is_plain() && output != SignalId::EACH {
        return;
    }
    // Look a plain operand up once, not per signal.
    let fixed = |o: &Operand| if each(o) { *o } else { Operand::constant(i.operand(o, (0, 0))) };
    let (fa, fb) = (fixed(a), fixed(b));
    let mut sum = 0i32;
    for (s, r, g) in i.both() {
        let present = |o: &Operand| each(o) && o.nets.sum(r, g) != 0;
        if !present(a) && !present(b) {
            continue;
        }
        let v = op.apply(i.operand(&fa, (r, g)), i.operand(&fb, (r, g)));
        if output == SignalId::EACH {
            out.push((s, v));
        } else {
            sum = sum.wrapping_add(v);
        }
    }
    if output != SignalId::EACH {
        out.push((output, sum));
    }
}

fn uses_each(c: &Condition) -> bool {
    c.first.signal == SignalId::EACH || c.second.signal == SignalId::EACH
}

/// Truth of the whole condition list (an `or` of `and` groups), and the signal
/// matched by the first `ANYTHING` of the group that made it true.
fn decide(
    conds: &[DeciderCondition],
    truth: &[(bool, SignalId)],
    i: Inputs,
    each: (i32, i32),
) -> (bool, SignalId) {
    let mut group = (false, SignalId::NONE);
    for (n, c) in conds.iter().enumerate() {
        if n == 0 || c.join == Join::Or {
            if group.0 {
                break;
            }
            group = (true, SignalId::NONE);
        }
        if group.0 {
            let (ok, hit) = if uses_each(&c.test) { i.test(&c.test, each) } else { truth[n] };
            group.0 = ok;
            if group.1.is_none() {
                group.1 = hit;
            }
        }
    }
    group
}

/// Without `EACH` in a condition the list is tested once and picks one of the
/// output lists. With it, the list is tested for every signal present on the
/// wires of an `EACH` operand, and each signal contributes to `outputs` or to
/// `else_outputs`.
fn decider(
    conds: &[DeciderCondition],
    outputs: &[DeciderOutput],
    else_outputs: &[DeciderOutput],
    i: Inputs,
    truth: &mut Vec<(bool, SignalId)>,
    out: &mut Vec<Entry>,
) {
    truth.clear();
    truth.extend(conds.iter().map(|c| match uses_each(&c.test) {
        true => (false, SignalId::NONE),
        false => i.test(&c.test, (0, 0)),
    }));
    if !conds.iter().any(|c| uses_each(&c.test)) {
        let (ok, hit) = decide(conds, truth, i, (0, 0));
        for o in if ok { outputs } else { else_outputs } {
            if o.signal.is_plain() {
                out.push((o.signal, if o.copy { i.get(o.nets, o.signal) } else { o.constant }));
            } else {
                emit_group(o, i, hit, out);
            }
        }
        return;
    }
    // Whether any signal passed / failed, and an `ANYTHING` match of a pass.
    let (mut some, mut hit) = ([false; 2], SignalId::NONE);
    for (s, r, g) in i.both() {
        let present = |o: &Operand| o.signal == SignalId::EACH && o.nets.sum(r, g) != 0;
        if !conds.iter().any(|c| present(&c.test.first) || present(&c.test.second)) {
            continue;
        }
        let (ok, h) = decide(conds, truth, i, (r, g));
        some[!ok as usize] = true;
        if ok && hit.is_none() {
            hit = h;
        }
        for o in if ok { outputs } else { else_outputs } {
            let to = match o.signal {
                SignalId::EACH => s,
                p if p.is_plain() => p,
                _ => continue,
            };
            out.push((to, if o.copy { o.nets.sum(r, g) } else { o.constant }));
        }
    }
    for (list, any, hit) in [(outputs, some[0], hit), (else_outputs, some[1], SignalId::NONE)] {
        for o in list.iter().filter(|_| any) {
            emit_group(o, i, hit, out);
        }
    }
}

/// Emits an `EVERYTHING` output, or an `ANYTHING` output: the matched signal,
/// or the first one present if no `ANYTHING` condition matched.
fn emit_group(o: &DeciderOutput, i: Inputs, hit: SignalId, out: &mut Vec<Entry>) {
    let value = |v| if o.copy { v } else { o.constant };
    match o.signal {
        SignalId::EVERYTHING => out.extend(i.sums(o.nets).map(|(s, v)| (s, value(v)))),
        SignalId::ANYTHING if hit.is_some() => out.push((hit, value(i.get(o.nets, hit)))),
        SignalId::ANYTHING => out.extend(i.sums(o.nets).take(1).map(|(s, v)| (s, value(v)))),
        _ => {}
    }
}

fn selector(s: &Selector, i: Inputs, env: &Env, ranked: &mut Vec<Entry>, out: &mut Vec<Entry>) {
    let all = || i.sums(Sel::BOTH);
    let table = env.signals;
    let info = |s: SignalId| table.get(s);
    let level = |q: QualityId| table.level(q);
    match *s {
        Selector::Select { max, index, cmp } => {
            let index = i.operand(&index, (0, 0)) as i64;
            ranked.clear();
            ranked.extend(all());
            if max {
                ranked.sort_unstable_by_key(|e| (std::cmp::Reverse(e.1), e.0));
            } else {
                ranked.sort_unstable_by_key(|e| (e.1, e.0));
            }
            out.extend(ranked.iter().enumerate().filter(|(n, _)| cmp.test(*n as i64, index)).map(|(_, e)| *e));
        }
        Selector::Count { output } => {
            if output.is_plain() {
                out.push((output, all().count() as i32));
            }
        }
        Selector::Random { .. } => {
            if env.held.is_some() {
                out.push((env.held, i.get(Sel::BOTH, env.held)));
            }
        }
        Selector::StackSize => out.extend(all().filter_map(|e| Some((e.0, info(e.0)?.stack_size)))),
        Selector::RocketCapacity => out.extend(all().filter_map(|e| Some((e.0, info(e.0)?.rocket_capacity)))),
        Selector::QualityFilter { cmp, quality } => out.extend(all().filter(|e| {
            quality.is_none() || info(e.0).is_some_and(|x| cmp.test(level(x.quality), level(quality)))
        })),
        Selector::QualityTransfer { source, target } => {
            let quality = match source {
                QualitySource::Static(q) => q,
                QualitySource::Signal(base) => all()
                    .filter_map(|e| info(e.0).filter(|x| x.base == base))
                    .map(|x| x.quality)
                    .max_by_key(|&q| (level(q), q))
                    .unwrap_or_default(),
            };
            if quality.is_none() {
                return;
            }
            let moved = |s: SignalId| table.variant(info(s)?.base, quality);
            if target == SignalId::EACH {
                out.extend(all().filter_map(|e| Some((moved(e.0)?, e.1))));
            } else if let Some(to) = moved(target) {
                out.push((to, i.get(Sel::BOTH, target)));
            }
        }
        Selector::QualitySelect { highest } => {
            // Ordered by base, then best quality first.
            let key = |e: &Entry| {
                let (base, l) = info(e.0).map_or((0, 0), |x| (x.base, level(x.quality) as i64));
                (base, if highest { -l } else { l }, e.0)
            };
            ranked.clear();
            ranked.extend(all().filter(|e| info(e.0).is_some()));
            ranked.sort_unstable_by_key(key);
            ranked.dedup_by_key(|e| key(e).0);
            out.extend_from_slice(ranked);
        }
        Selector::Time { game_tick, day_tick, day_length } => {
            let v = [(game_tick, env.now as i32), (day_tick, env.day.tick as i32), (day_length, env.day.length as i32)];
            out.extend(v.iter().filter(|e| e.0.is_plain()));
        }
    }
}
