//! Shortest ways over darts.
//!
//! A* with a binary heap. The heuristic is the straight line from the end of a
//! dart to the nearest goal; with many goals, to the nearest of eight boxes
//! around them. Since a piece is never shorter than the line between its ends
//! and penalties only add, it never overestimates and never drops by more than
//! the step taken, so a dart is final when first expanded. All tables are kept
//! between searches and cleared by a stamp.

use crate::*;
use std::cmp::Reverse;
use std::collections::BinaryHeap;

#[derive(Copy, Clone)]
struct Visit {
    /// Cost to the start of the dart; the top bit marks a dart with goals.
    g: u64,
    /// Previous dart, or `SOURCE - i` for source `i`.
    parent: u32,
    stamp: u32,
}

const HAS_GOAL: u64 = 1 << 63;
const DONE: u64 = 1 << 62;
const COST: u64 = DONE - 1;
const SOURCE: u32 = u32::MAX;

/// Heap entries at or above this are goals: `GOAL | index`, with `HERE` when
/// the goal is ahead on source dart 0 and `HERE | BACK` on source dart 1.
const GOAL: u32 = 1 << 31;
const HERE: u32 = 1 << 30;
const BACK: u32 = 1 << 29;

const BOXES: usize = 8;

#[derive(Copy, Clone)]
pub(crate) struct GoalDart {
    dart: u32,
    offset: u32,
    priority: u8,
    goal: Goal,
}

/// Where a search starts: on `dart`, `pos` from its start.
#[derive(Copy, Clone)]
pub(crate) struct Source {
    pub dart: u32,
    pub pos: u32,
}

#[derive(Default)]
pub(crate) struct Search {
    visit: Vec<Visit>,
    stamp: u32,
    heap: BinaryHeap<Reverse<(u64, u32)>>,
    goals: Vec<GoalDart>,
    /// The best entry pushed since the last pop. Along plain track it is
    /// usually the next one wanted and never goes through the heap.
    hand: Option<(u64, u32)>,
    boxes: [[i32; 4]; BOXES],
    used: usize,
    /// Darts to follow after the source, once a search succeeded.
    pub path: Vec<u32>,
}

/// The outcome of a search.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct Found {
    /// Length plus penalties, in position units.
    pub cost: u64,
    /// Starts by going backwards.
    pub reverse: bool,
    pub at: TrackPos,
    /// `NONE` for a bare track goal.
    pub stop: StopId,
}

impl Search {
    /// Starts a set of darts, using the visit table.
    pub fn start_marks(&mut self, nodes: usize) {
        self.visit.resize(nodes, Visit { g: 0, parent: NIL, stamp: 0 });
        self.stamp = self.stamp.wrapping_add(1);
        if self.stamp == 0 {
            self.visit.iter_mut().for_each(|v| v.stamp = 0);
            self.stamp = 1;
        }
    }

    /// Adds a dart to the set; false if it was there.
    pub fn mark(&mut self, dart: u32) -> bool {
        core::mem::replace(&mut self.visit[dart as usize].stamp, self.stamp) != self.stamp
    }

    /// Distance from a point to the nearest goal box, rounded down.
    fn estimate(&self, x: i32, y: i32) -> u64 {
        let mut best = u64::MAX;
        for b in &self.boxes[..self.used] {
            let dx = (b[0] as i64 - x as i64).max(x as i64 - b[2] as i64).max(0) as u64;
            let dy = (b[1] as i64 - y as i64).max(y as i64 - b[3] as i64).max(0) as u64;
            best = best.min((dx * dx).saturating_add(dy * dy));
        }
        root(best)
    }

    fn relax(&mut self, dart: u32, g: u64, h: u64, parent: u32) {
        let v = &mut self.visit[dart as usize];
        if v.stamp != self.stamp {
            *v = Visit { g: COST, parent, stamp: self.stamp };
        }
        if v.g & DONE == 0 && g < v.g & COST {
            v.g = v.g & HAS_GOAL | g;
            v.parent = parent;
            self.push((g + h, dart));
        }
    }

    fn push(&mut self, new: (u64, u32)) {
        match self.hand {
            Some(old) if old <= new => self.heap.push(Reverse(new)),
            Some(old) => {
                self.heap.push(Reverse(old));
                self.hand = Some(new);
            }
            None => self.hand = Some(new),
        }
    }

    fn pop(&mut self) -> Option<(u64, u32)> {
        match (self.hand, self.heap.peek()) {
            (Some(a), Some(&Reverse(b))) if b < a => self.heap.pop().map(|r| r.0),
            (Some(a), _) => {
                self.hand = None;
                Some(a)
            }
            (None, _) => self.heap.pop().map(|r| r.0),
        }
    }
}

impl Rail {
    /// Cheapest way from a point to any of `goals`, ignoring trains' limits.
    /// For tools and tests; trains search on their own.
    pub fn find_way(&mut self, from: TrackPos, goals: &[TrackPos], path: &mut Vec<PieceId>) -> Option<Found> {
        self.commit();
        self.search.goals.clear();
        for &at in goals.iter().chain([&from]) {
            let p = self.pieces.get(at.piece.idx()).filter(|p| p.alive)?;
            if at.dir > 1 || at.offset > p.len {
                return None;
            }
        }
        for &at in goals {
            self.push_goal(Goal { at, stop: NIL }, 0);
        }
        let dart = self.dart_of(from.piece.0, from.dir);
        let source = Source { dart, pos: self.offset_in_dart(from.piece.0, dart) + from.offset };
        let found = self.search_from([Some(source), None], NIL)?;
        path.clear();
        for &d in &self.search.path {
            self.dart_pieces(d, |p, _| path.push(PieceId(p)));
        }
        Some(found)
    }

    pub(crate) fn clear_goals(&mut self) {
        self.search.goals.clear();
    }

    pub(crate) fn has_goals(&self) -> bool {
        !self.search.goals.is_empty()
    }

    pub(crate) fn push_goal(&mut self, goal: Goal, priority: u8) {
        let dart = self.dart_of(goal.at.piece.0, goal.at.dir);
        let offset = self.offset_in_dart(goal.at.piece.0, dart) + goal.at.offset;
        self.search.goals.push(GoalDart { dart, offset, priority, goal });
    }

    /// Penalty for the trains in a section, other than `me`.
    fn trains_cost(&self, sec: u32, me: u32) -> u64 {
        let k = &self.tuning;
        let mut sum = 0;
        for &t in &self.sections[sec as usize].trains {
            if t == me {
                continue;
            }
            sum += match self.motion[t as usize].state {
                TrainState::OnPath | TrainState::NoFuel => 0,
                TrainState::ArriveSignal => tiles(k.train_arriving_signal),
                TrainState::ArriveStop => tiles(k.train_arriving_stop),
                TrainState::WaitSignal => {
                    let ticks = self.now - self.trains[t as usize].since;
                    tiles(k.train_at_signal) + (ticks.saturating_mul(k.train_at_signal_per_tick_q16 as u64) >> 8).min(1 << 40)
                }
                TrainState::WaitStop => tiles(k.train_at_stop),
                TrainState::NoPath | TrainState::DestinationFull => tiles(k.train_no_path),
                TrainState::NoSchedule => tiles(k.train_no_schedule),
                TrainState::ManualStop | TrainState::Manual => tiles(k.train_manual),
            };
        }
        sum
    }

    /// Penalties for running through a whole dart and past its end.
    fn pass_cost(&self, dart: u32, me: u32) -> u64 {
        let n = &self.nodes[dart as usize];
        let mut cost = n.stops as u64 * tiles(self.tuning.pass_stop);
        if n.flags & BUSY != 0 {
            cost += self.trains_cost(dart >> 1, me);
        }
        if n.flags & SHUT != 0 {
            cost += tiles(self.tuning.circuit_signal);
        }
        cost
    }

    /// Penalties for the stops passed between two offsets of a dart.
    fn stops_between(&self, dart: u32, from: u32, to: u32) -> u64 {
        if self.nodes[dart as usize].stops == 0 {
            return 0;
        }
        let list = &self.sections[(dart >> 1) as usize].stops[(dart & 1) as usize];
        list.iter().filter(|s| s.0 > from && s.0 < to).count() as u64 * tiles(self.tuning.pass_stop)
    }

    /// Runs one search to the goals pushed before. Goals of the highest
    /// priority that can be reached win, then the lowest cost. The path is
    /// left in `search.path`.
    pub(crate) fn search_from(&mut self, sources: [Option<Source>; 2], me: u32) -> Option<Found> {
        let mut s = core::mem::take(&mut self.search);
        let found = self.search_with(&mut s, sources, me);
        self.search = s;
        found
    }

    fn search_with(&mut self, s: &mut Search, sources: [Option<Source>; 2], me: u32) -> Option<Found> {
        self.counters.searches += 1;
        s.path.clear();
        s.heap.clear();
        s.hand = None;
        if s.goals.is_empty() {
            return None;
        }
        s.start_marks(self.nodes.len());
        // Goals in order along x, so that each box covers neighbours.
        let start = |g: &GoalDart| {
            let p = &self.pieces[g.goal.at.piece.idx()];
            self.joints[p.joint[g.goal.at.dir as usize] as usize].pos
        };
        s.goals.sort_unstable_by_key(|g| (start(g), g.dart, g.offset, g.goal.stop));
        s.used = s.goals.len().min(BOXES);
        for i in 0..s.used {
            let part = &s.goals[i * s.goals.len() / s.used..(i + 1) * s.goals.len() / s.used];
            let mut b = [i32::MAX, i32::MAX, i32::MIN, i32::MIN];
            for g in part {
                let p = start(g);
                b = [b[0].min(p.x), b[1].min(p.y), b[2].max(p.x), b[3].max(p.y)];
            }
            s.boxes[i] = b;
        }
        let top = s.goals.iter().map(|g| g.priority).max().unwrap_or(0);
        for i in 0..s.goals.len() {
            let g = s.goals[i];
            s.visit[g.dart as usize] = Visit { g: HAS_GOAL | COST, parent: NIL, stamp: s.stamp };
            for (k, src) in sources.iter().enumerate() {
                if let Some(src) = src.filter(|src| src.dart == g.dart && src.pos <= g.offset) {
                    let cost = (g.offset - src.pos) as u64 + self.stops_between(g.dart, src.pos, g.offset);
                    let back = if k == 1 { BACK } else { 0 };
                    s.push((cost, GOAL | HERE | back | i as u32));
                }
            }
        }
        for (k, src) in sources.iter().enumerate() {
            if let Some(src) = src {
                let n = self.nodes[src.dart as usize];
                let mut g = (n.len - src.pos) as u64 + self.stops_between(src.dart, src.pos, u32::MAX);
                if n.flags & SHUT != 0 {
                    g += tiles(self.tuning.circuit_signal);
                }
                let h = s.estimate(n.x, n.y);
                for i in 0..n.n as usize {
                    s.relax(self.succ(src.dart, i), g, h, SOURCE - k as u32);
                }
            }
        }

        // Best goal so far of a lower priority.
        let mut best: Option<(u8, u64, u32)> = None;
        let mut expanded = 0;
        while let Some((f, id)) = s.pop() {
            if id >= GOAL {
                let p = s.goals[(id & !(GOAL | HERE | BACK)) as usize].priority;
                if best.is_none_or(|b| p > b.0) {
                    best = Some((p, f, id));
                }
                if p == top {
                    break;
                }
                continue;
            }
            let v = &mut s.visit[id as usize];
            if v.g & DONE != 0 {
                continue;
            }
            let g = v.g & COST;
            let has_goal = v.g & HAS_GOAL != 0;
            v.g |= DONE;
            expanded += 1;
            if has_goal {
                let trains = self.trains_cost(id >> 1, me);
                for i in 0..s.goals.len() {
                    let goal = s.goals[i];
                    if goal.dart != id {
                        continue;
                    }
                    let cost = g + goal.offset as u64 + trains + self.stops_between(id, 0, goal.offset);
                    s.push((cost, GOAL | i as u32));
                }
            }
            let n = self.nodes[id as usize];
            if n.n == 0 {
                continue;
            }
            let g = g + n.len as u64 + self.pass_cost(id, me);
            let h = s.estimate(n.x, n.y);
            for i in 0..n.n as usize {
                s.relax(self.succ(id, i), g, h, id);
            }
        }
        self.counters.expanded += expanded;

        let (_, cost, id) = best?;
        let goal = &s.goals[(id & !(GOAL | HERE | BACK)) as usize];
        let mut reverse = id & BACK != 0;
        if id & HERE == 0 {
            let mut d = goal.dart;
            while d < SOURCE - 1 {
                s.path.push(d);
                d = s.visit[d as usize].parent;
            }
            reverse = d == SOURCE - 1;
            s.path.reverse();
        }
        Some(Found { cost, reverse, at: goal.goal.at, stop: StopId(goal.goal.stop) })
    }
}

/// Integer square root. The hardware root is correctly rounded everywhere and
/// at most one off after truncation, which the comparison puts right, so the
/// result is exact and no float outlives the call.
#[inline]
fn root(n: u64) -> u64 {
    if n >= 1 << 52 {
        return n.isqrt();
    }
    let r = tp_base::f2i((n as f64).sqrt()) as u64;
    r - (r * r > n) as u64
}

fn tiles(n: u32) -> u64 {
    n as u64 * tp_base::FX as u64
}

#[cfg(test)]
mod tests {
    #[test]
    fn root_is_exact() {
        let mut rng = tp_base::Rng::new(3);
        for _ in 0..200_000 {
            let k = rng.below(1 << 26) as u64;
            for n in [k * k, (k * k).saturating_sub(1), k * k + k, (rng.next_u32() as u64) << (k % 21)] {
                assert_eq!(super::root(n), n.isqrt());
            }
        }
    }
}
