//! Arms that end over bare ground: they lay items down and pick them up one by
//! one. What lies there is in `crate::ground`.

use super::*;

impl World {
    /// An arm over ground it takes from.
    pub(super) fn inserter_gather(&mut self, i: usize, p: usize, at: u64) {
        let h = self.inserters.hot[i];
        if h.dst == NOTHING {
            return self.inserter_working(i, false);
        }
        if self.inserters.hunts[i].seen == self.now as u32 {
            return self.inserter_look_in(i, 1);
        }
        let goal = if h.count > 0 { self.inserter_goal(&h, h.item, h.quality) } else { 0 };
        if goal > 0 && h.count as u32 >= goal {
            return self.inserter_swing(i, ToDrop, at);
        }
        let inv = self.pile_inv(p);
        let mut refused = false;
        let mut found = None;
        for (k, s) in self.inv.slots(inv).iter().enumerate().rev().filter(|s| s.1.count > 0) {
            let ok = match h.count {
                0 => self.inserter_goal(&h, s.item, s.quality) > 0,
                _ => goal > 0 && s.holds(h.item, h.quality),
            };
            if ok {
                found = Some((k, *s));
                break;
            }
            refused = true;
        }
        if let Some((k, s)) = found {
            if self.clocks.step(h.job.clock) == 0 {
                return self.inserter_stand(i);
            }
            self.pile_take(p, k);
            self.inserters.hunts[i].seen = self.now as u32;
            let h = &mut self.inserters.hot[i];
            (h.item, h.quality, h.count) = (s.item, s.quality, h.count + 1);
            h.job.end = self.now + tune::FILL_WAIT;
            let h = *h;
            if h.count as u32 >= self.inserter_goal(&h, h.item, h.quality).max(1) {
                return self.inserter_swing(i, ToDrop, at);
            }
            return self.inserter_stand(i);
        }
        let more = h.count > 0 && goal > 0;
        let patient = h.flags & PATIENT != 0;
        if more && !patient && self.now >= h.job.end {
            return self.inserter_swing(i, ToDrop, at);
        }
        self.inserter_working(i, more);
        self.inserter_drive(i, self.inserters.cold[i].draw_idle);
        self.sleep_link(h.id, 0, inv, WaitKind::InvAdd);
        if more && !patient {
            self.inserter_look_in(i, (h.job.end - self.now) as u32);
        } else if refused || h.count > 0 {
            self.inserter_wait_target(&h);
        }
    }

    /// An arm over ground it lays on.
    pub(super) fn inserter_lay(&mut self, i: usize, p: usize, at: u64) {
        let h = self.inserters.hot[i];
        if self.inserters.hunts[i].seen == self.now as u32 {
            return self.inserter_look_in(i, 1);
        }
        if self.clocks.step(h.job.clock) == 0 {
            return self.inserter_stand(i);
        }
        if self.pile_lay(p, h.dst_at, h.item, h.quality) {
            self.inserters.hunts[i].seen = self.now as u32;
            self.inserters.hot[i].count -= 1;
            if h.count == 1 {
                return self.inserter_swing(i, ToPickup, at);
            }
        }
        self.inserter_working(i, false);
        let inv = self.pile_inv(p);
        self.sleep_link(h.id, 1, inv, WaitKind::InvRemove);
    }
}
