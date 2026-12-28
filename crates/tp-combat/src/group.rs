//! Groups: gathering, travelling together, raiding, settling, going home.

use crate::path::DIRS;
use crate::*;

/// Goal of a raid that finds its own.
pub(crate) const ANYWHERE: Pos = Pos::new(i32::MIN, i32::MIN);

impl Combat {
    /// `depart` zero: to be drawn from the settings.
    pub(crate) fn new_group(&mut self, surface: u16, force: u8, purpose: Purpose, rally: Pos, goal: Pos, depart: u64) -> u32 {
        self.groups.add(Group {
            surface,
            force,
            purpose: purpose as u8,
            phase: Phase::Gather as u8,
            rally,
            anchor: rally,
            frac: 0,
            speed: 0,
            goal,
            path: vec![],
            leg: 0,
            depart,
            started: 0,
            places: 0,
            raids: 0,
            members: vec![],
            busy: 0,
            idle: 0,
        })
    }

    /// For imports: a party that is gathering around `at`, or, with a `goal`
    /// chunk, on its way there to attack or (`settle`) to build.
    pub fn restore_group(&mut self, creatures: &[BodyId], at: Pos, goal: Option<Pos>, settle: bool) {
        let Some(first) = creatures.first() else { return };
        let b = self.bodies[first.0];
        // One that gathers draws its time of departure anew.
        let depart = if goal.is_some() { self.turn() } else { 0 };
        let purpose = if settle { Purpose::Settle } else { Purpose::Raid };
        let g = self.new_group(b.surface, b.force, purpose, at, goal.unwrap_or(ANYWHERE), depart);
        for id in creatures {
            let c = self.bodies[id.0];
            assert!(c.kind == Kind::Creature as u8 && (c.surface, c.force) == (b.surface, b.force));
            self.join(c.part, g);
        }
    }

    /// Sends creatures of one force and surface off on a raid at once. It climbs
    /// up the pollution, or without any goes for whatever is near.
    pub fn start_raid(&mut self, creatures: &[BodyId]) {
        let Some(first) = creatures.first() else { return };
        let b = self.bodies[first.0];
        let depart = self.turn();
        let g = self.new_group(b.surface, b.force, Purpose::Raid, b.pos, ANYWHERE, depart);
        for id in creatures {
            let c = self.bodies[id.0];
            assert!(c.kind == Kind::Creature as u8 && (c.surface, c.force) == (b.surface, b.force));
            self.join(c.part, g);
        }
    }

    pub(crate) fn join(&mut self, c: u32, g: u32) {
        self.leave_nest(c);
        let slot = self.groups[g].places;
        self.groups[g].places += 1;
        sorted_insert(&mut self.groups[g].members, c);
        self.creatures[c].group = g;
        self.creatures[c].slot = slot;
        self.set_state(c, State::March);
    }
    pub(crate) fn leave_nest(&mut self, c: u32) {
        let n = std::mem::replace(&mut self.creatures[c].nest, NIL);
        if n != NIL {
            sorted_remove(&mut self.nests[n].owned, c);
            self.breed(n);
        }
    }
    /// The group itself is dissolved in its next step if this was the last.
    pub(crate) fn leave_group(&mut self, c: u32) {
        let g = self.creatures[c].group;
        if g != NIL {
            self.count_in_group(c, -1);
            self.creatures[c].group = NIL;
            sorted_remove(&mut self.groups[g].members, c);
        }
    }
    /// Adds a member to, or takes it from, the group's counters.
    pub(crate) fn count_in_group(&mut self, c: u32, by: i32) {
        let Some(&Creature { group, state, .. }) = self.creatures.get(c) else { return };
        if group == NIL {
            return;
        }
        let g = &mut self.groups[group];
        let s = State::from_u8(state).unwrap();
        g.busy = g.busy.wrapping_add_signed(by * s.busy() as i32);
        g.idle = g.idle.wrapping_add_signed(by * (s == State::Halt && g.phase == Phase::Hunt as u8) as i32);
    }

    /// Whether a group may set off in this tick. A way over the map can take a
    /// search of every chunk around, so only one is looked for in a tick and the
    /// other groups wait for their turn. Ways that are known already count too:
    /// what is known is not state.
    fn may_set_off(&mut self) -> bool {
        !std::mem::replace(&mut self.set_off, true)
    }

    pub(crate) fn group_step(&mut self, g: u32, rng: &mut Rng, q: &impl Query) {
        let (set, tun, now) = (self.settings, self.tuning, self.now);
        let group = &mut self.groups[g];
        let n = group.members.len();
        if n == 0 {
            self.groups.remove(g);
            return;
        }
        match Phase::from_u8(group.phase) {
            Some(Phase::Gather) => {
                if group.depart == 0 {
                    let [lo, hi] = set.gather;
                    group.depart = now + 1 + lo as u64 + rng.below(hi.max(lo) - lo + 1) as u64;
                }
                let full = group.purpose == Purpose::Raid as u8 && n >= set.group_max as usize;
                if (now >= group.depart || full) && self.may_set_off() {
                    self.depart(g, rng, q);
                }
            }
            Some(Phase::Travel) => {
                let few = (n as u64) << 16 < group.started as u64 * tun.retreat_share as u64;
                if group.purpose == Purpose::Raid as u8 && few {
                    if self.may_set_off() {
                        self.head_home(g, rng, q);
                    }
                    return;
                }
                if group.busy as usize * 256 > n * tun.busy_share as usize {
                    return;
                }
                let sum = group.frac + group.speed;
                group.frac = sum & 255;
                let to = chunk_centre(group.path[group.leg as usize]);
                group.anchor = step(group.anchor, to, sum >> 8);
                if group.anchor == to {
                    if group.leg as usize + 1 < group.path.len() {
                        group.leg += 1;
                    } else {
                        self.arrive(g, rng, q);
                    }
                }
            }
            _ => {
                if group.idle as usize >= n && self.may_set_off() {
                    let group = &self.groups[g];
                    let again = group.raids < tun.max_raids && n >= tun.regroup_min as usize;
                    if again {
                        self.depart(g, rng, q);
                    } else {
                        self.head_home(g, rng, q);
                    }
                }
            }
        }
    }

    /// Chooses where to go and sets off.
    fn depart(&mut self, g: u32, rng: &mut Rng, q: &impl Query) {
        let group = &self.groups[g];
        let here = chunk_of(group.anchor);
        let raid = group.purpose == Purpose::Raid as u8;
        // A restored raid knows where it is going the first time.
        let to = if raid && (group.raids > 0 || group.goal == ANYWHERE) { self.uphill(group.surface, here) } else { group.goal };
        // A raid that has already been to the source has nothing left to do.
        if raid && group.phase == Phase::Hunt as u8 && to == here {
            self.head_home(g, rng, q);
            return;
        }
        self.groups[g].raids += raid as u8;
        self.travel(g, to, rng, q);
    }
    fn head_home(&mut self, g: u32, rng: &mut Rng, q: &impl Query) {
        self.groups[g].purpose = Purpose::Home as u8;
        let to = chunk_of(self.groups[g].rally);
        self.travel(g, to, rng, q);
    }
    fn travel(&mut self, g: u32, to: Pos, rng: &mut Rng, q: &impl Query) {
        let (surface, from) = (self.groups[g].surface, chunk_of(self.groups[g].anchor));
        let mut path = std::mem::take(&mut self.groups[g].path);
        let found = self.find_path(surface, from, to, q, &mut path);
        self.groups[g].path = path;
        if !found {
            self.disband(g);
            return;
        }
        // Everybody marches again before the phase changes, so that the
        // counters stay right.
        self.call_up(g);
        let slowest = self.groups[g].members.iter().map(|&c| self.creature_specs[self.creatures[c].spec.idx()].speed).min();
        let group = &mut self.groups[g];
        group.phase = Phase::Travel as u8;
        group.speed = slowest.unwrap_or(0);
        group.started = group.members.len() as u32;
        group.leg = 0;
        if group.path.is_empty() {
            self.arrive(g, rng, q);
        }
    }
    /// Halted members march.
    fn call_up(&mut self, g: u32) {
        for k in 0..self.groups[g].members.len() {
            let c = self.groups[g].members[k];
            if self.creatures[c].state == State::Halt as u8 {
                self.set_state(c, State::March);
            }
        }
    }
    fn arrive(&mut self, g: u32, rng: &mut Rng, q: &impl Query) {
        match Purpose::from_u8(self.groups[g].purpose) {
            Some(Purpose::Raid) => {
                self.groups[g].phase = Phase::Hunt as u8;
                for k in 0..self.groups[g].members.len() {
                    let c = self.groups[g].members[k];
                    if self.creatures[c].state == State::March as u8 {
                        self.resume(c);
                    }
                }
            }
            Some(Purpose::Settle) => {
                self.found(g, rng, q);
                self.disband(g);
            }
            _ => self.disband(g),
        }
    }
    /// Everybody stays where he is, or ends his fight first.
    fn disband(&mut self, g: u32) {
        while let Some(&c) = self.groups[g].members.last() {
            self.leave_group(c);
            self.creatures[c].home = self.bodies[self.creatures[c].body].pos;
            if !State::from_u8(self.creatures[c].state).unwrap().busy() {
                self.set_state(c, State::Rest);
            }
        }
    }

    /// Follows the pollution to where it is thickest.
    fn uphill(&self, surface: u16, mut at: Pos) -> Pos {
        let amount = |at: Pos| self.pollution(SurfaceId(surface), at.x, at.y);
        let mut here = amount(at);
        for _ in 0..self.tuning.climb {
            let mut best = (here, at);
            for (dx, dy) in DIRS {
                let next = Pos::new(at.x + dx, at.y + dy);
                let v = amount(next);
                if v > best.0 {
                    best = (v, next);
                }
            }
            if best.1 == at {
                break;
            }
            (here, at) = best;
        }
        at
    }
}
