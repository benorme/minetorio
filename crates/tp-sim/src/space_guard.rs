//! Where platforms meet combat: what an asteroid does to what it hits, and
//! turrets that shoot asteroids.
//!
//! **Marks.** An asteroid that can be shot is a body of the combat crate, a
//! *mark*, while it is inside the watch of its platform: the box in which some
//! turret there could reach it. Marks belong to the force [`SKY`], which every
//! side is hostile to and which is hostile to nobody. The space crate moves the
//! asteroid and keeps its health; the mark follows after every space stage, and
//! what combat takes off the mark comes off the asteroid. So the shots of tick
//! `t` are aimed at where asteroids were after tick `t - 1`, and one that is
//! shot down in `t` no longer hits anything in `t`.
//!
//! **Cost.** Nothing for platforms without turrets. One under way is looked at
//! every tick. At rest asteroids move in straight lines, so the tick in which
//! the next one enters the watch is known: until then there is only a timer.
//!
//! VERIFY: a shot that takes time to arrive and does not home in is aimed at
//! where the asteroid is, not where it will be.

use crate::combat_protos::{BodyId, BodySpecId, HP};
use crate::snap::Snap;
use crate::space::{SILO_TOKEN, SPACE};
use crate::world::World;
use tp_base::*;
use tp_space::{AsteroidId, AsteroidView, Place, PlatformId};

ids!(AsteroidId);

/// The force of asteroids. No player or creature can have it.
pub(crate) const SKY: ForceId = ForceId(62);
/// In the tag of a body: it is a mark, and the rest is its place in `Sky::marks`.
pub(crate) const MARK: u32 = 1 << 31;

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub(crate) struct Mark {
        pub platform: PlatformId,
        pub asteroid: AsteroidId,
        /// `NONE` if the place is free.
        pub body: BodyId,
    }
}
state_struct! {
    /// The turrets of a platform and what they look out for.
    #[derive(Clone, Debug, Default)]
    pub(crate) struct Watch {
        turrets: Vec<EntityId>,
        /// `[x0, y0, x1, y1]` in position units: where one could reach a target.
        area: [i32; 4],
        /// Asteroids inside it with their marks, by asteroid.
        inside: Vec<(AsteroidId, u32)>,
        /// At rest with nothing inside: the tick in which one gets there.
        due: Tick,
        /// To be looked at in the next space stage.
        alert: bool,
    }
}

/// The first `k >= 1` with `p + v k` inside `[lo, hi]`, and the last, for a `v`
/// in 1/65536 unit.
fn span(p: i32, v: i32, lo: i32, hi: i32) -> Option<(i64, i64)> {
    let (p, v, lo, hi) = ((p as i64) << 16, v as i64, (lo as i64) << 16, (hi as i64) << 16);
    let up = |a: i64, b: i64| a.div_euclid(b) + (a.rem_euclid(b) > 0) as i64;
    let (first, last) = match v {
        0 if (lo..=hi).contains(&p) => (1, i64::MAX),
        0 => return None,
        1.. => (up(lo - p, v), (hi - p).div_euclid(v)),
        _ => (up(p - hi, -v), (p - lo).div_euclid(-v)),
    };
    (last >= first.max(1)).then_some((first.max(1), last))
}

impl World {
    // --- impacts ------------------------------------------------------------------------

    /// An asteroid with `health` left hit a tile of a platform: it damages what
    /// stands there. What dies goes the way of everything that is destroyed, the
    /// hub with its platform. What has no health takes no harm.
    pub(crate) fn asteroid_damage(&mut self, p: PlatformId, kind: tp_space::KindId, (x, y): (i32, i32), health: u32) {
        let _ = self.space.core.damaged(p, health);
        let hit = self.surfaces[self.space.platforms[p.idx()].surface.idx()].at(x, y);
        let Some(a) = self.protos.space.asteroids.get(kind.idx()) else { return };
        let speed = match self.space.core.platform(p).map(|v| v.place) {
            Some(tp_space::Place::On { speed, .. }) => speed,
            _ => 0,
        };
        let (damage, amount) = (a.damage, self.protos.space.impact(kind, health, speed).saturating_mul(HP) >> 16);
        if hit.is_none() || amount == 0 {
            return;
        }
        if let Some(body) = self.enter_body(hit) {
            self.combat.core.damage(body, damage, amount, SKY, None);
            self.drain_combat();
        }
    }

    // --- turrets --------------------------------------------------------------------------

    pub(crate) fn guard_join(&mut self, id: EntityId, surface: SurfaceId) {
        let Some(p) = self.space.platform_on(surface) else { return };
        let w = &mut self.space.platforms[p.idx()].watch;
        if let Err(at) = w.turrets.binary_search(&id) {
            w.turrets.insert(at, id);
            self.guard_measure(p);
        }
    }
    pub(crate) fn guard_leave(&mut self, id: EntityId, surface: SurfaceId) {
        let Some(p) = self.space.platform_on(surface) else { return };
        self.space.platforms[p.idx()].watch.turrets.retain(|t| *t != id);
        self.guard_measure(p);
    }
    /// The turrets of a platform changed.
    fn guard_measure(&mut self, p: PlatformId) {
        let World { combat, space, .. } = self;
        let w = &mut space.platforms[p.idx()].watch;
        let mut area = [i32::MAX, i32::MAX, i32::MIN, i32::MIN];
        for t in &w.turrets {
            let Some(&body) = combat.bodies.get(t) else { continue };
            let (min, max) = combat.core.turret_reach(body);
            let (a, b) = (Pos::from_tile(min.x * CHUNK, min.y * CHUNK), Pos::from_tile((max.x + 1) * CHUNK, (max.y + 1) * CHUNK));
            area = [area[0].min(a.x), area[1].min(a.y), area[2].max(b.x - 1), area[3].max(b.y - 1)];
        }
        w.area = area;
        w.alert = true;
        if w.turrets.is_empty() {
            self.guard_drop(p);
        }
    }
    /// Forget the marks of a platform.
    pub(crate) fn guard_drop(&mut self, p: PlatformId) {
        let w = &mut self.space.platforms[p.idx()].watch;
        w.alert = false;
        w.due = 0;
        for (_, m) in std::mem::take(&mut w.inside) {
            self.mark_free(m, true);
        }
    }
    fn mark_free(&mut self, m: u32, alive: bool) {
        let mark = &mut self.space.marks[m as usize];
        let body = std::mem::take(&mut mark.body);
        self.space.free_marks.push(m);
        if alive {
            self.combat.core.remove(body);
        }
    }

    /// Whether some platform at rest has to be looked at though the space crate
    /// has nothing to do.
    pub(crate) fn guards_alert(&self) -> bool {
        self.space.platforms.iter().any(|p| p.watch.alert)
    }
    pub(crate) fn guard_timer(&mut self, p: PlatformId) {
        let w = &mut self.space.platforms[p.idx()].watch;
        w.alert |= w.due == self.now && !w.turrets.is_empty();
    }

    /// After a space stage: let the marks follow. `moved` says that the crate
    /// did something, so that new asteroids may be on their way.
    pub(crate) fn guard_platforms(&mut self, moved: bool) {
        for p in 0..self.space.platforms.len() as u32 {
            let w = &self.space.platforms[p as usize].watch;
            if !w.turrets.is_empty() && (moved || w.alert) {
                self.guard_platform(PlatformId(p));
            }
        }
    }

    fn mark_spec(&self, a: &AsteroidView) -> Option<BodySpecId> {
        let c = &self.protos.combat;
        let entity = self.protos.space.asteroids.get(a.kind.idx())?.entity;
        c.body_of.get(&entity).copied().filter(|b| c.bodies.get(b.idx()).is_some_and(|b| !b.blocks))
    }

    fn guard_platform(&mut self, p: PlatformId) {
        let Some(view) = self.space.core.platform(p) else { return };
        let surface = view.surface;
        let [x0, y0, x1, y1] = self.space.platforms[p.idx()].watch.area;
        let mut seen = std::mem::take(&mut self.space.seen);
        let mut next = i64::MAX;
        for a in self.space.core.asteroids(p).filter(|a| a.health > 0) {
            if (x0..=x1).contains(&a.pos.x) && (y0..=y1).contains(&a.pos.y) {
                seen.push(a);
            } else if let (Some(h), Some(v)) = (span(a.pos.x, a.velocity.0, x0, x1), span(a.pos.y, a.velocity.1, y0, y1)) {
                let first = h.0.max(v.0);
                if first <= h.1.min(v.1) {
                    next = next.min(first);
                }
            }
        }
        // Both lists are in the order of asteroids.
        let mut old = std::mem::take(&mut self.space.platforms[p.idx()].watch.inside);
        let mut kept = std::mem::take(&mut self.space.kept);
        let mut i = 0;
        for a in &seen {
            while i < old.len() && old[i].0 < a.id {
                self.mark_free(old[i].1, true);
                i += 1;
            }
            if i < old.len() && old[i].0 == a.id {
                let body = self.space.marks[old[i].1 as usize].body;
                if self.combat.core.body(body).is_some_and(|b| b.0 != a.pos) {
                    self.combat.core.move_body(body, a.pos);
                }
                kept.push(old[i]);
                i += 1;
                continue;
            }
            let Some(spec) = self.mark_spec(a) else { continue };
            let m = self.space.free_marks.pop().unwrap_or(self.space.marks.len() as u32);
            let body = self.combat.core.add_structure(spec, surface, SKY, a.pos, MARK | m);
            let full = self.combat.core.max_health(body);
            self.combat.core.set_health(body, (a.health as u64 * HP).min(full));
            let mark = Mark { platform: p, asteroid: a.id, body };
            match self.space.marks.get_mut(m as usize) {
                Some(place) => *place = mark,
                None => self.space.marks.push(mark),
            }
            kept.push((a.id, m));
        }
        old[i..].iter().for_each(|o| self.mark_free(o.1, true));
        old.clear();
        old.extend_from_slice(&kept);
        kept.clear();
        seen.clear();
        (self.space.seen, self.space.kept) = (seen, kept);

        let rest = matches!(view.place, Place::At(_));
        let now = self.now;
        let w = &mut self.space.platforms[p.idx()].watch;
        w.inside = old;
        // Under way it is looked at every tick as it is.
        w.alert = rest && !w.inside.is_empty();
        let due = if rest && !w.alert && next != i64::MAX { now + next as Tick } else { 0 };
        if std::mem::replace(&mut w.due, due) != due && due != 0 {
            self.wheel.schedule(due, SPACE, SILO_TOKEN + self.space.platforms[p.idx()].hub.0);
        }
    }

    /// Combat took health off a mark, down to `left`, or destroyed it.
    pub(crate) fn mark_hit(&mut self, tag: u32, left: Option<u64>) {
        let m = tag & !MARK;
        let Some(&mark) = self.space.marks.get(m as usize).filter(|m| m.body.is_some()) else { return };
        let core = &mut self.space.core;
        let health = core.asteroid(mark.platform, mark.asteroid).map_or(0, |a| a.health);
        let left_points = left.map_or(0, |l| l.div_ceil(HP) as u32);
        if health > left_points {
            let _ = core.hit_asteroid(mark.platform, mark.asteroid, health - left_points);
        }
        if left.is_none() {
            self.space.platforms[mark.platform.idx()].watch.inside.retain(|i| i.1 != m);
            self.mark_free(m, false);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn spans_equal_stepping() {
        let mut g = Rng::new(9);
        let mut r = |n: i32| g.below(2 * n as u32 + 1) as i32 - n;
        for _ in 0..20_000 {
            let (p, v, a, b) = (r(300), r(200_000), r(100), r(100));
            let (lo, hi) = (a.min(b), a.max(b));
            let inside = |k: i64| (((lo as i64) << 16)..=((hi as i64) << 16)).contains(&(((p as i64) << 16) + v as i64 * k));
            let slow = (1..2000).find(|&k| inside(k));
            let fast = span(p, v, lo, hi).map(|s| s.0).filter(|&k| k < 2000);
            assert_eq!(fast, slow, "{p} {v} {lo} {hi}");
        }
    }
}
