//! A deliberately naive model of the lane rules, and random layouts to compare
//! it with the real thing. Every item has its own position on its own line and
//! is stepped one at a time, every tick. No segments, gaps, sleeping or caching.
#![allow(dead_code)]

use tp_base::{EntityId, ItemId, QualityId, Rng};
use tp_belt::*;

pub const S: i32 = SPACING;

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum To {
    End,
    /// Target line and entry. Entry 0 with the lowest line id joins seamlessly.
    Line(usize, i32),
    /// Splitter lane and input side.
    Split(usize, usize),
}

#[derive(Clone, Debug)]
pub struct RefLine {
    pub len: i32,
    pub speed: i32,
    pub to: To,
    /// Splitter lane feeding this line.
    pub from_split: Option<usize>,
    /// Front first: position, payload, units moved this tick.
    pub items: Vec<(i32, u32, i32)>,
    /// Item parked at a cut edge: payload, units it may still move.
    pub hand: Option<(u32, i32)>,
    pub cut: bool,
    /// Stands still and lets nothing in.
    pub held: bool,
}

#[derive(Clone, Debug)]
pub struct RefSplit {
    pub ins: [usize; 2],
    pub outs: [usize; 2],
    pub out_turn: usize,
    pub in_turn: usize,
    pub cfg: SplitterConfig,
    pub cut: bool,
}

#[derive(Clone, Copy, PartialEq, Debug)]
enum Step {
    Line(usize),
    /// Both inputs of a splitter lane, each with the short lines glued to it.
    Pair(usize),
    LineHand(usize),
    SplitHand(usize),
}

#[derive(Clone, Debug, Default)]
pub struct Model {
    pub lines: Vec<RefLine>,
    pub splits: Vec<RefSplit>,
    order: Vec<Step>,
    outs_seen: Vec<u32>,
}

impl Model {
    fn feeders(&self, t: usize) -> Vec<usize> {
        let mut f: Vec<(i32, usize)> = Vec::new();
        for (i, l) in self.lines.iter().enumerate() {
            if let To::Line(x, e) = l.to {
                if x == t {
                    f.push((e, i));
                }
            }
        }
        f.sort();
        f.into_iter().map(|x| x.1).collect()
    }
    pub fn straight(&self, l: usize) -> Option<usize> {
        match self.lines[l].to {
            To::Line(t, 0) if self.feeders(t)[0] == l => Some(t),
            _ => None,
        }
    }
    fn prev(&self, t: usize) -> Option<usize> {
        self.feeders(t).into_iter().find(|&f| self.straight(f) == Some(t))
    }

    pub fn build_order(&mut self) {
        self.order.clear();
        self.outs_seen = vec![0; self.splits.len()];
        let mut seen = vec![false; self.lines.len()];
        for l in 0..self.lines.len() {
            if self.lines[l].to == To::End {
                self.visit(l, &mut seen);
            }
        }
        // Cycles.
        while let Some(start) = seen.iter().position(|s| !s) {
            let mut path = vec![];
            let mut cur = start;
            while !path.contains(&cur) {
                path.push(cur);
                cur = match self.lines[cur].to {
                    To::Line(t, _) => t,
                    To::Split(k, _) => *self.splits[k].outs.iter().find(|o| !seen[**o]).unwrap(),
                    To::End => unreachable!(),
                };
            }
            let cycle = &path[path.iter().position(|x| *x == cur).unwrap()..];
            let node = cycle.iter().copied().filter(|&l| self.straight(l).is_none()).min();
            let cut = node.unwrap_or(*cycle.iter().min().unwrap());
            if let To::Split(k, _) = self.lines[cut].to {
                self.splits[k].cut = true;
                self.visit_pair(k, &mut seen);
            } else {
                self.lines[cut].cut = true;
                self.visit(cut, &mut seen);
            }
        }
    }
    /// `l` continues seamlessly, at the same speed, into a line that is shorter
    /// than a step and has no other feeder: both act as one line.
    fn glued(&self, l: usize) -> Option<usize> {
        let t = self.straight(l).filter(|_| !self.lines[l].cut)?;
        let same = self.lines[t].speed == self.lines[l].speed && self.feeders(t).len() == 1;
        (same && self.lines[t].len < MAX_SPEED as i32).then_some(t)
    }
    /// `l` and the lines glued behind it.
    fn group(&self, l: usize) -> Vec<usize> {
        let mut g = vec![l];
        while let Some(p) = self.prev(*g.last().unwrap()) {
            if self.glued(p) != Some(*g.last().unwrap()) || g.contains(&p) {
                break;
            }
            g.push(p);
        }
        g
    }
    fn visit(&mut self, l: usize, seen: &mut Vec<bool>) {
        seen[l] = true;
        self.order.push(Step::Line(l));
        self.visit_feeders(l, seen);
    }
    fn visit_pair(&mut self, k: usize, seen: &mut Vec<bool>) {
        self.order.push(Step::Pair(k));
        let ins = self.splits[k].ins;
        seen[ins[0]] = true;
        seen[ins[1]] = true;
        let ends = ins.map(|i| *self.group(i).last().unwrap());
        for i in ins {
            self.group(i).iter().for_each(|l| seen[*l] = true);
        }
        self.visit_feeders(ends[0], seen);
        self.visit_feeders(ends[1], seen);
    }
    fn visit_feeders(&mut self, l: usize, seen: &mut Vec<bool>) {
        if let Some(k) = self.lines[l].from_split {
            self.outs_seen[k] += 1;
            if self.outs_seen[k] == 2 {
                if self.splits[k].cut {
                    self.order.push(Step::SplitHand(k));
                } else {
                    self.visit_pair(k, seen);
                }
            }
            return;
        }
        for f in self.feeders(l) {
            if self.lines[f].cut {
                self.order.push(Step::LineHand(f));
            } else {
                self.visit(f, seen);
            }
        }
    }

    /// Distance from the start of `l` to the first item met going downstream.
    fn room(&self, l: usize) -> i32 {
        match self.lines[l].items.last() {
            Some(i) => i.0,
            None => self.lines[l].len + self.after(l),
        }
    }
    fn after(&self, l: usize) -> i32 {
        match self.straight(l) {
            Some(t) if !self.lines[l].cut && self.lines[t].held => self.room(t).min(S),
            Some(t) if !self.lines[l].cut => self.room(t),
            _ => S,
        }
    }
    /// Distance from the start of `l` back to the nearest item upstream.
    fn behind(&self, l: usize, limit: i32) -> i32 {
        if limit <= 0 {
            return 1 << 20;
        }
        let Some(p) = self.prev(l) else { return 1 << 20 };
        if self.lines[p].hand.is_some() {
            return 0;
        }
        match self.lines[p].items.first() {
            Some(i) => self.lines[p].len - i.0,
            None => self.lines[p].len + self.behind(p, limit - self.lines[p].len),
        }
    }
    /// Like `after`, but looking across cuts and at parked items.
    fn beyond(&self, l: usize, limit: i32) -> i32 {
        if self.lines[l].hand.is_some() {
            return 0;
        }
        let Some(t) = self.straight(l).filter(|_| limit > 0) else { return S };
        let d = match self.lines[t].items.last() {
            Some(i) => i.0,
            None => self.lines[t].len + self.beyond(t, limit - self.lines[t].len),
        };
        if self.lines[l].cut || self.lines[t].held { d.min(S) } else { d }
    }
    /// Furthest free place in `[lo, hi]`, see `BeltNet::fit`.
    fn fit(&self, l: usize, lo: i32, hi: i32) -> Option<i32> {
        let ahead = self.lines[l].items.iter().map(|i| i.0).filter(|p| *p >= lo).min();
        let ahead = ahead.unwrap_or_else(|| self.lines[l].len + self.beyond(l, 2 * S));
        let p = hi.min(ahead - S);
        let behind = self.lines[l].items.iter().map(|i| i.0).filter(|p| *p < lo).max();
        let dist = behind.map_or_else(|| p + self.behind(l, S - p), |b| p - b);
        (p >= lo && dist >= S).then_some(p)
    }
    fn put(&mut self, mut l: usize, mut p: i32, payload: u32, moved: i32) {
        while p > self.lines[l].len {
            p -= self.lines[l].len;
            l = self.straight(l).unwrap();
        }
        let items = &mut self.lines[l].items;
        let k = items.iter().position(|i| i.0 < p).unwrap_or(items.len());
        items.insert(k, (p, payload, moved));
    }

    /// Tries to move an item `want` units past the end of `l`.
    fn cross(&mut self, l: usize, want: i32, moved: i32, payload: u32) -> Option<i32> {
        match self.lines[l].to {
            To::End => None,
            To::Line(t, _) if self.lines[t].held => None,
            To::Line(t, e) if self.straight(l).is_none() => {
                // Right behind the item ahead if there is one, else a whole step;
                // only an item already there or further on is in the way.
                let on = || self.lines[t].items.iter().map(|i| i.0);
                let ahead = on().filter(|p| *p > e).min().unwrap_or_else(|| self.lines[t].len + self.beyond(t, 2 * S));
                let p = (e + want).min(ahead - S);
                if p < 1 || on().any(|q| q <= e && q >= p) {
                    return None;
                }
                self.put(t, p, payload, (moved + p - e).max(0));
                Some(p - e)
            }
            To::Line(t, _) => {
                let p = want.min(self.room(t) - S);
                if p < !self.lines[l].cut as i32 {
                    return None;
                }
                self.put(t, p, payload, moved + p);
                Some(p)
            }
            To::Split(k, side) => {
                let c = self.splits[k].cfg;
                let choice: Vec<usize> = if let Some((key, mask)) = c.filter {
                    let good = c.out_prio.unwrap_or(0) as usize;
                    vec![if payload & mask == key { good } else { 1 - good }]
                } else if let Some(p) = c.out_prio {
                    vec![p as usize, 1 - p as usize]
                } else {
                    vec![self.splits[k].out_turn, 1 - self.splits[k].out_turn]
                };
                for o in choice {
                    let t = self.splits[k].outs[o];
                    if self.lines[t].held {
                        continue;
                    }
                    let mut p = (geom::SPLITTER_ENTRY + want).min(self.room(t) - S);
                    if c.in_prio.is_some() && self.room(t) > 1 {
                        p = p.max(1);
                    }
                    if p >= !self.splits[k].cut as i32 {
                        self.put(t, p, payload, (moved + p - geom::SPLITTER_ENTRY).max(0));
                        self.splits[k].out_turn = 1 - o;
                        self.splits[k].in_turn = 1 - side;
                        return Some(p);
                    }
                }
                None
            }
        }
    }

    fn parked(&self, l: usize) -> bool {
        self.lines[l].cut || matches!(self.lines[l].to, To::Split(k, _) if self.splits[k].cut)
    }

    /// Moves an item from the end of `l`: through glued empty lines if there
    /// are any, then across a joint or node. The flag says it left the lane.
    fn leave(&mut self, l: usize, want: i32, moved: i32, payload: u32) -> Option<(i32, bool)> {
        if let Some(t) = self.glued(l) {
            let len = self.lines[t].len;
            if want > len && self.lines[t].items.is_empty() && !self.lines[t].held {
                if let Some((x, gone)) = self.leave(t, want - len, moved + len, payload) {
                    return Some((len + x, gone));
                }
            }
        }
        if self.parked(l) {
            if self.lines[l].hand.is_some() {
                return None;
            }
            self.lines[l].hand = Some((payload, want));
            return Some((want, true));
        }
        let node = self.straight(l).is_none();
        self.cross(l, want, moved, payload).map(|x| (x, node))
    }

    fn step_line(&mut self, l: usize) {
        if self.lines[l].held {
            return;
        }
        let (len, speed) = (self.lines[l].len, self.lines[l].speed);
        let parked = self.parked(l);
        let mut i = 0;
        // Position of the item ahead, relative to this line's start.
        let mut ahead = len + if parked { S } else { self.after(l) };
        while i < self.lines[l].items.len() {
            let (p, payload, _) = self.lines[l].items[i];
            let q = p + speed;
            let mut new = q.min(ahead - S).max(p);
            if i == 0 && q > len {
                let gone = self.leave(l, q - len, len - p, payload);
                if let Some((x, left)) = gone {
                    self.lines[l].items.remove(0);
                    // Seamless joints keep the spacing; an item that left to
                    // the side or through a splitter no longer matters here.
                    // They cannot leave in the same tick though, so they stop at
                    // the end, which is that of the lines glued on, if any.
                    let (mut end, mut cur) = (len, l);
                    while let Some(t) = self.glued(cur).filter(|_| left) {
                        end += self.lines[t].len;
                        cur = t;
                    }
                    ahead = if left { end + S } else { len + x };
                    while i < self.lines[l].items.len() {
                        let (p, _, _) = self.lines[l].items[i];
                        let new = (p + speed).min(ahead - S).max(p);
                        ahead = new;
                        if new > len {
                            let (_, payload, _) = self.lines[l].items.remove(i);
                            self.put(l, new, payload, new - p);
                            continue;
                        }
                        self.lines[l].items[i].0 = new;
                        self.lines[l].items[i].2 = new - p;
                        i += 1;
                    }
                    return;
                }
                new = new.min(len);
            }
            self.lines[l].items[i].0 = new;
            self.lines[l].items[i].2 = new - p;
            ahead = new;
            i += 1;
        }
    }

    pub fn tick(&mut self) {
        for l in &mut self.lines {
            l.items.iter_mut().for_each(|i| i.2 = 0);
        }
        for s in self.order.clone() {
            match s {
                Step::Line(l) => self.step_line(l),
                Step::Pair(k) => {
                    let sp = &self.splits[k];
                    let first = sp.cfg.in_prio.map_or(sp.in_turn, |p| p as usize);
                    let ins = sp.ins;
                    for i in [first, 1 - first] {
                        self.group(ins[i]).into_iter().for_each(|l| self.step_line(l));
                    }
                }
                Step::LineHand(l) => self.step_hand(l),
                Step::SplitHand(k) => {
                    let sp = &self.splits[k];
                    let first = sp.cfg.in_prio.map_or(sp.in_turn, |p| p as usize);
                    let ins = sp.ins;
                    self.step_hand(ins[first]);
                    self.step_hand(ins[1 - first]);
                }
            }
        }
    }
    fn step_hand(&mut self, l: usize) {
        if let Some((payload, want)) = self.lines[l].hand {
            let speed = self.lines[l].speed;
            if self.cross(l, want, speed - want, payload).is_some() {
                self.lines[l].hand = None;
            } else {
                self.lines[l].hand = Some((payload, speed));
            }
        }
    }

    pub fn insert(&mut self, l: usize, p: i32, payload: u32) -> bool {
        let ok = self.fit(l, p, p).is_some();
        if ok {
            // On a seamless joint the item belongs to the line upstream. That
            // matters when one of the two is held.
            let (mut l, mut p) = (l, p);
            while let (0, [f]) = (p, &self.feeders(l)[..]) {
                let f = *f;
                if self.straight(f).is_none() || self.lines[f].cut || self.lines[f].speed != self.lines[l].speed {
                    break;
                }
                (l, p) = (f, self.lines[f].len);
            }
            self.put(l, p, payload, 0);
        }
        ok
    }

    /// All items as (line, position, payload, moved), an item on a joint
    /// counted to the upstream line, sorted.
    pub fn dump(&self) -> Vec<(usize, i32, u32, i32)> {
        let mut v = Vec::new();
        for (l, line) in self.lines.iter().enumerate() {
            for i in &line.items {
                v.push(self.normal(l, i.0, i.1, i.2));
            }
        }
        v.sort();
        v
    }
    pub fn normal(&self, mut l: usize, mut p: i32, payload: u32, moved: i32) -> (usize, i32, u32, i32) {
        while p == 0 {
            let Some(q) = self.prev(l) else { break };
            (l, p) = (q, self.lines[q].len);
        }
        (l, p, payload, moved)
    }
    pub fn hands(&self) -> Vec<(usize, u32)> {
        let mut v: Vec<_> = self.lines.iter().enumerate().filter_map(|(i, l)| Some((i, l.hand?.0))).collect();
        v.sort();
        v
    }
}

pub fn payload(n: u32) -> Payload {
    Payload::new(ItemId((n % 5) as u16), QualityId((n / 5 % 3) as u8), 1 + (n / 15 % 4) as u8)
}

/// Builds the same layout for real. Line ids equal model indices.
pub fn build(m: &Model, cap: u32) -> BeltNet {
    let mut net = BeltNet::with_segment_cap(cap);
    for (i, l) in m.lines.iter().enumerate() {
        let d = LineDesc { owner: EntityId(i as u32 / 2), index: (i % 2) as u8, speed: l.speed as u8, len: l.len as u16 };
        assert_eq!(net.add_line(d), Ok(LineId(i as u32)));
    }
    for (i, l) in m.lines.iter().enumerate() {
        if let To::Line(t, e) = l.to {
            net.link(LineId(i as u32), Some((LineId(t as u32), e as u16))).unwrap();
        }
    }
    // Each model split is one lane; the other lane of the splitter stays bare.
    for s in &m.splits {
        let lane = |a: [usize; 2]| a.map(|l| [LineId(l as u32), LineId::NONE]);
        net.add_splitter(lane(s.ins), lane(s.outs), s.cfg).unwrap();
    }
    net.commit();
    net
}

pub fn dump_net(m: &Model, net: &BeltNet) -> Vec<(usize, i32, u32, i32)> {
    let mut v = Vec::new();
    for seg in net.segments() {
        for it in net.items(seg, 0, i32::MAX) {
            let (l, p) = net.line_at(Loc { seg, pos: it.pos });
            v.push(m.normal(l.idx(), p, it.payload.0, it.velocity));
        }
    }
    v.sort();
    v
}

pub fn hands_net(net: &BeltNet) -> Vec<(usize, u32)> {
    let mut v: Vec<_> = net.held_items().map(|(l, p)| (l.idx(), p.0)).collect();
    v.sort();
    v
}

pub struct Style {
    pub lines: u32,
    pub splits: u32,
    /// Percentage of lines that link anywhere, also backwards (cycles).
    pub loops: u32,
    pub short: bool,
    pub one_speed: bool,
}

/// A random layout. Without `loops`, links go to higher line numbers only.
pub fn random_layout(r: &mut Rng, st: &Style) -> Model {
    let n = st.lines as usize;
    let mut m = Model::default();
    let speed = [8, 16, 24, 32][r.below(4) as usize];
    for _ in 0..n {
        let len = match r.below(6) {
            0 if st.short => 1 + r.below(70) as i32,
            1 => 106,
            2 => 295,
            3 => 64 + r.below(600) as i32,
            _ => 256,
        };
        let speed = if st.one_speed || r.below(4) > 0 { speed } else { [8, 16, 24, 32, 5, 63][r.below(6) as usize] };
        m.lines.push(RefLine { len, speed, to: To::End, from_split: None, items: vec![], hand: None, cut: false, held: false });
    }
    for _ in 0..st.splits {
        let mut pick = || r.below(n as u32) as usize;
        let mut v = [pick(), pick(), pick(), pick()];
        if st.loops == 0 {
            v.sort();
        }
        let distinct = (0..4).all(|i| !v[..i].contains(&v[i]));
        let free = v[..2].iter().all(|&l| m.lines[l].to == To::End) && v[2..].iter().all(|&l| m.lines[l].from_split.is_none());
        if !distinct || !free {
            continue;
        }
        let side = |r: &mut Rng| match r.below(4) { 0 => Some(0), 1 => Some(1), _ => None };
        let cfg = SplitterConfig {
            in_prio: side(r),
            out_prio: side(r),
            filter: (r.below(4) == 0).then(|| (r.below(5), Payload::ITEM_MASK)),
        };
        let k = m.splits.len();
        m.splits.push(RefSplit { ins: [v[0], v[1]], outs: [v[2], v[3]], out_turn: 0, in_turn: 0, cfg, cut: false });
        m.lines[v[0]].to = To::Split(k, 0);
        m.lines[v[1]].to = To::Split(k, 1);
        m.lines[v[2]].from_split = Some(k);
        m.lines[v[3]].from_split = Some(k);
    }
    for i in 0..n {
        if m.lines[i].to != To::End || r.below(12) == 0 {
            continue;
        }
        let t = if r.below(100) < st.loops {
            r.below(n as u32) as usize
        } else if i + 1 < n {
            if r.below(3) > 0 { i + 1 } else { i + 1 + r.below((n - i - 1) as u32) as usize }
        } else {
            continue;
        };
        if m.lines[t].from_split.is_some() {
            continue;
        }
        let free = m.feeders(t).is_empty();
        let e = if free && r.below(5) > 0 { 0 } else { r.below(m.lines[t].len as u32 + 1) as i32 };
        m.lines[i].to = To::Line(t, e);
    }
    m.build_order();
    m
}
